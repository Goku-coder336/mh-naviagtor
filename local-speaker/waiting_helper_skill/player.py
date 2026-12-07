"""Offline audio for the standalone speaker. Everything runs on the device and can be stopped mid-way."""
from __future__ import annotations

import os
import shutil
import subprocess
import threading


class Player:
    def __init__(self, printer=print):
        self.procs: list[subprocess.Popen] = []
        self.lock = threading.Lock()
        self.print = printer
        self.voice = os.environ.get("PIPER_VOICE")

    def _tts_cmd(self):
        if shutil.which("piper") and self.voice and shutil.which("aplay"):
            return "piper"
        if shutil.which("espeak-ng"):
            return "espeak-ng"
        return None

    def say(self, text: str, wait: bool = True) -> None:
        if not text:
            return
        self.print(f"SPEAKER: {text}")
        kind = self._tts_cmd()
        if kind == "piper":
            p = subprocess.Popen(["piper", "--model", self.voice, "--output-raw"],
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            a = subprocess.Popen(["aplay", "-q", "-r", "22050", "-f", "S16_LE", "-t", "raw", "-"], stdin=p.stdout)
            self._track(p, a)
            p.stdin.write(text.encode())
            p.stdin.close()
            if wait:
                a.wait()
        elif kind == "espeak-ng":
            p = subprocess.Popen(["espeak-ng", "-v", "en-gb", text])
            self._track(p)
            if wait:
                p.wait()

    def play(self, item: dict, wait: bool = True) -> None:
        """Play the item's audio if it has one and mpv is installed, otherwise read its script."""
        if item.get("audio") and shutil.which("mpv"):
            p = subprocess.Popen(["mpv", "--no-video", "--really-quiet", item["audio"]])
            self._track(p)
            if wait:
                p.wait()
        else:
            self.say(item["script"], wait)

    def start(self, intro: str, item: dict) -> threading.Thread:
        """Intro then item, in the background, so 'stop' can still be heard."""
        t = threading.Thread(target=lambda: (self.say(intro), self.play(item)), daemon=True)
        t.start()
        return t

    def stop(self) -> None:
        with self.lock:
            for p in self.procs:
                if p.poll() is None:
                    p.terminate()
            self.procs.clear()

    def _track(self, *procs):
        with self.lock:
            self.procs = [p for p in self.procs if p.poll() is None] + list(procs)
