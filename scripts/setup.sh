#!/bin/sh
# One-time setup per fresh machine: TTS library + voice model (~350 MB from GitHub releases).
set -e
pip install --break-system-packages -q kokoro-onnx soundfile numpy pillow
mkdir -p "${KOKORO_DIR:-/home/claude/tts}"
cd "${KOKORO_DIR:-/home/claude/tts}"
[ -s kokoro.onnx ] || curl -sL -o kokoro.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
[ -s voices.bin ]  || curl -sL -o voices.bin  https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
# natural male Hindi voice (Piper "pratham") for Hindi reels
pip install --break-system-packages -q piper-tts scipy
mkdir -p /home/claude/hitts && cd /home/claude/hitts
[ -d vits-piper-hi_IN-pratham-medium ] || (curl -sL -o p.tar.bz2 https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-piper-hi_IN-pratham-medium.tar.bz2 && tar xjf p.tar.bz2 && rm p.tar.bz2)
which ffmpeg >/dev/null
echo "setup ok"
