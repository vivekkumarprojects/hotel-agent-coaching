"""Step 3: a local LLM (Ollama) scores the agent on 7 skills, one question at a time."""
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Literal

import requests
from pydantic import BaseModel, ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config
from src.validate import quote_is_real


class Outcome(BaseModel):
    summary: str
    call_reason: Literal["new_booking", "modify_booking", "cancellation", "service_request", "complaint", "information"]
    outcome_quote: str
    outcome: Literal["booking", "paid_upgrade_or_extra", "saved_as_credit_or_new_date", "lost", "no_sales_chance"]


class SkillScore(BaseModel):
    reasoning: str
    result: Literal["Good", "Missed", "Not needed"]
    quote: str
    say_instead: str


def skill_question(s):
    return (f"Judge one skill only: {s['skill']}.\n"
            f"- Good: {s['good']}.\n- Missed: {s['missed']}.\n"
            f"- Not needed: {s.get('not_needed', 'the call gave no chance to use this skill')}.\n"
            "reasoning: one sentence on what the agent did.\n"
            "quote: one short exact quote from the transcript that shows it, without the speaker name. Empty if Not needed.\n"
            "say_instead: only if Missed, one natural sentence the agent could have said at that moment, using only facts "
            "from the call. Otherwise empty.")


def start_ollama():
    def up():
        try:
            return requests.get(config.OLLAMA_URL, timeout=2).ok
        except requests.RequestException:
            return False
    if not up():
        subprocess.Popen(["ollama", "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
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


def ask_checked(transcript, question, model, turns, get_quote, tries=3):
    """Ask again if the answer is broken or its quote is not in the call. Keeps the last valid answer."""
    answer = None
    for attempt in range(tries):
        try:
            answer = ask(transcript, question, model, attempt)
        except (ValidationError, requests.RequestException):
            continue
        quote = get_quote(answer)
        if quote is None or quote_is_real(quote, turns):
            return answer, True
    return answer, False


def score_call(turns):
    transcript = "\n".join(f"{t['speaker']}: {t['text']}" for t in turns)
    outcome, ok = ask_checked(transcript, config.OUTCOME_PROMPT.read_text(encoding="utf-8"), Outcome, turns,
                              lambda a: a.outcome_quote)
    if outcome is None:
        raise RuntimeError("no valid outcome")
    result = {**outcome.model_dump(), "outcome_quote_real": ok, "skills": []}
    for s in json.loads(config.SKILLS.read_text(encoding="utf-8")):
        a, ok = ask_checked(transcript, skill_question(s), SkillScore, turns,
                            lambda a: None if a.result == "Not needed" else a.quote)
        if a is None:
            raise RuntimeError(f"no valid score for {s['skill']}")
        row = dict(skill=s["skill"], quote_real=ok, **a.model_dump())
        if a.result != "Missed":
            row["say_instead"] = ""
        if a.result == "Not needed":
            row["quote"] = ""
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
        missed = [s["skill"] for s in scores["skills"] if s["result"] == "Missed"]
        print(f"{i}/{len(calls)} {c['agent']} | {scores['outcome']} | missed: {', '.join(missed) or 'none'}", flush=True)


if __name__ == "__main__":
    main()
