# -*- coding: utf-8 -*-
"""МГТУ.758755.001 Плата печатная (ГОСТ 2.417-91) - A3, 2:1."""
import collections
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import eskd as E          # noqa: E402
import normcheck as N     # noqa: E402
from data import load     # noqa: E402

PEOPLE = {"Разраб.": "Евдокимов В.С.", "Пров.": "Руссо Д.Р."}
CODE = "МГТУ.758755.001"

# группы отверстий: (знак, подпись диаметра, площадка, металлизация)
GROUPS = [
    (0.30, "dot", "0,3", "0,6", "Да", "Переходные"),
    (0.95, "plus", "0,95", "1,7×1,95", "Да", ""),
    (1.00, "x", "1,0", "1,7; 1,7×2,0", "Да", ""),
    (1.10, "tri", "1,1", "2,0", "Да", ""),
    (1.30, "square", "1,3", "2,6", "Да", ""),
    (1.78, "diamond", "1,78", "2,78", "Да", ""),
]
SIGN_SIZE = {"dot": 1.0, "plus": 2.4, "x": 2.4, "tri": 2.4, "square": 2.6, "diamond": 3.0}


def slot_shape(sh, v, a, b, w, lw=E.LW_MAIN):
    """Паз (металлизированный): контур «стадион» в координатах модели."""
    import math
    (x1, y1), (x2, y2) = a, b
    r = w / 2
    if abs(x1 - x2) < 1e-6:                                  # вертикальный
        y0, y3 = min(y1, y2), max(y1, y2)
        v.line((x1 - r, y0), (x1 - r, y3), lw)
        v.line((x1 + r, y0), (x1 + r, y3), lw)
        v.arc(x1, y3, r, 0, 180, lw)
        v.arc(x1, y0, r, 180, 360, lw)
    else:
        raise NotImplementedError


def slot_sign(sh, c, L=3.0, w=1.4):
    """Знак паза в таблице - контур «стадион» (на листе)."""
    x, y = c
    r = w / 2
    sh.line((x - r, y - L / 2 + r), (x - r, y + L / 2 - r), E.LW_THIN, track=False)
    sh.line((x + r, y - L / 2 + r), (x + r, y + L / 2 - r), E.LW_THIN, track=False)
    sh.arc((x, y + L / 2 - r), r, 0, 180, E.LW_THIN, track=False)
    sh.arc((x, y - L / 2 + r), r, 180, 360, E.LW_THIN, track=False)


def build(out):
    d = load()
    k = 2.0
    sh = E.Sheet("A3", "Плата печатная", CODE, "Стеклотекстолит FR-4 1,6 мм", E.scale_str(k), "",
                 form="1", people=PEOPLE)
    ox, oy = 50.0, 88.0                                       # левый нижний угол платы на листе
    v = E.V(sh, ox, oy, k)
    # контур
    loop = d["outline"]
    sh.poly([v.p(*q) for q in loop[:-1]], E.LW_MAIN)
    # крепёжные отверстия (без металлизации) - в натуре, с центровыми
    mh = sorted(d["npth"]["holes"])
    for x, y, dd in mh:
        v.circle(x, y, dd / 2)
        v.cross(x, y, dd / 2, ext=2.0)
    # отверстия по группам - условными знаками
    cnt = collections.Counter()
    with sh.group("holes"):
        for x, y, dd in d["pth"]["holes"]:
            g = next(gr for gr in GROUPS if abs(gr[0] - dd) < 1e-3)
            E.hole_sign(sh, v.p(x, y), g[1], SIGN_SIZE[g[1]])
            cnt[g[0]] += 1
        for a, b, w in d["pth"]["slots"]:
            slot_shape(sh, v, a, b, w, E.LW_THIN)
    slots = collections.Counter(round(abs(a[1] - b[1]) + w, 2) for a, b, w in d["pth"]["slots"])

    # размеры
    W, H = 120.0, 92.0
    # снизу и слева: координаты крепёжных отверстий (10 мм от контура), габариты - дальше на 7 мм
    # координатный способ от баз - левой и нижней кромок (ГОСТ 2.307 п. 2.18): 10 мм от контура, шаг 7 мм
    v.dim((0, 2), (W, 2), -28, "120±0,2", tpos=0.5)
    v.dim((2, 0), (2, H), -28, "92±0,2", "v", tpos=0.5)
    (x1, y1), (x2, y2) = (mh[0][0], mh[0][1]), (mh[-1][0], mh[-1][1])      # (3,5; 3,4) и (116,5; 88,6)
    yt = max(y for _, y, _ in mh)
    xr = max(x for x, _, _ in mh)
    y0h = min(y for _, y, _ in mh)
    v.dim((0, 2), (x1, y0h), -14, "3,5", tpos=2.2)
    v.dim((0, 2), (xr, y0h), -21, "116,5", tpos=0.3)
    v.dim((2, 0), (x1, y0h), -14, "3,4", "v", tpos=2.2)
    v.dim((2, 0), (x1, yt), -21, "88,6", "v", tpos=0.3)
    top = v.p(0, H)[1]
    # крепёжные отверстия и скругления - выносками над платой
    sh.leader(v.p(x1 + 1.6 * 0.7071, yt + 1.6 * 0.7071), (v.p(x1, 0)[0] + 45, top + 7), "4 отв. ⌀3,2", arrow=True)   # ниже графы 26
    sh.leader(v.p(W - 2 + 2 * 0.7071, H - 2 + 2 * 0.7071), (v.p(W, 0)[0] - 14, top + 10), "R2", ha="right",
              arrow=True, under="4 угла")

    # таблица отверстий (справа сверху)
    tx, ty = 300.0, 268.0
    widths = [14, 22, 26, 22, 18]
    cols = ["Знак", "Диаметр\nотверстия", "Размер\nплощадки", "Металли-\nзация", "Коли-\nчество"]
    rows = []
    for g in GROUPS:
        rows.append(["", g[2], g[3], g[4], str(cnt[g[0]])])
    for L, pad in ((1.45, "0,95×1,95"), (1.65, "0,95×2,15")):
        rows.append(["", "паз 0,45×%s" % E.num(L), pad, "Да", str(slots[L])])
    rows.append(["—", "3,2", "—", "Нет", str(len(mh))])
    h, hh = 7.0, 12.0
    sh.table(tx, ty, cols, rows, widths, h=h, hh=hh, title="Таблица отверстий")
    with sh.group("holes_tab"):
        for i, g in enumerate(GROUPS):
            E.hole_sign(sh, (tx + 7, ty - hh - i * h - h / 2), g[1], SIGN_SIZE[g[1]])
        for j in range(2):
            slot_sign(sh, (tx + 7, ty - hh - (len(GROUPS) + j) * h - h / 2), L=3.2 if j == 0 else 3.6, w=1.2)

    tt = [
        "Плату изготовить по файлам фотошаблонов и сверловки комплекта изготовления от 22.11.2026; "
        "конфигурация проводящего рисунка, паяльной маски и маркировки - по этим файлам.",
        "Плата двусторонняя, толщина 1,6 мм, толщина медной фольги 35 мкм на слой. Плата изображена со "
        "стороны верхнего слоя проводников.",
        "Класс точности 4 по ГОСТ Р 53429-2009; наименьшие ширина проводника и зазор 0,2 мм.",
        "Предельные отклонения расположения осей отверстий и элементов проводящего рисунка - по "
        "ГОСТ Р 53429-2009 для класса точности 4. Начало координат - точка пересечения левой и нижней кромок.",
        "Диаметры металлизированных отверстий и ширина пазов указаны после металлизации; размеры площадок - "
        "справочные, форма площадок - по файлам фотошаблонов.",
        "Покрытие контактных площадок - иммерсионное золото.",
        "Маска паяльная зелёная с двух сторон; переходные отверстия закрыть маской с двух сторон.",
        "Маркировка белая с двух сторон.",
        "Электрический контроль 100 %.",
        "Остальные требования - по ГОСТ 23752-79.",
    ]
    sh.tnotes(tt, x=tx - 2, y=66, width=min(105, 415 - tx))
    probs = sh.check()
    lint = N.lint_sheet(sh) if hasattr(N, "lint_sheet") else []
    os.makedirs(out, exist_ok=True)
    base = os.path.join(out, CODE + " Плата печатная")
    sh.save(base + ".pdf", png=base + ".png", dpi=150)
    sh.to_dxf(base + ".dxf")
    return probs, lint, cnt, slots


if __name__ == "__main__":
    pr, li, cnt, sl = build(sys.argv[1] if len(sys.argv) > 1 else "/home/claude/meteo/out")
    print("check:", pr)
    print("lint:", li)
    print(dict(cnt), dict(sl))
