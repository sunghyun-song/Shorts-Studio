import json, subprocess, shutil
from pathlib import Path


def binary(name):
    p = Path("/opt/homebrew/opt/ffmpeg-full/bin") / name
    return str(p) if p.exists() else shutil.which(name) or name


ff = binary("ffmpeg")


def probe(path):
    with open(path, "rb") as f:
        header = f.read(12)
    if header[4:8] != b"ftyp":
        raise ValueError("H.264 MP4 파일을 선택하세요.")
    r = subprocess.run(
        [
            binary("ffprobe"),
            "-v",
            "error",
            "-f",
            "mov",
            "-protocol_whitelist",
            "file",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            path,
        ],
        capture_output=True,
    )
    info = json.loads(r.stdout or "{}")
    streams = info.get("streams", [])
    v = [s for s in streams if s["codec_type"] == "video"]
    a = [s for s in streams if s["codec_type"] == "audio"]
    if (
        r.returncode
        or len(v) != 1
        or v[0]["codec_name"] != "h264"
        or any(s["codec_name"] != "aac" for s in a)
        or "mp4" not in info["format"]["format_name"]
        or info["format"].get("tags", {}).get("major_brand", "").strip() == "qt"
    ):
        raise ValueError("정상적인 H.264 MP4(AAC 또는 무음)로 변환해 주세요.")
    s = v[0]
    return dict(
        durationMs=round(float(s.get("duration", info["format"]["duration"])) * 1000),
        width=s["width"],
        height=s["height"],
        hasAudio=bool(a),
    )
