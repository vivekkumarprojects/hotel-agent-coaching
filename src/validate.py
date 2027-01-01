"""Checks that a quote given by the AI really was said in the call, and by whom."""
import re


def clean(text):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", text.lower().replace("'", "")).split())


def quote_is_real(quote, turns, speaker=None, min_words=3):
    """True if the words appear in the call. With speaker set, only that person's lines count."""
    q = clean(re.sub(r"^\s*(agent|customer)\s*:", "", quote, flags=re.I))
    if len(q.split()) < min_words:
        return False
    people = [speaker] if speaker else ["Agent", "Customer"]
    return any(q in clean(" ".join(t["text"] for t in turns if t["speaker"] == who)) for who in people)
