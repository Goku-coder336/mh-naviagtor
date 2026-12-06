"""Waiting Helper: an open, local voice speaker for Navigator's public while-you-wait content.

Runs on a Raspberry Pi, a laptop or a clinic PC. No cloud: speech is recognised with Vosk and
spoken with Piper or espeak-ng, all on the device. It never asks for or stores a name, a condition
or a health record. Crisis phrases are answered first, with numbers only, and it never dials.

Run:
  python3 waiting_helper.py              type phrases (works anywhere, for testing)
  python3 waiting_helper.py --voice      microphone + speaker (needs vosk, sounddevice and a Vosk model)
  python3 waiting_helper.py --refresh    update feed.json from the public Navigator feed first
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FEED_PATH = os.path.join(HERE, "feed.json")
FEED_URL = "https://raw.githubusercontent.com/Goku-coder336/mh-naviagtor/main/local-speaker/feed.json"

CRISIS = ("You are not alone. If you are in danger or cannot keep yourself safe, call 999. "
          "Samaritans are free, any time, on 116 123. You can text SHOUT to 85258. "
          "For urgent help that is not an emergency, call NHS 111 and choose the mental health option.")
CRISIS_WORDS = ("help right now", "need help now", "unsafe", "not safe", "kill myself", "end it",
                "end my life", "hurt myself", "suicid", "emergency", "crisis")
WAKE = "waiting helper"


def load_feed(path: str = FEED_PATH) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)["items"]


def refresh_feed(url: str = FEED_URL, path: str = FEED_PATH) -> bool:
    """Download the public feed. Only public content travels; nothing is sent about the user."""
    try:
        data = urllib.request.urlopen(url, timeout=10).read()
        json.loads(data)["items"]
        with open(path, "wb") as f:
            f.write(data)
        return True
    except Exception:
        return False


def respond(utterance: str, items: list[dict], state: dict) -> dict:
    """Map a phrase to one action. Returns {"say": text, "play": item or None}."""
    u = utterance.lower().strip()
    if any(w in u for w in CRISIS_WORDS):
        return {"say": CRISIS, "play": None}
    if u in ("stop", "cancel", "quiet"):
        return {"say": "Stopped.", "play": None}
    if u in ("1", "one", "2", "two", "3", "three") and state.get("menu"):
        n = {"1": 0, "one": 0, "2": 1, "two": 1, "3": 2, "three": 2}[u]
        if n < len(state["menu"]):
            return _play(state["menu"][n])
    if "what" in u or "new" in u or "list" in u or "options" in u:
        state["menu"] = items[:3]
        names = ". ".join(f"{i + 1}, {it['title']}, from {_src(it)}" for i, it in enumerate(state["menu"]))
        return {"say": f"There are {len(state['menu'])} today. {names}. Say 1, 2 or 3.", "play": None}
    for tag in ("podcast", "move", "activity", "breathe", "worry", "learn", "relax", "calm"):
        if tag in u:
            item = next((it for it in items if tag in it["tags"]), None)
            if item:
                return _play(item)
    if "help" in u:
        return _play(next(it for it in items if "relax" in it["tags"]))
    return {"say": "You can say: help me relax, play a podcast, or what is new today. "
                   "If you need help right now, say I need help now.", "play": None}


def _src(it: dict) -> str:
    return it["source"].replace("Example: ", "")


def _play(it: dict) -> dict:
    return {"say": f"Here is {it['title']}, from {_src(it)}, about {it['minutes']} minutes. "
                   f"Say stop at any time. If you need help right now, Samaritans is 116 123.",
            "play": it}


def speak(text: str) -> None:
    """Offline text to speech: Piper if installed, else espeak-ng, else print."""
    print(f"SPEAKER: {text}")
    voice = os.environ.get("PIPER_VOICE")
    if shutil.which("piper") and voice and shutil.which("aplay"):
        p = subprocess.Popen(["piper", "--model", voice, "--output-raw"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        a = subprocess.Popen(["aplay", "-q", "-r", "22050", "-f", "S16_LE", "-t", "raw", "-"], stdin=p.stdout)
        p.communicate(text.encode())
        a.wait()
    elif shutil.which("espeak-ng"):
        subprocess.run(["espeak-ng", "-v", "en-gb", text])


def play(item: dict) -> None:
    if item.get("audio") and shutil.which("mpv"):
        subprocess.run(["mpv", "--no-video", "--really-quiet", item["audio"]])
    else:
        speak(item["script"])


def listen_voice():
    """Offline speech recognition with Vosk. Yields phrases heard after the wake words."""
    import queue
    import sounddevice as sd
    from vosk import KaldiRecognizer, Model
    model = Model(os.environ.get("VOSK_MODEL", os.path.join(HERE, "model")))
    rec, q = KaldiRecognizer(model, 16000), queue.Queue()
    with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype="int16", channels=1,
                           callback=lambda d, *_: q.put(bytes(d))):
        print(f'Listening. Say "{WAKE}" then a phrase.')
        while True:
            if rec.AcceptWaveform(q.get()):
                text = json.loads(rec.Result()).get("text", "")
                if any(w in text for w in CRISIS_WORDS):
                    yield text                      # crisis needs no wake words
                elif text.startswith(WAKE):
                    yield text[len(WAKE):].strip() or "options"


def listen_typed():
    print('Type a phrase, for example "help me relax" (Ctrl+C to quit).')
    while True:
        try:
            yield input("> ")
        except (EOFError, KeyboardInterrupt):
            return


def main(argv: list[str]) -> None:
    if "--refresh" in argv:
        print("Feed updated." if refresh_feed() else "Could not update; using the saved feed.")
    items, state = load_feed(), {}
    for phrase in (listen_voice() if "--voice" in argv else listen_typed()):
        out = respond(phrase, items, state)
        speak(out["say"])
        if out["play"]:
            play(out["play"])


if __name__ == "__main__":
    main(sys.argv[1:])
