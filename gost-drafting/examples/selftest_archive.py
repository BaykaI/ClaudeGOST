"""Проверки архивного оформления. Запуск python examples/selftest_archive.py."""
import io
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import archive_simple as A
import simple as S
from matplotlib.backends.backend_pdf import PdfPages


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        self.book=A.ArchiveSimple("Контрольный образец",1)
        self.fig,self.ax=self.book.new_sheet(1,"Общий вид и состав","Размеры в мм.")

    def tearDown(self):
        S.plt.close(self.fig)

    def test_book(self):
        with A.archive_style():
            ax=self.ax
            A.heading(ax,22,"Вид сверху")
            S.fill(ax,S.rect(70,80,170,170),*A.PALETTE["алюминий"])
            A.positions(ax,[(1,(110,130),(70,210))],allowed=[1])
            A.composition(ax,[(1,"Пластина","Алюминиевый сплав",1)],"Состав")
            A.legend(ax,[("алюминий","Алюминиевый сплав")])
            self.assertEqual(A.check_page(self.fig,ax),[])
            self.assertEqual(ax.texts[0].get_text(),"Контрольный образец - простой чертёж-пояснение (не ГОСТ)")
            self.assertEqual(ax.texts[1].get_text(),"Лист 1 из 1")
            with PdfPages(io.BytesIO()) as pdf:
                self.book.save(pdf,self.fig)

    def test_lost_frame(self):
        self.ax.patches[0].remove()
        self.assertTrue(A.check_page(self.fig,self.ax))
        with self.assertRaises(ValueError):
            self.book.save(None,self.fig)

    def test_replaced_head(self):
        self.ax.texts[0].remove()
        self.ax.texts[1].set_fontsize(24)
        self.ax.lines[0].remove()
        self.assertGreaterEqual(len(A.check_page(self.fig,self.ax)),3)

    def test_invalid_item(self):
        with self.assertRaises(ValueError):
            A.positions(self.ax,[(2,(90,125),(80,210))],allowed=[1])


if __name__=="__main__":
    unittest.main()
