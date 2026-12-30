import tempfile, os, subprocess, json, io, wave, math, struct, time
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient

with tempfile.TemporaryDirectory() as folder:
    os.environ["STUDIO_DATA"] = folder
    from backend.main import app
    from backend.media.render import render, ff
    from backend.media.probe import probe

    api = TestClient(app)

    def add(name, data):
        res = api.post("/api/assets", files={"file": (name, data)})
        assert res.status_code == 200, res.text
        return res.json()["id"]

    buf = io.BytesIO()
    Image.new("RGB", (240, 120), "green").save(buf, "PNG")
    img = add("test.png", buf.getvalue())
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, 48000, 0, "NONE", ""))
        w.writeframes(
            b"".join(
                struct.pack("<h", int(7000 * math.sin(i * 0.13))) for i in range(48000)
            )
        )
    music = add("tone.wav", buf.getvalue())
    design = dict(
        background="image",
        image=img,
        logo=img,
        music=music,
        offset=150,
        font="AppleMyungjo",
        outline=3,
        shadow=4,
        effect="rise",
        ink="#aaeeff",
        box="#330099",
    )
    data = dict(
        name="뉴스", channel="채널 A", design=design, preset={"brandText": "시험"}
    )
    theme = api.post("/api/themes", json=data).json()
    assert api.delete("/api/library/" + music).status_code == 409
    assert (
        api.put("/api/themes/" + theme["id"], json=dict(data, name="수정")).json()[
            "name"
        ]
        == "수정"
    )
    assert api.get("/api/library").json()["themes"][0]["name"] == "수정"
    assert (
        api.post(
            "/api/themes", json=dict(data, design={"logo": "../../file.png"})
        ).status_code
        == 422
    )
    clip = json.loads(Path("sample.json").read_text())
    clip.update(endMs=44000, design=design)
    clip["cues"][0]["emphasis"] = "잠깐"
    for i, patch in enumerate(
        [
            {},
            dict(fit="cover", effect="fade"),
            dict(fit="crop", zoom=130, panX=20, effect="pop"),
            dict(fit="contain", background="solid", music=""),
        ]
    ):
        design.update(patch)
        out = Path(folder) / f"{i}.mp4"
        render(Path("data/sample.mp4"), clip, out, True)
        assert probe(out)["durationMs"] == 2000
        if i == 0:
            subprocess.run(
                [
                    ff,
                    "-v",
                    "error",
                    "-y",
                    "-ss",
                    "1",
                    "-i",
                    out,
                    "-frames:v",
                    "1",
                    "data/styled.jpg",
                ],
                check=True,
            )

    def pcm(file):
        raw = subprocess.check_output(
            [
                ff,
                "-v",
                "error",
                "-i",
                file,
                "-map",
                "0:a",
                "-ac",
                "1",
                "-ar",
                "48000",
                "-f",
                "s16le",
                "-",
            ]
        )
        return [v[0] for v in struct.iter_unpack("<h", raw)]

    def level(samples):
        return sum(v * v for v in samples) / len(samples)

    # Correlate with the generated music tone over an interval clear of fades.
    def amplitude(samples):
        return abs(
            sum(v * math.sin(i * 0.13) for i, v in enumerate(samples[18000:33000]))
        ) + abs(sum(v * math.cos(i * 0.13) for i, v in enumerate(samples[18000:33000])))

    plain = Path(folder) / "plain.mp4"
    design.update(background="blur", music=music, duck=False, fadeIn=0, fadeOut=0)
    render(Path("data/sample.mp4"), clip, plain, True)
    loud = amplitude(pcm(plain))
    design.update(duck=True)
    ducked = Path(folder) / "ducked.mp4"
    render(Path("data/sample.mp4"), clip, ducked, True)
    quiet = amplitude(pcm(ducked))
    print("Ducking amplitude ratio", quiet / loud)
    assert quiet < loud * 0.8
    mp3 = Path(folder) / "music.mp3"
    silent = Path(folder) / "silent.mp4"
    subprocess.run(
        [ff, "-v", "error", "-i", Path(folder) / "assets" / music, mp3], check=True
    )
    subprocess.run(
        [
            ff,
            "-v",
            "error",
            "-i",
            "data/sample.mp4",
            "-an",
            "-c:v",
            "copy",
            "-t",
            "3",
            silent,
        ],
        check=True,
    )
    design.update(
        music=add("song.mp3", mp3.read_bytes()), fadeIn=500, fadeOut=500, blur=0
    )
    clip.update(startMs=0, endMs=2000, cues=[])
    mixed = Path(folder) / "mixed.mp4"
    render(silent, clip, mixed, True)
    samples = pcm(mixed)
    assert len(samples) >= 95000
    middle = level(samples[48000:60000])
    assert (
        middle > 100
        and max(level(samples[:3000]), level(samples[93000:96000])) < 0.1 * middle
    )
    assert api.delete("/api/library/" + theme["id"]).is_success
    assert api.delete("/api/library/" + music).is_success
    print("Design passed")
