# -*- coding: utf-8 -*-
"""МГТУ.468332.001СБ Сборочный чертёж модуля метеостанции: лист 1 - сторона установки (верх), лист 2 - вид Б
(нижняя сторона). A3, 2:1. Контуры корпусов - по слою F.Fab посадочных мест KiCad, привязанным к площадкам
файлов фотошаблонов; позиционные обозначения - по ПЭ3 с автоматической расстановкой без наложений."""
import math
import os
import sys

from matplotlib.backends.backend_pdf import PdfPages

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import eskd as E          # noqa: E402
import normcheck as N     # noqa: E402
from data import load     # noqa: E402

PEOPLE = {"Разраб.": "Евдокимов В.С.", "Пров.": "Руссо Д.Р."}
CODE = "МГТУ.468332.001"
import pcb_asm as A                      # noqa: E402
from pcb_asm import tf, rect_overlap, Placer, circle_pts, clip_seg, draw_side, draw_detail  # noqa: E402,F401

K, W, H = 2.0, 120.0, 92.0
TS = E.S25
DK = 4.0                                     # масштаб выносных элементов
A.configure(K, W, H, DK)
LETTER_ANG = {"А": 160, "В": 200, "Г": 250}
DETAILS = [("А", (25.5, 65.5), 8.6), ("В", (5.5, 43.5), 6.5), ("Г", (31.5, 44.5), 6.5)]

TT_TOP = [
    "* Размеры для справок.",
    "Позиционные обозначения элементов - по " + CODE + "ПЭ3.",
    "Монтаж элементов - по ГОСТ Р 56427-2022.",
    "Резистор R92 не устанавливать.",
    "Вставку плавкую FU1 установить в держатель после монтажа.",
    "Модуль A2 устанавливают в колодку при сборке изделия; к сборке модуля метеостанции не прикладывается.",
]


def build(out):
    d = load()
    os.makedirs(out, exist_ok=True)
    base = os.path.join(out, CODE + "СБ Сборочный чертёж")
    report = {}
    with PdfPages(base + ".pdf") as pdf:
        # ---- лист 1
        sh = E.Sheet("A3", "Модуль метеостанции\nСборочный чертёж", CODE + "СБ", "", E.scale_str(K), "", form="1",
                     sheet="1", sheets="2", people=PEOPLE, doc="drawing")
        ox, oy = 52.0, 92.0
        area = (24, 64, 300, 289)
        T1 = tf("top", ox, oy)
        dets = []
        for letter, cb, rb in DETAILS:
            c = T1(*cb)
            dets.append((letter, cb, rb, None))
        fails, res, bodies, skip = draw_side(sh, d, "top", ox, oy, area, details=dets)
        report["top"] = (fails, sum(1 for v in res.values() if v and v[0] == "lead"), len(res))
        v = E.V(sh, ox, oy, K)
        v.dim((0, 2), (W, 2), -14, "120*", tpos=0.5)
        v.dim((2, 0), (2, H), -14, "92*", "v", tpos=0.5)
        # вид слева (упрощённо, плата без элементов): сторона установки - слева, нижняя сторона - справа;
        # стрелка вида Б - к нижней стороне
        x0 = ox + W * K + 16
        sh.rect(x0, oy, 1.6 * K, H * K, E.LW_MAIN)
        E.view_arrow(sh, (x0 + 1.6 * K + 1.5, oy + H * K / 2), (-1, 0), "Б")
        sh.tnotes(TT_TOP, x=x0 + 22, y=66, width=410 - x0 - 22)
        p1 = sh.check()
        report["check1"] = p1
        report["lint1"] = N.lint_sheet(sh)
        sh.save(pdf, png=base + "_1.png", dpi=150)
        sh.to_dxf(base + "_1.dxf")
        # ---- лист 2: вид Б (нижняя сторона)
        sh2 = E.Sheet("A3", "Модуль метеостанции\nСборочный чертёж", CODE + "СБ", "", E.scale_str(K), "", form="2a", sheet="2",
                      doc="drawing")
        ox2, oy2 = 30.0, 62.0
        fails2, res2, _, _ = draw_side(sh2, d, "bottom", ox2, oy2, (24, 22, 300, 289))
        det_fail, det_in = [], []
        for (letter, cb, rb), (x, y) in zip(DETAILS, [(345, 246), (345, 172), (345, 98)]):
            f, inn = draw_detail(sh2, d, "top", cb, rb, DK, (x, y), letter)
            det_fail += f
            det_in += inn
        report["details"] = (det_fail, sorted(set(skip) - set(det_in)))
        report["bottom"] = (fails2, sum(1 for v in res2.values() if v and v[0] == "lead"), len(res2))
        E.view_label(sh2, ox2 + W * K / 2, oy2 + H * K + 12, "Б")
        p2 = sh2.check()
        report["check2"] = p2
        report["lint2"] = N.lint_sheet(sh2)
        sh2.save(pdf, png=base + "_2.png", dpi=150)
        sh2.to_dxf(base + "_2.dxf")
    return report


if __name__ == "__main__":
    rep = build(sys.argv[1] if len(sys.argv) > 1 else "/home/claude/meteo/out")
    for k, v in rep.items():
        print(k, v if not isinstance(v, list) else (len(v), v[:12]))
