import {
  useState,
  useRef,
  useEffect,
  type PointerEvent,
  type RefObject,
} from "react";
import { Button } from "@mantine/core";
import { Upload, Trash2, Check } from "lucide-react";
import type { Preset, Cue } from "./main";
export type Design = {
  font: string;
  size: number;
  ink: string;
  highlight: string;
  outline: number;
  edge: string;
  shadow: number;
  box: string;
  opacity: number;
  x: number;
  y: number;
  effect: string;
  fit: string;
  zoom: number;
  panX: number;
  panY: number;
  background: string;
  blur: number;
  color: string;
  image: string;
  logo: string;
  logoSize: number;
  logoX: number;
  logoY: number;
  music: string;
  offset: number;
  original: number;
  volume: number;
  fadeIn: number;
  fadeOut: number;
  duck: boolean;
};
type Asset = { id: string; kind: string; name: string; duration?: number };
type Theme = {
  id: string;
  channel: string;
  name: string;
  design: Design;
  preset: Preset;
};
export type Library = {
  defaults: Design;
  assets: Asset[];
  themes: Theme[];
  fonts: string[];
};
type Update = (patch: Partial<Design>) => void;
const path = (id: string) => "/api/assets/" + id;
export function Panel({
  tab,
  s,
  set,
  library,
  preset,
  apply,
  api,
  refresh,
}: {
  tab: string;
  s: Design;
  set: Update;
  library: Library;
  preset: Preset;
  apply: (theme: Theme) => void;
  api: (url: string, method: string, body?: unknown) => Promise<any>;
  refresh: () => Promise<unknown>;
}) {
  const currentUpdate = useRef(set);
  currentUpdate.current = set;
  const [name, rename] = useState(""),
    [channel, group] = useState(""),
    [filter, choose] = useState(""),
    [busy, wait] = useState(false);
  const { assets, themes, defaults } = library;
  function range(
    key: keyof Design,
    label: string,
    max = 100,
    min = 0,
    unit = "%",
  ) {
    return (
      <label className="slider">
        {label}
        <output>
          {s[key]}
          {unit}
        </output>
        <input
          aria-label={label}
          type="range"
          min={min}
          max={max}
          value={Number(s[key])}
          onChange={(e) => set({ [key]: +e.target.value })}
        />
      </label>
    );
  }
  function color(key: keyof Design, label: string) {
    return (
      <label className="swatch">
        {label}
        <input
          aria-label={label}
          type="color"
          value={String(s[key])}
          onChange={(e) => set({ [key]: e.target.value })}
        />
      </label>
    );
  }
  function options(
    key: keyof Design,
    label: string,
    values: Record<string, string>,
  ) {
    return (
      <label>
        {label}
        <select
          value={String(s[key])}
          onChange={(e) => set({ [key]: e.target.value })}
        >
          {Object.entries(values).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      </label>
    );
  }
  function media(key: "music" | "image" | "logo" | "font", label: string) {
    const kind = key === "logo" ? "image" : key;
    const accept =
      kind === "font"
        ? ".ttf,.otf"
        : kind === "music"
          ? ".mp3,.wav"
          : ".jpg,.jpeg,.png";
    const all = assets.filter((x) => x.kind === kind);
    const selected = all.find((x) => x.id === s[key]);
    function pick(id: string) {
      currentUpdate.current({
        [key]: id,
        ...(key === "music"
          ? { offset: 0 }
          : key === "image"
            ? { background: id ? "image" : "blur" }
            : {}),
      });
    }
    return (
      <div className="material">
        <label>
          {label}
          <select value={s[key]} onChange={(e) => pick(e.target.value)}>
            {key === "font" ? (
              library.fonts.map((f) => <option key={f}>{f}</option>)
            ) : (
              <option value="">없음</option>
            )}
            {all.map((x) => (
              <option key={x.id} value={x.id}>
                {x.name}
              </option>
            ))}
          </select>
        </label>
        <label className="upload">
          <Upload size={15} />
          {busy ? "등록 중" : accept + " 추가"}
          <input
            hidden
            type="file"
            accept={accept}
            disabled={busy}
            onChange={async (e) => {
              const file = e.target.files?.[0];
              if (!file) return;
              e.target.value = "";
              const form = new FormData();
              form.append("file", file);
              wait(true);
              try {
                const x = await api("assets", "POST", form);
                await refresh();
                pick(x.id);
              } finally {
                wait(false);
              }
            }}
          />
        </label>
        {selected && kind === "image" && (
          <img src={path(selected.id)} alt={label} />
        )}
        {selected && kind === "music" && (
          <audio controls src={path(selected.id)} />
        )}
      </div>
    );
  }
  async function save() {
    const data = {
      name: name.trim(),
      channel: channel.trim(),
      design: s,
      preset,
    };
    if (!data.name) return;
    wait(true);
    try {
      await api("themes", "POST", data);
      await refresh();
      choose("");
      rename("");
    } finally {
      wait(false);
    }
  }
  async function remove(id: string) {
    if (Object.values(s).includes(id)) {
      alert("현재 설정에서 이 소재를 먼저 해제하세요.");
      return;
    }
    if (confirm("보관함에서 삭제할까요? 저장된 클립은 유지됩니다.")) {
      await api("library/" + id, "DELETE");
      await refresh();
    }
  }
  if (tab === "스타일")
    return (
      <>
        {media("font", "자막 폰트")}
        {range("size", "글자 크기", 110, 24, "px")}
        <div className="pair">
          {color("ink", "글자색")}
          {color("highlight", "강조색")}
        </div>
        <small>자막 탭에서 행마다 강조할 단어를 지정하세요.</small>
        <div className="pair">
          {color("edge", "외곽선")}
          {color("box", "배경색")}
        </div>
        {range("outline", "외곽선 두께", 10, 0, "px")}
        {range("shadow", "그림자", 12, 0, "px")}
        {range("opacity", "배경 불투명도")}
        {options("effect", "등장 효과", {
          none: "없음",
          fade: "서서히 표시",
          rise: "아래에서 위로",
          pop: "팝업",
        })}
        <p>미리보기에서 자막을 드래그해 이동하세요.</p>
        {range("x", "가로 위치")}
        {range("y", "세로 위치")}
      </>
    );
  if (tab === "화면")
    return (
      <>
        {options("fit", "화면 배치", {
          contain: "원본 전체 유지",
          cover: "세로 화면 채우기",
          crop: "직접 크롭",
        })}
        {s.fit === "crop" && (
          <>
            {range("zoom", "확대", 300, 100)}
            {range("panX", "가로 초점")}
            {range("panY", "세로 초점")}
          </>
        )}
        {s.fit === "contain" && (
          <>
            {options("background", "배경", {
              blur: "원본 블러",
              solid: "단색",
              image: "이미지",
            })}
            {s.background === "blur" && range("blur", "블러 강도", 30, 0, "")}
            {s.background === "solid" && color("color", "배경색")}
            {s.background === "image" && media("image", "배경 이미지")}
          </>
        )}
        {media("logo", "로고")}
        {s.logo && (
          <>
            {range("logoSize", "로고 크기", 45, 4)}
            {range("logoX", "로고 가로 위치")}
            {range("logoY", "로고 세로 위치")}
          </>
        )}
      </>
    );
  if (tab === "음악")
    return (
      <>
        {range("original", "원본 음량")}
        {media("music", "배경음악")}
        {s.music && (
          <>
            {range("volume", "음악 음량")}
            <label>
              음악 시작점 (ms)
              <input
                type="number"
                min="0"
                max={(assets.find((x) => x.id === s.music)?.duration || 1) - 1}
                value={s.offset}
                onChange={(e) =>
                  set({ offset: Math.max(0, Math.round(+e.target.value)) })
                }
              />
            </label>
            {range("fadeIn", "페이드 인", 10000, 0, "ms")}
            {range("fadeOut", "페이드 아웃", 10000, 0, "ms")}
            <label className="row">
              <input
                type="checkbox"
                checked={s.duck}
                onChange={(e) => set({ duck: e.target.checked })}
              />
              원본 소리가 클 때 음악 줄이기
            </label>
            <small>
              짧은 음악은 시작점부터 반복됩니다. 자동 음량 조절은 검수 영상과
              최종본에 적용됩니다.
            </small>
          </>
        )}
        <p>사용 권한이 있는 파일만 등록하세요.</p>
      </>
    );
  if (tab === "템플릿")
    return (
      <>
        <p>
          자막 스타일, 화면, 음악, 브랜드를 저장합니다. 제목과 자막 본문은
          유지됩니다.
        </p>
        <label>
          채널명
          <input
            maxLength={80}
            value={channel}
            onChange={(e) => group(e.target.value)}
          />
        </label>
        <label>
          템플릿 이름
          <input
            maxLength={80}
            value={name}
            onChange={(e) => rename(e.target.value)}
          />
        </label>
        <Button
          fullWidth
          disabled={!name.trim() || busy}
          onClick={() => save()}
        >
          새 템플릿 저장
        </Button>
        <label>
          채널 필터
          <select value={filter} onChange={(e) => choose(e.target.value)}>
            <option value="">전체 채널</option>
            {Array.from(
              new Set(themes.map((x) => x.channel).filter(Boolean)),
            ).map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        </label>
        {themes
          .filter((t) => !filter || filter === t.channel)
          .map((t) => (
            <article key={t.id}>
              <small>{t.channel || "공통"}</small>
              <h4>{t.name}</h4>
              <div className="row">
                <button
                  onClick={() => {
                    apply(t);
                    group(t.channel);
                    rename(t.name);
                  }}
                >
                  <Check />
                  적용
                </button>
                <button
                  disabled={busy}
                  onClick={async () => {
                    if (confirm("현재 설정으로 이 템플릿을 덮어쓸까요?")) {
                      await api("themes/" + t.id, "PUT", {
                        ...t,
                        design: s,
                        preset,
                      });
                      await refresh();
                    }
                  }}
                >
                  덮어쓰기
                </button>
                <button
                  onClick={async () => {
                    const newName = prompt("템플릿 이름", t.name)?.trim();
                    if (!newName) return;
                    const newChannel = prompt("채널명", t.channel);
                    if (newChannel === null) return;
                    await api("themes/" + t.id, "PUT", {
                      ...t,
                      name: newName,
                      channel: newChannel.trim(),
                    });
                    choose("");
                    await refresh();
                  }}
                >
                  이름 변경
                </button>
                <button aria-label="템플릿 삭제" onClick={() => remove(t.id)}>
                  <Trash2 />
                </button>
              </div>
            </article>
          ))}
        <button
          onClick={() =>
            apply({
              name: "",
              id: "",
              channel: "",
              design: defaults,
              preset: { brandText: "", cta: "", hashtags: [], glossary: [] },
            })
          }
        >
          기본 설정 복원
        </button>
        <details>
          <summary>소재 보관함 ({assets.length})</summary>
          {assets.map((x) => (
            <div className="row" key={x.id}>
              <small className="grow">{x.name}</small>
              <button aria-label="소재 삭제" onClick={() => remove(x.id)}>
                <Trash2 />
              </button>
            </div>
          ))}
        </details>
      </>
    );
  return null;
}

export function Caption({ s, set, cue }: { s: Design; set: Update; cue: Cue }) {
  const text = cue.text,
    word = cue.emphasis?.trim(),
    at = word ? text.indexOf(word) : -1;
  const drag = useRef<{ x: number; y: number } | undefined>(undefined);
  const custom = s.font.includes(".");
  function move(e: PointerEvent<HTMLSpanElement>) {
    if (!drag.current) return;
    const rect = e.currentTarget.parentElement!.getBoundingClientRect();
    const pct = (n: number) => Math.round(Math.max(0, Math.min(100, n * 100)));
    set({
      x: pct((e.clientX - rect.left - drag.current.x) / rect.width),
      y: pct((e.clientY - rect.top - drag.current.y) / rect.height),
    });
  }
  return (
    <>
      {custom && /^[a-f0-9]{32}\.(ttf|otf)$/.test(s.font) && (
        <style>
          {"@font-face{font-family:studio" +
            s.font.slice(0, 32) +
            ";src:url(" +
            path(s.font) +
            ")}"}
        </style>
      )}
      <span
        key={s.effect + cue.startMs}
        className={"caption " + s.effect}
        style={{
          fontFamily: custom ? "studio" + s.font.slice(0, 32) : s.font,
          fontSize: s.size / 10.8 + "cqw",
          color: s.ink,
          backgroundColor:
            s.box +
            Math.round(s.opacity * 2.55)
              .toString(16)
              .padStart(2, "0"),
          left: s.x + "%",
          top: s.y + "%",
          WebkitTextStroke: s.outline / 10.8 + "cqw " + s.edge,
          textShadow: s.shadow
            ? "0 " + s.shadow / 10.8 + "cqw 0 #0009"
            : "none",
        }}
        onPointerDown={(e) => {
          const box = e.currentTarget.getBoundingClientRect();
          drag.current = {
            x: e.clientX - box.left - box.width / 2,
            y: e.clientY - box.top - box.height / 2,
          };
          e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerMove={move}
        onLostPointerCapture={() => (drag.current = undefined)}
      >
        {word && at >= 0 ? (
          <>
            {text.slice(0, at)}
            <em style={{ color: s.highlight }}>{word}</em>
            {text.slice(at + word.length)}
          </>
        ) : (
          text
        )}
      </span>
    </>
  );
}

export function Soundtrack({
  s,
  player,
  a,
  b,
}: {
  s: Design;
  player: RefObject<HTMLVideoElement | null>;
  a: number;
  b: number;
}) {
  const music = useRef<HTMLAudioElement>(null);
  useEffect(() => {
    if (player.current) player.current.volume = s.original / 100;
  }, [s.original, player]);
  useEffect(() => {
    const v = player.current,
      m = music.current;
    if (!v || !m) return;
    function sync() {
      if (!v || !m) return;
      const t = v.currentTime * 1000;
      const span = m.duration * 1000 - s.offset;
      if (v.paused || t < a || t >= b || !(span > 0)) {
        m.pause();
        return;
      }
      const target = (s.offset + ((t - a) % span)) / 1000;
      if (Math.abs(m.currentTime - target) > 0.15 || m.paused)
        m.currentTime = target;
      m.volume = v.muted
        ? 0
        : (s.volume / 100) *
          Math.min(
            1,
            (t - a) / Math.max(1, s.fadeIn),
            (b - t) / Math.max(1, s.fadeOut),
          );
      if (m.paused) m.play().catch(() => {});
    }
    const timer = setInterval(sync, 80);
    v.addEventListener("play", sync);
    return () => {
      clearInterval(timer);
      m.pause();
      v.removeEventListener("play", sync);
    };
  }, [s, player, a, b]);
  return s.music ? (
    <audio ref={music} src={path(s.music)} preload="auto" />
  ) : null;
}
