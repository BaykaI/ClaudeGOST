# -*- coding: utf-8 -*-
"""Условные графические обозначения (УГО) для схем Э1/Э2/Э3 на листе eskd.Sheet (координаты - мм листа).

Размеры: резистор 10x4, конденсатор - обкладки 8 мм с зазором 1,5 мм (ГОСТ 2.728-74, табл. 6, проверено);
остальные - типовые по ГОСТ 2.723, 2.730, 2.743, 2.755 (сверять с текстом стандарта при спорных случаях).
Все УГО - линиями той же толщины, что линии связи (ГОСТ 2.701: 0,2...1,0 мм, рекомендуется 0,3...0,4) - здесь 0,35.
Расстояния (ГОСТ 2.701): между параллельными линиями связи >= 3 мм, между УГО >= 2 мм, между линиями УГО >= 1 мм.
Шаг сетки - 2,5 или 5 мм; выводы УГО ставьте в узлы сетки.

Каждая функция возвращает словарь выводов {имя: (x, y)} для проводки wire().
    import eskd as E, ugo as U
    sh = E.Sheet("A3", "Модуль\\nСхема электрическая принципиальная", "МГТУ.468332.001Э3", scale="")
    p = U.resistor(sh, (100, 200), 0, "R1", "10 к")     # позиционное обозначение - над УГО (горизонт.) / справа (верт.)
    U.wire(sh, [p["2"], (130, 200)])
"""
import functools
import math

import numpy as np

import eskd as E

LW = 0.35                       # толщина линий связи и УГО
G = 2.5                         # шаг сетки


def _ugo(kind="ugo"):
    """Элемент схемы - одна группа проверки eskd.Sheet.check(): корпус объявлен через box(), чужие линии связи
    и надписи в него заходить не должны."""
    def deco(f):
        @functools.wraps(f)
        def w(sh, *a, **k):
            with sh.group(kind):
                if kind == "wire":
                    sh._kind = "wire"
                return f(sh, *a, **k)
        return w
    return deco


def _rot(ang):
    a = math.radians(ang)
    return np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])


class _Loc:
    """Локальная система УГО: начало - вывод 1, ось x - от вывода 1 к выводу 2, угол ang (0/90/180/270)."""

    def __init__(self, sh, p, ang):
        self.sh, self.p, self.R = sh, np.array(p, float), _rot(ang)
        self.ang = ang

    def P(self, x, y):
        return tuple(self.p + self.R @ np.array([x, y], float))

    def L(self, a, b, w=LW):
        self.sh.line(self.P(*a), self.P(*b), w, track=True)

    def poly(self, pts, w=LW, closed=True):
        q = [self.P(*a) for a in pts]
        seq = q + ([q[0]] if closed else [])
        for a, b in zip(seq[:-1], seq[1:]):
            self.sh.line(a, b, w, track=True)

    def fill(self, pts):
        from matplotlib.patches import Polygon
        q = [self.P(*a) for a in pts]
        self.sh.ax.add_patch(Polygon(q, closed=True, fc="k", ec="k", lw=0))
        self.sh.rec.append(("F", q))

    def box(self, x0, y0, x1, y1, name=""):
        a, b = self.P(x0, y0), self.P(x1, y1)
        self.sh.box(a[0], a[1], b[0], b[1], name)

    def C(self, c, r, w=LW):
        self.sh.circle(self.P(*c), r, w, track=False)

    def A(self, c, r, a0, a1, w=LW):
        self.sh.arc(self.P(*c), r, a0 + self.ang, a1 + self.ang, w)

    def arrow(self, a, b, L=1.6, Wd=0.9):
        self.L(a, b, LW * 0.8)
        d = np.array(self.P(*b)) - np.array(self.P(*a))
        self.sh.arrow(self.P(*b), d, L=L, Wd=Wd)


def _label(sh, p, ang, ref, val, dx=0.0, off=4.0):
    """Позиционное обозначение (и номинал при необходимости): над горизонтальным УГО, справа от вертикального."""
    if not ref and not val:
        return
    if ang % 180 == 0:
        sh.text(p[0] + dx, p[1] + off, ref, va="bottom", size=E.S35)
        if val:
            sh.text(p[0] + dx, p[1] - off, val, va="top", size=E.S25)
    else:
        sh.text(p[0] + off, p[1] + (1.0 if val else 0), ref, ha="left", va="bottom" if val else "center",
                size=E.S35)
        if val:
            sh.text(p[0] + off, p[1] - 1.0, val, ha="left", va="top", size=E.S25)


# ============================================================================ пассивные
@_ugo()
def resistor(sh, p, ang=0, ref="", val="", lead=5.0, kind=""):
    """Резистор постоянный 10x4 (ГОСТ 2.728); kind: '' | 'var' (переменный, стрелка 45°) | 'trim' (подстроечный)
    | '0.125' '0.25' '0.5' '1' '2' (мощность знаком внутри). Выводы '1' (начало) и '2' (на 20 мм дальше)."""
    o = _Loc(sh, p, ang)
    L = 2 * lead + 10
    o.L((0, 0), (lead, 0))
    o.poly([(lead, -2), (lead + 10, -2), (lead + 10, 2), (lead, 2)])
    o.box(lead, -2, lead + 10, 2, "резистор " + ref)
    o.L((lead + 10, 0), (L, 0))
    m = lead + 5
    if kind == "var":
        o.arrow((m - 5, -5), (m + 5, 5))
    elif kind == "trim":
        o.L((m - 5, -5), (m + 4, 4))
        o.L((m + 3, 5), (m + 5, 3))
    elif kind == "0.125":                                       # мощность (ГОСТ 2.728): 0,125 Вт - две косые
        o.L((m - 1.6, -1.4), (m - 0.4, 1.4))
        o.L((m + 0.4, -1.4), (m + 1.6, 1.4))
    elif kind == "0.25":                                        # 0,25 Вт - одна косая
        o.L((m - 0.6, -1.4), (m + 0.6, 1.4))
    elif kind == "0.5":                                         # 0,5 Вт - продольная черта
        o.L((m - 2.0, 0), (m + 2.0, 0))
    elif kind == "1":                                           # 1 Вт - поперечная черта
        o.L((m, -1.4), (m, 1.4))
    elif kind == "2":                                           # 2 Вт - две поперечные
        o.L((m - 0.8, -1.4), (m - 0.8, 1.4))
        o.L((m + 0.8, -1.4), (m + 0.8, 1.4))
    _label(sh, o.P(m, 0), ang, ref, val)
    return {"1": o.P(0, 0), "2": o.P(L, 0)}


@_ugo()
def capacitor(sh, p, ang=0, ref="", val="", lead=5.0, polar=False, var=False):
    """Конденсатор постоянной ёмкости: обкладки 8 мм, зазор 1,5 мм (ГОСТ 2.728); polar - электролитический («+» у
    положительной обкладки - вывод '1'); var - переменной ёмкости."""
    o = _Loc(sh, p, ang)
    g = 1.5
    L = 2 * lead + g
    o.L((0, 0), (lead, 0))
    o.L((lead, -4), (lead, 4))
    o.L((lead + g, -4), (lead + g, 4))
    o.box(lead, -4, lead + g, 4, "конденсатор " + ref)
    o.L((lead + g, 0), (L, 0))
    if polar:
        c = o.P(lead - 2.0, 3.2)
        sh.line((c[0] - 1, c[1]), (c[0] + 1, c[1]), LW, track=False)
        sh.line((c[0], c[1] - 1), (c[0], c[1] + 1), LW, track=False)
    if var:
        o.arrow((lead - 4, -5), (lead + g + 4, 5))
    _label(sh, o.P(lead + g / 2, 0), ang, ref, val, off=5.5)
    return {"1": o.P(0, 0), "2": o.P(L, 0)}


@_ugo()
def inductor(sh, p, ang=0, ref="", val="", n=4, lead=4.0, core=False):
    """Катушка индуктивности / дроссель (ГОСТ 2.723): n полуокружностей ⌀3; core - магнитопровод (линия над)."""
    o = _Loc(sh, p, ang)
    r = 1.5
    o.L((0, 0), (lead, 0))
    for i in range(n):
        o.A((lead + r + 2 * r * i, 0), r, 0, 180)
    x2 = lead + 2 * r * n
    o.box(lead, 0, x2, r + (1.2 if core else 0), "катушка " + ref)
    o.L((x2, 0), (x2 + lead, 0))
    if core:
        o.L((lead, r + 1.2), (x2, r + 1.2), LW)
    _label(sh, o.P((lead + x2) / 2, 0), ang, ref, val, off=4.5)
    return {"1": o.P(0, 0), "2": o.P(x2 + lead, 0)}


@_ugo()
def fuse(sh, p, ang=0, ref="", val="", lead=5.0):
    """Предохранитель плавкий (ГОСТ 2.727): прямоугольник 10x4 с линией через него."""
    o = _Loc(sh, p, ang)
    o.L((0, 0), (lead + 10 + lead, 0))
    o.poly([(lead, -2), (lead + 10, -2), (lead + 10, 2), (lead, 2)])
    o.box(lead, -2, lead + 10, 2, "предохранитель " + ref)
    _label(sh, o.P(lead + 5, 0), ang, ref, val)
    return {"1": o.P(0, 0), "2": o.P(2 * lead + 10, 0)}


@_ugo()
def quartz(sh, p, ang=0, ref="", val="", lead=4.0):
    """Резонатор пьезоэлектрический (ГОСТ 2.736): кристалл-прямоугольник между двумя обкладками."""
    o = _Loc(sh, p, ang)
    o.L((0, 0), (lead, 0))
    o.L((lead, -3.5), (lead, 3.5))
    o.poly([(lead + 1, -2.5), (lead + 3, -2.5), (lead + 3, 2.5), (lead + 1, 2.5)])
    o.L((lead + 4, -3.5), (lead + 4, 3.5))
    o.box(lead, -3.5, lead + 4, 3.5, "резонатор " + ref)
    o.L((lead + 4, 0), (2 * lead + 4, 0))
    _label(sh, o.P(lead + 2, 0), ang, ref, val, off=5)
    return {"1": o.P(0, 0), "2": o.P(2 * lead + 4, 0)}


# ============================================================================ полупроводники
@_ugo()
def diode(sh, p, ang=0, ref="", val="", lead=5.0, kind=""):
    """Диод (ГОСТ 2.730): треугольник (анод - вывод 'A' в начале) и черта катода 'K'; kind: '' | 'zener'
    (стабилитрон) | 'schottky' | 'led' (светодиод, две стрелки наружу) | 'tvs' (двуанодный ограничитель)."""
    o = _Loc(sh, p, ang)
    a = 5.0                          # сторона треугольника
    h = a * math.sqrt(3) / 2
    x0, x1 = lead, lead + h
    o.L((0, 0), (x1, 0))  # ось проходит через переход, ГОСТ 2.730-73, табл. 5
    o.poly([(x0, -a / 2), (x0, a / 2), (x1, 0)])
    o.L((x1, -a / 2), (x1, a / 2))
    o.box(x0, -a / 2, x1, a / 2, "диод " + ref)
    if kind == "zener":
        o.L((x1, -a / 2), (x1 - 1.2, -a / 2))
    elif kind == "schottky":
        o.L((x1, a / 2), (x1 + 1.0, a / 2))
        o.L((x1 + 1.0, a / 2), (x1 + 1.0, a / 2 - 1.0))
        o.L((x1, -a / 2), (x1 - 1.0, -a / 2))
        o.L((x1 - 1.0, -a / 2), (x1 - 1.0, -a / 2 + 1.0))
    elif kind == "led":
        for dx in (0.0, 2.0):
            o.arrow((x0 + 1.5 + dx, a / 2 + 0.5), (x0 + 4.0 + dx, a / 2 + 3.0), L=1.3, Wd=0.8)
    o.L((x1, 0), (x1 + lead, 0))
    _label(sh, o.P((x0 + x1) / 2, 0), ang, ref, val, off=7.5 if kind == "led" else 4.5)
    return {"A": o.P(0, 0), "K": o.P(x1 + lead, 0), "1": o.P(0, 0), "2": o.P(x1 + lead, 0)}


@_ugo()
def bjt(sh, p, ref="", val="", kind="npn", d=12.0, flip=False):
    """Транзистор биполярный (ГОСТ 2.730) в корпусе - окружность ⌀12 (допускается ⌀14). p - центр.
    Выводы: 'B' слева, 'C' сверху, 'E' снизу (flip=True - зеркально по горизонтали)."""
    c = np.array(p, float)
    s = -1 if flip else 1
    r = d / 2
    sh.circle(tuple(c), r, LW, track=False)
    sh.box(c[0] - r, c[1] - r, c[0] + r, c[1] + r, "транзистор " + ref)
    xb = c[0] - s * 1.5
    sh.line((xb, c[1] - 3.0), (xb, c[1] + 3.0), LW * 1.6)
    sh.line((c[0] - s * (r + 4.0), c[1]), (xb, c[1]), LW)
    ce = (c[0] + s * 2.5, c[1] + r * 0.8)
    ee = (c[0] + s * 2.5, c[1] - r * 0.8)
    sh.line((xb, c[1] + 1.2), ce, LW)
    sh.line((xb, c[1] - 1.2), ee, LW)
    sh.line(ce, (ce[0], c[1] + r + 4.0), LW)
    sh.line(ee, (ee[0], c[1] - r - 4.0), LW)
    d_ = np.array(ee) - np.array((xb, c[1] - 1.2))
    if kind == "npn":
        sh.arrow(ee, d_, L=2.0, Wd=1.2)
    else:
        sh.arrow((xb, c[1] - 1.2), -d_, L=2.0, Wd=1.2)
    sh.text(c[0] + s * (r + 1.5), c[1] + 1.0, ref, ha="left" if s > 0 else "right", va="bottom", size=E.S35)
    if val:
        sh.text(c[0] + s * (r + 1.5), c[1] - 1.0, val, ha="left" if s > 0 else "right", va="top", size=E.S25)
    return {"B": (c[0] - s * (r + 4.0), c[1]), "C": (ce[0], c[1] + r + 4.0), "E": (ee[0], c[1] - r - 4.0)}


@_ugo()
def mosfet(sh, p, ref="", val="", ch="n", d=12.0):
    """Полевой транзистор с изолированным затвором, обогащённого типа (ГОСТ 2.730), окружность ⌀12. p - центр.
    Выводы: 'G' слева, 'D' сверху, 'S' снизу; стрелка подложки - к каналу для n, от канала для p."""
    c = np.array(p, float)
    r = d / 2
    sh.circle(tuple(c), r, LW, track=False)
    sh.box(c[0] - r, c[1] - r, c[0] + r, c[1] + r, "транзистор " + ref)
    xg, xc = c[0] - 2.5, c[0] - 1.0
    sh.line((xg, c[1] - 3.0), (xg, c[1] + 3.0), LW)
    sh.line((c[0] - r - 4.0, c[1] - 3.0), (xg, c[1] - 3.0), LW)
    for y0 in (2.0, 0.0, -2.0):
        sh.line((xc, c[1] + y0 - 0.8), (xc, c[1] + y0 + 0.8), LW * 1.6)
    xr = c[0] + 2.5
    sh.line((xc, c[1] + 2.0), (xr, c[1] + 2.0), LW)
    sh.line((xc, c[1] - 2.0), (xr, c[1] - 2.0), LW)
    sh.line((xc, c[1]), (xr, c[1]), LW)
    sh.line((xr, c[1] - 2.0), (xr, c[1]), LW)
    if ch == "n":
        sh.arrow((xc + 0.3, c[1]), (-1, 0), L=1.8, Wd=1.1)
    else:
        sh.arrow((xr - 0.2, c[1]), (1, 0), L=1.8, Wd=1.1)
    sh.line((xr, c[1] + 2.0), (xr, c[1] + r + 4.0), LW)
    sh.line((xr, c[1] - 2.0), (xr, c[1] - r - 4.0), LW)
    sh.text(c[0] + r + 1.5, c[1] + 1.0, ref, ha="left", va="bottom", size=E.S35)
    if val:
        sh.text(c[0] + r + 1.5, c[1] - 1.0, val, ha="left", va="top", size=E.S25)
    return {"G": (c[0] - r - 4.0, c[1] - 3.0), "D": (xr, c[1] + r + 4.0), "S": (xr, c[1] - r - 4.0)}


# ============================================================================ микросхемы (ГОСТ 2.743, 2.759)
@_ugo()
def ic(sh, x, y, left, right, func="", ref="", w_main=20.0, w_add=12.0, pitch=5.0, lead=5.0, name="",
       top_pad=5.0):
    """Микросхема по ГОСТ 2.743: основное поле (обозначение функции вверху: MCU, CPU, RAM, ▷ - усилитель, ADC - АЦП, DAC - ЦАП...)
    и дополнительные поля слева/справа с метками выводов; номера выводов - над линиями выводов снаружи.
    (x, y) - левый верхний угол основного поля с доп. полями. left/right: списки (номер, метка) или None - разрыв.
    Метки инверсных выводов - с кружком: метку начинать с '~'. Возвращает {номер: (x, y)} концов выводов."""
    n = max(len(left), len(right))
    hgt = top_pad + n * pitch + pitch / 2
    wl = w_add if any(e and e[1] for e in left) else 0
    wr = w_add if any(e and e[1] for e in right) else 0
    wt = wl + w_main + wr
    sh.rect(x, y - hgt, wt, hgt, LW, track=False)
    sh.box(x, y - hgt, x + wt, y, "микросхема " + ref)
    if wl:
        sh.line((x + wl, y), (x + wl, y - hgt), LW, track=False)
    if wr:
        sh.line((x + wl + w_main, y), (x + wl + w_main, y - hgt), LW, track=False)
    if func:
        sh.text(x + wl + w_main / 2, y - 3.0, func, size=E.S35, track=False)
    pins = {}
    for side, lst in (("L", left), ("R", right)):
        for i, e in enumerate(lst):
            if not e:
                continue
            num, lab = e
            yy = y - top_pad - pitch * (i + 0.5)
            inv = lab.startswith("~")
            lab = lab.lstrip("~")
            if side == "L":
                x0 = x
                sh.line((x0 - lead, yy), (x0 - (1.2 if inv else 0), yy), LW)
                if inv:
                    sh.circle((x0 - 0.6, yy), 0.6, LW, track=False)
                sh.text(x0 - lead / 2, yy + 0.6, str(num), va="bottom", size=E.S25)
                if lab:
                    sh.text(x0 + 1.0, yy, lab, ha="left", size=E.S25, track=False)
                pins[str(num)] = (x0 - lead, yy)
            else:
                x0 = x + wt
                sh.line((x0 + (1.2 if inv else 0), yy), (x0 + lead, yy), LW)
                if inv:
                    sh.circle((x0 + 0.6, yy), 0.6, LW, track=False)
                sh.text(x0 + lead / 2, yy + 0.6, str(num), va="bottom", size=E.S25)
                if lab:
                    sh.text(x0 - 1.0, yy, lab, ha="right", size=E.S25, track=False)
                pins[str(num)] = (x0 + lead, yy)
    if ref:
        sh.text(x + wt / 2, y + 1.5, ref, va="bottom", size=E.S35)
    if name:
        sh.text(x + wt / 2, y - hgt - 1.5, name, va="top", size=E.S25)
    return pins


# ============================================================================ общего применения (ГОСТ 2.721)
@_ugo("wire")
def wire(sh, pts, w=LW):
    """Линия электрической связи (ломаная только из горизонтальных и вертикальных отрезков)."""
    for a, b in zip(pts[:-1], pts[1:]):
        sh.line(a, b, w)


def junction(sh, p):
    """Электрическое соединение (узел) - точка ⌀1,0...1,5."""
    sh.dot(p, 0.6)
    sh.junctions.append(tuple(p))


@_ugo()
def ground(sh, p, kind="earth"):
    """kind='earth' - заземление (три черты 6/4/2 мм с шагом 1); 'chassis' - соединение с корпусом."""
    x, y = p
    if kind == "earth":
        sh.line((x, y), (x, y - 2.5), LW)
        for i, w in enumerate((6.0, 4.0, 2.0)):
            sh.line((x - w / 2, y - 2.5 - i * 1.0), (x + w / 2, y - 2.5 - i * 1.0), LW)
    else:
        sh.line((x, y), (x, y - 2.5), LW)
        sh.line((x - 3, y - 2.5), (x + 3, y - 2.5), LW)
        for dx in (-3, -1, 1, 3):
            sh.line((x + dx, y - 2.5), (x + dx - 1.5, y - 4.5), LW)


@_ugo()
def power_label(sh, p, text, up=True):
    """Обозначение цепи питания: короткая линия и надпись («+3,3 В»)."""
    x, y = p
    s = 1 if up else -1
    sh.line((x, y), (x, y + s * 3.0), LW)
    sh.line((x - 2, y + s * 3.0), (x + 2, y + s * 3.0), LW)
    sh.text(x, y + s * 4.0, text, va="bottom" if up else "top", size=E.S35)


@_ugo()
def net_label(sh, p, text, side="right", addr=""):
    """Обрыв линии связи с наименованием цепи (ГОСТ 2.702 п. 5.3.x): надпись у конца линии; addr - адрес
    (лист/зона), напр. «Л2 4В»."""
    x, y = p
    ha = "left" if side == "right" else "right"
    dx = 1.0 if side == "right" else -1.0
    sh.text(x + dx, y + 0.6, text + ((" " + addr) if addr else ""), ha=ha, va="bottom", size=E.S25)


@_ugo()
def antenna(sh, p, ref="WA1"):
    """Антенна (ГОСТ 2.735): вертикальный вывод и раскрыв (треугольник вершиной вниз). p - вывод."""
    x, y = p
    sh.line((x, y), (x, y + 8), LW)
    sh.line((x - 3, y + 11), (x, y + 6), LW)
    sh.line((x + 3, y + 11), (x, y + 6), LW)
    sh.text(x + 4, y + 8, ref, ha="left", size=E.S35)
    return {"1": (x, y)}


@_ugo()
def battery(sh, p, ang=0, ref="GB1", val="", lead=5.0):
    """Элемент гальванический (ГОСТ 2.742): длинная тонкая обкладка (+, вывод '1') и короткая толстая."""
    o = _Loc(sh, p, ang)
    o.L((0, 0), (lead, 0))
    o.L((lead, -4), (lead, 4))
    o.L((lead + 2, -2), (lead + 2, 2), LW * 2.5)
    o.box(lead, -4, lead + 2, 4, "элемент " + ref)
    o.L((lead + 2, 0), (2 * lead + 2, 0))
    _label(sh, o.P(lead + 1, 0), ang, ref, val, off=5.5)
    return {"1": o.P(0, 0), "2": o.P(2 * lead + 2, 0)}


@_ugo()
def switch(sh, p, ang=0, ref="SA1", lead=5.0, button=False):
    """Контакт замыкающий (ГОСТ 2.755): подвижный контакт под углом ~30°; button - кнопочный (толкатель)."""
    o = _Loc(sh, p, ang)
    o.L((0, 0), (lead, 0))
    o.L((lead, 0), (lead + 9, 3.5))
    o.box(lead, 0, lead + 10, 3.5, "контакт " + ref)
    o.L((lead + 10, 0), (2 * lead + 10, 0))
    if button:
        o.L((lead + 5, 2.0), (lead + 5, 6.0))
        o.L((lead + 3.5, 6.0), (lead + 6.5, 6.0))
    _label(sh, o.P(lead + 5, 0), ang, ref, "", off=7.5 if button else 5.0)
    return {"1": o.P(0, 0), "2": o.P(2 * lead + 10, 0)}


@_ugo()
def connector_table(sh, x, y, rows, ref="X1", title="", w1=8.0, w2=22.0, h=5.0, side="left"):
    """Соединитель в виде таблицы (ГОСТ 2.702 допускает): графы «Конт.» и «Цепь»; ref над таблицей.
    rows: [(контакт, цепь)]. Линии связи подводят к графе «Конт.» со стороны side. Возвращает {контакт: (x, y)}."""
    n = len(rows)
    W = w1 + w2
    sh.rect(x, y - h * (n + 1), W, h * (n + 1), LW, track=False)
    sh.box(x, y - h * (n + 1), x + W, y, "соединитель " + ref)
    sh.line((x, y - h), (x + W, y - h), LW, track=False)
    xc = x + (w2 if side == "right" else w1) if True else x
    xd = x + w1 if side == "left" else x + w2
    sh.line((xd, y), (xd, y - h * (n + 1)), LW, track=False)
    for i in range(1, n):
        sh.line((x, y - h - i * h), (x + W, y - h - i * h), E.LW_THIN, track=False)
    if side == "left":
        sh.text(x + w1 / 2, y - h / 2, "Конт.", size=E.S25 * 0.85, track=False)
        sh.text(x + w1 + w2 / 2, y - h / 2, "Цепь", size=E.S25, track=False)
    else:
        sh.text(x + w2 / 2, y - h / 2, "Цепь", size=E.S25, track=False)
        sh.text(x + w2 + w1 / 2, y - h / 2, "Конт.", size=E.S25 * 0.85, track=False)
    pins = {}
    for i, (k, net) in enumerate(rows):
        yy = y - h - i * h - h / 2
        if side == "left":
            sh.text(x + w1 / 2, yy, str(k), size=E.S25, track=False)
            sh.text(x + w1 + 1.0, yy, net, ha="left", size=E.S25, track=False)
            pins[str(k)] = (x, yy)
        else:
            sh.text(x + w2 + w1 / 2, yy, str(k), size=E.S25, track=False)
            sh.text(x + 1.0, yy, net, ha="left", size=E.S25, track=False)
            pins[str(k)] = (x + W, yy)
    sh.text(x + W / 2, y + 1.5, ref + ((" " + title) if title else ""), va="bottom", size=E.S35)
    return pins


# ============================================================================ структурные/функциональные (Э1/Э2)
@_ugo()
def block(sh, x, y, w, h, text, ref="", size=E.S35):
    """Функциональная часть (Э1) - прямоугольник с наименованием внутри; ref - над блоком."""
    sh.rect(x, y, w, h, LW)
    sh.box(x, y, x + w, y + h, "блок " + (ref or str(text)[:20]))
    lines = []
    for part in str(text).split("\n"):
        lines += E.wrap_mm(part, w - 3, size)
    for k, t in enumerate(lines):
        sh.text(x + w / 2, y + h / 2 + (len(lines) - 1) * 2.6 * size - k * 5.2 * size, t, size=size, track=False)
    if ref:
        sh.text(x + 1.0, y + h + 1.0, ref, ha="left", va="bottom", size=E.S25)
    return {"l": (x, y + h / 2), "r": (x + w, y + h / 2), "t": (x + w / 2, y + h), "b": (x + w / 2, y)}


@_ugo("wire")
def flow(sh, pts, label="", lw=LW):
    """Линия взаимосвязи со стрелкой направления потока (Э1/Э2); стрелка - в конце."""
    for a, b in zip(pts[:-1], pts[1:]):
        sh.line(a, b, lw)
    d = np.array(pts[-1], float) - np.array(pts[-2], float)
    sh.arrow(pts[-1], d, L=3.0, Wd=1.2)
    if label:
        m = (np.array(pts[0]) + np.array(pts[1])) / 2
        sh.text(m[0], m[1] + 1.0, label, va="bottom", size=E.S25)
