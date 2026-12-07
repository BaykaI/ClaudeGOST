# -*- coding: utf-8 -*-
"""МГТУ.468332.001ПЭ3 и спецификация МГТУ.468332.001."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import textdocs as T       # noqa: E402
import normcheck as N      # noqa: E402
from bom import ELEMENTS, EXTRA, all_refs   # noqa: E402

PEOPLE = {"Разраб.": "Евдокимов В.С.", "Пров.": "Руссо Д.Р."}
PRODUCT = "Модуль метеостанции"
CODE = "МГТУ.468332.001"
PLATE = "МГТУ.758755.001"


def compress(refs):
    """R15, R16, ... R21 -> R15...R21; две подряд - через запятую (как в ПЭ3)."""
    import re
    items = sorted(refs, key=lambda r: (re.match(r"[A-Z]+", r).group(0), int(re.search(r"\d+", r).group(0))))
    out, run = [], []
    for r in items:
        pre, n = re.match(r"([A-Z]+)(\d+)", r).groups()
        if run and run[-1][0] == pre and run[-1][1] + 1 == int(n):
            run.append((pre, int(n)))
            continue
        if run:
            out.append(_fmt(run))
        run = [(pre, int(n))]
    if run:
        out.append(_fmt(run))
    return ", ".join(out)


def _fmt(run):
    if len(run) >= 3:
        return "%s%d...%s%d" % (run[0] + run[-1])
    return ", ".join("%s%d" % x for x in run)


def pe3(out):
    pe = T.PE(PRODUCT, CODE + "ПЭ3", heads=True, people=PEOPLE)
    for refs, name, note, grp in ELEMENTS:
        for r in refs:
            pe.add(r, name, note, group=grp)
    base = os.path.join(out, CODE + "ПЭ3 Перечень элементов")
    probs = pe.render(base + ".pdf", png_prefix=base)
    return probs


def spec(out):
    sp = T.Spec(PRODUCT, CODE, reserve=1, people=PEOPLE)
    sp.section("Документация")
    sp.item(fmt="A3", des=CODE + "СБ", name="Сборочный чертёж")
    sp.item(fmt="A4", des=CODE + "ПЭ3", name="Перечень элементов")
    sp.section("Детали")
    sp.item(fmt="A3", des=PLATE, name="Плата печатная", qty=1)
    sp.section("Прочие изделия")
    rows = []
    for refs, name, note, grp in ELEMENTS:
        if note == "Не устанавливать":                     # не входит в состав сборки - только в ПЭ3
            continue
        rows.append((name, len(refs), refs, note))
    # одинаковые наименования - одной строкой
    merged = {}
    for name, n, note in EXTRA:
        merged[name] = [n, [], note]
    for name, n, refs, note in rows:
        m = merged.setdefault(name, [0, [], note])
        m[0] += n
        m[1] += refs
    def key(name):
        """ГОСТ Р 2.106: однородные группы - по алфавиту наименований, внутри - по возрастанию параметров."""
        import re
        kind = re.split(r" [A-Z0-9]", name, maxsplit=1)[0]
        mult = {"пФ": 1e-12, "нФ": 1e-9, "мкФ": 1e-6, "Ом": 1, "кОм": 1e3, "МОм": 1e6, "мкГн": 1e-6, "А": 1}
        m = re.search(r" (\d+(?:,\d+)?) (пФ|нФ|мкФ|Ом|кОм|МОм|мкГн|А)\b", name)
        val = float(m.group(1).replace(",", ".")) * mult[m.group(2)] if m else 0.0
        return (kind, val, name)

    for name, (n, refs, note) in sorted(merged.items(), key=lambda kv: key(kv[0])):
        refs_s = compress(refs) if refs else ""
        sp.item(name=name, qty=n, note="; ".join(x for x in (refs_s, note) if x))

    base = os.path.join(out, CODE + " Спецификация")
    return sp.render(base + ".pdf", png_prefix=base)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/meteo/out"
    os.makedirs(out, exist_ok=True)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from data import load
    board = sorted({c["ref"] for c in load()["comps"]})
    mine = sorted(all_refs())
    print("на плате, нет в ПЭ3:", sorted(set(board) - set(mine)), "в ПЭ3, нет на плате:", sorted(set(mine) - set(board)),
          "дубли:", sorted({r for r in mine if mine.count(r) > 1}))
    print("ПЭ3:", pe3(out))
    print("Спецификация:", spec(out))
    for refs, name, note, grp in ELEMENTS:
        for p in N.lint_text(name) if hasattr(N, "lint_text") else []:
            print("lint:", p)
