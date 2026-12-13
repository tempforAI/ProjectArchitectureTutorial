"""
explainer：用代码生成「讲解动画视频」的小引擎（第二版）

核心概念
--------
- Video（视频）由多个 Scene（场景，一页画面）组成。
- Scene 里用 say() 说一段旁白（一个「节拍」），再用 add() 往画面里放元素。
  add() 的 at 参数决定元素什么时候出现：
    at="备菜台"  → 旁白念到「备菜台」这几个字时出现（按字数比例估算时间）
    at=0.3       → 这段旁白进行到 30% 时出现
    at=None      → 本节拍内没指定时间的元素，自动均匀错开出现
- 旁白用离线 TTS 合成，语音多长，节拍就多长。字幕按标点自动切分、同步显示。
- 绘图用 pycairo（矢量、抗锯齿、半透明），emoji 插画用 Noto Color Emoji。

预览（不合成语音，按估算时长画出每个节拍结束时的画面，拼成一张总览图）：
    python 某个视频脚本.py --preview /tmp/preview.png
正式生成：
    python 某个视频脚本.py ../输出.mp4
"""
from __future__ import annotations

import math
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from typing import Iterable, Sequence

import cairo
import numpy as np

W, H = 1280, 720
FPS = 24
FONT = os.getenv("VIDEO_FONT_FAMILY", "WenQuanYi Zen Hei")
MONO = os.getenv("VIDEO_MONO_FAMILY", "WenQuanYi Zen Hei Mono")
EMOJI_FONT = os.getenv("VIDEO_EMOJI_FONT", "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf")
TTS_MODEL_DIR = os.getenv("TTS_MODEL_DIR", "/tmp/models/melo-custom")
TTS_SPEED = float(os.getenv("TTS_SPEED", "1.0"))
SAMPLE_RATE = 44100
BEAT_PAD = 0.35          # 每段旁白后的停顿
SCENE_PAD = 0.6          # 每个场景结束后的停顿
APPEAR = 0.6             # 元素出现动画时长
FADE = 0.35              # 场景切换淡入淡出时长


# ---------------------------------------------------------------------------
# 颜色
# ---------------------------------------------------------------------------

def hexc(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


FG = hexc("#EEF2FA")
MUTED = hexc("#9AA7C2")
DIM = hexc("#5D6A86")
BLUE = hexc("#4D9AFF")
GREEN = hexc("#3DD68C")
RED = hexc("#FF5D6C")
AMBER = hexc("#FFB938")
PURPLE = hexc("#A879FF")
TEAL = hexc("#2CCFCF")
PINK = hexc("#FF6FB5")
ORANGE = hexc("#FF8A3D")
WHITE = (1.0, 1.0, 1.0)
INK = hexc("#0D1220")

PALETTE = {"blue": BLUE, "green": GREEN, "red": RED, "amber": AMBER, "purple": PURPLE,
           "teal": TEAL, "pink": PINK, "orange": ORANGE}


# ---------------------------------------------------------------------------
# 缓动与小工具
# ---------------------------------------------------------------------------

def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else hi if x > hi else x


def ease(p: float) -> float:
    p = clamp(p)
    return 1 - (1 - p) ** 3          # ease-out cubic


def ease_io(p: float) -> float:
    p = clamp(p)
    return p * p * (3 - 2 * p)


def back(p: float) -> float:
    """带一点回弹的出现效果"""
    p = clamp(p)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (p - 1) ** 3 + c1 * (p - 1) ** 2


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


# ---------------------------------------------------------------------------
# 绘图基础
# ---------------------------------------------------------------------------

def rrect(cx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = min(r, w / 2, h / 2)
    cx.new_sub_path()
    cx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cx.close_path()


def set_rgba(cx: cairo.Context, c: Sequence[float], a: float = 1.0) -> None:
    cx.set_source_rgba(c[0], c[1], c[2], a)


def font(cx: cairo.Context, size: float, bold: bool = False, mono: bool = False) -> None:
    cx.select_font_face(MONO if mono else FONT, cairo.FONT_SLANT_NORMAL,
                        cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    cx.set_font_size(size)


def text_width(cx: cairo.Context, s: str) -> float:
    return cx.text_extents(s).x_advance


def draw_text(cx: cairo.Context, x: float, y: float, s: str, size: float = 26, color=FG, alpha: float = 1.0,
              align: str = "center", bold: bool = False, mono: bool = False) -> float:
    """在 (x, y) 处画一行字，y 是文字的垂直中心。返回文字宽度。
    注意：文字字体里没有彩色 emoji，emoji 要用 Emoji 元素或 draw_emoji 单独画。"""
    if alpha <= 0 or not s:
        return 0.0
    font(cx, size, bold, mono)
    w = text_width(cx, s)
    if align == "center":
        x0 = x - w / 2
    elif align == "right":
        x0 = x - w
    else:
        x0 = x
    cx.move_to(x0, y + size * 0.36)
    set_rgba(cx, color, alpha)
    cx.show_text(s)
    return w


def wrap(cx: cairo.Context, s: str, size: float, max_w: float, mono: bool = False, bold: bool = False) -> list[str]:
    """按宽度自动换行（中文逐字，英文单词尽量不拆）。bold 要和实际绘制时一致，否则粗体会超宽"""
    font(cx, size, bold=bold, mono=mono)
    lines: list[str] = []
    for para in s.split("\n"):
        tokens = re.findall(r"[A-Za-z0-9_\-./:+#%@]+|\s+|.", para)
        cur = ""
        for tk in tokens:
            if text_width(cx, cur + tk) <= max_w or not cur:
                cur += tk
            else:
                lines.append(cur.rstrip())
                cur = tk.lstrip()
        lines.append(cur)
    return lines


def draw_paragraph(cx: cairo.Context, x: float, y: float, s: str, size: float, max_w: float, color=FG,
                   alpha: float = 1.0, align: str = "left", line_h: float = 1.45) -> float:
    lines = wrap(cx, s, size, max_w)
    for i, ln in enumerate(lines):
        draw_text(cx, x, y + i * size * line_h, ln, size, color, alpha, align)
    return len(lines) * size * line_h


def shadow(cx: cairo.Context, x: float, y: float, w: float, h: float, r: float, alpha: float) -> None:
    """柔和阴影：叠几层逐渐变大的半透明圆角矩形"""
    for i in range(6, 0, -1):
        rrect(cx, x - i * 1.5, y + 6 - i * 0.5, w + i * 3, h + i * 3, r + i * 2)
        cx.set_source_rgba(0, 0, 0, 0.05 * alpha)
        cx.fill()


# ---------------------------------------------------------------------------
# Emoji 插画（用 Pillow 渲染彩色 emoji，缓存成 cairo 图像）
# ---------------------------------------------------------------------------

_emoji_cache: dict[str, cairo.ImageSurface] = {}


def emoji_surface(ch: str) -> cairo.ImageSurface:
    if ch not in _emoji_cache:
        from PIL import Image, ImageDraw, ImageFont
        f = ImageFont.truetype(EMOJI_FONT, 109)
        im = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((80, 80), ch, font=f, embedded_color=True, anchor="mm")
        bbox = im.getbbox() or (0, 0, 160, 160)
        im = im.crop(bbox)
        side = max(im.size)
        sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        sq.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
        arr = np.array(sq, dtype=np.float32)
        a = arr[..., 3:4] / 255.0
        bgra = np.concatenate([arr[..., 2:3] * a, arr[..., 1:2] * a, arr[..., 0:1] * a, arr[..., 3:4]], axis=2)
        data = bgra.astype(np.uint8).copy(order="C")
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, side, side)
        stride = surf.get_stride()
        buf = surf.get_data()
        view = np.ndarray(shape=(side, stride // 4, 4), dtype=np.uint8, buffer=buf)
        view[:, :side, :] = data
        surf.mark_dirty()
        _emoji_cache[ch] = surf
    return _emoji_cache[ch]


def draw_emoji(cx: cairo.Context, x: float, y: float, ch: str, size: float, alpha: float = 1.0,
               scale: float = 1.0, rot: float = 0.0) -> None:
    if alpha <= 0 or not ch:
        return
    s = emoji_surface(ch)
    k = size * scale / s.get_width()
    cx.save()
    cx.translate(x, y)
    if rot:
        cx.rotate(rot)
    cx.scale(k, k)
    cx.set_source_surface(s, -s.get_width() / 2, -s.get_height() / 2)
    cx.get_source().set_filter(cairo.FILTER_GOOD)
    cx.paint_with_alpha(alpha)
    cx.restore()


# ---------------------------------------------------------------------------
# 元素基类
# ---------------------------------------------------------------------------

class El:
    """画面元素。t_on：出现时刻（秒，相对视频开头）；t_off：开始消失的时刻。"""
    appear = APPEAR

    def __init__(self) -> None:
        self.t_on = 0.0
        self.t_off: float | None = None
        self._at = None
        self._beat = None
        self._hide = None

    # 子类实现：a 是出现进度（0~1，已缓动），t 是出现后经过的秒数
    def draw(self, cx: cairo.Context, a: float, t: float) -> None:
        raise NotImplementedError

    def anchor(self) -> tuple[float, float, float, float]:
        """返回 (中心x, 中心y, 半宽, 半高)，给箭头计算连接点用"""
        return (getattr(self, "x", 0), getattr(self, "y", 0), 0, 0)

    def render(self, cx: cairo.Context, now: float, page_alpha: float) -> None:
        if now < self.t_on:
            return
        a = clamp((now - self.t_on) / self.appear)
        alpha = page_alpha
        if self.t_off is not None and now >= self.t_off:
            alpha *= 1 - clamp((now - self.t_off) / 0.4)
            if alpha <= 0:
                return
        cx.save()
        cx.push_group()
        self.draw(cx, a, now - self.t_on)
        cx.pop_group_to_source()
        cx.paint_with_alpha(alpha)
        cx.restore()

    def animating(self, now: float) -> bool:
        return self.t_on <= now <= self.t_on + self.appear or (
            self.t_off is not None and self.t_off <= now <= self.t_off + 0.4)


def _edge_point(el_or_pt, toward: tuple[float, float], pad: float = 6) -> tuple[float, float]:
    if isinstance(el_or_pt, El):
        x, y, hw, hh = el_or_pt.anchor()
    else:
        x, y = el_or_pt
        hw = hh = 0
    if hw == 0 and hh == 0:
        return x, y
    dx, dy = toward[0] - x, toward[1] - y
    if dx == 0 and dy == 0:
        return x, y
    sx = (hw + pad) / abs(dx) if dx else float("inf")
    sy = (hh + pad) / abs(dy) if dy else float("inf")
    s = min(sx, sy)
    return x + dx * s, y + dy * s


def _center(el_or_pt) -> tuple[float, float]:
    if isinstance(el_or_pt, El):
        a = el_or_pt.anchor()
        return a[0], a[1]
    return el_or_pt


# ---------------------------------------------------------------------------
# 具体元素
# ---------------------------------------------------------------------------

class Text(El):
    def __init__(self, x, y, text, size=28, color=FG, align="center", bold=False, max_w=None, mono=False):
        super().__init__()
        self.x, self.y, self.text, self.size, self.color = x, y, text, size, color
        self.align, self.bold, self.max_w, self.mono = align, bold, max_w, mono

    def draw(self, cx, a, t):
        dy = (1 - ease(a)) * 14
        if self.max_w:
            lines = wrap(cx, self.text, self.size, self.max_w)
            for i, ln in enumerate(lines):
                draw_text(cx, self.x, self.y + dy + i * self.size * 1.45, ln, self.size, self.color, ease(a),
                          self.align, self.bold)
        else:
            draw_text(cx, self.x, self.y + dy, self.text, self.size, self.color, ease(a), self.align, self.bold,
                      self.mono)


class Emoji(El):
    """一个 emoji 插画。float_amp>0 时会轻轻上下浮动。"""

    def __init__(self, x, y, ch, size=80, float_amp=0.0, rot=0.0):
        super().__init__()
        self.x, self.y, self.ch, self.size, self.float_amp, self.rot = x, y, ch, size, float_amp, rot

    def anchor(self):
        return (self.x, self.y, self.size / 2, self.size / 2)

    def draw(self, cx, a, t):
        fy = math.sin(t * 2.2) * self.float_amp if self.float_amp else 0
        draw_emoji(cx, self.x, self.y + fy, self.ch, self.size, clamp(a * 1.5), back(a), self.rot)

    def animating(self, now):
        return super().animating(now) or (self.float_amp > 0 and now >= self.t_on)


class Card(El):
    """
    玻璃质感的卡片。可以带 emoji 图标（icon）、标题（title）、副标题（sub）。
    layout="row"：图标在左、文字在右；layout="col"：图标在上、文字在下（适合画架构图节点）。
    """

    def __init__(self, x, y, w, h, title="", sub="", icon="", color=BLUE, layout="row", size=26,
                 sub_size=None, fill=0.16, radius=16, bold=True, icon_size=None, align="center"):
        super().__init__()
        self.x, self.y, self.w, self.h = x, y, w, h
        self.title, self.sub, self.icon, self.color, self.layout = title, sub, icon, color, layout
        self.size, self.sub_size = size, sub_size or max(16, int(size * 0.7))
        self.fill, self.radius, self.bold, self.align = fill, radius, bold, align
        self.icon_size = icon_size or (min(h * 0.55, 56) if layout == "row" else min(h * 0.42, 64))
        self.glow = 0.0   # 被 Pulse 高亮时置为 >0

    def anchor(self):
        return (self.x, self.y, self.w / 2, self.h / 2)

    def draw(self, cx, a, t):
        k = lerp(0.92, 1.0, back(a))
        w, h = self.w * k, self.h * k
        x0, y0 = self.x - w / 2, self.y - h / 2
        al = clamp(a * 1.6)
        shadow(cx, x0, y0, w, h, self.radius, al)
        # 渐变填充
        g = cairo.LinearGradient(x0, y0, x0, y0 + h)
        c = self.color
        g.add_color_stop_rgba(0, c[0], c[1], c[2], (self.fill + 0.08) * al)
        g.add_color_stop_rgba(1, c[0], c[1], c[2], self.fill * 0.6 * al)
        rrect(cx, x0, y0, w, h, self.radius)
        cx.set_source_rgba(0.06, 0.08, 0.14, 0.75 * al)
        cx.fill_preserve()
        cx.set_source(g)
        cx.fill_preserve()
        set_rgba(cx, c, 0.85 * al)
        cx.set_line_width(2)
        cx.stroke()
        # 顶部高光
        rrect(cx, x0 + 2, y0 + 2, w - 4, min(h * 0.35, 24), self.radius - 2)
        cx.set_source_rgba(1, 1, 1, 0.035 * al)
        cx.fill()
        if self.layout == "row":
            tx = self.x
            if self.icon:
                ix = x0 + 18 + self.icon_size / 2
                draw_emoji(cx, ix, self.y, self.icon, self.icon_size * k, al)
                tx = (ix + self.icon_size / 2 + x0 + w) / 2 + 2
                text_w = x0 + w - (ix + self.icon_size / 2) - 20
            else:
                text_w = w - 30
            if self.align == "left":
                tx = (x0 + 18 + (self.icon_size + 14 if self.icon else 0))
            self._text_block(cx, tx, self.y, text_w, al, self.align)
        else:
            iy = y0 + h * 0.36 if (self.title or self.sub) else self.y
            if self.icon:
                draw_emoji(cx, self.x, iy, self.icon, self.icon_size * k, al)
                ty = y0 + h * 0.74 if not self.sub else y0 + h * 0.70
            else:
                ty = self.y
            self._text_block(cx, self.x, ty, w - 20, al, "center")

    def _text_block(self, cx, x, y, max_w, al, align):
        tl = wrap(cx, self.title, self.size, max_w, bold=self.bold) if self.title else []
        sl = wrap(cx, self.sub, self.sub_size, max_w) if self.sub else []
        lh_t, lh_s = self.size * 1.25, self.sub_size * 1.35
        total = len(tl) * lh_t + len(sl) * lh_s
        yy = y - total / 2
        for ln in tl:
            draw_text(cx, x, yy + lh_t / 2, ln, self.size, FG, al, align, self.bold)
            yy += lh_t
        for ln in sl:
            draw_text(cx, x, yy + lh_s / 2, ln, self.sub_size, MUTED, al, align)
            yy += lh_s


def Node(x, y, label, icon="", color=BLUE, w=170, h=140, sub="", size=24) -> Card:
    """架构图节点：图标在上，名字在下"""
    return Card(x, y, w, h, label, sub, icon, color, layout="col", size=size)


class Panel(El):
    """一块半透明的分区背景，可带标题，用来给元素分组（比如「单体应用」的边界）"""

    def __init__(self, x, y, w, h, title="", color=BLUE, dashed=False, radius=18, title_size=20):
        super().__init__()
        self.x, self.y, self.w, self.h, self.title, self.color = x, y, w, h, title, color
        self.dashed, self.radius, self.title_size = dashed, radius, title_size

    def anchor(self):
        return (self.x, self.y, self.w / 2, self.h / 2)

    def draw(self, cx, a, t):
        al = ease(a)
        x0, y0 = self.x - self.w / 2, self.y - self.h / 2
        rrect(cx, x0, y0, self.w, self.h, self.radius)
        set_rgba(cx, self.color, 0.06 * al)
        cx.fill_preserve()
        set_rgba(cx, self.color, 0.55 * al)
        cx.set_line_width(2)
        if self.dashed:
            cx.set_dash([8, 6])
        cx.stroke()
        cx.set_dash([])
        if self.title:
            font(cx, self.title_size, bold=True)
            tw = text_width(cx, self.title) + 24
            rrect(cx, x0 + 18, y0 - 15, tw, 30, 15)
            set_rgba(cx, self.color, 0.95 * al)
            cx.fill()
            draw_text(cx, x0 + 18 + tw / 2, y0, self.title, self.title_size, INK, al, bold=True)


class Arrow(El):
    """
    从 a 指向 b 的箭头（a、b 可以是坐标，也可以是元素，会自动连到元素边缘）。
    curve：弯曲程度（正负表示弯向两侧）；dashed：虚线；label：箭头上的文字；both：双向箭头。
    """
    appear = 0.7

    def __init__(self, a, b, color=MUTED, label="", curve=0.0, dashed=False, width=3.0, both=False,
                 label_size=18, label_color=None, head=True):
        super().__init__()
        self.a, self.b, self.color, self.label, self.curve = a, b, color, label, curve
        self.dashed, self.width, self.both, self.label_size = dashed, width, both, label_size
        self.label_color = label_color or MUTED
        self.head = head

    def points(self):
        ca, cb = _center(self.a), _center(self.b)
        mx, my = (ca[0] + cb[0]) / 2, (ca[1] + cb[1]) / 2
        dx, dy = cb[0] - ca[0], cb[1] - ca[1]
        L = math.hypot(dx, dy) or 1
        ctrl = (mx - dy / L * self.curve * L * 0.5, my + dx / L * self.curve * L * 0.5)
        pa = _edge_point(self.a, ctrl if self.curve else cb)
        pb = _edge_point(self.b, ctrl if self.curve else ca)
        return pa, ctrl, pb

    def path_at(self, s: float) -> tuple[float, float]:
        pa, c, pb = self.points()
        u = 1 - s
        return (u * u * pa[0] + 2 * u * s * c[0] + s * s * pb[0], u * u * pa[1] + 2 * u * s * c[1] + s * s * pb[1])

    def draw(self, cx, a, t):
        p = ease_io(a)
        n = 40
        pts = [self.path_at(i / n * p) for i in range(n + 1)]
        set_rgba(cx, self.color, 0.9)
        cx.set_line_width(self.width)
        cx.set_line_cap(cairo.LINE_CAP_ROUND)
        if self.dashed:
            cx.set_dash([9, 7])
        cx.move_to(*pts[0])
        for q in pts[1:]:
            cx.line_to(*q)
        cx.stroke()
        cx.set_dash([])
        if self.head and p > 0.1:
            self._head(cx, pts[-2], pts[-1])
        if self.both and p > 0.9:
            q0, q1 = self.path_at(0.03), self.path_at(0)
            self._head(cx, q0, q1)
        if self.label and p > 0.5:
            mx, my = self.path_at(0.5)
            # 标签放在线的一侧，避免被流动的数据包挡住
            q0, q1 = self.path_at(0.45), self.path_at(0.55)
            dx, dy = q1[0] - q0[0], q1[1] - q0[1]
            L = math.hypot(dx, dy) or 1
            nx, ny = dy / L, -dx / L
            if ny > 0 or (ny == 0 and nx > 0):
                nx, ny = -nx, -ny
            off = self.label_size * 0.95
            mx, my = mx + nx * off, my + ny * off
            al = clamp((p - 0.5) * 2)
            font(cx, self.label_size)
            tw = text_width(cx, self.label) + 16
            rrect(cx, mx - tw / 2, my - self.label_size * 0.75, tw, self.label_size * 1.5, 8)
            cx.set_source_rgba(0.06, 0.08, 0.14, 0.9 * al)
            cx.fill()
            draw_text(cx, mx, my, self.label, self.label_size, self.label_color, al)

    def _head(self, cx, p0, p1):
        ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
        L = 8 + self.width * 2.5
        cx.move_to(*p1)
        cx.line_to(p1[0] - L * math.cos(ang - 0.42), p1[1] - L * math.sin(ang - 0.42))
        cx.line_to(p1[0] - L * math.cos(ang + 0.42), p1[1] - L * math.sin(ang + 0.42))
        cx.close_path()
        set_rgba(cx, self.color, 0.95)
        cx.fill()


class Flow(El):
    """
    在一条箭头（或折线）上持续流动的「数据包」，表示请求、消息在系统里流动。
    count：同时流动的包数；speed：每秒走完全程几次；label：包上的小字（比如「请求」）。
    once=True 时只走一趟就停在终点附近消失。
    """

    def __init__(self, path, color=AMBER, count=3, speed=0.5, size=7, label="", once=False, reverse=False,
                 icon=""):
        super().__init__()
        self.path, self.color, self.count, self.speed, self.size = path, color, count, speed, size
        self.label, self.once, self.reverse, self.icon = label, once, reverse, icon

    def at(self, s: float) -> tuple[float, float]:
        if self.reverse:
            s = 1 - s
        if isinstance(self.path, Arrow):
            return self.path.path_at(s)
        pts = self.path
        lens = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
        total = sum(lens) or 1
        d = s * total
        for (p0, p1), L in zip(zip(pts, pts[1:]), lens):
            if d <= L:
                u = d / L if L else 0
                return lerp(p0[0], p1[0], u), lerp(p0[1], p1[1], u)
            d -= L
        return pts[-1]

    def draw(self, cx, a, t):
        if self.once:
            phases = [clamp(t * self.speed)]
            if t * self.speed > 1.25:
                return
        else:
            phases = [((t * self.speed) + i / self.count) % 1.0 for i in range(self.count)]
        for ph in phases:
            fade_in = clamp(ph * 8) * clamp((1 - ph) * 8) if not self.once else clamp((1.25 - t * self.speed) * 4)
            # 拖尾
            for k in range(6, 0, -1):
                q = self.at(clamp(ph - k * 0.012))
                cx.arc(q[0], q[1], self.size * (1 - k / 8), 0, 2 * math.pi)
                set_rgba(cx, self.color, 0.08 * fade_in)
                cx.fill()
            x, y = self.at(ph)
            g = cairo.RadialGradient(x, y, 0, x, y, self.size * 2.6)
            c = self.color
            g.add_color_stop_rgba(0, c[0], c[1], c[2], 0.55 * fade_in)
            g.add_color_stop_rgba(1, c[0], c[1], c[2], 0)
            cx.set_source(g)
            cx.arc(x, y, self.size * 2.6, 0, 2 * math.pi)
            cx.fill()
            if self.icon:
                draw_emoji(cx, x, y, self.icon, self.size * 3.2, fade_in)
            else:
                cx.arc(x, y, self.size, 0, 2 * math.pi)
                cx.set_source_rgba(1, 1, 1, 0.95 * fade_in)
                cx.fill_preserve()
                set_rgba(cx, c, fade_in)
                cx.set_line_width(2.5)
                cx.stroke()
            if self.label:
                draw_text(cx, x, y - self.size - 14, self.label, 15, c, fade_in)

    def animating(self, now):
        return now >= self.t_on


class Bullets(El):
    """一组要点。items 里每项可以是字符串，或 (emoji, 文字)。每一条会依次出现（由 Scene.bullets 设定时间）。"""

    def __init__(self, x, y, items, size=26, gap=None, color=FG, max_w=520, marker_color=None):
        super().__init__()
        self.x, self.y, self.items, self.size = x, y, items, size
        self.gap, self.color, self.max_w = gap or size * 2.0, color, max_w
        self.marker_color = marker_color or BLUE
        self.item_t: list[float] = []

    def draw(self, cx, a, t):
        now = self.t_on + t
        for i, it in enumerate(self.items):
            ti = self.item_t[i] if i < len(self.item_t) else self.t_on + i * 0.5
            if now < ti:
                continue
            ai = ease(clamp((now - ti) / 0.5))
            icon, txt = (it if isinstance(it, tuple) else ("", it))
            y = self.y + i * self.gap
            dx = (1 - ai) * -20
            if icon:
                draw_emoji(cx, self.x + 16 + dx, y, icon, self.size * 1.25, ai, back(ai))
            else:
                cx.arc(self.x + 10 + dx, y, 6, 0, 2 * math.pi)
                set_rgba(cx, self.marker_color, ai)
                cx.fill()
            draw_paragraph(cx, self.x + 46 + dx, y, txt, self.size, self.max_w, self.color, ai)

    def animating(self, now):
        return any(t <= now <= t + 0.5 for t in self.item_t) or super().animating(now)


def is_emoji(s: str) -> bool:
    """判断一个短字符串是不是纯 emoji（用来决定表格单元格画成图标还是文字）"""
    core = s.replace("\ufe0f", "").replace("\u200d", "")
    if not core or len(core) > 3:
        return False
    return all(0x1F000 <= ord(ch) <= 0x1FAFF or 0x2600 <= ord(ch) <= 0x27BF or 0x2B00 <= ord(ch) <= 0x2BFF
               for ch in core)


class Table(El):
    """
    对比表。rows 的每个单元格可以是文字，也可以用 "✅" "❌" "⚠️" 这类 emoji（会画成彩色图标）。
    每一行依次出现（由 Scene.table 设定每行出现的时间）。
    """

    def __init__(self, x, y, widths, header, rows, row_h=54, size=22, header_color=BLUE,
                 highlight_col=None, highlight_color=AMBER):
        super().__init__()
        self.x, self.y, self.widths, self.header, self.rows = x, y, widths, header, rows
        self.row_h, self.size, self.header_color = row_h, size, header_color
        self.highlight_col, self.highlight_color = highlight_col, highlight_color
        self.row_t: list[float] = []

    def anchor(self):
        w = sum(self.widths)
        h = self.row_h * (len(self.rows) + 1)
        return (self.x + w / 2, self.y + h / 2, w / 2, h / 2)

    def _cell(self, cx, x, y, w, s, al, bold=False, color=FG):
        if is_emoji(s):
            draw_emoji(cx, x + w / 2, y, s, self.size * 1.3, al)
        else:
            lines = wrap(cx, s, self.size, w - 16)
            lh = self.size * 1.3
            y0 = y - (len(lines) - 1) * lh / 2
            for i, ln in enumerate(lines):
                draw_text(cx, x + w / 2, y0 + i * lh, ln, self.size, color, al, "center", bold)

    def draw(self, cx, a, t):
        now = self.t_on + t
        W_ = sum(self.widths)
        al = ease(a)
        # 表头
        rrect(cx, self.x, self.y, W_, self.row_h, 12)
        set_rgba(cx, self.header_color, 0.28 * al)
        cx.fill()
        xx = self.x
        for w, h in zip(self.widths, self.header):
            self._cell(cx, xx, self.y + self.row_h / 2, w, h, al, bold=True)
            xx += w
        if self.highlight_col is not None and self.rows:
            hx = self.x + sum(self.widths[:self.highlight_col])
            last_t = self.row_t[-1] if self.row_t else self.t_on
            ha = ease(clamp((now - last_t - 0.4) / 0.6))
            if ha > 0:
                rrect(cx, hx + 3, self.y + 3, self.widths[self.highlight_col] - 6,
                      self.row_h * (len(self.rows) + 1) - 6, 12)
                set_rgba(cx, self.highlight_color, 0.9 * ha)
                cx.set_line_width(3)
                cx.stroke()
        for r, row in enumerate(self.rows):
            tr = self.row_t[r] if r < len(self.row_t) else self.t_on + 0.4 * (r + 1)
            if now < tr:
                continue
            ar = ease(clamp((now - tr) / 0.45))
            y = self.y + self.row_h * (r + 1)
            if r % 2 == 0:
                cx.rectangle(self.x, y, W_, self.row_h)
                cx.set_source_rgba(1, 1, 1, 0.035 * ar)
                cx.fill()
            cx.move_to(self.x, y)
            cx.line_to(self.x + W_, y)
            cx.set_source_rgba(1, 1, 1, 0.08 * ar)
            cx.set_line_width(1)
            cx.stroke()
            xx = self.x
            for c, (w, cell) in enumerate(zip(self.widths, row)):
                self._cell(cx, xx + (1 - ar) * 12, y + self.row_h / 2, w, cell, ar,
                           bold=(c == 0), color=FG if c else MUTED)
                xx += w

    def animating(self, now):
        return any(t <= now <= t + 0.5 for t in self.row_t) or super().animating(now) or (
            self.highlight_col is not None and self.row_t and self.row_t[-1] <= now <= self.row_t[-1] + 1.2)


class Code(El):
    """
    代码面板：带窗口标题栏、语法高亮，代码按行「打字」出现。
    lang 取 "python" 或 "java"（以及 pygments 支持的其他语言名）。
    用 Scene.add(CodeFocus(code, [3, 4, 5])) 可以在指定时间高亮某几行。
    """
    appear = 1.0

    def __init__(self, x, y, w, h, code, lang="python", title="", size=17, type_speed=40.0):
        super().__init__()
        self.x, self.y, self.w, self.h = x, y, w, h
        self.code, self.lang, self.title, self.size = code.strip("\n"), lang, title, size
        self.type_speed = type_speed     # 每秒打多少个字符
        self.focus: list[tuple[float, set[int]]] = []
        self._tokens = self._lex()

    def anchor(self):
        return (self.x + self.w / 2, self.y + self.h / 2, self.w / 2, self.h / 2)

    def _lex(self):
        from pygments import lex
        from pygments.lexers import get_lexer_by_name
        from pygments.token import Token
        palette = [
            (Token.Comment, hexc("#6F7E9C")), (Token.Keyword, hexc("#C792EA")), (Token.Name.Function, hexc("#82AAFF")),
            (Token.Name.Class, hexc("#FFCB6B")), (Token.Name.Decorator, hexc("#F78C6C")),
            (Token.Literal.String, hexc("#C3E88D")), (Token.Literal.Number, hexc("#F78C6C")),
            (Token.Name.Builtin, hexc("#89DDFF")), (Token.Operator, hexc("#89DDFF")),
            (Token.Name.Attribute, hexc("#FFCB6B")),
        ]
        lines: list[list[tuple[str, tuple]]] = [[]]
        for tok, val in lex(self.code, get_lexer_by_name(self.lang)):
            color = FG
            for tt, c in palette:
                if tok in tt:
                    color = c
                    break
            parts = val.split("\n")
            for i, part in enumerate(parts):
                if i > 0:
                    lines.append([])
                if part:
                    lines[-1].append((part, color))
        if lines and not lines[-1]:
            lines.pop()
        return lines

    def draw(self, cx, a, t):
        al = ease(a)
        shadow(cx, self.x, self.y, self.w, self.h, 14, al)
        rrect(cx, self.x, self.y, self.w, self.h, 14)
        cx.set_source_rgba(0.04, 0.05, 0.09, 0.94 * al)
        cx.fill_preserve()
        cx.set_source_rgba(1, 1, 1, 0.10 * al)
        cx.set_line_width(1.5)
        cx.stroke()
        # 标题栏
        for i, c in enumerate([hexc("#FF5F57"), hexc("#FEBC2E"), hexc("#28C840")]):
            cx.arc(self.x + 22 + i * 20, self.y + 20, 6, 0, 2 * math.pi)
            set_rgba(cx, c, al)
            cx.fill()
        if self.title:
            draw_text(cx, self.x + self.w / 2, self.y + 20, self.title, 15, MUTED, al)
        lh = self.size * 1.5
        top = self.y + 46
        now = self.t_on + t
        # 高亮行
        cur_focus = None
        for ft, lines in self.focus:
            if now >= ft:
                cur_focus = (ft, lines)
        chars = int(t * self.type_speed)
        font(cx, self.size, mono=True)
        cw = text_width(cx, "M")
        shown = 0
        for i, toks in enumerate(self._tokens):
            y = top + i * lh + lh / 2
            if y > self.y + self.h - 8:
                break
            if cur_focus and (i + 1) in cur_focus[1]:
                fa = ease(clamp((now - cur_focus[0]) / 0.4))
                cx.rectangle(self.x + 4, y - lh / 2, self.w - 8, lh)
                cx.set_source_rgba(1, 0.75, 0.2, 0.14 * fa)
                cx.fill()
                cx.rectangle(self.x + 4, y - lh / 2, 4, lh)
                cx.set_source_rgba(1, 0.75, 0.2, 0.9 * fa)
                cx.fill()
            dim = 0.45 if (cur_focus and (i + 1) not in cur_focus[1]) else 1.0
            draw_text(cx, self.x + 36, y, str(i + 1), self.size * 0.8, DIM, al * dim, "right", mono=True)
            x = self.x + 48
            for s, c in toks:
                if shown >= chars:
                    break
                vis = s[:max(0, chars - shown)]
                shown += len(s)
                font(cx, self.size, mono=True)
                cx.move_to(x, y + self.size * 0.36)
                set_rgba(cx, c, al * dim)
                cx.show_text(vis)
                x += text_width(cx, vis)
            shown += 1
            if shown > chars:
                # 光标
                if int(t * 3) % 2 == 0:
                    cx.rectangle(x + 1, y - self.size * 0.55, 2, self.size * 1.1)
                    set_rgba(cx, AMBER, al)
                    cx.fill()
                break

    def total_chars(self):
        return sum(sum(len(s) for s, _ in toks) + 1 for toks in self._tokens)

    def animating(self, now):
        typing = now <= self.t_on + self.total_chars() / self.type_speed + 0.5
        foc = any(ft <= now <= ft + 0.5 for ft, _ in self.focus)
        return now >= self.t_on and (typing or foc)


class CodeFocus(El):
    """在某个时间点把代码面板的某几行高亮（行号从 1 开始）"""

    def __init__(self, code: Code, lines: Iterable[int]):
        super().__init__()
        self.code, self.lines = code, set(lines)

    def draw(self, cx, a, t):
        pass


class Tree(El):
    """
    决策树。nodes：{id: (x, y, 文字, 类型)}，类型 "q" 是问题（琥珀色），"a" 是结论（绿色），"x" 是警示（红色）；
    edges：[(父id, 子id, 边上的文字)]。节点按 order 列表的顺序依次出现（时间由 Scene.tree 设定）。
    """

    def __init__(self, nodes: dict, edges: list, w=230, h=64, size=19, order=None):
        super().__init__()
        self.nodes, self.edges, self.w, self.h, self.size = nodes, edges, w, h, size
        self.order = order or list(nodes.keys())
        self.node_t: dict = {}

    def draw(self, cx, a, t):
        now = self.t_on + t
        colors = {"q": AMBER, "a": GREEN, "x": RED, "n": BLUE}
        for pa, ch, lab in self.edges:
            if ch not in self.node_t or now < self.node_t[ch]:
                continue
            p = ease_io(clamp((now - self.node_t[ch]) / 0.5))
            x1, y1 = self.nodes[pa][0], self.nodes[pa][1] + self.h / 2
            x2, y2 = self.nodes[ch][0], self.nodes[ch][1] - self.h / 2
            my = (y1 + y2) / 2
            pts = [(x1, y1), (x1, my), (x2, my), (x2, y2)]
            segs = [(pts[i], pts[i + 1]) for i in range(3)]
            total = sum(math.hypot(b[0] - a_[0], b[1] - a_[1]) for a_, b in segs)
            d = p * total
            cx.move_to(*pts[0])
            for a_, b in segs:
                L = math.hypot(b[0] - a_[0], b[1] - a_[1])
                if d <= L:
                    u = d / L if L else 1
                    cx.line_to(lerp(a_[0], b[0], u), lerp(a_[1], b[1], u))
                    break
                cx.line_to(*b)
                d -= L
            set_rgba(cx, MUTED, 0.8)
            cx.set_line_width(2.5)
            cx.stroke()
            if lab and p > 0.6:
                lx, ly = (x1 + x2) / 2 if abs(x2 - x1) > 10 else x1 + 8, my
                font(cx, 16)
                tw = text_width(cx, lab) + 14
                rrect(cx, lx - tw / 2, ly - 12, tw, 24, 8)
                cx.set_source_rgba(0.06, 0.08, 0.14, 0.95)
                cx.fill()
                draw_text(cx, lx, ly, lab, 16, FG, clamp((p - 0.6) * 3))
        for nid in self.order:
            if nid not in self.node_t or now < self.node_t[nid]:
                continue
            x, y, label, kind = self.nodes[nid]
            an = clamp((now - self.node_t[nid]) / 0.5)
            card = Card(x, y, self.w, self.h, label, color=colors.get(kind, BLUE), size=self.size, bold=kind != "q",
                        fill=0.2)
            card.draw(cx, an, now - self.node_t[nid])

    def animating(self, now):
        return any(t <= now <= t + 0.6 for t in self.node_t.values()) or super().animating(now)


class Bars(El):
    """横向柱状图：items = [(名字, 数值, 颜色)]"""
    appear = 1.2

    def __init__(self, x, y, items, max_value=None, length=600, bar_h=44, gap=74, size=24, unit="",
                 label_w=200):
        super().__init__()
        self.x, self.y, self.items, self.length, self.bar_h, self.gap = x, y, items, length, bar_h, gap
        self.max_value = max_value or max(v for _, v, _ in items)
        self.size, self.unit, self.label_w = size, unit, label_w

    def draw(self, cx, a, t):
        for i, (name, v, c) in enumerate(self.items):
            p = ease(clamp((t - i * 0.3) / 1.0))
            if p <= 0:
                continue
            y = self.y + i * self.gap
            draw_text(cx, self.x + self.label_w - 16, y, name, self.size, FG, p, "right")
            L = self.length * v / self.max_value * p
            x0 = self.x + self.label_w
            rrect(cx, x0, y - self.bar_h / 2, self.length, self.bar_h, 8)
            cx.set_source_rgba(1, 1, 1, 0.05)
            cx.fill()
            if L > 2:
                g = cairo.LinearGradient(x0, 0, x0 + L, 0)
                g.add_color_stop_rgba(0, c[0], c[1], c[2], 0.7)
                g.add_color_stop_rgba(1, c[0], c[1], c[2], 1)
                rrect(cx, x0, y - self.bar_h / 2, L, self.bar_h, 8)
                cx.set_source(g)
                cx.fill()
            val = v * p
            s = f"{val:.0f}{self.unit}" if abs(v) >= 10 or float(v).is_integer() else f"{val:.1f}{self.unit}"
            draw_text(cx, x0 + L + 14, y, s, self.size, FG, p, "left", bold=True)

    def animating(self, now):
        return self.t_on <= now <= self.t_on + 1.0 + len(self.items) * 0.3


class Counter(El):
    """数字从 start 变到 end（比如「数据库查询 100 次 → 1 次」）"""

    def __init__(self, x, y, start, end, fmt="{:.0f}", size=48, color=AMBER, duration=1.2, align="center"):
        super().__init__()
        self.x, self.y, self.start, self.end, self.fmt = x, y, start, end, fmt
        self.size, self.color, self.duration, self.align = size, color, duration, align

    def draw(self, cx, a, t):
        v = lerp(self.start, self.end, ease_io(clamp(t / self.duration)))
        draw_text(cx, self.x, self.y, self.fmt.format(v), self.size, self.color, ease(a), self.align, bold=True)

    def animating(self, now):
        return self.t_on <= now <= self.t_on + self.duration + 0.1


class Bubble(El):
    """对话气泡 / 提示框。tail 是气泡尾巴指向的方向：'down' 'up' 'left' 'right' 或 None"""

    def __init__(self, x, y, text, w=320, color=AMBER, size=21, tail="down", icon=""):
        super().__init__()
        self.x, self.y, self.text, self.w, self.color, self.size, self.tail, self.icon = \
            x, y, text, w, color, size, tail, icon

    def anchor(self):
        return (self.x, self.y, self.w / 2, 30)

    def draw(self, cx, a, t):
        k = back(a)
        cx.save()
        cx.translate(self.x, self.y)
        cx.scale(k, k)
        inner_w = self.w - 28 - (40 if self.icon else 0)
        lines = wrap(cx, self.text, self.size, inner_w, bold=True)
        h = len(lines) * self.size * 1.4 + 22
        x0, y0 = -self.w / 2, -h / 2
        rrect(cx, x0, y0, self.w, h, 14)
        set_rgba(cx, self.color, 0.95)
        cx.fill()
        if self.tail:
            tx = {"down": (0, h / 2 + 12), "up": (0, -h / 2 - 12),
                  "left": (-self.w / 2 - 12, 0), "right": (self.w / 2 + 12, 0)}[self.tail]
            if self.tail in ("down", "up"):
                sgn = 1 if self.tail == "down" else -1
                cx.move_to(-10, sgn * h / 2 - sgn)
                cx.line_to(10, sgn * h / 2 - sgn)
            else:
                sgn = 1 if self.tail == "right" else -1
                cx.move_to(sgn * self.w / 2 - sgn, -10)
                cx.line_to(sgn * self.w / 2 - sgn, 10)
            cx.line_to(*tx)
            cx.close_path()
            cx.fill()
        tx0 = x0 + 14
        if self.icon:
            draw_emoji(cx, x0 + 30, 0, self.icon, 30, 1)
            tx0 += 40
        for i, ln in enumerate(lines):
            draw_text(cx, tx0, y0 + 11 + self.size * 0.7 + i * self.size * 1.4, ln, self.size, INK, 1, "left",
                      bold=True)
        cx.restore()


class Pulse(El):
    """在一个区域周围画一个闪烁的高亮框，用来强调重点"""

    def __init__(self, target, color=AMBER, pad=10, duration=3.0):
        super().__init__()
        self.target, self.color, self.pad, self.duration = target, color, pad, duration

    def draw(self, cx, a, t):
        if t > self.duration:
            return
        x, y, hw, hh = self.target.anchor() if isinstance(self.target, El) else self.target
        k = 0.5 + 0.5 * math.sin(t * 6)
        fade_out = clamp((self.duration - t) / 0.5)
        rrect(cx, x - hw - self.pad, y - hh - self.pad, 2 * (hw + self.pad), 2 * (hh + self.pad), 20)
        set_rgba(cx, self.color, (0.45 + 0.5 * k) * fade_out * ease(a))
        cx.set_line_width(3 + 2 * k)
        cx.stroke()

    def animating(self, now):
        return self.t_on <= now <= self.t_on + self.duration


class Mark(El):
    """画一个大大的 ✓ 或 ✗（描线动画）"""

    def __init__(self, x, y, ok=True, size=60):
        super().__init__()
        self.x, self.y, self.ok, self.size = x, y, ok, size

    def draw(self, cx, a, t):
        p = ease_io(a)
        r = self.size / 2
        cx.set_line_width(self.size * 0.14)
        cx.set_line_cap(cairo.LINE_CAP_ROUND)
        cx.set_line_join(cairo.LINE_JOIN_ROUND)
        c = GREEN if self.ok else RED
        cx.arc(self.x, self.y, r * 1.25, 0, 2 * math.pi)
        set_rgba(cx, c, 0.16 * p)
        cx.fill()
        if self.ok:
            pts = [(self.x - r * 0.55, self.y + r * 0.02), (self.x - r * 0.12, self.y + r * 0.45),
                   (self.x + r * 0.6, self.y - r * 0.45)]
            L1 = math.dist(pts[0], pts[1])
            L2 = math.dist(pts[1], pts[2])
            d = p * (L1 + L2)
            cx.move_to(*pts[0])
            if d <= L1:
                cx.line_to(lerp(pts[0][0], pts[1][0], d / L1), lerp(pts[0][1], pts[1][1], d / L1))
            else:
                cx.line_to(*pts[1])
                u = (d - L1) / L2
                cx.line_to(lerp(pts[1][0], pts[2][0], u), lerp(pts[1][1], pts[2][1], u))
        else:
            q = r * 0.5
            p1, p2 = clamp(p * 2), clamp(p * 2 - 1)
            cx.move_to(self.x - q, self.y - q)
            cx.line_to(self.x - q + 2 * q * p1, self.y - q + 2 * q * p1)
            if p2 > 0:
                cx.move_to(self.x + q, self.y - q)
                cx.line_to(self.x + q - 2 * q * p2, self.y - q + 2 * q * p2)
        set_rgba(cx, c, 1)
        cx.stroke()


class Line(El):
    """一条普通的线（不带箭头），比如时间轴、分隔线"""

    def __init__(self, x1, y1, x2, y2, color=DIM, width=2, dashed=False):
        super().__init__()
        self.p = (x1, y1, x2, y2)
        self.color, self.width, self.dashed = color, width, dashed

    def draw(self, cx, a, t):
        x1, y1, x2, y2 = self.p
        p = ease_io(a)
        if self.dashed:
            cx.set_dash([8, 6])
        cx.move_to(x1, y1)
        cx.line_to(lerp(x1, x2, p), lerp(y1, y2, p))
        set_rgba(cx, self.color, 0.9)
        cx.set_line_width(self.width)
        cx.stroke()
        cx.set_dash([])


class Rect(El):
    """一个实心圆角矩形（比如柱子、进度条），h 可以从 0 长到目标高度（grow='up'）"""

    def __init__(self, x, y, w, h, color=BLUE, radius=6, grow="up", alpha=0.9):
        super().__init__()
        self.x, self.y, self.w, self.h, self.color = x, y, w, h, color
        self.radius, self.grow, self.alpha = radius, grow, alpha

    def draw(self, cx, a, t):
        p = ease(a)
        if self.grow == "up":
            h = self.h * p
            rrect(cx, self.x, self.y + self.h - h, self.w, h, self.radius)
        elif self.grow == "right":
            rrect(cx, self.x, self.y, self.w * p, self.h, self.radius)
        else:
            rrect(cx, self.x, self.y, self.w, self.h, self.radius)
            cx.set_source_rgba(self.color[0], self.color[1], self.color[2], self.alpha * p)
            cx.fill()
            return
        set_rgba(cx, self.color, self.alpha)
        cx.fill()


class Group(El):
    """把几个元素当成一个整体出现、消失"""

    def __init__(self, *els: El):
        super().__init__()
        self.els = els

    def draw(self, cx, a, t):
        for e in self.els:
            e.draw(cx, a, t)


# ---------------------------------------------------------------------------
# 场景与视频
# ---------------------------------------------------------------------------

@dataclass
class _Beat:
    text: str
    hold: float = 0.0
    adds: list = field(default_factory=list)       # (el, at)
    hides: list = field(default_factory=list)      # (el, at)
    start: float = 0.0
    speech: float = 0.0
    duration: float = 0.0
    audio: np.ndarray | None = None


class Scene:
    def __init__(self, video: "Video", heading: str, kicker: str = "", layout: str = "normal"):
        self.video, self.heading, self.kicker, self.layout = video, heading, kicker, layout
        self.beats: list[_Beat] = []
        self.start = 0.0
        self.end = 0.0

    # ---- 旁白 ----
    def say(self, text: str, hold: float = 0.0) -> "Scene":
        self.beats.append(_Beat(text=text.strip(), hold=hold))
        return self

    def _cur(self) -> _Beat:
        if not self.beats:
            raise RuntimeError("请先调用 say() 再添加元素")
        return self.beats[-1]

    # ---- 添加元素 ----
    def add(self, el: El, at=None) -> El:
        b = self._cur()
        if isinstance(at, str) and at not in b.text:
            raise ValueError(f"at='{at}' 不在这段旁白里：{b.text}")
        b.adds.append((el, at))
        return el

    def hide(self, el: El, at=None) -> None:
        b = self._cur()
        if isinstance(at, str) and at not in b.text:
            raise ValueError(f"at='{at}' 不在这段旁白里：{b.text}")
        b.hides.append((el, at))

    def bullets(self, x, y, items: list, ats: list | None = None, **kw) -> Bullets:
        """一组要点，ats 和 items 一一对应，指定每条出现的时机（文字或比例）"""
        bl = Bullets(x, y, items, **kw)
        bl._ats = ats or [None] * len(items)
        self.add(bl, at=bl._ats[0])
        for a in bl._ats:
            if isinstance(a, str) and a not in self._cur().text:
                raise ValueError(f"at='{a}' 不在这段旁白里")
        bl._beat_index = len(self.beats) - 1
        return bl

    def table(self, x, y, widths, header, rows, ats: list | None = None, **kw) -> Table:
        tb = Table(x, y, widths, header, rows, **kw)
        tb._ats = ats or [None] * len(rows)
        self.add(tb, at=None)
        for a in tb._ats:
            if isinstance(a, str) and a not in self._cur().text:
                raise ValueError(f"at='{a}' 不在这段旁白里")
        tb._beat_index = len(self.beats) - 1
        return tb

    def tree(self, nodes, edges, ats: list | None = None, **kw) -> Tree:
        tr = Tree(nodes, edges, **kw)
        tr._ats = ats or [None] * len(tr.order)
        self.add(tr, at=None)
        tr._beat_index = len(self.beats) - 1
        return tr

    def focus(self, code: Code, lines: Iterable[int], at=None) -> None:
        cf = CodeFocus(code, lines)
        self.add(cf, at=at)


class Video:
    def __init__(self, chapter: str, title: str, accent=BLUE, accent2=PURPLE):
        self.chapter, self.title = chapter, title
        self.accent, self.accent2 = accent, accent2
        self.scenes: list[Scene] = []
        self._bg: cairo.ImageSurface | None = None

    def scene(self, heading: str, kicker: str = "") -> Scene:
        s = Scene(self, heading, kicker)
        self.scenes.append(s)
        return s

    def cover(self, title: str, subtitle: str, narration: str, icons: Sequence[str] = ()) -> Scene:
        """片头：大标题 + 副标题 + 一排插画"""
        s = Scene(self, "", "", layout="cover")
        self.scenes.append(s)
        s.say(narration)
        s.add(Text(640, 250, self.chapter, 30, MUTED), at=0.0)
        s.add(Text(640, 330, title, 66, FG, bold=True), at=0.03)
        s.add(Text(640, 405, subtitle, 28, self.accent), at=0.1)
        n = len(icons)
        for i, ic in enumerate(icons):
            s.add(Emoji(640 + (i - (n - 1) / 2) * 120, 520, ic, 76, float_amp=4), at=0.15 + i * 0.1)
        return s

    # ---- 时间轴 ----
    def _resolve(self, estimate: bool) -> float:
        t = 0.0
        for sc in self.scenes:
            sc.start = t
            for b in sc.beats:
                if estimate:
                    b.speech = max(1.5, len(b.text) * 0.2)
                else:
                    b.audio = synthesize(b.text)
                    b.speech = len(b.audio) / SAMPLE_RATE
                b.start = t
                b.duration = b.speech + BEAT_PAD + b.hold
                t += b.duration
            t += SCENE_PAD
            sc.end = t

        def frac_time(b: _Beat, at) -> float:
            if isinstance(at, str):
                idx = b.text.index(at)
                return b.start + b.speech * idx / max(len(b.text), 1)
            return b.start + b.speech * float(at)

        for sc in self.scenes:
            for b in sc.beats:
                autos = [e for e, at in b.adds if at is None]
                for i, (el, at) in enumerate(b.adds):
                    if at is None:
                        k = autos.index(el)
                        f = 0.05 + 0.75 * (k / max(len(autos), 1))
                        el.t_on = b.start + b.speech * f
                    else:
                        el.t_on = frac_time(b, at)
                    # 带分项出现时间的元素
                    if isinstance(el, (Bullets, Table)) or isinstance(el, Tree):
                        ats = el._ats
                        n = len(ats)
                        ts = []
                        for j, a_ in enumerate(ats):
                            if a_ is None:
                                ts.append(max(el.t_on, b.start + b.speech * (0.05 + 0.8 * j / max(n, 1))))
                            else:
                                ts.append(frac_time(b, a_))
                        if isinstance(el, Bullets):
                            el.item_t = ts
                            el.t_on = min(ts)
                        elif isinstance(el, Table):
                            el.row_t = ts
                        else:
                            el.node_t = dict(zip(el.order, ts))
                    if isinstance(el, CodeFocus):
                        el.code.focus.append((el.t_on, el.lines))
                for el, at in b.hides:
                    el.t_off = b.start if at is None else frac_time(b, at)
        return t

    # ---- 背景 ----
    def background(self) -> cairo.ImageSurface:
        if self._bg is None:
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
            cx = cairo.Context(s)
            g = cairo.LinearGradient(0, 0, W, H)
            g.add_color_stop_rgb(0, *hexc("#0B1020"))
            g.add_color_stop_rgb(0.55, *hexc("#121A33"))
            g.add_color_stop_rgb(1, *hexc("#0E1428"))
            cx.set_source(g)
            cx.paint()
            for (x, y, r, c, al) in [(1100, 80, 520, self.accent, 0.20), (120, 650, 560, self.accent2, 0.16),
                                     (700, 380, 420, TEAL, 0.05)]:
                rg = cairo.RadialGradient(x, y, 0, x, y, r)
                rg.add_color_stop_rgba(0, c[0], c[1], c[2], al)
                rg.add_color_stop_rgba(1, c[0], c[1], c[2], 0)
                cx.set_source(rg)
                cx.paint()
            # 点阵
            cx.set_source_rgba(1, 1, 1, 0.045)
            for gx in range(20, W, 32):
                for gy in range(20, H, 32):
                    cx.arc(gx, gy, 1.1, 0, 2 * math.pi)
                    cx.fill()
            # 暗角
            vg = cairo.RadialGradient(W / 2, H / 2, H * 0.35, W / 2, H / 2, H * 0.95)
            vg.add_color_stop_rgba(0, 0, 0, 0, 0)
            vg.add_color_stop_rgba(1, 0, 0, 0, 0.45)
            cx.set_source(vg)
            cx.paint()
            self._bg = s
        return self._bg

    def _chrome(self, cx: cairo.Context, sc: Scene, si: int, now: float, alpha: float) -> None:
        """每页的固定装饰：左上角章节标签、标题，右上角场景进度点"""
        # 品牌条
        font(cx, 14)
        draw_text(cx, W - 28, H - 18, "ProjectArchitectureTutorial", 13, DIM, 1, "right")
        if sc.layout == "cover":
            return
        a = alpha
        font(cx, 16, bold=True)
        tag = self.title
        tw = text_width(cx, tag) + 28
        rrect(cx, 40, 26, tw, 30, 15)
        set_rgba(cx, self.accent, 0.22 * a)
        cx.fill()
        draw_text(cx, 40 + tw / 2, 41, tag, 16, self.accent, a, bold=True)
        ha = ease(clamp((now - sc.start) / 0.6))
        draw_text(cx, 40 + (1 - ha) * -20, 88, sc.heading, 34, FG, a * ha, "left", bold=True)
        if sc.kicker:
            font(cx, 34, bold=True)
            hw = text_width(cx, sc.heading)
            draw_text(cx, 40 + hw + 18, 90, sc.kicker, 20, MUTED, a * ha, "left")
        # 进度点
        content = [s for s in self.scenes if s.layout != "cover"]
        n = len(content)
        if sc in content:
            k = content.index(sc)
            for i in range(n):
                x = W - 40 - (n - 1 - i) * 18
                cx.arc(x, 41, 5 if i == k else 3.5, 0, 2 * math.pi)
                if i == k:
                    set_rgba(cx, self.accent, 1)
                elif i < k:
                    set_rgba(cx, FG, 0.55)
                else:
                    set_rgba(cx, FG, 0.18)
                cx.fill()

    def _subtitle(self, cx: cairo.Context, s: str) -> None:
        if not s:
            return
        size = 25
        font(cx, size)
        tw = text_width(cx, s)
        x0, x1 = W / 2 - tw / 2 - 22, W / 2 + tw / 2 + 22
        rrect(cx, x0, H - 78, x1 - x0, 44, 22)
        cx.set_source_rgba(0.02, 0.03, 0.06, 0.78)
        cx.fill()
        draw_text(cx, W / 2, H - 56, s, size, FG, 1)

    def frame(self, now: float, subs: list) -> cairo.ImageSurface:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        cx = cairo.Context(surf)
        cx.set_source_surface(self.background(), 0, 0)
        cx.paint()
        si = next((i for i, s in enumerate(self.scenes) if s.start <= now < s.end), len(self.scenes) - 1)
        sc = self.scenes[si]
        alpha = clamp((now - sc.start) / FADE) * clamp((sc.end - now) / FADE)
        self._chrome(cx, sc, si, now, alpha)
        for b in sc.beats:
            for el, _ in b.adds:
                el.render(cx, now, alpha)
        sub = next((s for a, b_, s in subs if a <= now < b_), "")
        self._subtitle(cx, sub)
        return surf

    def _subs(self) -> list:
        subs = []
        for sc in self.scenes:
            for b in sc.beats:
                lines = split_subtitles(b.text)
                total = sum(len(l) for l in lines) or 1
                t = b.start
                for ln in lines:
                    d = b.speech * len(ln) / total
                    subs.append((t, t + d, ln))
                    t += d
        return subs

    # ---- 输出 ----
    def preview(self, out_png: str, cols: int = 3) -> None:
        """不合成语音，按估算时长画出每个节拍结束时的画面，拼成一张总览图，用来快速检查排版"""
        self._resolve(estimate=True)
        from PIL import Image
        shots = []
        for sc in self.scenes:
            for b in sc.beats:
                t = b.start + b.duration - 0.05
                surf = self.frame(t, [(b.start, b.start + b.duration, split_subtitles(b.text)[0])])
                shots.append(_to_pil(surf))
        rows = (len(shots) + cols - 1) // cols
        sheet = Image.new("RGB", (640 * cols, 360 * rows))
        for i, im in enumerate(shots):
            sheet.paste(im.resize((640, 360)), ((i % cols) * 640, (i // cols) * 360))
        sheet.save(out_png)
        print(f"预览已保存：{out_png}（{len(shots)} 个节拍）")

    def render(self, out_path: str) -> None:
        total = self._resolve(estimate=False)
        print(f"  语音合成完成，总时长 {total:.1f} 秒")
        tmp = tempfile.mkdtemp(prefix="explainer_")
        wav = os.path.join(tmp, "narration.wav")
        audio = np.zeros(int(math.ceil(total * SAMPLE_RATE)) + SAMPLE_RATE, dtype=np.float32)
        for sc in self.scenes:
            for b in sc.beats:
                i0 = int(b.start * SAMPLE_RATE)
                audio[i0:i0 + len(b.audio)] += b.audio
        import soundfile as sf
        sf.write(wav, audio[:int(total * SAMPLE_RATE)], SAMPLE_RATE)
        subs = self._subs()
        with open(os.path.splitext(out_path)[0] + ".srt", "w", encoding="utf-8") as f:
            for i, (a, b, s) in enumerate(subs, 1):
                f.write(f"{i}\n{_srt(a)} --> {_srt(b)}\n{s}\n\n")
        cmd = ["ffmpeg", "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-i", wav,
               "-c:v", "libx264", "-preset", "medium", "-crf", "27", "-pix_fmt", "yuv420p", "-tune", "animation",
               "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100",
               "-c:a", "aac", "-b:a", "64k", "-ac", "1", "-movflags", "+faststart", "-shortest", out_path]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        n = int(math.ceil(total * FPS))
        last_key, last_bytes = None, None
        for fi in range(n):
            now = fi / FPS
            sub = next((s for a, b_, s in subs if a <= now < b_), "")
            si = next((i for i, s in enumerate(self.scenes) if s.start <= now < s.end), -1)
            sc = self.scenes[si]
            moving = (now - sc.start < 0.7 or sc.end - now < FADE + 0.05 or
                      any(el.animating(now) for b in sc.beats for el, _ in b.adds if el.t_on <= now))
            visible = tuple(id(el) for b in sc.beats for el, _ in b.adds if el.t_on <= now)
            key = (si, sub, visible)
            if moving or key != last_key or last_bytes is None:
                surf = self.frame(now, subs)
                surf.flush()
                last_bytes = bytes(surf.get_data())
                last_key = key
            proc.stdin.write(last_bytes)
            if fi % (FPS * 30) == 0:
                print(f"  画面 {now:.0f}s / {total:.0f}s", flush=True)
        proc.stdin.close()
        proc.wait()
        print(f"完成：{out_path}（{total:.1f} 秒）")

    def main(self, default_out: str) -> None:
        """脚本入口：--preview 图片路径 只画预览；否则生成视频"""
        args = sys.argv[1:]
        if args and args[0] == "--preview":
            self.preview(args[1] if len(args) > 1 else "/tmp/preview.png")
        else:
            self.render(args[0] if args else default_out)


def _to_pil(surf: cairo.ImageSurface):
    from PIL import Image
    surf.flush()
    arr = np.ndarray(shape=(H, surf.get_stride() // 4, 4), dtype=np.uint8, buffer=surf.get_data())[:, :W, :]
    return Image.fromarray(arr[..., [2, 1, 0]].copy())


def _srt(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def split_subtitles(text: str, max_len: int = 26) -> list[str]:
    parts = [s for s in re.split(r"(?<=[。！？；，、：])", text) if s.strip()]
    lines, cur = [], ""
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
    return [l.rstrip("，、；：。") for l in lines] or [text]


# ---------------------------------------------------------------------------
# 语音合成
# ---------------------------------------------------------------------------

_tts = None


def synthesize(text: str) -> np.ndarray:
    global _tts
    if _tts is None:
        import sherpa_onnx
        d = TTS_MODEL_DIR
        cfg = sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(
                vits=sherpa_onnx.OfflineTtsVitsModelConfig(
                    model=f"{d}/model.onnx", lexicon=f"{d}/lexicon.txt", tokens=f"{d}/tokens.txt",
                    dict_dir=f"{d}/dict"),
                num_threads=int(os.getenv("TTS_THREADS", "2"))),
            rule_fsts=f"{d}/date.fst,{d}/number.fst,{d}/phone.fst")
        _tts = sherpa_onnx.OfflineTts(cfg)
    a = _tts.generate(text, sid=0, speed=TTS_SPEED)
    assert a.sample_rate == SAMPLE_RATE
    return np.asarray(a.samples, dtype=np.float32)
