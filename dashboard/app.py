"""Hotel Agent Coaching dashboard. Shows saved results from data/results.db."""
import re
import sqlite3
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

HERE = Path(__file__).resolve().parent
DB = HERE.parent / "data" / "results.db"
SQL = dict(re.findall(r"-- name: (\w+)\n(.*?;)", (HERE / "queries.sql").read_text(encoding="utf-8"), re.S))
MARK = {"Good": "✓ Good", "Missed": "✗ Missed", "Not needed": "Not needed"}

st.set_page_config(page_title="Hotel Agent Coaching", layout="wide")
st.title("Hotel Agent Coaching Dashboard")
st.caption("Finds where hotel call agents lose sales, and what to say instead. Built on public acted calls "
           "(AppTek Call-Center Dialogues, CC BY-SA 4.0), using Whisper and Llama 3.1.")
if not DB.exists():
    st.info("No results yet. Run the pipeline first (see the README).")
    st.stop()


@st.cache_data
def query(name, modified, **params):
    con = sqlite3.connect(DB)
    try:
        return pd.read_sql(SQL[name], con, params=params or None)
    finally:
        con.close()


def q(name, **params):
    return query(name, DB.stat().st_mtime, **params)


head, mistakes, fix, agents, scores = q("headline").iloc[0], q("mistakes_by_skill"), q("fix_first"), q("agents"), q("scores")
skills = list(dict.fromkeys(scores["skill"]))

k = st.columns(4)
k[0].metric("Agents reviewed", int(head.agents))
k[1].metric("Sales chances converted", f"{int(head.converted)} of {int(head.sales_chances)}")
k[2].metric("Most common mistake", mistakes.iloc[0]["skill"] if mistakes.iloc[0]["missed"] else "None")
k[3].metric("Agents missing 2+ skills", int((agents["skills_missed"] >= 2).sum()))


def bar(df, value, title, text):
    df = df.iloc[::-1]
    fig = px.bar(df, x=value, y="skill", orientation="h", title=title, text=text)
    fig.update_traces(marker_color="#2a78d6", textposition="outside", cliponaxis=False, width=0.55)
    fig.update_layout(height=340, margin=dict(l=0, r=60, t=45, b=0), xaxis_title=None, yaxis_title=None)
    fig.update_xaxes(visible=False)
    return fig


mistakes["label"] = mistakes["missed"].astype(str) + " of " + mistakes["chances"].astype(str)
a, b = st.columns(2)
a.plotly_chart(bar(mistakes, "missed", "Team mistakes: agents who missed each skill", "label"), key="mistakes")
if fix.empty:
    b.write("No agent missed a skill.")
else:
    b.plotly_chart(bar(fix, "agents", "What to coach first: number of agents", "agents"), key="fix")

st.subheader("Agent scorecard")
agent = st.selectbox("Agent", agents["agent"])
me = agents[agents["agent"] == agent].iloc[0]
mine = scores[scores["call_id"] == me["call_id"]]
left, right = st.columns([1, 1.25])
with left:
    st.write(f"**Converted:** {me['converted']}")
    st.write(f"**Coach first:** {me['fix_first'] or 'Nothing missed'}")
    st.dataframe(pd.DataFrame({"Skill": mine["skill"], "Result": mine["result"].map(MARK)}), hide_index=True, height=282)
with right:
    missed = mine[mine["result"] == "Missed"]
    st.write(f"**The call:** {me['summary']}".replace("$", "\\$"))
    if missed.empty:
        st.write("No missed skills found in this call.")
    for r in missed.sort_values("skill", key=lambda s: s != me["fix_first"]).itertuples():
        with st.container(border=True):
            st.write(f"**{r.skill}**")
            st.text(r.reasoning)
            if r.quote:
                st.text(f"From the call: \"{r.quote}\"" + ("" if r.quote_real else "  (quote not found in transcript)"))
            if r.say_instead:
                st.text(f"Say instead: \"{r.say_instead}\"")
with st.expander("Full call transcript"):
    for r in q("transcript", call_id=me["call_id"]).itertuples():
        st.text(f"{r.speaker}: {r.text}")

st.subheader("All agents")
grid = scores.assign(result=scores["result"].map(MARK)).pivot(index="agent", columns="skill", values="result")[skills]
table = agents.set_index("agent")[["converted", "fix_first"]].join(grid).reset_index()
st.dataframe(table.rename(columns={"agent": "Agent", "converted": "Converted", "fix_first": "Coach first"}),
             hide_index=True, height=420)

with st.expander("How this works, and its limits"):
    st.write("**Converted** means the customer agreed to a booking, a paid upgrade or extra, or a credit or new date "
             "instead of cancelling. Calls with no sales chance are not counted.")
    st.write("**Coach first** picks the missed skill closest to the sale, starting with closing.")
    st.write("**Limits:** the calls are acted, and each agent has one hotel call, so a scorecard judges that call, not "
             "the person. An AI model gave the scores and can be wrong. The data cannot prove that better scores raise conversion.")
