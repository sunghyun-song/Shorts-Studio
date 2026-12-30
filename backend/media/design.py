import os, re, shutil, subprocess, json, uuid
from pathlib import Path
from typing import Literal, Annotated
from PIL import Image, ImageFont
from pydantic import BaseModel, Field
from .probe import binary

assets = Path(os.getenv("STUDIO_DATA", "data")).resolve() / "assets"
assets.mkdir(parents=True, exist_ok=True)
fonts = {
    "Apple SD Gothic Neo": Path("/System/Library/Fonts/AppleSDGothicNeo.ttc"),
    "AppleMyungjo": Path("/System/Library/Fonts/Supplemental/AppleMyungjo.ttf"),
    "AppleGothic": Path("/System/Library/Fonts/Supplemental/AppleGothic.ttf"),
}
Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
Percent = Annotated[int, Field(ge=0, le=100)]


class Design(BaseModel):
    font: str = "Apple SD Gothic Neo"
    size: int = Field(60, ge=24, le=110)
    ink: Color = "#ffffff"
    highlight: Color = "#ffdc00"
    outline: int = Field(0, ge=0, le=10)
    edge: Color = "#000000"
    shadow: int = Field(0, ge=0, le=12)
    box: Color = "#000000"
    opacity: Percent = 67
    x: Percent = 47
    y: Percent = 73
    effect: Literal["none", "fade", "pop", "rise"] = "none"
    fit: Literal["contain", "cover", "crop"] = "contain"
    zoom: int = Field(100, ge=100, le=300)
    panX: Percent = 50
    panY: Percent = 50
    background: Literal["blur", "solid", "image"] = "blur"
    blur: int = Field(10, ge=0, le=30)
    color: Color = "#171529"
    image: str = ""
    logo: str = ""
    logoSize: int = Field(14, ge=4, le=45)
    logoX: Percent = 90
    logoY: Percent = 6
    music: str = ""
    offset: int = Field(0, ge=0, le=86400000)
    original: Percent = 100
    volume: Percent = 25
    fadeIn: int = Field(500, ge=0, le=10000)
    fadeOut: int = Field(1000, ge=0, le=10000)
    duck: bool = True


def asset(key, kind):
    extensions = {"image": "png", "music": "mp3|wav", "font": "ttf|otf"}
    if not re.fullmatch(r"[a-f0-9]{32}\.(" + extensions[kind] + ")", key):
        raise ValueError("잘못된 소재입니다.")
    path = assets / key
    if path.is_symlink() or not path.is_file():
        raise ValueError("소재 파일을 다시 등록하세요.")
    return path


def family(path):
    name = ImageFont.truetype(str(path), 40).getname()[0]
    if not re.fullmatch(r"[\w .-]{1,100}", name):
        raise ValueError("지원되지 않는 글꼴 이름입니다.")
    return name


def duration(path):
    fmt = path.suffix[1:]
    r = subprocess.run(
        [
            binary("ffprobe"),
            "-v",
            "error",
            "-f",
            fmt,
            "-show_entries",
            "format=duration:stream=codec_type",
            "-of",
            "json",
            path,
        ],
        capture_output=True,
        timeout=20,
    )
    info = json.loads(r.stdout or "{}")
    if r.returncode or not any(
        s["codec_type"] == "audio" for s in info.get("streams", [])
    ):
        raise ValueError("MP3 또는 WAV 파일을 확인하세요.")
    return round(float(info["format"]["duration"]) * 1000)


def validate(s):
    if s.font not in fonts:
        family(asset(s.font, "font"))
    for key in (s.logo, s.image):
        if key:
            asset(key, "image")
    if s.background == "image" and not s.image:
        raise ValueError("배경 이미지를 선택하세요.")
    if s.music and s.offset >= duration(asset(s.music, "music")):
        raise ValueError("음악 시작점을 곡 길이 안으로 조정하세요.")


def upload_asset(file):
    ext = Path(file.filename or "").suffix.lower()
    kind = {
        ".mp3": "music",
        ".wav": "music",
        ".jpg": "image",
        ".jpeg": "image",
        ".png": "image",
        ".ttf": "font",
        ".otf": "font",
    }.get(ext)
    if not kind:
        raise ValueError("지원하지 않는 파일 형식입니다.")
    key = uuid.uuid4().hex + (".png" if kind == "image" else ext)
    path = assets / key
    result = dict(id=key, name=Path(file.filename).name, kind=kind)
    try:
        if kind == "image":
            with Image.open(file.file, formats=["JPEG", "PNG"]) as img:
                if img.width * img.height > 32000000:
                    raise ValueError("이미지를 3200만 화소 이하로 줄이세요.")
                img.thumbnail((3840, 3840))
                img.convert("RGBA").save(path)
        else:
            with path.open("xb") as dest:
                shutil.copyfileobj(file.file, dest)
            if kind == "music":
                result["duration"] = duration(path)
            else:
                result["family"] = family(path)
        return result
    except Exception:
        path.unlink(missing_ok=True)
        raise
