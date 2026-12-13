#!/usr/bin/env bash
# 下载离线中文语音合成模型（MeloTTS 中英文模型，sherpa-onnx 格式），并加入本教程需要的额外词条。
# 用法：bash setup_tts.sh [安装目录，默认 ./models]
set -euo pipefail
DEST="${1:-./models}"
URL="https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-melo-tts-zh_en.tar.bz2"
mkdir -p "$DEST"
if [ ! -d "$DEST/vits-melo-tts-zh_en" ]; then
  echo "下载语音模型（约 160MB）……"
  curl -fL "$URL" -o "$DEST/vits-melo-tts-zh_en.tar.bz2"
  tar xjf "$DEST/vits-melo-tts-zh_en.tar.bz2" -C "$DEST"
  rm "$DEST/vits-melo-tts-zh_en.tar.bz2"
fi
# 模型自带的词典里没有 Redis 这类技术词，没有的话会被逐个字母念出来
LEX="$DEST/vits-melo-tts-zh_en/lexicon.txt"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
while IFS= read -r line; do
  word="${line%% *}"
  grep -q "^$word " "$LEX" || echo "$line" >> "$LEX"
done < "$SCRIPT_DIR/extra_lexicon.txt"
echo "完成。生成视频前请设置：export TTS_MODEL_DIR=$(cd "$DEST/vits-melo-tts-zh_en" && pwd)"
