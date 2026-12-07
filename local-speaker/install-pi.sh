#!/usr/bin/env bash
# One-command setup for the Waiting Helper on a Raspberry Pi (Raspberry Pi OS) or any Debian/Ubuntu machine.
# Usage:  bash install-pi.sh            home speaker (microphone, wake words)
#         bash install-pi.sh --room     waiting-room speaker (no microphone, plays on a loop)
set -euo pipefail

MODE="--voice"
[ "${1:-}" = "--room" ] && MODE="--room"
DIR="$(cd "$(dirname "$0")" && pwd)"
MODEL_URL="https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"

echo "1/5 System packages"
sudo apt-get update -qq
sudo apt-get install -y -qq python3-venv espeak-ng mpv alsa-utils unzip curl libportaudio2

echo "2/5 Python environment"
python3 -m venv "$DIR/.venv"
"$DIR/.venv/bin/pip" install -q --upgrade pip
"$DIR/.venv/bin/pip" install -q vosk sounddevice

if [ "$MODE" = "--voice" ] && [ ! -d "$DIR/model" ]; then
  echo "3/5 Offline speech model (about 40 MB, downloaded once)"
  curl -sSL -o /tmp/vosk-model.zip "$MODEL_URL"
  unzip -q /tmp/vosk-model.zip -d "$DIR"
  mv "$DIR"/vosk-model-small-en-us-* "$DIR/model"
  rm -f /tmp/vosk-model.zip
else
  echo "3/5 Speech model not needed or already there"
fi

echo "4/5 Start on boot"
sed -e "s#__DIR__#$DIR#g" -e "s#__MODE__#$MODE#g" -e "s#__USER__#$USER#g" \
  "$DIR/waiting-helper.service" | sudo tee /etc/systemd/system/waiting-helper.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable --now waiting-helper

echo "5/5 Done. Check it with:  systemctl status waiting-helper"
echo "Say: \"Waiting helper, help me relax\". Stop it with: sudo systemctl stop waiting-helper"
