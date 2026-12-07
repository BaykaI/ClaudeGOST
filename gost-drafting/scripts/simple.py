# -*- coding: utf-8 -*-
r"""Наглядные («простые», НЕ ГОСТ) чертежи пакетов: стиль - как C:/WORK/viv12kv/drawings_simple.py (Вивальди 12 кВ).
A3 альбомный, рамка, верхняя строка «<изделие> - простой чертёж-пояснение (не ГОСТ) ... Лист N из M», заголовок листа,
нижняя строка с системой координат/ссылкой на КД ЕСКД. Цвета материалов - COLORS. Подписи простыми словами, только главные
размеры, таблица «что - из чего - сколько», шаги сборки. check(fig, ax, name) - наезды подписей/выход за рамку (0 обязательно).
Использование: S = Simple(head, ns); fig, ax = S.new_sheet(n, "Общий вид и состав", foot); ... S.save(pdf, fig, png)."""
import math
import textwrap

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                      # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402,F401
from matplotlib.colors import to_rgba                # noqa: E402,F401
from matplotlib.patches import Circle, Polygon, Rectangle, FancyArrowPatch  # noqa: E402,F401
from matplotlib.ticker import FuncFormatter          # noqa: E402

plt.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans", "axes.unicode_minus": True})
W, H = 420.0, 297.0
DPI = 150
COLORS = {"медь": ("#c8792e", "#7a4512"), "латунь": ("#d4a94a", "#7a5a12"), "алюминий": ("#c4cdd5", "#4f5b66"),
          "сталь": ("#9aa3ab", "#3d434a"), "FR4": ("#cfe3b0", "#5c7a30"), "Rogers": ("#f2d7a8", "#8a6a2a"),
          "ПЭ": ("#efe6cc", "#857a66"), "PLA/ABS": ("#f6e2b3", "#8a7040"), "Rexolite": ("#e8f1f8", "#5f7f99"),
          "феррит": ("#4a4a4a", "#1e1e1e"), "поликарбонат": ("#8cc8f0", "#2f7fbf"), "нейлон": ("#ffffff", "#404040"),
          "кабель": ("#1e1e1e", "#000000"), "воздух": ("#ffffff", "#808080"), "припой": ("#9a9a9a", "#505050")}
HV = "#d62728"
OK_C = "#2e8b3a"


def fm(v, n=1):
    s = ("%." + str(n) + "f") % v
    if s.startswith("-") and float(s) == 0:
        s = s[1:]
    return s.replace(".", ",")



def rect(x0, y0, x1, y1):
    return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float)



class View:
    """rot=False: x вправо, y вверх; rot=True: y модели вправо, x модели вниз (поворот по часовой)."""

    def __init__(self, ox, oy, k, rot=False):
        self.ox, self.oy, self.k, self.rot = ox, oy, k, rot

    def p(self, x, y):
        if self.rot:
            return (self.ox + self.k * y, self.oy - self.k * x)
        return (self.ox + self.k * x, self.oy + self.k * y)

    def pts(self, a):
        a = np.asarray(a, float)
        if self.rot:
            return np.column_stack([self.ox + self.k * a[:, 1], self.oy - self.k * a[:, 0]])
        return np.column_stack([self.ox + self.k * a[:, 0], self.oy + self.k * a[:, 1]])



def fill(ax, pts, fc, ec="k", lw=0.6, z=2.0, alpha=1.0, ls="-", hatch=None):
    fcc = to_rgba(fc, alpha) if fc not in (None, "none") else "none"
    ax.add_patch(Polygon(np.asarray(pts, float), closed=True, fc=fcc, ec=ec, lw=lw, zorder=z, ls=ls, hatch=hatch))



def line(ax, pts, color="k", lw=0.6, ls="-", z=6.0):
    a = np.asarray(pts, float)
    ax.plot(a[:, 0], a[:, 1], color=color, lw=lw, ls=ls, zorder=z, solid_capstyle="butt")



def axis_line(ax, p, q, z=7.0):
    line(ax, [p, q], color="#555555", lw=0.4, ls=(0, (9, 2, 1.5, 2)), z=z)



def wavy(ax, p, q, amp=0.8, waves=None, color="k", lw=0.6, z=8.0):
    p, q = np.asarray(p, float), np.asarray(q, float)
    L = float(np.linalg.norm(q - p))
    if L < 1e-6:
        return
    n = waves or max(1, int(L / 6))
    t = np.linspace(0, 1, 80)
    u = (q - p) / L
    nr = np.array([-u[1], u[0]])
    a = p[None, :] + np.outer(t * L, u) + np.outer(amp * np.sin(2 * np.pi * n * t), nr)
    ax.plot(a[:, 0], a[:, 1], color=color, lw=lw, zorder=z)



def txt(ax, x, y, s, fs=8.0, ha="left", va="center", z=20, box=False, color="k", **kw):
    bb = dict(fc="white", ec="none", pad=0.6, alpha=0.92) if box else None
    return ax.text(x, y, s, fontsize=fs, ha=ha, va=va, zorder=z, color=color, bbox=bb, **kw)



def lead(ax, tip, at, s, fs=7.5, ha="left", va="center", color="k", box=True, z=20):
    """Выноска: текст в точке at, стрелка к tip."""
    ax.annotate(s, xy=tip, xytext=at, fontsize=fs, ha=ha, va=va, color=color, zorder=z,
                bbox=dict(fc="white", ec="none", pad=0.5, alpha=0.92) if box else None,
                arrowprops=dict(arrowstyle="-|>", lw=0.5, color=color, shrinkA=1.5, shrinkB=0.3, mutation_scale=6))



def ball(ax, tip, c, n, r=3.0, color="k", fs=8.0):
    """Номер позиции в кружке с линией-выноской к точке tip."""
    line(ax, [tip, c], color=color, lw=0.5, z=18)
    ax.add_patch(Circle(c, r, fc="white", ec=color, lw=0.8, zorder=19))
    ax.text(c[0], c[1], str(n), fontsize=fs if len(str(n)) < 3 else fs - 1.5, ha="center", va="center",
            weight="bold", zorder=20, color=color)
    ax.plot(*tip, "o", ms=2.0, color=color, zorder=19)



def hdim(ax, x1, x2, y, s, yf=(None, None), fs=7.5, tx=None, above=True, small=False, color="k", z=15):
    """Горизонтальный размер на уровне y (лист); yf - откуда выносные линии."""
    if small:
        for xx, d in ((x1, -1), (x2, 1)):
            ax.annotate("", (xx, y), (xx + d * 4.5, y), zorder=z,
                        arrowprops=dict(arrowstyle="-|>", lw=0.5, color=color, shrinkA=0, shrinkB=0, mutation_scale=6))
        line(ax, [(x1, y), (x2, y)], color=color, lw=0.5, z=z)
    else:
        ax.annotate("", (x1, y), (x2, y), zorder=z,
                    arrowprops=dict(arrowstyle="<|-|>", lw=0.5, color=color, shrinkA=0, shrinkB=0, mutation_scale=6))
    for xx, yy in ((x1, yf[0]), (x2, yf[1])):
        if yy is not None:
            line(ax, [(xx, yy), (xx, y + (1.2 if y > yy else -1.2))], color=color, lw=0.35, z=z)
    if s:
        ax.text((x1 + x2) / 2 if tx is None else tx, y + (0.7 if above else -0.7), s, fontsize=fs, ha="center",
                va="bottom" if above else "top", zorder=z + 1, color=color,
                bbox=dict(fc="white", ec="none", pad=0.25, alpha=0.9))



def vdim(ax, y1, y2, x, s, xf=(None, None), fs=7.5, ty=None, left=True, small=False, color="k", z=15):
    """Вертикальный размер на уровне x (лист); xf - откуда выносные линии."""
    if small:
        for yy, d in ((y1, -1), (y2, 1)):
            ax.annotate("", (x, yy), (x, yy + d * 4.5), zorder=z,
                        arrowprops=dict(arrowstyle="-|>", lw=0.5, color=color, shrinkA=0, shrinkB=0, mutation_scale=6))
        line(ax, [(x, y1), (x, y2)], color=color, lw=0.5, z=z)
    else:
        ax.annotate("", (x, y1), (x, y2), zorder=z,
                    arrowprops=dict(arrowstyle="<|-|>", lw=0.5, color=color, shrinkA=0, shrinkB=0, mutation_scale=6))
    for yy, xx in ((y1, xf[0]), (y2, xf[1])):
        if xx is not None:
            line(ax, [(xx, yy), (x + (1.2 if x > xx else -1.2), yy)], color=color, lw=0.35, z=z)
    if s:
        ax.text(x + (-0.7 if left else 0.7), (y1 + y2) / 2 if ty is None else ty, s, fontsize=fs, rotation=90,
                ha="right" if left else "left", va="center", zorder=z + 1, color=color,
                bbox=dict(fc="white", ec="none", pad=0.25, alpha=0.9))



def wrap(s, width_mm, fs, indent=""):
    n = max(10, int(width_mm / (0.61 * fs * 0.3528)))
    out = []
    for para in s.split("\n"):
        out.append(textwrap.fill(para, n, subsequent_indent=indent, break_long_words=False))
    return "\n".join(out)



def block(ax, x, y, items, width_mm, fs=8.0, gap=1.2, title=None, tfs=9.0, num=None, color="k", hang=False):
    """Список/абзацы: items - строки; num - "1." / "-" / None. Возвращает нижнюю координату."""
    lh = fs * 0.3528 * 1.22
    if title:
        ax.text(x, y, title, fontsize=tfs, weight="bold", va="top", zorder=20)
        y -= tfs * 0.3528 * 1.6
    for i, s in enumerate(items):
        pre = ""
        if num == "1.":
            pre = "%d. " % (i + 1)
        elif num:
            pre = num + " "
        body = wrap(pre + s, width_mm, fs, indent="    " if (pre or hang) else "")
        nl = body.count("\n") + 1
        ax.text(x, y, body, fontsize=fs, va="top", ha="left", zorder=20, linespacing=1.22, color=color)
        y -= nl * lh + gap
    return y



def table(ax, x0, ytop, widths, rows, fs=7.5, pad=0.9, head_fc="#ececec", aligns=None, bold_first_col=False):
    lh = fs * 0.3528 * 1.22
    aligns = aligns or ["left"] * len(widths)
    y = ytop
    for i, row in enumerate(rows):
        cells = [wrap(str(c), w - 2 * pad, fs) if c else "" for c, w in zip(row, widths)]
        nl = max(c.count("\n") + 1 for c in cells)
        h = nl * lh + 2 * pad
        x = x0
        for j, (c, w) in enumerate(zip(cells, widths)):
            ax.add_patch(Rectangle((x, y - h), w, h, fc=head_fc if i == 0 else "white", ec="#333333", lw=0.5, zorder=12))
            ha = aligns[j]
            tx = x + pad if ha == "left" else x + w / 2
            ax.text(tx, y - pad - 0.1, c, fontsize=fs, ha=ha, va="top", zorder=13, linespacing=1.22,
                    weight="bold" if (i == 0 or (bold_first_col and j == 0)) else "normal")
            x += w
        y -= h
    return y



def swatch_legend(ax, x, y, items, fs=7.5, step=None):
    """Строка образцов цвета: items - (fc, ec, подпись, alpha)."""
    cx = x
    for it in items:
        fc, ec, s = it[:3]
        a = it[3] if len(it) > 3 else 1.0
        ax.add_patch(Rectangle((cx, y - 1.8), 7, 3.6, fc=to_rgba(fc, a), ec=ec, lw=0.6, zorder=12))
        t = ax.text(cx + 8.5, y, s, fontsize=fs, va="center", zorder=12)
        cx += 8.5 + (step or (len(s) * 0.56 * fs * 0.3528 + 5))
    return cx



def swatch_grid(ax, x, y, items, fs=7.0, ncol=3, colw=41.0, dy=5.0):
    """Образцы цвета сеткой (ncol столбцов)."""
    for i, it in enumerate(items):
        fc, ec, s = it[:3]
        a = it[3] if len(it) > 3 else 1.0
        cx, cy = x + (i % ncol) * colw, y - (i // ncol) * dy
        ax.add_patch(Rectangle((cx, cy - 1.7), 6.5, 3.4, fc=to_rgba(fc, a), ec=ec, lw=0.6, zorder=12))
        ax.text(cx + 8.0, cy, s, fontsize=fs, va="center", zorder=12)
    return y - ((len(items) - 1) // ncol + 1) * dy



def axes_mm(fig, x, y, w, h):
    return fig.add_axes([x / W, y / H, w / W, h / H])



def check(fig, ax, name):
    """Проверка: пересечения подписей между собой и выход за рамку."""
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    inv = ax.transData.inverted()
    items = []
    for t in ax.texts:
        s = t.get_text().strip()
        if not s or not t.get_visible():
            continue
        bb = matplotlib.text.Text.get_window_extent(t, r)       # только текст (без стрелки выноски)
        (x0, y0), (x1, y1) = inv.transform([(bb.x0, bb.y0), (bb.x1, bb.y1)])
        items.append((s.replace("\n", " ")[:38], x0, y0, x1, y1))
    bad = 0
    for i in range(len(items)):
        a = items[i]
        if a[1] < 4.5 or a[3] > W - 4.5 or a[2] < 4.5 or a[4] > H - 4.5:
            print("  [%s] за рамкой: %s" % (name, a[0]))
            bad += 1
        for j in range(i + 1, len(items)):
            b = items[j]
            ox = min(a[3], b[3]) - max(a[1], b[1])
            oy = min(a[4], b[4]) - max(a[2], b[2])
            if ox > 0.3 and oy > 0.3:
                print("  [%s] наезд: «%s» / «%s» (%.1f x %.1f мм)" % (name, a[0], b[0], ox, oy))
                bad += 1
    return bad



def commas(axp, x=True, y=True):
    f = FuncFormatter(lambda v, p=None: fm(v, 2).rstrip("0").rstrip(","))
    if x:
        axp.xaxis.set_major_formatter(f)
    if y:
        axp.yaxis.set_major_formatter(f)



class Simple:
    def __init__(self, head, ns):
        self.head, self.ns = head, ns

    def new_sheet(self, n, title, foot=""):
        fig = plt.figure(figsize=(W / 25.4, H / 25.4))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, W)
        ax.set_ylim(0, H)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.add_patch(Rectangle((4, 4), W - 8, H - 8, fill=False, lw=0.9, ec="k", zorder=30))
        line(ax, [(4, 285), (W - 4, 285)], lw=0.5, z=30)
        line(ax, [(4, 12.5), (W - 4, 12.5)], lw=0.5, z=30)
        ax.text(8, 289.2, self.head + ". Простой чертёж-пояснение, не ГОСТ", fontsize=9.5, va="center", zorder=30)
        ax.text(W - 8, 289.2, "Лист %d из %d" % (n, self.ns), fontsize=9.5, ha="right", va="center", zorder=30)
        ax.text(W / 2, 279.0, title, fontsize=15, weight="bold", ha="center", va="center", zorder=30)
        ax.text(8, 8.3, foot, fontsize=7.3, va="center", zorder=30)
        return fig, ax

    @staticmethod
    def save(pdf, fig, png=None):
        if pdf is not None:
            pdf.savefig(fig)
        if png:
            fig.savefig(png, dpi=DPI)
        plt.close(fig)
