#!/bin/bash
# FFmpeg with only the audio parts, from its official source. Runs in MSYS2 on GitHub, see audio-library.yml.
# Usage: ffmpeg.sh <folder for the result>
set -euo pipefail
VERSION=9.1                 # the one that PyAV 19.1 is made for
SHA256=1a4d394ae63d190a526cd052eb4415c156b5c5e2df37efab41a7de0b8fde2433
OUT=$(cygpath -u "$1")

curl -fsSLO "https://ffmpeg.org/releases/ffmpeg-$VERSION.tar.xz"
echo "$SHA256  ffmpeg-$VERSION.tar.xz" | sha256sum -c
tar -xf "ffmpeg-$VERSION.tar.xz"
cd "ffmpeg-$VERSION"

FLAGS=(
  --prefix="$OUT" --enable-shared --disable-static --disable-programs --disable-doc --disable-debug
  --disable-everything --disable-autodetect --disable-network
  --extra-ldflags=-static-libgcc
  --enable-zlib                             # some tags and covers are packed with it
  --enable-protocol=file

  # reading, for the app
  --enable-demuxer=aac,aiff,asf,flac,mov,mp3,ogg,w64,wav
  --enable-parser=aac,aac_latm,ac3,flac,gsm,mpegaudio,opus,vorbis
  --enable-decoder='aac,aac_latm,ac3,alac,flac,mp1*,mp2*,mp3*,opus,vorbis,wma*,pcm_*,adpcm_ms,adpcm_ima_wav,gsm_ms'
  --enable-filter=aformat,anull,aresample

  # writing: AIFF and WAV for converting, the others only for the tests
  --enable-muxer=adts,aiff,asf,flac,ipod,mov,mp3,mp4,ogg,opus,wav
  --enable-encoder='aac,alac,flac,libmp3lame,libopus,vorbis,wmav2,pcm_*'
  --enable-libmp3lame --enable-libopus
)
./configure "${FLAGS[@]}" || { tail -40 ffbuild/config.log; exit 1; }
make -j"$(nproc)"
make install
mv "$OUT"/bin/*.lib "$OUT"/lib/ 2>/dev/null || true
ls -la "$OUT/bin" "$OUT/lib"
