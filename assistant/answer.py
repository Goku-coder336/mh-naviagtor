"""Build replies only from matched source rows. No model, no generated facts.

Order every turn: crisis check, then a clarifying question (if the rules need one and fewer
than two have been asked), then a search of the fixed list, then an answer built from the
rows found, or a plain "no source found".
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import clarify
from .retrieval import is_usable, search

BANNER = ("Prototype. Not a live NHS service. Not clinically reviewed. "
          "Answers come only from a fixed list of public pages.")

CRISIS_WORDS = ("suicid", "kill myself", "end my life", "end it all", "want to die", "self harm", "self-harm",
                "hurt myself", "harm myself", "cutting myself", "overdose", "not safe", "unsafe",
                "in danger", "emergency", "can't go on", "cant go on", "no reason to live")
CRISIS = ("If you are in danger or might act on thoughts of harming yourself, please get help now:\n"
          "- Call Samaritans free on 116 123, any time\n"
          "- Text SHOUT to 85258\n"
          "- Call NHS 111 and choose option 2 for mental health\n"
          "- In an emergency, call 999")
NO_SOURCE = ("I could not find this in the list of checked pages I can use, so I cannot answer it. "
             "You can ask NHS 111 online (111.nhs.uk) or your GP surgery.")
INTRO = "These checked public pages match your question:"
NOTE = "I can only point you to these pages. I cannot tell you whether a service is right for you."


@dataclass
class Reply:
    kind: str                      # "crisis" | "question" | "answer" | "no_source"
    text: str
    choices: list[str] = field(default_factory=list)
    sources: list[dict] = field(default_factory=list)


def is_crisis(text: str) -> bool:
    t = re.sub(r"\s+", " ", text.lower())
    return any(w in t for w in CRISIS_WORDS)


def source_line(row: dict) -> str:
    return f"{row['publisher']}: {row['title']}\n{row['url']}\nLast checked: {row['last_checked']}"


def build_answer(rows: list[dict]) -> Reply:
    rows = [r for r in rows if is_usable(r)]
    if not rows:
        return Reply("no_source", NO_SOURCE)
    body = "\n\n".join(source_line(r) for r in rows)
    return Reply("answer", f"{INTRO}\n\n{body}\n\n{NOTE}", sources=rows)


def respond(message: str, state: dict, rows: list[dict] | None = None) -> Reply:
    """One turn of the conversation. `state` is kept between turns by the caller."""
    if is_crisis(message):
        return Reply("crisis", CRISIS)
    if state.get("pending"):
        clarify.record_answer(state, message)
        question = state.get("question", "")
    else:
        question = message
        for k in ("service_type", "area", "age_group", "asked_slots"):
            state.pop(k, None)
        state["question"] = question
        clarify.fill_from_text(state, question)
    nxt = clarify.next_question(state, question)
    if nxt:
        slot, text, choices = nxt
        clarify.record_question(state, slot)
        return Reply("question", text, choices=choices)
    found = search(question, area=state.get("area"), service_type=state.get("service_type"),
                   age_group=state.get("age_group"), rows=rows)
    return build_answer(found.rows)
