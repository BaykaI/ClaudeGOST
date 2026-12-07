# -*- coding: utf-8 -*-
"""Перечень элементов (ПЭ3, ГОСТ 2.701-2008) из схемы KiCad 6-9 (.kicad_sch, с иерархией) или из BOM-CSV.

    python kicad_pe3.py board.kicad_sch --product "Модуль усилителя" --code МГТУ.468332.362ПЭ3 --out out/ПЭ3.pdf
    python kicad_pe3.py bom.csv --product ... --code ... --out ...     (столбцы Reference/Designator, Value, Footprint,
                                                                           MPN/Part Number, Manufacturer, Наименование)
Наименование элемента берётся из поля «Наименование» (или «PartName», «Name_RU»), иначе собирается:
«<Тип по префиксу> <типоразмер> <номинал с единицами> <допуск> <напряжение/мощность> <MPN> <производитель>».
Пишет предупреждения: позиционные обозначения не по ГОСТ 2.710 (U, J, Q, D, Y...), пропуски номеров, элементы без
наименования/номинала, DNP (не устанавливаемые - в примечание «Не устанавливать» или исключить, --dnp skip|note).
"""
import argparse
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textdocs as T   # noqa: E402


# --------------------------------------------------------------------------------------------- s-expression
def sexp(text):
    tok = re.findall(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+', text)
    stack, cur = [], []
    for t in tok:
        if t == "(":
            stack.append(cur)
            cur = []
        elif t == ")":
            done = cur
            cur = stack.pop()
            cur.append(done)
        else:
            cur.append(t[1:-1].replace('\\"', '"') if t.startswith('"') else t)
    return cur[0] if cur else []


def _find(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def _prop(sym):
    out = {}
    for p in _find(sym, "property"):
        if len(p) >= 3:
            out[p[1]] = p[2]
    return out


def read_kicad_sch(path, seen=None):
    """Список словарей {ref, value, footprint, fields..., dnp, in_bom, lib_id} по всем листам иерархии."""
    seen = seen or set()
    path = os.path.abspath(path)
    if path in seen:
        return []
    seen.add(path)
    root = sexp(open(path, encoding="utf-8").read())
    out = []
    for sym in _find(root, "symbol"):
        props = _prop(sym)
        lib_id = (_find(sym, "lib_id") or [["", ""]])[0][1]
        refs = []
        for inst in _find(sym, "instances"):
            for proj in _find(inst, "project"):
                for pth in _find(proj, "path"):
                    r = _find(pth, "reference")
                    if r:
                        refs.append(r[0][1])
        if not refs:
            refs = [props.get("Reference", "?")]
        dnp = any(x[1] == "yes" for x in _find(sym, "dnp"))
        in_bom = not any(x[1] == "no" for x in _find(sym, "in_bom"))
        for ref in refs:
            out.append(dict(props, ref=ref, lib_id=lib_id, dnp=dnp, in_bom=in_bom))
    for sh in _find(root, "sheet"):
        props = _prop(sh)
        fn = props.get("Sheetfile") or props.get("Sheet file")
        if fn:
            out += read_kicad_sch(os.path.join(os.path.dirname(path), fn), seen)
    return out


def read_csv(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    out = []
    for r in rows:
        refcol = next((k for k in r if k.lower() in ("reference", "references", "designator", "ref", "поз")), None)
        refs = re.split(r"[,\s]+", r.get(refcol, "").strip()) if refcol else []
        for ref in refs:
            if ref:
                d = dict(r)
                d.update(ref=ref, Value=r.get("Value", r.get("value", "")),
                         Footprint=r.get("Footprint", r.get("footprint", "")), dnp=False, in_bom=True, lib_id="")
                out.append(d)
    return out


# --------------------------------------------------------------------------------------------- наименования
TYPE = {"R": "Резистор", "RK": "Терморезистор", "RU": "Варистор", "RP": "Резистор переменный",
        "C": "Конденсатор", "L": "Дроссель", "FB": "Фильтр помехоподавляющий ферритовый",
        "VD": "Диод", "D": "Диод", "VT": "Транзистор", "Q": "Транзистор", "HL": "Светодиод", "LED": "Светодиод",
        "DA": "Микросхема", "DD": "Микросхема", "U": "Микросхема", "IC": "Микросхема",
        "ZQ": "Резонатор кварцевый", "BQ": "Резонатор кварцевый", "Y": "Резонатор кварцевый", "G": "Генератор",
        "XS": "Розетка", "XP": "Вилка", "XW": "Соединитель коаксиальный", "X": "Соединитель", "J": "Соединитель",
        "SA": "Переключатель", "SB": "Кнопка", "SW": "Переключатель", "FU": "Предохранитель", "F": "Предохранитель",
        "GB": "Батарея", "BT": "Батарея", "WA": "Антенна", "T": "Трансформатор", "K": "Реле", "BA": "Излучатель звука",
        "BZ": "Излучатель звука", "TP": "Точка контрольная"}
NAME_FIELDS = ("Наименование", "PartName", "Name_RU", "Name RU", "Description_RU")
MPN_FIELDS = ("MPN", "Part Number", "Manufacturer_Part_Number", "Manufacturer Part Number", "PN", "Mfr. Part #",
              "MFR_PN", "LCSC Part Name")
MFR_FIELDS = ("Manufacturer", "MFR", "Производитель", "Mfr")
_MULT = {"p": "п", "n": "н", "u": "мк", "µ": "мк", "μ": "мк", "m": "м", "k": "к", "K": "к", "M": "М", "G": "Г",
         "R": "", "": ""}
UNIT = {"R": "Ом", "C": "Ф", "L": "Гн", "FB": "", "RK": "Ом", "RP": "Ом"}


def ru_value(val, pre):
    """10k -> 10 кОм, 4u7 -> 4,7 мкФ, 2R2 -> 2,2 Ом, 100n -> 100 нФ, 10uH -> 10 мкГн."""
    v = str(val).strip()
    unit = UNIT.get(pre, "")
    if not unit or not v:
        return v
    v = re.sub(r"(?i)(ohm|Ω|ом|f|ф|h|гн)$", "", v).strip()
    m = re.fullmatch(r"(\d*)([pnuµμmkKMGR]?)(\d*)", v.replace(",", ".").replace(" ", "")) if "." not in v else None
    if m and m.group(1):
        a, mult, b = m.groups()
        num = a + ("," + b if b else "")
        return "%s %s%s" % (num, _MULT.get(mult, mult), unit)
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*([pnuµμmkKMG]?)", v)
    if m:
        return "%s %s%s" % (m.group(1).replace(".", ","), _MULT.get(m.group(2), m.group(2)), unit)
    return val


def size_of(fp):
    m = re.search(r"[_:](0201|0402|0603|0805|1206|1210|1812|2010|2512)[_M]", fp or "")
    return m.group(1) if m else ""


def make_name(e):
    for f in NAME_FIELDS:
        if e.get(f):
            return e[f]
    pre = re.match(r"[A-Za-z]+", e["ref"]).group(0).upper() if re.match(r"[A-Za-z]+", e["ref"]) else ""
    typ = TYPE.get(pre, "")
    mpn = next((e[f] for f in MPN_FIELDS if e.get(f)), "")
    mfr = next((e[f] for f in MFR_FIELDS if e.get(f)), "")
    val = e.get("Value", "")
    parts = [typ]
    if pre in ("R", "C", "L", "RK", "RU", "FB"):
        parts += [size_of(e.get("Footprint", "")), ru_value(val, pre)]
        for f in ("Tolerance", "Допуск"):
            if e.get(f):
                parts.append(("±" + e[f].lstrip("±")).replace(".", ",").replace("%", " %"))
        for f in ("Voltage", "Напряжение", "Power", "Мощность", "Dielectric", "ТКЕ"):
            if e.get(f):
                parts.append(e[f].replace(".", ","))
        parts.append(mpn)
    else:
        parts.append(mpn or val)
    if mfr:
        parts.append(mfr)
    return re.sub(r"\s+", " ", " ".join(p for p in parts if p)).strip()


def build_items(elems, dnp="note"):
    warn = []
    seen, items = set(), []
    for e in elems:
        ref = e["ref"]
        if ref.startswith("#") or e.get("lib_id", "").startswith("power:") or not e.get("in_bom", True):
            continue
        if ref in seen:                      # многосекционные элементы: секции A/B/... дают один ref
            continue
        seen.add(ref)
        if ref.endswith("?"):
            warn.append("не пронумерован: %s" % ref)
        note = e.get("Примечание", "") or e.get("Note", "")
        if e.get("dnp"):
            if dnp == "skip":
                continue
            note = (note + "; " if note else "") + "Не устанавливать"
        name = make_name(e)
        if not name or name == T.refkey(ref)[0]:
            warn.append("нет наименования: %s" % ref)
        items.append({"ref": ref, "name": name, "note": note})
    by = {}
    for it in items:
        p, n, _ = T.refkey(it["ref"])
        by.setdefault(p, []).append(n)
    for p, ns in sorted(by.items()):
        if p == "U":
            warn.append("префикс U - по ГОСТ 2.710 «преобразователи»; микросхемы обозначают D/DA/DD (%d шт.)" % len(ns))
        elif p in T.FOREIGN_PREFIX and p not in T.GROUP_NAMES:
            warn.append("префикс %s не по ГОСТ 2.710 (предложение: %s) - %d шт." % (p, T.FOREIGN_PREFIX[p], len(ns)))
        ns = sorted(ns)
        gaps = sorted(set(range(1, ns[-1] + 1)) - set(ns))
        if gaps and len(gaps) <= 12:
            warn.append("пропуски номеров %s: %s" % (p, ", ".join(map(str, gaps))))
    return items, warn


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("--product", required=True)
    ap.add_argument("--code", required=True, help="обозначение перечня, напр. МГТУ.468332.362ПЭ3")
    ap.add_argument("--out", required=True)
    ap.add_argument("--png", default=None, help="префикс PNG листов")
    ap.add_argument("--org", default="")
    ap.add_argument("--dnp", choices=("note", "skip"), default="note")
    ap.add_argument("--no-heads", action="store_true", help="без заголовков групп")
    a = ap.parse_args()
    elems = read_csv(a.src) if a.src.lower().endswith(".csv") else read_kicad_sch(a.src)
    items, warn = build_items(elems, a.dnp)
    pe = T.PE(a.product, a.code, heads=not a.no_heads, org=a.org)
    pe.extend(items)
    bad = pe.render(a.out, png_prefix=a.png)
    for w in warn:
        print("ВНИМАНИЕ:", w)
    for b in bad:
        print("check():", b)
    print("элементов: %d, строк: %d -> %s" % (len(items), len(pe.rows), a.out))


if __name__ == "__main__":
    main()
