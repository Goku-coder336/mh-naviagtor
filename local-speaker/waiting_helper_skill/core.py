"""Shared logic for the Waiting Helper: the public feed, crisis rules and what to say.

Used by the standalone speaker (waiting_helper.py) and the OpenVoiceOS skill, so both behave the same.
Nothing here reads, asks for or stores anything about the person.
"""
from __future__ import annotations

import json
import os
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FEED_PATH = os.path.join(HERE, "feed.json")
FEED_URL = "https://raw.githubusercontent.com/Goku-coder336/mh-naviagtor/main/local-speaker/waiting_helper_skill/feed.json"
ITEM_KEYS = {"id", "title", "source", "tags", "minutes", "url", "audio", "script"}

CRISIS = ("You are not alone. If you are in danger or cannot keep yourself safe, call 999. "
          "Samaritans are free, any time, on 116 123. You can text SHOUT to 85258. "
          "For urgent help that is not an emergency, call NHS 111 and choose the mental health option.")
CRISIS_WORDS = ("help right now", "need help now", "unsafe", "not safe", "kill myself", "end it",
                "end my life", "hurt myself", "suicid", "emergency", "crisis")
STOP_WORDS = ("stop", "cancel", "quiet", "be quiet", "pause")
HELP = ("You can say: help me relax, play a podcast, a gentle activity, or what is new today. "
        "If you need help right now, say I need help now.")
NUMBERS = {"1": 0, "one": 0, "first": 0, "2": 1, "two": 1, "second": 1, "3": 2, "three": 2, "third": 2}


def is_crisis(text: str) -> bool:
    t = text.lower()
    return any(w in t for w in CRISIS_WORDS)


def load_feed(path: str = FEED_PATH) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        items = json.load(f)["items"]
    return [it for it in items if set(it) <= ITEM_KEYS and it.get("title") and it.get("tags")]


def refresh_feed(url: str = FEED_URL, path: str = FEED_PATH) -> bool:
    """Download the public feed. Only public content travels; nothing about the person is sent.
    The new feed is kept only if it is valid and holds no unexpected fields."""
    try:
        data = urllib.request.urlopen(url, timeout=10).read()
        items = json.loads(data)["items"]
        if not items or any(not set(it) <= ITEM_KEYS for it in items):
            return False
        tmp = path + ".new"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def source(it: dict) -> str:
    return it["source"].replace("Example: ", "")


def intro(it: dict) -> str:
    return (f"Here is {it['title']}, from {source(it)}, about {it['minutes']} minutes. "
            f"Say stop at any time. If you need help right now, Samaritans is 116 123.")


def find(items: list[dict], tag: str) -> dict | None:
    return next((it for it in items if tag in it["tags"]), None)


def menu_text(menu: list[dict]) -> str:
    names = ". ".join(f"{i + 1}, {it['title']}, from {source(it)}" for i, it in enumerate(menu))
    return f"There are {len(menu)} today. {names}. Say 1, 2 or 3."


def respond(utterance: str, items: list[dict], state: dict) -> dict:
    """Map one phrase to one action: {"say": text, "play": item or None, "stop": bool}."""
    u = utterance.lower().strip(" .!?")
    if is_crisis(u):
        return {"say": CRISIS, "play": None, "stop": True}
    if u in STOP_WORDS:
        return {"say": "", "play": None, "stop": True}
    pick = NUMBERS.get(u.replace("number ", ""))
    if pick is not None and state.get("menu") and pick < len(state["menu"]):
        it = state["menu"][pick]
        return {"say": intro(it), "play": it, "stop": True}
    if any(w in u for w in ("what", "new", "list", "options", "menu")):
        state["menu"] = items[:3]
        return {"say": menu_text(state["menu"]), "play": None, "stop": False}
    for tag in ("podcast", "move", "activity", "breathe", "worry", "learn", "relax", "calm", "sleep"):
        if tag in u:
            it = find(items, tag)
            if it:
                return {"say": intro(it), "play": it, "stop": True}
    if "help" in u:
        it = find(items, "relax")
        if it:
            return {"say": intro(it), "play": it, "stop": True}
    return {"say": HELP, "play": None, "stop": False}
