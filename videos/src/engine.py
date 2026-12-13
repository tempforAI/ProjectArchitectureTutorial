"""
一个极简的「代码生成讲解视频」引擎。

思路：
- 一个视频由若干「节拍」(Beat) 组成。每个节拍有一段中文旁白和一个绘图函数。
- 旁白先用离线 TTS（MeloTTS 中文模型，通过 sherpa-onnx 运行）合成语音，
  语音有多长，这个节拍就持续多久。
- 绘图函数 draw(c, p) 接收画布和进度 p（0 到 1），根据进度画出动画的当前帧。
- 同一页里的节拍会叠加：后面的节拍绘制时，前面的节拍都以 p=1（完成状态）先画一遍，
  这样架构图可以「一步步搭起来」。节拍设置 new_page=True 时换一页。
- 字幕按标点切成短句，按字数比例分配时间，烧录在画面底部，同时导出 .srt 文件。
- 帧用 Pillow 以 2 倍分辨率绘制再缩小（抗锯齿），通过管道交给 ffmpeg 编码成 H.264。

依赖：pillow、numpy、soundfile、sherpa-onnx，以及系统里的 ffmpeg 和一个中文字体。
"""
from __future__ import annotations

import math
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720          # 输出分辨率
SS = 2                    # 超采样倍数（抗锯齿）
FPS = 24
FONT_PATH = os.getenv("VIDEO_FONT", "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc")
TTS_MODEL_DIR = os.getenv("TTS_MODEL_DIR", "/tmp/models/vits-melo-tts-zh_en")
TTS_SPEED = float(os.getenv("TTS_SPEED", "1.0"))
BEAT_PAD = 0.45           # 每个节拍结束后留一点停顿（秒）

# 配色（深色背景）
BG = (18, 24, 38)
FG = (235, 240, 248)
MUTED = (150, 162, 184)
BLUE = (77, 154, 255)
GREEN = (64, 201, 122)
RED = (240, 88, 88)
AMBER = (247, 181, 56)
PURPLE = (168, 120, 255)
TEAL = (46, 196, 196)
PANEL = (32, 41, 61)

_font_cache: dict[int, ImageFont.FreeTypeFont] = {}


def font(size: int) -> ImageFont.FreeTypeFont:
    s = size * SS
    if s not in _font_cache:
        _font_cache[s] = ImageFont.truetype(FONT_PATH, s)
    return _font_cache[s]


# ---------------------------------------------------------------------------
# 缓动函数与插值
# ---------------------------------------------------------------------------

def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def ease(p: float) -> float:
    """先加速后减速"""
    p = clamp(p)
    return p * p * (3 - 2 * p)


def seg(p: float, start: float, end: float) -> float:
    """把整体进度 p 映射到 [start, end] 这一小段里的局部进度（0~1）"""
    if end <= start:
        return 1.0 if p >= end else 0.0
    return clamp((p - start) / (end - start))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def mix(c1: tuple, c2: tuple, t: float) -> tuple:
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def fade(color: tuple, alpha: float) -> tuple:
    """在深色背景上模拟透明度"""
    return mix(BG, color, clamp(alpha))


# ---------------------------------------------------------------------------
# 画布：所有坐标都按 1280x720 写，内部自动放大 SS 倍
# ---------------------------------------------------------------------------

class Canvas:
    def __init__(self) -> None:
        self.img = Image.new("RGB", (W * SS, H * SS), BG)
        self.d = ImageDraw.Draw(self.img)

    @staticmethod
    def _s(v: float) -> int:
        return int(round(v * SS))

    def text(self, x: float, y: float, s: str, size: int = 28, color=FG, anchor: str = "mm",
             alpha: float = 1.0) -> None:
        if alpha <= 0:
            return
        self.d.text((self._s(x), self._s(y)), s, font=font(size), fill=fade(color, alpha), anchor=anchor)

    def box(self, x: float, y: float, w: float, h: float, label: str = "", color=BLUE, alpha: float = 1.0,
            size: int = 26, fill_alpha: float = 0.18, sub: str = "", radius: int = 14, width: int = 3) -> None:
        """以 (x, y) 为中心画一个圆角框，appear 时从 0.9 倍缩放到 1 倍"""
        if alpha <= 0:
            return
        k = lerp(0.9, 1.0, ease(alpha))
        w2, h2 = w * k / 2, h * k / 2
        fill = mix(BG, color, fill_alpha * clamp(alpha))
        self.d.rounded_rectangle(
            [self._s(x - w2), self._s(y - h2), self._s(x + w2), self._s(y + h2)],
            radius=self._s(radius), fill=fill, outline=fade(color, alpha), width=self._s(width) // 1)
        if label:
            dy = -12 if sub else 0
            self.text(x, y + dy, label, size, FG, alpha=alpha)
        if sub:
            self.text(x, y + 18, sub, int(size * 0.68), MUTED, alpha=alpha)

    def line(self, x1, y1, x2, y2, color=MUTED, width: int = 3, p: float = 1.0, arrow: bool = True,
             dash: bool = False) -> None:
        """从 (x1,y1) 画到 (x2,y2)，p 控制画到哪里（用来做「箭头生长」动画）"""
        if p <= 0:
            return
        ex, ey = lerp(x1, x2, p), lerp(y1, y2, p)
        if dash:
            n = int(math.hypot(ex - x1, ey - y1) / 12)
            for i in range(0, n, 2):
                a, b = i / max(n, 1), min((i + 1) / max(n, 1), 1)
                self.d.line([(self._s(lerp(x1, ex, a)), self._s(lerp(y1, ey, a))),
                             (self._s(lerp(x1, ex, b)), self._s(lerp(y1, ey, b)))],
                            fill=color, width=self._s(width))
        else:
            self.d.line([(self._s(x1), self._s(y1)), (self._s(ex), self._s(ey))], fill=color, width=self._s(width))
        if arrow and p > 0.05:
            ang = math.atan2(ey - y1, ex - x1)
            L = 14
            pts = [(ex, ey),
                   (ex - L * math.cos(ang - 0.45), ey - L * math.sin(ang - 0.45)),
                   (ex - L * math.cos(ang + 0.45), ey - L * math.sin(ang + 0.45))]
            self.d.polygon([(self._s(a), self._s(b)) for a, b in pts], fill=color)

    def dot(self, x: float, y: float, r: float = 9, color=AMBER, alpha: float = 1.0) -> None:
        if alpha <= 0:
            return
        c = fade(color, alpha)
        self.d.ellipse([self._s(x - r), self._s(y - r), self._s(x + r), self._s(y + r)], fill=c)

    def rect(self, x1, y1, x2, y2, color=PANEL, outline=None, radius: int = 8) -> None:
        self.d.rounded_rectangle([self._s(x1), self._s(y1), self._s(x2), self._s(y2)],
                                 radius=self._s(radius), fill=color, outline=outline, width=self._s(2))

    def bar(self, x: float, y: float, w_full: float, h: float, p: float, color=BLUE) -> None:
        """从左向右生长的横条"""
        if p <= 0:
            return
        self.d.rounded_rectangle([self._s(x), self._s(y - h / 2), self._s(x + w_full * ease(p)), self._s(y + h / 2)],
                                 radius=self._s(6), fill=color)

    def check(self, x: float, y: float, ok: bool, alpha: float = 1.0, size: int = 30) -> None:
        """画一个对勾（ok=True）或叉（ok=False）。用线条画，不依赖字体里有没有这个符号。"""
        if alpha <= 0:
            return
        r = size / 2
        col, w = fade(GREEN if ok else RED, alpha), self._s(5)
        if ok:
            pts = [(x - r * 0.8, y), (x - r * 0.2, y + r * 0.6), (x + r * 0.9, y - r * 0.7)]
            self.d.line([(self._s(a), self._s(b)) for a, b in pts], fill=col, width=w, joint="curve")
        else:
            self.d.line([(self._s(x - r * 0.7), self._s(y - r * 0.7)), (self._s(x + r * 0.7), self._s(y + r * 0.7))], fill=col, width=w)
            self.d.line([(self._s(x - r * 0.7), self._s(y + r * 0.7)), (self._s(x + r * 0.7), self._s(y - r * 0.7))], fill=col, width=w)

    def title(self, s: str, alpha: float = 1.0) -> None:
        self.text(64, 58, s, 34, FG, anchor="lm", alpha=alpha)
        self.d.line([(self._s(64), self._s(88)), (self._s(64 + 120 * ease(alpha)), self._s(88))],
                    fill=BLUE, width=self._s(4))

    def frame(self) -> Image.Image:
        return self.img.resize((W, H), Image.LANCZOS)


def along(points: list[tuple[float, float]], p: float) -> tuple[float, float]:
    """沿一条折线移动：p=0 在起点，p=1 在终点。用来画「请求在系统里流动」。"""
    p = clamp(p)
    lens = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:])]
    total = sum(lens) or 1
    dist = p * total
    for (a, b), L in zip(zip(points, points[1:]), lens):
        if dist <= L:
            t = dist / L if L else 0
            return lerp(a[0], b[0], t), lerp(a[1], b[1], t)
        dist -= L
    return points[-1]


# ---------------------------------------------------------------------------
# 节拍、TTS、字幕
# ---------------------------------------------------------------------------

DrawFn = Callable[[Canvas, float], None]


@dataclass
class Beat:
    narration: str
    draw: DrawFn
    new_page: bool = False
    hold: float = 0.0           # 额外停留时间（秒）
    duration: float = 0.0       # 由 TTS 决定
    audio: np.ndarray = field(default=None, repr=False)


_tts = None


def tts_engine():
    global _tts
    if _tts is None:
        import sherpa_onnx
        d = TTS_MODEL_DIR
        cfg = sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(
                vits=sherpa_onnx.OfflineTtsVitsModelConfig(
                    model=f"{d}/model.onnx", lexicon=f"{d}/lexicon.txt",
                    tokens=f"{d}/tokens.txt", dict_dir=f"{d}/dict"),
                num_threads=4),
            rule_fsts=f"{d}/date.fst,{d}/number.fst,{d}/phone.fst",
        )
        _tts = sherpa_onnx.OfflineTts(cfg)
    return _tts


SAMPLE_RATE = 44100


def synthesize(text: str) -> np.ndarray:
    a = tts_engine().generate(text, sid=0, speed=TTS_SPEED)
    assert a.sample_rate == SAMPLE_RATE, a.sample_rate
    return np.asarray(a.samples, dtype=np.float32)


def split_subtitles(text: str, max_len: int = 24) -> list[str]:
    """按标点把旁白切成适合一行显示的短句"""
    parts = [s for s in re.split(r"(?<=[。！？；，、：])", text) if s.strip()]
    lines: list[str] = []
    cur = ""
    for part in parts:
        if len(cur) + len(part) <= max_len:
            cur += part
        else:
            if cur:
                lines.append(cur)
            while len(part) > max_len:
                lines.append(part[:max_len])
                part = part[max_len:]
            cur = part
    if cur:
        lines.append(cur)
    return [l.rstrip("，、；：") for l in lines]


def fmt_srt(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def draw_subtitle(c: Canvas, s: str) -> None:
    if not s:
        return
    f = font(26)
    tw = c.d.textlength(s, font=f) / SS
    x1, x2 = W / 2 - tw / 2 - 18, W / 2 + tw / 2 + 18
    c.rect(x1, H - 74, x2, H - 30, color=(8, 11, 18), radius=10)
    c.text(W / 2, H - 52, s, 26, FG)


def render(beats: list[Beat], out_path: str, watermark: str = "") -> None:
    # 1. 合成每个节拍的语音，确定时长
    for i, b in enumerate(beats):
        b.audio = synthesize(b.narration)
        b.duration = len(b.audio) / SAMPLE_RATE + BEAT_PAD + b.hold
        print(f"  [TTS] 节拍 {i + 1}/{len(beats)}：{b.duration:.1f} 秒")

    # 2. 拼接音频（每个节拍的语音后面补静音），并生成字幕时间轴
    chunks, subs = [], []
    t = 0.0
    for b in beats:
        pad = np.zeros(int(round(b.duration * SAMPLE_RATE)) - len(b.audio), dtype=np.float32)
        chunks += [b.audio, pad]
        speech = len(b.audio) / SAMPLE_RATE
        lines = split_subtitles(b.narration)
        total_chars = sum(len(l) for l in lines) or 1
        st = t
        for l in lines:
            dur = speech * len(l) / total_chars
            subs.append((st, st + dur, l))
            st += dur
        t += b.duration
    audio = np.concatenate(chunks)
    total = t

    tmp = tempfile.mkdtemp(prefix="video_")
    wav = os.path.join(tmp, "narration.wav")
    sf.write(wav, audio, SAMPLE_RATE)

    srt_path = os.path.splitext(out_path)[0] + ".srt"
    with open(srt_path, "w", encoding="utf-8") as f:
        for i, (a, b, s) in enumerate(subs, 1):
            f.write(f"{i}\n{fmt_srt(a)} --> {fmt_srt(b)}\n{s}\n\n")

    # 3. 逐帧绘制，交给 ffmpeg 编码
    n_frames = int(math.ceil(total * FPS))
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", wav,
           "-c:v", "libx264", "-preset", "slow", "-crf", "28", "-pix_fmt", "yuv420p", "-tune", "animation",
           "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100",   # 把音量统一到常见的响度标准
           "-c:a", "aac", "-b:a", "64k", "-ac", "1",
           "-movflags", "+faststart", "-shortest", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    starts = []
    acc = 0.0
    for b in beats:
        starts.append(acc)
        acc += b.duration

    for fi in range(n_frames):
        ft = fi / FPS
        idx = max(i for i, s in enumerate(starts) if s <= ft)
        page_start = max(i for i in range(idx + 1) if i == 0 or beats[i].new_page)
        c = Canvas()
        for j in range(page_start, idx + 1):
            if j < idx:
                p = 1.0
            else:
                # 动画在语音时长的前 85% 内完成，剩下的时间画面保持
                anim_len = max((len(beats[j].audio) / SAMPLE_RATE) * 0.85, 0.5)
                p = clamp((ft - starts[j]) / anim_len)
            beats[j].draw(c, p)
        if watermark:
            c.text(W - 40, 30, watermark, 16, MUTED, anchor="rm")
        sub = next((s for a, b, s in subs if a <= ft < b), "")
        draw_subtitle(c, sub)
        proc.stdin.write(c.frame().tobytes())
        if fi % (FPS * 10) == 0:
            print(f"  [画面] {ft:.0f}s / {total:.0f}s")
    proc.stdin.close()
    proc.wait()
    print(f"完成：{out_path}（{total:.1f} 秒），字幕：{srt_path}")
