"""Проверки архивной компоновки. Запуск python examples/selftest_eskd.py."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import eskd as E
from archive_eskd import ArchiveSheet, ArchiveSpec, check_tip, check_assembly

BASE = "ТЕСТ.000000.001"
PART = "ТЕСТ.000000.002"


class ArchiveTest(unittest.TestCase):
    def tearDown(self):
        E.plt.close("all")

    def test_requirements(self):
        for fmt, suffix, x, y in (("A2", "СБ", 409, 66), ("A3", "", 234, 65),
                                   ("A4", "", 25, 65), ("A3P", "ГЧ", 111, 65)):
            sh = ArchiveSheet(fmt, "Образец", BASE+suffix, material="" if suffix else "Сталь")
            sh.tnotes(["Размер для справки.", "Второе требование."])
            self.assertEqual([(t[1], t[2], t[4]) for t in sh.rec[-2:]], [(x, y+5, 2.5), (x, y, 2.5)])
            self.assertEqual(sh.check(), [])

    def test_displaced_notes(self):
        sh = ArchiveSheet("A2", "Образец", BASE+"ВО")
        for kwargs in (dict(x=40, y=24, width=320), dict(x=31, y=65, width=250),
                       dict(x=40), dict(size=E.S35, step=8)):
            with self.assertRaises(ValueError):
                sh.tnotes(["Размер для справки."], **kwargs)

    def test_titleblock(self):
        with self.assertRaises(ValueError):
            ArchiveSheet("A3", "Образец", PART)
        sh = ArchiveSheet("A3P", "Эскиз", PART, scale="2:1", sketch=True)
        self.assertEqual(sh.check(), [])
        sh._codes[1].remove()
        self.assertTrue(any("26" in s for s in sh.check()))
        with self.assertRaises(ValueError):
            ArchiveSpec("Образец", BASE+"СБ")

    def test_coordinates(self):
        sh = ArchiveSheet("A3", "Пластина", PART, material="Сталь")
        start = len(sh.rec)
        sh.coordinates(232, 247, "Наружный контур", [(1.2, 1), (3.4, 2), (2.1, "3,1234567")])
        cells = [r[3] for r in sh.rec[start:] if r[0] == "T"]
        self.assertEqual(cells[-6:], ["1,2", "1", "3,4", "2", "2,1", "3,1234567"])
        self.assertEqual(sh.check(), [])

    def test_tip(self):
        rings = [[(0, 0), (10, 0), (10, 10), (0, 10)], [(4, 4), (6, 4), (6, 6), (4, 6)]]
        self.assertFalse(check_tip((1, 1), rings))
        for pt in ((5, 5), (0.25, 5), (-1, 2), (6.2, 6)):
            self.assertTrue(check_tip(pt, rings))
        self.assertFalse(check_tip((0, 5), rings, contour=True))
        self.assertTrue(check_tip((9, 5), rings, contour=True))

    def test_positions(self):
        spec = ArchiveSpec("Образец", BASE)
        spec.section("Документация")
        spec.item(BASE+"СБ", "Сборочный чертёж", fmt="А2")
        spec.section("Детали")
        spec.item(PART, "Пластина", 1, fmt="А3")
        spec.section("Материалы")
        spec.item(name="Клей", qty="1", note="г")
        sh = ArchiveSheet("A2", "Образец\nСборочный чертёж", BASE+"СБ")
        rings = [[(80, 90), (130, 90), (130, 115), (80, 115)]]
        sh.poly(rings[0])
        with self.assertRaises(ValueError):
            sh.position((130.6, 96), (143, 125), 1, rings=rings)
        sh.position((100, 96), (143, 125), 1, rings=rings)
        self.assertTrue(check_assembly(spec, [sh]))
        self.assertEqual(check_assembly(spec, [sh], omitted={2:"Расходный материал"}), [])
        sh.position((120, 110), (149, 140), 4, rings=rings)
        self.assertTrue(any("вне спецификации" in m for m in check_assembly(spec, [sh])))

    def test_specification(self):
        import ezdxf
        spec = ArchiveSpec("Образец", BASE, reserve=0)
        spec.blank(27)
        spec.section("Детали")
        spec.item(PART, "Пластина\nс вырезом", 1, fmt="А3")
        pages = spec._pages()
        self.assertEqual([len(p) for p in pages], [27, 4])
        self.assertEqual(pages[1][0]["kind"], "section")
        self.assertEqual(pages[1][3]["cells"][:4], [""]*4)
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            self.assertEqual(spec.render(d/"spec.pdf", dxf_prefix=str(d/"spec")), [])
            for n in (1, 2):
                doc = ezdxf.readfile(d/f"spec_{n}.dxf")
                self.assertFalse(doc.audit().has_errors)
                texts = [e.dxf for e in doc.modelspace().query("TEXT")]
                self.assertEqual([e.rotation for e in texts if e.text == BASE], [0])
                self.assertEqual([e.rotation for e in texts if e.text == "Кол."], [90])
                self.assertEqual(any(e.text == "Вер." for e in texts), n == 2)

    def test_export(self):
        sh = ArchiveSheet("A3", "Образец", PART, material="Сталь")
        sh.rect(65, 110, 125, 62)
        sh.tnotes(["Размер для справки."])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            with self.assertRaises(ValueError):
                sh.export(path, "Образец", path/"example.pdf")
            sh.export(path, PART, path/(PART+".pdf"))
            self.assertEqual({p.suffix for p in path.iterdir()}, {".png", ".pdf", ".dxf"})

    def test_frame(self):
        sh = ArchiveSheet("A3", "Образец", PART, material="Сталь")
        sh._frame_lines[0].remove()
        self.assertTrue(any("рамка" in s for s in sh.check()))


if __name__ == "__main__":
    unittest.main()
