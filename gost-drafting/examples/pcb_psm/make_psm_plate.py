# -*- coding: utf-8 -*-
"""Плата узла коммутации РВНЕ.758755.001 - четырёхслойная (МПП), поэтому по ГОСТ 2.417-91 п. 5 - сборочный
чертёж; материалы слоёв - в спецификации, раздел «Материалы». Лист 1 - плата с отверстиями (условные знаки,
таблица), размеры, допуск расположения крепёжных отверстий; лист 2 - структура (разрез А-А) и таблица слоёв.
Проверка скилла на образце MALT SYSTEM (РВНЕ.758755.001 СБ, КОМПАС)."""
import argparse
import collections
import os
import sys

from matplotlib.backends.backend_pdf import PdfPages

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import eskd as E          # noqa: E402
import normcheck as N     # noqa: E402
import kicad_pcb as P     # noqa: E402
import pcb_asm as A       # noqa: E402

CODE = "РВНЕ.758755.001"
TITLE = "Плата узла коммутации\nСборочный чертёж"
PEOPLE = {"Разраб.": "Соломонов К.Д.", "Пров.": "Белкин М.А.", "Утв.": "Боннет Я.В."}
ORG = "MALT SYSTEM"
PROJ = "power_switch_module"
SIGN = {0.3: ("dot", 1.0), 0.9: ("plus", 2.4), 1.0: ("x", 2.4), 1.8: ("tri", 3.0)}


def build(pcb, out):
    d = P.load_board(pcb)
    W, H = d["size"]
    k = 2.0
    os.makedirs(out, exist_ok=True)
    base = os.path.join(out, CODE + "СБ Сборочный чертёж")
    rep = {}
    with PdfPages(base + ".pdf") as pdf:
        sh = E.Sheet("A3", TITLE, CODE + "СБ", "", E.scale_str(k), "", form="1", sheet="1", sheets="2",
                     people=PEOPLE, org=ORG, doc="drawing")
        ox, oy = 70.0, 130.0
        v = E.V(sh, ox, oy, k)
        sh.poly([v.p(*q) for q in d["outline"][:-1]], E.LW_MAIN)
        cnt = collections.Counter()
        with sh.group("holes"):
            for x, y, dd, sz in d["vias"]:
                E.hole_sign(sh, v.p(x, y), *SIGN[0.3])
                cnt[(0.3, E.num(sz), "Да")] += 1
            for x, y, dd, a, b in d["pth"]["holes"]:
                kind, s = SIGN[round(dd, 2)]
                E.hole_sign(sh, v.p(x, y), kind, s)
                cnt[(dd, E.num(a) if a == b else "%s×%s" % (E.num(a), E.num(b)), "Да")] += 1
        for x, y, dd in d["pegs"]:                         # фиксаторы соединителей - в натуре
            v.circle(x, y, dd / 2)
            v.cross(x, y, dd / 2, ext=1.5)
            cnt[("3,0...3,25", "-", "Нет")] += 1
        holes = sorted(d["npth"]["holes"])
        for x, y, dd in holes:
            v.circle(x, y, dd / 2)
            v.cross(x, y, dd / 2, ext=2.0)
        hx = sorted({round(h[0], 2) for h in holes})
        hy = sorted({round(h[1], 2) for h in holes})
        # базы: А - нижняя кромка, Б - левая кромка
        E.datum(sh, v.p(W * 0.62, 0), (0, -1), "А")
        E.datum(sh, v.p(0, H * 0.25), (-1, 0), "Б")
        # координаты крепёжных отверстий - теоретически точные (в рамке), габарит - с отклонениями
        v.dim((0, 4), (hx[0], hy[0]), -(hy[0] * k) - 10, E.num(hx[0]), tpos=2.0, boxed=True)
        v.dim((0, 4), (hx[-1], hy[0]), -(hy[0] * k) - 17, E.num(hx[-1]), tpos=0.3, boxed=True)
        v.dim((0, 2), (W, 2), -(2 * k) - 24, "%s±0,2" % E.num(W), tpos=0.6)
        v.dim((4, 0), (hx[0], hy[0]), -(hx[0] * k) - 10, E.num(hy[0]), "v", tpos=2.0, boxed=True)
        v.dim((4, 0), (hx[0], hy[-1]), -(hx[0] * k) - 17, E.num(hy[-1]), "v", tpos=0.3, boxed=True)
        v.dim((2, 0), (2, H), -(2 * k) - 24, "%s±0,2" % E.num(H), "v", tpos=0.6)
        c = v.p(hx[-1], hy[-1])
        pos = (c[0] + 14, c[1] + 16)
        sh.leader((c[0] + 1.6 * k * 0.71, c[1] + 1.6 * k * 0.71), pos, "4 отв. ⌀3,2", arrow=True)
        E.fcf(sh, pos[0] + 1, pos[1] - 9.5, ["pos", "⌀0,15", "А", "Б"])
        sh.leader(v.p(W - 4 + 4 * 0.71, 4 - 4 * 0.71), (v.p(W, 0)[0] + 10, v.p(0, 0)[1] - 8), "R4",
                  arrow=True, under="4 угла")
        # разрез А-А - на листе 2
        E.cutmark(sh, (v.p(0, H / 2)[0] - 6, v.p(0, H / 2)[1]), (1, 0), "А", (0, -1))
        E.cutmark(sh, (v.p(W, H / 2)[0] + 6, v.p(0, H / 2)[1]), (-1, 0), "А", (0, -1))
        # таблица отверстий
        rows = []
        order = sorted(cnt, key=lambda t: (t[2] == "Нет", float(str(t[0]).split("...")[0].replace(",", "."))))
        for key in order:
            rows.append(["", E.num(key[0]) if isinstance(key[0], float) else key[0], key[1], key[2], str(cnt[key])])
        rows.append(["—", "3,2", "—", "Нет", str(len(holes))])
        tx, ty, h_, hh = 262.0, 282.0, 7.0, 12.0
        sh.table(tx, ty, ["Знак", "Диаметр\nотверстия", "Размер\nплощадки", "Металли-\nзация", "Коли-\nчество"],
                 rows, [14, 22, 26, 22, 18], h=h_, hh=hh, title="Таблица отверстий")
        with sh.group("holes_tab"):
            for i, key in enumerate(order):
                if isinstance(key[0], float):
                    E.hole_sign(sh, (tx + 7, ty - hh - i * h_ - h_ / 2), *SIGN[round(key[0], 2)])
                else:
                    sh.circle((tx + 7, ty - hh - i * h_ - h_ / 2), 1.5, E.LW_MAIN, track=False)
        tt = [
            "Плата должна соответствовать ГОСТ 23752-79, группа жёсткости 3.",
            "Класс точности 4 по ГОСТ Р 53429-2009; наименьшие ширина проводника и зазор 0,15 мм.",
            "На изображении платы условно не показаны проводящий рисунок, паяльная маска и маркировка; они "
            "выполняются по данным проектирования %sД33 (файлы фотошаблонов и сверловки)." % CODE,
            "Отверстия металлизировать сквозной металлизацией; диаметры металлизированных отверстий указаны "
            "после металлизации.",
            "Структура платы и материалы слоёв - по листу 2 и спецификации.",
            "Маска паяльная с двух сторон; переходные отверстия закрыть маской.",
        ]
        sh.tnotes(tt, x=262, y=66, width=146)
        rep["лист 1"] = sh.check() + N.lint_sheet(sh)
        sh.save(pdf, png=base + "_1.png", dpi=150)
        sh.to_dxf(base + "_1.dxf")
        # ---- лист 2: структура
        sh2 = E.Sheet("A3", TITLE, CODE + "СБ", "", "", "", form="2a", sheet="2", doc="drawing")
        layers = A.stack_layers(d["stackup"])
        files = {L["name"]: "%s-%s.gbr" % (PROJ, L["name"].replace(".", "_")) for L in layers if L["kind"] != "diel"}
        mats = {"dielectric 1": "Стеклотекстолит FR-4-1-35-0,115 (поз. 1)",
                "dielectric 2": "Стеклотекстолит FR-4-2-35-1,13 (поз. 2)",
                "dielectric 3": "Стеклотекстолит FR-4-1-35-0,115 (поз. 1)",
                "F.Mask": "По ТП изготовителя, зелёная", "B.Mask": "По ТП изготовителя, зелёная"}
        y_end = A.stackup_section(sh2, 70, 230, 60, layers, "А-А", mat_pos={"dielectric 1": 1, "dielectric 2": 2,
                                                                             "dielectric 3": 1})
        total = sum(L["thickness"] for L in layers)
        A.stackup_table(sh2, 190, 262, layers, files, mats)
        sh2.tnotes(["Толщина платы %s мм - справочная (сумма номинальных толщин слоёв)." % E.num(round(total, 2)),
                    "Разрез А-А условно не в масштабе: толщины слоёв меди и маски увеличены."],
                   x=190, y=150, width=200)
        rep["лист 2"] = sh2.check() + N.lint_sheet(sh2)
        sh2.save(pdf, png=base + "_2.png", dpi=150)
    return rep


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pcb", help="Файл power_switch_module.kicad_pcb")
    parser.add_argument("out", nargs="?", default="out", help="Каталог выдачи")
    args = parser.parse_args()
    for kk, vv in build(args.pcb, args.out).items():
        print(kk, vv)
