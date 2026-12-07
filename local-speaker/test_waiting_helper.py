import json
import os
import shutil
import subprocess
import sys

import pytest

from waiting_helper import run_room
from waiting_helper_skill.core import CRISIS, FEED_PATH, ITEM_KEYS, load_feed, respond
from waiting_helper_skill.player import Player

ITEMS = load_feed()
HERE = os.path.dirname(os.path.abspath(__file__))


def test_crisis_first_stops_and_never_plays():
    for p in ("I need help now", "I feel unsafe", "this is an emergency", "i am in crisis"):
        out = respond(p, ITEMS, {})
        assert out["say"] == CRISIS and out["play"] is None and out["stop"]


def test_relax_podcast_activity_menu_and_choice():
    assert "relax" in respond("help me relax", ITEMS, {})["play"]["tags"]
    assert "podcast" in respond("play a podcast", ITEMS, {})["play"]["tags"]
    assert "activity" in respond("a gentle activity", ITEMS, {})["play"]["tags"]
    st = {}
    assert "Say 1, 2 or 3" in respond("what is new today", ITEMS, st)["say"]
    assert respond("number two", ITEMS, st)["play"]["id"] == ITEMS[1]["id"]
    assert respond("two", ITEMS, {})["play"] is None          # no menu yet: no guess


def test_stop_and_unknown():
    assert respond("stop", ITEMS, {}) == {"say": "", "play": None, "stop": True}
    out = respond("banana", ITEMS, {})
    assert "I need help now" in out["say"] and not out["stop"]


def test_every_play_mentions_samaritans():
    for p in ("help me relax", "play a podcast", "a gentle activity"):
        assert "116 123" in respond(p, ITEMS, {})["say"]


def test_feed_has_only_public_fields():
    raw = json.load(open(FEED_PATH))
    assert {k for it in raw["items"] for k in it} <= ITEM_KEYS


def test_bad_feed_items_are_dropped(tmp_path):
    f = tmp_path / "feed.json"
    f.write_text(json.dumps({"items": ITEMS + [{"title": "x", "tags": ["relax"], "name": "a person"}]}))
    assert len(load_feed(str(f))) == len(ITEMS)


def test_room_mode_says_crisis_line_and_every_item():
    said = []
    p = Player(printer=said.append)
    p._tts_cmd = lambda: None
    run_room(ITEMS, p, pause=0, rounds=1)
    text = " ".join(said)
    assert "116 123" in text and all(it["title"] in text for it in ITEMS)


def test_player_stop_kills_audio():
    if not shutil.which("sleep"):
        pytest.skip("no sleep binary")
    p = Player(printer=lambda *_: None)
    proc = subprocess.Popen(["sleep", "30"])
    p._track(proc)
    p.stop()
    assert proc.wait(timeout=5) is not None


def test_typed_session_end_to_end():
    out = subprocess.run([sys.executable, "waiting_helper.py"], cwd=HERE, capture_output=True, text=True,
                         input="help me relax\nI feel unsafe\n", timeout=30, env={**os.environ, "PATH": "/usr/bin:/bin"})
    assert "Breathing exercise" in out.stdout and "116 123" in out.stdout
