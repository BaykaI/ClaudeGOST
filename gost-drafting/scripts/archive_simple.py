"""Архивное оформление наглядных приложений. Координаты в мм от левого нижнего угла A3."""
from contextlib import contextmanager
import math
import matplotlib as mpl
from matplotlib.colors import to_rgba
import simple as S

# Роли в легенде. Уточняйте реальные материалы и подписи по спецификации.
PALETTE = {
    "алюминий": S.COLORS["алюминий"], "латунь": S.COLORS["латунь"],
    "медь": S.COLORS["медь"], "кабель": S.COLORS["кабель"],
    "корпус": ("#f2ecd8", "#8a8068"), "крышка": ("#dcc79a", "#7a6a48"),
    "кант": ("#e9dcb8", "#857a66"), "втулка": ("#6fc46f", "#2d6a2d"),
    "изоляция": ("#cfe0f0", "#4a6a8a"), "соединитель": ("#b8bec4", "#3d434a"),
}
OPACITY = {"корпус": .55, "крышка": .55, "кант": .90}
COMPOSITION = (11, 74, 54, 13)
HEADINGS = ("№", "Что", "Из чего", "Кол.")


@contextmanager
def archive_style():
    """Входить до создания PdfPages и выходить после сохранения всех листов."""
    with mpl.rc_context({"font.family": "DejaVu Sans", "pdf.fonttype": 42, "axes.unicode_minus": True,
                         "savefig.bbox": None, "figure.facecolor": "white", "savefig.facecolor": "white",
                         "axes.facecolor": "white", "text.color": "black"}):
        yield


def heading(ax, x, caption, y=268):
    return S.txt(ax, x, y, caption, fs=9, weight="bold")


def composition(ax, rows, caption, x=250, y=262, widths=COMPOSITION):
    """Тело таблицы без шапки. Возвращает нижнюю координату в мм."""
    rows = list(rows)
    if not rows or len(widths) != 4 or any(len(row) != 4 for row in rows):
        raise ValueError("Для состава нужны непустые строки из четырёх граф")
    if min(widths) <= 0 or x + sum(widths) > 416:
        raise ValueError("Ширина таблицы состава выходит за рамку")
    heading(ax, x, caption, y+6)
    return S.table(ax, x, y, [*widths], [HEADINGS, *rows], fs=7.2, pad=.9)


def legend(ax, entries, x=250, y=105, ncol=3, colw=50):
    """entries — (роль, подпись) или (цвет заливки, цвет линии, подпись)."""
    colors = [(*PALETTE[row[0]], row[1]) if len(row) == 2 else row for row in entries]
    heading(ax, x, "Цвета материалов", y+7)
    return S.swatch_grid(ax, x, y, colors, fs=7, ncol=ncol, colw=colw, dy=5)


def positions(ax, callouts, *, allowed):
    """Каждая выноска задаётся тройкой (номер, точка на детали, центр кружка)."""
    valid = set(map(str, allowed))
    calls = list(callouts)
    missing = {str(n) for n, _, _ in calls} - valid
    if missing:
        raise ValueError("Номера вне спецификации: " + ", ".join(sorted(missing)))
    centers = []
    for n, tip, c in calls:
        if math.dist(tip,c) <= 3 or any(math.dist(c,o) < 6 for o in centers):
            raise ValueError(f"Положение кружка {n} надо изменить")
        centers.append(c)
        S.ball(ax, tip, c, n, r=3, fs=8)


def _line_ok(line, y):
    return (line.axes is not None and line.get_visible() and tuple(line.get_xdata()) == (4,416)
            and tuple(line.get_ydata()) == (y,y) and line.get_linewidth() == .5
            and to_rgba(line.get_color()) == to_rgba("black"))


def check_page(fig, ax):
    """Дополняет simple.check контролем шаблона, включая удаление шапки или рамки."""
    issues = []
    state = getattr(ax, "_eskd_archive", None)
    if state is None or ax.figure is not fig:
        return ["Лист не создан через ArchiveSimple.new_sheet"]
    border, top, bottom, labels = state
    if (any(abs(mm-target) > .01 for mm,target in zip(fig.get_size_inches()*25.4, (420,297)))
            or tuple(ax.get_xlim()) != (0,420) or tuple(ax.get_ylim()) != (0,297)
            or any(abs(v-u) > .00001 for v,u in zip(ax.get_position().bounds, (0,0,1,1)))):
        issues.append("Нарушена геометрия листа А3")
    if (border not in ax.patches or not border.get_visible() or border.get_fill()
            or border.get_bbox().bounds != (4,4,412,289) or border.get_linewidth() != .9
            or border.get_edgecolor() != to_rgba("black")):
        issues.append("Отсутствует или изменена рамка 4 мм")
    if not _line_ok(top,285) or not _line_ok(bottom,12.5):
        issues.append("Нарушены разделители шапки или нижней строки")
    for t, content, xy, fs, weight, align in labels:
        if (t not in ax.texts or not t.get_visible() or t.get_text() != content
                or t.get_position()!=xy or t.get_fontsize()!=fs or t.get_weight()!=weight
                or t.get_ha()!=align or t.get_va()!="center" or t.get_fontfamily()[0]!="DejaVu Sans"
                or to_rgba(t.get_color()) != to_rgba("black")):
            issues.append("Нарушена надпись «"+content[:42]+"»")
    collisions = S.check(fig,ax,"архивный лист")
    if collisions:
        issues.append(f"Пересечения или выход текста за рамку: {collisions}")
    return issues


class ArchiveSimple(S.Simple):
    """Готовая рамка и надписи simple.Simple с обязательной проверкой до записи."""

    def new_sheet(self, n, title, foot):
        if not 1 <= n <= self.ns or not all(s.strip() for s in (self.head,title,foot)):
            raise ValueError("Укажите изделие, корректный номер листа, его заголовок и нижнюю строку")
        with archive_style():
            fig, ax = super().new_sheet(n, title, foot)
        ax.texts[0].set_text(self.head + " - простой чертёж-пояснение (не ГОСТ)")
        specs = [((8,289.2),9.5,"normal","left"),((412,289.2),9.5,"normal","right"),
                 ((210,279),15,"bold","center"),((8,8.3),7.3,"normal","left")]
        labels = [(t,t.get_text(),*spec) for t,spec in zip(ax.texts,specs)]
        if len(labels)!=4:
            raise RuntimeError("Проверьте совместимость simple.Simple и архивного шаблона")
        ax._eskd_archive = (ax.patches[0],ax.lines[0],ax.lines[1],labels)
        return fig,ax

    @staticmethod
    def save(pdf, fig, png=None):
        problems = check_page(fig, fig.axes[0])
        if problems:
            raise ValueError(" / ".join(problems))
        with archive_style():
            S.Simple.save(pdf, fig, png)
