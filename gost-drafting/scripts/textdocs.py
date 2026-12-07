# -*- coding: utf-8 -*-
"""Текстовые документы ЕСКД, разбитые на графы: спецификация (ГОСТ Р 2.106-2019, форма 1/1а) и перечень элементов
(ГОСТ 2.701-2008, код ПЭ + код схемы, напр. ПЭ3). Лист A4, основная надпись ГОСТ Р 2.104-2023: форма 2 на первом листе,
форма 2а на последующих; графы 26 нет (только графические документы). Строки - 8 мм, заголовок таблицы - 15 мм.

    from textdocs import Spec, PE
    sp = Spec("Модуль усилителя", "МГТУ.468332.362")
    sp.section("Документация");      sp.item(fmt="A1", des="МГТУ.468332.362СБ", name="Сборочный чертёж")
    sp.section("Детали");            sp.item(fmt="A3", des="МГТУ.758755.361", name="Плата печатная", qty=1)
    sp.section("Прочие изделия");    sp.item(name="Микросхема ADS1299IPAGR", qty=2)
    sp.render("out/МГТУ.468332.362 Спецификация.pdf", png_prefix="out/sp")   # -> список проблем check()

    pe = PE("Модуль усилителя", "МГТУ.468332.362ПЭ3")
    pe.add("R1", "Резистор 0603 10 кОм ±1 % RC0603FR-0710KL")  ... или pe.extend(список словарей)
    pe.render("out/....ПЭ3.pdf")
"""
import re
import textwrap

from matplotlib.backends.backend_pdf import PdfPages

import eskd as E

# --------------------------------------------------------------------------------------------- общие
ROW = 8.0
HEAD = 15.0
TOP = 297 - 5                      # верхняя линия рамки A4


def _wrap(s, width_mm, size):
    """Перенос строки по ширине графы (мм) для шрифта size - по реальной ширине глифов."""
    if not s:
        return [""]
    lim = width_mm - 2.6
    out = []
    for part in str(s).split("\n"):
        words, cur = part.split(" "), ""
        for w in words:
            cand = (cur + " " + w).strip()
            if E.tw(cand, size) <= lim or not cur:
                cur = cand
            else:
                out.append(cur)
                cur = w
        out.append(cur)
    return out or [""]


def _sheet_rows(first):
    """Сколько строк по 8 мм помещается: первый лист - форма 2 (40 мм), последующие - 2а (15 мм)."""
    bottom = 5 + (40 if first else 15)
    return int((TOP - HEAD - bottom) // ROW)


class _GridDoc:
    """База: таблица во всю ширину рамки 185 мм (x = 20...205) на листах A4."""
    cols = []          # [(ширина, заголовок, вертикальный_ли_заголовок)]
    X0 = 20.0

    def __init__(self, title, code, org="", liter="", people=None, dates=None, ver=None, size=E.S35):
        self.title, self.code, self.org, self.liter = title, code, org, liter
        self.people, self.dates, self.ver = people or {}, dates or {}, ver
        self.size = size
        self.rows = []                                   # каждая - dict: {'cells': [...], 'kind': ...}

    # -- вывод
    def _pages(self):
        pages, i, first = [], 0, True
        rows = self.rows[:]
        while i < len(rows) or not pages:
            n = _sheet_rows(first)
            chunk = rows[i:i + n]
            # заголовок раздела не должен оставаться последней строкой листа
            if i + n < len(rows) and chunk and chunk[-1].get("kind") in ("section", "group"):
                chunk = chunk[:-1]
            pages.append(chunk)
            i += len(chunk) if chunk else n
            first = False
        return pages

    def _draw_page(self, sh, chunk, first):
        x0 = self.X0
        widths = [c[0] for c in self.cols]
        bottom = sh.stamp_top
        ytop = TOP
        sh.line((x0, ytop - HEAD), (x0 + 185, ytop - HEAD), E.LW_MAIN, track=False)
        xx = x0
        for w, head, vert in self.cols:
            if vert:
                sh.text(xx + w / 2, ytop - HEAD / 2, head, size=E.S25, rot=90, track=False)
            else:
                ls = head.split("\n")
                for k, t in enumerate(ls):
                    sh.text(xx + w / 2, ytop - HEAD / 2 + (len(ls) - 1) * 2.0 - 4.0 * k, t,
                            size=E.S35 if len(ls) == 1 and E.tw(t) < w - 2 else E.S25, track=False)
            xx += w
            if xx < x0 + 184.9:
                sh.line((xx, ytop), (xx, bottom), E.LW_MAIN, track=False)
        nrows = int((ytop - HEAD - bottom) // ROW)
        for r in range(1, nrows + 1):
            y = ytop - HEAD - r * ROW
            if y - bottom > 0.5:
                sh.line((x0, y), (x0 + 185, y), E.LW_THIN, track=False)
        for r, row in enumerate(chunk):
            yc = ytop - HEAD - r * ROW - ROW / 2 - 0.2
            self._draw_row(sh, row, yc, widths)

    def _cell(self, sh, xx, w, yc, s, align, size=None):
        if s in (None, ""):
            return
        s = str(s)
        sz = size or self.size
        while E.tw(s, sz) > w - 2.0 and sz > E.S25 * 0.8:
            sz -= 0.02
        if E.tw(s, sz) > w - 1.0:
            sh.notes.append("«%s» не помещается в графу %g мм - перенести на следующую строку" % (s[:40], w))
        if align == "c":
            sh.text(xx + w / 2, yc, s, size=sz, track=False)
        else:
            sh.text(xx + 1.2, yc, s, ha="left", size=sz, track=False)

    def render(self, pdf_path, png_prefix=None, dpi=110, dxf_prefix=None):
        """PDF (все листы), по желанию PNG/DXF каждого листа. Возвращает список проблем check()."""
        pages = self._pages()
        problems = []
        with PdfPages(pdf_path) as pdf:
            for i, chunk in enumerate(pages, 1):
                first = i == 1
                sh = E.Sheet("A4", self.title, self.code, form="2" if first else "2a", doc="text",
                             sheet=str(i), sheets=str(len(pages)) if first else "", org=self.org if first else "",
                             liter=self.liter if first else "", people=self.people if first else None,
                             dates=self.dates if first else None, ver=self.ver)
                self._draw_page(sh, chunk, first)
                bad = sh.check()
                if bad:
                    problems.append("лист %d: %s" % (i, "; ".join(bad[:8])))
                if dxf_prefix:
                    sh.to_dxf("%s_%d.dxf" % (dxf_prefix, i))
                sh.save(pdf, png=("%s_%d.png" % (png_prefix, i)) if png_prefix else None, dpi=dpi)
        return problems


# --------------------------------------------------------------------------------------------- спецификация
SPEC_SECTIONS = ["Документация", "Комплексы", "Сборочные единицы", "Детали", "Стандартные изделия", "Прочие изделия",
                 "Материалы", "Комплекты"]
_NO_POS = {"Документация", "Комплексы"}


class Spec(_GridDoc):
    """Спецификация ГОСТ Р 2.106-2019, форма 1 (первый лист) и 1а (последующие):
    Формат 6 | Зона 6 | Поз. 8 | Обозначение 70 | Наименование 63 | Кол. 10 | Примечание 22 (= 185 мм).
    Позиции нумеруются автоматически по порядку записи (кроме «Документация» и «Комплексы»); pos='' - не нумеровать,
    pos=число - задать явно (резерв номеров). reserve - пустых строк после раздела (резерв для изменений)."""
    cols = [(6, "Формат", True), (6, "Зона", True), (8, "Поз.", True), (70, "Обозначение", False),
            (63, "Наименование", False), (10, "Кол.", False), (22, "Приме-\nчание", False)]

    def __init__(self, product, code, reserve=1, **kw):
        super().__init__(product, code, **kw)
        self.reserve = reserve
        self._pos = 0
        self._sec = None

    def section(self, name):
        if self._sec is not None:
            self.rows += [{"kind": "blank"}] * self.reserve
        self._sec = name
        self.rows.append({"kind": "section", "name": name})
        self.rows.append({"kind": "blank"})

    def item(self, des="", name="", qty="", note="", fmt="", zone="", pos=None):
        """des - обозначение (одна строка, без переноса!), name - наименование (переносится), qty - кол-во
        (для материалов - с единицей: «0,05 кг» или число, а единица - в примечании)."""
        if pos is None and self._sec not in _NO_POS:
            self._pos += 1
            pos = self._pos
        elif isinstance(pos, int):
            self._pos = pos
        if E.tw(des) > 68:
            raise ValueError("обозначение не помещается в графу (запись в одну строку, ГОСТ Р 2.106): %s" % des)
        nl = _wrap(name, 63, self.size)
        tl = _wrap(note, 22, E.S25 if note and E.tw(note) > 20 else self.size)
        n = max(len(nl), len(tl))
        for k in range(n):
            self.rows.append({"kind": "item" if k == 0 else "cont",
                              "cells": [fmt if k == 0 else "", zone if k == 0 else "", (pos or "") if k == 0 else "",
                                        des if k == 0 else "", nl[k] if k < len(nl) else "",
                                        (qty if k == 0 else ""), tl[k] if k < len(tl) else ""]})

    def blank(self, n=1):
        self.rows += [{"kind": "blank"}] * n

    def _draw_row(self, sh, row, yc, widths):
        x = self.X0
        if row["kind"] == "section":
            xs = x + sum(widths[:4])
            w = widths[4]
            sh.text(xs + w / 2, yc, row["name"], size=self.size, track=False)
            tw = E.tw(row["name"], self.size)
            sh.line((xs + w / 2 - tw / 2, yc - 2.2), (xs + w / 2 + tw / 2, yc - 2.2), E.LW_THIN, track=False)
            return
        if row["kind"] == "blank":
            return
        align = ["c", "c", "c", "l", "l", "c", "l"]
        for w, s, a in zip(widths, row["cells"], align):
            self._cell(sh, x, w, yc, s, a, size=E.S25 if w <= 8 and len(str(s)) > 2 else None)
            x += w


def sort_standard(items):
    """Стандартные изделия (ГОСТ Р 2.106 п. 4.2.6): по категориям стандартов (ГОСТ, ГОСТ Р, ОСТ, СТО), внутри - по
    алфавиту наименований, затем по обозначению стандарта, затем по возрастанию основных параметров/размеров.
    items: [{'name': 'Винт', 'size': 'М3-6gx8', 'std': 'ГОСТ 17473-80', ...}]"""
    cat = {"ГОСТ": 0, "ГОСТ Р": 1, "ОСТ": 2, "РСТ": 3, "СТО": 4}

    def key(it):
        std = it.get("std", "")
        c = 1 if std.startswith("ГОСТ Р") else next((v for k, v in cat.items() if std.startswith(k)), 9)
        nums = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", it.get("size", ""))]
        return (c, it.get("name", ""), std, nums)
    return sorted(items, key=key)


# --------------------------------------------------------------------------------------------- перечень элементов
# ГОСТ 2.710-81, табл. 1 и 2: буквенные коды -> заголовки групп в перечне
GROUP_NAMES = {
    "A": "Устройства", "AA": "Регуляторы тока", "AK": "Блоки реле", "AS": "Устройства", "B": "Преобразователи",
    "BA": "Громкоговорители", "BB": "Элементы магнитострикционные", "BD": "Детекторы", "BE": "Сельсины-приёмники",
    "BF": "Телефоны (капсюли)", "BK": "Датчики тепловые", "BL": "Фотоэлементы", "BM": "Микрофоны",
    "BP": "Датчики давления", "BQ": "Пьезоэлементы", "BR": "Датчики частоты вращения", "BS": "Звукосниматели",
    "BV": "Датчики скорости", "C": "Конденсаторы", "D": "Микросхемы", "DA": "Микросхемы аналоговые",
    "DD": "Микросхемы цифровые", "DS": "Устройства хранения информации", "DT": "Устройства задержки",
    "E": "Элементы разные", "EK": "Нагреватели", "EL": "Лампы осветительные", "ET": "Пиропатроны",
    "F": "Предохранители", "FA": "Элементы защиты по току", "FP": "Элементы защиты по току инерционные",
    "FU": "Предохранители плавкие", "FV": "Разрядники", "G": "Источники питания", "GB": "Батареи",
    "GC": "Синхронные компенсаторы", "GE": "Возбудители генераторов", "H": "Устройства индикационные и сигнальные",
    "HA": "Приборы звуковой сигнализации", "HG": "Индикаторы символьные", "HL": "Приборы световой сигнализации",
    "K": "Реле", "KA": "Реле токовые", "KH": "Реле указательные", "KK": "Реле электротепловые", "KM": "Контакторы",
    "KT": "Реле времени", "KV": "Реле напряжения", "L": "Дроссели", "LL": "Дроссели люминесцентного освещения",
    "M": "Двигатели", "P": "Приборы", "PA": "Амперметры", "PC": "Счётчики импульсов", "PF": "Частотомеры",
    "PI": "Счётчики активной энергии", "PK": "Счётчики реактивной энергии", "PR": "Омметры",
    "PS": "Регистрирующие приборы", "PT": "Часы", "PV": "Вольтметры", "PW": "Ваттметры",
    "Q": "Выключатели и разъединители", "QF": "Выключатели автоматические", "QK": "Короткозамыкатели",
    "QS": "Разъединители", "R": "Резисторы", "RK": "Терморезисторы", "RP": "Потенциометры", "RS": "Шунты",
    "RU": "Варисторы", "S": "Устройства коммутационные", "SA": "Выключатели", "SB": "Выключатели кнопочные",
    "SF": "Выключатели автоматические", "SL": "Выключатели", "SP": "Выключатели", "SQ": "Выключатели",
    "SR": "Выключатели", "SK": "Выключатели", "T": "Трансформаторы", "TA": "Трансформаторы тока",
    "TS": "Электромагнитные стабилизаторы", "TV": "Трансформаторы напряжения",
    "U": "Преобразователи", "UB": "Модуляторы", "UI": "Дискриминаторы", "UR": "Демодуляторы",
    "UZ": "Преобразователи частоты", "V": "Приборы электровакуумные и полупроводниковые", "VD": "Диоды",
    "VL": "Приборы электровакуумные", "VS": "Тиристоры", "VT": "Транзисторы", "VU": "Сборки",
    "W": "Линии и элементы СВЧ, антенны", "WA": "Антенны", "WE": "Ответвители", "WK": "Короткозамыкатели",
    "WS": "Вентили", "WT": "Трансформаторы, неоднородности, фазовращатели", "WU": "Аттенюаторы",
    "X": "Соединения контактные", "XA": "Токосъёмники", "XP": "Вилки", "XS": "Розетки",
    "XT": "Соединения разборные", "XW": "Соединители высокочастотные", "Y": "Устройства механические",
    "YA": "Электромагниты", "YB": "Тормоза", "YC": "Муфты", "YH": "Плиты электромагнитные",
    "Z": "Устройства согласующие, фильтры, ограничители", "ZL": "Ограничители", "ZQ": "Фильтры кварцевые",
}

# частые не-ГОСТ префиксы KiCad/Altium -> коды ГОСТ 2.710 (предложение для переименования на схеме)
FOREIGN_PREFIX = {"U": "DA/DD", "IC": "DA/DD", "J": "X/XS/XP", "P": "XP", "CN": "X", "Y": "ZQ/BQ", "Q": "VT", "D": "VD",
                  "LED": "HL", "SW": "SA/SB", "FB": "L", "TP": "X", "F": "FU", "K": "K", "BT": "GB", "ANT": "WA",
                  "RV": "RU", "TH": "RK", "MH": "—", "H": "—"}

_REF = re.compile(r"^([A-Za-zА-Яа-я]+)(\d+)(.*)$")


def refkey(ref):
    m = _REF.match(ref)
    return (m.group(1).upper(), int(m.group(2)), m.group(3)) if m else (ref, 0, "")


class PE(_GridDoc):
    """Перечень элементов ГОСТ 2.701-2008: Поз. обозначение 20 | Наименование 110 | Кол. 10 | Примечание 45.
    Порядок: группы по алфавиту буквенных кодов, внутри - по возрастанию номера; одинаковые элементы с ПОДРЯД
    идущими номерами - одной строкой («R3, R4», «C8...C12»); заголовок группы - в графе «Наименование» по центру,
    подчёркнут не обязательно (подчёркивают наименования устройств/функциональных групп - see device())."""
    cols = [(20, "Поз.\nобозна-\nчение", False), (110, "Наименование", False), (10, "Кол.", False),
            (45, "Примечание", False)]

    def __init__(self, product, code, heads=True, min_group=2, **kw):
        """product - наименование изделия (графа 1: «<product>\\nПеречень элементов»), code - обозначение с ПЭ3."""
        super().__init__(product + "\nПеречень элементов", code, **kw)
        self.items = []
        self.heads, self.min_group = heads, min_group

    def add(self, ref, name, note="", group=None):
        self.items.append({"ref": ref, "name": name, "note": note, "group": group})

    def extend(self, items):
        for it in items:
            self.add(it["ref"], it["name"], it.get("note", ""), it.get("group"))

    def device(self, ref, name, qty=1, note=""):
        """Устройство/функциональная группа (A1...) - наименование подчёркивают, сверху пустая строка, снизу пустая."""
        self.items.append({"ref": ref, "name": name, "note": note, "device": True, "qty": qty})

    def build(self):
        items = sorted(self.items, key=lambda it: refkey(it["ref"]))
        groups = []
        for it in items:
            pre = it.get("group") or refkey(it["ref"])[0]
            if groups and groups[-1][0] == pre:
                groups[-1][1].append(it)
            else:
                groups.append((pre, [it]))
        self.rows = []
        for gi, (pre, its) in enumerate(groups):
            if gi:
                self.rows.append({"kind": "blank"})
            if its[0].get("device"):
                for it in its:
                    self.rows.append({"kind": "dev", "cells": [it["ref"], it["name"], str(it.get("qty", 1)),
                                                               it["note"]]})
                    self.rows.append({"kind": "blank"})
                continue
            if self.heads and len(its) >= self.min_group and pre in GROUP_NAMES:
                self.rows.append({"kind": "group", "name": GROUP_NAMES[pre]})
            run = []
            for it in its:
                if run and it["name"] == run[-1]["name"] and it["note"] == run[-1]["note"] \
                        and refkey(it["ref"])[1] == refkey(run[-1]["ref"])[1] + 1 and not refkey(it["ref"])[2]:
                    run.append(it)
                else:
                    if run:
                        self._emit(run)
                    run = [it]
            if run:
                self._emit(run)
        return self.rows

    def _emit(self, run):
        if len(run) == 1:
            pos = run[0]["ref"]
        elif len(run) == 2:
            pos = "%s, %s" % (run[0]["ref"], run[1]["ref"])
        else:
            pos = "%s...%s" % (run[0]["ref"], run[-1]["ref"])
        nl = _wrap(run[0]["name"], 110, self.size)
        tl = _wrap(run[0]["note"], 45, self.size)
        pl = [pos] if E.tw(pos, self.size) <= 18.5 else [run[0]["ref"] + ",", run[-1]["ref"]] if len(run) == 2 else \
            [run[0]["ref"] + "...", run[-1]["ref"]]
        n = max(len(nl), len(tl), len(pl))
        for k in range(n):
            self.rows.append({"kind": "item" if k == 0 else "cont",
                              "cells": [pl[k] if k < len(pl) else "", nl[k] if k < len(nl) else "",
                                        str(len(run)) if k == 0 else "", tl[k] if k < len(tl) else ""]})

    def render(self, pdf_path, **kw):
        if not self.rows:
            self.build()
        return super().render(pdf_path, **kw)

    def _draw_row(self, sh, row, yc, widths):
        x = self.X0
        if row["kind"] in ("group",):
            xs = x + widths[0]
            sh.text(xs + widths[1] / 2, yc, row["name"], size=self.size, track=False)
            return
        if row["kind"] == "blank":
            return
        if row["kind"] == "dev":
            xs = x + widths[0]
            tw = E.tw(row["cells"][1], self.size)
            sh.line((xs + 1.2, yc - 2.2), (xs + 1.2 + tw, yc - 2.2), E.LW_THIN, track=False)
        for w, s, a in zip(widths, row["cells"], ["l", "l", "c", "l"]):
            self._cell(sh, x, w, yc, s, a)
            x += w
