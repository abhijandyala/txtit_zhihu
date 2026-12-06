#!/usr/bin/env bash
# Card 6.8: your screen recording + the narration + the subtitles -> one 1080p MP4 under 100 MB.
#
#   scripts/make_video.sh RECORDING [zh|en]
#
# RECORDING is either
#   - a folder with scene-1.mov … scene-7.mov (one clip per scene, any length: each is fitted to its scene's time in
#     docs/video/scenes.json; a short clip holds its last frame, a long one is cut), or
#   - one .mov/.mp4 recorded in a single take while listening to docs/video/narration-zh.m4a.
# zh (default): Chinese voice-over, Chinese + English subtitles burned in.  en: English voice-over, English subtitles.
# Both versions also carry the Chinese and English subtitles as switchable tracks.
# Output: docs/video/out/bridge-demo-<lang>.mp4
set -euo pipefail
cd "$(dirname "$0")/.."
REC="${1:?usage: scripts/make_video.sh RECORDING_FOLDER_OR_FILE [zh|en]}"
LANG_V="${2:-zh}"
V=docs/video
OUT="$V/out/bridge-demo-$LANG_V.mp4"
LIMIT_MB=100
for f in "$V/scenes.json" "$V/narration-$LANG_V.m4a" "$V/subtitles-zh.srt" "$V/subtitles-en.srt" "$V/subtitles-zh-en.srt"; do
  [ -f "$f" ] || { echo "missing $f: run backend/.venv/bin/python scripts/video_narration.py first"; exit 1; }
done
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$V/out"

# scene lengths and the total, from scenes.json
read -r -a SECS <<<"$(python3 -c "import json;print(' '.join(str(s['seconds']) for s in json.load(open('$V/scenes.json'))['scenes']))")"
TOTAL=0; for s in "${SECS[@]}"; do TOTAL=$((TOTAL + s)); done
FIT="fps=30,scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0xF6F7F9,setsar=1,tpad=stop_mode=clone:stop_duration=600"
ENC=(-c:v libx264 -preset veryfast -crf 16 -pix_fmt yuv420p -an)

echo "1/3 fitting the recording to the ${TOTAL}s timeline"
if [ -d "$REC" ]; then
  : > "$TMP/list.txt"
  for i in "${!SECS[@]}"; do
    n=$((i + 1))
    clip="$(ls "$REC"/scene-$n.* 2>/dev/null | head -1 || true)"
    [ -n "$clip" ] || { echo "missing $REC/scene-$n.mov"; exit 1; }
    have="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$clip")"
    printf '   scene %s: %5.1fs recorded for a %ss slot%s\n' "$n" "$have" "${SECS[$i]}" \
      "$(python3 -c "print(' (cut)' if $have > ${SECS[$i]} + 0.5 else (' (last frame held)' if $have < ${SECS[$i]} - 0.5 else ''))")"
    ffmpeg -v error -y -i "$clip" -vf "$FIT" -t "${SECS[$i]}" "${ENC[@]}" "$TMP/scene-$n.mp4"
    echo "file '$TMP/scene-$n.mp4'" >> "$TMP/list.txt"
  done
  ffmpeg -v error -y -f concat -safe 0 -i "$TMP/list.txt" -c copy "$TMP/base.mp4"
else
  [ -f "$REC" ] || { echo "no such file or folder: $REC"; exit 1; }
  ffmpeg -v error -y -i "$REC" -vf "$FIT" -t "$TOTAL" "${ENC[@]}" "$TMP/base.mp4"
fi

echo "2/3 drawing the subtitles"
SRT="$V/subtitles-zh-en.srt"; [ "$LANG_V" = en ] && SRT="$V/subtitles-en.srt"
python3 scripts/video_subs.py "$SRT" "$TMP/subs" > "$TMP/cues.txt"
inputs=(); chain=""; prev="0:v"; k=0
while read -r png a b; do
  k=$((k + 1)); inputs+=(-i "$png")
  chain+="[$prev][$((k + 3)):v]overlay=x=0:y=H-h-56:enable='between(t,$a,$b)'[v$k];"
  prev="v$k"
done < "$TMP/cues.txt"
chain="${chain%;}"
echo "   $k subtitles"

encode() {  # $1 = crf
  ffmpeg -v error -y -i "$TMP/base.mp4" -i "$V/narration-$LANG_V.m4a" -i "$V/subtitles-zh.srt" -i "$V/subtitles-en.srt" \
    "${inputs[@]}" -filter_complex "$chain" -map "[$prev]" -map 1:a -map 2:s -map 3:s \
    -c:v libx264 -preset slow -crf "$1" -maxrate 4500k -bufsize 9000k -pix_fmt yuv420p -r 30 \
    -c:a aac -b:a 160k -c:s mov_text \
    -metadata:s:a:0 language="$([ "$LANG_V" = en ] && echo eng || echo chi)" \
    -metadata:s:s:0 language=chi -metadata:s:s:0 title="中文" -metadata:s:s:1 language=eng -metadata:s:s:1 title="English" \
    -metadata title="Bridge出海 · demo" -t "$TOTAL" -movflags +faststart "$OUT"
}
echo "3/3 encoding"
encode 21
size_mb=$(( $(stat -f%z "$OUT") / 1048576 ))
if [ "$size_mb" -ge "$LIMIT_MB" ]; then echo "   ${size_mb} MB: re-encoding smaller"; encode 27; size_mb=$(( $(stat -f%z "$OUT") / 1048576 )); fi
echo
ffprobe -v error -show_entries stream=codec_type,codec_name,width,height:format=duration -of compact=p=0 "$OUT" | sed 's/^/   /'
echo "done: $OUT (${size_mb} MB, limit ${LIMIT_MB} MB)"
[ "$size_mb" -lt "$LIMIT_MB" ]
