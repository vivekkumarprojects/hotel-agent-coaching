"""Checks that a quote given by the AI really was said in the call."""
import re


def clean(text):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower().replace("'", "")).split())


def quote_is_real(quote, turns):
    q = clean(re.sub(r"^\s*(agent|customer)\s*:", "", quote, flags=re.I))
    if len(q.split()) < 2:
        return False
    texts = [t["text"] for t in turns]
    texts += [" ".join(t["text"] for t in turns if t["speaker"] == who) for who in ("Agent", "Customer")]
    return any(q in clean(t) for t in texts)
