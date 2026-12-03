#!/bin/bash
# Run from a production directory. hi/ contains native SeedVR2 output.
# Crop coordinates are measured on a 2048 square before inference. Only
# green margins may be skipped. This restores the exact transparent canvas.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
id=${1:?clip ID}
x=${2:-0}; y=${3:-0}
mkdir -p bin ready tmp inspect
for f in matte light composite grade; do
  if [[ ! -x bin/$f || "$here/$f.cpp" -nt bin/$f || "$here/edge.inc" -nt bin/$f ]]; then
    clang++ -std=c++17 -O3 "$here/$f.cpp" -o bin/$f
  fi
done
if [[ ! -x bin/movie || "$here/movie.swift" -nt bin/movie ]]; then
  swiftc -O "$here/movie.swift" -o bin/movie
fi
film="hi/$id.mp4"
read w h n <<<"$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height,nb_frames -of csv=p=0 "$film" | tr , ' ')"
(( x>=0 && y>=0 && w+x<=2048 && h+y<=2048 ))
work=$(mktemp -d tmp/frame.XXXXXX)
trap 'rm -rf "$work"' EXIT
raw="$work/movie.bgra"
source="raw/${4:-$id}.mp4"
side=$(ffprobe -v error -select_streams v:0 -show_entries stream=width -of csv=p=0 "$source")
ffmpeg -v error -i "$source" -an -pix_fmt rgb24 -f rawvideo - |
  bin/matte "$side" "$side" p |
  ffmpeg -v error -f rawvideo -pix_fmt bgra -s "${side}x${side}" -r 24 -i - -vf scale=2048:2048:flags=lanczos -pix_fmt bgra -f rawvideo "$work/reference.bgra"
cue() { if [[ "$id" == violin ]]; then bin/light; else cat; fi; }
ffmpeg -v error -i "$film" -an -pix_fmt rgb24 -f rawvideo - |
  bin/matte "$w" "$h" p |
  ffmpeg -v error -f rawvideo -pix_fmt bgra -s "${w}x${h}" -r 24 -i - -vf "pad=2048:2048:$x:$y:black@0" -pix_fmt bgra -f rawvideo - |
  bin/grade "$work/reference.bgra" | cue > "$raw"
[[ $(stat -f %z "$raw") == $((2048*2048*4*n)) ]]
bin/movie encode "$work/$id.mov" 2048 2048 24 < "$raw"
# Portable playback track. Top = premultiplied RGB. Bottom = linear opacity,
# represented as video-range greyscale. The two halves always share a clock.
ffmpeg -v error -f rawvideo -pix_fmt bgra -s 2048x2048 -r 24 -i "$raw" \
  -filter_complex '[0]scale=640:640:flags=area,format=bgra,split=2[c][a];[a]alphaextract,format=rgb24[m];[c]format=rgb24[p];[p][m]vstack,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[out]' \
  -map '[out]' -an -c:v libx264 -threads 4 -preset fast -crf 14 -g 12 -bf 0 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart "$work/$id.mp4"
bin/movie decode "$work/$id.mov" --check 2>"$work/alpha.log"
grep -q "decoded $n frames,.*alpha 0...255, transparent and opaque pixels in $n frames" "$work/alpha.log"
[[ $(ffprobe -v error -select_streams v:0 -show_entries stream=nb_frames -of csv=p=0 "$work/$id.mp4") == "$n" ]]
mv "$work/$id.mov" "$work/$id.mp4" ready/
mv "$work/alpha.log" "inspect/$id-alpha.log"
python3 "$here/native.py" ready "$id"
du -h ready/"$id".{mov,mp4}
