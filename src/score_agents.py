"""Step 3: code and a local LLM (Ollama) check what the agent did, one skill at a time."""
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Literal

import requests
from pydantic import BaseModel, ValidationError, create_model

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config
from src.patterns import already_told, customer_asked_first, find_phrase, wants_to_cancel
from src.validate import quote_is_real


class Reason(BaseModel):
    call_reason: Literal["new_booking", "modify_booking", "cancellation", "service_request", "complaint", "information"]


class CancelOutcome(BaseModel):
    summary: str
    outcome_quote: str
    outcome: Literal["saved_as_credit_or_new_date", "lost"]


class SalesOutcome(BaseModel):
    summary: str
    outcome_quote: str
    outcome: Literal["booking", "paid_upgrade_or_extra", "lost", "no_sales_chance"]


class Objection(BaseModel):
    customer_quote: str
    customer_objected: bool


def checks_model(n):
    """One quote and one true/false answer per action. The quote comes first, so the answer rests on it."""
    fields = {}
    for i in range(1, n + 1):
        fields[f"quote_{i}"] = (str, ...)
        fields[f"done_{i}"] = (bool, ...)
    return create_model("Checks", **fields)


def start_ollama():
    def up():
        try:
            return requests.get(config.OLLAMA_URL, timeout=2).ok
        except requests.RequestException:
            return False
    if not up():
        subprocess.Popen(["ollama", "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(30):
            if up():
                break
            time.sleep(1)
    subprocess.run(["ollama", "pull", config.LLM_MODEL], check=True, capture_output=True)


def ask(transcript, question, model, attempt):
    # The transcript comes first and never changes, so Ollama can reuse it for every question.
    r = requests.post(config.OLLAMA_URL + "/api/chat", timeout=300, json=dict(
        model=config.LLM_MODEL, stream=False, format=model.model_json_schema(), keep_alive="30m",
        options=dict(temperature=0 if attempt == 0 else 0.4, seed=attempt, num_ctx=12288, num_predict=500),
        messages=[dict(role="system", content=config.SYSTEM_PROMPT.read_text(encoding="utf-8")),
                  dict(role="user", content=f"TRANSCRIPT\n{transcript}\n\nTASK\n{question}")]))
    r.raise_for_status()
    return model.model_validate_json(r.json()["message"]["content"])


def ask_checked(transcript, question, model, is_ok=lambda a: True, tries=3):
    """Ask again if the answer is broken or fails its check. Returns the last valid answer, and whether it passed."""
    answer = None
    for attempt in range(tries):
        try:
            answer = ask(transcript, question, model, attempt)
        except (ValidationError, requests.RequestException):
            continue
        if is_ok(answer):
            return answer, True
    if answer is None:
        raise RuntimeError("the model gave no valid answer")
    return answer, False


def ask_ai(transcript, turns, checks):
    """Returns the agent's words that prove each action, or an empty string. No exact agent quote, no credit."""
    question = ("Did the agent do these things?\n"
                + "\n".join(f"{i}. The agent {c['test']}." for i, c in enumerate(checks, 1))
                + "\nFor each number, give quote_N (the agent's exact words, or \"none\") and then done_N (true or false).")

    def proof(a, i, c):
        quote = getattr(a, f"quote_{i}")
        ok = (getattr(a, f"done_{i}") and quote_is_real(quote, turns, "Agent")
              and re.search(c.get("must_match", ""), quote, re.I)
              and not customer_asked_first(quote, turns, c.get("not_if_customer_asked", [])))
        return quote if ok else ""

    a, _ = ask_checked(transcript, question, checks_model(len(checks)),
                       lambda a: all(proof(a, i, c) or not getattr(a, f"done_{i}") for i, c in enumerate(checks, 1)))
    return [proof(a, i, c) for i, c in enumerate(checks, 1)]


def score_skill(transcript, turns, skill):
    """Exact phrases are found by code. Judgement calls go to the AI."""
    quotes = [find_phrase(c["pattern"], turns, c.get("not_if_customer_asked", [])) if "pattern" in c else "" for c in skill["checks"]]
    to_ask = [i for i, c in enumerate(skill["checks"]) if c["how"] != "code" and not quotes[i]]
    if to_ask:
        for i, quote in zip(to_ask, ask_ai(transcript, turns, [skill["checks"][i] for i in to_ask])):
            quotes[i] = quote
    return [dict(label=c["label"], done=bool(q), quote=q, found_by="" if not q else "AI" if i in to_ask else "code",
                 example="" if q else c["say"]) for i, (c, q) in enumerate(zip(skill["checks"], quotes)) if q or not already_told(c, turns)]


def score_call(turns):
    transcript = "\n".join(f"{t['speaker']}: {t['text']}" for t in turns)
    if wants_to_cancel(turns):
        reason = "cancellation"
    else:
        reason = ask_checked(transcript, config.REASON_PROMPT.read_text(encoding="utf-8"), Reason)[0].call_reason
    cancelling = reason == "cancellation"
    prompt = config.CANCEL_PROMPT if cancelling else config.OUTCOME_PROMPT
    outcome, ok = ask_checked(transcript, prompt.read_text(encoding="utf-8"), CancelOutcome if cancelling else SalesOutcome,
                              lambda a: quote_is_real(a.outcome_quote, turns))
    objection, real = ask_checked(transcript, "Did the customer push back or worry about a price, fee, rule or timing? "
                                  "Copy the customer's exact words as customer_quote, or write \"none\". Then answer customer_objected. "
                                  "A plain question is not an objection.", Objection,
                                  lambda a: not a.customer_objected or quote_is_real(a.customer_quote, turns, "Customer"))
    objected = objection.customer_objected and real
    result = {**outcome.model_dump(), "call_reason": reason, "outcome_quote_real": ok, "skills": []}
    for skill in json.loads(config.SKILLS.read_text(encoding="utf-8")):
        needed = (reason in skill.get("only_if_reason", [reason]) and reason not in skill.get("not_if_reason", [])
                  and (skill.get("only_if") != "objection" or objected))
        row = dict(skill=skill["skill"], result="Not needed", checks=[],
                   customer_said=objection.customer_quote if skill.get("only_if") and needed else "")
        if needed:
            row["checks"] = score_skill(transcript, turns, skill)
            done = sum(c["done"] for c in row["checks"])
            row["result"] = "Not needed" if not row["checks"] else "Good" if done == len(row["checks"]) else "Partly" if done else "Missed"
        result["skills"].append(row)
    return result


def main():
    calls = json.loads(config.MANIFEST.read_text(encoding="utf-8"))
    start_ollama()
    stamp = dict(llm_model=config.LLM_MODEL, prompt_version=config.PROMPT_VERSION)
    for i, c in enumerate(calls, 1):
        path = config.SCORES / f"{c['call_id']}.json"
        if path.exists() and stamp.items() <= json.loads(path.read_text(encoding="utf-8")).items():
            continue
        t = json.loads((config.TRANSCRIPTS / f"{c['call_id']}.json").read_text(encoding="utf-8"))
        try:
            scores = score_call(t["turns"])
        except RuntimeError as e:
            print(f"{i}/{len(calls)} {c['call_id']} FAILED: {e}", flush=True)
            continue
        path.write_text(json.dumps({"call_id": c["call_id"], **stamp, **scores}, indent=1), encoding="utf-8")
        short = " ".join({"Good": "G", "Partly": "P", "Missed": "M", "Not needed": "-"}[s["result"]] for s in scores["skills"])
        print(f"{i}/{len(calls)} {c['agent']} {short} {scores['outcome']}", flush=True)


if __name__ == "__main__":
    main()
