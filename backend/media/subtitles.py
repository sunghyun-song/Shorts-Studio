from PIL import ImageFont
from .timeline import stamp
from pathlib import Path

font = Path("/System/Library/Fonts/AppleSDGothicNeo.ttc")


def wrap(text, size, label, accent=""):
    face = ImageFont.truetype(str(font), size)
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
            if accent and n == start:
                out += r"{\c&H00DCFF&}"
            if accent and n == start + len(accent):
                out += r"{\c&HFFFFFF&}"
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

    def add(a, b, y, size, t, style="Default"):
        nonlocal body

        def time(ms):
            return stamp(ms).replace(",", ".")[:-1]

        body += (
            rf"Dialogue: 0,{time(a)},{time(b)},{style},,0,0,0,,{{\pos(505,{y})\fs{size}}}{t}"
            + "\n"
        )

    end = d["endMs"] - d["startMs"]
    add(0, end, 380, 80, wrap(d["title"], 80, "제목", d.get("accent", "")))
    add(0, end, 1550, 40, wrap(d["preset"].get("brandText", ""), 40, "브랜드"))
    for x, y, t, i in rows:
        add(x, y, 1395, 60, wrap(t, 60, f"{i}행 자막"), "Sub")
    return body
