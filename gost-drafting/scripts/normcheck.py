# -*- coding: utf-8 -*-
"""Автоматический нормоконтроль (то, что ловится машинно; остальное - чек-листы references/checklists.md).

    from normcheck import lint_sheet, lint_tt, check_code, check_refs
    problems = lint_sheet(sh)              # все надписи листа eskd.Sheet: точка вместо запятой, Ø, латиница, «мм» у
                                           # размеров, двойные пробелы, запрещённые формулировки ТТ, масштаб
    problems = lint_tt(["...", "..."])     # технические требования
    check_code("МГТУ.468332.362СБ")        # обозначение по ГОСТ Р 2.201 (обезличенная система) + код документа
    check_refs(schematic_refs, pe_refs)    # схема <-> перечень элементов

CLI:  python normcheck.py code МГТУ.468332.362СБ
      python normcheck.py tt tt.txt
"""
import re
import sys

# коды документов: ГОСТ Р 2.102-2023 табл. 1, ГОСТ 2.701 (схемы), ГОСТ Р 2.601 (эксплуатационные)
DOC_CODES = {"ЧД", "ЭМД", "ЭСБ", "ЭМ", "СБ", "ВО", "ТЧ", "ГЧ", "МЭ", "МЧ", "УЧ", "ЭСК", "СП", "ВС", "ВД", "ВП", "ВИ",
             "ДП", "ПТ", "ЭП", "ТП", "ПЗ", "ВЭД", "ТУ", "ПМ", "ТБ", "РР", "И", "Д", "ЛУ", "УЛ",
             "РЭ", "ИМ", "ФО", "ПС", "ЭТ", "КИ", "НЗЧ", "НМ", "ЗИ", "УП", "ИС", "ВЭ", "РК"}
SCHEME_KIND = "ЭГПХКВЛРЕС"
SCHEME_TYPE = "01234567"
for k in SCHEME_KIND:
    for t in SCHEME_TYPE:
        DOC_CODES.add(k + t)
        DOC_CODES.add("П" + k + t)          # перечень элементов: ПЭ3
        DOC_CODES.add("Т" + k + t)          # таблица соединений: ТЭ4
DOC_CODES |= {"Д%d" % i for i in range(1, 100)}

RE_CODE = re.compile(r"^(?P<org>[А-ЯЁA-Z0-9]{2,4})\.(?P<cls>\d{6})\.(?P<reg>\d{3})(?P<ver>-\d{2,3})?(?P<doc>[А-ЯЁ]{1,3}\d{0,2})?$")


def check_code(code):
    """Обозначение изделия/документа по ГОСТ Р 2.201-2023 (обезличенная система): ХХХХ.ХХХХХХ.ХХХ[-ХХ][КОД].
    Код организации - 4 знака (буквы русского алфавита по кодификатору; у пользователя условный «МГТУ»)."""
    out = []
    m = RE_CODE.match(code.replace(" ", ""))
    if not m:
        return ["обозначение «%s» не по структуре ХХХХ.ХХХХХХ.ХХХ[-ХХ][код] (ГОСТ Р 2.201)" % code]
    if m.group("doc") and m.group("doc") not in DOC_CODES:
        out.append("код документа «%s» не из ГОСТ Р 2.102 / ГОСТ 2.701 / ГОСТ Р 2.601" % m.group("doc"))
    if re.search(r"[A-Z]", m.group("org")):
        out.append("код организации «%s» содержит латиницу (по ГОСТ Р 2.201 - прописные русские буквы)" % m.group("org"))
    if " " in code:
        out.append("пробелы в обозначении «%s»" % code)
    return out


# латиница, допустимая на чертежах ЕСКД: обозначения параметров, марки, единицы, допуски, резьбы, торговые марки материалов
ALLOWED_LATIN = {"Ra", "Rz", "Rmax", "HRC", "HRB", "HB", "HV", "IT", "M", "MJ", "G", "R", "Rc", "Rp", "Tr", "S", "FR4",
                 "FR-4", "RO4003C", "RO4350B", "RO3003", "Rogers", "RT", "duroid", "PTFE", "Rexolite", "ABS", "PLA",
                 "PETG", "SMA", "SMB", "SMP", "MMCX", "TNC", "BNC", "N", "QFN", "QFP", "TQFP", "LQFP", "SOIC", "SOT",
                 "BGA", "USB", "IDC", "PLS", "PBS", "ENIG", "HASL", "CZ", "x", "max", "min", "DXF", "STEP", "PDF",
                 "XS", "XP", "XW", "DA", "DD", "VD", "VT", "HL", "SA", "SB", "ZQ", "BQ", "GB", "FU", "WA", "A", "B",
                 "C", "D", "E", "F", "H", "K", "L", "P", "Q", "T", "U", "V", "W", "X", "Y", "Z", "h", "f", "g", "js",
                 "H7", "h6", "H14", "h14", "LED", "MCU", "ESP32", "STM32", "PCB", "CST", "HFSS", "KiCad", "IPC"}
ENG_TERMS = {"short": "КЗ", "open": "холостой ход", "load": "нагрузка", "thru": "прямое соединение", "line": "линия",
             "feed": "питание", "port": "порт", "via": "переходное отверстие", "gnd": "общий провод",
             "gerber": "файлы фотошаблонов", "excellon": "файл сверловки", "pcb": "плата печатная",
             "rhcp": "правая круговая поляризация", "lhcp": "левая круговая поляризация", "top": "верхний слой",
             "bottom": "нижний слой", "silk": "маркировка", "mask": "паяльная маска", "pad": "контактная площадка",
             "enig": "иммерсионное золото", "hasl": "горячее лужение (HASL)", "drill": "сверловка",
             "outline": "контур платы", "keepout": "запретная зона"}

# запрещённые/нежелательные формулировки ТТ: (regex, пояснение)
TT_BAD = [
    (r"(?i)технические требования", "заголовок «Технические требования» - только при наличии «Технической характеристики» (ГОСТ Р 2.316)"),
    (r"(?i)кромки острые", "писать «Кромки не притуплять» (замечание рецензента)"),
    (r"(?i)притир", "притирка мягких металлов/плат - бессмыслица, удалить"),
    (r"(?i)без покрытия", "не писать «без покрытия» (правила пользователя)"),
    (r"(?i)руками не (касаться|трогать)|не трогать руками|медь окисляется|протереть спиртом",
     "бытовые советы в ТТ не пишут"),
    (r"(?i)ударная маркировка запрещена|риски|забоины", "общие требования к качеству - по ОСТ/СТО, а не пунктом ТТ"),
    (r"(?i)неуказанные .*±0[,.]1\b", "не писать «неуказанные ±0,1»: допуски у размеров или общие допуски ГОСТ 30893.1"),
    (r"(?i)присоединительные размеры", "служебная пометка, не для ТТ детали (правила пользователя)"),
    (r"(?i)для снятия напряжений", "обоснования не пишут - только требование"),
    (r"(?i)по модели cst|cst|hfss|λg|Δφ|задержк[аи] L/c", "служебные расчётные величины/программы в ТТ не нужны"),
    (r"(?i)гост 2\.104-2006|гост 2\.109-73|гост 2\.316-2008|гост 2\.308-2011|гост 2\.102-2013|гост 2\.201-80",
     "ссылка на отменённый стандарт ЕСКД (действуют ГОСТ Р 2.104/2.109/2.316/2.308/2.102/2.201-2023)"),
    (r"(?i)гост 2\.310-68", "ГОСТ 2.310-68 заменён ГОСТ 2.310-2022"),
    (r"(?i)гост 23751-86", "ГОСТ 23751-86 заменён: базовые параметры ПП - ГОСТ Р 53429-2009"),
    (r"(?i)\bh14,\s*h14\b", "опечатка: «H14, h14» (отверстия H, валы h)"),
]

RE_DOTNUM = re.compile(r"(?<![\w.])\d+\.\d+(?![\w.])")
RE_UNIT_DIM = re.compile(r"^\s*[⌀R]?\d+(?:,\d+)?\s*мм\s*$")


# изготовители ЭРИ: допустимы в наименованиях ПЭ3/спецификации (как в документации изготовителя)
MAKERS = ["Murata", "Yageo", "Vishay", "Nichicon", "Panasonic", "Nexperia", "STMicroelectronics", "Texas Instruments",
          "Littelfuse", "Keystone", "Lite-On", "Coilcraft", "Alpha and Omega Semiconductor", "Omron", "Samtec",
          "Harwin", "JST", "Phoenix Contact", "Amphenol", "Sullins", "Diodes Incorporated", "WCH", "Molex",
          "Infineon", "Analog Devices", "Microchip", "Kemet", "TDK", "Bourns", "Wurth Elektronik", "Mornsun",
          "Samsung", "Rohm", "onsemi", "Maxim", "NXP", "Espressif", "Hirose", "TE Connectivity", "Kyocera AVX"]


def lint_text(s, where=""):
    out = []
    tag = ("%s: " % where) if where else ""
    if "Ø" in s or "ø" in s:
        out.append(tag + "знак диаметра «Ø» -> «⌀» (ГОСТ 2.307): %s" % s)
    for m in RE_DOTNUM.finditer(s):
        ctx = s[max(0, m.start() - 12):m.end() + 4]
        if not re.search(r"(?i)гост|ост|ту|\d\.\d{3}|\.\d{6}\.|рис|табл|п\.|версия", ctx):
            out.append(tag + "десятичная точка «%s» -> запятая (ГОСТ Р 2.105)" % m.group(0))
    if RE_UNIT_DIM.match(s):
        out.append(tag + "единица «мм» в размерном числе не пишется (ГОСТ 2.307): «%s»" % s)
    if "  " in s.lstrip(" "):                       # отступ переноса пункта ТТ - не двойной пробел
        out.append(tag + "двойной пробел: «%s»" % s)
    # имена файлов (данные проектирования) и производителей - не термины: не проверять
    s_ = re.sub(r"\S+\.(gbr|drl|gbrjob|kicad_\w+|step|stp|dxf|pdf|csv|zip)\b", " ", s)
    s_ = re.sub(r"\b(%s)\b" % "|".join(MAKERS), " ", s_)
    for w in re.findall(r"[A-Za-z][A-Za-z0-9\-/]*", s_):
        lw = w.lower()
        if lw in ENG_TERMS:
            out.append(tag + "английский термин «%s» -> «%s»" % (w, ENG_TERMS[lw]))
        elif w not in ALLOWED_LATIN and len(w) > 3 and not re.match(r"^[A-Z0-9\-]+$", w):
            out.append(tag + "латиница «%s» - проверить (на ЕСКД-листах только русские термины)" % w)
    if re.search(r"\d%", s):
        out.append(tag + "между числом и «%%» нужен пробел (ГОСТ Р 2.105): %s" % s)
    return out


def lint_tt(items):
    out = []
    for i, s in enumerate(items, 1):
        for rx, why in TT_BAD:
            if re.search(rx, s):
                out.append("ТТ п. %d: %s" % (i, why))
        out += lint_text(s, "ТТ п. %d" % i)
    seen = {}
    for i, s in enumerate(items, 1):
        k = re.sub(r"\W+", " ", s.lower()).strip()
        if k in seen:
            out.append("ТТ п. %d дублирует п. %d" % (i, seen[k]))
        seen[k] = i
    return out


def lint_sheet(sh, skip_stamp=True):
    """Все надписи листа eskd.Sheet (по записанным примитивам) + проверки ТТ по ключевым словам."""
    out = []
    for it in sh.rec:
        if it[0] != "T":
            continue
        _, x, y, s, hmm, rot, ha, va = it
        if skip_stamp and (sh.x0 <= x <= sh.x0 + 185 and y <= sh.stamp_top or x < 20):
            continue
        out += lint_text(s)
        for rx, why in TT_BAD[:12]:
            if re.search(rx, s):
                out.append("надпись «%s»: %s" % (s[:40], why))
    return sorted(set(out))


def check_refs(sch_refs, pe_refs):
    """Сверка позиционных обозначений: схема Э3 <-> ПЭ3 (ГОСТ 2.701/2.702)."""
    a, b = set(sch_refs), set(pe_refs)
    out = []
    if a - b:
        out.append("на схеме, но нет в перечне: " + ", ".join(sorted(a - b)))
    if b - a:
        out.append("в перечне, но нет на схеме: " + ", ".join(sorted(b - a)))
    return out


def expand_refs(s):
    """'R1...R4' / 'R1-R4' / 'C8, C9' -> список."""
    out = []
    for part in re.split(r",\s*", s):
        m = re.match(r"([A-Za-zА-Я]+)(\d+)\s*(?:\.\.\.|…|-)\s*\1?(\d+)$", part.strip())
        if m:
            out += ["%s%d" % (m.group(1), i) for i in range(int(m.group(2)), int(m.group(3)) + 1)]
        elif part.strip():
            out.append(part.strip())
    return out


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "code":
        print(check_code(sys.argv[2]) or "ok")
    elif len(sys.argv) >= 3 and sys.argv[1] == "tt":
        items = [ln.strip() for ln in open(sys.argv[2], encoding="utf-8") if ln.strip()]
        items = [re.sub(r"^\d+[.)]?\s+", "", s) for s in items]
        print("\n".join(lint_tt(items)) or "ok")
    else:
        print(__doc__)
