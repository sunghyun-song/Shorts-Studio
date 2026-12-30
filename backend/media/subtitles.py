import re
from .design import Design, fonts, asset, family
from PIL import ImageFont
from .timeline import stamp
from pathlib import Path

font = Path("/System/Library/Fonts/AppleSDGothicNeo.ttc")


def wrap(text, size, label, accent="", path=font, highlight="#ffdc00", ink="#ffffff"):
    def color(v):
        return (v[5:7] + v[3:5] + v[1:3]).upper()

    face = ImageFont.truetype(str(path), size)
    lines = [""]
    for ch in text.strip():
        if ch == "\n":
            lines.append("")
        elif face.getlength(lines[-1] + ch) > 830:
            lines.append(ch)
        else:
            lines[-1] += ch
        if len(lines) > 2:
            raise ValueError(label + "을 두 줄 이내로 줄여 주세요.")
    start = text.strip().replace("\n", "").find(accent)
    n = 0
    result = []
    for line in lines:
        out = ""
        for ch in line:
            if accent and start >= 0 and n == start:
                out += r"{\c&H" + color(highlight) + "&}"
            if accent and start >= 0 and n == start + len(accent):
                out += r"{\c&H" + color(ink) + "&}"
            out += ch.translate(
                str.maketrans({"{": "｛", "}": "｝", "\\": "＼", "\r": ""})
            )
            n += 1
        result.append(out)
    return r"\N".join(result)


def ass(d, rows):
    body = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Apple SD Gothic Neo,80,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,2,0,5,0,0,0,1
Style: Sub,Apple SD Gothic Neo,60,&H00FFFFFF,&H00FFFFFF,&H55000000,&H55000000,-1,0,0,0,100,100,0,0,3,12,0,5,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def add(a, b, y, size, t, style="Default", tags="", layer=0):
        nonlocal body

        def time(ms):
            return stamp(ms).replace(",", ".")[:-1]

        tags = tags or rf"\pos(505,{y})\fs{size}"
        body += (
            rf"Dialogue: {layer},{time(a)},{time(b)},{style},,0,0,0,,{{{tags}}}{t}"
            + "\n"
        )

    end = d["endMs"] - d["startMs"]
    add(0, end, 380, 80, wrap(d["title"], 80, "제목", d.get("accent", "")))
    add(0, end, 1550, 40, wrap(d["preset"].get("brandText", ""), 40, "브랜드"))
    s = Design(**d.get("design", {}))
    path = fonts.get(s.font) or asset(s.font, "font")
    name = family(path)

    def col(v):
        return "&H" + v[5:7] + v[3:5] + v[1:3] + "&"

    for x, y, t, i in rows:
        phrase = d["cues"][i - 1].get("emphasis", "").strip()
        words = wrap(t, s.size, f"{i}행 자막", phrase, path, s.highlight, s.ink)
        face = ImageFont.truetype(str(path), s.size)
        lines = re.sub(r"\{[^}]*\}", "", words).split(r"\N")
        dx = min(530, round(max(face.getlength(line) for line in lines) / 2) + 24)
        dy = round(len(lines) * s.size * 0.65) + 20
        cx = max(dx, min(1080 - dx, round(s.x * 10.8)))
        cy = max(dy, min(1920 - dy, round(s.y * 19.2)))
        ms = min(220, (y - x) // 2)
        pos = rf"\pos({cx},{cy})"
        if s.effect == "rise":
            pos = rf"\move({cx},{cy + 54},{cx},{cy},0,{ms})\fad({ms},0)"
        if s.effect == "fade":
            pos += rf"\fad({ms},{ms})"
        if s.effect == "pop":
            pos += rf"\fscx72\fscy72\t(0,{ms},\fscx100\fscy100)"
        base = rf"{pos}\fn{name}\fs{s.size}\1c{col(s.ink)}"
        alpha = round(255 * (100 - s.opacity) / 100)
        if s.opacity:
            box = rf"{base}\1a&HFF&\3c{col(s.box)}\3a&H{alpha:02X}&\shad0"
            add(x, y, cy, s.size, words, "Sub", box)
        text = rf"{base}\bord{s.outline}\3c{col(s.edge)}\shad{s.shadow}\4c&H000000&"
        add(x, y, cy, s.size, words, "Default", text, 1)
    return body
