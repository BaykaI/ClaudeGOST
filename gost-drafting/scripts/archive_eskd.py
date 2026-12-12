"""Оформление механических чертежей по архиву. Единицы координат — мм листа."""
from collections import Counter
from decimal import Decimal
import math
import eskd as E
import normcheck as N
import textdocs as T


def _check_code(code):
    errors = N.check_code(code)
    if errors:
        raise ValueError(" / ".join(errors))


def check_tip(point, rings, radius=0.5, *, contour=False):
    """Проверка центра и краёв точки по видимым контурам, включая вырезы."""
    loops = [list(r) for r in rings]
    if not loops or min(map(len, loops)) < 3 or radius < 0:
        raise ValueError("Нужны замкнутые контуры и неотрицательный радиус")
    if not contour and not sum(E._in_poly(point, loop) for loop in loops) % 2:
        return "центр точки за пределами изображения детали или в вырезе"
    x, y = point
    dist = math.inf
    for loop in loops:
        for (u, v), (a, b) in zip(loop, loop[1:] + loop[:1]):
            dx, dy = a-u, b-v
            d2 = dx*dx + dy*dy
            t = max(0, min(1, ((x-u)*dx + (y-v)*dy) / d2)) if d2 else 0
            dist = min(dist, math.hypot(x-u-t*dx, y-v-t*dy))
    if contour and dist > E.LW_MAIN / 2:
        return "стрелка не попадает на контур детали"
    if not contour and dist < radius - 1e-6:
        return "точка выходит за кромку, сместите её или укажите контур стрелкой"
    return ""


class ArchiveSheet(E.Sheet):
    """Чертёж детали, СБ, ВО или ГЧ. По умолчанию ТТ над основной надписью."""

    def __init__(self, fmt, title, code, material="", scale="1:1", mass="", *, sketch=False, **kw):
        _check_code(code)
        if not title.strip() or kw.get("doc", "drawing") != "drawing":
            raise ValueError("Укажите наименование графического документа")
        self.code = code
        self.sketch = sketch
        self.suffix = N.RE_CODE.fullmatch(code).group("doc") or ""
        self.item_numbers = set()
        if self.suffix and material:
            raise ValueError("Графа 3 предназначена для материала детали")
        if not self.suffix and not sketch and not material.strip() and kw.get("form", "1") == "1":
            raise ValueError("Для рабочего чертежа детали требуется материал. Для эскиза укажите sketch=True")
        if scale:
            a, b = map(float, scale.replace(",", ".").split(":"))
            if b <= 0 or a <= 0 or E.scale_str(a / b) != scale:
                raise ValueError("Проверьте масштаб по ГОСТ 2.302")
        super().__init__(fmt, title, code, material, scale, mass, **kw)
        self._codes = [t for t in self.alltexts if t.get_text() == code]
        self._frame_lines = list(self.ax.lines)

    def tnotes(self, items, x=None, y=None, width=None, title=None, size=E.S25, step=5.0):
        sb = self.suffix == "СБ"
        dx = 5 if sb or self.fmt == "A4" else 4
        x = self.x0 + dx if x is None else x
        y = self.stamp_top + (6 if sb else 5) if y is None else y
        width = (178 if sb else 180) if width is None else width
        if not (self.x0 <= x and 0 < width <= 185 and x + width <= self.x0 + 185
                and self.stamp_top + 5 <= y <= self.stamp_top + 6):
            raise ValueError("В архивной компоновке ТТ размещают одной колонкой над основной надписью")
        if (size, step) != (E.S25, 5):
            raise ValueError("Архивная компоновка ТТ требует высоты 2,5 мм и шага 5 мм")
        start = len(self.rec)
        top = super().tnotes(items, x, y, width, title, size, step)
        for rec in self.rec[start:]:
            if rec[0] == "T" and E.tw(rec[3], rec[4] / 3.5) > width + .01:
                self.notes.append("Строка не помещается в колонку ТТ — " + rec[3][:45])
        return top

    def position(self, tip, pos, n, size=E.S50, ha="left", *, rings=None, contour=False):
        """rings в координатах листа. Для узкой детали можно указать контур стрелкой."""
        if size not in (E.S50, E.S70):
            raise ValueError("Используйте высоту номера позиции 5 или 7 мм")
        if rings is not None:
            message = check_tip(tip, rings, contour=contour)
            if message:
                raise ValueError("Позиция %s — %s" % (n, message))
        self.item_numbers.add(str(n))
        if contour:
            self.leader(tip, pos, str(n), ha=ha, size=size, arrow=True, dot=False)
        else:
            super().position(tip, pos, n, size, ha)

    def coordinates(self, x, y, title, rows):
        """Упорядоченные пары (Y, X) в мм модели, предварительно округлённые по точности профиля."""
        def display(val):
            number = Decimal(str(val).replace(",", "."))
            if not number.is_finite():
                raise ValueError("Координата должна быть конечной")
            return format(number, "f").replace(".", ",")
        data = [[display(a), display(b)] for a, b in rows]
        if not data:
            raise ValueError("Нет ординат")
        if x < 20 or x + 56 > self.W - 5 or y + 7 > self.H - 5 or y - 7 - len(data)*5 < 5:
            raise ValueError("Таблица не помещается в рамку")
        if E.tw(title, E.S35) > 62 or any(E.tw(s, E.S25) > 26 for pair in data for s in pair):
            raise ValueError("Проверьте ширину заголовка или чисел таблицы координат")
        return self.table(x, y, ["Y", "X"], data, [28, 28], h=5, hh=7, size=E.S25, title=title)

    def check(self, *args, **kwargs):
        issues = super().check(*args, **kwargs)
        if (any(abs(a-b) > .01 for a, b in zip(self.fig.get_size_inches()*25.4, (self.W, self.H)))
                or tuple(self.ax.get_xlim()) != (0, self.W) or tuple(self.ax.get_ylim()) != (0, self.H)):
            issues.append("Размер листа или масштаб координат отличается от заданного формата")
        if any(l.axes is not self.ax or not l.get_visible() for l in self._frame_lines):
            issues.append("Нарушена рамка или основная надпись листа")
        portrait = self.H > self.W and self.fmt != "A4"
        expected = [0, 90 if portrait else 180]
        labels = [t for t in self._codes if t in self.ax.texts and t.get_visible() and t.get_text() == self.code]
        if sorted(t.get_rotation() for t in labels) != expected:
            issues.append("Проверьте полное обозначение в графах 2 и 26 и его поворот")
        return issues

    def export(self, folder, name, pdf, *, dpi=110):
        """Записать проверенный лист в PDF и рядом в файлы PNG и DXF."""
        from pathlib import Path
        if Path(name).name != name or self.code not in name:
            raise ValueError("В имени листа должно быть полное обозначение " + self.code)
        bad = self.check()
        if bad:
            raise ValueError(" / ".join(bad))
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self.to_dxf(folder / (name + ".dxf"))
        self.save(pdf, png=folder / (name + ".png"), dpi=dpi)


class ArchiveSpec(T.Spec):
    """Сетка спецификации 1/1а, основные надписи 2/2а из textdocs."""
    cols = list(T.Spec.cols)
    cols[5] = (10, "Кол.", True)

    def __init__(self, product, code, **kw):
        _check_code(code)
        if N.RE_CODE.fullmatch(code).group("doc"):
            raise ValueError("У спецификации базовое обозначение изделия без кода документа")
        super().__init__(product, code, **kw)

    def _pages(self):
        # Заголовок, интервал и первая запись идут вместе. Не делить обычные многострочные записи.
        pages = [[]]
        i = 0
        while i < len(self.rows):
            j = i + 1
            if self.rows[i]["kind"] == "section":
                while j < len(self.rows) and self.rows[j]["kind"] == "blank":
                    j += 1
                if j == len(self.rows) or self.rows[j]["kind"] != "item":
                    raise ValueError("Пустой раздел спецификации — " + self.rows[i]["name"])
                j += 1
            while j < len(self.rows) and self.rows[j]["kind"] == "cont":
                j += 1
            block = self.rows[i:j]
            if len(block) > T._sheet_rows(False):
                raise ValueError("Одна запись превышает вместимость листа. Уточните разбиение")
            if len(pages[-1]) + len(block) > T._sheet_rows(len(pages) == 1):
                if not pages[-1]:
                    raise ValueError("Первая запись не помещается на первом листе")
                pages.append([])
            pages[-1].extend(block)
            i = j
        return pages


def check_assembly(spec, sheets, *, omitted=None):
    """Сверка всех листов одного СБ. omitted — словарь {позиция: основание отсутствия}."""
    sheets = list(sheets)
    out = []
    code = spec.code + "СБ"
    if not sheets or any(sh.code != code for sh in sheets):
        out.append("Обозначение СБ должно быть " + code)
    rows = [r["cells"] for r in spec.rows if r["kind"] == "item"]
    current = None
    listed = False
    for row in spec.rows:
        if row["kind"] == "section":
            current = row["name"]
        if current == "Документация" and row["kind"] == "item" and row["cells"][3] == code:
            listed = True
    if not listed:
        out.append("СБ отсутствует в разделе «Документация»")
    counts = Counter(str(r[2]) for r in rows if r[2] != "")
    shown = {n for sh in sheets for n in sh.item_numbers}
    reasons = {str(n) for n, reason in (omitted or {}).items() if str(reason or "").strip()}
    for msg, nums in [
        ("повторённые позиции спецификации", {n for n, count in counts.items() if count > 1}),
        ("номера вне спецификации", (shown | reasons) - set(counts)),
        ("нет выносок или пояснения", set(counts) - shown - reasons),
        ("показанные позиции ошибочно исключены", shown & reasons),
    ]:
        if nums:
            out.append(msg + " — " + ", ".join(sorted(nums)))
    return out
