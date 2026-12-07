# -*- coding: utf-8 -*-
"""Маршрутная карта ЕСТД: ГОСТ 3.1118-82 форма 1 (первый лист) и 1б (последующие), A4 альбомный (297x210),
горизонтальное поле подшивки сверху (20 мм, на нём блоки Б4 и Б3), блоки основной надписи ГОСТ 3.1103-2011:
Б1ф1 (189,8x21,25), Б1ф1а (106,6x12,75), Б2ф1 (96,2x21,25), Б3ф1б/ф1в (80,6), Б4ф1 (75,4x12,75), Б5ф1/ф1а (286x8,5),
Б6ф1 (286x8,5). Размеры граф МК - по таблице ГОСТ 3.1118 (шаг 2,6 мм; строка 8,5 мм, служебная 4,25 мм).
Взаимное расположение блоков на поле подшивки восстановлено по рисункам стандарта (допуск ~1 мм); если на предприятии
есть свои бланки - печатать на них.

    from techcards import MK
    mk = MK(product="Модуль усилителя", product_code="МГТУ.468332.362", doc_code="МГТУ.10180.00001",
            org="МГТУ", people={"Разраб.": "Иванов", "Н. контр.": ""})
    mk.op("005", "Комплектовочная", docs="", equip="Стол монтажный", prof="", steps=["Укомплектовать ... согл. ВП"])
    mk.op("010", "Монтажная", equip="Принтер трафаретный ...", steps=["Нанести пасту ..."], tools=["Трафарет ..."])
    mk.render("МК.pdf", png_prefix="mk")

Строки: А - цех/участок/РМ/№ операции/наименование операции/документы; Б - оборудование и трудозатраты;
О - содержание операции (переходы); Т - оснастка; К - комплектующие (на листах 1б); М - материалы.
Номера операций 005, 010, 015... (с шагом 5, для вставки новых), переходы - 1, 2, 3 в начале строки О.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import eskd as E   # noqa: E402

W, H = 297.0, 210.0
XL, XR = 5.5, 291.5                       # поле таблицы 286 мм
YB = 3.0                                   # низ блока Б6
YIN = 190.0                                # верх рабочего поля (ниже - поле подшивки 20 мм)
R, r = 8.5, 4.25

# графы строк А и Б (ГОСТ 3.1118, табл. 4): (ширина, подпись)
COLS_A = [(13.0, "А"), (10.4, "Цех"), (10.4, "Уч."), (10.4, "РМ"), (13.0, "Опер."),
          (75.4, "Код, наименование операции"), (153.4, "Обозначение документа")]
COLS_B = [(13.0, "Б"), (119.6, "Код, наименование оборудования"), (10.4, "СМ"), (18.2, "Проф."), (10.4, "Р"),
          (13.0, "УТ"), (10.4, "КР"), (13.0, "КОИД"), (13.0, "ЕН"), (13.0, "ОП"), (13.0, "Кшт."), (18.2, "Тпз"),
          (20.8, "Тшт.")]
COLS_K = [(13.0, "К/М"), (119.6, "Наименование детали, сб. единицы или материала"), (75.4, "Обозначение, код"),
          (13.0, "ОПП"), (13.0, "ЕВ"), (13.0, "ЕН"), (18.2, "КИ"), (20.8, "Н.расх.")]
COLS_M02 = [(13.0, ""), (33.8, "Код"), (10.4, "ЕВ"), (18.2, "МД"), (15.6, "ЕН"), (18.2, "Н.расх."), (13.0, "КИМ"),
            (33.8, "Код загот."), (54.6, "Профиль и размеры"), (15.6, "КД"), (18.2, "МЗ")]


class _Page:
    def __init__(self, problems=None):
        self.problems = problems if problems is not None else []
        self.fig = plt.figure(figsize=(W / 25.4, H / 25.4))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, W)
        self.ax.set_ylim(0, H)
        self.ax.axis("off")
        self.fs = 3.5 / E.CAP * E.PT

    def L(self, x1, y1, x2, y2, w=E.LW_MAIN):
        self.ax.plot([x1, x2], [y1, y2], "k", lw=w * E.PT, solid_capstyle="butt")

    def box(self, x, y, w, h, lw=E.LW_MAIN):
        self.L(x, y, x + w, y, lw)
        self.L(x + w, y, x + w, y + h, lw)
        self.L(x + w, y + h, x, y + h, lw)
        self.L(x, y + h, x, y, lw)

    def T(self, x, y, s, h=2.5, ha="center", va="center", maxw=None, rot=0):
        if s in (None, ""):
            return
        s = str(s)
        size = h / 3.5
        if maxw:
            while E.tw(s, size) > maxw and size > 1.8 / 3.5:          # мельче 1,8 мм шрифт ГОСТ 2.304 не допускает
                size -= 0.02
            if E.tw(s, size) > maxw + 0.05:
                self.problems.append("МК: «%s» не помещается в графу (%.0f мм) - сократить или перенести на "
                                     "следующую строку" % (s[:40], maxw))
        self.ax.text(x, y, s, ha=ha, va=va, fontsize=self.fs * size, family=E.FONT, rotation=rot)

    def cols(self, x, y, cols, h, labels=True, lw=E.LW_MAIN, hs=1.8):
        xx = x
        for w, t in cols:
            if labels and t:
                self.T(xx + w / 2, y + h / 2, t, hs, maxw=w - 0.6)
            xx += w
            if xx < XR - 0.1:
                self.L(xx, y, xx, y + h, lw)


class MK:
    def __init__(self, product="", product_code="", doc_code="", org="", liter="", unit_norm="", people=None,
                 material="", material_row=None, doc_name="", file_name="", version="", sheets_total=None):
        self.product, self.product_code, self.doc_code = product, product_code, doc_code
        self.org, self.liter, self.unit_norm = org, liter, unit_norm
        self.people = people or {}
        self.material, self.material_row = material, material_row or {}
        self.doc_name, self.file_name, self.version = doc_name, file_name, version
        self.rows = []                                      # (символ, dict ячеек)

    # ----------------------------------------------------------------------------------------- наполнение
    def op(self, num, name, ceh="", uch="", rm="", docs="", equip="", sm="", prof="", razr="", ut="", kr="", koid="",
           en="", opp="", ksht="", tpz="", tsht="", steps=(), tools=(), parts=()):
        """Операция: строка А, строка Б (если есть оборудование/трудозатраты), строки О (переходы), Т (оснастка),
        К (комплектующие: [(наименование, обозначение, ОПП, ЕВ, ЕН, КИ, Н.расх.)])."""
        self.rows.append(("А", {"ceh": ceh, "uch": uch, "rm": rm, "num": num, "name": name, "docs": docs}))
        if any((equip, sm, prof, razr, ut, kr, koid, en, opp, ksht, tpz, tsht)):
            self.rows.append(("Б", {"equip": equip, "vals": [sm, prof, razr, ut, kr, koid, en, opp, ksht, tpz, tsht]}))
        for p in parts:
            self.rows.append(("К", {"vals": list(p) + [""] * (7 - len(p))}))
        for i, s in enumerate(steps, 1):
            for k, ln in enumerate(E.wrap_mm(s if s[:2].strip().rstrip(".").isdigit() else "%d. %s" % (i, s),
                                             XR - XL - 13 - 3, 3.0 / 3.5, indent="   ")):
                self.rows.append(("О", {"text": ln}))
        if tools:
            for ln in E.wrap_mm("; ".join(tools), XR - XL - 13 - 3, 3.0 / 3.5):
                self.rows.append(("Т", {"text": ln}))

    def note(self, text, sym="О"):
        for ln in E.wrap_mm(text, XR - XL - 13 - 3, 3.0 / 3.5):
            self.rows.append((sym, {"text": ln}))

    # ----------------------------------------------------------------------------------------- блоки
    def _binding(self, pg, form_label):
        """Поле подшивки: Б4ф1 слева, Б3ф1в + Б3ф1б справа, надпись формы."""
        # Б4ф1 75,4 x 12,75: Дубл. | Взам. | Подп.
        x, y = XL, YIN
        pg.box(x, y, 75.4, 12.75)
        for k in (1, 2):
            pg.L(x, y + k * r, x + 75.4, y + k * r, E.LW_THIN)
        pg.L(x + 18.2, y, x + 18.2, y + 12.75)
        for dx in (39.0, 59.8):
            pg.L(x + dx, y, x + dx, y + r)
            pg.L(x + dx, y + 2 * r, x + dx, y + 3 * r)
        for t, k in (("Дубл.", 2), ("Взам.", 1), ("Подп.", 0)):
            pg.T(x + 1, y + k * r + r / 2, t, 2.0, ha="left")
        # Б3: два блока 80,6 мм (изменения), заголовки граф - в нижней строке
        for x3, nrows in ((XR - 2 * 80.6, 2), (XR - 80.6, 3)):
            hh = nrows * r
            pg.box(x3, YIN, 80.6, hh)
            for k in range(1, nrows):
                pg.L(x3, YIN + k * r, x3 + 80.6, YIN + k * r, E.LW_THIN)
            xx = x3
            for w, t in ((10.4, "Изм."), (10.4, "Лист"), (23.4, "№ докум."), (20.8, "Подп."), (15.6, "Дата")):
                pg.T(xx + w / 2, YIN + r / 2, t, 1.8)
                xx += w
                if xx < x3 + 80.5:
                    pg.L(xx, YIN, xx, YIN + hh)
        pg.T(XR - 2, H - 2.6, form_label, 2.5, ha="right")

    def _b5(self, pg, y, first, sheet, sheets):
        pg.box(XL, y, 286, R)
        xs = [148.2, 59.8, 46.8, 15.6, 15.6] if first else [148.2, 59.8, 62.4, 15.6]
        vals = (["", "", self.product_code if False else "", str(sheets), str(sheet)] if first
                else ["", "", "", str(sheet)])
        xx = XL
        for w, v in zip(xs, vals):
            pg.T(xx + w / 2, y + R / 2, v, 3.0)
            xx += w
            if xx < XR - 0.1:
                pg.L(xx, y, xx, y + R)

    def _b1b2(self, pg, y):
        # Б2ф1 96,2 x 21,25
        pg.box(XL, y, 96.2, 21.25)
        for k in range(1, 5):
            pg.L(XL, y + k * r, XL + 96.2, y + k * r, E.LW_THIN)
        xx = XL
        for w in (23.4, 36.4, 20.8):
            xx += w
            pg.L(xx, y, xx, y + 21.25)
        roles = ["Разраб.", "Пров.", "", "", "Н. контр."]
        for i, role in enumerate(roles):
            yy = y + 21.25 - (i + 0.5) * r
            pg.T(XL + 1, yy, role, 2.0, ha="left")
            fam = self.people.get(role, "")
            pg.T(XL + 24.4, yy, fam, 2.5, ha="left", maxw=34)
        for i, (role, fam) in enumerate([(k, v) for k, v in self.people.items() if k not in roles][:2]):
            yy = y + 21.25 - (i + 2.5) * r
            pg.T(XL + 1, yy, role, 2.0, ha="left", maxw=22)
            pg.T(XL + 24.4, yy, fam, 2.5, ha="left", maxw=34)
        # Б1ф1 189,8 x 21,25: верх 12,75 - (1) 41,6 | (2) 59,8 | (3) 41,6 | (4) 46,8; низ 8,5 - (7) 13 | (6) | (5) 3x10,4
        x1 = XL + 96.2
        pg.box(x1, y, 189.8, 21.25)
        pg.L(x1, y + R, x1 + 189.8, y + R)
        xx = x1
        for w, v, hh in ((41.6, self.org, 3.0), (59.8, self.product_code, 3.5), (41.6, "", 3.0),
                         (46.8, self.doc_code, 3.5)):
            pg.T(xx + w / 2, y + R + 12.75 / 2, v, hh, maxw=w - 1.5)
            xx += w
            if xx < x1 + 189.7:
                pg.L(xx, y + R, xx, y + 21.25)
        pg.L(x1 + 13, y, x1 + 13, y + R)
        pg.T(x1 + 6.5, y + R / 2, self.unit_norm, 2.5, maxw=12)
        lx = x1 + 189.8 - 31.2
        pg.L(lx, y, lx, y + R)
        for k in (1, 2):
            pg.L(lx + k * 10.4, y, lx + k * 10.4, y + R, E.LW_THIN)
        for i, ch in enumerate(str(self.liter)[:3]):
            pg.T(lx + 5.2 + 10.4 * i, y + R / 2, ch, 3.5)
        pg.T(x1 + 13 + (189.8 - 13 - 31.2) / 2, y + R / 2, self.product, 3.5, maxw=189.8 - 13 - 31.2 - 2)

    def _b1a(self, pg, y):
        x1 = XR - 106.6
        pg.box(x1, y, 106.6, 12.75)
        pg.L(x1 + 59.8, y, x1 + 59.8, y + 12.75)
        pg.T(x1 + 29.9, y + 12.75 / 2, self.product_code, 3.5, maxw=58)
        pg.T(x1 + 59.8 + 23.4, y + 12.75 / 2, self.doc_code, 3.5, maxw=45)

    def _b6(self, pg):
        pg.box(XL, YB, 286, R)
        pg.L(XL + 23.4, YB, XL + 23.4, YB + R)
        lf = 60.0
        pg.L(XR - 15.6, YB, XR - 15.6, YB + R)
        pg.L(XR - 15.6 - lf, YB, XR - 15.6 - lf, YB + R)
        pg.T(XL + 11.7, YB + R / 2, "МК", 3.5)
        pg.T(XL + 23.4 + 2, YB + R / 2, self.doc_name, 3.0, ha="left", maxw=286 - 23.4 - lf - 15.6 - 4)
        pg.T(XR - 15.6 - lf / 2, YB + R / 2, self.file_name, 2.5, maxw=lf - 2)
        pg.T(XR - 7.8, YB + R / 2, self.version, 2.5)

    # ----------------------------------------------------------------------------------------- строки
    def _row(self, pg, y, idx, sym, d):
        lab = "%s%02d" % (sym, idx) if sym else "%02d" % idx
        pg.T(XL + 6.5, y + R / 2, lab, 2.5)
        if sym == "А":
            xx = XL + 13
            for w, v in zip([c[0] for c in COLS_A[1:]], [d["ceh"], d["uch"], d["rm"], d["num"], d["name"], d["docs"]]):
                pg.T(xx + (1.0 if w > 30 else w / 2), y + R / 2, v, 3.0, ha="left" if w > 30 else "center",
                     maxw=w - 2)
                xx += w
        elif sym == "Б":
            xx = XL + 13
            pg.T(xx + 1, y + R / 2, d["equip"], 3.0, ha="left", maxw=119.6 - 2)
            xx += 119.6
            for (w, _), v in zip(COLS_B[2:], d["vals"]):
                pg.T(xx + w / 2, y + R / 2, v, 3.0, maxw=w - 1)
                xx += w
        elif sym in ("К", "М") and "vals" in d:
            xx = XL + 13
            for (w, _), v in zip(COLS_K[1:], d["vals"]):
                pg.T(xx + (1.0 if w > 30 else w / 2), y + R / 2, v, 3.0, ha="left" if w > 30 else "center",
                     maxw=w - 2)
                xx += w
        else:
            pg.T(XL + 13 + 1.5, y + R / 2, d.get("text", ""), 3.0, ha="left", maxw=286 - 13 - 3)

    def _grid(self, pg, ytop, n):
        """n строк по 8,5 мм вниз от ytop; риски на границах граф А/Б, вертикаль после графы 1."""
        ticks = set()
        for cols in (COLS_A, COLS_B):
            xx = XL
            for w, _ in cols[:-1]:
                xx += w
                ticks.add(round(xx, 2))
        for i in range(n):
            y = ytop - (i + 1) * R
            pg.L(XL, y, XR, y, E.LW_THIN)
            for x in ticks:
                pg.L(x, y + R - 1.6, x, y + R, E.LW_THIN)
        pg.L(XL + 13, ytop - n * R, XL + 13, ytop)
        pg.L(XL, ytop - n * R, XL, ytop)
        pg.L(XR, ytop - n * R, XR, ytop)

    def render(self, pdf_path, png_prefix=None, dpi=110):
        """Возвращает число листов; не поместившиеся в графы записи - в self.problems."""
        self.problems = []
        n1, n2 = 14, 17
        chunks, i = [], 0
        while i < len(self.rows) or not chunks:
            n = n1 if not chunks else n2
            chunk = self.rows[i:i + n]
            # строки А и Б операции не оставлять последними на листе - переносить вместе с содержанием
            while i + n < len(self.rows) and len(chunk) > 2 and chunk[-1][0] in ("А", "Б"):
                chunk = chunk[:-1]
            chunks.append(chunk)
            i += len(chunk)
        total = len(chunks)
        idx = 3
        with PdfPages(pdf_path) as pdf:
            for pno, chunk in enumerate(chunks, 1):
                pg = _Page(self.problems)
                first = pno == 1
                self._binding(pg, "ГОСТ 3.1118-82 Форма %s" % ("1" if first else "1б"))
                y5 = YIN - R
                self._b5(pg, y5, first, pno, total)
                if first:
                    y12 = y5 - 21.25
                    self._b1b2(pg, y12)
                    # М01 и М02
                    ym1 = y12 - R
                    pg.box(XL, ym1, 286, R)
                    pg.L(XL + 13, ym1, XL + 13, ym1 + R)
                    pg.L(XR - 41.6, ym1 - 12.75, XR - 41.6, ym1 + R)
                    pg.T(XL + 6.5, ym1 + R / 2, "М01", 2.5)
                    pg.T(XL + 14.5, ym1 + R / 2, self.material, 3.0, ha="left", maxw=231.4 - 3)
                    pg.T(XR - 41.6 + 1.5, ym1 + R / 2, self.material_row.get("note", ""), 2.5, ha="left", maxw=39)
                    ym2 = ym1 - 12.75
                    pg.box(XL, ym2, 286, 12.75)
                    pg.L(XL, ym2 + R, XR - 41.6, ym2 + R, E.LW_THIN)
                    pg.cols(XL, ym2 + R, COLS_M02, r)
                    xx = XL
                    for w, _ in COLS_M02[:-1]:
                        xx += w
                        pg.L(xx, ym2, xx, ym2 + R)
                    pg.T(XL + 6.5, ym2 + R / 2, "М02", 2.5)
                    vals = [self.material_row.get(k, "") for k in ("code", "ev", "md", "en", "nrash", "kim", "zcode",
                                                                   "profile", "kd", "mz")]
                    xx = XL + 13
                    for (w, _), v in zip(COLS_M02[1:], vals):
                        pg.T(xx + w / 2, ym2 + R / 2, v, 3.0, maxw=w - 1)
                        xx += w
                    yh = ym2
                    heads = [COLS_A, COLS_B]
                else:
                    y12 = y5 - 12.75
                    self._b1a(pg, y12)
                    yh = y12
                    heads = [COLS_A, COLS_B, COLS_K]
                for cols in heads:
                    yh -= r
                    pg.box(XL, yh, 286, r)
                    pg.cols(XL, yh, cols, r)
                nrows = n1 if first else n2
                self._grid(pg, yh, nrows)
                for k, (sym, d) in enumerate(chunk):
                    self._row(pg, yh - (k + 1) * R, idx, sym, d)
                    idx += 1
                idx += nrows - len(chunk)
                self._b6(pg)
                pdf.savefig(pg.fig)
                if png_prefix:
                    pg.fig.savefig("%s_%d.png" % (png_prefix, pno), dpi=dpi)
                plt.close(pg.fig)
        return total
