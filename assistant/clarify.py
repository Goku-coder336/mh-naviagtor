"""Plain rules for clarifying questions: one at a time, at most two per conversation.

Each question offers short choices. The person's answer is stored in the conversation state
(area, service_type, age_group) and used as a filter when searching.
"""
from __future__ import annotations

import re

MAX_QUESTIONS = 2

SERVICE_TYPES = {
    "mental health": ("mental", "anxiety", "depress", "therapy", "therapies", "counselling", "talking"),
    "GP": ("gp", "doctor", "surgery", "register"),
    "housing": ("housing", "home", "homeless", "rent", "council house", "evict"),
    "social care": ("care", "carer", "social care", "disabled", "disability"),
    "benefits": ("benefit", "money", "universal credit", "pip", "council tax"),
}
AGE_GROUPS = {
    "under 18": ("child", "children", "teen", "teenager", "school", "under 18", "young person", "son", "daughter", "kid"),
    "18 to 25": ("student", "university", "18 to 25", "young adult"),
    "adult": ("adult", "over 18", "myself", "work"),
    "older adult": ("older", "elderly", "pension", "retired", "over 65"),
}
LOCAL_WORDS = ("near me", "nearby", "local", "my area", "in my town", "around here", "council")

QUESTIONS = {
    "service_type": ("What kind of service is this about?", list(SERVICE_TYPES)),
    "area": ("Which council or NHS area are you in? A town or council name is enough. "
             "Please do not share your address.", ["Reading", "West Berkshire", "Wokingham", "Skip"]),
    "age_group": ("Who is the service for?", list(AGE_GROUPS)),
}


def guess(table: dict, text: str) -> str | None:
    t = f" {text.lower()} "
    for name, hints in table.items():
        if any(re.search(rf"\b{re.escape(h)}", t) for h in hints):
            return name
    return None


def fill_from_text(state: dict, text: str) -> None:
    """Take any service type or age group the person already said, so we do not ask again."""
    if not state.get("service_type"):
        state["service_type"] = guess(SERVICE_TYPES, text)
    if not state.get("age_group"):
        state["age_group"] = guess(AGE_GROUPS, text)


def next_question(state: dict, question: str) -> tuple[str, str, list[str]] | None:
    """Return (slot, question, choices) for the single next question, or None to search now."""
    if state.get("asked", 0) >= MAX_QUESTIONS:
        return None
    q = question.lower()
    needed = []
    if not state.get("service_type"):
        needed.append("service_type")
    if not state.get("area") and any(w in q for w in LOCAL_WORDS):
        needed.append("area")
    if not state.get("age_group") and state.get("service_type") in ("mental health", "social care"):
        needed.append("age_group")
    for slot in needed:
        if slot not in state.get("asked_slots", []):
            text, choices = QUESTIONS[slot]
            return slot, text, choices
    return None


def record_question(state: dict, slot: str) -> None:
    state["asked"] = state.get("asked", 0) + 1
    state.setdefault("asked_slots", []).append(slot)
    state["pending"] = slot


def record_answer(state: dict, answer: str) -> None:
    slot = state.pop("pending", None)
    if not slot:
        return
    a = answer.strip()
    if a.lower() in ("skip", "not sure", "don't know", "dont know", ""):
        state[slot] = None
    elif slot == "service_type":
        state[slot] = a if a in SERVICE_TYPES else (guess(SERVICE_TYPES, a) or a.lower())
    elif slot == "age_group":
        state[slot] = a if a in AGE_GROUPS else (guess(AGE_GROUPS, a) or a.lower())
    else:
        state[slot] = a
