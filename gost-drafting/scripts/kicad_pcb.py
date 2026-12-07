# -*- coding: utf-8 -*-
"""Чтение платы KiCad (*.kicad_pcb, формат 6...9) для сборочного чертежа и чертежа платы - когда есть исходный
проект (точнее, чем по файлам фотошаблонов: контуры корпусов F.Fab/B.Fab уже на своих местах).

    d = load_board("board.kicad_pcb")
    d["outline"]  - замкнутый контур платы (мм, ось Y вверх, начало - вспомогательная ось/aux origin или
                    левый нижний угол габарита)
    d["npth"]["holes"] - крепёжные отверстия [(x, y, d)] (посадочные места MountingHole*); d["pegs"] - прочие
                    неметаллизированные (фиксаторы соединителей)
    d["pth"]["holes"]  - металлизированные отверстия выводов [(x, y, d, площадка_мин, площадка_макс)],
    d["vias"] - переходные [(x, y, d, площадка)]
    d["comps"] - [{"ref", "value", "pkg", "side", "body", "pads", "pin1", "how", "dnp", "props", "attr"}]
                 body - как kicad_fp.place(): outer/inner/circles/bbox (bbox - по F.Fab; нет F.Fab - по площадкам)
d["stackup"] - структура слоёв [{"name", "type", "thickness", "material"}] сверху вниз (маркировка, паста,
                 маска, медь, диэлектрики) - для разреза МПП и таблицы слоёв (pcb_asm.stackup_section/table).
Структура совпадает с examples/pcb_meteo/data.py, поэтому pcb_asm.draw_side()/draw_detail() работают с обоими."""
import math

import kicad_fp as K


def _get(node, key):
    for x in node[1:]:
        if isinstance(x, list) and x and x[0] == key:
            return x
    return None


def _all(node, key):
    return [x for x in node[1:] if isinstance(x, list) and x and x[0] == key]


def _xy(n):
    return float(n[1]), float(n[2])


def _arc3(p0, pm, p1, n=16):
    """Дуга по трём точкам (start, mid, end) -> полилиния."""
    ax, ay = p0
    bx, by = pm
    cx, cy = p1
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-12:
        return [p0, p1]
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    r = math.hypot(ax - ux, ay - uy)
    a0 = math.atan2(ay - uy, ax - ux)
    am = math.atan2(by - uy, bx - ux)
    a1 = math.atan2(cy - uy, cx - ux)

    def norm(a):
        while a < a0:
            a += 2 * math.pi
        return a
    am_, a1_ = norm(am), norm(a1)
    if am_ > a1_:                                            # по часовой
        a1_ -= 2 * math.pi
    return [(ux + r * math.cos(a0 + (a1_ - a0) * i / n), uy + r * math.sin(a0 + (a1_ - a0) * i / n)) for i in range(n + 1)]


def _shape_segs(n):
    """Графический примитив (fp_/gr_ line, rect, arc, circle, poly) -> (отрезки, окружности) в своих координатах."""
    t = n[0].split("_", 1)[1]
    if t == "line":
        return [(_xy(_get(n, "start")), _xy(_get(n, "end")))], []
    if t == "rect":
        (x0, y0), (x1, y1) = _xy(_get(n, "start")), _xy(_get(n, "end"))
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        return list(zip(pts, pts[1:] + pts[:1])), []
    if t == "arc":
        if _get(n, "mid") is None:
            return [], []
        pts = _arc3(_xy(_get(n, "start")), _xy(_get(n, "mid")), _xy(_get(n, "end")))
        return list(zip(pts, pts[1:])), []
    if t == "circle":
        c, e = _xy(_get(n, "center")), _xy(_get(n, "end"))
        return [], [(c, math.hypot(e[0] - c[0], e[1] - c[1]))]
    if t == "poly":
        pts = [_xy(p) for p in _all(_get(n, "pts"), "xy")]
        return list(zip(pts, pts[1:] + pts[:1])), []
    return [], []


def load_board(path, origin=None):
    tree = K._parse(K._tok(open(path, encoding="utf-8").read()))
    setup = _get(tree, "setup")
    if origin is None and setup is not None and _get(setup, "aux_axis_origin") is not None:
        origin = _xy(_get(setup, "aux_axis_origin"))
    edge = []
    for n in tree[1:]:
        if isinstance(n, list) and n and n[0].startswith("gr_") and _get(n, "layer") and \
                _get(n, "layer")[1] == "Edge.Cuts":
            segs, circ = _shape_segs(n)
            edge += segs
    xs = [p[0] for s in edge for p in s]
    ys = [p[1] for s in edge for p in s]
    if origin is None or (origin[0] == 0 and origin[1] == 0):
        origin = (min(xs), max(ys))                          # левый нижний угол габарита
    ox, oy = origin

    def B(x, y):                                            # файл (Y вниз) -> чертёж (Y вверх от начала)
        return (x - ox, oy - y)
    # контур: сборка отрезков в замкнутую полилинию
    import gerber as G
    tracks = [G.Track(B(*p), B(*q), 0.1, "Profile", {}) for p, q in edge]
    g = G.Gerber()
    g.tracks = tracks
    loops = G.outline(g, tol=0.02)
    loop = max(loops, key=len)
    stack = []
    st = _get(setup, "stackup") if setup is not None else None
    for L in (_all(st, "layer") if st is not None else []):
        t = _get(L, "type")
        th = _get(L, "thickness")
        mt = _get(L, "material")
        stack.append({"name": L[1], "type": t[1] if t else "", "thickness": float(th[1]) if th else 0.0,
                      "material": mt[1] if mt else ""})
    out = {"stackup": stack, "outline": loop, "npth": {"holes": [], "slots": []}, "pth": {"holes": [], "slots": []}, "vias": [], "pegs": [],
           "comps": [], "origin": origin}
    for v in _all(tree, "via"):
        at, dr, sz = _get(v, "at"), _get(v, "drill"), _get(v, "size")
        out["vias"].append(B(*_xy(at)) + (float(dr[1]), float(sz[1]) if sz else 0.0))
    for fp in _all(tree, "footprint"):
        lib = fp[1]
        layer = _get(fp, "layer")[1]
        side = "bottom" if layer.startswith("B.") else "top"
        at = _get(fp, "at")
        fx, fy = float(at[1]), float(at[2])
        fa = math.radians(float(at[3])) if len(at) > 3 else 0.0
        ca, sa = math.cos(fa), math.sin(fa)

        def T(x, y, fx=fx, fy=fy, ca=ca, sa=sa):
            return B(fx + x * ca + y * sa, fy - x * sa + y * ca)
        props = {p[1]: p[2] for p in _all(fp, "property") if len(p) > 2}
        ref = props.get("Reference", "")
        attr = _get(fp, "attr")
        attrs = set(attr[1:]) if attr else set()
        fab = ("B.Fab" if side == "bottom" else "F.Fab")
        lines, circles = [], []
        for n in fp[1:]:
            if isinstance(n, list) and n and n[0].startswith("fp_") and _get(n, "layer") and _get(n, "layer")[1] == fab:
                s_, c_ = _shape_segs(n)
                lines += s_
                circles += c_
        pads = []
        pin1 = None
        for pd in _all(fp, "pad"):
            pat = _get(pd, "at")
            size = _get(pd, "size")
            drill = _get(pd, "drill")
            p = T(float(pat[1]), float(pat[2]))
            w, h = (float(size[1]), float(size[2])) if size else (0.5, 0.5)
            pads.append((p[0], p[1], w, h))
            if str(pd[1]) in ("1", "A1") and pin1 is None:
                pin1 = p
            if drill is not None:
                dd = [x for x in drill[1:] if not isinstance(x, list)]
                try:
                    d0 = float(dd[1]) if dd and dd[0] == "oval" else float(dd[0])
                except (ValueError, IndexError):
                    continue
                kind = pd[2]
                if "MountingHole" in lib:                    # крепёжные - отдельно (на СБ - с центровыми)
                    out["npth"]["holes"].append((p[0], p[1], d0))
                elif kind == "np_thru_hole":                 # фиксаторы соединителей и т.п.
                    out["pegs"].append((p[0], p[1], d0))
                else:
                    out["pth"]["holes"].append((p[0], p[1], d0, round(min(w, h), 2), round(max(w, h), 2)))
        if "MountingHole" in lib:
            continue
        local = {"lines": lines, "circles": circles, "pads": {}}
        body = K.place(local, T) if (lines or circles) else None
        how = "fab"
        if body is None and pads:
            body = K.box_from_pads(pads)
            how = "pads"
        if body is None:
            continue
        out["comps"].append({"ref": ref, "value": props.get("Value", ""), "pkg": lib.split(":")[-1], "lib": lib,
                             "side": side, "body": body, "pads": pads, "pin1": pin1, "how": how,
                             "dnp": "dnp" in attrs, "attr": attrs, "props": props, "err": 0.0})
    bb = (min(p[0] for p in loop), min(p[1] for p in loop), max(p[0] for p in loop), max(p[1] for p in loop))
    out["size"] = (bb[2] - bb[0], bb[3] - bb[1])
    out["bbox"] = bb
    return out
