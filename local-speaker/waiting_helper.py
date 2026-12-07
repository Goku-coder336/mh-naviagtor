"""Waiting Helper: open, offline speaker for Navigator's public while-you-wait content.

Modes:
  python3 waiting_helper.py               type phrases (testing, works anywhere)
  python3 waiting_helper.py --voice       microphone and speaker, offline (Vosk + Piper or espeak-ng)
  python3 waiting_helper.py --room        waiting-room mode: no microphone, plays the public list on a loop
  add --refresh to update the public feed first

Crisis phrases are answered first with numbers only, with or without the wake words. It never dials.
It never asks for, hears on purpose or stores a name, a condition or a health record.
"""
from __future__ import annotations

import json
import os
import queue
import sys
import time

from waiting_helper_skill.core import CRISIS, is_crisis, load_feed, refresh_feed, respond, source
from waiting_helper_skill.player import Player

HERE = os.path.dirname(os.path.abspath(__file__))
WAKE = ("waiting helper", "hey helper")


def heard_phrases_voice():
    """Offline speech recognition. Yields phrases after a wake word, and any crisis phrase."""
    import sounddevice as sd
    from vosk import KaldiRecognizer, Model
    model = Model(os.environ.get("VOSK_MODEL", os.path.join(HERE, "model")))
    rec, q = KaldiRecognizer(model, 16000), queue.Queue()
    with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype="int16", channels=1,
                           callback=lambda d, *_: q.put(bytes(d))):
        print('Listening. Say "waiting helper" and then a phrase.')
        awake_until = 0.0
        while True:
            if not rec.AcceptWaveform(q.get()):
                continue
            text = json.loads(rec.Result()).get("text", "").strip()
            if not text:
                continue
            wake = next((w for w in WAKE if text.startswith(w)), None)
            if is_crisis(text) or text in ("stop", "cancel", "quiet"):
                yield text
            elif wake:
                rest = text[len(wake):].strip()
                awake_until = time.time() + 8
                yield rest or "options"
            elif time.time() < awake_until:     # a short follow-up such as "two" after the menu
                yield text


def heard_phrases_typed():
    print('Type a phrase, for example "help me relax". Ctrl+C to quit.')
    while True:
        try:
            yield input("> ")
        except (EOFError, KeyboardInterrupt):
            return


def run_room(items, player, pause: int = 20, rounds: int = 0) -> None:
    """Waiting-room mode: no microphone. Plays each public item in turn, with the crisis line each round."""
    n = 0
    while rounds == 0 or n < rounds:
        player.say("Welcome. While you wait, here are some short programmes. " + CRISIS)
        for it in items:
            player.say(f"Next: {it['title']}, from {source(it)}.")
            player.play(it)
            time.sleep(pause)
        n += 1


def main(argv: list[str]) -> None:
    if "--refresh" in argv:
        print("Feed updated." if refresh_feed() else "Could not update; using the saved feed.")
    items, state, player = load_feed(), {}, Player()
    if "--room" in argv:
        run_room(items, player)
        return
    voice = "--voice" in argv
    for phrase in (heard_phrases_voice() if voice else heard_phrases_typed()):
        out = respond(phrase, items, state)
        if out["stop"]:
            player.stop()
        if out["play"]:
            if voice:
                player.start(out["say"], out["play"])   # keeps listening so "stop" works
            else:
                player.say(out["say"])
                player.play(out["play"])
        else:
            player.say(out["say"])


if __name__ == "__main__":
    main(sys.argv[1:])
