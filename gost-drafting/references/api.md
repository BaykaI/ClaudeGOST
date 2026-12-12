# Скрипты скилла: API и примеры

## Механические чертежи по архиву

Для [архивной компоновки ЕСКД](archive-eskd.md) импортируй `ArchiveSheet`, `ArchiveSpec`, `check_tip` и `check_assembly` из `scripts/archive_eskd.py`. Импорт выполняется после добавления `scripts` в путь поиска Python.

- `sh = ArchiveSheet(fmt, title, code, material="", scale="1:1", mass="")` принимает аргументы `eskd.Sheet` после массы по имени. Обозначение определяет тип документа. Для эскиза без материала передай `sketch=True` и явно напиши «Эскиз» на листе.
- `sh.tnotes(items)` оставляет колонку 178 мм для СБ, 180 мм для остальных листов. Сначала зарезервируй её высоту, затем расставляй виды. `sh.coordinates(x, y, title, rows)` принимает последовательность пар (Y, X) в порядке обхода. Начало таблицы в левом верхнем углу. Значения заранее округли с учётом точности конкретного профиля.
- `sh.position(tip, shelf, n, rings=loops)` проверяет точку по видимым контурам детали с вырезами. Переведи в мм листа и точку, и каждый контур. При `contour=True` ставится стрелка к кромке. Если контуров нет, проверь точки вручную. `check_tip(tip, loops)` отдельно возвращает текст замечания или пустую строку.
- `spec = ArchiveSpec(product, base)` имеет интерфейс `textdocs.Spec`. Полное обозначение СБ должно присутствовать в разделе «Документация». Перед выпуском проверь `check_assembly(spec, sheets, omitted=reasons)`. Передай все листы СБ и словарь обоснованных исключений по номерам позиций. Без исключений достаточно двух аргументов. Требуется пустой список замечаний.
- Проверь `sh.check()`, `normcheck.lint_sheet(sh)` и результат `spec.render(...)`. Вызови `sh.export(folder, name, pdf)` с именем без расширения, содержащим полное обозначение, и путём PDF или открытым `PdfPages`. Метод проверяет лист и пишет PDF, PNG и DXF. После записи фигура закрыта.

Примеры проверок и вызовов — [компоновка листов](../examples/selftest_eskd.py) и [разрезы и DXF](../examples/selftest_sections.py).

## Подключение библиотеки

Все в `scripts/`; запуск с `sys.path.insert(0, "<путь к скиллу>/scripts")`. Зависимости: matplotlib, numpy;
DXF - `ezdxf` (`pip install ezdxf`); точные метрики шрифта - `fontTools` (необязательно).
Шрифт ГОСТ: ищется автоматически (Windows Fonts: GOST_BU.ttf, GOST type B/A, ISOCPEUR; Linux ~/.fonts) или
`ESKD_FONT=путь.ttf`. Нет шрифта - DejaVu Sans (читаемо, но не ГОСТ - предупредить пользователя).

## eskd.py - графические документы
```python
import eskd as E
sh = E.Sheet("A3", "Корпус", "МГТУ.731143.010", "Д16Т ГОСТ 4784-2019", E.scale_str(1), "0,12",
             form="1", liter="О", ver=None, zones=False, g2425=False,
             people={"Разраб.": ""}, dates={})          # form "1" | "2" | "2a"; doc="drawing" | "text"
v = E.V(sh, ox, oy, k)                                 # вид: модельные мм -> мм листа
v.rect(x0, y0, x1, y1); v.poly(pts); v.circle(x, y, r); v.arc(x, y, r, a0, a1); v.hidden(p, q); v.center(p, q)
v.cross(x, y, r)                                       # центровые
v.hatch([внешний_контур, вырез1, ...], step=2.0, angle=45, phase=0)   # шаг и сдвиг по нормали в мм листа
v.dim(p, q, off, "40", "h"|"v"|"a", tol=("+0,1", "-0,05"))   # линейный размер с отклонениями
sh.diam(c, r, ang, "⌀10H7"); sh.radius(c, r, ang, "R5"); sh.angle_dim(c, r, a0, a1, "30°")
sh.leader(tip, pos, "4 отв. ⌀3,2", under="")            # выноска с полкой
sh.position(tip, pos, 3)                               # номер позиции СБ (точка, полка, шрифт 5)
sh.join_mark(tip, pos, "solder"|"glue", text="ПОС61")    # знак неразъёмного соединения ГОСТ 2.313
sh.wave(p, q); sh.zigzag(p, q)                         # обрывы
E.rough(sh, pos, "Ra 1,6", tip=...)   # pos - точка присоединения выноски; полка уходит от tip
E.rough_on_ext(sh, x, ytop, ya, "Ra 0,8"); E.gen_rough(sh, "Ra 3,2")
E.gen_rough_none(sh)
E.fcf(sh, x, y, ["pos", "⌀0,02(M)", "А", "Б"], tip=..., side="left"); E.datum(sh, base, (0, -1), "А")
E.cutmark(sh, p_внешний, d_к_изображению, "А", взгляд); E.view_label(sh, x, y, "А-А", scale="2:1")
E.view_arrow(sh, tip, d, "Б"); E.detail_circle(sh, c, r, "В", pos, ang=None); E.chamfer_dim(sh, xl, yb, c, "1×45°")
E.hole_sign(sh, c, "plus"|"x"|"tri"|"square"|"diamond"|"hex"|"dot"|"ring", s=2.5)   # условный знак отверстия
sh.table(x, y, cols, rows, widths, h=7, title="Таблица отверстий"); sh.tnotes([...])
print(sh.check())   # должно быть [] - полный список проверок в docstring Sheet.check()
# Свой знак/объект из примитивов - одной группой и с габаритом, иначе check() не отличит его линии от чужих:
with sh.group("fcf"):          # род группы: dim | leader | fcf | datum | rough | table | ugo | wire | label ...
    sh._kind = "leader"        # род следующих линий: ext | dimline | leader | shelf | wire | mark | cut
    ...
    sh.box(x0, y0, x1, y1, "рамка допуска")   # чужие линии и надписи в этот габарит заходить не должны
# Проблемы, найденные при построении (не влезло в графу), копятся в sh.notes и попадают в check().
sh.to_dxf("лист.dxf"); sh.save(pdf_pages_или_путь, png="лист.png", dpi=110, svg=None)
```
Многолистовой документ: `from matplotlib.backends.backend_pdf import PdfPages; with PdfPages(path) as pdf:` -
первый лист `form="1"`, остальные `form="2a", sheet="2"`; `sheets` - только на первом.
Ширина текста: `E.tw(s, size)` (мм, по глифам), перенос: `E.wrap_mm(text, width, size)`.

## textdocs.py - спецификация и перечень элементов
```python
import textdocs as T
sp = T.Spec("Модуль", "МГТУ.468332.362", org="", liter="О", reserve=1)
sp.section("Документация"); sp.item(fmt="A1", des="МГТУ.468332.362СБ", name="Сборочный чертёж")
sp.section("Детали"); sp.item(fmt="A2", des="МГТУ.758755.361", name="Плата печатная", qty=1)
sp.section("Стандартные изделия")
for it in T.sort_standard(list_of_dicts): sp.item(name=f"{it['name']} {it['size']} {it['std']}", qty=it['qty'])
sp.section("Прочие изделия"); sp.item(name="Микросхема ADS1299IPAGR, Texas Instruments", qty=2, note="DA1, DA2")
sp.section("Материалы"); sp.item(name="Припой ПОС 61 ГОСТ 21931-76", qty="0,01", note="кг")
problems = sp.render("Спецификация.pdf", png_prefix="sp")          # [] - без наездов

pe = T.PE("Модуль", "МГТУ.468332.362ПЭ3", heads=True)
pe.add("R1", "Резистор 0603 10 кОм ±1 % RC0603FR-0710KL Yageo"); pe.device("A1", "Модуль ESP32-S3-DevKitC-1")
pe.render("ПЭ3.pdf", png_prefix="pe")
```

## kicad_pe3.py - ПЭ3 из KiCad
`python kicad_pe3.py board.kicad_sch --product "..." --code МГТУ.468332.362ПЭ3 --out ПЭ3.pdf --png pe [--dnp skip]`
Читает иерархию листов, пропускает power-символы и in_bom=no; DNP -> «Не устанавливать». Наименование: поле
«Наименование» / сборка из Value (10k -> 10 кОм, 4u7 -> 4,7 мкФ), типоразмера, Tolerance, Voltage, MPN, Manufacturer.
Также принимает BOM CSV. Печатает предупреждения (префиксы не по ГОСТ 2.710, пропуски номеров).

## gerber.py, kicad_fp.py - плата по файлам изготовления
`g = gerber.read_gerber(path)` (вспышки, линии, регионы, атрибуты X2), `gerber.pads_by_pin(g)`,
`gerber.read_drill(path)` (отверстия и пазы G85), `gerber.outline(g_edge)`.
`fp = kicad_fp.read_kicad_mod(path)`; `T, err = kicad_fp.fit_transform(fp, (X, Y), rot, side, pads, ref)`;
`body = kicad_fp.place(fp, T)` -> внешний контур/внутренние линии/окружности/габарит; `box_from_pads(...)`.
Полный пример (чертёж платы, ПЭ3, спецификация, СБ с выносными элементами, наглядный лист) - `examples/pcb_meteo/`.

## kicad_pcb.py, pcb_asm.py - СБ и чертёж платы из проекта KiCad
`d = kicad_pcb.load_board("x.kicad_pcb")` -> outline, comps (контуры F.Fab/B.Fab на месте, площадки, dnp,
свойства), npth (крепёжные), pegs, pth, vias (с размерами площадок), stackup. Та же структура, что у Gerber-пути.
`pcb_asm.configure(k, W, H, dk, rot=0|-90)`; `pcb_asm.draw_side(sh, d, "top"|"bottom", ox, oy, area,
details=[...])` -> расстановка обозначений без наложений; `pcb_asm.draw_detail(...)` - выносной элемент;
`pcb_asm.variants_block(sh, x, y_top, width, [dict(kind, size, k, note)])` - варианты установки;
`pcb_asm.stack_layers(d["stackup"])`, `stackup_section(...)`, `stackup_table(...)` - структура МПП.
`sh.dim(..., boxed=True)` - теоретически точный размер в рамке. Примеры: `examples/pcb_psm/`.

## kicad_wks.py - рамка ЕСКД для KiCad
`python kicad_wks.py eskd.kicad_wks [--face "GOST type B"] [--scale 2:1] [--preview A3 preview.png]` -
форма 1 на первом листе, 2а (2023) на остальных, графы 19-23, 26, «Копировал/Формат». Соответствие полей - в
docstring (Заголовок -> графа 1, Комментарий 1 -> обозначение, 2 -> наименование документа, 3...7 -> фамилии).

## ugo.py - УГО для схем на листе eskd
`resistor, capacitor, inductor, fuse, quartz, diode(kind=''|'zener'|'schottky'|'led'), bjt, mosfet, ic, battery,
switch(button=), antenna, ground(kind='earth'|'chassis'), power_label, net_label, wire, junction, connector_table,
block, flow`. Функции возвращают координаты выводов: `p = U.resistor(sh, (x, y), 0, "R1"); U.wire(sh, [p["2"], ...])`.

## techcards.py - маршрутная карта
```python
from techcards import MK
mk = MK(product="...", product_code="МГТУ.468332.362", doc_code="МГТУ.10188.00001", org="МГТУ", liter="О",
        people={"Разраб.": "", "Н. контр.": ""}, doc_name="Сборка и монтаж", file_name="МК.pdf", version="1")
mk.op("005", "Комплектовочная", docs="", equip="Стол монтажный", prof="", razr="", kr="1",
      steps=["Укомплектовать ... по МГТУ.468332.362ПЭ3"], tools=["Пинцет", "Лупа ЛП-1-4х"],
      parts=[("Плата печатная", "МГТУ.758755.361", "", "шт", "1", "1", "")])
mk.render("МК.pdf", png_prefix="mk")
```

## normcheck.py - машинный нормоконтроль
`lint_sheet(sh)`, `lint_tt([...])`, `lint_text(s)`, `check_code("МГТУ.468332.362СБ")`,
`check_refs(refs_схемы, refs_ПЭ3)`, `expand_refs("R1...R4, C8")`. CLI: `python normcheck.py code ...`,
`python normcheck.py tt tt.txt`.

## simple.py - наглядный («попсовый») чертёж пользователя
Для новых наглядных листов применяй [архивный шаблон](illustrated.md) из `scripts/archive_simple.py`.
`ArchiveSimple(head, ns)` наследует `simple.Simple`. Используй `new_sheet(n, title, foot)`, `positions`, `composition`, `legend`.
`save(pdf, fig, png)` проверяет обрамление и пересечения до записи. Проверка шаблона — `python examples/selftest_archive.py`.

## examples/
`make_examples.py` - эталонные листы: деталь (A4, разрез, допуски, шероховатость), СБ + спецификация, Э3 + ПЭ3,
МК. Запускать после правок библиотеки (регрессия): все `check()` должны быть пустыми.
