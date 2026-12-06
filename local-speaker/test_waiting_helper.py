import json
import os

from waiting_helper import CRISIS, FEED_PATH, load_feed, respond

ITEMS = load_feed()


def test_crisis_first_no_play():
    for p in ("I need help now", "I feel unsafe", "this is an emergency"):
        out = respond(p, ITEMS, {})
        assert out["say"] == CRISIS and out["play"] is None


def test_relax_and_podcast_and_menu():
    assert "relax" in respond("help me relax", ITEMS, {})["play"]["tags"]
    assert "podcast" in respond("play a podcast", ITEMS, {})["play"]["tags"]
    st = {}
    assert "Say 1, 2 or 3" in respond("what is new today", ITEMS, st)["say"]
    assert respond("2", ITEMS, st)["play"]["id"] == ITEMS[1]["id"]


def test_every_play_mentions_samaritans_and_unknown_gives_help():
    assert "116 123" in respond("help me relax", ITEMS, {})["say"]
    assert "I need help now" in respond("banana", ITEMS, {})["say"]


def test_feed_has_no_personal_fields():
    raw = json.load(open(FEED_PATH))
    keys = {k for it in raw["items"] for k in it}
    assert keys <= {"id", "title", "source", "tags", "minutes", "url", "audio", "script"}
