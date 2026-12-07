# -*- coding: utf-8 -*-
"""Чтение файлов фотошаблонов (Gerber X2, RS-274X) и сверловки (Excellon) - для чертежей плат, когда исходного
проекта САПР нет. Достаточно для KiCad 6...10: апертуры C/R/O/P и макрос RoundRect, вспышки, линии, дуги, регионы,
атрибуты X2 (TA.AperFunction, TO.P - вывод компонента, TO.C - компонент, TO.N - цепь).

    g = read_gerber("board-F_Cu.gbr")
    g.flashes  -> [Flash(x, y, ap, attrs)]   ap = Aperture(kind, w, h, r, func), attrs = {"P": ("R1", "1"), ...}
    g.tracks   -> [Track(p, q, width, func, attrs)]
    g.regions  -> [Region(pts, attrs)]
    pads_by_pin(g) -> {("R1", "1"): [(x, y, w, h)], ...}     габарит площадки с учётом поворота нет (KiCad пишет углы)
    d = read_drill("board-PTH.drl") -> {"holes": [(x, y, d)], "slots": [((x1, y1), (x2, y2), w)], "tools": {...}}
    outline(g_edge) -> список замкнутых полилиний контура
"""
import math
import re
from collections import namedtuple

Aperture = namedtuple("Aperture", "kind w h r func")         # kind: C R O P M; w, h - габарит; r - скругление
Flash = namedtuple("Flash", "x y ap attrs")
Track = namedtuple("Track", "p q width func attrs")
Region = namedtuple("Region", "pts attrs")


class Gerber:
    def __init__(self):
        self.flashes, self.tracks, self.regions = [], [], []
        self.apertures = {}
        self.attrs = {}


def _num(s, dec):
    if "." in s:
        return float(s)
    neg = s.startswith("-")
    s = s.lstrip("+-")
    v = int(s) / 10 ** dec if s else 0.0
    return -v if neg else v


def _roundrect(params):
    r = params[0]
    xs, ys = params[1:9:2], params[2:9:2]
    return max(xs) - min(xs) + 2 * r, max(ys) - min(ys) + 2 * r, r


def _arc_pts(p, q, c, cw, n=24):
    a0 = math.atan2(p[1] - c[1], p[0] - c[0])
    a1 = math.atan2(q[1] - c[1], q[0] - c[0])
    r = math.hypot(p[0] - c[0], p[1] - c[1])
    if cw:
        while a1 >= a0:
            a1 -= 2 * math.pi
    else:
        while a1 <= a0:
            a1 += 2 * math.pi
    if abs(a1 - a0) < 1e-9 or (abs(p[0] - q[0]) < 1e-9 and abs(p[1] - q[1]) < 1e-9):
        a1 = a0 + (-2 * math.pi if cw else 2 * math.pi)
    k = max(4, int(n * abs(a1 - a0) / (2 * math.pi)) + 1)
    return [(c[0] + r * math.cos(a0 + (a1 - a0) * i / k), c[1] + r * math.sin(a0 + (a1 - a0) * i / k))
            for i in range(1, k + 1)]


def read_gerber(path):
    g = Gerber()
    txt = open(path, encoding="utf-8", errors="replace").read()
    # разбить на команды: расширенные %...% и обычные ...*
    cmds = re.findall(r"%[^%]*%|[^%*]+\*", txt)
    dec = 6
    macros = {}
    ta_func = None
    to = {}
    cur_ap = None
    x = y = 0.0
    interp = "G01"
    region = None
    pending_func = {}
    for c in cmds:
        c = c.strip()
        if c.startswith("%"):
            body = c.strip("%").strip()
            if body.startswith("FS"):
                m = re.search(r"X(\d)(\d)", body)
                dec = int(m.group(2))
            elif body.startswith("AM"):
                name = body[2:].split("*")[0]
                macros[name] = body
            elif body.startswith("TA.AperFunction"):
                ta_func = body.split(",", 1)[1].rstrip("*")
            elif body.startswith("TO."):
                k, _, v = body[3:].rstrip("*").partition(",")
                to[k] = tuple(v.split(","))
            elif body.startswith("TD"):
                k = body[2:].rstrip("*").lstrip(".")
                if not k:
                    to = {}
                    ta_func = None
                elif k == "AperFunction":
                    ta_func = None
                else:
                    to.pop(k, None)
            elif body.startswith("ADD"):
                m = re.match(r"ADD(\d+)([A-Za-z_][\w.]*),?(.*)\*", body)
                if not m:
                    continue
                num, kind, prm = int(m.group(1)), m.group(2), m.group(3)
                p = [float(v) for v in prm.split("X") if v] if prm else []
                if kind == "C":
                    ap = Aperture("C", p[0], p[0], p[0] / 2, ta_func)
                elif kind == "R":
                    ap = Aperture("R", p[0], p[1], 0, ta_func)
                elif kind == "O":
                    ap = Aperture("O", p[0], p[1], min(p[0], p[1]) / 2, ta_func)
                elif kind == "P":
                    ap = Aperture("P", p[0], p[0], 0, ta_func)
                elif kind == "RoundRect":
                    w, h, r = _roundrect(p)
                    ap = Aperture("R", w, h, r, ta_func)
                else:                                           # прочие макросы: габарит неизвестен, условно
                    ap = Aperture("M", p[0] if p else 0.5, p[1] if len(p) > 1 else (p[0] if p else 0.5), 0, ta_func)
                g.apertures[num] = ap
            continue
        c = c.rstrip("*")
        if not c or c.startswith("G04"):
            continue
        if c in ("G36",):
            region = []
            continue
        if c == "G37":
            if region and len(region) > 2:
                g.regions.append(Region(region, dict(to)))
            region = None
            continue
        if c in ("G01", "G02", "G03"):
            interp = c
            continue
        if c == "G75" or c == "G74":
            continue
        m = re.match(r"^(G0[123])?(?:X([+-]?[\d.]+))?(?:Y([+-]?[\d.]+))?(?:I([+-]?[\d.]+))?(?:J([+-]?[\d.]+))?(D0?[123])?$",
                     c)
        if m and (m.group(2) or m.group(3) or m.group(6)):
            if m.group(1):
                interp = m.group(1)
            nx = _num(m.group(2), dec) if m.group(2) else x
            ny = _num(m.group(3), dec) if m.group(3) else y
            i = _num(m.group(4), dec) if m.group(4) else 0.0
            j = _num(m.group(5), dec) if m.group(5) else 0.0
            d = (m.group(6) or "D01").replace("D0", "D").replace("D", "")
            if d == "2":
                if region is not None:
                    if len(region) > 2:
                        g.regions.append(Region(region, dict(to)))
                    region = [(nx, ny)]
            elif d == "3":
                if cur_ap in g.apertures:
                    g.flashes.append(Flash(nx, ny, g.apertures[cur_ap], dict(to)))
            else:
                if interp == "G01":
                    pts = [(nx, ny)]
                else:
                    pts = _arc_pts((x, y), (nx, ny), (x + i, y + j), interp == "G02")
                if region is not None:
                    if not region:
                        region = [(x, y)]
                    region += pts
                else:
                    ap = g.apertures.get(cur_ap)
                    w = ap.w if ap else 0.1
                    prev = (x, y)
                    for pt in pts:
                        g.tracks.append(Track(prev, pt, w, ap.func if ap else None, dict(to)))
                        prev = pt
            x, y = nx, ny
            continue
        m = re.match(r"^(?:G54)?D(\d+)$", c)
        if m and int(m.group(1)) >= 10:
            cur_ap = int(m.group(1))
    return g


def pads_by_pin(g):
    """Площадки с атрибутом TO.P: {(обозначение, вывод): [(x, y, w, h)]} - вспышки и регионы."""
    out = {}
    for f in g.flashes:
        p = f.attrs.get("P")
        if p and len(p) >= 2:
            out.setdefault((p[0], p[1]), []).append((f.x, f.y, f.ap.w, f.ap.h))
    for r in g.regions:
        p = r.attrs.get("P")
        if p and len(p) >= 2:
            xs, ys = [q[0] for q in r.pts], [q[1] for q in r.pts]
            out.setdefault((p[0], p[1]), []).append(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2,
                                                     max(xs) - min(xs), max(ys) - min(ys)))
    return out


def read_drill(path):
    tools, holes, slots = {}, [], []
    cur = None
    for ln in open(path, encoding="utf-8", errors="replace"):
        ln = ln.strip()
        m = re.match(r"T(\d+)C([\d.]+)", ln)
        if m:
            tools[int(m.group(1))] = float(m.group(2))
            continue
        m = re.match(r"T(\d+)$", ln)
        if m:
            cur = int(m.group(1))
            continue
        m = re.match(r"X([-\d.]+)Y([-\d.]+)(?:G85X([-\d.]+)Y([-\d.]+))?", ln)
        if m and cur in tools:
            if m.group(3):
                slots.append(((float(m.group(1)), float(m.group(2))), (float(m.group(3)), float(m.group(4))),
                              tools[cur]))
            else:
                holes.append((float(m.group(1)), float(m.group(2)), tools[cur]))
    return {"tools": tools, "holes": holes, "slots": slots}


def outline(g, tol=0.01):
    """Сборка отрезков контура (Edge_Cuts) в замкнутые полилинии."""
    segs = [(t.p, t.q) for t in g.tracks]
    loops = []
    while segs:
        p, q = segs.pop(0)
        loop = [p, q]
        changed = True
        while changed:
            changed = False
            for k, (a, b) in enumerate(segs):
                e = loop[-1]
                if math.hypot(a[0] - e[0], a[1] - e[1]) < tol:
                    loop.append(b)
                elif math.hypot(b[0] - e[0], b[1] - e[1]) < tol:
                    loop.append(a)
                else:
                    continue
                segs.pop(k)
                changed = True
                break
        loops.append(loop)
    return loops
