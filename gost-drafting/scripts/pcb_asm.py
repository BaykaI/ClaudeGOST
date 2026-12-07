# -*- coding: utf-8 -*-
"""Варианты установки элементов на сборочном чертеже платы (по образцу СБ, принятому проверяющим):
упрощённый вид сбоку элемента на плате в своём масштабе, галтели припоя, выноски «п.N» на пункты ТТ
(способ пайки), подпись «Вариант N (k:1)». Варианты перечисляют в ТТ: «Монтаж компонентов осуществлять
согласно ГОСТ Р МЭК 61192-1-2010: C1...C5 по варианту 1; ...».

    import pcb_asm as A
    A.variants_block(sh, x, y_top, width, [
        dict(kind="chip", size=(1.6, 0.8, 0.45), k=15, note="п.6"),        # 0603: длина, высота, вывод
        dict(kind="gull", size=(4.9, 1.5), k=5, note="п.6"),              # SOIC
        dict(kind="nolead", size=(3.5, 0.9), k=8, note="п.6"),            # QFN/DFN
        dict(kind="can", size=(6.6, 7.7), k=3, note="п.6"),               # электролит SMD
        dict(kind="tht", size=(2.54, 8.5), k=4, note="п.5"),              # штыревой соединитель
    ])

Масштаб варианта k выбирают из ряда ГОСТ 2.302 (2:1, 2,5:1, 4:1, 5:1, 10:1, 15:1, 20:1, 25:1 ...).
Все линии одного варианта - одна группа check(); галтели - зачернённые треугольники (знак пайки)."""
import math

import eskd as E

T_PCB = 1.6          # толщина платы, мм (на эскизе варианта - условно, с обрывом)


def _board(sh, x0, x1, y, t, with_hole=None):
    """Участок платы: верх y, толщина t (лист), обрывы волнистой линией по краям; with_hole=(xc, d) - отверстие."""
    if with_hole:
        xc, d = with_hole
        for a, b in ((x0, xc - d / 2), (xc + d / 2, x1)):
            sh.line((a, y), (b, y), E.LW_MAIN)
            sh.line((a, y - t), (b, y - t), E.LW_MAIN)
        sh.line((xc - d / 2, y), (xc - d / 2, y - t), E.LW_MAIN)
        sh.line((xc + d / 2, y), (xc + d / 2, y - t), E.LW_MAIN)
    else:
        sh.line((x0, y), (x1, y), E.LW_MAIN)
        sh.line((x0, y - t), (x1, y - t), E.LW_MAIN)
    sh.wave((x0, y), (x0, y - t))
    sh.wave((x1, y), (x1, y - t))


def _fillet(sh, p_top, p_foot, outward):
    """Галтель: треугольник от точки на выводе p_top до площадки p_foot (наружу по outward = ±1)."""
    tri = [p_top, p_foot, (p_foot[0] + outward * abs(p_top[1] - p_foot[1]) * 0.9, p_foot[1])]
    sh.poly(tri, E.LW_THIN, fill="k", track=False)
    sh.solid(tri)
    return tri


def mount_variant(sh, x, y, kind, size, k, n, note="п.6", t=T_PCB):
    """Эскиз варианта установки: (x, y) - центр верхней поверхности платы на листе. Возвращает габарит
    (x0, y0, x1, y1) на листе вместе с подписью и выносками."""
    fills = []
    with sh.group("ugo"):
        if kind == "chip":                                         # чип R/C/L: торцевые выводы
            L, H, term = size
            a, h, tt = L * k / 2, H * k, term * k
            sh.rect(x - a, y, 2 * a, h, E.LW_MAIN)
            sh.line((x - a + tt, y), (x - a + tt, y + h), E.LW_THIN)
            sh.line((x + a - tt, y), (x + a - tt, y + h), E.LW_THIN)
            half = a * 1.9
            _board(sh, x - half, x + half, y, t * k if t * k < 6 else 6)
            fills += [_fillet(sh, (x - a, y + h * 0.65), (x - a, y), -1),
                      _fillet(sh, (x + a, y + h * 0.65), (x + a, y), 1)]
        elif kind == "gull":                                       # SOIC, SOT, QFP: выводы типа «крыло чайки»
            L, H = size
            a, h, so = L * k / 2, H * k, 0.12 * k
            sh.rect(x - a * 0.7, y + so, 1.4 * a, h, E.LW_MAIN)
            for s in (-1, 1):
                xb = x + s * a * 0.7
                ym = y + so + h * 0.45
                lead = [(xb, ym), (xb + s * a * 0.12, ym), (xb + s * a * 0.2, y + 0.06 * k),
                        (xb + s * a * 0.36, y + 0.06 * k)]
                sh.poly(lead, E.LW_MAIN, closed=False)
                fills.append(_fillet(sh, (xb + s * a * 0.24, y + 0.35 * k), (xb + s * a * 0.36, y), s))
            half = a * 1.6
            _board(sh, x - half, x + half, y, min(t * k, 6))
        elif kind == "nolead":                                     # QFN, DFN, SOD-882: выводы под корпусом
            L, H = size
            a, h = L * k / 2, H * k
            sh.rect(x - a, y + 0.03 * k, 2 * a, h, E.LW_MAIN)
            fills += [_fillet(sh, (x - a, y + h * 0.3), (x - a, y), -1),
                      _fillet(sh, (x + a, y + h * 0.3), (x + a, y), 1)]
            half = a * 1.8
            _board(sh, x - half, x + half, y, min(t * k, 6))
        elif kind == "can":                                        # электролит SMD: колодка + цилиндр
            D, H = size
            a, h, base = D * k / 2, H * k, 0.5 * k
            sh.rect(x - a * 1.03, y + 0.1 * k, 2.06 * a, base, E.LW_MAIN)
            sh.rect(x - a, y + 0.1 * k + base, 2 * a, h - base, E.LW_MAIN)
            for s in (-1, 1):
                sh.line((x + s * a * 0.55, y + 0.1 * k), (x + s * a * 1.15, y + 0.1 * k), E.LW_MAIN)
                fills.append(_fillet(sh, (x + s * a * 1.05, y + 0.25 * k), (x + s * a * 1.15, y), s))
            half = a * 1.6
            _board(sh, x - half, x + half, y, min(t * k, 6))
        elif kind == "tht":                                        # штыревой вывод сквозь плату
            P, H = size                                            # P - шаг/ширина корпуса, H - высота над платой
            tb = min(t * k, 8)
            pin = 0.64 * k
            hole = 1.0 * k
            body_h = min(H * k, 30)
            sh.rect(x - P * k / 2, y, P * k, min(2.5 * k, body_h * 0.3), E.LW_MAIN)   # изолятор
            sh.rect(x - pin / 2, y - tb - 0.8 * k, pin, body_h + tb + 0.8 * k, E.LW_MAIN)
            half = max(P * k, hole * 2.2)
            _board(sh, x - half, x + half, y, tb, with_hole=(x, hole))
            for s in (-1, 1):
                fills.append(_fillet(sh, (x + s * pin / 2, y - tb - 0.6 * k), (x + s * hole / 2, y - tb), s))
        else:
            raise ValueError(kind)
        # выноски на галтели с номером пункта ТТ (на полках)
        boxes = []
        for i, tri in enumerate(fills[:2]):
            cx = sum(p[0] for p in tri) / 3
            cy = sum(p[1] for p in tri) / 3
            s = -1 if cx < x else 1
            down = kind == "tht"
            pos = (cx + s * 7, cy + (-7 if down else 7))
            sh._kind = "leader"
            sh.line((cx, cy), pos, E.LW_THIN)
            w = E.tw(note, E.S35) + 2
            sh._kind = "shelf"
            sh.line(pos, (pos[0] + s * w, pos[1]), E.LW_THIN)
            sh.text(pos[0] + s * w / 2, pos[1] + 0.8, note, va="bottom", size=E.S35)
            boxes.append((min(pos[0], pos[0] + s * w), pos[1], max(pos[0], pos[0] + s * w), pos[1] + 5))
    # подпись варианта
    top = max([y + (size[1] * k if kind != "tht" else min(size[1] * k, 30))] + [b[3] for b in boxes]) + 3
    E.view_label(sh, x, top + 2, "Вариант %d" % n, scale=E.scale_str(k))
    xs = [b[0] for b in boxes] + [b[2] for b in boxes]
    return (min(xs + [x - 10]), y - 12, max(xs + [x + 10]), top + 6)


def variants_block(sh, x, y_top, width, items, gap=8.0):
    """Ряды вариантов слева направо, перенос по ширине; items - dict(kind, size, k, note). Нумерация с 1."""
    cx, cy = x, y_top
    row_h = 0.0
    out = []
    for n, it in enumerate(items, 1):
        est_w = _estimate_w(it)
        if cx + est_w > x + width and cx > x:
            cx, cy = x, cy - row_h - gap
            row_h = 0.0
        est_h = _estimate_h(it)
        bb = mount_variant(sh, cx + est_w / 2, cy - est_h, it["kind"], it["size"], it["k"], n, it.get("note", "п.6"))
        out.append(bb)
        row_h = max(row_h, est_h + 12)
        cx += est_w + gap
    return out


def _estimate_w(it):
    k, s = it["k"], it["size"]
    core = {"chip": s[0] * 1.9, "gull": s[0] * 0.8 * 2, "nolead": s[0] * 1.8, "can": s[0] * 0.8 * 2,
            "tht": max(s[0], 2.2)}[it["kind"]] * k
    return core + 2 * (7 + E.tw(it.get("note", "п.6"), E.S35) + 2)


def _estimate_h(it):
    k, s = it["k"], it["size"]
    h = (min(s[1] * k, 30) if it["kind"] == "tht" else s[1] * k)
    return h + 16


# ============================================================================ сборочный чертёж платы: виды сторон
# Общие параметры вида (задаются configure()): масштаб K, габарит платы W×H (мм), масштаб выносных элементов DK.
W, H, DK = 100.0, 100.0, 4.0


ROT = 0


def configure(k=2.0, w=100.0, h=100.0, dk=4.0, rot=0):
    """k - масштаб видов; w, h - габарит платы по X и Y (мм); dk - масштаб выносных элементов;
    rot = 0 | -90 - поворот изображения платы на листе (-90: ось X платы - вниз, Y - вправо, лист «книжный»)."""
    global K, W, H, DK, ROT
    K, W, H, DK, ROT = k, w, h, dk, rot


def view_size():
    """Габарит изображения платы на листе (ширина, высота) с учётом поворота."""
    return (H * K, W * K) if ROT == -90 else (W * K, H * K)


K = 2.0
TS = E.S25                 # шрифт позиционных обозначений 2,5 мм
TH = 2.5


def tf(side, ox, oy):
    """Координаты платы -> лист; нижняя сторона - вид снизу (зеркально по X)."""
    if ROT == -90:
        if side == "top":
            return lambda x, y: (ox + K * y, oy + K * (W - x))
        return lambda x, y: (ox + K * (H - y), oy + K * (W - x))
    if side == "top":
        return lambda x, y: (ox + K * x, oy + K * y)
    return lambda x, y: (ox + K * (W - x), oy + K * y)


def rect_overlap(a, b, m=0.0):
    return a[0] - m < b[2] and b[0] - m < a[2] and a[1] - m < b[3] and b[1] - m < a[3]


class Placer:
    """Расстановка обозначений: рядом с корпусом без выноски, иначе - с выноской (точка на корпусе)."""

    def __init__(self, bodies, segs, area, inner=None, inside=None):
        self.inside = inside          # доп. условие на прямоугольник надписи (внутри выносного элемента)
        self.bodies = bodies          # {ref: (x0, y0, x1, y1)}
        self.inner = inner or {}      # {ref: [(p, q)]} - внутренние линии корпуса (винты клеммника, знаки)
        self.segs = segs              # линии, которые надпись не должна задевать (контур платы, отверстия)
        self.labels = {}              # ref -> rect
        self.leaders = []             # (p, q, ref)
        self.area = area

    def unambiguous(self, r, ref, own=0.9, other=2.2):
        """Надпись без выноски должна однозначно относиться к своему корпусу: чужие корпуса - дальше."""
        def dist(a, b):
            dx = max(b[0] - a[2], a[0] - b[2], 0)
            dy = max(b[1] - a[3], a[1] - b[3], 0)
            return math.hypot(dx, dy)
        d0 = dist(r, self.bodies[ref])
        return all(dist(r, b) >= max(other, d0 + 1.3) for k, b in self.bodies.items() if k != ref)

    def free(self, r, ref, gap=0.7):
        if not (self.area[0] <= r[0] and r[2] <= self.area[2] and self.area[1] <= r[1] and r[3] <= self.area[3]):
            return False
        if self.inside and not self.inside(r):
            return False
        for k, b in self.bodies.items():
            if k != ref and rect_overlap(r, b, gap):
                return False
        for k, b in self.labels.items():
            if rect_overlap(r, b, 0.9):
                return False
        for p, q in self.segs:
            if E._seg_box(p, q, r[0] - gap, r[1] - gap, r[2] + gap, r[3] + gap) is not None:
                return False
        for p, q, k in self.leaders:
            if E._seg_box(p, q, r[0] - gap, r[1] - gap, r[2] + gap, r[3] + gap) is not None:
                return False
        return True

    def leader_ok(self, p, q, ref):
        for k, b in self.bodies.items():
            if k != ref and E._seg_box(p, q, b[0] - 0.4, b[1] - 0.4, b[2] + 0.4, b[3] + 0.4) is not None:
                return False
        for k, b in self.labels.items():
            if E._seg_box(p, q, b[0] - 0.5, b[1] - 0.5, b[2] + 0.5, b[3] + 0.5) is not None:
                return False
        for a, b, k in self.leaders:
            if E._cross(p, q, a, b) or math.hypot(p[0] - a[0], p[1] - a[1]) < 0.8:
                return False
        n = sum(1 for a, b in self.segs if E._cross(p, q, a, b))
        return n == 0

    def place(self, ref, w):
        b = self.bodies[ref]
        bw, bh = b[2] - b[0], b[3] - b[1]
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        h = TH
        if bw >= w + 1.2 and bh >= h + 1.2:                                   # внутри корпуса
            for dx, dy in ((0, 0), (0, 0.3), (0, -0.3), (-0.3, 0), (0.3, 0), (0, 0.15), (0, -0.15)):
                x = cx + dx * (bw - w) - w / 2
                y = cy + dy * (bh - h) - h / 2
                r = (x, y, x + w, y + h)
                if r[0] < b[0] + 0.6 or r[2] > b[2] - 0.6 or r[1] < b[1] + 0.6 or r[3] > b[3] - 0.6:
                    continue
                if all(E._seg_box(p, q, r[0] - 0.5, r[1] - 0.5, r[2] + 0.5, r[3] + 0.5) is None
                       for p, q in self.inner.get(ref, [])):
                    self.labels[ref] = r
                    return ("in", r, None)
        g = 0.9
        cands = [((cx - w / 2, b[3] + g), 0), ((cx - w / 2, b[1] - g - h), 0),
                 ((b[2] + g, cy - h / 2), 0), ((b[0] - g - w, cy - h / 2), 0),
                 ((b[2] + g, b[3] + g), 0.5), ((b[0] - g - w, b[3] + g), 0.5),
                 ((b[2] + g, b[1] - g - h), 0.5), ((b[0] - g - w, b[1] - g - h), 0.5),
                 ((b[0], b[3] + g), 0.3), ((b[2] - w, b[3] + g), 0.3), ((b[0], b[1] - g - h), 0.3),
                 ((b[2] - w, b[1] - g - h), 0.3)]
        for (x, y), pen in sorted(cands, key=lambda c: c[1]):
            r = (x, y, x + w, y + h)
            if self.free(r, ref) and self.unambiguous(r, ref):
                self.labels[ref] = r
                return ("adj", r, None)
        best = None
        for d in (3.0, 4.5, 6.0, 8.0, 10.0, 12.5, 15.0, 18.0, 22.0, 26.0, 30.0, 35.0, 40.0):
            for i in range(36):
                a = math.radians(10 * i)
                ux, uy = math.cos(a), math.sin(a)
                ex = cx + ux * (bw / 2 + d)
                ey = cy + uy * (bh / 2 + d)
                # надпись - концом к выноске
                x = ex if ux >= 0.3 else (ex - w if ux <= -0.3 else ex - w / 2)
                y = ey if uy >= 0.3 else (ey - h if uy <= -0.3 else ey - h / 2)
                r = (x, y, x + w, y + h)
                if not self.free(r, ref, gap=1.0):
                    continue
                q = (min(max(cx, r[0]), r[2]), min(max(cy, r[1]), r[3]))       # ближайшая точка надписи
                q = (q[0] - 0.6 * ux, q[1] - 0.6 * uy)
                p = (cx, cy)
                if not self.leader_ok(p, q, ref):
                    continue
                L = math.hypot(q[0] - p[0], q[1] - p[1])
                if best is None or L < best[0]:
                    best = (L, r, (p, q))
            if best:
                break
        if best:
            self.labels[ref] = best[1]
            self.leaders.append((best[2][0], best[2][1], ref))
            return ("lead", best[1], best[2])
        return None


def circle_pts(c, r, n=72, wavy=0.0, wl=9.0):
    """Окружность; wavy - амплитуда волнистой линии обрыва (мм листа), wl - длина волны."""
    f = max(6, round(2 * math.pi * r / wl))
    n = max(n, f * 12)
    return [(c[0] + (r + wavy * math.sin(f * 2 * math.pi * t / n)) * math.cos(2 * math.pi * t / n),
             c[1] + (r + wavy * math.sin(f * 2 * math.pi * t / n)) * math.sin(2 * math.pi * t / n)) for t in range(n + 1)]


def clip_seg(p, q, c, r):
    """Часть отрезка pq внутри окружности (c, r) или None."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    fx, fy = p[0] - c[0], p[1] - c[1]
    a = dx * dx + dy * dy
    if a < 1e-12:
        return None
    b = 2 * (fx * dx + fy * dy)
    cc = fx * fx + fy * fy - r * r
    disc = b * b - 4 * a * cc
    if disc <= 0:
        return None
    sq = math.sqrt(disc)
    t0, t1 = max(0.0, (-b - sq) / (2 * a)), min(1.0, (-b + sq) / (2 * a))
    if t0 >= t1:
        return None
    return (p[0] + dx * t0, p[1] + dy * t0), (p[0] + dx * t1, p[1] + dy * t1)


def draw_side(sh, d, side, ox, oy, area, extra_segs=(), details=()):
    """details: [(буква, центр на плате (x, y), радиус на плате, позиция буквы на листе)] - зоны выносных
    элементов: в них позиционные обозначения на этом виде не ставят (они - на выносном элементе)."""
    T = tf(side, ox, oy)
    # плата
    sh.poly([T(*q) for q in d["outline"][:-1]], E.LW_MAIN)
    holes = []
    for x, y, dd in d["npth"]["holes"]:
        c = T(x, y)
        sh.circle(c, dd / 2 * K, E.LW_MAIN)
        sh.cross(c, dd / 2 * K, 2.0)
        holes.append((c, dd / 2 * K))
    comps = [c for c in d["comps"] if c["side"] == side]
    bodies, geo, inner_all = {}, {}, {}
    for c in comps:
        b = c["body"]
        segs = [(T(*p), T(*q)) for p, q in b["outer"]]
        inner = [(T(*p), T(*q)) for p, q in b["inner"]]
        circ = [(T(*cc), r * K) for cc, r in b["circles"]]
        if c["pkg"].startswith(("D_", "Nexperia_CFP3", "LED_")):
            inner = []                                     # знак диода внутри корпуса - заменяется полосой катода
        xs = [p[0] for s in segs for p in s] + [cc[0] + s * r for cc, r in circ for s in (-1, 1)]
        ys = [p[1] for s in segs for p in s] + [cc[1] + s * r for cc, r in circ for s in (-1, 1)]
        bodies[c["ref"]] = (min(xs), min(ys), max(xs), max(ys))
        geo[c["ref"]] = (segs, inner, circ)
        polys = list(inner)
        for cc, r in circ:
            pts = [(cc[0] + r * math.cos(t / 12 * math.pi), cc[1] + r * math.sin(t / 12 * math.pi)) for t in range(25)]
            polys += list(zip(pts, pts[1:]))
        inner_all[c["ref"]] = polys
    outline_segs = [(T(*p), T(*q)) for p, q in zip(d["outline"], d["outline"][1:])]
    hole_segs = []
    for (cx, cy), r in holes:
        pts = [(cx + (r + 2) * math.cos(t / 8 * math.pi), cy + (r + 2) * math.sin(t / 8 * math.pi)) for t in range(17)]
        hole_segs += list(zip(pts, pts[1:]))
    det_segs, skip = [], set()
    det_labels = {}
    details = list(details)
    for n_, (letter, cb, rb, lpos) in enumerate(details):
        cs = T(*cb)
        if lpos is None:                                   # буква выносного элемента - в свободное место
            best = None
            for dist in (8, 11, 14, 18):
                for ang in range(0, 360, 15):
                    an = math.radians(ang)
                    a = (cs[0] + rb * K * math.cos(an), cs[1] + rb * K * math.sin(an))
                    lp = (cs[0] + (rb * K + dist) * math.cos(an), cs[1] + (rb * K + dist) * math.sin(an))
                    sg = 1 if lp[0] >= cs[0] else -1
                    rect = (min(lp[0], lp[0] + 6 * sg) - 1, lp[1] - 1, max(lp[0], lp[0] + 6 * sg) + 1, lp[1] + 7)
                    ok = rect[0] > area[0] and rect[2] < area[2] and rect[1] > area[1] and rect[3] < area[3]
                    ok = ok and all(not rect_overlap(rect, b, 0.8) and
                                    E._seg_box(a, lp, b[0] - 0.4, b[1] - 0.4, b[2] + 0.4, b[3] + 0.4) is None
                                    for b in bodies.values())
                    ok = ok and all(E._seg_box(p, q, *rect) is None and not E._cross(a, lp, p, q)
                                    for p, q in outline_segs + hole_segs + det_segs)
                    ok = ok and all(not rect_overlap(rect, r2, 0.8) for r2 in det_labels.values())
                    if ok:
                        best = lp
                        break
                if best:
                    break
            lpos = best
            details[n_] = (letter, cb, rb, lpos)
        pts = circle_pts(cs, rb * K)
        det_segs += list(zip(pts, pts[1:]))
        an = math.atan2(lpos[1] - cs[1], lpos[0] - cs[0])
        a = (cs[0] + rb * K * math.cos(an), cs[1] + rb * K * math.sin(an))
        sg = 1 if lpos[0] >= cs[0] else -1
        det_segs += [(a, lpos), (lpos, (lpos[0] + 6 * sg, lpos[1]))]
        det_labels["__" + letter] = (min(lpos[0], lpos[0] + 6 * sg), lpos[1], max(lpos[0], lpos[0] + 6 * sg),
                                     lpos[1] + 6)
        for ref, b in bodies.items():                          # то же условие, что в draw_detail (корпус целиком)
            if all(math.hypot(x - cs[0], y - cs[1]) < (rb - 0.6 / DK) * K
                   for x, y in ((b[0], b[1]), (b[2], b[3]), (b[0], b[3]), (b[2], b[1]))):
                skip.add(ref)
    pl = Placer({k: v for k, v in bodies.items()}, outline_segs + hole_segs + list(extra_segs) + det_segs, area,
                inner_all)
    pl.labels.update(det_labels)
    # порядок: сначала элементы в тесноте (больше соседей рядом)
    def crowd(ref):
        b = bodies[ref]
        return -sum(1 for k, o in bodies.items() if k != ref and rect_overlap(b, o, 6))
    order = sorted(bodies, key=lambda r: (crowd(r), r))
    res = {}
    for ref in order:
        if ref not in skip:
            res[ref] = pl.place(ref, E.tw(ref, TS))
    fails = [r for r, v in res.items() if v is None]
    for letter, cb, rb, lpos in details:
        E.detail_circle(sh, T(*cb), rb * K, letter, lpos)
    # рисование элементов
    for c in comps:
        ref = c["ref"]
        segs, inner, circ = geo[ref]
        with sh.group("ugo"):
            b = bodies[ref]
            sh.box(*b, name="элемент " + ref)
            for p, q in segs:
                sh.line(p, q, E.LW_MAIN)
            for p, q in inner:
                sh.line(p, q, E.LW_THIN)
            for cc, r in circ:
                sh.circle(cc, r, E.LW_THIN)
            # ключи для условных контуров (без F.Fab): катод/вывод 1
            if c["pin1"] is not None and len(c["pads"]) >= 2 and (
                    c["how"].startswith("pads") or c["pkg"].startswith(("D_", "Nexperia_CFP3", "LED_"))):
                p1 = T(*c["pin1"])
                bx = bodies[ref]
                if c["pkg"].startswith(("D_", "Nexperia_CFP3", "LED_")):            # полоса - сторона катода
                    horiz = (bx[2] - bx[0]) >= (bx[3] - bx[1])
                    if horiz:
                        x = bx[0] + 0.25 * (bx[2] - bx[0]) if p1[0] < (bx[0] + bx[2]) / 2 else \
                            bx[2] - 0.25 * (bx[2] - bx[0])
                        sh.line((x, bx[1]), (x, bx[3]), E.LW_MAIN)
                    else:
                        y = bx[1] + 0.25 * (bx[3] - bx[1]) if p1[1] < (bx[1] + bx[3]) / 2 else \
                            bx[3] - 0.25 * (bx[3] - bx[1])
                        sh.line((bx[0], y), (bx[2], y), E.LW_MAIN)
                elif c["pkg"].startswith(("SOT", "TI_")):
                    qx = bx[0] + 0.8 if p1[0] < (bx[0] + bx[2]) / 2 else bx[2] - 0.8
                    qy = bx[1] + 0.8 if p1[1] < (bx[1] + bx[3]) / 2 else bx[3] - 0.8
                    sh.dot((qx, qy), 0.35)
            v = res.get(ref)
            if v is None:
                continue
            kind, r, ld = v
            if ld:
                sh._kind = "leader"
                sh.line(ld[0], ld[1], E.LW_THIN)
                sh.dot(ld[0], 0.35)
                sh._kind = None
            sh.text((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, ref, size=TS)
    return fails, res, bodies, skip


def draw_detail(sh, d, side, cb, rb, k, cs, letter):
    """Выносной элемент: участок стороны side вокруг cb (радиус rb на плате) в масштабе k с центром cs на листе.
    Обозначения - только у корпусов, целиком попавших в элемент (остальные подписаны на основном виде)."""
    def Td(x, y):
        return (cs[0] + k * (x - cb[0]), cs[1] + k * (y - cb[1]))
    R_ = rb * k
    rc = R_ - 0.6
    with sh.group("detail"):
        sh.poly(circle_pts(cs, R_, n=144, wavy=0.7)[:-1], E.LW_THIN)        # граница - тонкая волнистая
    outl = [(Td(*p), Td(*q)) for p, q in zip(d["outline"], d["outline"][1:])]
    for p, q in outl:
        cl = clip_seg(p, q, cs, rc)
        if cl:
            sh.line(cl[0], cl[1], E.LW_MAIN)
    items = []
    for c in d["comps"]:
        if c["side"] != side:
            continue
        b = c["body"]
        segs = [(Td(*p), Td(*q)) for p, q in b["outer"]]
        diode = c["pkg"].startswith(("D_", "Nexperia_CFP3", "LED_"))
        inner = [] if diode else [(Td(*p), Td(*q)) for p, q in b["inner"]]
        xs = [p[0] for s_ in segs for p in s_]
        ys = [p[1] for s_ in segs for p in s_]
        bb = (min(xs), min(ys), max(xs), max(ys))
        cen = ((bb[0] + bb[2]) / 2, (bb[1] + bb[3]) / 2)
        if math.hypot(cen[0] - cs[0], cen[1] - cs[1]) > R_ + 40:
            continue
        full = all(math.hypot(px - cs[0], py - cs[1]) < rc for px, py in ((bb[0], bb[1]), (bb[2], bb[3]),
                                                                         (bb[0], bb[3]), (bb[2], bb[1])))
        keys = []
        if full and c["pin1"] is not None:
            p1 = Td(*c["pin1"])
            if diode:
                if (bb[2] - bb[0]) >= (bb[3] - bb[1]):
                    x = bb[0] + 0.25 * (bb[2] - bb[0]) if p1[0] < cen[0] else bb[2] - 0.25 * (bb[2] - bb[0])
                    keys.append(("line", (x, bb[1]), (x, bb[3])))
                else:
                    y = bb[1] + 0.25 * (bb[3] - bb[1]) if p1[1] < cen[1] else bb[3] - 0.25 * (bb[3] - bb[1])
                    keys.append(("line", (bb[0], y), (bb[2], y)))
            elif c["how"].startswith("pads") and c["pkg"].startswith(("SOT", "TI_")):
                q = (bb[0] + 1.2 if p1[0] < cen[0] else bb[2] - 1.2, bb[1] + 1.2 if p1[1] < cen[1] else bb[3] - 1.2)
                keys.append(("dot", q))
        obst = list(inner) + [(a[1], a[2]) for a in keys if a[0] == "line"] + \
            [((a[1][0] - 0.6, a[1][1]), (a[1][0] + 0.6, a[1][1])) for a in keys if a[0] == "dot"]
        items.append((c, segs, inner, bb, full, keys, obst))
    bodies = {it[0]["ref"]: it[3] for it in items if it[4]}
    inner_all = {it[0]["ref"]: it[6] for it in items if it[4]}
    # контуры частично попавших корпусов - тоже препятствия для надписей
    part = [s_ for it in items if not it[4] for s_ in it[1]]
    pts = circle_pts(cs, R_ - 0.2, n=144, wavy=0.7)

    def inside(r):
        return all(math.hypot(x - cs[0], y - cs[1]) < R_ - 1.5 for x, y in ((r[0], r[1]), (r[2], r[3]), (r[0], r[3]),
                                                                          (r[2], r[1])))
    pl = Placer(bodies, list(zip(pts, pts[1:])) + outl + part, (cs[0] - R_, cs[1] - R_, cs[0] + R_, cs[1] + R_),
                inner_all, inside)
    res = {}
    for ref in sorted(bodies):
        res[ref] = pl.place(ref, E.tw(ref, TS))
    for c, segs, inner, bb, full, keys, obst in items:
        with sh.group("ugo"):
            if full:
                sh.box(*bb, name="элемент " + c["ref"])
            for p, q in segs:
                cl = clip_seg(p, q, cs, rc)
                if cl:
                    sh.line(cl[0], cl[1], E.LW_MAIN, track=full)
            for p, q in inner:
                cl = clip_seg(p, q, cs, rc)
                if cl:
                    sh.line(cl[0], cl[1], E.LW_THIN, track=full)
            for kk in keys:
                if kk[0] == "line":
                    sh.line(kk[1], kk[2], E.LW_MAIN)
                else:
                    with sh.group("key"):
                        sh.dot(kk[1], 0.5)
            v = res.get(c["ref"])
            if v:
                kind, r, ld = v
                if ld:
                    sh._kind = "leader"
                    sh.line(ld[0], ld[1], E.LW_THIN)
                    sh.dot(ld[0], 0.35)
                    sh._kind = None
                sh.text((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, c["ref"], size=TS)
    E.view_label(sh, cs[0], cs[1] + R_ + 6, letter, scale=E.scale_str(k))
    return [r for r, v in res.items() if v is None], sorted(bodies)




# ============================================================================ структура МПП (разрез и таблица слоёв)
def stack_layers(stackup):
    """Конструктивные слои (маска, медь, диэлектрик) сверху вниз с номерами №1...№n."""
    out = []
    for L in stackup:
        t = L["type"].lower()
        if "mask" in t:
            kind = "mask"
        elif t == "copper":
            kind = "cu"
        elif t in ("core", "prepreg") or "dielectric" in L["name"]:
            kind = "diel"
        else:
            continue                                   # маркировка и паста в структуру не входят
        out.append(dict(L, kind=kind, n=len(out) + 1))
    return out


def stackup_section(sh, x, y_top, w, layers, title="А-А", min_t=1.6, k_diel=20.0, mat_pos=None):
    """Разрез МПП (условно, толщины не в масштабе): медь - зачернена, маска - тонкая полоса, диэлектрик -
    штриховка сеткой (ГОСТ 2.306, неметаллические материалы). Слева - выноски №n, справа - позиции материалов
    по спецификации (mat_pos: {имя слоя диэлектрика: поз.}). Возвращает нижнюю координату."""
    E.view_label(sh, x + w / 2, y_top + 8, title)
    y = y_top
    rows = []
    for L in layers:
        if L["kind"] == "diel":
            h = max(L["thickness"] * k_diel, 6.0)
        elif L["kind"] == "cu":
            h = min_t
        else:
            h = min_t * 0.7
        rows.append((L, y, y - h))
        y -= h
    with sh.group("ugo"):
        sh.box(x, y, x + w, y_top, "разрез МПП")
        for L, a, b in rows:
            pts = [(x, b), (x + w, b), (x + w, a), (x, a)]
            if L["kind"] == "cu":
                sh.poly(pts, E.LW_THIN, fill="k", track=False)
            else:
                sh.poly(pts, E.LW_MAIN if L["kind"] == "diel" else E.LW_THIN, track=False)
                if L["kind"] == "diel":
                    sh.hatch([pts], step=2.5, angle=45, track=False)
                    sh.hatch([pts], step=2.5, angle=135, track=False)
    # выноски
    ys = [(a + b) / 2 for _, a, b in rows]
    n = len(rows)
    for i, (L, a, b) in enumerate(rows):
        ty = y_top + 4 - (y_top + 4 - (y - 4)) * i / max(n - 1, 1)
        sh.leader((x, ys[i]), (x - 16, ty), "№%d" % L["n"], ha="right", arrow=True)
    if mat_pos:
        done = set()
        for L, a, b in rows:
            p = mat_pos.get(L["name"])
            if p and p not in done:
                done.add(p)
        k_ = 0
        for L, a, b in rows:
            p = mat_pos.get(L["name"])
            if p:
                sh.leader((x + w, (a + b) / 2), (x + w + 12, (a + b) / 2 + 3), str(p), arrow=True)
                k_ += 1
    return y


def stackup_table(sh, x, y, layers, files, materials):
    """Таблица слоёв МПП: № | слой | файл фотошаблона | толщина, мм | материал. files: {имя слоя KiCad: имя
    файла}, materials: {имя слоя: текст}. Возвращает нижнюю координату."""
    names = {"mask": "Паяльная маска", "cu": "Проводящий", "diel": "Диэлектрический"}
    rows = []
    for L in layers:
        rows.append(["%d" % L["n"], names[L["kind"]], files.get(L["name"], "-"),
                     E.num(L["thickness"]) if L["thickness"] else "-", materials.get(L["name"], "-")])
    return sh.table(x, y, ["№", "Слой", "Файл фотошаблона", "Толщина,\nмм", "Материал"], rows,
                    [10, 32, 62, 20, 60], h=7, hh=12, title="Таблица 1 - Структура платы")
