"""Step 4: save everything to one SQLite file, plus a CSV copy of the scores."""
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config

# If an agent missed several skills, coach the one closest to the sale first.
COACHING_ORDER = ["Closing", "Saving cancellations", "Upselling", "Handling objections",
                  "Understanding the need", "Product knowledge", "Listening and empathy"]
CONVERTED = {"booking": "Yes", "paid_upgrade_or_extra": "Yes", "saved_as_credit_or_new_date": "Yes",
             "lost": "No", "no_sales_chance": "No chance"}


def main():
    calls, scores, lines = [], [], []
    for c in json.loads(config.MANIFEST.read_text(encoding="utf-8")):
        path = config.SCORES / f"{c['call_id']}.json"
        if not path.exists():
            print("no scores, left out:", c["call_id"])
            continue
        s = json.loads(path.read_text(encoding="utf-8"))
        t = json.loads((config.TRANSCRIPTS / f"{c['call_id']}.json").read_text(encoding="utf-8"))
        missed = [x["skill"] for x in s["skills"] if x["result"] == "Missed"]
        calls.append(dict(call_id=c["call_id"], agent=c["agent"], accent=c["accent"], duration_s=t["duration_s"],
                          call_reason=s["call_reason"], outcome=s["outcome"], converted=CONVERTED[s["outcome"]],
                          outcome_quote=s["outcome_quote"], outcome_quote_real=int(s["outcome_quote_real"]),
                          summary=s["summary"], fix_first=next((k for k in COACHING_ORDER if k in missed), None),
                          whisper_model=t["whisper_model"], llm_model=s["llm_model"], prompt_version=s["prompt_version"]))
        for x in s["skills"]:
            scores.append(dict(call_id=c["call_id"], agent=c["agent"], skill=x["skill"], result=x["result"],
                               reasoning=x["reasoning"], quote=x["quote"], quote_real=int(x["quote_real"]),
                               say_instead=x["say_instead"]))
        lines += [dict(call_id=c["call_id"], line=i, **x) for i, x in enumerate(t["turns"], 1)]
    if not calls:
        sys.exit("Nothing to save. Run score_agents.py first.")
    con = sqlite3.connect(config.DB)
    for name, rows in (("calls", calls), ("scores", scores), ("transcripts", lines)):
        pd.DataFrame(rows).to_sql(name, con, if_exists="replace", index=False)
    con.commit()
    con.close()
    pd.DataFrame(scores).to_csv(config.CSV, index=False)
    print(f"Saved {len(calls)} calls and {len(scores)} scores to {config.DB.name}")


if __name__ == "__main__":
    main()
