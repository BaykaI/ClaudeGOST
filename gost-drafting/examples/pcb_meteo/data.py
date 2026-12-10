# -*- coding: utf-8 -*-
"""Данные платы метеостанции из комплекта изготовления 22.11.2026: контур, отверстия, площадки, корпуса."""
import csv, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
import gerber as G
import kicad_fp as K

# корпуса, которых нет в зеркале библиотеки KiCad: размеры корпуса по документации изготовителя (a x b, мм)
BODY = {"D_SOD-882": (1.0, 0.6), "SOT-583-8": (2.1, 1.2), "TI_VAL0015A_WQFN-HR-15_3.5x2.5mm": (3.5, 2.5),
        "L_Coilcraft_XAL7030-103": (7.5, 7.2), "L_Coilcraft_XAL6030-XXX": (6.56, 6.36)}


def load():
    src = os.environ.get("PCB_SRC")
    if not src:
        raise ValueError("Укажите в PCB_SRC каталог комплекта с папками 01_Gerber и 02_Assembly")
    gb = os.path.join(src, "01_Gerber", "Meteostation_STM32-%s")
    fp_dir = os.environ.get("KICAD_FP")
    edge = G.read_gerber(gb % "Edge_Cuts.gbr")
    loop = G.outline(edge)[0]
    pth = G.read_drill(gb % "PTH.drl")
    npth = G.read_drill(gb % "NPTH.drl")
    F, B = G.read_gerber(gb % "F_Cu.gbr"), G.read_gerber(gb % "B_Cu.gbr")
    pads = {}
    for k, v in G.pads_by_pin(F).items():
        pads.setdefault(k, []).extend(v)
    for k, v in G.pads_by_pin(B).items():
        pads.setdefault(k, []).extend(v)
    cpl = list(csv.DictReader(open(os.path.join(src, "02_Assembly", "Meteostation_STM32_CPL.csv"), encoding="utf-8")))
    side_of = {r["Ref"]: r["Side"] for r in cpl}
    # R92 (не устанавливается) - нет в координатах; сторона - по слою площадок
    if "R92" not in side_of:
        side_of["R92"] = "top" if any(k[0] == "R92" for k in G.pads_by_pin(F)) else "bottom"
    comps = []
    refs = sorted({k[0] for k in pads})
    for ref in refs:
        row = next((r for r in cpl if r["Ref"] == ref), None)
        pk = row["Package"] if row else ("R_0603_1608Metric" if ref == "R92" else "")
        mypads = [p for k, v in pads.items() if k[0] == ref for p in v]
        side = row["Side"] if row else side_of[ref]
        body, err, how = None, None, ""
        fp_path = os.path.join(fp_dir, pk + ".kicad_mod") if fp_dir else None
        if fp_path and os.path.isfile(fp_path):
            fp = K.read_kicad_mod(fp_path)
            if row:
                pos, rot = (float(row["PosX"]), float(row["PosY"])), float(row["Rot"])
            else:                                                       # R92: центр по площадкам
                xs = [p[0] for p in mypads]; ys = [p[1] for p in mypads]
                pos, rot = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2), 0.0
            T, err = K.fit_transform(fp, pos, rot, side, pads, ref)
            body = K.place(fp, T)
            how = "fab"
        if body is None or err is None or err > 0.1:
            body = K.box_from_pads(mypads, body=BODY.get(pk))
            how = "pads" + (" (ошибка подгонки %.2f)" % err if err is not None and err > 0.1 else "")
        pin1 = None
        for key in ((ref, "1"), (ref, "A1")):
            if key in pads:
                pin1 = pads[key][0][:2]
        comps.append({"ref": ref, "pkg": pk, "side": side, "body": body, "err": err, "how": how,
                      "pads": mypads, "pin1": pin1, "dnp": row is None})
    return {"outline": loop, "pth": pth, "npth": npth, "comps": comps, "F": F, "B": B}


if __name__ == "__main__":
    d = load()
    for c in d["comps"]:
        if c["how"] != "fab" or (c["err"] or 0) > 0.01:
            print(c["ref"], c["pkg"], c["side"], c["how"], c["err"])
    print(len(d["comps"]), sum(c["side"] == "top" for c in d["comps"]))
