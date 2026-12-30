import {
  Panel,
  Caption,
  Soundtrack,
  type Design,
  type Library,
} from "./Design";
import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import { MantineProvider, Modal, Button } from "@mantine/core";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import {
  Upload,
  FolderOpen,
  Clapperboard,
  Trash2,
  Plus,
  ChevronLeft,
  MonitorPlay,
  Smartphone,
  SlidersHorizontal,
  Download,
  Play,
  Save,
  Scissors,
  Film,
  HardDrive,
  ArrowUpRight,
  AudioLines,
} from "lucide-react";
import "@mantine/core/styles.css";
import "./style.css";
import art from "./art.svg";

export type Cue = {
  emphasis?: string;
  startMs: number;
  endMs: number;
  text: string;
};
export type Preset = {
  brandText: string;
  cta: string;
  hashtags: string[];
  glossary: string[];
};
type Clip = Omit<Cue, "text" | "emphasis"> & {
  design?: Design;
  id: string;
  revision: number;
  title: string;
  accent: string;
  cues: Cue[];
  preset: Preset;
  comment: string;
  post: string | null;
};
type Project = {
  id: string;
  name: string;
  durationMs: number;
  sourceNote: string;
  permission: string;
  clips: Clip[];
  size: number;
  hasAudio: boolean;
};
type Job = {
  snapshotJson: Clip;
  id: string;
  clipId: string;
  type: string;
  status: string;
  progress: number;
  error: string;
  revision: number;
  candidates?: Cue[];
};
const client = new QueryClient({
  defaultOptions: { queries: { retry: false } },
});
async function api(url: string, method = "GET", body?: unknown) {
  const form = body instanceof FormData;
  const res = await fetch("/api/" + url, {
    method,
    headers: form ? {} : { "Content-Type": "application/json" },
    body: form ? body : JSON.stringify(body),
  });
  const result = await res.json();
  if (!res.ok)
    throw Error(
      typeof result.detail === "string"
        ? result.detail
        : "입력값을 확인하세요.",
    );
  return result;
}
const time = (n: number) =>
  new Date(Math.max(n, 0)).toISOString().slice(n >= 3600000 ? 11 : 14, 23);
const mb = (n: number) => (n / 1048576).toFixed(1) + " MB";
const running = (j: Job) => ["queued", "running"].includes(j.status);
const file = (j: Job) => "/api/jobs/" + j.id + "/file";
const state: Record<string, string> = {
  queued: "대기 중",
  running: "작업 중",
  succeeded: "완료",
  failed: "실패",
  cancelled: "취소됨",
  transcribe: "자동 자막",
  export: "내보내기",
  preview: "검수 영상",
};
function App() {
  const health = useQuery({
    queryKey: ["health"],
    queryFn: () => api("health"),
  }).data;
  const q = useQuery<{ projects: Project[]; jobs: Job[] }>({
    queryKey: ["list"],
    queryFn: () => api("projects"),
    refetchInterval: (q) => (q.state.data?.jobs.some(running) ? 1000 : false),
  });
  const [id, select] = useState(location.hash.slice(1));
  const [upload, setUpload] = useState<File>();
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const { projects = [], jobs = [] } = q.data || {};
  const p = projects.find((p) => p.clips.some((c) => c.id === id));
  function open(key: string) {
    location.hash = key;
    select(key);
  }
  useEffect(() => {
    window.onhashchange = () => select(location.hash.slice(1));
  }, []);
  async function create(pid: string) {
    const c = await api("projects/" + pid + "/clips", "POST");
    await q.refetch();
    open(c.id);
  }
  const pick = () => input.current?.click();
  return (
    <>
      <header>
        <button className="logo" onClick={() => open("")}>
          <i>
            <Clapperboard size={21} />
          </i>
          Shorts Studio
        </button>
        <div className="grow" />
        <span className="status">
          <b />
          로컬 작업 공간
        </span>
        <HardDrive size={17} />
      </header>
      {!health?.font && health && <p>Apple SD Gothic Neo 폰트를 복원하세요.</p>}
      {health && !health.ffmpeg && (
        <p>brew install ffmpeg-full 설치 후 재시작하세요.</p>
      )}
      {q.error && <p>서버 연결을 확인하세요. {q.error.message}</p>}
      {p ? (
        <Editor
          key={id}
          p={p}
          initial={p.clips.find((c) => c.id === id)!}
          jobs={jobs.filter((j) => j.clipId === id)}
          model={health?.model}
          back={() => open("")}
          refresh={() => q.refetch()}
          create={() => create(p.id)}
        />
      ) : (
        <main
          className="home"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            setUpload(e.dataTransfer.files[0]);
          }}
        >
          <input
            hidden
            ref={input}
            type="file"
            accept="video/mp4"
            onChange={(e) => {
              setUpload(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          <h1>프로젝트</h1>
          <section className="hero">
            <div>
              <h2>새 쇼츠 만들기</h2>
              <p>원본 영상을 여기로 끌어 놓거나 파일을 선택하세요.</p>
              <Button
                size="md"
                leftSection={<Upload size={18} />}
                onClick={pick}
              >
                영상 가져오기
              </Button>
              <small>MP4 · H.264 · AAC 또는 무음</small>
            </div>
            <img src={art} alt="" />
          </section>
          <div className="row recent">
            <FolderOpen />
            <h3>최근 프로젝트</h3>
            <strong>{projects.length}</strong>
            <div className="grow" />
            <small>최근 수정순</small>
          </div>
          {!projects.length && !q.isLoading && (
            <section className="empty">
              <Film />
              <h4>아직 프로젝트가 없어요</h4>
              <span>영상을 가져오면 이곳에서 편집을 이어갈 수 있어요.</span>
            </section>
          )}
          {projects.map((p) => (
            <section className="project" key={p.id}>
              <div className="row">
                <Film />
                <b className="grow">{p.name}</b>
                <small>
                  {time(p.durationMs)} · {mb(p.size)}
                </small>
                <button onClick={() => create(p.id)}>
                  <Plus />새 클립
                </button>
                <button
                  aria-label="프로젝트 삭제"
                  onClick={async () => {
                    if (
                      confirm(
                        "앱 내부 원본 사본, 모든 클립과 결과물을 삭제합니다. 외부 원본은 유지됩니다.",
                      )
                    ) {
                      await api("projects/" + p.id, "DELETE");
                      p.clips.forEach((c) =>
                        localStorage.removeItem("draft-" + c.id),
                      );
                      q.refetch();
                    }
                  }}
                >
                  <Trash2 />
                </button>
              </div>
              {p.clips.map((c) => {
                const list = jobs.filter((j) => j.clipId === c.id),
                  j = list[0],
                  out = list.find(
                    (j) => j.type === "export" && j.status === "succeeded",
                  );
                return (
                  <div className="row clip" key={c.id}>
                    <button className="grow" onClick={() => open(c.id)}>
                      {c.title || "제목 없는 클립"}
                      <ArrowUpRight />
                    </button>
                    <small>
                      {time(c.endMs - c.startMs)} ·{" "}
                      {j ? state[j.type] + " " + state[j.status] : "초안"}
                    </small>
                    {out && (
                      <a href={file(out)} target="_blank">
                        결과 열기
                      </a>
                    )}
                  </div>
                );
              })}
            </section>
          ))}
          <Modal
            opened={!!upload}
            onClose={() => setUpload(undefined)}
            title="새 프로젝트"
            centered
          >
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                f.append("file", upload!);
                setBusy(true);
                try {
                  const p = await api("projects", "POST", f);
                  setUpload(undefined);
                  await create(p.id);
                } finally {
                  setBusy(false);
                }
              }}
            >
              <b>{upload?.name}</b>
              <p>로컬 사본 {mb(upload?.size || 0)}</p>
              <label>
                원본 출처 (선택)
                <input name="sourceNote" />
              </label>
              <label>
                사용 허가 메모 (선택)
                <input name="permission" />
              </label>
              <Button type="submit" loading={busy} fullWidth>
                편집 시작
              </Button>
            </form>
          </Modal>
        </main>
      )}
    </>
  );
}
function Editor({
  initial,
  p,
  jobs,
  model,
  back,
  refresh,
  create,
}: {
  initial: Clip;
  p: Project;
  jobs: Job[];
  model: boolean;
  back: () => void;
  refresh: () => unknown;
  create: () => void;
}) {
  const key = "draft-" + initial.id;
  const [c, set] = useState<Clip>(() => {
    const draft = JSON.parse(localStorage.getItem(key) || "null");
    return draft?.revision === initial.revision ? draft : initial;
  });
  const [dirty, mark] = useState(!!localStorage.getItem(key));
  const [tab, show] = useState("제목");
  const [all, setAll] = useState(false);
  const [now, tick] = useState(c.startMs);
  const [modal, review] = useState(false);
  const [busy, wait] = useState(false);
  const limit = useRef(false);
  const player = useRef<HTMLVideoElement>(null),
    copy = useRef<HTMLVideoElement>(null),
    blur = useRef<HTMLVideoElement>(null);
  const a = c.startMs,
    b = c.endMs,
    r = c.preset,
    url = "/api/projects/" + p.id + "/media";
  const base = "clips/" + c.id;
  function change(patch: Partial<Clip>) {
    const next = { ...c, ...patch };
    set(next);
    mark(true);
    localStorage.setItem(key, JSON.stringify(next));
  }
  const lib = useQuery<Library>({
    queryKey: ["library"],
    queryFn: () => api("library"),
  });
  const design = c.design ?? lib.data?.defaults;
  const updateDesign = (patch: Partial<Design>) => {
    if (design) change({ design: { ...design, ...patch } });
  };
  const zoom = design?.fit === "crop" ? design.zoom / 100 : 1;
  const px = design?.fit === "crop" ? design.panX : 50;
  const py = design?.fit === "crop" ? design.panY : 50;
  function preset(patch: Partial<Preset>) {
    change({ preset: { ...r, ...patch } });
  }
  async function save() {
    if (!dirty) return c;
    const next = await api(base, "PATCH", c);
    if (localStorage.getItem(key) === JSON.stringify(c)) {
      set(next);
      localStorage.removeItem(key);
      mark(false);
    } else {
      set((old) => {
        const draft = { ...old, revision: next.revision };
        localStorage.setItem(key, JSON.stringify(draft));
        return draft;
      });
    }
    refresh();
    return next;
  }
  async function start(type?: string) {
    wait(true);
    try {
      const d = await save();
      if (type === "srt") {
        const link = document.createElement("a");
        link.href = "/api/" + base + "/srt";
        link.download = "clip.srt";
        link.click();
      } else if (type) {
        await api(base + "/jobs", "POST", { type, revision: d.revision });
        review(false);
        show("작업");
        refresh();
      }
    } finally {
      wait(false);
    }
  }
  function seek(ms: number) {
    player.current!.currentTime = ms / 1000;
    tick(ms);
  }
  function sync() {
    const v = player.current!;
    if (limit.current && v.currentTime * 1000 >= b) {
      limit.current = false;
      v.pause();
      seek(b);
      return;
    }
    tick(Math.round(v.currentTime * 1000));
    for (const x of [copy.current, blur.current])
      if (x) {
        if (Math.abs(x.currentTime - v.currentTime) > 0.09 || v.paused)
          x.currentTime = v.currentTime;
        if (v.paused) x.pause();
        else if (x.paused) x.play().catch(() => {});
      }
  }
  function shortcut(k: string) {
    const v = player.current!,
      ms = Math.round(v.currentTime * 1000);
    if (k === " ") v.paused ? v.play() : v.pause();
    if (k === "i" && ms < b) change({ startMs: ms });
    if (k === "o" && ms > a) change({ endMs: ms });
  }
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (
        modal ||
        /INPUT|TEXTAREA|SELECT/.test((e.target as HTMLElement).tagName)
      )
        return;
      if (["Space", "KeyI", "KeyO"].includes(e.code)) {
        e.preventDefault();
        shortcut(e.code === "Space" ? " " : e.code.slice(-1).toLowerCase());
      }
    }
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  });
  const cue = c.cues.find(
    (x) => now >= Math.max(a, x.startMs) && now < Math.min(b, x.endMs),
  );
  const title = c.accent ? c.title.split(c.accent) : [c.title];
  const post = [c.title, c.comment, p.sourceNote, r.cta, r.hashtags.join(" ")]
    .filter(Boolean)
    .join("\n");
  const candidates = jobs.find(
    (j) =>
      j.candidates &&
      j.snapshotJson?.startMs === a &&
      j.snapshotJson.endMs === b,
  )?.candidates;
  const field = (name: string, value: string, fn: (v: string) => void) => (
    <label>
      {name}
      <input value={value} onChange={(e) => fn(e.target.value)} />
    </label>
  );
  const num = (name: string, value: number, fn: (v: number) => void) => (
    <label>
      {name}
      <input
        type="number"
        min={0}
        max={p.durationMs}
        value={value}
        onChange={(e) => fn(+e.target.value)}
      />
    </label>
  );
  return (
    <main className="editor">
      <div className="row tools">
        <button onClick={back}>
          <ChevronLeft />
          프로젝트
        </button>
        <b className="grow">{p.name}</b>
        <small>{dirty ? "초안 · 이 기기에 보관" : "저장됨"}</small>
        <button onClick={create}>
          <Plus />새 클립
        </button>
        <button disabled={busy} onClick={() => start()}>
          <Save />
          저장
        </button>
        <Button onClick={() => review(true)} leftSection={<Download />}>
          내보내기
        </Button>
      </div>
      <div className="grid">
        <section>
          <h3>
            <MonitorPlay />
            원본 영상
          </h3>
          <video
            ref={player}
            controls
            src={url}
            onLoadedMetadata={() => seek(a)}
            onPlay={sync}
            onPause={() => {
              limit.current = false;
              sync();
            }}
            onSeeked={sync}
            onTimeUpdate={sync}
          />
          <div className="row">
            <small>원본 {time(now)}</small>
            <div className="grow" />
            <small>{time(p.durationMs)}</small>
          </div>
          <input
            aria-label="탐색"
            type="range"
            max={p.durationMs}
            value={now}
            onChange={(e) => seek(+e.target.value)}
            style={{
              background:
                "linear-gradient(to right,#e3e4ed " +
                (100 * a) / p.durationMs +
                "%,#8066ff 0 " +
                (100 * b) / p.durationMs +
                "%,#e3e4ed 0)",
            }}
          />
          <h3>
            <Scissors />
            구간 선택 <small>{((b - a) / 1000).toFixed(3)}초</small>
          </h3>
          <div className="pair">
            {num("시작 (ms)", a, (startMs) => change({ startMs }))}
            {num("종료 (ms)", b, (endMs) => change({ endMs }))}
          </div>
          <div className="pair">
            <button onClick={() => shortcut("i")}>시작점 지정　I</button>
            <button onClick={() => shortcut("o")}>종료점 지정　O</button>
          </div>
          <p>
            {a < 0 || b > p.durationMs || a >= b
              ? "구간을 확인하세요"
              : b - a < 15000 || b - a > 35000
                ? "권장 길이 15~35초"
                : "Space 재생 / 일시정지"}
          </p>
        </section>
        <section>
          <h3>
            <Smartphone />
            미리보기 <small>9:16 · 근사치</small>
          </h3>
          {design && <Soundtrack s={design} player={player} a={a} b={b} />}
          <div
            className="phone"
            style={
              design?.background === "solid"
                ? { background: design.color }
                : design?.background === "image" && design.image
                  ? {
                      background:
                        "url(/api/assets/" + design.image + ") center/cover",
                    }
                  : {}
            }
          >
            <video
              muted
              playsInline
              ref={blur}
              src={url}
              style={
                design
                  ? {
                      visibility:
                        design.background === "blur" ? "visible" : "hidden",
                      filter:
                        "blur(" + design.blur / 2.7 + "cqw) brightness(.6)",
                    }
                  : {}
              }
            />
            <video
              muted
              playsInline
              ref={copy}
              src={url}
              style={
                design && design.fit !== "contain"
                  ? {
                      height: "100%",
                      top: 0,
                      objectFit: "cover",
                      objectPosition: px + "% " + py + "%",
                      transform: "scale(" + zoom + ")",
                      transformOrigin: px + "% " + py + "%",
                    }
                  : {}
              }
            />
            {design?.logo && (
              <img
                className="watermark"
                src={"/api/assets/" + design.logo}
                style={{
                  maxWidth: design.logoSize + "cqw",
                  maxHeight: design.logoSize + "cqw",
                  left: design.logoX + "%",
                  top: design.logoY + "%",
                  transform:
                    "translate(-" + design.logoX + "%,-" + design.logoY + "%)",
                }}
              />
            )}
            <b>
              {title[0]}
              {title.length > 1 && (
                <>
                  <em>{c.accent}</em>
                  {title.slice(1).join(c.accent)}
                </>
              )}
            </b>
            {design && (cue || tab === "스타일") && (
              <Caption
                s={design}
                set={updateDesign}
                cue={
                  cue ?? {
                    startMs: -1,
                    endMs: 0,
                    text: "자막 미리보기",
                    emphasis: "자막",
                  }
                }
              />
            )}
            <small>{r.brandText}</small>
          </div>
          <button
            style={{ margin: "10px auto" }}
            disabled={a >= b || a < 0 || b > p.durationMs}
            onClick={() => {
              seek(a);
              limit.current = true;
              player.current!.play();
            }}
          >
            <Play />
            클립 {time(Math.min(Math.max(0, now - a), b - a))}
          </button>
          <Button
            disabled={busy}
            fullWidth
            variant="light"
            onClick={() => start("preview")}
          >
            검수 영상 만들기
          </Button>
        </section>
        <section>
          <h3>
            <SlidersHorizontal />
            클립 설정
          </h3>
          <nav>
            {[
              "제목",
              "자막",
              "스타일",
              "화면",
              "음악",
              "브랜드",
              "템플릿",
              "작업",
            ].map((t) => (
              <button
                className={tab === t ? "active" : ""}
                key={t}
                onClick={() => show(t)}
              >
                {t}
              </button>
            ))}
          </nav>
          {lib.error && <p>보관함 연결 실패 · 서버를 다시 시작하세요.</p>}
          {design && lib.data && (
            <Panel
              tab={tab}
              library={lib.data}
              s={design}
              set={updateDesign}
              preset={r}
              api={api}
              refresh={lib.refetch}
              apply={(t) => change({ design: t.design, preset: t.preset })}
            />
          )}
          {tab === "제목" && (
            <>
              {field("영상 제목", c.title, (title) => change({ title }))}
              {field("노란색으로 강조할 구절", c.accent, (accent) =>
                change({ accent }),
              )}
              <p>제목은 두 줄까지 표시됩니다.</p>
            </>
          )}
          {tab === "브랜드" && (
            <>
              <button
                onClick={() =>
                  preset({
                    brandText: "LCKDESK.COM",
                    cta: "경기 일정은 LCKDESK.COM에서 확인하세요.",
                    hashtags: ["#LCKDESK"],
                    glossary: ["페이커", "T1", "젠지"],
                  })
                }
              >
                LCKDESK 예시 적용
              </button>
              {field("브랜드 문구", r.brandText, (brandText) =>
                preset({ brandText }),
              )}
              {field("안내 문구", r.cta, (cta) => preset({ cta }))}
              {field("해시태그 (공백 구분)", r.hashtags.join(" "), (v) =>
                preset({ hashtags: v.split(" ") }),
              )}
              {field("용어 사전 (쉼표 구분)", r.glossary.join(","), (v) =>
                preset({ glossary: v.split(",") }),
              )}
            </>
          )}
          {tab === "자막" && (
            <>
              <Button
                fullWidth
                leftSection={<AudioLines />}
                disabled={!model || !p.hasAudio || busy}
                onClick={() => start("transcribe")}
              >
                자동 자막 생성
              </Button>
              <p>
                {!model
                  ? "모델 미설치 · 수동 자막을 사용하세요"
                  : !p.hasAudio
                    ? "오디오 없음"
                    : "원본 기준 ms · 구간 경계 자동 자르기"}
              </p>
              {candidates && (
                <details open>
                  <summary>인식 후보 {candidates.length}개</summary>
                  {candidates.map((x, i) => (
                    <p key={i}>{x.text}</p>
                  ))}
                  {!!candidates.length && (
                    <button onClick={() => change({ cues: candidates })}>
                      기존 자막 교체
                    </button>
                  )}
                </details>
              )}
              <label className="row">
                <input
                  type="checkbox"
                  checked={all}
                  onChange={(e) => setAll(e.target.checked)}
                />
                구간 밖 자막도 표시
              </label>
              {c.cues.map((x, i) => {
                if (
                  !all &&
                  x.startMs < x.endMs &&
                  (x.startMs >= b || x.endMs <= a)
                )
                  return null;
                function patch(v: Partial<Cue>) {
                  change({
                    cues: c.cues.map((y, k) => (k === i ? { ...y, ...v } : y)),
                  });
                }
                return (
                  <article key={i}>
                    <div className="row">
                      <small className="grow">
                        {i + 1} · {time(Math.max(a, x.startMs) - a)} –{" "}
                        {time(Math.min(b, x.endMs) - a)}
                      </small>
                      <button
                        aria-label="자막 재생"
                        onClick={() => {
                          seek(Math.max(a, x.startMs));
                          player.current!.play();
                        }}
                      >
                        <Play />
                      </button>
                      <button
                        aria-label="행 삭제"
                        onClick={() =>
                          change({ cues: c.cues.filter((_, k) => k !== i) })
                        }
                      >
                        <Trash2 />
                      </button>
                    </div>
                    <div className="pair">
                      {num("시작", x.startMs, (startMs) => patch({ startMs }))}
                      {num("종료", x.endMs, (endMs) => patch({ endMs }))}
                    </div>
                    {field("본문", x.text, (text) => patch({ text }))}
                    {field("강조할 단어", x.emphasis ?? "", (emphasis) =>
                      patch({ emphasis }),
                    )}
                    {r.glossary.filter(Boolean).map((t, k) => (
                      <button
                        key={k}
                        onClick={() => patch({ text: x.text + t })}
                      >
                        + {t}
                      </button>
                    ))}
                    {(!x.text.trim() ||
                      x.startMs >= x.endMs ||
                      c.cues.some(
                        (y, k) =>
                          i !== k &&
                          Math.max(a, x.startMs, y.startMs) <
                            Math.min(b, x.endMs, y.endMs),
                      )) && (
                      <small className="error">
                        본문 또는 시간 겹침을 확인하세요.
                      </small>
                    )}
                  </article>
                );
              })}
              <div className="row">
                <button
                  onClick={() => {
                    const startMs = Math.min(b - 1, Math.max(a, now));
                    change({
                      cues: [
                        ...c.cues,
                        {
                          startMs,
                          endMs: Math.min(b, startMs + 2000),
                          text: "",
                        },
                      ],
                    });
                  }}
                >
                  <Plus />행 추가
                </button>
                <button onClick={() => start("srt")}>SRT 저장</button>
              </div>
            </>
          )}
          {tab === "작업" &&
            (!jobs.length ? (
              <p>아직 작업 내역이 없습니다.</p>
            ) : (
              jobs.map((j) => (
                <article key={j.id}>
                  <b>
                    {state[j.type]} · {state[j.status]}
                  </b>{" "}
                  <small>
                    {(dirty || j.revision !== c.revision) && "변경 전"}
                  </small>
                  {running(j) ? (
                    <>
                      <progress value={j.progress} max={100} />
                      {j.progress}%{" "}
                      <button
                        onClick={async () => {
                          await api("jobs/" + j.id + "/cancel", "POST");
                          refresh();
                        }}
                      >
                        취소
                      </button>
                    </>
                  ) : j.status === "succeeded" ? (
                    <>
                      {j.type === "transcribe" ? (
                        <button onClick={() => show("자막")}>
                          자막 후보 보기
                        </button>
                      ) : (
                        <video src={file(j)} controls preload="metadata" />
                      )}
                      <a
                        href={file(j)}
                        download={
                          j.id + (j.type === "transcribe" ? ".srt" : ".mp4")
                        }
                      >
                        다운로드
                      </a>
                    </>
                  ) : (
                    <>
                      <p>{j.error}</p>
                      <button onClick={() => start(j.type)}>
                        현재 편집본으로 재시도
                      </button>
                    </>
                  )}
                </article>
              ))
            ))}
        </section>
      </div>
      <Modal
        opened={modal}
        onClose={() => review(false)}
        title="MP4 내보내기"
        centered
      >
        {[
          "제목과 강조 구절",
          "자막 내용과 타이밍",
          "출처 · " + (p.sourceNote || "미입력"),
          "사용 권한 · " + (p.permission || "직접 확인"),
        ].map((t) => (
          <label className="row" key={t}>
            <input type="checkbox" />
            {t}
          </label>
        ))}
        {field("한 줄 해설", c.comment, (comment) => change({ comment }))}
        <label>
          게시 문구
          <textarea
            rows={5}
            value={c.post ?? post}
            onChange={(e) => change({ post: e.target.value })}
          />
        </label>
        <div className="row">
          <button onClick={() => change({ post: null })}>기본값</button>
          <button onClick={() => navigator.clipboard.writeText(c.post ?? post)}>
            복사
          </button>
          <Button loading={busy} onClick={() => start("export")}>
            MP4 만들기
          </Button>
        </div>
      </Modal>
    </main>
  );
}
window.onunhandledrejection = (e) => alert(e.reason.message);
createRoot(document.getElementById("root")!).render(
  <MantineProvider theme={{ primaryColor: "violet", defaultRadius: "md" }}>
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>
  </MantineProvider>,
);
