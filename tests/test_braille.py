import unittest

from core.braille import BRAILLE_BASE, BrailleCanvas
from modes.braille import dot_visible


def one_cell(canvas):
    cells = list(canvas.cells())
    assert len(cells) == 1, cells
    return cells[0]


class BrailleCanvasTests(unittest.TestCase):
    def test_single_dot_characters(self):
        # (dx, dy) -> the braille character with only that dot raised.
        expected = {
            (0, 0): '⠁', (0, 1): '⠂', (0, 2): '⠄', (0, 3): '⡀',
            (1, 0): '⠈', (1, 1): '⠐', (1, 2): '⠠', (1, 3): '⢀',
        }
        for (dx, dy), char in expected.items():
            canvas = BrailleCanvas(2, 2)
            canvas.plot(dx, dy, (9, 9, 9))
            self.assertEqual(one_cell(canvas)[:3], (0, 0, char))

    def test_all_eight_dots_make_the_full_cell(self):
        canvas = BrailleCanvas(1, 1)
        for py in range(4):
            for px in range(2):
                canvas.plot(px, py, (1, 2, 3))
        self.assertEqual(one_cell(canvas)[2], chr(BRAILLE_BASE + 0xFF))

    def test_dots_map_to_the_right_cell(self):
        canvas = BrailleCanvas(3, 3)
        canvas.plot(5, 9, (1, 1, 1))  # cell (row 2, col 2)
        y, x, _, _, _ = one_cell(canvas)
        self.assertEqual((y, x), (2, 2))

    def test_out_of_bounds_is_ignored(self):
        canvas = BrailleCanvas(2, 2)
        for px, py in ((-1, 0), (0, -1), (4, 0), (0, 8)):
            canvas.plot(px, py, (1, 1, 1))
        self.assertEqual(list(canvas.cells()), [])

    def test_brightest_dot_colors_the_cell(self):
        canvas = BrailleCanvas(1, 1)
        canvas.plot(0, 0, (0, 90, 0))
        canvas.plot(1, 3, (255, 255, 255), bold=True)
        canvas.plot(0, 1, (0, 120, 0))
        _, _, _, rgb, bold = one_cell(canvas)
        self.assertEqual((rgb, bold), ((255, 255, 255), True))

    def test_dot_dimensions(self):
        canvas = BrailleCanvas(5, 7)
        self.assertEqual((canvas.dot_width, canvas.dot_height), (14, 20))


class DotVisibleTests(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(dot_visible(3, 7, 11, 0.5), dot_visible(3, 7, 11, 0.5))

    def test_extremes(self):
        self.assertTrue(all(dot_visible(x, y, 5, 1.0) for x in range(20) for y in range(20)))
        self.assertFalse(any(dot_visible(x, y, 5, 0.0) for x in range(20) for y in range(20)))

    def test_keep_fraction_is_roughly_honoured(self):
        hits = sum(dot_visible(x, y, 9, 0.3) for x in range(60) for y in range(60))
        self.assertAlmostEqual(hits / 3600, 0.3, delta=0.08)


if __name__ == '__main__':
    unittest.main()
