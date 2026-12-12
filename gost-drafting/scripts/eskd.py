# -*- coding: utf-8 -*-
"""ЕСКД-библиотека графических документов (matplotlib, координаты - мм листа, начало - левый нижний угол листа).

Развитие C:\\WORK\\gostlib\\eskd.py (13.10-15.11.2026): API прежний (Sheet, V, rough, gen_rough, gen_rough_none, fcf, datum,
cutmark, rough_on_ext, chamfer_dim, view_label, detail_circle, scale_str, gost_scale, num, cw), добавлено:
  * основные надписи по ГОСТ Р 2.104-2023: форма 1 (185x55, чертежи и схемы), форма 2 (185x40, первый лист текстовых
    документов), форма 2а (185x15, последующие листы; графа 35 «Вер.» 10 мм + «Лист» 10 мм); графа 26 только на графических
    документах (поворот 180° для A4 и для форматов с надписью вдоль длинной стороны, 90° - вдоль короткой); графы 19-23 и
    (по желанию) 24-25 на поле подшивки; зоны по ГОСТ Р 2.104 п. 5.4;
  * форматы ГОСТ 2.301: A4, A3, A2, A1, A0 (книжные с суффиксом P), дополнительные A4x3, A4x4, A3x3, A3x4, A2x3;
  * линии ГОСТ 2.303 со штрихами в миллиметрах (не масштабируются толщиной), единая толщина s для рамки и контура;
  * штриховка ГОСТ 2.306 (настоящие линии 45° с шагом в мм, с вырезами), волнистая линия обрыва, линия с изломами;
  * радиус, угловой размер, номера позиций сборочного чертежа (ГОСТ 2.109/2.316), знак неразъёмного соединения (ГОСТ 2.313);
  * DXF по записанным примитивам (слои по толщинам, типы линий ГОСТ, окружности/дуги, тексты), SVG;
  * поиск шрифта ГОСТ 2.304 (GOST type A/B, GOST_BU, ISOCPEUR...) на Windows/Linux/macOS, переменная ESKD_FONT;
    метрики шрифта читаются из файла (fontTools), чтобы оценка ширины текста в check() была честной.

Правила (обязательные):
  1. Масштаб только из ряда ГОСТ 2.302 (scale_str бросает ValueError), на выносном элементе - «А (5:1)».
  2. Размерные числа 3,5 мм (2,5 при тесноте), ТТ и таблицы 2,5-3,5, обозначения видов 5, номера позиций 5-7, графа 2 - 7.
  3. Каждый лист: check() == [] И просмотр PNG глазами (наезды, обрывы, читаемость).
  4. Графы подписей оставлять пустыми, если пользователь не дал фамилии; масса - в кг.
"""
import math
import os
import glob
import textwrap
from contextlib import contextmanager
import functools

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as _fm
from matplotlib.patches import Circle, Polygon, Arc
from matplotlib.backends.backend_pdf import PdfPages  # noqa: F401  (реэкспорт)

matplotlib.rcParams["lines.scale_dashes"] = False     # штрихи задаём в мм, а не в долях толщины
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["svg.fonttype"] = "none"

PT = 72 / 25.4                                         # пунктов в мм
S = 0.5                                                # толщина сплошной основной линии s (ГОСТ 2.303: 0,5...1,4)
LW_MAIN = S
LW_S = S                                               # рамка и основная надпись - тоже основная линия (единая s)
LW_THIN = 0.25                                         # тонкая s/2...s/3
LW_CUT = 0.70                                          # разомкнутая (штрихи секущей плоскости) s...1,5s


def _dash(*mm):
    return (0, tuple(v * PT for v in mm))


LS_HIDDEN = _dash(4.0, 1.5)                            # штриховая: штрих 2-8, промежуток 1-2
LS_CENTER = _dash(12.0, 3.0, 1.0, 3.0)                 # штрихпунктирная тонкая: штрих 5-30, промежуток 3-5
LS_CENTER_SHORT = _dash(6.0, 3.0, 1.0, 3.0)            # для малых окружностей/осей
LS_THICK_CENTER = _dash(5.0, 3.0, 1.0, 3.0)            # штрихпунктирная утолщённая (участки под покрытие/ТО): штрих 3-8
LS_PHANTOM = _dash(12.0, 4.0, 1.0, 4.0, 1.0, 4.0)       # штрихпунктирная с двумя точками: промежуток 4-6
_LS_NAME = {LS_HIDDEN: "ESKD_HIDDEN", LS_CENTER: "ESKD_CENTER", LS_CENTER_SHORT: "ESKD_CENTER2",
            LS_THICK_CENTER: "ESKD_CENTER3", LS_PHANTOM: "ESKD_PHANTOM"}


# ============================================================================================= шрифт
def _find_font():
    env = os.environ.get("ESKD_FONT")
    if env and os.path.isfile(env):
        return env
    dirs = [r"C:\Windows\Fonts", os.path.expanduser(r"~\AppData\Local\Microsoft\Windows\Fonts"),
            "/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts"),
            os.path.expanduser("~/.local/share/fonts"), "/Library/Fonts", os.path.expanduser("~/Library/Fonts"),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")]
    names = ["GOST_BU.ttf", "GOST_B.ttf", "GOST type B.ttf", "GOST_AU.ttf", "GOST_A.ttf", "GOST type A.ttf",
             "gost_2.304.ttf", "ГОСТ тип А.ttf", "ISOCPEUR.ttf", "isocpeur.ttf", "osifont.ttf", "osifont-lgpl3fe.ttf"]
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for n in names:
            hits = glob.glob(os.path.join(d, "**", n), recursive=True)
            if hits:
                return hits[0]
    return None


def _font_metrics(path):
    """(cap/em, средняя ширина/em) из файла шрифта; при неудаче - значения GOST type BU."""
    try:
        from fontTools.ttLib import TTFont
        with TTFont(path, lazy=True) as f:
            em = f["head"].unitsPerEm
            cap = getattr(f["OS/2"], "sCapHeight", 0) or 0
            cm = f.getBestCmap()
            gs = f.getGlyphSet()
            if not cap:
                cap = gs[cm[ord("Н")]].height if hasattr(gs[cm[ord("Н")]], "height") else 0.69 * em
            sample = "АБВГДЕЖЗИКЛМНОПРСТУФХЦЧШЭЮЯабвгдежзиклмнопрстуфхцчшэюя0123456789 ,.-"
            w = [gs[cm[ord(c)]].width for c in sample if ord(c) in cm]
            return cap / em, (sum(w) / len(w)) / em
    except Exception:
        return 1002 / 1460, 0.495


FONT_FILE = _find_font()
if FONT_FILE:
    _fm.fontManager.addfont(FONT_FILE)
    FONT = [_fm.FontProperties(fname=FONT_FILE).get_name(), "DejaVu Sans"]   # недостающие ⌀ ≤ ≥ √ ⊥ - из DejaVu
    CAP, ADV = _font_metrics(FONT_FILE)
else:
    FONT = ["DejaVu Sans"]
    CAP, ADV = 0.729, 0.56                              # DejaVu Sans: прописные 0,729 кегля, шире ГОСТ-шрифта
FONT_IS_GOST = bool(FONT_FILE)

S25, S30, S35, S50, S70, S100 = 2.5 / 3.5, 3.0 / 3.5, 1.0, 5.0 / 3.5, 7.0 / 3.5, 10.0 / 3.5   # size=1.0 -> 3,5 мм

# форматы ГОСТ 2.301 (ширина x высота листа в положении, в котором его читают)
FORMATS = {"A4": (210, 297), "A3": (420, 297), "A3P": (297, 420), "A2": (594, 420), "A2P": (420, 594),
           "A1": (841, 594), "A1P": (594, 841), "A0": (1189, 841), "A0P": (841, 1189),
           "A4x3": (630, 297), "A4x4": (841, 297), "A4x5": (1051, 297), "A3x3": (891, 420), "A3x4": (1189, 420),
           "A2x3": (1261, 594)}
_SCALES_UP = [2, 2.5, 4, 5, 10, 20, 40, 50, 100]
_SCALES_DN = [1, 2, 2.5, 4, 5, 10, 15, 20, 25, 40, 50, 75, 100, 200, 400, 500, 800, 1000]


def cw(size=S35):
    """Средняя ширина знака, мм, для size (1.0 = прописные 3,5 мм)."""
    return 3.5 / CAP * ADV * size


_TW_CACHE = {}
from matplotlib.textpath import TextToPath as _TextToPath
_T2P = _TextToPath()


def wrap_mm(text, width, size=S35, indent=""):
    """Перенос текста по ширине width (мм) с учётом реальной ширины глифов; indent - отступ строк продолжения."""
    out = []
    for part in str(text).split("\n"):
        cur = ""
        for w in part.split(" "):
            cand = (cur + " " + w) if cur else w
            if tw(cand, size) <= width or not cur:
                cur = cand
            else:
                out.append(cur)
                cur = indent + w
        out.append(cur)
    return out


def tw(s, size=S35):
    """Ширина строки, мм (точно - по контурам глифов шрифта; запасной вариант - средняя ширина знака)."""
    s = str(s)
    key = (s, round(size, 4))
    if key in _TW_CACHE:
        return _TW_CACHE[key]
    w = None
    if s.strip():
        try:
            fp = _fm.FontProperties(family=FONT, size=3.5 / CAP * size * PT)
            wpt, _, _ = _T2P.get_text_width_height_descent(s, fp, ismath=False)
            w = wpt / PT
        except Exception:
            w = None
    if w is None:
        w = cw(size) * len(s)
    _TW_CACHE[key] = w
    return w


def num(x, nd=None):
    """Число с десятичной запятой: num(1.5) -> '1,5'; nd - знаков после запятой."""
    s = ("%g" % x) if nd is None else ("%.*f" % (nd, x))
    return s.replace(".", ",")


def scale_str(k):
    """k = мм листа на мм модели. Только масштабы ГОСТ 2.302, иначе ValueError."""
    if k >= 1:
        for s in [1] + _SCALES_UP:
            if abs(k - s) < 1e-9:
                return "%s:1" % num(s)
    else:
        for s in _SCALES_DN:
            if abs(1 / k - s) < 1e-6:
                return "1:%s" % num(s)
    raise ValueError("масштаб %g не из ряда ГОСТ 2.302" % k)


def gost_scale(k_need):
    """Ближайший масштаб ГОСТ 2.302, не крупнее k_need."""
    allk = sorted([1 / s for s in _SCALES_DN] + _SCALES_UP)
    ok = [k for k in allk if k <= k_need + 1e-12]
    return ok[-1] if ok else allk[0]


# ============================================================================================= лист
class Sheet:
    def __init__(self, fmt="A3", title="", code="", material="", scale="1:1", mass="", sheet="1", sheets="1",
                 form="1", org="", liter="", doc=None, people=None, dates=None, ver=None, ver_cell=True,
                 first_use="", sprav="", g2425=False, zones=False, copied="", tech_control=True, inv="",
                 dpi_hint=None):
        """fmt: A4 | A3 | A3P | A2 | A2P | A1 | A1P | A0 | A0P | A4x3 ...
        form: '1' (первый лист чертежа/схемы, 185x55), '2' (первый лист текстового документа, 185x40),
              '2a' (последующие листы, 185x15).
        doc: 'drawing' (чертёж/схема - есть графа 26) | 'text' (спецификация, ПЭ3, ВП - графы 26 нет).
             По умолчанию: form '2' -> 'text', иначе 'drawing'.
        title - наименование (графа 1, можно с '\\n'), code - обозначение (графа 2), material - графа 3 (только детали).
        people - {'Разраб.': 'Иванов', 'Пров.': ..., 'Т.контр.': ..., 'Н.контр.': ..., 'Утв.': ...}; dates - то же для дат.
        ver - номер версии (графа 35), рисуется на форме 1/2, если задан; на форме 2а ячейка «Вер.» есть всегда
        (ГОСТ Р 2.104-2023), ver_cell=False - старая форма 2а (графа 2 110 мм) для совместимости с ранними листами.
        first_use / sprav - графы 25 «Перв. примен.» и 24 «Справ. №» (первый лист чертежа/схемы), g2425=True - рисовать
        их пустыми. zones=True - отметки зон (ГОСТ Р 2.104 п. 5.4). inv - инв. № подлинника (графа 19)."""
        self.W, self.H = FORMATS[fmt]
        self.fmtname = fmt
        self.fmt = fmt.rstrip("P")
        self.form = form.replace("а", "a")
        self.doc = doc or ("text" if self.form == "2" else "drawing")
        self.fig = plt.figure(figsize=(self.W / 25.4, self.H / 25.4))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, self.W)
        self.ax.set_ylim(0, self.H)
        self.ax.set_aspect("equal")
        self.ax.axis("off")
        self.texts, self.segs, self.keepout, self.tsegs = [], [], [], []
        # разметка для check(): группа (один размер, одна выноска, одна рамка допуска...) и род линии
        self.segm, self.tsegm, self.textm = [], [], []    # (группа, род, толщина) / группа - параллельно segs/tsegs/texts
        self.alltexts = []                                # все надписи, включая таблицы и рамку - для проверки размера
        self.solids = []                                  # зачернённые фигуры (стрелки, треугольники баз, точки): (pts, гр.)
        self.boxes = []                                   # габариты «твёрдых» объектов: (x0, y0, x1, y1, группа, имя)
        self.junctions = []                               # точки электрических соединений (схемы)
        self.notes = []                                   # проблемы, найденные при построении (не влезло и т.п.)
        self._g, self._gk, self._gn, self._kind = 0, "geom", 0, None
        self.gkind = {0: "geom"}
        self.rec = []                                     # примитивы для DXF: ('L', p, q, lw, ls) ...
        self.fs = 3.5 / CAP * PT                          # size = 1.0 -> прописные 3,5 мм
        self.x0, self.y0 = self.W - 5 - 185, 5            # левый нижний угол основной надписи
        self.hstamp = {"1": 55, "2": 40, "2a": 15}[self.form]
        self.people = people or {}
        self.dates = dates or {}
        self.ver, self.ver_cell = ver, ver_cell
        self._frame(title, code, material, scale, mass, sheet, sheets, org, liter, tech_control)
        self._margin(first_use, sprav, g2425, inv)
        if self.doc != "text":
            self._g26(code)
        if zones:
            self._zones()

    # ------------------------------------------------------------------------------------------- примитивы
    @contextmanager
    def group(self, kind):
        """Группа элементов одного обозначения (размер, выноска, рамка допуска, УГО...). check() не сравнивает
        надписи группы между собой; у групп-«объектов» (рамки, таблицы, знаки) не сравнивает надписи с их линиями."""
        old = (self._g, self._gk, self._kind)
        self._gn += 1
        self._g, self._gk, self._kind = self._gn, kind, None
        self.gkind[self._g] = kind
        try:
            yield self._g
        finally:
            self._g, self._gk, self._kind = old

    @contextmanager
    def kind(self, k):
        """Род линий внутри группы: 'ext' (выносная), 'dimline', 'leader', 'shelf', 'wire', 'cut'..."""
        old = self._kind
        self._kind = k
        try:
            yield
        finally:
            self._kind = old

    def box(self, x0, y0, x1, y1, name=""):
        """Объявить габарит «твёрдого» объекта текущей группы: чужие линии и надписи не должны в него заходить."""
        self.boxes.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), self._g, name or self._gk))

    def solid(self, pts):
        self.solids.append(([tuple(map(float, q)) for q in pts], self._g))

    def line(self, p, q, w=LW_MAIN, ls="-", c="k", track=True):
        """track: True - линия участвует во всех проверках; 'text' - только «текст/линия» (штриховка);
        False - не проверяется (рамка, основная надпись, внутренние линии объектов, объявленных через box())."""
        self.ax.plot([p[0], q[0]], [p[1], q[1]], color=c, lw=w * PT, ls=ls, solid_capstyle="butt",
                     dash_capstyle="butt")
        self.rec.append(("L", tuple(p), tuple(q), w, ls))
        k = self._kind or ("hidden" if ls == LS_HIDDEN else ("axis" if ls != "-" else "geom"))
        if track is True:
            self.segs.append((tuple(p), tuple(q)))
            self.segm.append((self._g, k, w))
        elif track == "text" or ls != "-":                # осевые, невидимые, штриховка: «текст/линия»
            self.tsegs.append((tuple(p), tuple(q)))
            self.tsegm.append((self._g, "hatch" if track == "text" else k, w))

    def poly(self, pts, w=LW_MAIN, closed=True, fill=None, hatch=None, track=True, ls="-"):
        pts = [tuple(p) for p in pts]
        if hatch:                                         # совместимость: hatch=строка -> штриховка 45°, шаг 2 мм
            self.hatch([pts], step=2.0 if not isinstance(hatch, (int, float)) else float(hatch))
        if fill:
            self.ax.add_patch(Polygon(pts, closed=True, fc=fill, ec="none", lw=0))
        seq = pts + ([pts[0]] if closed else [])
        for p, q in zip(seq[:-1], seq[1:]):
            self.line(p, q, w, ls=ls, track=track)

    def rect(self, x, y, w, h, lw=LW_MAIN, hatch=None, track=True, ls="-"):
        self.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], lw, hatch=hatch, track=track, ls=ls)

    def circle(self, c, r, lw=LW_MAIN, ls="-", track=True):
        self.ax.add_patch(Circle(c, r, fc="none", ec="k", lw=lw * PT, ls=ls))
        self.rec.append(("C", tuple(c), r, lw, ls))
        if track:
            n = 24
            a = np.linspace(0, 2 * np.pi, n + 1)
            for i in range(n):
                self.segs.append(((c[0] + r * np.cos(a[i]), c[1] + r * np.sin(a[i])),
                                  (c[0] + r * np.cos(a[i + 1]), c[1] + r * np.sin(a[i + 1]))))
                self.segm.append((self._g, self._kind or "geom", lw))

    def arc(self, c, r, a0, a1, lw=LW_MAIN, ls="-", track=True):
        """Дуга против часовой стрелки от a0 до a1 (градусы)."""
        self.ax.add_patch(Arc(c, 2 * r, 2 * r, theta1=a0, theta2=a1, ec="k", lw=lw * PT, ls=ls))
        self.rec.append(("A", tuple(c), r, a0, a1, lw, ls))
        if track:
            aa = np.radians(np.linspace(a0, a1 if a1 > a0 else a1 + 360, 13))
            for i in range(12):
                self.segs.append(((c[0] + r * np.cos(aa[i]), c[1] + r * np.sin(aa[i])),
                                  (c[0] + r * np.cos(aa[i + 1]), c[1] + r * np.sin(aa[i + 1]))))
                self.segm.append((self._g, self._kind or "geom", lw))

    def dot(self, c, r=0.5):
        self.ax.add_patch(Circle(c, r, fc="k", ec="k", lw=0))
        self.rec.append(("D", tuple(c), r))
        self.solid([(c[0] - r, c[1] - r), (c[0] + r, c[1] - r), (c[0] + r, c[1] + r), (c[0] - r, c[1] + r)])

    def center(self, p, q, short=False):
        self.line(p, q, LW_THIN, ls=LS_CENTER_SHORT if short else LS_CENTER, track=False)

    def cross(self, c, r, ext=2.5):
        """Центровые линии окружности радиуса r (мм листа): выступ за контур 2-5 мм; для r < 6 - короткий штрих."""
        sh = r < 6
        self.center((c[0] - r - ext, c[1]), (c[0] + r + ext, c[1]), sh)
        self.center((c[0], c[1] - r - ext), (c[0], c[1] + r + ext), sh)

    def text(self, x, y, s, ha="center", va="center", size=1.0, rot=0, track=True, color="k", anchor=False, **_):
        """anchor=True - ha/va относятся к повёрнутому тексту (rotation_mode='anchor'), а не к его габариту."""
        s = str(s).replace("Ø", "⌀").replace("ø", "⌀")      # знак диаметра ГОСТ 2.307 (не перечёркнутый ноль)
        t = self.ax.text(x, y, s, ha=ha, va=va, fontsize=self.fs * size, rotation=rot, family=FONT, color=color,
                         rotation_mode="anchor" if (anchor or rot not in (0, 90, 180, 270)) else "default")
        self.rec.append(("T", x, y, s, 3.5 * size, rot, ha, va))
        self.alltexts.append(t)
        if track:
            self.texts.append(t)
            self.textm.append(self._g)
        return t

    def arrow(self, tip, direction, L=3.0, Wd=0.9):
        d = np.array(direction, float)
        d /= np.linalg.norm(d)
        n = np.array([-d[1], d[0]])
        b = np.array(tip) - d * L
        tri = [tuple(tip), tuple(b + n * Wd / 2), tuple(b - n * Wd / 2)]
        self.ax.add_patch(Polygon(tri, closed=True, fc="k", ec="k", lw=0))
        self.rec.append(("F", tri))
        self.solid(tri)

    # ------------------------------------------------------------------------------------------- штриховка, обрывы
    def hatch(self, rings, step=2.0, angle=45.0, lw=LW_THIN, track="text", phase=0.0):
        """Штриховка ГОСТ 2.306 (металлы - 45°, шаг 1-10 мм по площади; смежные детали - встречный наклон или другой
        шаг). rings - список контуров [[(x,y)...], ...]: первый - внешний, остальные - вырезы (правило чёт-нечет).
        phase - сдвиг штрихов по нормали в мм листа. Для соседней детали можно задать step/2."""
        if not math.isfinite(step) or step <= 0 or not math.isfinite(phase):
            raise ValueError("Шаг штриховки должен быть положительным, сдвиг конечным")
        phase %= step
        a = math.radians(angle)
        u = np.array([math.cos(a), math.sin(a)])            # направление штриха
        nv = np.array([-u[1], u[0]])                        # нормаль - по ней идём шагом
        allp = np.array([p for r in rings for p in r], float)
        proj = allp @ nv - phase
        k0, k1 = math.floor(proj.min() / step) + 1, math.ceil(proj.max() / step)
        edges = []
        for r in rings:
            r = [np.array(p, float) for p in r]
            edges += list(zip(r, r[1:] + r[:1]))
        for k in range(k0, k1):
            c = k * step + phase
            ts = []
            for p, q in edges:
                dp, dq = p @ nv - c, q @ nv - c
                if (dp > 0) != (dq > 0):
                    x = p + (q - p) * (dp / (dp - dq))
                    ts.append(x @ u)
            ts.sort()
            base = nv * c
            for t0, t1 in zip(ts[0::2], ts[1::2]):
                self.line(tuple(base + u * t0), tuple(base + u * t1), lw, track=track)

    def wave(self, p, q, amp=1.2, period=8.0, lw=LW_THIN):
        """Сплошная волнистая линия обрыва (ГОСТ 2.303)."""
        p, q = np.array(p, float), np.array(q, float)
        L = np.linalg.norm(q - p)
        d = (q - p) / L
        n = np.array([-d[1], d[0]])
        t = np.linspace(0, L, max(12, int(L / period * 16)))
        pts = [p + d * ti + n * amp * math.sin(2 * math.pi * ti / period) for ti in t]
        for a_, b_ in zip(pts[:-1], pts[1:]):
            self.line(tuple(a_), tuple(b_), lw, track=False)

    def zigzag(self, p, q, h=4.0, w=3.0, lw=LW_THIN, over=3.0):
        """Сплошная тонкая с изломами (длинные обрывы), выступает за контур на 2-4 мм."""
        p, q = np.array(p, float), np.array(q, float)
        L = np.linalg.norm(q - p)
        d = (q - p) / L
        n = np.array([-d[1], d[0]])
        a = p - d * over
        b = q + d * over
        m = (a + b) / 2
        pts = [a, m - d * w / 2, m - d * w / 4 + n * h / 2, m + d * w / 4 - n * h / 2, m + d * w / 2, b]
        for a_, b_ in zip(pts[:-1], pts[1:]):
            self.line(tuple(a_), tuple(b_), lw, track=False)

    # ------------------------------------------------------------------------------------------- размеры
    def dim(self, p, q, off, s, orient="h", tpos=0.5, size=S35, tol=None, boxed=False):
        """Линейный размер (см. _dim); boxed=True - теоретически точный размер в рамке."""
        with self.group("dim"):
            return self._dim(p, q, off, s, orient, tpos, size, tol, boxed)

    def _dim(self, p, q, off, s, orient="h", tpos=0.5, size=S35, tol=None, boxed=False):
        """Линейный размер ГОСТ 2.307 (tol - предельные отклонения мелким шрифтом: "+0,01" или ("+0,02", "-0,01");
        симметричные писать прямо в s: "7,2±0,005") между p и q (мм листа); off - вынос размерной линии от p (знак =
        сторона); orient 'h' | 'v' | 'a' (параллельно pq). Короткий размер - стрелки снаружи, текст за пределы."""
        p, q = np.array(p, float), np.array(q, float)
        if orient == "a":
            d = (q - p) / np.linalg.norm(q - p)
            nrm = np.array([-d[1], d[0]])
            a, b = p + nrm * off, q + nrm * off
            self._kind = "ext"
            self.line(tuple(p), tuple(a + nrm * 1.5 * np.sign(off)), LW_THIN)
            self.line(tuple(q), tuple(b + nrm * 1.5 * np.sign(off)), LW_THIN)
            rot = math.degrees(math.atan2(d[1], d[0]))
            if rot > 90 or rot <= -90:
                rot += 180
            tnorm = nrm if nrm[1] >= 0 else -nrm
            tx = a + (b - a) * tpos + tnorm * 1.8
            ha, va = "center", "bottom"
        elif orient == "h":
            yl = (max(p[1], q[1]) if off > 0 else min(p[1], q[1])) + off
            a, b = np.array([p[0], yl]), np.array([q[0], yl])
            ext = 1.5 * np.sign(off) if off else 0
            self._kind = "ext"
            self.line(tuple(p), (p[0], yl + ext), LW_THIN)
            self.line(tuple(q), (q[0], yl + ext), LW_THIN)
            tx = a + (b - a) * tpos + np.array([0, 1.0])
            rot, ha, va = 0, "center", "bottom"
            tnorm = np.array([0, 1.0])
        else:
            xl = (max(p[0], q[0]) if off > 0 else min(p[0], q[0])) + off
            a, b = np.array([xl, p[1]]), np.array([xl, q[1]])
            ext = 1.5 * np.sign(off)
            self._kind = "ext"
            self.line(tuple(p), (xl + ext, p[1]), LW_THIN)
            self.line(tuple(q), (xl + ext, q[1]), LW_THIN)
            tx = a + (b - a) * tpos + np.array([-1.0, 0])
            rot, ha, va = 90, "right", "center"
            tnorm = np.array([-1.0, 0])
        Ld = np.linalg.norm(b - a)
        dd = (b - a) / max(Ld, 1e-9)
        self._kind = "dimline"
        tl = None if tol is None else (tuple(tol) if isinstance(tol, (tuple, list)) else (tol, None))
        st = size * 0.7
        Wm = tw(s, size)
        Wt = max(tw(t, st) for t in tl if t) if tl else 0.0
        total = Wm + (0.6 + Wt if tl else 0.0)
        Lt = total + 2.0
        if Lt > Ld - 2 and tpos == 0.5:            # не влезает - текст на полке за стрелкой
            tpos = 1.0 + (Lt / 2 + 3.0) / max(Ld, 1e-6)
            off_t = (np.array([0, 1.0]) if orient == "h" else (np.array([-1.0, 0]) if orient == "v" else tnorm * 1.8))
            tx = a + (b - a) * tpos + off_t
            self.line(tuple(b), tuple(a + (b - a) * (1.0 + (Lt + 3.0) / max(Ld, 1e-6))), LW_THIN)
        self.line(tuple(a), tuple(b), LW_THIN)
        if Ld > 8:
            self.arrow(tuple(a), -dd)
            self.arrow(tuple(b), dd)
        else:
            self.arrow(tuple(a), dd)
            self.arrow(tuple(b), -dd)
            self.line(tuple(a - dd * 5), tuple(b + dd * 5), LW_THIN)
        if not tl or orient == "a":
            t_ = self.text(tx[0], tx[1], s + ((" " + " ".join(t for t in tl if t)) if tl else ""), rot=rot,
                           size=size, va=va, ha=ha)
            if boxed:                                   # теоретически точный размер - в рамке (ГОСТ 2.308)
                r_ = self.fig.canvas.get_renderer()
                bb = t_.get_window_extent(r_)
                inv = self.ax.transData.inverted()
                (bx0, by0), (bx1, by1) = inv.transform([[bb.x0, bb.y0], [bb.x1, bb.y1]])
                bx0, bx1, by0, by1 = min(bx0, bx1) - 0.4, max(bx0, bx1) + 0.4, min(by0, by1) - 0.2, max(by0, by1)
                for P_, Q_ in (((bx0, by0), (bx1, by0)), ((bx1, by0), (bx1, by1)), ((bx1, by1), (bx0, by1)),
                               ((bx0, by1), (bx0, by0))):
                    self.line(P_, Q_, LW_THIN, track=False)
        else:
            # ГОСТ 2.307: верхнее отклонение над нижним, шрифт мельче; нулевое не пишут (tol=("", "-0,1") -> 60-0,1)
            u = np.array([1.0, 0]) if orient == "h" else np.array([0, 1.0])
            nup = np.array([0, 1.0]) if orient == "h" else np.array([-1.0, 0])
            R = tx - (np.array([0, 1.0]) if orient == "h" else np.array([-1.0, 0])) + nup * 1.0
            st_cap = 3.5 * st
            m0 = R + u * (-total / 2)
            self.text(m0[0], m0[1], s, rot=rot, size=size, va="bottom", ha="left", anchor=True)
            d0 = R + u * (-total / 2 + Wm + 0.6)
            two = bool(tl[0]) and bool(tl[1])
            if tl[1]:
                lo = d0 + nup * (-0.4 if two else 0.0)
                self.text(lo[0], lo[1], tl[1], rot=rot, size=st, va="bottom", ha="left", anchor=True)
            if tl[0]:
                up = d0 + nup * ((st_cap + 0.5) if two else 3.5 * size - st_cap)
                self.text(up[0], up[1], tl[0], rot=rot, size=st, va="bottom", ha="left", anchor=True)

    def diam(self, c, r, ang_deg, s, size=S35, outside=True):
        with self.group("dim"):
            return self._diam(c, r, ang_deg, s, size, outside)

    def _diam(self, c, r, ang_deg, s, size=S35, outside=True):
        """Диаметр по ГОСТ 2.307: размерная линия через центр под углом, текст на полке снаружи."""
        a = math.radians(ang_deg)
        u = np.array([math.cos(a), math.sin(a)])
        p1, p2 = np.array(c) - u * r, np.array(c) + u * r
        self._kind = "dimline"
        self.line(tuple(p1), tuple(p2), LW_THIN)
        self.arrow(tuple(p1), -u)
        self.arrow(tuple(p2), u)
        if outside:
            e = p2 + u * 6
            self.line(tuple(p2), tuple(e), LW_THIN)
            w = tw(s, size) + 2
            sgn = 1 if u[0] >= 0 else -1
            self.line(tuple(e), (e[0] + sgn * w, e[1]), LW_THIN)
            self.text(e[0] + sgn * w / 2, e[1] + 0.8, s, va="bottom", size=size)

    def radius(self, c, r, ang_deg, s, size=S35, inside=False):
        with self.group("dim"):
            return self._radius(c, r, ang_deg, s, size, inside)

    def _radius(self, c, r, ang_deg, s, size=S35, inside=False):
        """Радиус ГОСТ 2.307: размерная линия от центра (или от точки на продолжении) к дуге, одна стрелка на дуге,
        текст «R5» на полке. inside=True - текст внутри по линии (большие радиусы)."""
        a = math.radians(ang_deg)
        u = np.array([math.cos(a), math.sin(a)])
        c = np.array(c, float)
        tip = c + u * r
        start = c if r < 40 else c + u * (r - 25)
        self._kind = "dimline"
        self.line(tuple(start), tuple(tip), LW_THIN)
        self.arrow(tuple(tip), u)
        if inside:
            m = (start + tip) / 2
            rot = math.degrees(a)
            if rot > 90 or rot <= -90:
                rot += 180
            self.text(m[0], m[1] + 1.0, s, rot=rot, size=size, va="bottom")
            return
        e = tip + u * 5
        self.line(tuple(tip), tuple(e), LW_THIN)
        w = tw(s, size) + 2
        sgn = 1 if u[0] >= 0 else -1
        self.line(tuple(e), (e[0] + sgn * w, e[1]), LW_THIN)
        self.text(e[0] + sgn * w / 2, e[1] + 0.8, s, va="bottom", size=size)

    def angle_dim(self, c, r, a0, a1, s, size=S35):
        with self.group("dim"):
            return self._angle_dim(c, r, a0, a1, s, size)

    def _angle_dim(self, c, r, a0, a1, s, size=S35):
        """Угловой размер ГОСТ 2.307: дуга радиуса r с центром в вершине угла, стрелки на концах, текст над дугой
        (в зоне над горизонталью - по дуге; ниже - на полке не делаем, задавайте r и углы так, чтобы текст был сверху)."""
        self.arc(c, r, a0, a1, LW_THIN)
        for ang, sg in ((a0, 1), (a1, -1)):
            t = math.radians(ang)
            p = np.array(c) + r * np.array([math.cos(t), math.sin(t)])
            tang = np.array([-math.sin(t), math.cos(t)]) * -sg
            self.arrow(tuple(p), tang, L=2.5, Wd=0.8)
        tm = math.radians((a0 + a1) / 2)
        p = np.array(c) + (r + 1.5) * np.array([math.cos(tm), math.sin(tm)])
        rot = math.degrees(tm) - 90
        if rot < -90:
            rot += 180
        self.text(p[0], p[1], s, rot=rot, size=size, va="bottom")

    def leader(self, tip, pos, s, ha="left", size=S35, arrow=True, dot=False, under=None):
        with self.group("leader"):
            return self._leader(tip, pos, s, ha, size, arrow, dot, under)

    def _leader(self, tip, pos, s, ha="left", size=S35, arrow=True, dot=False, under=None):
        """Линия-выноска ГОСТ Р 2.316: от tip (стрелка - на контуре; точка - внутри контура) к pos, полка с текстом
        (ha - в какую сторону полка); under - надпись под полкой (например «4 отв.» или «4 фаски»)."""
        self._kind = "leader"
        self.line(tip, pos, LW_THIN)
        if dot:
            self.dot(tip, 0.5)
        elif arrow:
            self.arrow(tuple(tip), np.array(tip) - np.array(pos), L=2.5, Wd=0.8)
        w = max(tw(s, size), tw(under or "", size)) + 2
        x2 = pos[0] + (w if ha == "left" else -w)
        self._kind = "shelf"
        self.line(pos, (x2, pos[1]), LW_THIN)
        self.text((pos[0] + x2) / 2, pos[1] + 0.8, s, va="bottom", size=size)
        if under:
            self.text((pos[0] + x2) / 2, pos[1] - 0.8, under, va="top", size=size)

    def position(self, tip, pos, n, size=S50, ha="left"):
        """Номер позиции сборочного чертежа (ГОСТ 2.109, ГОСТ Р 2.316): выноска с точкой на изображении детали,
        полка, номер над полкой шрифтом на 1-2 размера крупнее размерных чисел. Полки позиций выравнивают
        в колонку или строку (см. positions())."""
        self.leader(tip, pos, str(n), ha=ha, size=size, arrow=False, dot=True)

    def positions(self, items, x=None, y=None, size=S50, ha="left"):
        """Группа позиций с полками на одной вертикали (x задан) или горизонтали (y задан).
        items: [(tip, n, coord)] - coord = y полки (если x) или x полки (если y)."""
        for tip, n, cc in items:
            pos = (x, cc) if x is not None else (cc, y)
            self.position(tip, pos, n, size=size, ha=ha)

    def join_mark(self, tip, pos, kind="solder", text="", around=False, size=S35):
        with self.group("leader"):
            return self._join_mark(tip, pos, kind, text, around, size)

    def _join_mark(self, tip, pos, kind="solder", text="", around=False, size=S35):
        """Неразъёмное соединение ГОСТ 2.313: выноска со стрелкой к шву, на выноске основной линией знак:
        'solder' - пайка (дуга), 'glue' - склеивание (знак «К»), 'stitch' - сшивание; around=True - шов по
        замкнутому контуру (окружность ⌀3-5 на изломе выноски). text - номер шва/припой на полке."""
        tip, pos = np.array(tip, float), np.array(pos, float)
        self._kind = "leader"
        self.line(tuple(tip), tuple(pos), LW_THIN)
        self.arrow(tuple(tip), tip - pos, L=2.5, Wd=0.8)
        d = (pos - tip) / np.linalg.norm(pos - tip)
        n = np.array([-d[1], d[0]])
        m = tip + d * min(10.0, 0.45 * np.linalg.norm(pos - tip))
        self._kind = "mark"
        if kind == "solder":
            ang = math.degrees(math.atan2(d[1], d[0]))
            self.arc(tuple(m), 2.0, ang - 90, ang + 90, LW_MAIN)
        elif kind == "glue":
            self.line(tuple(m - n * 2), tuple(m + n * 2), LW_MAIN)
            self.line(tuple(m), tuple(m + d * 2 + n * 2), LW_MAIN)
            self.line(tuple(m), tuple(m + d * 2 - n * 2), LW_MAIN)
        else:
            self.line(tuple(m - n * 2 - d), tuple(m + n * 2 + d), LW_MAIN)
        if around:
            self.circle(tuple(pos), 1.75, LW_THIN, track=False)
        if text:
            w = tw(text, size) + 2
            sg = 1 if d[0] >= 0 else -1
            self._kind = "shelf"
            self.line(tuple(pos), (pos[0] + sg * w, pos[1]), LW_THIN)
            self.text(pos[0] + sg * w / 2, pos[1] + 0.8, text, va="bottom", size=size)

    # ------------------------------------------------------------------------------------------- рамка
    def _T(self, x, y, t, sz=S25, **kw):
        return self.text(x, y, t, size=sz, track=False, **kw)

    def _fit(self, s, width, smax):
        return min(smax, width / (tw(s, 1.0) + 1e-9)) if str(s) else smax

    def _frame(self, title, code, material, scale, mass, sheet, sheets, org, liter, tech_control):
        W, H = self.W, self.H
        th, tn = LW_S, LW_THIN
        L = lambda p, q, w=th: self.line(p, q, w, track=False)        # noqa: E731
        T = self._T
        self.poly([(20, 5), (W - 5, 5), (W - 5, H - 5), (20, H - 5)], th, track=False)
        x0, y0 = self.x0, self.y0
        X = lambda x: x0 + x                                           # noqa: E731
        Y = lambda y: y0 + y                                           # noqa: E731
        hs = self.hstamp
        self.poly([(X(0), Y(0)), (X(185), Y(0)), (X(185), Y(hs)), (X(0), Y(hs))], th, track=False)
        self.keepout.append((X(0), Y(0), X(185), Y(hs)))
        role_rows = []
        if self.form == "1":
            for xx in (17, 40, 55, 65):
                L((X(xx), Y(0)), (X(xx), Y(55)))
            L((X(7), Y(30)), (X(7), Y(55)))
            for yy in (5, 10, 15, 20, 25, 40, 45, 50):
                L((X(0), Y(yy)), (X(65), Y(yy)), tn)
            for yy in (30, 35):
                L((X(0), Y(yy)), (X(65), Y(yy)))
            hdr_y = 32.5
            role_rows = [("Разраб.", 27.5), ("Пров.", 22.5), ("Т.контр." if tech_control else "", 17.5), ("", 12.5),
                         ("Н.контр.", 7.5), ("Утв.", 2.5)]
            L((X(65), Y(40)), (X(185), Y(40)))
            L((X(65), Y(15)), (X(185), Y(15)))
            L((X(135), Y(0)), (X(135), Y(40)))
            L((X(135), Y(20)), (X(185), Y(20)))
            L((X(135), Y(35)), (X(185), Y(35)))
            for xx in (150, 167):
                L((X(xx), Y(20)), (X(xx), Y(40)))
            for xx in (140, 145):
                L((X(xx), Y(20)), (X(xx), Y(35)), tn)
            L((X(155), Y(15)), (X(155), Y(20)), tn)
            T(X(142.5), Y(37.5), "Лит.")
            T(X(158.5), Y(37.5), "Масса")
            T(X(176), Y(37.5), "Масштаб")
            for i, ch in enumerate(str(liter)[:3]):
                T(X(137.5 + 5 * i), Y(27.5), ch, S35)
            T(X(158.5), Y(27.5), mass, self._fit(mass, 15.5, S35))
            T(X(176), Y(27.5), scale, self._fit(scale, 16.5, S35))
            T(X(145), Y(17.5), "Лист %s" % (sheet if str(sheets) != "1" else ""))
            T(X(170), Y(17.5), "Листов %s" % sheets)
            g2r = 185
            if self.ver is not None:                                    # графа 35 «Вер.» (ГОСТ Р 2.104-2023)
                L((X(175), Y(40)), (X(175), Y(55)))
                L((X(175), Y(50)), (X(185), Y(50)), tn)
                T(X(180), Y(52.5), "Вер.", 0.55)
                T(X(180), Y(45), str(self.ver), S35)
                g2r = 175
            T((X(65) + X(g2r)) / 2, Y(47.5), code, self._fit(code, g2r - 65 - 6, S70))          # графа 2
            tl = str(title).split("\n")                                                          # графа 1
            sz1 = min(S50, min(64 / max(tw(t, 1.0), 1e-6) for t in tl), 22 / (len(tl) * 3.5 * 1.45))
            for i, t in enumerate(tl):
                T(X(100), Y(27.5 + (len(tl) - 1) * 3.5 * sz1 * 0.75 - 3.5 * sz1 * 1.5 * i), t, sz1)
            if material:
                ml = str(material).split("\n")
                szm = min(S35, min(66 / max(tw(t, 1.0), 1e-6) for t in ml))
                for i, t in enumerate(ml):
                    T(X(100), Y(7.5 + (len(ml) - 1) * 2.6 - 5.2 * i), t, szm)                   # графа 3
            if org:
                T(X(160), Y(7.5), org, self._fit(org, 46, S35))                                 # графа 9
        elif self.form == "2":
            for xx in (17, 40, 55, 65):
                L((X(xx), Y(0)), (X(xx), Y(40)))
            L((X(7), Y(25)), (X(7), Y(40)))
            for yy in (5, 10, 15, 20, 35):
                L((X(0), Y(yy)), (X(65), Y(yy)), tn)
            for yy in (25, 30):
                L((X(0), Y(yy)), (X(65), Y(yy)))
            hdr_y = 27.5
            role_rows = [("Разраб.", 22.5), ("Пров.", 17.5), ("", 12.5), ("Н.контр.", 7.5), ("Утв.", 2.5)]
            L((X(65), Y(25)), (X(185), Y(25)))
            L((X(135), Y(0)), (X(135), Y(25)))
            L((X(135), Y(15)), (X(185), Y(15)))
            L((X(135), Y(20)), (X(185), Y(20)), tn)
            for xx in (150, 165):
                L((X(xx), Y(15)), (X(xx), Y(25)))
            for xx in (140, 145):
                L((X(xx), Y(15)), (X(xx), Y(20)), tn)
            T(X(142.5), Y(22.5), "Лит.")
            T(X(157.5), Y(22.5), "Лист")
            T(X(175), Y(22.5), "Листов")
            for i, ch in enumerate(str(liter)[:3]):
                T(X(137.5 + 5 * i), Y(17.5), ch, S25)
            T(X(157.5), Y(17.5), sheet if str(sheets) != "1" else "", S25)
            T(X(175), Y(17.5), sheets, S25)
            g2r = 185
            if self.ver is not None:
                L((X(175), Y(25)), (X(175), Y(40)))
                L((X(175), Y(35)), (X(185), Y(35)), tn)
                T(X(180), Y(37.5), "Вер.", 0.55)
                T(X(180), Y(30), str(self.ver), S35)
                g2r = 175
            T((X(65) + X(g2r)) / 2, Y(32.5), code, self._fit(code, g2r - 65 - 6, S70))
            tl = str(title).split("\n")
            sz1 = min(S50, min(64 / max(tw(t, 1.0), 1e-6) for t in tl), 22 / (len(tl) * 3.5 * 1.45))
            for i, t in enumerate(tl):
                T(X(100), Y(12.5 + (len(tl) - 1) * 3.5 * sz1 * 0.75 - 3.5 * sz1 * 1.5 * i), t, sz1)
            if org:
                T(X(160), Y(7.5), org, self._fit(org, 46, S35))
        else:                                                                                # форма 2а
            for xx in (7, 17, 40, 55, 65):
                L((X(xx), Y(0)), (X(xx), Y(15)))
            L((X(0), Y(5)), (X(65), Y(5)))
            L((X(0), Y(10)), (X(65), Y(10)), tn)
            hdr_y = 2.5
            L((X(175), Y(0)), (X(175), Y(15)))
            if self.ver_cell:                                                                # ГОСТ Р 2.104-2023
                L((X(165), Y(0)), (X(165), Y(15)))
                L((X(165), Y(10)), (X(185), Y(10)), tn)
                T(X(170), Y(12.5), "Вер.", 0.55)
                if self.ver is not None:
                    T(X(170), Y(5), str(self.ver), S35)
                T(X(180), Y(12.5), "Лист", 0.55)
                T(X(180), Y(5), str(sheet), S35)
                g2r = 165
            else:                                                                            # ГОСТ 2.104-2006
                L((X(175), Y(8)), (X(185), Y(8)), tn)
                T(X(180), Y(11.5), "Лист")
                T(X(180), Y(4), str(sheet), S35)
                g2r = 175
            T((X(65) + X(g2r)) / 2, Y(7.5), code, self._fit(code, g2r - 65 - 6, S50))
        for t, xa, xb in (("Изм.", 0, 7), ("Лист", 7, 17), ("№ докум.", 17, 40), ("Подп.", 40, 55), ("Дата", 55, 65)):
            T(X((xa + xb) / 2), Y(hdr_y), t, 0.55 if xb - xa < 8 else S25)
        for role, yy in role_rows:
            if role:
                T(X(1), Y(yy), role, S25, ha="left")
            fam = self.people.get(role, "") if role else ""
            if fam:
                T(X(18), Y(yy), fam, self._fit(fam, 21, S25), ha="left")
            dt = self.dates.get(role, "") if role else ""
            if dt:
                T(X(60), Y(yy), dt, self._fit(dt, 9.5, S25))
        T(X(100), 2.4, "Копировал")
        T(X(160), 2.4, "Формат %s" % self.fmt)

    def _margin(self, first_use, sprav, g2425, inv):
        """Графы 19-23 на поле подшивки (все листы) и 24-25 (первый лист чертежей и схем, по желанию)."""
        L = lambda p, q: self.line(p, q, LW_S, track=False)                                    # noqa: E731
        yy = 5
        for h, t in ((25, "Инв. № подл."), (35, "Подп. и дата"), (25, "Взам. инв. №"), (25, "Инв. № дубл."),
                     (35, "Подп. и дата")):
            self.poly([(8, yy), (20, yy), (20, yy + h), (8, yy + h)], LW_S, track=False)
            L((13, yy), (13, yy + h))
            self._T(10.5, yy + h / 2, t, S25, rot=90)
            if t == "Инв. № подл." and inv:
                self._T(16.5, yy + h / 2, inv, S25, rot=90)
            yy += h
        if (g2425 or first_use or sprav) and self.form == "1":
            top = self.H - 5
            for h, t, v in ((60, "Перв. примен.", first_use), (60, "Справ. №", sprav)):
                self.poly([(8, top - h), (20, top - h), (20, top), (8, top)], LW_S, track=False)
                L((13, top - h), (13, top))
                self._T(10.5, top - h / 2, t, S25, rot=90)
                if v:
                    self._T(16.5, top - h / 2, v, self._fit(v, h - 4, S25), rot=90)
                top -= h

    def _g26(self, code):
        """Графа 26 (14x70): обозначение, повернутое на 180° (A4 и форматы > A4 с надписью вдоль длинной стороны) или на
        90° (форматы > A4 с надписью вдоль короткой стороны)."""
        H = self.H
        portrait_big = self.H > self.W and self.fmt != "A4"
        if not portrait_big:
            self.poly([(20, H - 19), (90, H - 19), (90, H - 5), (20, H - 5)], LW_S, track=False)
            self._T(55, H - 12, code, self._fit(code, 66, S50), rot=180)
            self.keepout.append((20, H - 19, 90, H - 5))
        else:
            self.poly([(20, H - 75), (34, H - 75), (34, H - 5), (20, H - 5)], LW_S, track=False)
            self._T(27, H - 40, code, self._fit(code, 66, S50), rot=90)
            self.keepout.append((20, H - 75, 34, H - 5))

    def _zones(self, step_x=None, step_y=None):
        """Отметки зон ГОСТ Р 2.104 п. 5.4: по горизонтали цифры справа налево, по вертикали латинские буквы снизу
        вверх; шаг - сторона A4 (по умолчанию 297 по горизонтали, 210 по вертикали)."""
        sx = step_x or 297.0
        sy = step_y or 210.0
        W, H = self.W, self.H
        nx = max(1, int(round((W - 25) / sx)))
        ny = max(1, int(round((H - 10) / sy)))
        dx = (W - 25) / nx
        dy = (H - 10) / ny
        for i in range(1, nx):
            x = W - 5 - i * dx
            self.line((x, H - 5), (x, H - 2), LW_S, track=False)
        for i in range(nx):
            self._T(W - 5 - (i + 0.5) * dx, H - 2.6, str(i + 1), S25)
        for j in range(1, ny):
            y = 5 + j * dy
            self.line((W - 5, y), (W - 2, y), LW_S, track=False)
        for j in range(ny):
            self._T(W - 2.6, 5 + (j + 0.5) * dy, "ABCDEFGHJKLMNPQRSTUVWXYZ"[j], S25)

    @property
    def stamp_top(self):
        return self.y0 + self.hstamp

    # ------------------------------------------------------------------------------------------- ТТ, таблицы
    def tnotes(self, items, x=None, y=None, width=185, title=None, size=S25, step=5.0):
        """ТТ ГОСТ Р 2.316: пункты с переносом по ширине; по умолчанию - над основной надписью (x0, stamp_top+5).
        Заголовок «Технические требования» пишут ТОЛЬКО при наличии на листе «Технической характеристики» -
        тогда передать title="Технические требования"; по умолчанию без заголовка. Один пункт - без номера."""
        if x is None:
            x, width = self.x0 + 4, min(width, 180)
        y = self.stamp_top + 5 if y is None else y
        lines = []
        if len(items) == 1:
            lines = wrap_mm(items[0], width, size)
        else:
            for i, it in enumerate(items, 1):
                lines += wrap_mm(("%d " if _ttnum_style == "space" else "%d. ") % i + it, width, size, indent="    ")
        yy = y + step * (len(lines) - 1)
        if title:
            self.text(x + width / 2, yy + 7.5, title, size=S35)
        for s in lines:
            self.text(x, yy, s, ha="left", size=size)
            yy -= step
        return y + step * len(lines) + (10 if title else 0)

    def table(self, x, y, cols, rows, widths, h=7, size=S25, title=None, hh=None):
        with self.group("table"):
            return self._table(x, y, cols, rows, widths, h, size, title, hh)

    def _table(self, x, y, cols, rows, widths, h=7, size=S25, title=None, hh=None):
        """Таблица: левый верхний угол (x, y); hh - высота строки заголовка (по умолчанию h); title - над таблицей."""
        hh = hh or h
        n = len(rows)
        Wt = sum(widths)
        if title:
            self.text(x + Wt / 2, y + 4, title, size=S35)
        Ht = hh + n * h
        self.box(x, y - Ht, x + Wt, y, "таблица")
        self.rect(x, y - Ht, Wt, Ht, LW_MAIN, track=False)
        self.line((x, y - hh), (x + Wt, y - hh), LW_MAIN, track=False)
        for i in range(1, n):
            self.line((x, y - hh - i * h), (x + Wt, y - hh - i * h), LW_THIN, track=False)
        xx = x
        for wcol in widths[:-1]:
            xx += wcol
            self.line((xx, y), (xx, y - Ht), LW_MAIN, track=False)
        for r, row in enumerate([cols] + rows):
            xx = x
            yc = y - hh / 2 if r == 0 else y - hh - (r - 1) * h - h / 2
            for wcol, cell in zip(widths, row):
                s = str(cell)
                ls = s.split("\n")
                sz = min(size, min((wcol - 1.5) / max(tw(t, 1.0), 1e-6) for t in ls))
                if sz * 3.5 < 1.8:
                    self.notes.append("таблица: «%s» не помещается в графу %g мм даже шрифтом 1,8" % (s[:30], wcol))
                pitch = 1.6 * 3.5 * sz                    # шаг строк в ячейке: 1,6 высоты шрифта
                hc = hh if r == 0 else h
                if len(ls) * pitch > hc - 0.8:
                    self.notes.append("таблица: «%s» - %d строк не помещаются в ячейку высотой %g мм"
                                      % (s.replace("\n", " ")[:30], len(ls), hc))
                for k, t in enumerate(ls):
                    self.text(xx + wcol / 2, yc + (len(ls) - 1) * pitch / 2 - k * pitch, t, size=sz, track=False)
                xx += wcol
        return y - Ht

    # ------------------------------------------------------------------------------------------- проверка
    # группы, внутреннюю компоновку которых check() не проверяет «текст/собственные линии» (ячейки, знаки, УГО)
    _BOXY = {"fcf", "datum", "table", "rough", "ugo"}

    def check(self, min_text=1.8, clearance=0.4, gap_text=0.5, dim_contour=10.0, dim_dim=7.0):
        """Машинный нормоконтроль листа. Возвращает список проблем (пустой - замечаний нет):
          * текст/текст - надписи разных обозначений ближе gap_text мм;
          * текст/линия - надпись пересекает или касается (ближе clearance мм) любой линии, включая осевые,
            невидимые и штриховку (ГОСТ 2.307 п. 4.4, ГОСТ 2.306: штриховку у надписи прерывают);
          * текст/знак - надпись задевает стрелку, треугольник базы, точку;
          * объект - чужая линия или надпись заходит в рамку допуска, рамку базы, знак шероховатости, таблицу,
            корпус УГО; объекты накладываются друг на друга; стрелки/треугольники накладываются;
          * выноски пересекаются между собой, пересекают размерные линии, параллельны штриховке, пересекают
            больше одной линии контура - чужие изображения (ГОСТ Р 2.316);
          * размерные линии пересекают друг друга или чужие выносные; совпадают с контуром или осью;
            ближе dim_contour мм к параллельному контуру и dim_dim мм к параллельной размерной (ГОСТ 2.307 п. 4.1);
          * схемы: сливающиеся линии связи, ответвление без точки, лишняя точка, висящий конец линии связи;
          * шрифт мельче min_text, выход за рамку, залезание на основную надпись и графу 26;
          * проблемы, отмеченные при построении (не влезло в графу и т.п.)."""
        self.fig.canvas.draw()
        r = self.fig.canvas.get_renderer()
        inv = self.ax.transData.inverted()
        boxes = []
        for t, g in zip(self.texts, self.textm):
            if not t.get_text().strip():
                continue
            bb = t.get_window_extent(r)
            (x0, y0), (x1, y1) = inv.transform([[bb.x0, bb.y0], [bb.x1, bb.y1]])
            # габарит строки matplotlib включает поля 0,3 мм - вычитаем их, чтобы зазоры были честными
            boxes.append((min(x0, x1) + 0.3, min(y0, y1) + 0.3, max(x0, x1) - 0.3, max(y0, y1) - 0.3, t.get_text(), g))
        gk = self.gkind
        boxy = lambda g: gk.get(g, "geom") in self._BOXY            # noqa: E731
        bad = list(self.notes)

        def ov(a, b, e=0.0):
            return a[0] - e < b[2] and b[0] - e < a[2] and a[1] - e < b[3] and b[1] - e < a[3]

        # 1. текст/текст
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if a[5] == b[5] and a[5] != 0:
                    continue
                if ov(a, b, gap_text):
                    bad.append("текст/текст: «%s» и «%s»" % (a[4][:40], b[4][:40]))
        allsegs = list(zip(self.segs, self.segm)) + list(zip(self.tsegs, self.tsegm))
        # 2. текст/линия, текст/знак, текст/объект
        for (x0, y0, x1, y1, s, g) in boxes:
            e = clearance
            for (p, q), (sg, kd, w) in allsegs:
                if sg == g and g != 0 and boxy(g):
                    continue
                c = _seg_box(p, q, x0 - e - w / 2, y0 - e - w / 2, x1 + e + w / 2, y1 + e + w / 2)
                if c is not None:
                    bad.append("текст/линия: «%s» около (%.0f, %.0f)" % (s[:40], c[0], c[1]))
                    break
            for pts, sg in self.solids:
                if sg == g and g != 0 and boxy(g):
                    continue
                if _poly_box(pts, x0 - e, y0 - e, x1 + e, y1 + e):
                    bad.append("текст/стрелка (знак): «%s» около (%.0f, %.0f)" % (s[:40], pts[0][0], pts[0][1]))
                    break
            for (bx0, by0, bx1, by1, bg, nm) in self.boxes:
                if bg != g and ov((x0, y0, x1, y1), (bx0, by0, bx1, by1), -0.2):
                    bad.append("текст «%s» заходит на %s" % (s[:40], nm))
            for (kx0, ky0, kx1, ky1) in self.keepout:
                if x0 < kx1 and kx0 < x1 and y0 < ky1 and ky0 < y1:
                    bad.append("текст на основной надписи/графе 26: «%s»" % s[:40])
            if x0 < 20 or x1 > self.W - 5 or y0 < 5 or y1 > self.H - 5:
                bad.append("текст за рамкой: «%s»" % s[:40])
        # 3. объекты: чужие линии внутрь, наложение объектов
        for (bx0, by0, bx1, by1, bg, nm) in self.boxes:
            for (p, q), (sg, kd, w) in allsegs:
                if sg == bg or kd == "hatch":
                    continue
                c = _seg_box(p, q, bx0 + 0.3, by0 + 0.3, bx1 - 0.3, by1 - 0.3)
                if c is not None:
                    bad.append("линия заходит на %s около (%.0f, %.0f)" % (nm, c[0], c[1]))
                    break
        for i in range(len(self.boxes)):
            for j in range(i + 1, len(self.boxes)):
                a, b = self.boxes[i], self.boxes[j]
                if a[4] != b[4] and ov(a, b, -0.3):
                    bad.append("наложение: %s и %s" % (a[5], b[5]))
        for i in range(len(self.solids)):
            for j in range(i + 1, len(self.solids)):
                (pa, ga), (pb, gb) = self.solids[i], self.solids[j]
                if ga != gb and _poly_poly(pa, pb):
                    bad.append("наложение стрелок/знаков около (%.0f, %.0f)" % pa[0])
        # 4. выноски и размерные линии
        S = [(p, q, sg, kd, w) for (p, q), (sg, kd, w) in allsegs]
        lead = [x for x in S if x[3] == "leader"]
        dl = [x for x in S if x[3] == "dimline"]
        for a in (s for s in S if s[3] == "cut"):
            for b in dl:
                pt = _cross(a[0], a[1], b[0], b[1])
                if pt and a[2] != b[2]:
                    bad.append("секущая пересекает размерную линию около (%.1f, %.1f)" % pt)
        ext = [x for x in S if x[3] == "ext"]
        hat = [x for x in S if x[3] == "hatch"]
        for i in range(len(lead)):
            for j in range(i + 1, len(lead)):
                a, b = lead[i], lead[j]
                if a[2] != b[2] and _cross(a[0], a[1], b[0], b[1]):
                    bad.append("выноски пересекаются около (%.0f, %.0f)" % _cross(a[0], a[1], b[0], b[1]))
            a = lead[i]
            for b in dl:
                if a[2] != b[2] and _cross(a[0], a[1], b[0], b[1]):
                    bad.append("выноска пересекает размерную линию около (%.0f, %.0f)" % _cross(a[0], a[1], b[0], b[1]))
            da = np.subtract(a[1], a[0])
            for b in hat:
                if _cross(a[0], a[1], b[0], b[1]):
                    db = np.subtract(b[1], b[0])
                    cs = abs(da[0] * db[1] - da[1] * db[0]) / (np.linalg.norm(da) * np.linalg.norm(db) + 1e-12)
                    if cs < math.sin(math.radians(10)):
                        bad.append("выноска параллельна штриховке около (%.0f, %.0f)" % _cross(a[0], a[1], b[0], b[1]))
                        break
        thick = [x for x in S if x[3] == "geom" and x[4] >= 0.4]
        for a in lead:
            n_ = sum(1 for b in thick if b[2] != a[2] and _cross(a[0], a[1], b[0], b[1]))
            if n_ > 1:
                bad.append("выноска пересекает %d линий контура около (%.0f, %.0f) - по возможности не пересекать "
                           "изображения других частей (ГОСТ Р 2.316)" % (n_, a[0][0], a[0][1]))
        for i in range(len(dl)):
            a = dl[i]
            for b in dl[i + 1:]:
                if a[2] != b[2] and _cross(a[0], a[1], b[0], b[1]):
                    bad.append("размерные линии пересекаются около (%.0f, %.0f)" % _cross(a[0], a[1], b[0], b[1]))
            own_ext = [e for e in ext if e[2] == a[2]]
            for b in ext:
                if a[2] != b[2] and _cross(a[0], a[1], b[0], b[1]) and not any(
                        _hv(e[0], e[1]) is not None and _hv(e[0], e[1]) == _hv(b[0], b[1]) and
                        _par(e[0], e[1], b[0], b[1], _hv(b[0], b[1]))[0] < 0.05 for e in own_ext):
                    # выносная, совпадающая с собственной (общая база координатных размеров), - не ошибка
                    bad.append("размерная линия пересекает чужую выносную около (%.0f, %.0f)"
                               % _cross(a[0], a[1], b[0], b[1]))
        contour = [x for x in S if x[3] in ("geom", "axis") and x[2] != -1]
        for a in dl:
            ax_ = _hv(a[0], a[1])
            if ax_ is None:
                continue
            for b in contour + dl:
                if b[2] == a[2] or _hv(b[0], b[1]) != ax_:
                    continue
                d, ol = _par(a[0], a[1], b[0], b[1], ax_)
                if ol < 1.0:
                    continue
                if d < 0.1:
                    bad.append("размерная линия совпадает с %s около (%.0f, %.0f)"
                               % ("осевой" if b[3] == "axis" else ("размерной" if b[3] == "dimline" else "контуром"),
                                  a[0][0], a[0][1]))
                elif b[3] == "geom" and b[4] >= 0.4 and d < dim_contour - 0.05:
                    bad.append("размерная линия в %.1f мм от контура (нужно >= %g, ГОСТ 2.307) около (%.0f, %.0f)"
                               % (d, dim_contour, a[0][0], a[0][1]))
                elif b[3] == "dimline" and d < dim_dim - 0.05:
                    bad.append("параллельные размерные линии в %.1f мм (нужно >= %g, ГОСТ 2.307) около (%.0f, %.0f)"
                               % (d, dim_dim, a[0][0], a[0][1]))
        # 5. схемы
        bad += self._check_wires(S)
        for t in self.alltexts:
            hmm = t.get_fontsize() / PT * CAP
            if t.get_text().strip() and hmm < min_text - 0.05:
                bad.append("шрифт %.1f мм < %.1f: «%s»" % (hmm, min_text, t.get_text()[:30]))
        for p, q in self.segs:
            for (kx0, ky0, kx1, ky1) in self.keepout:
                # весь отрезок, а не только концы: выноска может пройти через графу 26 обоими концами снаружи
                c = _seg_box(p, q, kx0 + 0.5, ky0 + 0.5, kx1 - 0.5, ky1 - 0.5)
                if c is not None:
                    bad.append("линия на основной надписи/графе 26 около (%.0f, %.0f)" % c)
                    break
            for pt in (p, q):
                if not (19.5 <= pt[0] <= self.W - 4.5 and 4.5 <= pt[1] <= self.H - 4.5):
                    bad.append("линия за рамкой около (%.0f, %.0f)" % pt)
        return sorted(set(bad))

    def _check_wires(self, S):
        """Линии связи (род 'wire'): сливание, ответвления и точки соединения (ГОСТ 2.702), висящие концы."""
        W_ = [x for x in S if x[3] == "wire"]
        if not W_:
            return []
        bad = []
        eps = 0.05
        for i in range(len(W_)):
            for b in W_[i + 1:]:
                a = W_[i]
                ax_ = _hv(a[0], a[1])
                if ax_ is not None and ax_ == _hv(b[0], b[1]):
                    d, ol = _par(a[0], a[1], b[0], b[1], ax_)
                    if d < eps and ol > 0.3:
                        bad.append("линии связи сливаются около (%.0f, %.0f)" % (a[0][0], a[0][1]))
        others = [x for x in S if x[3] != "wire" and x[3] not in ("hatch", "axis", "hidden")]
        jn = [np.array(j) for j in self.junctions]
        pts = {}
        for a in W_:
            for pt in (a[0], a[1]):
                pts[(round(pt[0], 2), round(pt[1], 2))] = pt
        for key, pt in pts.items():
            P = np.array(pt)
            ends = sum(1 for a in W_ for e in (a[0], a[1]) if np.hypot(*(np.array(e) - P)) < eps)
            thru = sum(1 for a in W_ if _on_seg(P, a[0], a[1], eps) and
                       min(np.hypot(*(np.array(a[0]) - P)), np.hypot(*(np.array(a[1]) - P))) >= eps)
            pins = sum(1 for b in others for e in (b[0], b[1]) if np.hypot(*(np.array(e) - P)) < eps)
            deg = ends + 2 * thru + pins
            has_j = any(np.hypot(*(j - P)) < 0.3 for j in jn)
            if deg >= 3 and not has_j:
                bad.append("ответвление линии связи без точки около (%.0f, %.0f)" % tuple(pt))
            if deg == 1:
                on_box = any((abs(P[0] - bx0) < eps or abs(P[0] - bx1) < eps) and by0 - eps <= P[1] <= by1 + eps or
                             (abs(P[1] - by0) < eps or abs(P[1] - by1) < eps) and bx0 - eps <= P[0] <= bx1 + eps
                             for (bx0, by0, bx1, by1, _, _) in self.boxes)
                touch = on_box or any(_on_seg(P, b[0], b[1], eps) for b in others) or any(
                    abs(t[0] - P[0]) < 3.5 and abs(t[1] - P[1]) < 3.5 for t in self._text_anchors())
                if not touch:
                    bad.append("висящий конец линии связи около (%.0f, %.0f)" % tuple(pt))
        for j in jn:
            ends = sum(1 for a in W_ for e in (a[0], a[1]) if np.hypot(*(np.array(e) - j)) < 0.3)
            thru = sum(1 for a in W_ if _on_seg(j, a[0], a[1], 0.3) and
                       min(np.hypot(*(np.array(a[0]) - j)), np.hypot(*(np.array(a[1]) - j))) >= 0.3)
            pins = sum(1 for b in others for e in (b[0], b[1]) if np.hypot(*(np.array(e) - j)) < 0.3)
            if ends + 2 * thru + pins < 3:
                bad.append("лишняя точка соединения (нет ответвления) около (%.0f, %.0f)" % tuple(j))
        return bad

    def _text_anchors(self):
        return [t.get_position() for t in self.alltexts]

    # ------------------------------------------------------------------------------------------- вывод
    def to_dxf(self, path):
        """DXF листа (мм, R2010): слои ESKD_THICK / ESKD_THIN / ESKD_TEXT / ESKD_FILL, типы линий ГОСТ 2.303,
        окружности и дуги - настоящие CIRCLE/ARC, тексты - TEXT со стилем ESKD (шрифт ГОСТ, если найден)."""
        import ezdxf
        doc = ezdxf.new("R2010")
        doc.header["$INSUNITS"] = 4
        doc.header["$MEASUREMENT"] = 1
        doc.header["$LTSCALE"] = 1.0
        doc.header["$LWDISPLAY"] = 1
        pats = {"ESKD_HIDDEN": [5.5, 4.0, -1.5], "ESKD_CENTER": [19.0, 12.0, -3.0, 1.0, -3.0],
                "ESKD_CENTER2": [13.0, 6.0, -3.0, 1.0, -3.0], "ESKD_CENTER3": [12.0, 5.0, -3.0, 1.0, -3.0],
                "ESKD_PHANTOM": [27.0, 12.0, -4.0, 1.0, -4.0, 1.0, -4.0]}
        for n, p in pats.items():
            doc.linetypes.add(n, pattern=p, description=n)
        doc.layers.add("ESKD_THICK", color=7, lineweight=50)
        doc.layers.add("ESKD_THIN", color=8, lineweight=25)
        doc.layers.add("ESKD_CUT", color=7, lineweight=round(100 * LW_CUT))
        doc.layers.add("ESKD_TEXT", color=3, lineweight=25)
        doc.layers.add("ESKD_FILL", color=7)
        fontfile = os.path.basename(FONT_FILE) if FONT_FILE else "isocpeur.ttf"
        doc.styles.add("ESKD", font=fontfile)
        msp = doc.modelspace()

        def layer(w):
            return "ESKD_CUT" if w >= LW_CUT else ("ESKD_THICK" if w >= 0.4 else "ESKD_THIN")

        def lt(ls):
            return _LS_NAME.get(ls, "CONTINUOUS") if not isinstance(ls, str) else "CONTINUOUS"

        for it in self.rec:
            k = it[0]
            if k == "L":
                _, p, q, w, ls = it
                msp.add_line(p, q, dxfattribs={"layer": layer(w), "linetype": lt(ls)})
            elif k == "C":
                _, c, r, w, ls = it
                msp.add_circle(c, r, dxfattribs={"layer": layer(w), "linetype": lt(ls)})
            elif k == "A":
                _, c, r, a0, a1, w, ls = it
                msp.add_arc(c, r, a0, a1, dxfattribs={"layer": layer(w), "linetype": lt(ls)})
            elif k == "D":
                _, c, r = it
                h = msp.add_hatch(color=7, dxfattribs={"layer": "ESKD_FILL"})
                h.paths.add_edge_path().add_arc(c, r, 0, 360)
            elif k == "F":
                h = msp.add_hatch(color=7, dxfattribs={"layer": "ESKD_FILL"})
                h.paths.add_polyline_path(it[1], is_closed=True)
            elif k == "T":
                _, x, y, s, hmm, rot, ha, va = it
                al = {("left", "bottom"): "BOTTOM_LEFT", ("center", "bottom"): "BOTTOM_CENTER",
                      ("right", "bottom"): "BOTTOM_RIGHT", ("left", "center"): "MIDDLE_LEFT",
                      ("center", "center"): "MIDDLE_CENTER", ("right", "center"): "MIDDLE_RIGHT",
                      ("left", "top"): "TOP_LEFT", ("center", "top"): "TOP_CENTER", ("right", "top"): "TOP_RIGHT"}
                t = msp.add_text(s, dxfattribs={"layer": "ESKD_TEXT", "height": hmm, "rotation": rot, "style": "ESKD"})
                t.set_placement((x, y), align=getattr(ezdxf.enums.TextEntityAlignment,
                                                      al.get((ha, "center" if va == "baseline" else va),
                                                             "MIDDLE_CENTER")))
        doc.saveas(str(path))

    def save(self, pdf=None, png=None, dpi=110, svg=None):
        """pdf - объект PdfPages (многолистовой документ) или путь .pdf; png/svg - пути."""
        if pdf is not None:
            if isinstance(pdf, (str, os.PathLike)):
                self.fig.savefig(pdf)
            else:
                pdf.savefig(self.fig)
        if png:
            self.fig.savefig(png, dpi=dpi)
        if svg:
            self.fig.savefig(svg)
        plt.close(self.fig)


def _seg_box(p, q, x0, y0, x1, y1):
    """Точное пересечение отрезка pq с прямоугольником (Лян - Барски); середина общей части или None.
    Прежняя проверка по 9 точкам пропускала длинные линии (осевые, контур), проходящие через надпись."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if abs(pp) < 1e-12:
            if qq <= 0:
                return None
            continue
        r = qq / pp
        if pp < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 >= t1:
            return None
    tm = (t0 + t1) / 2
    return p[0] + dx * tm, p[1] + dy * tm


def _poly_box(pts, x0, y0, x1, y1):
    """Пересекается ли выпуклый многоугольник (стрелка, треугольник) с прямоугольником."""
    if any(x0 < x < x1 and y0 < y < y1 for x, y in pts):
        return True
    for p, q in zip(pts, pts[1:] + pts[:1]):
        if _seg_box(p, q, x0, y0, x1, y1) is not None:
            return True
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return _in_poly((cx, cy), pts)


def _in_poly(pt, pts):
    x, y = pt
    ins = False
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        if (ay > y) != (by > y) and x < ax + (bx - ax) * (y - ay) / (by - ay):
            ins = not ins
    return ins


def _poly_poly(a, b, shrink=0.15):
    """Пересечение двух зачернённых фигур (касание вершиной допускается)."""
    def sh_(P):
        c = np.mean(P, axis=0)
        return [tuple(c + (np.array(p) - c) * (1 - shrink)) for p in P]
    a, b = sh_(a), sh_(b)
    if any(_in_poly(p, b) for p in a) or any(_in_poly(p, a) for p in b):
        return True
    return any(_cross(p, q, r, s) for p, q in zip(a, a[1:] + a[:1]) for r, s in zip(b, b[1:] + b[:1]))


def _cross(p, q, r, s, eps=1e-6):
    """Точка собственного пересечения отрезков pq и rs (касание концами не считается) или None."""
    p, q, r, s = (np.array(v, float) for v in (p, q, r, s))
    d1, d2 = q - p, s - r
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-12:
        return None
    t = ((r[0] - p[0]) * d2[1] - (r[1] - p[1]) * d2[0]) / den
    u = ((r[0] - p[0]) * d1[1] - (r[1] - p[1]) * d1[0]) / den
    L1, L2 = np.linalg.norm(d1), np.linalg.norm(d2)
    e1, e2 = 0.05 / max(L1, 1e-9), 0.05 / max(L2, 1e-9)
    if e1 < t < 1 - e1 and e2 < u < 1 - e2:
        x = p + d1 * t
        return (float(x[0]), float(x[1]))
    return None


def _hv(p, q):
    """'h' / 'v' для горизонтального / вертикального отрезка, иначе None."""
    if abs(p[1] - q[1]) < 1e-6 and abs(p[0] - q[0]) > 1e-6:
        return "h"
    if abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) > 1e-6:
        return "v"
    return None


def _par(p, q, r, s, ax_):
    """Для параллельных отрезков одной ориентации: (расстояние между ними, длина перекрытия проекций)."""
    i, j = (0, 1) if ax_ == "h" else (1, 0)
    a0, a1 = sorted((p[i], q[i]))
    b0, b1 = sorted((r[i], s[i]))
    return abs(p[j] - r[j]), min(a1, b1) - max(a0, b0)


def _on_seg(P, a, b, eps):
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    L = np.linalg.norm(d)
    if L < 1e-9:
        return np.hypot(*(P - a)) < eps
    t = np.dot(P - a, d) / L ** 2
    if t < -eps / L or t > 1 + eps / L:
        return False
    return np.linalg.norm(P - (a + d * t)) < eps


def _grouped(kind):
    """Функция-обозначение рисуется одной группой check() (см. Sheet.group)."""
    def deco(f):
        @functools.wraps(f)
        def w(sh, *a, **k):
            with sh.group(kind):
                return f(sh, *a, **k)
        return w
    return deco


_ttnum_style = "dot"          # «1.» как в существующих листах; "space" - «1 » (нумерация пунктов ТТ по ГОСТ Р 2.105)


# ============================================================================================= знаки ЕСКД
HOLE_SIGNS = ("plus", "x", "tri", "square", "diamond", "hex", "dot", "ring")


def hole_sign(sh, c, kind="plus", s=2.5, lw=None):
    """Условный знак отверстия (ГОСТ 2.307 п. 2.29, ГОСТ 2.417): одинаковые по диаметру и назначению отверстия
    одним знаком, расшифровка - в таблице отверстий. s - габарит знака на листе, мм (2...3).
    kind: plus (окружность с крестом), x (окружность с косым крестом), tri, square, diamond, hex,
    dot (зачернённый кружок - мелкие переходные), ring (окружность)."""
    lw = LW_THIN if lw is None else lw
    x, y = c
    r = s / 2
    if kind in ("plus", "x", "ring"):
        sh.circle(c, r, lw, track=False)
        if kind == "plus":
            sh.line((x - r, y), (x + r, y), lw, track=False)
            sh.line((x, y - r), (x, y + r), lw, track=False)
        elif kind == "x":
            d = r * 0.7071
            sh.line((x - d, y - d), (x + d, y + d), lw, track=False)
            sh.line((x - d, y + d), (x + d, y - d), lw, track=False)
    elif kind == "dot":
        sh.dot(c, r)
    else:
        n, a0 = {"tri": (3, 90), "square": (4, 45), "diamond": (4, 0), "hex": (6, 0)}[kind]
        rr = r * (1.15 if kind == "tri" else 1.0)
        pts = [(x + rr * math.cos(math.radians(a0 + 360 * i / n)), y + rr * math.sin(math.radians(a0 + 360 * i / n)))
               for i in range(n)]
        sh.poly(pts, lw, track=False)


@_grouped("rough")
def rough(sh, pos, s, tip=None, removal=True, k=1.0, size=S35):
    """Шероховатость ГОСТ 2.309-73 (изм. 3): вершина знака в pos; ЗНАЧЕНИЕ ПАРАМЕТРА - ПОД ПОЛКОЙ знака (черт. 1),
    над полкой - только способ обработки; tip - точка поверхности (выноска со стрелкой); removal=False - знак без
    перекладины (вид обработки не устанавливается); k - масштаб знака (1,5 для знака в правом верхнем углу).
    С tip pos - точка присоединения выноски к полке; полка уходит от поверхности (влево, если tip правее pos).
    Высота h знака = высоте цифр размерных чисел, H = (1,5...5)h. Возвращает правый край полки."""
    x, y = pos
    h = 3.5 * k
    t = math.tan(math.radians(30))
    if tip is not None:
        # выноска подходит к ТОМУ концу полки, который ближе к поверхности: линия выноски не должна пересекать
        # ни знак, ни надпись; знак и значение - на остальной части полки
        w0 = tw(s, size) + 2
        Ls = h * t + 2 * h * t + w0 + 1
        sh._kind = "leader"
        sh.line(tip, pos, LW_THIN)
        sh.arrow(tuple(tip), np.array(tip) - np.array(pos), L=2.5, Wd=0.8)
        sh._kind = "shelf"
        if tip[0] > x:
            sh.line((x - Ls, y), pos, LW_THIN)
            x = x - Ls + h * t + 1
        else:
            sh.line(pos, (x + Ls, y), LW_THIN)
            x = x + h * t + 1
    sh._kind = "mark"
    sh.line((x, y), (x - h * t, y + h), LW_THIN)
    sh.line((x, y), (x + 2 * h * t, y + 2 * h), LW_THIN)
    if removal:
        sh.line((x - h * t, y + h), (x + h * t, y + h), LW_THIN)
    x1 = x + 2 * h * t
    w = tw(s, size) + 2
    sh.line((x1, y + 2 * h), (x1 + w, y + 2 * h), LW_THIN)
    sh.text(x1 + w / 2 + 0.5, y + 2 * h - 0.7, s, va="top", size=size)
    sh.box(x - h * t, y, x1 + w, y + 2 * h, "знак шероховатости «%s»" % s)
    return x1 + w


@_grouped("rough")
def gen_rough(sh, s="Ra 3,2"):
    """Шероховатость остальных поверхностей в правом верхнем углу (ГОСТ 2.309 п. 2.7, черт. 12-13): «√Ra 3,2 (√)»,
    основной знак в 1,5 раза крупнее, значение под полкой, знак в скобках - обычного размера, без своей полки;
    полка основного знака продолжается над скобками до конца записи (замечание рецензента 13.11.2026);
    5-10 мм от верхней и правой линий рамки."""
    k = 1.5
    h = 3.5 * k
    t = math.tan(math.radians(30))
    wv = tw(s, S50) + 2
    total = 2 * h * t + wv + 3 + 12
    x = sh.W - 5 - 11 - total + h * t
    y = sh.H - 5 - 8 - 2 * h
    xe = rough(sh, (x, y), s, k=k, size=S50)
    yc = y + h * 0.9
    sh.text(xe + 3.5, yc, "(", size=S50, track=False)
    xs, ys = xe + 7.5, yc - 1.8
    sh.line((xs, ys), (xs - 3.5 * t, ys + 3.5), LW_THIN, track=False)
    sh.line((xs, ys), (xs + 7.0 * t, ys + 5.5), LW_THIN, track=False)
    sh.text(xs + 6.0, yc, ")", size=S50, track=False)
    sh.line((xe, y + 2 * h), (xs + 7.5, y + 2 * h), LW_THIN, track=False)
    sh.box(xe + 0.3, y, xs + 7.5, y + 2 * h, "знак (√) в углу")          # основной знак объявлен в rough()


@_grouped("rough")
def gen_rough_none(sh):
    """Все поверхности не обрабатываются по этому чертежу (литьё, прокат, печать): знак без удаления материала
    (с окружностью) в правом верхнем углу без параметра и без скобок (ГОСТ 2.309 п. 2.7, черт. 11), знак x1,5."""
    k = 1.5
    h = 3.5 * k
    t = math.tan(math.radians(30))
    x = sh.W - 5 - 12 - 3 * h * t
    y = sh.H - 5 - 8 - 2 * h
    sh.line((x, y), (x - h * t, y + h), LW_THIN, track=False)
    sh.line((x, y), (x + 2 * h * t, y + 2 * h), LW_THIN, track=False)
    r = h / 3
    sh.circle((x, y + 2 * r), r, LW_THIN, track=False)
    sh.box(x - h * t, y, x + 2 * h * t, y + 2 * h, "знак шероховатости в углу")


def _sym(sh, kind, cx, cy):
    L = lambda p, q: sh.line(p, q, LW_THIN, track=False)          # noqa: E731
    if kind == "flat":                                              # плоскостность
        pts = [(cx - 2.2, cy - 1.1), (cx + 1.1, cy - 1.1), (cx + 2.2, cy + 1.1), (cx - 1.1, cy + 1.1)]
        for p, q in zip(pts, pts[1:] + pts[:1]):
            L(p, q)
    elif kind == "straight":                                        # прямолинейность
        L((cx - 2.3, cy), (cx + 2.3, cy))
    elif kind == "par":                                             # параллельность
        L((cx - 2.0, cy - 1.7), (cx - 0.4, cy + 1.7))
        L((cx + 0.4, cy - 1.7), (cx + 2.0, cy + 1.7))
    elif kind == "perp":                                            # перпендикулярность
        L((cx - 2.2, cy - 1.6), (cx + 2.2, cy - 1.6))
        L((cx, cy - 1.6), (cx, cy + 2.0))
    elif kind == "incl":                                            # наклон
        L((cx - 2.2, cy - 1.6), (cx + 2.2, cy - 1.6))
        L((cx - 2.2, cy - 1.6), (cx + 1.8, cy + 1.8))
    elif kind == "pos":                                             # позиционный
        sh.circle((cx, cy), 1.3, LW_THIN, track=False)
        L((cx - 2.3, cy), (cx + 2.3, cy))
        L((cx, cy - 2.3), (cx, cy + 2.3))
    elif kind == "round":                                           # круглость
        sh.circle((cx, cy), 1.7, LW_THIN, track=False)
    elif kind == "cyl":                                             # цилиндричность
        sh.circle((cx, cy), 1.4, LW_THIN, track=False)
        L((cx - 1.0, cy - 2.0), (cx + 0.2, cy + 2.0))
        L((cx - 0.2, cy - 2.0), (cx + 1.0, cy + 2.0))
    elif kind == "conc":                                            # соосность / концентричность
        sh.circle((cx, cy), 1.0, LW_THIN, track=False)
        sh.circle((cx, cy), 2.0, LW_THIN, track=False)
    elif kind == "sym":                                             # симметричность
        for dy in (-1.2, 0, 1.2):
            L((cx - (1.4 if dy else 2.2), cy + dy), (cx + (1.4 if dy else 2.2), cy + dy))
    elif kind == "runout":                                          # биение (радиальное/торцовое)
        L((cx - 1.6, cy - 1.8), (cx + 1.6, cy + 1.8))
        sh.arrow((cx + 1.6, cy + 1.8), (1.6, 1.8), L=1.4, Wd=0.9)
    elif kind == "truns":                                           # полное биение
        L((cx - 2.2, cy - 1.8), (cx + 0.6, cy + 1.8))
        L((cx - 0.6, cy - 1.8), (cx + 2.2, cy + 1.8))
        L((cx - 2.2, cy - 1.8), (cx - 0.6, cy - 1.8))
        sh.arrow((cx + 0.6, cy + 1.8), (2.8, 3.6), L=1.3, Wd=0.9)
        sh.arrow((cx + 2.2, cy + 1.8), (2.8, 3.6), L=1.3, Wd=0.9)
    elif kind == "profile":                                         # форма заданного профиля
        sh.arc((cx, cy - 1.2), 2.2, 0, 180, LW_THIN)
    elif kind == "surface":                                         # форма заданной поверхности
        sh.arc((cx, cy - 1.2), 2.2, 0, 180, LW_THIN)
        L((cx - 2.2, cy - 1.2), (cx + 2.2, cy - 1.2))


_FCF_SYMS = ("flat", "straight", "par", "perp", "incl", "pos", "round", "cyl", "conc", "sym", "runout", "truns",
             "profile", "surface")


@_grouped("fcf")
def fcf(sh, x, y, cells, tip=None, side="left"):
    """Рамка допуска ГОСТ Р 2.308-2023: левый нижний угол (x, y). cells: знак ('flat', 'straight', 'par', 'perp', 'incl',
    'pos', 'round', 'cyl', 'conc', 'sym', 'runout', 'truns', 'profile', 'surface') или текст ('0,002', '⌀0,02(M)' -
    с обведённой M - требование максимума материала, буквы баз 'А', 'А-Б'). tip - точка выноски; side - откуда выноска.
    Высота рамки = 2 высоты цифр размерных чисел (7 мм при 3,5) - здесь 6 мм, как в прежних листах."""
    h = 6.0
    xx = x
    for c in cells:
        if c in _FCF_SYMS:
            w = 7.0
            _sym(sh, c, xx + w / 2, y + h / 2)
        else:
            m = c.endswith("(M)") or c.endswith("(L)") or c.endswith("(P)")
            s = c[:-3] if m else c
            w = tw(s, S25) + 3 + (4 if m else 0)
            sh.text(xx + (w - (4 if m else 0)) / 2, y + h / 2, s, size=S25)
            if m:
                cx = xx + w - 3.2
                sh.circle((cx, y + h / 2), 1.5, LW_THIN, track=False)
                sh.text(cx, y + h / 2, c[-2], size=0.5, track=False)
        sh.poly([(xx, y), (xx + w, y), (xx + w, y + h), (xx, y + h)], LW_THIN, track=False)
        xx += w
    sh.box(x, y, xx, y + h, "рамка допуска")
    if tip is not None:
        p0 = {"left": (x, y + h / 2), "right": (xx, y + h / 2), "bottom": (x + 3.5, y), "top": (x + 3.5, y + h)}[side]
        sh._kind = "leader"
        sh.line(p0, tip, LW_THIN)
        sh.arrow(tuple(tip), np.array(tip) - np.array(p0), L=2.5, Wd=0.8)
    return xx - x


@_grouped("datum")
def datum(sh, base, d, letter, dist=7.0):
    """База ГОСТ Р 2.308-2023: зачернённый треугольник основанием на линии (base); d - направление к рамке с буквой.
    Для оси/плоскости симметрии (производный элемент) - ставить на продолжении размерной линии."""
    d = np.array(d, float) / np.linalg.norm(d)
    n = np.array([-d[1], d[0]])
    b = np.array(base, float)
    apex = b + d * 2.6
    tri = [tuple(b + n * 1.8), tuple(b - n * 1.8), tuple(apex)]
    sh.ax.add_patch(Polygon(tri, closed=True, fc="k", ec="k", lw=0))
    sh.rec.append(("F", tri))
    sh.solid(tri)
    c = b + d * dist
    sh._kind = "leader"
    sh.line(tuple(apex), tuple(c - d * 3), LW_THIN)
    sh.box(c[0] - 3, c[1] - 3, c[0] + 3, c[1] + 3, "рамка базы %s" % letter)
    sh.poly([(c[0] - 3, c[1] - 3), (c[0] + 3, c[1] - 3), (c[0] + 3, c[1] + 3), (c[0] - 3, c[1] + 3)], LW_THIN,
            track=False)
    sh.text(c[0], c[1], letter, size=S35)


@_grouped("cut")
def cutmark(sh, p, d, letter, arrow_dir, inner=False):
    """Положение секущей плоскости ГОСТ 2.305: штрих разомкнутой линии 8 мм, стрелка взгляда в 2 мм от ВНЕШНЕГО конца
    штриха, буква у стрелки снаружи. p - ВНЕШНИЙ конец штриха, d - направление от него к изображению.
    inner=True - если p задан внутренним концом, а d направлен наружу."""
    p, d = np.array(p, float), np.array(d, float)
    if inner:
        p, d = p + d * 8, -d
    sh._kind = "cut"
    sh.line(tuple(p), tuple(p + d * 8), LW_CUT)
    a = np.array(arrow_dir, float)
    q = p + d * 2.0
    sh.line(tuple(q - a * 9), tuple(q), LW_THIN)
    sh.arrow(tuple(q), a, L=3.5, Wd=1.3)
    off = 14.5 if abs(a[1]) > abs(a[0]) else 12.5
    sh.text(*(q - a * off), letter, size=S50)


@_grouped("rough")
def rough_on_ext(sh, x, ytop, ya, s, size=S35):
    """Шероховатость на выносной линии вертикальной поверхности x (ГОСТ 2.309 п. 2.1, черт. 7, 14): выносная линия от
    ytop вниз до знака, вершина знака в (x, ya), знак слева, повёрнут на 90°, значение под полкой."""
    h = 3.5
    t = math.tan(math.radians(30))
    w = tw(s, size) + 2
    sh._kind = "ext"
    sh.line((x, ytop), (x, ya - 2), LW_THIN)
    sh._kind = "mark"
    sh.box(x - 2 * h, ya - h * t, x, ya + 2 * h * t + w, "знак шероховатости «%s»" % s)
    sh.line((x, ya), (x - h, ya - h * t), LW_THIN)
    sh.line((x, ya), (x - 2 * h, ya + 2 * h * t), LW_THIN)
    sh.line((x - h, ya - h * t), (x - h, ya + h * t), LW_THIN)
    sh.line((x - 2 * h, ya + 2 * h * t), (x - 2 * h, ya + 2 * h * t + w), LW_THIN)
    sh.text(x - 2 * h + 0.7, ya + 2 * h * t + w / 2 + 0.5, s, ha="left", va="center", rot=90, size=size)


@_grouped("dim")
def chamfer_dim(sh, xl, yb, c, s1, count="4 фаски", drop=8.0, shelf=26.0):
    """Размер фаски 45° (ГОСТ 2.307 п. 7.6): катет c (мм листа) у левого нижнего угла (xl, yb) между выносными
    линиями, стрелки снаружи, надпись «c×45°» на полке выноски, под полкой - количество."""
    yd = yb - drop
    sh._kind = "ext"
    sh.line((xl, yb + c), (xl, yd - 1.5), LW_THIN)
    sh.line((xl + c, yb), (xl + c, yd - 1.5), LW_THIN)
    sh._kind = "dimline"
    sh.line((xl - 6, yd), (xl + c + 6, yd), LW_THIN)
    sh.arrow((xl, yd), (1, 0))
    sh.arrow((xl + c, yd), (-1, 0))
    pos = (xl + c + 4, yb - shelf)
    sh.leader((xl + c / 2, yd), pos, s1, arrow=False)
    if count:
        wsh = tw(s1, S35) + 2
        sh.text(pos[0] + wsh / 2, pos[1] - 0.8, count, va="top")


@_grouped("label")
def view_label(sh, x, y, s, scale=None, rotated=False):
    """Обозначение изображения: «А–А», «Б», «А (5:1)»; rotated=True - добавить знак «повёрнуто» (ГОСТ 2.305)."""
    t = s + ("" if scale is None else " (%s)" % scale)
    sh.text(x, y, t, size=S50)
    if rotated:
        w = tw(t, S50) / 2 + 3
        sh.arc((x + w + 2.5, y), 2.5, 30, 330, LW_THIN)
        sh.arrow((x + w + 2.5 + 2.5 * math.cos(math.radians(30)), y + 2.5 * math.sin(math.radians(30))), (-0.5, 1),
                 L=1.5, Wd=1.0)


@_grouped("label")
def view_arrow(sh, tip, d, letter, L=10.0):
    """Стрелка направления взгляда для вида (ГОСТ 2.305): стрелка длиной L к изображению, буква у хвоста."""
    d = np.array(d, float) / np.linalg.norm(d)
    tip = np.array(tip, float)
    tail = tip - d * L
    sh.line(tuple(tail), tuple(tip), LW_THIN)
    sh.arrow(tuple(tip), d, L=3.5, Wd=1.3)
    n = np.array([-d[1], d[0]])
    sh.text(*(tail + n * 4 + d * 2), letter, size=S50)


@_grouped("label")
def detail_circle(sh, c, r, letter, pos, ang=None):
    """Выносной элемент ГОСТ 2.305: тонкая окружность на месте, выноска от окружности (в сторону pos или под углом
    ang, град) и полка с буквой; полка уходит от окружности."""
    sh.circle(c, r, LW_THIN, track=False)
    sh._kind = "leader"
    a = math.atan2(pos[1] - c[1], pos[0] - c[0]) if ang is None else math.radians(ang)
    sh.line((c[0] + r * math.cos(a), c[1] + r * math.sin(a)), pos, LW_THIN)
    sg = 1 if pos[0] >= c[0] else -1
    sh._kind = "shelf"
    sh.line(pos, (pos[0] + 6 * sg, pos[1]), LW_THIN)
    sh.text(pos[0] + 3 * sg, pos[1] + 0.8, letter, va="bottom", size=S50)


class V:
    """Вид: модельные мм -> мм листа: p = (ox + k·x, oy + k·y). k - масштаб (проверять scale_str(k))."""

    def __init__(self, sh, ox, oy, k):
        self.sh, self.ox, self.oy, self.k = sh, ox, oy, k

    def p(self, x, y):
        return (self.ox + self.k * x, self.oy + self.k * y)

    def poly(self, pts, w=LW_MAIN, hatch=None, closed=True, ls="-"):
        self.sh.poly([self.p(*q) for q in pts], w, hatch=hatch, closed=closed, ls=ls)

    def rect(self, x0, y0, x1, y1, w=LW_MAIN, hatch=None):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], w, hatch)

    def hatch(self, rings, step=2.0, angle=45.0, phase=0.0):
        """Штриховка в координатах модели; шаг - в мм ЛИСТА (ГОСТ 2.306 не зависит от масштаба)."""
        self.sh.hatch([[self.p(*q) for q in r] for r in rings], step=step, angle=angle, phase=phase)

    def circle(self, x, y, r, w=LW_MAIN, ls="-"):
        self.sh.circle(self.p(x, y), r * self.k, w, ls)

    def arc(self, x, y, r, a0, a1, w=LW_MAIN, ls="-"):
        self.sh.arc(self.p(x, y), r * self.k, a0, a1, w, ls)

    def line(self, p, q, w=LW_MAIN, ls="-"):
        self.sh.line(self.p(*p), self.p(*q), w, ls)

    def hidden(self, p, q):
        self.sh.line(self.p(*p), self.p(*q), LW_THIN, ls=LS_HIDDEN, track=False)

    def center(self, p, q):
        self.sh.center(self.p(*p), self.p(*q))

    def cross(self, x, y, r, ext=2.5):
        self.sh.cross(self.p(x, y), r * self.k, ext)

    def dim(self, p, q, off, s, orient="h", tpos=0.5, size=S35, tol=None, boxed=False):
        self.sh.dim(self.p(*p), self.p(*q), off, s, orient, tpos, size, tol, boxed)

    def leader(self, tip, pos, s, ha="left", size=S35, under=None):
        self.sh.leader(self.p(*tip), pos, s, ha, size, under=under)

    def position(self, tip, pos, n, size=S50, ha="left"):
        self.sh.position(self.p(*tip), pos, n, size=size, ha=ha)
