"""Finds exact phrases in the agent's lines. Used where code is more reliable than AI."""
import re

CANCEL = re.compile(r"(need|want|like|going|calling|wondering|see if|able|inquire|trying)\b[^.?!]{0,60}\b(cancel|cancelling|canceling|counsel)\b"
                    r"|(possible|able|like) to (get a )?refund|qualify for a (cancellation )?refund", re.I)


def customer_asked_first(quote, turns, topics):
    """True if the quote is about something the customer had already brought up."""
    mine = next((i for i, t in enumerate(turns) if t["speaker"] == "Agent" and quote[:60] in t["text"]), len(turns))
    before = " ".join(t["text"] for t in turns[:mine] if t["speaker"] == "Customer")
    return any(re.search(x, quote, re.I) and re.search(x, before, re.I) for x in topics)


def find_phrase(pattern, turns, asked_topics=()):
    """Returns the agent's words around the first match, or an empty string."""
    for t in turns:
        if t["speaker"] != "Agent":
            continue
        for m in re.finditer(pattern, t["text"].replace("\u2019", "'"), re.I):
            quote = around(t["text"], m.start(), m.end())
            if not customer_asked_first(quote, turns, asked_topics):
                return quote
    return ""


def already_told(check, turns):
    """True if the customer gave the answer without being asked, so the agent had no need to ask."""
    pattern = check.get("skip_if_customer_said")
    return bool(pattern) and any(t["speaker"] == "Customer" and re.search(pattern, t["text"], re.I) for t in turns)


def around(text, start, end, margin=70):
    """The sentence holding the match, kept short."""
    left = max(text.rfind(p, 0, start) for p in ".?!") + 1
    ends = [i for i in (text.find(p, end) for p in ".?!") if i >= 0]
    right = min(ends) + 1 if ends else len(text)
    if start - left > margin:
        left = text.rfind(" ", 0, start - margin) + 1
    if right - end > margin:
        cut = text.find(" ", end + margin)
        right = cut if cut >= 0 else right
    return text[left:right].strip()


def wants_to_cancel(turns):
    """True if the customer talks about cancelling or a refund in their first few lines."""
    first = [t["text"] for t in turns if t["speaker"] == "Customer"][:4]
    return any(CANCEL.search(x) and not re.search(r"\b(do|would|should|will) i (need|have) to cancel|without cancel", x, re.I)
               for x in first)
