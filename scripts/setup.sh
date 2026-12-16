#!/bin/sh
# One-time setup per fresh machine: TTS library + voice model (~350 MB from GitHub releases).
set -e
pip install --break-system-packages -q kokoro-onnx soundfile numpy pillow
mkdir -p "${KOKORO_DIR:-/home/claude/tts}"
cd "${KOKORO_DIR:-/home/claude/tts}"
[ -s kokoro.onnx ] || curl -sL -o kokoro.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
[ -s voices.bin ]  || curl -sL -o voices.bin  https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
which ffmpeg >/dev/null
echo "setup ok"
