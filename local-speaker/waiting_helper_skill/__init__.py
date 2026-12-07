"""Waiting Helper as an OpenVoiceOS skill.

Install on an OpenVoiceOS device with:  pip install ./local-speaker
OpenVoiceOS does the listening and speaking on the device; this skill only chooses what to say from
the public feed. It never asks for or stores anything about the person.

The standalone speaker (waiting_helper.py) works without OpenVoiceOS, so the import is optional.
"""
try:
    from ovos_workshop.decorators import intent_handler
    from ovos_workshop.skills import OVOSSkill
except ImportError:  # OpenVoiceOS not installed: the standalone speaker still works
    OVOSSkill = None

if OVOSSkill is not None:
    from .core import CRISIS, HELP, find, intro, load_feed, menu_text, refresh_feed

    class WaitingHelperSkill(OVOSSkill):
        def initialize(self):
            refresh_feed()
            self.items = load_feed()
            self.menu = []
            self.playing = False

        def _play(self, item):
            if not item:
                self.speak(HELP)
                return
            self.playing = True
            self.speak(intro(item), wait=True)
            if self.playing and item.get("audio"):
                self.play_audio(item["audio"])
            elif self.playing:
                self.speak(item["script"])
            self.playing = False

        # Crisis is answered first, with numbers only. It never offers to dial.
        @intent_handler("crisis.intent")
        def handle_crisis(self, message):
            self.stop()
            self.speak(CRISIS)

        @intent_handler("relax.intent")
        def handle_relax(self, message):
            self._play(find(self.items, "relax"))

        @intent_handler("podcast.intent")
        def handle_podcast(self, message):
            self._play(find(self.items, "podcast"))

        @intent_handler("activity.intent")
        def handle_activity(self, message):
            self._play(find(self.items, "activity"))

        @intent_handler("whats_new.intent")
        def handle_whats_new(self, message):
            self.menu = self.items[:3]
            reply = self.get_response(menu_text(self.menu), num_retries=1)
            n = {"1": 0, "one": 0, "2": 1, "two": 1, "3": 2, "three": 2}.get((reply or "").lower().strip())
            if n is not None and n < len(self.menu):
                self._play(self.menu[n])

        def stop(self):
            self.playing = False
            self.stop_speaking() if hasattr(self, "stop_speaking") else None
            return True
