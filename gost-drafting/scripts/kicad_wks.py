# -*- coding: utf-8 -*-
"""Рамки ЕСКД для KiCad 7-9 (.kicad_wks): лист 1 - форма 1 (185x55), листы 2... - форма 2а (185x15, ГОСТ Р 2.104-2023),
графы 19-23 на поле подшивки 20 мм, графа 26 (обозначение, повёрнуто на 180°), «Копировал», «Формат».

    python kicad_wks.py out/eskd_A3.kicad_wks                 # одна рамка годится для всех форматов (A4...A0)
    python kicad_wks.py out/eskd.kicad_wks --face "GOST type B" --preview A3 out/preview.png

Поля KiCad (Схема -> Параметры страницы / Плата -> Параметры страницы):
  Заголовок (TITLE)  -> графа 1, первая строка (наименование изделия)
  Комментарий 1      -> графа 2 (обозначение документа с кодом, напр. МГТУ.468332.001Э3)
  Комментарий 2      -> графа 1, вторая строка (наименование документа: «Схема электрическая принципиальная»)
  Комментарий 3...7  -> фамилии: Разраб., Пров., Т.контр., Н.контр., Утв.
  Комментарий 8      -> литера (графа 4)
  Комментарий 9      -> графа 3 (материал - только для чертежа платы/детали) или пусто
  Организация        -> графа 9;  Ревизия -> графа 35 «Вер.» (если нужна);  ${#}/${##} - лист/листов, ${PAPER} - формат.
Масса и масштаб на схемах не заполняются (схемы - без масштаба, ГОСТ 2.701); для чертежа платы впишите масштаб текстом
в графу 6 через --scale.
Поле подшивки: левый отступ листа 8 мм + 12 мм граф 19-23 = 20 мм до рамки (ГОСТ 2.301/ГОСТ Р 2.104).
"""
import argparse
import re

LW_S, LW_T = 0.5, 0.25           # основная и тонкая


class _W:
    def __init__(self, face=None):
        self.items = []
        self.face = face

    def line(self, x1, y1, x2, y2, corner="rbcorner", lw=LW_S, opt=None):
        o = " (option %s)" % opt if opt else ""
        self.items.append('  (line (name "") (start %.3f %.3f %s) (end %.3f %.3f %s) (linewidth %.2f)%s)'
                          % (x1, y1, corner, x2, y2, corner, lw, o))

    def rect(self, x1, y1, x2, y2, corner="rbcorner", lw=LW_S, opt=None):
        o = " (option %s)" % opt if opt else ""
        self.items.append('  (rect (name "") (start %.3f %.3f %s) (end %.3f %.3f %s) (linewidth %.2f)%s)'
                          % (x1, y1, corner, x2, y2, corner, lw, o))

    def text(self, s, x, y, h=2.5, corner="rbcorner", just="center", rot=0, opt=None, maxlen=None):
        face = ' (face "%s")' % self.face if self.face else ""
        o = " (option %s)" % opt if opt else ""
        r = " (rotate %g)" % rot if rot else ""
        ml = " (maxlen %.2f)" % maxlen if maxlen else ""
        s = s.replace('"', '\\"')
        self.items.append('  (tbtext "%s" (name "") (pos %.3f %.3f %s) (font%s (size %.2f %.2f)) (justify %s)%s%s%s)'
                          % (s, x, y, corner, face, h, h, just, r, ml, o))

    def dump(self, path):
        head = ('(kicad_wks (version 20231118) (generator "gost-drafting")\n'
                '  (setup (textsize 2.5 2.5) (linewidth 0.25) (textlinewidth 0.25)\n'
                '    (left_margin 8) (right_margin 5) (top_margin 5) (bottom_margin 5))\n')
        open(path, "w", encoding="utf-8").write(head + "\n".join(self.items) + "\n)\n")


def build(face=None, scale="", mass=""):
    w = _W(face)
    # рамка: от 12 мм правее левого отступа (8 + 12 = 20 мм) до правого/верхнего/нижнего отступов 5 мм
    w.rect(12, 0, 0, 0, corner="ltcorner", lw=LW_S)
    w.items[-1] = w.items[-1].replace("(end 0.000 0.000 ltcorner)", "(end 0.000 0.000 rbcorner)")
    # графы 19-23 (все листы)
    y = 0
    for h, t in ((25, "Инв. № подл."), (35, "Подп. и дата"), (25, "Взам. инв. №"), (25, "Инв. № дубл."),
                 (35, "Подп. и дата")):
        w.rect(0, y, 12, y + h, corner="lbcorner")
        w.line(5, y, 5, y + h, corner="lbcorner")
        w.text(t, 2.5, y + h / 2, 2.5, corner="lbcorner", rot=90)
        y += h
    # графа 26 (только графические документы) - все листы
    w.rect(12, 0, 82, 14, corner="ltcorner")
    w.text("${COMMENT1}", 47, 7, 5, corner="ltcorner", rot=180, maxlen=64)
    # «Копировал», «Формат» под рамкой (все листы)
    w.text("Копировал", 85, -2.6, 2.5)
    w.text("Формат ${PAPER}", 25, -2.6, 2.5)

    # ---- форма 1 (лист 1). Локальные координаты надписи: (lx, ly) от её левого нижнего угла -> rbcorner (185-lx, ly)
    P = lambda lx: 185 - lx                                                                     # noqa: E731
    o1 = "page1only"
    w.rect(P(0), 0, P(185), 55, opt=o1)
    for xx in (17, 40, 55, 65):
        w.line(P(xx), 0, P(xx), 55, opt=o1)
    w.line(P(7), 30, P(7), 55, opt=o1)
    for yy in (5, 10, 15, 20, 25, 40, 45, 50):
        w.line(P(0), yy, P(65), yy, lw=LW_T, opt=o1)
    for yy in (30, 35):
        w.line(P(0), yy, P(65), yy, opt=o1)
    w.line(P(65), 40, P(185), 40, opt=o1)
    w.line(P(65), 15, P(185), 15, opt=o1)
    w.line(P(135), 0, P(135), 40, opt=o1)
    w.line(P(135), 20, P(185), 20, opt=o1)
    w.line(P(135), 35, P(185), 35, opt=o1)
    for xx in (150, 167):
        w.line(P(xx), 20, P(xx), 40, opt=o1)
    for xx in (140, 145):
        w.line(P(xx), 20, P(xx), 35, lw=LW_T, opt=o1)
    w.line(P(155), 15, P(155), 20, lw=LW_T, opt=o1)
    for t, xa, xb in (("Изм.", 0, 7), ("Лист", 7, 17), ("№ докум.", 17, 40), ("Подп.", 40, 55), ("Дата", 55, 65)):
        w.text(t, P((xa + xb) / 2), 32.5, 2.0 if xb - xa < 8 else 2.5, opt=o1)
    for i, (t, var) in enumerate((("Разраб.", "${COMMENT3}"), ("Пров.", "${COMMENT4}"), ("Т.контр.", "${COMMENT5}"),
                                  ("", ""), ("Н.контр.", "${COMMENT6}"), ("Утв.", "${COMMENT7}"))):
        yy = 27.5 - 5 * i
        if t:
            w.text(t, P(1), yy, 2.5, just="left", opt=o1)
        if var:
            w.text(var, P(18), yy, 2.5, just="left", opt=o1, maxlen=21)
    w.text("Лит.", P(142.5), 37.5, 2.5, opt=o1)
    w.text("Масса", P(158.5), 37.5, 2.5, opt=o1)
    w.text("Масштаб", P(176), 37.5, 2.5, opt=o1)
    w.text("${COMMENT8}", P(137.5), 27.5, 3.5, opt=o1)
    if mass:
        w.text(mass, P(158.5), 27.5, 3.5, opt=o1)
    if scale:
        w.text(scale, P(176), 27.5, 3.5, opt=o1)
    w.text("Лист ${#}", P(145), 17.5, 2.5, opt=o1)
    w.text("Листов ${##}", P(170), 17.5, 2.5, opt=o1)
    w.text("${COMMENT1}", P(125), 47.5, 7, opt=o1, maxlen=112)                                 # графа 2
    w.text("${TITLE}", P(100), 30.0, 5, opt=o1, maxlen=66)                                     # графа 1
    w.text("${COMMENT2}", P(100), 22.0, 3.5, opt=o1, maxlen=66)
    w.text("${COMMENT9}", P(100), 7.5, 3.5, opt=o1, maxlen=66)                                 # графа 3
    w.text("${COMPANY}", P(160), 7.5, 3.5, opt=o1, maxlen=46)                                  # графа 9

    # ---- форма 2а (листы 2...), ГОСТ Р 2.104-2023: графа 2 - 100 мм, «Вер.» 10 мм, «Лист» 10 мм
    o2 = "notonpage1"
    w.rect(P(0), 0, P(185), 15, opt=o2)
    for xx in (7, 17, 40, 55, 65, 165, 175):
        w.line(P(xx), 0, P(xx), 15, opt=o2)
    w.line(P(0), 5, P(65), 5, opt=o2)
    w.line(P(0), 10, P(65), 10, lw=LW_T, opt=o2)
    w.line(P(165), 10, P(185), 10, lw=LW_T, opt=o2)
    for t, xa, xb in (("Изм.", 0, 7), ("Лист", 7, 17), ("№ докум.", 17, 40), ("Подп.", 40, 55), ("Дата", 55, 65)):
        w.text(t, P((xa + xb) / 2), 2.5, 2.0 if xb - xa < 8 else 2.5, opt=o2)
    w.text("Вер.", P(170), 12.5, 2.0, opt=o2)
    w.text("${REVISION}", P(170), 5, 3.5, opt=o2)
    w.text("Лист", P(180), 12.5, 2.0, opt=o2)
    w.text("${#}", P(180), 5, 3.5, opt=o2)
    w.text("${COMMENT1}", P(115), 7.5, 5, opt=o2, maxlen=96)
    return w


# --------------------------------------------------------------------------------------------- предпросмотр
def preview(path, fmt="A3", png="wks_preview.png", vars_=None):
    """Отрисовать .kicad_wks matplotlib-ом (проверка геометрии без KiCad)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sizes = {"A4": (210, 297), "A3": (420, 297), "A2": (594, 420), "A1": (841, 594)}
    W, H = sizes[fmt]
    s = open(path, encoding="utf-8").read()
    m = dict(re.findall(r"\((left_margin|right_margin|top_margin|bottom_margin) ([\d.]+)\)", s))
    lm, rm, tm, bm = (float(m[k]) for k in ("left_margin", "right_margin", "top_margin", "bottom_margin"))
    vars_ = vars_ or {"${COMMENT1}": "МГТУ.468332.001Э3", "${TITLE}": "Модуль усилителя",
                      "${COMMENT2}": "Схема электрическая принципиальная", "${COMMENT3}": "Иванов",
                      "${PAPER}": fmt, "${#}": "1", "${##}": "3", "${COMPANY}": "МГТУ им. Н.Э. Баумана",
                      "${COMMENT8}": "О", "${REVISION}": "", "${COMMENT9}": ""}

    def P(x, y, c):
        if c == "ltcorner":
            return lm + x, H - tm - y
        if c == "lbcorner":
            return lm + x, bm + y
        if c == "rtcorner":
            return W - rm - x, H - tm - y
        return W - rm - x, bm + y

    for page in (1, 2):
        fig = plt.figure(figsize=(W / 25.4, H / 25.4))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, W)
        ax.set_ylim(0, H)
        ax.axis("off")
        ax.plot([0, W, W, 0, 0], [0, 0, H, H, 0], color="0.7", lw=0.5)
        for it in re.finditer(r"\((line|rect) \(name \"\"\) \(start ([-\d.]+) ([-\d.]+) (\w+)\) \(end ([-\d.]+) ([-\d.]+) "
                              r"(\w+)\) \(linewidth ([\d.]+)\)(?: \(option (\w+)\))?\)", s):
            kind, x1, y1, c1, x2, y2, c2, lw, opt = it.groups()
            if (opt == "page1only" and page != 1) or (opt == "notonpage1" and page == 1):
                continue
            a = P(float(x1), float(y1), c1)
            b = P(float(x2), float(y2), c2)
            lw = float(lw) * 72 / 25.4
            if kind == "line":
                ax.plot([a[0], b[0]], [a[1], b[1]], "k", lw=lw)
            else:
                ax.plot([a[0], b[0], b[0], a[0], a[0]], [a[1], a[1], b[1], b[1], a[1]], "k", lw=lw)
        for it in re.finditer(r'\(tbtext "((?:[^"\\]|\\.)*)" \(name ""\) \(pos ([-\d.]+) ([-\d.]+) (\w+)\) \(font[^)]*'
                              r'\(size ([\d.]+) [\d.]+\)\) \(justify (\w+)\)(?: \(rotate ([-\d.]+)\))?'
                              r'(?: \(maxlen [\d.]+\))?(?: \(option (\w+)\))?\)', s):
            t, x, y, c, h, j, rot, opt = it.groups()
            if (opt == "page1only" and page != 1) or (opt == "notonpage1" and page == 1):
                continue
            for k, v in dict(vars_, **{"${#}": str(page)}).items():
                t = t.replace(k, v)
            p = P(float(x), float(y), c)
            ax.text(p[0], p[1], t, ha=j if j in ("left", "right") else "center", va="center",
                    fontsize=float(h) / 0.72 * 72 / 25.4, rotation=float(rot or 0))
        fig.savefig(png.replace(".png", "_p%d.png" % page), dpi=100)
        plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("--face", default=None, help='шрифт KiCad 7+ (например "GOST type B"); по умолчанию штриховой KiCad')
    ap.add_argument("--scale", default="", help="масштаб в графу 6 (только чертёж платы)")
    ap.add_argument("--mass", default="")
    ap.add_argument("--preview", nargs=2, metavar=("FMT", "PNG"))
    a = ap.parse_args()
    build(a.face, a.scale, a.mass).dump(a.out)
    print("записано:", a.out)
    if a.preview:
        preview(a.out, a.preview[0], a.preview[1])


if __name__ == "__main__":
    main()
