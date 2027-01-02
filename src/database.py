"""Step 4: save everything to one SQLite file, plus a CSV copy of the scores."""
import csv
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config

# Coach fully missed skills before partly missed ones, and the one closest to the sale first.
COACHING_ORDER = ["Closing", "Saving cancellations", "Upselling", "Handling objections",
                  "Understanding the need", "Product knowledge", "Listening and empathy"]
CONVERTED = {"booking": "Yes", "paid_upgrade_or_extra": "Yes", "saved_as_credit_or_new_date": "Yes",
             "lost": "No", "no_sales_chance": "No chance"}


def main():
    calls, scores, actions, lines = [], [], [], []
    fixes = {}
    if config.CORRECTIONS.exists():      # outcomes changed after reading the call
        with open(config.CORRECTIONS, encoding="utf-8", newline="") as f:
            fixes = {r["call_id"]: r for r in csv.DictReader(f)}
    for c in json.loads(config.MANIFEST.read_text(encoding="utf-8")):
        path = config.SCORES / f"{c['call_id']}.json"
        if not path.exists():
            print("no scores, left out:", c["call_id"])
            continue
        s = json.loads(path.read_text(encoding="utf-8"))
        fix = fixes.get(c["call_id"])
        if fix:
            s.update(outcome=fix["outcome"], outcome_quote=fix["quote"], outcome_quote_real=True, summary=fix["summary"])
        t = json.loads((config.TRANSCRIPTS / f"{c['call_id']}.json").read_text(encoding="utf-8"))
        gaps = [x["skill"] for want in ("Missed", "Partly")
                for x in sorted(s["skills"], key=lambda x: COACHING_ORDER.index(x["skill"])) if x["result"] == want]
        calls.append(dict(call_id=c["call_id"], agent=c["agent"], accent=c["accent"], duration_s=t["duration_s"],
                          call_reason=s["call_reason"], outcome=s["outcome"], converted=CONVERTED[s["outcome"]],
                          outcome_quote=s["outcome_quote"], outcome_quote_real=int(s["outcome_quote_real"]),
                          summary=s["summary"], corrected=int(bool(fix)), fix_first=gaps[0] if gaps else None,
                          whisper_model=t["whisper_model"], llm_model=s["llm_model"], prompt_version=s["prompt_version"]))
        for x in s["skills"]:
            scores.append(dict(call_id=c["call_id"], agent=c["agent"], skill=x["skill"], result=x["result"],
                               actions_done=sum(k["done"] for k in x["checks"]), actions_checked=len(x["checks"]),
                               customer_said=x["customer_said"]))
            actions += [dict(call_id=c["call_id"], agent=c["agent"], skill=x["skill"], action=k["label"],
                             done=int(k["done"]), agent_quote=k["quote"], found_by=k["found_by"],
                             example_line=k["example"]) for k in x["checks"]]
        lines += [dict(call_id=c["call_id"], line=i, **x) for i, x in enumerate(t["turns"], 1)]
    if not calls:
        sys.exit("Nothing to save. Run score_agents.py first.")
    con = sqlite3.connect(config.DB)
    for name, rows in (("calls", calls), ("scores", scores), ("actions", actions), ("transcripts", lines)):
        pd.DataFrame(rows).to_sql(name, con, if_exists="replace", index=False)
    con.commit()
    con.close()
    pd.DataFrame(actions).to_csv(config.CSV, index=False)
    print(f"Saved {len(calls)} calls and {len(scores)} scores to {config.DB.name}")


if __name__ == "__main__":
    main()
