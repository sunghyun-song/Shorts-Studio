from playwright.sync_api import sync_playwright
from pathlib import Path
import tempfile, os, subprocess, sys, time, httpx

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    url = "http://127.0.0.1:18654"
    server = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.main:app",
            "--port",
            "18654",
            "--no-access-log",
        ],
        env=dict(os.environ, STUDIO_DATA=tmp),
    )
    try:
        for _ in range(50):
            try:
                httpx.get(url).raise_for_status()
                break
            except httpx.ConnectError:
                time.sleep(0.1)
        browser = pw.chromium.launch(channel="chrome", headless=True)
        p = browser.new_page()
        p.set_default_timeout(8000)
        p.on("pageerror", lambda e: print(e))
        p.on("dialog", lambda d: (print(d.message), d.dismiss()))
        p.goto(url)
        p.screenshot(path="data/home.png")
        p.locator("input[type=file]").set_input_files("data/sample.mp4")

        def click(name):
            p.get_by_text(name, exact=True).first.click()

        click("편집 시작")
        p.get_by_label("종료 (ms)").fill("67000")
        p.get_by_label("시작 (ms)").fill("42000")
        title = "왜 여기서 멈췄을까?"
        p.get_by_label("영상 제목").fill(title)
        p.reload()
        assert p.get_by_label("영상 제목").input_value() == title
        click("자막")
        click("행 추가")
        p.get_by_label("본문").fill("잠깐만요")
        p.wait_for_timeout(500)
        p.screenshot(path="data/edit.png")
        p.get_by_label("강조할 단어", exact=True).fill("잠깐")
        click("스타일")
        p.get_by_label("자막 폰트").select_option("AppleMyungjo")
        p.get_by_label("등장 효과").select_option("pop")
        box = p.locator(".caption").bounding_box()
        p.mouse.move(box["x"] + 10, box["y"] + 4)
        p.mouse.down()
        p.mouse.move(box["x"] + 10, box["y"] - 40, steps=6)
        p.mouse.up()
        assert int(p.get_by_label("세로 위치", exact=True).input_value()) < 73
        p.screenshot(path="data/style-panel.png")
        click("화면")
        p.get_by_label("화면 배치").select_option("crop")
        p.get_by_label("확대", exact=True).press("ArrowRight")
        from PIL import Image

        logo = Path(tmp) / "logo.png"
        Image.new("RGBA", (120, 60), "orange").save(logo)
        p.locator(".material input").set_input_files(logo)
        p.locator(".watermark").wait_for()
        click("음악")
        import wave

        song = Path(tmp) / "silence.wav"
        with wave.open(str(song), "wb") as w:
            w.setparams((1, 2, 16000, 0, "NONE", ""))
            w.writeframes(bytes(32000))
        p.locator(".material input").set_input_files(song)
        p.get_by_label("음악 시작점 (ms)").fill("100")
        click("템플릿")
        p.get_by_label("채널명").fill("채널")
        p.get_by_label("템플릿 이름").fill("기본 디자인")
        click("새 템플릿 저장")
        p.get_by_text("기본 디자인", exact=True).wait_for()
        click("저장")
        p.get_by_text("저장됨", exact=True).wait_for()
        click("프로젝트")
        p.locator("input[type=file]").set_input_files("data/sample.mp4")
        click("편집 시작")
        p.get_by_label("영상 제목").fill("두 번째 영상")
        click("자막")
        click("행 추가")
        p.get_by_label("본문").fill("새 자막")
        click("템플릿")
        click("적용")
        click("스타일")
        assert p.get_by_label("자막 폰트").input_value() == "AppleMyungjo"
        click("제목")
        assert p.get_by_label("영상 제목").input_value() == "두 번째 영상"
        click("자막")
        assert p.get_by_label("본문").input_value() == "새 자막"
        p.get_by_label("종료 (ms)").fill("3000")
        click("내보내기")
        click("MP4 만들기")
        with p.expect_download(timeout=90000) as dl:
            p.get_by_text("다운로드").click(timeout=90000)
        assert dl.value.path().stat().st_size > 10000
        browser.close()
        print("Browser passed")
    finally:
        server.terminate()
        server.wait()
