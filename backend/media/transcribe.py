import os, shutil, json, wave, array
from .render import run, ff, Path

model = Path(os.getenv("WHISPER_MODEL", "data/ggml-tiny.bin")).expanduser().resolve()


def ready():
    return bool(shutil.which("whisper-cli") and model.is_file())


def parse(result, a, b):
    rows = []
    for item in result["transcription"]:
        start = max(a, a + item["offsets"]["from"])
        end = min(b, a + item["offsets"]["to"])
        text = item["text"].strip()
        if start < end and text:
            rows.append(dict(startMs=start, endMs=end, text=text))
    return rows


def transcribe(source, d, cwd, event, update):
    if not ready():
        raise ValueError(
            "whisper-cli와 다국어 모델을 설치하거나 수동 자막을 사용하세요."
        )
    a, b = d["startMs"], d["endMs"]
    run(
        [
            ff,
            "-v",
            "error",
            "-ss",
            str(a / 1000),
            "-t",
            str((b - a) / 1000),
            "-i",
            source,
            "-vn",
            "-ar",
            "16000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            "voice.wav",
        ],
        cwd,
        event,
        update,
        b - a,
    )
    update(20)
    with wave.open(str(cwd / "voice.wav")) as wav:
        while buf := wav.readframes(16000):
            if max(map(abs, array.array("h", buf))) > 32:
                break
        else:
            return []
    run(
        [
            "whisper-cli",
            "-m",
            model,
            "-l",
            "ko",
            "-f",
            "voice.wav",
            "-oj",
            "-of",
            "speech",
            "-ng",
        ],
        cwd,
        event,
        update,
        b - a,
    )
    return parse(json.loads((cwd / "speech.json").read_text()), a, b)
