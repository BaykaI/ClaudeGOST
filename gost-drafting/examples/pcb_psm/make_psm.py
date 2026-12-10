# -*- coding: utf-8 -*-
"""Сборочный чертёж платы выключателя (power_switch_module) из проекта KiCad - проверка скилла на образце,
принятом на практике в ООО «MALT SYSTEM» (РВНЕ.468349.001СБ, КОМПАС, A2). Здесь - A3, 4:1, три листа (плата - горизонтально):
1 - сторона установки, 2 - вид Б (нижняя сторона), 3 - варианты установки.
Запуск: python make_psm.py <путь к .kicad_pcb> <папка вывода>"""
import argparse
import collections
import math
import os
import sys

from matplotlib.backends.backend_pdf import PdfPages

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import eskd as E          # noqa: E402
import normcheck as N     # noqa: E402
import kicad_pcb as P     # noqa: E402
import pcb_asm as A       # noqa: E402

CODE = "РВНЕ.468349.001"
TITLE = "Плата выключателя\nСборочный чертёж"
PEOPLE = {"Разраб.": "Соломонов К.Д.", "Пров.": "Белкин М.А.", "Утв.": "Боннет Я.В."}
ORG = "MALT SYSTEM"
K = 4.0

# вариант установки по посадочному месту: (вид, размеры для эскиза, масштаб эскиза, пункт ТТ способа пайки)
SMD, THT = "п.4", "п.5"
VARIANT = {
    "C_0201_0603Metric": ("chip", (0.6, 0.3, 0.15), 20, SMD),
    "R_0402_1005Metric": ("chip", (1.0, 0.5, 0.25), 20, SMD),
    "C_0402_1005Metric": ("chip", (1.0, 0.5, 0.25), 20, SMD),
    "R_0603_1608Metric": ("chip", (1.6, 0.45, 0.3), 10, SMD),
    "C_1206_3216Metric": ("chip", (3.2, 1.6, 0.5), 5, SMD),
    "LTST-C295": ("nolead", (1.6, 0.55), 10, SMD),
    "UQFN-12": ("nolead", (2.0, 0.55), 10, SMD),
    "SOT-23": ("gull", (1.3, 1.0), 10, SMD),
    "MSOP-8_3x3mm_P0.65mm": ("gull", (3.0, 1.1), 5, SMD),
    "TSSOP-20_4.4x6.5mm_P0.65mm": ("gull", (4.4, 1.2), 5, SMD),
    "TO-252-4": ("gull", (6.6, 2.3), 4, SMD),
    "SW_Tactile_SPST_NO_Straight_CK_PTS636Sx25SMTRLFS": ("gull", (6.0, 2.5), 4, SMD),
    "K7803MT-500R4_1": ("nolead", (9.0, 4.0), 4, SMD),
    "Crystal_SMD_HC49-SD": ("gull", (11.4, 4.3), 2, SMD),
    "PinHeader_1x03_P2.54mm_Vertical": ("tht", (2.54, 8.5), 4, THT),
    "PinHeader_1x04_P2.54mm_Vertical": ("tht", (2.54, 8.5), 4, THT),
    "Molex_Mini-Fit_Jr_5569-08A2_2x04_P4.20mm_Horizontal": ("tht", (4.2, 9.0), 4, THT),
    "RJ9_Evercom_5301-440xxx_Horizontal": ("tht", (7.0, 8.0), 4, THT),
}


def refs_str(refs):
    import re
    key = lambda r: (re.match(r"[A-Z]+", r).group(0), int(re.search(r"\d+", r).group(0)))   # noqa: E731
    rs = sorted(refs, key=key)
    out, run = [], []
    for r in rs:
        p, n = key(r)
        if run and run[-1][0] == p and run[-1][1] + 1 == n:
            run.append((p, n))
            continue
        if run:
            out.append(run)
        run = [(p, n)]
    if run:
        out.append(run)
    return ", ".join("%s%d...%s%d" % (r[0] + r[-1]) if len(r) >= 3 else ", ".join("%s%d" % x for x in r)
                     for r in out)


def build(pcb, out):
    d = P.load_board(pcb)
    for c in d["comps"]:                                       # обозначения X1_MALE -> X1 (как в Э3 и ПЭ3)
        c["ref"] = c["ref"].split("_")[0]
    W, H = d["size"]
    A.configure(K, W, H, 4.0, rot=0)
    vw, vh = A.view_size()
    # варианты установки
    groups = collections.OrderedDict()
    for c in sorted(d["comps"], key=lambda c: (VARIANT.get(c["pkg"], ("z",))[0] == "tht", c["pkg"])):
        v = VARIANT.get(c["pkg"])
        if v is None or c["dnp"]:
            continue
        groups.setdefault((v[0], v[1], v[2], v[3]), []).append(c["ref"])
    variants = list(groups.items())
    var_lines = ["%s - по варианту %d" % (refs_str(refs), i) for i, (_, refs) in enumerate(variants, 1)]
    dnp = refs_str([c["ref"] for c in d["comps"] if c["dnp"]])
    tt = [
        "* Размеры для справок.",
        "Монтаж выполнять по схеме электрической принципиальной %sЭ3." % CODE,
        "Установка элементов - по ГОСТ 29137-91 и ГОСТ Р МЭК 61192-1-2010: " + "; ".join(var_lines) + ".",
        "Элементы поверхностного монтажа паять оплавлением паяльной пасты по технологическому процессу "
        "изготовителя.",
        "Штыревые выводы паять припоем ПОС 61 ГОСТ 21931-76.",
        "Контроль паяных соединений - визуально-оптический по ГОСТ 24715-81.",
        "Печатные проводники условно не показаны.",
        "%s не устанавливать." % dnp,
    ]
    os.makedirs(out, exist_ok=True)
    base = os.path.join(out, CODE + "СБ Сборочный чертёж")
    rep = {}
    with PdfPages(base + ".pdf") as pdf:
        # ---- лист 1: сторона установки
        sh = E.Sheet("A3", TITLE, CODE + "СБ", "", E.scale_str(K), "", form="1", sheet="1", sheets="3",
                     people=PEOPLE, org=ORG, doc="drawing")
        ox, oy = 50.0, 84.0
        fails, res, bodies, _ = A.draw_side(sh, d, "top", ox, oy, (24, 22, 280, 276))
        T = A.tf("top", ox, oy)
        holes = sorted(d["npth"]["holes"])
        hx = sorted({round(h[0], 2) for h in holes})
        hy = sorted({round(h[1], 2) for h in holes})
        # межосевые расстояния крепёжных отверстий - 10 мм от контура, габариты - ещё на 7 мм дальше
        a1, a2 = T(hx[0], hy[0]), T(hx[-1], hy[0])
        sh.dim(a1, a2, -(a1[1] - oy) - 10, E.num(hx[-1] - hx[0]), "h", tpos=0.38)
        b1, b2 = T(hx[0], hy[0]), T(hx[0], hy[-1])
        sh.dim(b1, b2, -(b1[0] - ox) - 10, E.num(hy[-1] - hy[0]), "v", tpos=0.38)
        sh.dim((ox + 4 * K, oy), (ox + vw - 4 * K, oy), -17, "%s*" % E.num(W), "h", tpos=0.62)
        sh.dim((ox, oy + 4 * K), (ox, oy + vh - 4 * K), -17, "%s*" % E.num(H), "v", tpos=0.62)
        c = T(hx[-1], hy[-1])
        sh.leader((c[0] - 1.6 * K * 0.71, c[1] + 1.6 * K * 0.71), (c[0] - 14, oy + vh + 9), "4 отв. ⌀3,2",
                  ha="right", arrow=True)
        # вид слева (упрощённо) со стрелкой вида Б
        xs = ox + vw + 18
        sh.rect(xs, oy, 1.6 * K, vh, E.LW_MAIN)
        E.view_arrow(sh, (xs + 1.6 * K + 1.5, oy + vh / 2), (-1, 0), "Б")
        sh.tnotes(tt, x=xs + 22, y=66, width=410 - xs - 22)
        rep["лист 1"] = sh.check() + N.lint_sheet(sh) + (["без обозначения: %s" % fails] if fails else [])
        sh.save(pdf, png=base + "_1.png", dpi=150)
        # ---- лист 2: вид Б
        sh2 = E.Sheet("A3", TITLE, CODE + "СБ", "", E.scale_str(K), "", form="2a", sheet="2", doc="drawing")
        fails2, res2, _, _ = A.draw_side(sh2, d, "bottom", 60, 70, (24, 22, 380, 289))
        E.view_label(sh2, 60 + vw / 2, 70 + vh + 10, "Б")
        rep["лист 2"] = sh2.check() + N.lint_sheet(sh2) + (["без обозначения: %s" % fails2] if fails2 else [])
        sh2.save(pdf, png=base + "_2.png", dpi=150)
        # ---- лист 3: варианты установки
        sh3 = E.Sheet("A3", TITLE, CODE + "СБ", "", "", "", form="2a", sheet="3", doc="drawing")
        A.variants_block(sh3, 28, 270, 380, [dict(kind=k_[0], size=k_[1], k=k_[2], note=k_[3])
                                             for k_, _ in variants])
        rep["лист 3"] = sh3.check() + N.lint_sheet(sh3)
        sh3.save(pdf, png=base + "_3.png", dpi=150)
    return rep


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pcb", help="Файл power_switch_module.kicad_pcb")
    parser.add_argument("out", nargs="?", default="out", help="Каталог выдачи")
    args = parser.parse_args()
    for k, v in build(args.pcb, args.out).items():
        print(k, v)
