# -*- coding: utf-8 -*-
"""Самопроверка Sheet.check(): каждый случай - заведомая ошибка оформления, которую проверка обязана найти,
плюс правильный вариант того же, на котором замечаний быть не должно.
Запуск: python selftest_check.py  (код возврата 0 - все случаи распознаны)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import eskd as E          # noqa: E402
import ugo as U           # noqa: E402


def sheet():
    return E.Sheet("A3", "Проверка", "ПРМР.000000.000")


def plate(sh, x=100, y=150, w=60, h=40):
    sh.rect(x, y, w, h)
    return x, y, w, h


CASES = []


def case(name, must):
    def deco(f):
        CASES.append((name, must, f))
        return f
    return deco


@case("осевая через размерное число", "текст/линия")
def _1(sh, bad):
    x, y, w, h = plate(sh)
    sh.center((x + w / 2, y - 25), (x + w / 2, y + h + 3))
    sh.dim((x + 10, y), (x + w - 10, y), -12, "40", tol="+0,05", tpos=0.5 if bad else 0.25)


@case("размерное число касается контура", "текст/линия")
def _2(sh, bad):
    x, y, w, h = plate(sh)
    sh.dim((x + w, y), (x + w, y + h), 3.5 if bad else 12, "40", "v")


@case("размерная линия ближе 10 мм к контуру", "от контура")
def _3(sh, bad):
    x, y, w, h = plate(sh)
    sh.dim((x, y), (x + w, y), -6 if bad else -10, "60")


@case("параллельные размерные линии ближе 7 мм", "параллельные размерные")
def _4(sh, bad):
    x, y, w, h = plate(sh)
    sh.dim((x + 10, y), (x + w - 10, y), -10, "40")
    sh.dim((x, y), (x + w, y), -14 if bad else -17, "60")


@case("размерные линии пересекаются", "размерн")
def _5(sh, bad):
    x, y, w, h = plate(sh)
    sh.dim((x, y), (x + w, y), -10, "60", tpos=0.3)
    sh.dim((x + w / 2, y), (x + w / 2, y - 30), -5, "30", "v") if bad else None


@case("выноски пересекаются", "выноски пересекаются")
def _6(sh, bad):
    x, y, w, h = plate(sh)
    sh.leader((x + 10, y + h), (x + 40, y + h + 20), "А1", arrow=True)
    if bad:
        sh.leader((x + 40, y + h), (x + 5, y + h + 25), "А2", arrow=True, ha="right")
    else:
        sh.leader((x + 50, y + h), (x + 75, y + h + 25), "А2", arrow=True)


@case("линия через рамку допуска", "рамка допуска")
def _7(sh, bad):
    x, y, w, h = plate(sh)
    E.fcf(sh, x + 70, y + h + 8 if bad else y + h + 15, ["flat", "0,02"], tip=(x + w, y + h - 5), side="left")
    sh.center((x + 20, y + h + 11), (x + 160, y + h + 11)) if bad else None


@case("надпись на штриховке", "текст/линия")
def _8(sh, bad):
    x, y, w, h = plate(sh)
    sh.hatch([[(x, y), (x + w, y), (x + w, y + h), (x, y + h)]], step=2.5)
    sh.text(x + w / 2 if bad else x + w + 25, y + h / 2, "Ra 1,6")


@case("выноска через знак шероховатости", "знак шероховатости")
def _9(sh, bad):
    x, y, w, h = plate(sh)
    E.rough(sh, (x + w + 6, y + h + 12), "Ra 1,6", tip=(x + w, y + h))
    if bad:
        sh.leader((x + w - 10, y + h), (x + w + 18, y + h + 30), "Б")


@case("выноска позиции через чужие изображения", "линий контура")
def _15(sh, bad):
    sh.rect(100, 150, 60, 10)                    # деталь 1
    sh.rect(115, 160, 10, 20)                    # деталь 2 (стойка)
    tip = (105, 155) if bad else (150, 155)
    sh.position(tip, (175, 190) if bad else (175, 175), 1)


@case("ответвление без точки", "без точки")
def _10(sh, bad):
    U.wire(sh, [(100, 200), (160, 200)])
    U.wire(sh, [(130, 200), (130, 170)])
    U.resistor(sh, (160, 200), 0, "R1")
    U.resistor(sh, (130, 150), 90, "R2")
    U.resistor(sh, (80, 200), 0, "R3")
    if not bad:
        U.junction(sh, (130, 200))


@case("линии связи сливаются", "сливаются")
def _11(sh, bad):
    U.resistor(sh, (100, 200), 0, "R1")
    U.resistor(sh, (160, 200), 0, "R2")
    U.wire(sh, [(120, 200), (160, 200)])
    if bad:
        U.wire(sh, [(130, 200), (150, 200)])


@case("линия связи через корпус УГО", "резистор")
def _12(sh, bad):
    U.resistor(sh, (100, 200), 0, "R1")
    U.resistor(sh, (160, 200), 0, "R2")
    U.wire(sh, [(120, 200), (160, 200)])
    x = 110 if bad else 88                      # вертикальная связь R5 - R3: через корпус R1 или в обход
    U.resistor(sh, (x, 235), 270, "R5")
    U.wire(sh, [(x, 215), (x, 170)])
    U.resistor(sh, (x, 170), 270, "R3")


@case("висящий конец линии связи", "висящий")
def _13(sh, bad):
    U.resistor(sh, (100, 200), 0, "R1")
    U.resistor(sh, (160, 200), 0, "R2")
    U.wire(sh, [(120, 200), (150 if bad else 160, 200)])


@case("лишняя точка соединения", "лишняя точка")
def _14(sh, bad):
    U.resistor(sh, (100, 200), 0, "R1")
    U.resistor(sh, (160, 200), 0, "R2")
    U.wire(sh, [(120, 200), (160, 200)])
    if bad:
        U.junction(sh, (140, 200))


def main():
    fails = 0
    for name, must, f in CASES:
        res = {}
        for bad in (True, False):
            sh = sheet()
            f(sh, bad)
            res[bad] = sh.check()
            E.plt.close(sh.fig)
        found = any(must in m for m in res[True])
        clean = not res[False]
        ok = found and clean
        fails += not ok
        print("%-45s %s" % (name, "OK" if ok else "ОШИБКА: найдено=%s, чисто=%s %s" % (found, clean,
                                                                                       res[True][:3] + res[False][:3])))
    print("итого: %d из %d" % (len(CASES) - fails, len(CASES)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
