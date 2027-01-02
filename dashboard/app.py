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
MARK = {"Good": "✓ Good", "Partly": "◐ Partly", "Missed": "✗ Missed", "Not needed": "Not needed"}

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


head, gaps, missed_actions = q("headline").iloc[0], q("gaps_by_skill"), q("missed_actions")
agents, scores, actions = q("agents"), q("scores"), q("actions")
skills = list(dict.fromkeys(scores["skill"]))
agents["share"] = agents["done"] / agents["checked"]

k = st.columns(4)
k[0].metric("Agents reviewed", int(head.agents))
k[1].metric("Sales chances converted", f"{int(head.converted)} of {int(head.sales_chances)}")
k[2].metric(f"Biggest gap: {gaps.iloc[0]['skill']}", f"{gaps.iloc[0]['gaps']} of {gaps.iloc[0]['chances']}")
k[3].metric("Agents under half of actions", int((agents["share"] < 0.5).sum()))


def bar(df, y, value, title):
    df = df.assign(share=df[value] / df["chances"], text=df[value].astype(str) + " of " + df["chances"].astype(str)).iloc[::-1]
    fig = px.bar(df, x="share", y=y, orientation="h", title=title, text="text")
    fig.update_traces(marker_color="#2a78d6", textposition="outside", cliponaxis=False, width=0.55,
                      hovertemplate="%{y}: %{text}<extra></extra>")
    fig.update_layout(height=340, margin=dict(l=0, r=70, t=45, b=0), xaxis_title=None, yaxis_title=None)
    fig.update_xaxes(visible=False, range=[0, 1])
    return fig


a, b = st.columns(2)
a.plotly_chart(bar(gaps[gaps["chances"] > 0], "skill", "gaps", "Skills with something missing (agents)"), key="gaps")
b.plotly_chart(bar(missed_actions, "action", "missed", "Actions agents skip most"), key="actions")

st.subheader("Agent scorecard")
agent = st.selectbox("Agent", agents["agent"])
me = agents[agents["agent"] == agent].iloc[0]
mine = scores[scores["call_id"] == me["call_id"]]
acts = actions[actions["call_id"] == me["call_id"]]
left, right = st.columns([1, 1.25])
with left:
    st.write(f"**Converted:** {me['converted']}")
    st.write(f"**Coach first:** {me['fix_first'] or 'Nothing missed'}")
    st.write(f"**Actions done:** {me['done']} of {me['checked']}")
    st.dataframe(pd.DataFrame({"Skill": mine["skill"], "Result": mine["result"].map(MARK)}), hide_index=True, height=282)
with right:
    st.write(f"**The call:** {me['summary']}".replace("$", "\\$"))
    weak = mine[mine["result"].isin(["Missed", "Partly"])]
    if weak.empty:
        st.write("No gaps found in this call.")
    for r in weak.sort_values("skill", key=lambda s: s != me["fix_first"]).itertuples():
        with st.container(border=True):
            st.write(f"**{r.skill}** ({r.result.lower()})")
            if r.customer_said:
                st.text(f"Customer: \"{r.customer_said}\"")
            for x in acts[acts["skill"] == r.skill].itertuples():
                st.text(f"✓ {x.action}: \"{x.agent_quote}\"" if x.done else f"✗ {x.action}: not found in the call")
                if x.example_line:
                    st.text(f"     Example line: \"{x.example_line}\"")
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
    st.write("**Scoring:** code and an AI model look for specific actions in each call. An action only counts if the agent's exact words "
             "are found in the transcript. All actions done is Good, some is Partly, none is Missed.")
    st.write("**Coach first** picks a missed skill before a partly done one, and the one closest to the sale first.")
    st.write("**Limits:** the calls are acted, and each agent has one hotel call, so a scorecard judges that call, not "
             "the person. Code and an AI model found the actions, and both can be wrong: \"not found\" does not prove it was not said. "
             "Three call outcomes were corrected after reading the calls. The data cannot prove that better scores raise conversion.")
