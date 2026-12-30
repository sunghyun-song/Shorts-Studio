import subprocess, tempfile, json, sys, threading
from pathlib import Path
from .probe import ff, probe
from .timeline import timeline
from .subtitles import ass


def run(args, cwd, event, update, length):
    with (
        open(cwd / "log", "w+") as log,
        subprocess.Popen(
            args, cwd=cwd, stdout=subprocess.PIPE, stderr=log, text=True
        ) as p,
    ):

        def monitor():
            while p.poll() is None:
                if event.wait(0.2):
                    p.kill()
                    return

        threading.Thread(target=monitor, daemon=True).start()
        for line in p.stdout:
            if line.startswith("out_time_us=") and line[12:].strip().isdigit():
                update(min(99, int(line[12:]) // (10 * length)))
        if p.wait():
            log.seek(0)
            msg = log.read()
            raise ValueError(
                "디스크 공간을 확보하세요."
                if "No space" in msg
                else "처리 실패 " + msg[-350:]
            )


def render(source, d, out, preview=False, event=None, update=lambda n: None):
    info = probe(source)
    length = d["endMs"] - d["startMs"]
    script = ass(d, timeline(d, info["durationMs"]))
    w, h, m = (540, 960, 340) if preview else (1080, 1920, 680)
    graph = (
        f"[0:v]fps=30,split[a][b];[a]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,setsar=1,"
        f"gblur=sigma=10,eq=brightness=-0.25,scale={w}:{h}[bg];"
        f"[b]scale={w}:{m}:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1[fg];"
        f"[bg][fg]overlay=(W-w)/2:{455 if preview else 910}-h/2,ass=overlay.ass[v]"
    )
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        cwd = Path(tmp)
        (cwd / "overlay.ass").write_text(script)
        run(
            [
                ff,
                "-v",
                "error",
                "-progress",
                "pipe:1",
                "-ss",
                str(d["startMs"] / 1000),
                "-t",
                str(length / 1000),
                "-i",
                source.resolve(),
                "-filter_complex",
                graph,
                "-map",
                "[v]",
                "-map",
                "0:a:0?",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-movflags",
                "+faststart",
                "result.mp4",
            ],
            cwd,
            event or threading.Event(),
            update,
            length,
        )
        temp = cwd / "result.mp4"
        result = probe(temp)
        if (
            abs(result["durationMs"] - length) > 100
            or result["hasAudio"] != info["hasAudio"]
        ):
            raise ValueError("출력 검증 실패")
        temp.replace(out)


if __name__ == "__main__":
    src, edit, out = map(Path, sys.argv[1:])
    if out.exists():
        raise SystemExit("새 출력 경로를 선택하세요.")
    render(src, json.loads(edit.read_text()), out)
