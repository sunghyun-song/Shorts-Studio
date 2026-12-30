import json, sqlite3, threading, uuid, shutil, subprocess, tempfile, os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from fastapi import FastAPI, HTTPException, UploadFile, Form, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from typing import Literal
from pydantic import BaseModel, StrictInt, Field
from .media.design import Design, validate, asset, upload_asset, fonts
from .media.probe import probe, ff
from .media.render import render
from .media.subtitles import font, ass
from .media.timeline import timeline, srt
from .media.transcribe import transcribe, ready

app = FastAPI()
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


@app.middleware("http")
async def local(req: Request, call_next):
    if req.headers.get("sec-fetch-site") == "cross-site":
        from fastapi.responses import PlainTextResponse

        return PlainTextResponse("Forbidden", 403)
    return await call_next(req)


root = Path(os.getenv("STUDIO_DATA", "data")).resolve()
for folder in ["sources", "jobs", "exports"]:
    (root / folder).mkdir(parents=True, exist_ok=True)
db = sqlite3.connect(
    root / "studio.sqlite", check_same_thread=False, isolation_level=None
)
lock = threading.RLock()
pool = ThreadPoolExecutor(1)
events = {}


def uid():
    return uuid.uuid4().hex


def get(table, id):
    with lock:
        row = db.execute(f"select body from {table} where id=?", (id,)).fetchone()
        if not row:
            raise HTTPException(404, "찾을 수 없습니다.")
        return json.loads(row[0])


def items(table):
    with lock:
        return [
            json.loads(r[0])
            for r in db.execute(f"select body from {table} order by rowid desc")
        ]


def save(table, obj):
    with lock:
        db.execute(
            f"insert or replace into {table} values (?,?)",
            (obj["id"], json.dumps(obj, ensure_ascii=False)),
        )
        return obj


for table in ["projects", "clips", "jobs", "assets", "themes"]:
    db.execute(f"create table if not exists {table}(id text primary key,body text)")
active = ("queued", "running")
for j in items("jobs"):
    if j["status"] in active:
        save(
            "jobs",
            dict(j, status="failed", error="앱이 재시작되었습니다. 다시 시도하세요."),
        )


@app.get("/api/health")
def health():
    try:

        def supports(flag, key):
            return key in subprocess.check_output(
                [ff, "-hide_banner", flag], stderr=subprocess.DEVNULL
            )

        engine = (
            supports("-filters", b" ass ")
            and supports("-encoders", b"libx264")
            and supports("-encoders", b" aac ")
        )
    except OSError:
        engine = False
    return dict(ffmpeg=engine, font=font.exists(), model=ready())


@app.on_event("startup")
def check_environment():
    print("Studio readiness", health())


@app.post("/api/projects")
def upload(file: UploadFile, sourceNote: str = Form(""), permission: str = Form("")):
    key = uid() + ".mp4"
    path = root / "sources" / key
    try:
        with path.open("xb") as out:
            shutil.copyfileobj(file.file, out, 1024 * 1024)
        return save(
            "projects",
            dict(
                id=uid(),
                sourceKey=key,
                name=file.filename,
                sourceNote=sourceNote,
                permission=permission,
                size=path.stat().st_size,
                **probe(path),
            ),
        )
    except Exception as e:
        path.unlink(missing_ok=True)
        raise HTTPException(
            400,
            "디스크 공간과 FFmpeg 설치를 확인하세요."
            if isinstance(e, OSError)
            else str(e),
        )


@app.get("/api/projects")
def listing():
    with lock:
        clips = items("clips")
        projects = {p["id"]: dict(p, clips=[]) for p in items("projects")}
        for c in clips:
            projects[c["projectId"]]["clips"].append(c)
        return dict(
            projects=sorted(
                projects.values(),
                key=lambda p: next(
                    (i for i, c in enumerate(clips) if c["projectId"] == p["id"]), -1
                ),
            ),
            jobs=items("jobs"),
        )


@app.get("/api/projects/{id}")
def project(id: str):
    return get("projects", id)


def source(p):
    return root / "sources" / p["sourceKey"]


@app.get("/api/projects/{id}/media")
def media(id: str):
    return FileResponse(source(project(id)))


@app.delete("/api/projects/{id}")
def delete(id: str):
    with lock:
        p = project(id)
        jobs = [j for j in items("jobs") if j["projectId"] == id]
        if any(j["status"] in active for j in jobs):
            raise HTTPException(409, "진행 중인 작업을 먼저 취소하세요.")
        for j in jobs:
            if j.get("outputKey"):
                (root / "exports" / j["outputKey"]).unlink(missing_ok=True)
            db.execute("delete from jobs where id=?", (j["id"],))
        for c in items("clips"):
            if c["projectId"] == id:
                db.execute("delete from clips where id=?", (c["id"],))
        source(p).unlink(missing_ok=True)
        db.execute("delete from projects where id=?", (id,))


class Cue(BaseModel):
    emphasis: str = ""
    startMs: StrictInt
    endMs: StrictInt
    text: str


class Preset(BaseModel):
    brandText: str = ""
    cta: str = ""
    hashtags: list[str] = []
    glossary: list[str] = []


class Edit(BaseModel):
    design: Design = Design()
    revision: int = 1
    startMs: StrictInt = 0
    endMs: StrictInt
    title: str = ""
    accent: str = ""
    cues: list[Cue] = []
    preset: Preset = Preset()
    template: Literal["full-frame-v1"] = "full-frame-v1"
    comment: str = ""
    post: str | None = None


@app.post("/api/projects/{id}/clips")
def create(id: str):
    with lock:
        return save(
            "clips",
            dict(
                id=uid(),
                projectId=id,
                **Edit(endMs=min(25000, project(id)["durationMs"])).model_dump(),
            ),
        )


@app.get("/api/clips/{id}")
def clip(id: str):
    return get("clips", id)


@app.patch("/api/clips/{id}")
def edit(id: str, data: Edit):
    with lock:
        c = clip(id)
        if c["revision"] != data.revision:
            raise HTTPException(
                409, "다른 버전이 저장되었습니다. 입력을 복사한 후 새로고침하세요."
            )
        d = data.model_dump()
        try:
            validate(data.design)
            ass(d, timeline(d, project(c["projectId"])["durationMs"]))
        except ValueError as e:
            raise HTTPException(422, str(e))
        except OSError:
            raise HTTPException(422, "Apple SD Gothic Neo 글꼴을 복원하세요.")
        d["revision"] += 1
        return save("clips", {**c, **d})


@app.get("/api/jobs/{id}")
def job(id: str):
    return get("jobs", id)


def work(j, p, event):
    with lock:
        if event.is_set():
            return

        def change(**kwargs):
            j.update(kwargs)
            save("jobs", j)

        change(status="running")
    d = j["snapshotJson"]
    speech = j["type"] == "transcribe"
    out = root / "exports" / (j["id"] + (".srt" if speech else ".mp4"))
    try:

        def update(n):
            change(progress=n)

        if speech:
            with tempfile.TemporaryDirectory(dir=root / "jobs") as tmp:
                rows = (
                    transcribe(source(p), d, Path(tmp), event, update)
                    if p["hasAudio"]
                    else []
                )
                j["candidates"] = rows
                out.write_text(srt(timeline(dict(d, cues=rows), p["durationMs"])))
        else:
            render(source(p), d, out, j["type"] == "preview", event, update)
        with lock:
            if not event.is_set():
                change(status="succeeded", progress=100, outputKey=out.name)
    except Exception as e:
        change(
            status="failed",
            error="디스크 공간을 확보하세요."
            if getattr(e, "errno", 0) == 28
            else str(e),
        )
    finally:
        with lock:
            if event.is_set():
                out.unlink(missing_ok=True)
                change(status="cancelled")
            events.pop(j["id"], None)


class Task(BaseModel):
    type: Literal["transcribe", "preview", "export"]
    revision: int | None = None


@app.post("/api/clips/{id}/jobs", status_code=202)
def submit(id: str, data: Task):
    with lock:
        c = clip(id)
        p = project(c["projectId"])
        if data.revision is not None and data.revision != c["revision"]:
            raise HTTPException(409, "버전을 확인하세요.")
        for j in items("jobs"):
            if (j["clipId"], j["revision"], j["type"]) == (
                id,
                c["revision"],
                data.type,
            ) and j["status"] in active:
                return dict(jobId=j["id"])
        key = uid()
        j = save(
            "jobs",
            dict(
                id=key,
                projectId=p["id"],
                clipId=id,
                revision=c["revision"],
                snapshotJson=c,
                type=data.type,
                status="queued",
                progress=0,
            ),
        )
        events[key] = threading.Event()
        pool.submit(work, j, p, events[key])
        return dict(jobId=key)


@app.post("/api/jobs/{id}/cancel")
def cancel(id: str):
    with lock:
        j = job(id)
        if id in events and j["status"] in active:
            events[id].set()
            if j["status"] == "queued":
                events.pop(id)
                save("jobs", dict(j, status="cancelled"))


@app.get("/api/jobs/{id}/file")
def file(id: str):
    j = job(id)
    if j["status"] != "succeeded":
        raise HTTPException(404)
    return FileResponse(root / "exports" / j["outputKey"])


@app.get("/api/clips/{id}/srt")
def subtitles(id: str):
    from fastapi.responses import Response

    c = clip(id)
    return Response(
        srt(timeline(c, project(c["projectId"])["durationMs"])), media_type="text/plain"
    )


class Theme(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    channel: str = Field(default="", max_length=80)
    design: Design
    preset: Preset


@app.get("/api/library")
def library():
    return dict(
        defaults=Design().model_dump(),
        assets=items("assets"),
        themes=items("themes"),
        fonts=[name for name, path in fonts.items() if path.exists()],
    )


@app.post("/api/assets")
def add_asset(file: UploadFile):
    try:
        return save("assets", upload_asset(file))
    except Exception as exc:
        raise HTTPException(
            422,
            "파일을 읽지 못했습니다. MP3, WAV, PNG, JPG, TTF, OTF 형식을 확인하세요.",
        ) from exc


@app.get("/api/assets/{id}")
def read_asset(id: str):
    entry = get("assets", id)
    return FileResponse(asset(id, entry["kind"]))


@app.post("/api/themes")
def add_theme(data: Theme):
    try:
        validate(data.design)
    except ValueError as e:
        raise HTTPException(422, str(e))
    with lock:
        return save("themes", dict(id=uid(), **data.model_dump()))


@app.put("/api/themes/{id}")
def update_theme(id: str, data: Theme):
    try:
        validate(data.design)
    except ValueError as e:
        raise HTTPException(422, str(e))
    with lock:
        get("themes", id)
        return save("themes", dict(id=id, **data.model_dump()))


@app.delete("/api/library/{id}")
def remove_item(id: str):
    with lock:
        if any(t["id"] == id for t in items("themes")):
            db.execute("delete from themes where id=?", (id,))
            return
        entry = get("assets", id)
        for table in ["themes", "clips", "jobs"]:
            for obj in items(table):
                if table == "jobs" and obj["status"] not in active:
                    continue
                if id in obj.get("snapshotJson", obj).get("design", {}).values():
                    raise HTTPException(
                        409, "클립, 템플릿 또는 작업에서 사용 중인 소재입니다."
                    )
        asset(id, entry["kind"]).unlink()
        db.execute("delete from assets where id=?", (id,))


if Path("frontend/dist").exists():
    app.mount("/", StaticFiles(directory="frontend/dist", html=True))
