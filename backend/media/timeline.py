def timeline(d, total):
    a, b = d["startMs"], d["endMs"]
    if not 0 <= a < b <= total:
        raise ValueError("원본 구간을 확인하세요.")
    rows = []
    for i, c in enumerate(d["cues"], 1):
        x, y = c["startMs"], c["endMs"]
        if not 0 <= x < y <= total or not c["text"].strip():
            raise ValueError(f"{i}행 시간 또는 본문 오류")
        if x < b and y > a:
            rows.append((max(x, a) - a, min(y, b) - a, c["text"], i))
    rows.sort()
    for prev, row in zip(rows, rows[1:]):
        if prev[1] > row[0]:
            raise ValueError(f"{row[3]}행 자막 겹침")
    return rows


def stamp(ms):
    return (
        f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    )


def srt(rows):
    return "".join(
        f"{i}\n{stamp(x)} --> {stamp(y)}\n{t}\n\n"
        for i, (x, y, t, *_) in enumerate(rows, 1)
    )
