set -eu
mkdir -p data
f=/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg
"$f" -v error -f lavfi -i testsrc2=size=640x360:rate=30 -f lavfi -i sine=frequency=500 -t 90 -vf "drawbox=0:0:32:32:white:fill,drawbox=608:0:32:32:white:fill,drawbox=0:328:32:32:white:fill,drawbox=608:328:32:32:white:fill" -c:v libx264 -preset ultrafast -c:a aac data/sample.mp4
