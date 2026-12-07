# -*- coding: utf-8 -*-
"""Наглядный лист (не ГОСТ): модуль метеостанции - что где на плате, как собрать и подключить."""
import math
import os
import sys

from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import simple as S        # noqa: E402
from data import load     # noqa: E402

CAT = {   # категория -> (заливка, контур, подпись)
    "ic": ("#2b2b2b", "#000000", "Микросхемы"),
    "pas": ("#d9b98c", "#7a5a30", "Резисторы, конденсаторы"),
    "el": ("#b8c2cc", "#4f5b66", "Электролитические конденсаторы"),
    "ind": ("#555555", "#222222", "Дроссели"),
    "conn": ("#f7f7f2", "#444444", "Разъёмы, колодки"),
    "term": ("#4caf50", "#1b5e20", "Клеммники"),
    "diode": ("#111111", "#000000", "Диоды, предохранители"),
    "led": ("#7ddc6a", "#2e7d32", "Светодиод"),
}


def cat(c):
    r, p = c["ref"], c["pkg"]
    if r.startswith(("DA", "DD", "Q", "VT")):
        return "ic"
    if p.startswith("CP_"):
        return "el"
    if r.startswith("L") and not r == "L1":
        return "ind"
    if r.startswith(("XP13", "XP14")):
        return "term"
    if r.startswith(("XP", "XS", "A", "SB")) or r == "FU1":
        return "conn"
    if r.startswith("HL"):
        return "led"
    if r.startswith(("VD", "D", "FU")):
        return "diode"
    return "pas"


ITEMS = [
    ("XP13", "Аккумулятор 4S / выход БМС: 1 «+», 2 «−»", "клеммник 5,08"),
    ("XP14", "Выход 12 В / 2 А на репитер: 1 «+», 2 «−»", "клеммник 5,08"),
    ("FU1", "Предохранитель MINI 7,5 А", "вставка в держателе"),
    ("XP3", "Датчик освещённости BH1750 (GY-302)", "JST XH, 4 конт."),
    ("XP4", "Датчики AHT20 + BMP280", "JST XH, 4 конт."),
    ("XP5", "Расширение I2C", "JST XH, 4 конт."),
    ("XP7", "1-Wire", "JST XH, 3 конт."),
    ("XP8", "GPIO 3,3 В: IO1...IO4", "JST XH, 6 конт."),
    ("XP6", "UART 3,3 В", "JST XH, 4 конт."),
    ("XP1", "Программирование SWD (ST-Link)", "2×5, шаг 2,54"),
    ("SB1", "Кнопка «Сброс»", ""),
    ("XP2", "BOOT0 (перемычка)", "1×2, шаг 2,54"),
    ("HL1", "Светодиод «Работа»", "зелёный"),
    ("XS1", "USB Type-C: связь с ПК через CH340C", ""),
    ("XP9", "Выход 3,3 В AUX", "JST XH, 2 конт."),
    ("XP11", "Выход 5 В AUX", "JST XH, 2 конт."),
    ("A2", "Модуль GSM SIM800L V2.0 (над платой)", "колодка 1×7"),
    ("DD1", "Микроконтроллер STM32G071CBT6", "LQFP-48"),
]


def build(out):
    d = load()
    k = 2.0
    ox, oy = 18.0, 66.0
    fig, ax = S.Simple("Модуль метеостанции на STM32 (МГТУ.468332.001)", 1).new_sheet(
        1, "Модуль метеостанции: что где на плате и как собрать",
        "КД по ГОСТ: плата печатная МГТУ.758755.001; сборка МГТУ.468332.001 (спецификация, СБ, ПЭ3). "
        "Вид сверху, масштаб 2:1. Данные - комплект изготовления от 22.11.2026.")
    P = lambda x, y: (ox + k * x, oy + k * y)          # noqa: E731
    S.fill(ax, [P(*q) for q in d["outline"][:-1]], "#3f6e48", "#1f3a26", lw=0.9, z=2)
    for x, y, dd in d["npth"]["holes"]:
        ax.add_patch(S.Circle(P(x, y), dd / 2 * k, fc="white", ec="#1f3a26", lw=0.6, zorder=3))
    bodies = {}
    for c in d["comps"]:
        if c["side"] != "top":
            continue
        fc, ec, _ = CAT[cat(c)]
        x0, y0, x1, y1 = c["body"]["bbox"]
        pts = [P(x0, y0), P(x1, y0), P(x1, y1), P(x0, y1)]
        ax.add_patch(Polygon(pts, closed=True, fc=fc, ec=ec, lw=0.4, zorder=4))
        bodies[c["ref"]] = (P(x0, y0), P(x1, y1))
    # номера в кружках у разъёмов и органов управления
    cxb, cyb = P(60, 46)
    placed = []
    for n, (ref, what, typ) in enumerate(ITEMS, 1):
        (a0, b0), (a1, b1) = bodies[ref]
        cx, cy = (a0 + a1) / 2, (b0 + b1) / 2
        ux, uy = cx - cxb, cy - cyb
        L = math.hypot(ux, uy) or 1
        ux, uy = ux / L, uy / L
        half = max(a1 - a0, b1 - b0) / 2
        found = False
        for dirs in ((ux, uy), (0, 1), (0, -1), (-1, 0), (-0.7, 0.7), (-0.7, -0.7)):
            for extra in (6, 9, 12, 15, 18, 22, 26):
                bx, by = cx + dirs[0] * (half + extra), cy + dirs[1] * (half + extra)
                if bx > 262 or bx < 10 or by < 60 or by > 270:
                    continue
                if all(math.hypot(bx - px, by - py) > 7.5 for px, py in placed) and \
                        all(not (a0_ - 3.5 < bx < a1_ + 3.5 and b0_ - 3.5 < by < b1_ + 3.5)
                            for (a0_, b0_), (a1_, b1_) in bodies.values()):
                    found = True
                    break
            if found:
                break
        placed.append((bx, by))
        S.ball(ax, (cx, cy), (bx, by), n, r=3.0, fs=7.5)
    # правая колонка
    x0 = 268.0
    rows = [["№", "Обозн.", "Что это", "Тип"]] + [[str(i), r, w, t] for i, (r, w, t) in enumerate(ITEMS, 1)]
    y = S.table(ax, x0, 271.0, [8, 14, 78, 44], rows, fs=6.6, pad=0.7, aligns=["center", "left", "left", "left"])
    y = S.block(ax, x0, y - 5, [
        "Плата 120 × 92 мм, 2 слоя меди по 35 мкм, FR-4 толщиной 1,6 мм.",
        "Покрытие площадок - иммерсионное золото (ENIG); маска зелёная, маркировка белая с двух сторон.",
        "145 элементов: 119 сверху (R92 не устанавливается) и 26 снизу; 4 крепёжных отверстия ⌀3,2 "
        "(между центрами 113 × 85,2 мм).",
    ], 146, fs=7.0, title="Главное о плате", tfs=8.5, num="-")
    y = S.block(ax, x0, y - 4, [
        "Плату заказать по МГТУ.758755.001: файлы фотошаблонов и сверловки из комплекта.",
        "Смонтировать элементы по СБ и ПЭ3: верхняя сторона - лист 1 и выносные элементы А, В, Г; "
        "нижняя - вид Б. R92 не ставить.",
        "Вставить плавкую вставку 7,5 А в держатель FU1.",
        "Установить модуль SIM800L в колодку A2.",
        "Прошить микроконтроллер через XP1 (SWD); связь с ПК - через USB XS1.",
        "Подключить датчики к XP3...XP8, аккумулятор - к XP13, соблюдая полярность.",
    ], 146, fs=7.0, title="Как собрать и подключить", tfs=8.5, num="1.")
    S.block(ax, x0, y - 4, [
        "Пазы XS1 шириной 0,45 мм после металлизации - подтвердить у изготовителя платы.",
        "Разъём Amphenol 124019772112A рассчитан на плату 0,5 мм - пайку на плату 1,6 мм подтвердить "
        "у монтажного производства.",
        "На образце проверить механику и питание SIM800L, нагрев выхода 12 В / 2 А, отключение подтяжки D+ "
        "без VBUS.",
    ], 146, fs=7.0, title="Согласовать до заказа", tfs=8.5, num="-", color="#b00000")
    S.swatch_grid(ax, ox, 50.0, [(fc, ec, s) for fc, ec, s in CAT.values()] +
                  [("#3f6e48", "#1f3a26", "Плата (маска зелёная)")], fs=7.0, ncol=3, colw=80, dy=6.0)
    bad = S.check(fig, ax, "наглядный")
    os.makedirs(out, exist_ok=True)
    with PdfPages(os.path.join(out, "Наглядный_чертёж.pdf")) as pdf:
        S.Simple.save(pdf, fig, os.path.join(out, "Наглядный_лист1.png"))
    return bad


if __name__ == "__main__":
    print("наездов:", build(sys.argv[1] if len(sys.argv) > 1 else "/home/claude/meteo/out"))
