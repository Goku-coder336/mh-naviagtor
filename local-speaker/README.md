# Waiting Helper: local speaker

An open-source voice speaker for Navigator's while-you-wait content. It runs on a device at home or in a clinic waiting room, fully offline: no Amazon, no Google, no account.

## What it does
- "Waiting helper, help me relax": plays a short calming programme.
- "Waiting helper, play a podcast" or "...what is new today" (then "1", "2" or "3").
- "I need help now", "I feel unsafe", "emergency": reads the crisis numbers straight away, with no wake words and no chat. It never dials.
- "Stop" at any time.

## What it never does
- Ask for or store a name, a condition or a health record.
- Send anything off the device. The only network use is the optional `--refresh`, which downloads the public `feed.json`.
- Diagnose or give medical advice.

Tell people to say "help me relax", not the name of their condition.

## Run it
```bash
python3 waiting_helper.py                # type phrases (testing)
python3 -m pytest -q                     # tests
```

## On a Raspberry Pi with a microphone and speaker
```bash
sudo apt install espeak-ng mpv
pip install vosk sounddevice
# download a small English Vosk model (about 40 MB) from alphacephei.com/vosk/models,
# unzip it next to this file as ./model
python3 waiting_helper.py --refresh --voice
```
For a more natural voice, install Piper and set `PIPER_VOICE` to an English (en_GB) voice model file.

## The content feed
`feed.json` is the single list of public content, the same for everyone. The Navigator page and this speaker read the same list. Items marked "Example" must be replaced with each organisation's own content and link before real use.

## Later
The same `respond()` function can be packaged as an OpenVoiceOS or Home Assistant voice skill.
