# -*- coding: utf-8 -*-
"""Контуры корпусов для сборочного чертежа платы из посадочных мест KiCad (*.kicad_mod, слой F.Fab) и привязка их
к плате по координатам установки (CPL) и площадкам из файлов фотошаблонов (gerber.pads_by_pin).

    fp = read_kicad_mod("R_0603_1608Metric.kicad_mod")      # {'lines': [(p, q)], 'circles': [(c, r)], 'pads': {num: (x, y)}}
    T, err = fit_transform(fp, (X, Y), rot, side, pads)       # T(x, y) -> координаты платы (мм, ось Y вверх)
    body = place(fp, T)                                       # {'outer': [(p, q)], 'inner': [(p, q)], 'circles': [(c, r)]}

Посадочные места берутся из библиотеки KiCad (github.com/KiCad/kicad-footprints, зеркало) или из проекта.
Для отсутствующих - box_from_pads(): прямоугольник по габариту площадок с запасом (контур условный).
Подгонка перебирает поворот 0/90/180/270 и зеркало (нижняя сторона) и выбирает вариант, при котором
площадки посадочного места совпадают с площадками платы; err - средняя невязка, мм (для проверки).
"""
import math
import re


def _tok(s):
    return re.findall(r'\(|\)|"[^"]*"|[^\s()]+', s)


def _parse(tokens):
    stack = [[]]
    for t in tokens:
        if t == "(":
            stack.append([])
        elif t == ")":
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(t.strip('"'))
    return stack[0][0]


def _get(node, key):
    for x in node[1:]:
        if isinstance(x, list) and x and x[0] == key:
            return x
    return None


def read_kicad_mod(path, layer="F.Fab"):
    tree = _parse(_tok(open(path, encoding="utf-8").read()))
    out = {"lines": [], "circles": [], "arcs": [], "pads": {}}
    for n in tree[1:]:
        if not isinstance(n, list):
            continue
        lay = _get(n, "layer")
        lay = lay[1] if lay else None
        if n[0] == "fp_line" and lay == layer:
            s, e = _get(n, "start"), _get(n, "end")
            out["lines"].append(((float(s[1]), float(s[2])), (float(e[1]), float(e[2]))))
        elif n[0] == "fp_circle" and lay == layer:
            c, e = _get(n, "center"), _get(n, "end")
            c = (float(c[1]), float(c[2]))
            out["circles"].append((c, math.hypot(float(e[1]) - c[0], float(e[2]) - c[1])))
        elif n[0] == "fp_arc" and lay == layer:
            s, e, a = _get(n, "start"), _get(n, "end"), _get(n, "angle")
            if s and e and a:                                   # формат KiCad 5: start - центр, end - начало
                c = (float(s[1]), float(s[2]))
                p0 = (float(e[1]), float(e[2]))
                r = math.hypot(p0[0] - c[0], p0[1] - c[1])
                a0 = math.atan2(p0[1] - c[1], p0[0] - c[0])
                da = math.radians(float(a[1]))
                pts = [(c[0] + r * math.cos(a0 + da * i / 12), c[1] + r * math.sin(a0 + da * i / 12)) for i in range(13)]
                out["lines"] += list(zip(pts, pts[1:]))
        elif n[0] == "pad":
            at = _get(n, "at")
            out["pads"].setdefault(str(n[1]), []).append((float(at[1]), float(at[2])))
    return out


def _mk(X, Y, th, mirror):
    c, s = math.cos(math.radians(th)), math.sin(math.radians(th))

    def T(x, y):
        x, y = (-x if mirror else x), -y                        # KiCad: ось Y вниз; плата: вверх
        return X + c * x - s * y, Y + s * x + c * y
    return T


def fit_transform(fp, pos, rot, side, pads_board, ref):
    """pads_board - {(ref, num): [(x, y, w, h)]}; перебор поворота и зеркала, минимальная невязка."""
    best = (1e9, None)
    nums = [k for k in fp["pads"] if (ref, k) in pads_board]
    for mirror in ((False, True) if side == "bottom" else (False, True)):
        for dth in (0, 90, 180, 270):
            T = _mk(pos[0], pos[1], rot + dth, mirror)
            err, n = 0.0, 0
            for k in nums:
                bp = [(p[0], p[1]) for p in pads_board[(ref, k)]]
                for lp in fp["pads"][k]:
                    q = T(*lp)
                    err += min(math.hypot(q[0] - b[0], q[1] - b[1]) for b in bp)
                    n += 1
            if n:
                err /= n
                # предпочтение: без зеркала сверху, с зеркалом снизу, без доп. поворота
                pen = 0.001 * (dth != 0) + 0.002 * (mirror != (side == "bottom"))
                if err + pen < best[0]:
                    best = (err + pen, T)
    return best[1], best[0]


def place(fp, T, tol=0.05):
    """Внешний контур (линии на границе габарита F.Fab, в т.ч. скосы-ключи) - отдельно от внутренних знаков."""
    xs = [p[0] for l in fp["lines"] for p in l] + [c[0] + s * r for c, r in fp["circles"] for s in (-1, 1)]
    ys = [p[1] for l in fp["lines"] for p in l] + [c[1] + s * r for c, r in fp["circles"] for s in (-1, 1)]
    if not xs:
        return None
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)

    def onb(p):
        return min(abs(p[0] - x0), abs(p[0] - x1), abs(p[1] - y0), abs(p[1] - y1)) < tol + 0.3

    def onb_strict(p):
        return min(abs(p[0] - x0), abs(p[0] - x1), abs(p[1] - y0), abs(p[1] - y1)) < tol

    outer, inner = [], []
    for p, q in fp["lines"]:
        (outer if (onb_strict(p) and onb_strict(q)) or (onb(p) and onb(q) and
                                                         (onb_strict(p) or onb_strict(q))) else inner).append(
            (T(*p), T(*q)))
    circ = []
    for c, r in fp["circles"]:
        circ.append((T(*c), r))
    bb = [T(x0, y0), T(x1, y1)]
    return {"outer": outer, "inner": inner, "circles": circ,
            "bbox": (min(bb[0][0], bb[1][0]), min(bb[0][1], bb[1][1]), max(bb[0][0], bb[1][0]),
                     max(bb[0][1], bb[1][1]))}


def box_from_pads(pads, margin=0.3, body=None):
    """Условный контур по площадкам компонента: [(x, y, w, h)] -> прямоугольник; body=(a, b) - размеры корпуса
    по центру площадок (длинная сторона - вдоль длинной стороны габарита площадок)."""
    x0 = min(p[0] - p[2] / 2 for p in pads)
    x1 = max(p[0] + p[2] / 2 for p in pads)
    y0 = min(p[1] - p[3] / 2 for p in pads)
    y1 = max(p[1] + p[3] / 2 for p in pads)
    if body:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        a, b = sorted(body, reverse=True)
        w, h = (a, b) if (x1 - x0) >= (y1 - y0) else (b, a)
        x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
    else:
        x0, y0, x1, y1 = x0 - margin, y0 - margin, x1 + margin, y1 + margin
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return {"outer": list(zip(pts, pts[1:] + pts[:1])), "inner": [], "circles": [], "bbox": (x0, y0, x1, y1)}
