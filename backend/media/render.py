from .design import Design, asset, fonts, validate
import shutil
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


def filters(s, w, h, m, length, has_audio):
    inputs = []
    chain = []

    def load(key, kind):
        index = 1 + inputs.count("-i")
        if kind == "music":
            inputs.extend(["-ss", str(s.offset / 1000), "-f", key.split(".")[-1]])
        inputs.extend(["-i", asset(key, kind)])
        return index

    if s.fit == "contain":
        if s.background == "blur":
            chain.append("[0:v]fps=30,split[base][main]")
            chain.append(
                f"[base]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,setsar=1,gblur=sigma={s.blur},eq=brightness=-0.25,scale={w}:{h}[bg]"
            )
        else:
            chain.append("[0:v]fps=30[main]")
            if s.background == "solid":
                chain.append(
                    f"color=c=0x{s.color[1:]}:s={w}x{h}:r=30:d={length / 1000}[bg]"
                )
            else:
                idx = load(s.image, "image")
                chain.append(
                    f"[{idx}:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,loop=loop=-1:size=1:start=0,setpts=N/(30*TB),fps=30,trim=duration={length / 1000}[bg]"
                )
        chain.append(
            f"[main]scale={w}:{m}:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1[fg]"
        )
        chain.append(f"[bg][fg]overlay=(W-w)/2:{455 if w == 540 else 910}-h/2[canvas]")
    else:
        z, x, y = (s.zoom, s.panX, s.panY) if s.fit == "crop" else (100, 50, 50)
        chain.append(
            f"[0:v]fps=30,scale={round(w * z / 100)}:{round(h * z / 100)}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-ow)*{x}/100:(ih-oh)*{y}/100,setsar=1[canvas]"
        )
    label = "canvas"
    if s.logo:
        idx = load(s.logo, "image")
        size = round(w * s.logoSize / 100)
        chain.append(
            f"[{idx}:v]scale={size}:{size}:force_original_aspect_ratio=decrease[logo]"
        )
        chain.append(
            f"[canvas][logo]overlay=(W-w)*{s.logoX}/100:(H-h)*{s.logoY}/100[branded]"
        )
        label = "branded"
    chain.append(f"[{label}]ass=overlay.ass:fontsdir=fonts[v]")
    seconds = length / 1000
    if has_audio:
        chain.append(
            f"[0:a:0]aresample=48000,volume={s.original / 100},apad,atrim=duration={seconds}[voice]"
        )
    if s.music:
        idx = load(s.music, "music")
        fades = ""
        if s.fadeIn:
            fades += f",afade=t=in:d={min(seconds, s.fadeIn / 1000)}"
        if s.fadeOut:
            fades += f",afade=t=out:st={max(0, seconds - s.fadeOut / 1000)}:d={min(seconds, s.fadeOut / 1000)}"
        chain.append(
            f"[{idx}:a]aresample=48000,aloop=loop=-1:size={min(length * 48, 48000 * 600)},atrim=duration={seconds},asetpts=N/SR/TB,volume={s.volume / 100}{fades}[bed]"
        )
        if has_audio and s.duck:
            chain.extend(
                [
                    "[voice]asplit[original][key]",
                    "[bed][key]sidechaincompress=threshold=0.025:ratio=8:attack=25:release=350[low]",
                    "[original][low]amix=inputs=2:normalize=0:duration=first[mix]",
                ]
            )
        elif has_audio:
            chain.append("[voice][bed]amix=inputs=2:normalize=0:duration=first[mix]")
        else:
            chain.append("[bed]anull[mix]")
        chain.append("[mix]alimiter=limit=0.96:level=false:latency=1[audio]")
    audio = (
        ["-map", "[audio]" if s.music else "[voice]"] if has_audio or s.music else []
    )
    return inputs, ";".join(chain), audio


def render(source, d, out, preview=False, event=None, update=lambda n: None):
    info = probe(source)
    length = d["endMs"] - d["startMs"]
    script = ass(d, timeline(d, info["durationMs"]))
    w, h, m = (540, 960, 340) if preview else (1080, 1920, 680)
    s = Design(**d.get("design", {}))
    validate(s)
    inputs, graph, audio = filters(s, w, h, m, length, info["hasAudio"])
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        cwd = Path(tmp)
        (cwd / "fonts").mkdir()
        if s.font not in fonts:
            shutil.copy(asset(s.font, "font"), cwd / "fonts" / s.font)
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
                *inputs,
                "-filter_complex",
                graph,
                "-map",
                "[v]",
                *audio,
                "-t",
                str(length / 1000),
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
        if abs(result["durationMs"] - length) > 100 or result["hasAudio"] != bool(
            info["hasAudio"] or s.music
        ):
            raise ValueError("출력 검증 실패")
        temp.replace(out)


if __name__ == "__main__":
    src, edit, out = map(Path, sys.argv[1:])
    if out.exists():
        raise SystemExit("새 출력 경로를 선택하세요.")
    render(src, json.loads(edit.read_text()), out)
