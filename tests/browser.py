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
