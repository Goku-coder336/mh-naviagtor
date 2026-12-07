# Waiting Helper: open, offline speaker

A voice speaker for Navigator's public while-you-wait content. It runs on a device at home or in a clinic waiting room, fully offline: no Amazon, no Google, no account, no personal data.

## What people can say
| Say | It does |
|---|---|
| "Waiting helper, help me relax" | Plays a short calming programme |
| "Waiting helper, play a podcast" | Plays a podcast |
| "Waiting helper, a gentle activity" | Plays a movement session |
| "Waiting helper, what is new today" then "two" | Reads 3 options, plays the one chosen |
| "I need help now", "I feel unsafe", "emergency" | Stops anything playing and reads 999, Samaritans 116 123, SHOUT 85258 and NHS 111. Works without the wake words. Never dials. |
| "Stop" | Stops straight away, even mid-programme |

Tell people to say "help me relax", not the name of their condition.

## Three ways to run it
1. **Home speaker** (Raspberry Pi 4 or 5, USB microphone, speaker): `bash install-pi.sh`. Installs everything, downloads the offline speech model once, and starts on boot.
2. **Waiting-room speaker** (no microphone, plays the public list on a loop with the crisis line each round): `bash install-pi.sh --room`.
3. **OpenVoiceOS device**: `pip install ./local-speaker` on the device. The skill appears as `waiting-helper.goku-coder336` and uses OpenVoiceOS's own wake word, speech and voice. On OpenVoiceOS the crisis phrases need the device's wake word first.

To try it on any computer without a microphone: `python3 waiting_helper.py` and type the phrases.

## Privacy by design
- No microphone at all in waiting-room mode.
- In home mode, speech is recognised on the device (Vosk) and spoken on the device (Piper or espeak-ng). Nothing is recorded or sent.
- The only network use is downloading the public `feed.json`. A new feed is rejected if any item has a field outside the public list (title, source, tags, minutes, link, audio, script).
- It never asks for a name, a condition or a health record, and never diagnoses or advises.

## The content feed
`waiting_helper_skill/feed.json` is the one list of public content, the same for everyone. Items marked "Example" must be replaced with each organisation's own content and link before real use. Add audio by putting a link in `audio`; without one, the speaker reads the `script`.

## Files
- `waiting_helper.py`: standalone speaker (typed, voice and room modes)
- `waiting_helper_skill/core.py`: shared rules (crisis first, what to say)
- `waiting_helper_skill/player.py`: offline audio that can be stopped mid-way
- `waiting_helper_skill/__init__.py` and `locale/`: the OpenVoiceOS skill
- `install-pi.sh`, `waiting-helper.service`: one-command setup and start on boot
- `test_waiting_helper.py`: `python3 -m pytest -q`

## Not tested yet
On real hardware with a microphone and speaker. The logic, the room mode, stopping mid-way and the OpenVoiceOS skill loading are tested in software.
