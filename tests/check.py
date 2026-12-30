import time, os, subprocess, json
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient

with TemporaryDirectory() as folder:
    os.environ["STUDIO_DATA"] = folder
    from backend.main import app
    from backend.media.transcribe import parse
    from backend.media.timeline import timeline, srt
    from backend.media.probe import ff, probe

    api = TestClient(app)
    d = json.loads(Path("sample.json").read_text())
    assert [r[:2] for r in timeline(d, 90000)] == [(0, 2000), (23000, 25000)]
    assert (
        parse(
            {
                "transcription": [
                    {"text": " 시험 ", "offsets": {"from": 100, "to": 300}}
                ]
            },
            42000,
            67000,
        )[0]["startMs"]
        == 42100
    )

    def upload(content):
        return api.post(
            "/api/projects", files={"file": ("한글 '예시'.mp4", content, "video/mp4")}
        )

    assert upload(b"bad").status_code == 400

    def new(p):
        return api.post("/api/projects/" + p["id"] + "/clips").json()

    def task(c, kind):
        return (
            "/api/jobs/"
            + api.post("/api/clips/" + c["id"] + "/jobs", json={"type": kind}).json()[
                "jobId"
            ]
        )

    def done(url, status="succeeded"):
        for _ in range(600):
            j = api.get(url).json()
            if j["status"] not in ("queued", "running"):
                assert j["status"] == status, j
                return j
            time.sleep(0.1)
        raise TimeoutError()

    tmp = Path(folder)

    def make(name, extra):
        path = tmp / name
        subprocess.run(
            [
                ff,
                "-v",
                "error",
                "-i",
                "data/sample.mp4",
                *extra,
                "-c:v",
                "copy",
                "-t",
                "6",
                path,
            ],
            check=True,
        )
        return upload(path.read_bytes()).json()

    p = make("noaudio.mp4", ["-an"])
    assert not p["hasAudio"]
    assert (
        api.get(
            "/api/projects/" + p["id"] + "/media", headers={"Range": "bytes=0-5"}
        ).status_code
        == 206
    )
    c = new(p)
    url = "/api/clips/" + c["id"]
    assert api.patch(url, json=dict(c, endMs=0)).status_code == 422
    j = task(c, "export")
    api.post(j + "/cancel")
    done(j, "cancelled")
    c["title"] = "한글 '따옴표'"
    c["preset"]["brandText"] = "TEST"
    c["endMs"] = 1000
    assert api.patch(url, json=c).status_code == 200
    assert api.patch(url, json=c).status_code == 409
    assert not new(p)["preset"]["brandText"]
    first = done(task(c, "export"))
    path = tmp / "exports" / first["outputKey"]
    assert not probe(path)["hasAudio"]
    second = done(task(c, "export"))
    assert path.exists() and first["outputKey"] != second["outputKey"]
    assert (
        probe(tmp / "exports" / done(task(c, "preview"))["outputKey"])["width"] == 540
    )
    silent = make(
        "silent.mp4",
        ["-f", "lavfi", "-i", "anullsrc", "-map", "0:v", "-map", "1:a", "-c:a", "aac"],
    )
    if api.get("/api/health").json()["model"]:
        assert not done(task(new(silent), "transcribe"))["candidates"]
        subprocess.run(
            [
                "say",
                "-v",
                "Yuna",
                "-o",
                tmp / "voice.aiff",
                "안녕하세요. 오늘은 맛있는 사과를 먹었습니다.",
            ],
            check=True,
        )
        voice = make(
            "speech.mp4",
            [
                "-i",
                tmp / "voice.aiff",
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-af",
                "adelay=1000:all=1,apad",
                "-c:a",
                "aac",
            ],
        )
        c = new(voice)
        c["startMs"] = 1000
        assert api.patch("/api/clips/" + c["id"], json=c).status_code == 200
        j = task(c, "transcribe")
        rows = done(j)["candidates"]
        print(rows, api.get(j + "/file").text)
        assert rows and all(1000 <= x["startMs"] < x["endMs"] <= 6000 for x in rows)
        assert api.get(j + "/file").text == srt(timeline(dict(c, cues=rows), 6000))
    else:
        done(task(new(silent), "transcribe"), "failed")
    print("Passed")
