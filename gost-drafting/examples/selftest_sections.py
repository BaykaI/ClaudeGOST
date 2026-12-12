"""Проверки разрезов, штриховки и листового DXF. Запуск python examples/selftest_sections.py."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import eskd as E


class SectionTest(unittest.TestCase):
    def setUp(self):
        self.sh = E.Sheet("A3", "Образец", "ТЕСТ.000000.001")

    def tearDown(self):
        E.plt.close(self.sh.fig)

    def test_dimension_crossing(self):
        # Штрих от y=263 до y=255 пересекает горизонтальную размерную при y=259.
        self.sh.dim((45, 237), (281, 237), 22, "236")
        self.assertFalse(any("секущая пересекает" in t for t in self.sh.check()))
        E.cutmark(self.sh, (221, 263), (0, -1), "А", (1, 0))
        self.assertTrue(any("секущая пересекает размерную" in t for t in self.sh.check()))

    def test_phase_holes_and_dxf(self):
        import ezdxf
        s = self.sh
        v = E.V(s, 100, 100, 2)
        loops = [[(0, 0), (5, 0), (5, 5), (0, 5)], [(2, 1), (3, 1), (3, 4), (2, 4)]]
        start = len(s.rec)
        v.hatch(loops, step=2, angle=0, phase=1)
        hatch = s.rec[start:]
        self.assertEqual(len(hatch), 8)
        self.assertEqual({l[1][1] for l in hatch}, {101, 103, 105, 107, 109})
        self.assertEqual({(l[1][0], l[2][0]) for l in hatch if l[1][1] == 105},
                         {(100, 104), (106, 110)})
        E.cutmark(s, (80, 90), (1, 0), "А", (0, 1))
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "sample.dxf"
            s.to_dxf(file)
            doc = ezdxf.readfile(file)
            self.assertFalse(doc.audit().has_errors)
            m = doc.modelspace()
            cut = doc.layers.get("ESKD_CUT").dxf.lineweight / 100
            self.assertEqual(cut, E.LW_CUT)
            self.assertTrue(E.S <= cut <= 1.5 * E.S)
            self.assertEqual(len(m.query('LINE[layer=="ESKD_CUT"]')), 1)
            saved = {(tuple(l.dxf.start)[:2], tuple(l.dxf.end)[:2])
                     for l in m.query('LINE[layer=="ESKD_THIN"]')}
            for line in hatch:
                self.assertIn((line[1], line[2]), saved)

    def test_invalid_step(self):
        with self.assertRaises(ValueError):
            self.sh.hatch([], step=0)


if __name__ == "__main__":
    unittest.main()
