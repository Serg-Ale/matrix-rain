import unicodedata
import unittest

try:
    import numpy as np

    from core import dots
    from core.painter import Painter
    from core.screen import Screen
except ImportError:
    np = None


def layer(rows, cols, mask=0, ink=0xFF0000, back=0x000008):
    return dots.Layer(np.full((rows, cols), mask, np.uint8), np.full((rows, cols), ink, np.int32), np.full((rows, cols), back, np.int32))


@unittest.skipIf(np is None, 'needs numpy')
class DotCanvasTests(unittest.TestCase):
    def test_a_plotted_dot_becomes_its_braille_bit(self):
        c = dots.DotCanvas(2, 2)
        c.plot(np.array([3]), np.array([7]), 2)
        masks = c.masks()
        self.assertEqual(masks[1, 1], 0x80)
        self.assertEqual(np.count_nonzero(masks), 1)
        self.assertEqual(c.owner[1, 1], 2)

    def test_dots_outside_the_canvas_are_dropped(self):
        c = dots.DotCanvas(2, 2)
        c.plot(np.array([-1, 4, 0]), np.array([0, 0, 8]), 1)
        self.assertFalse(c.masks().any())

    def test_a_stamp_hides_what_is_under_its_mask(self):
        c = dots.DotCanvas(1, 2)
        c.light[:] = 1
        c.stamp(np.zeros((4, 2), np.float32), np.ones((4, 2), np.float32), 0, 0, 1)
        self.assertEqual(c.masks().tolist(), [[0, 0xFF]])

    def test_a_stamp_is_clipped_at_edges_and_horizon(self):
        c = dots.DotCanvas(2, 2)
        full = np.ones((20, 20), np.float32)
        c.stamp(full, full, -5, -5, 3, bottom=4)
        self.assertEqual(c.masks().tolist(), [[0xFF, 0xFF], [0, 0]])
        c.stamp(full, full, 90, 90, 3)

    def test_haze_stays_off_drawn_cells(self):
        c = dots.DotCanvas(1, 2)
        c.plot(np.array([0]), np.array([0]), 1)
        self.assertEqual(c.masks(np.ones((4, 4), np.float32)).tolist(), [[0x01, 0xFF]])

    def test_octants_fill_the_same_dots_as_braille(self):
        self.assertEqual(len(set(dots.OCTANTS.tolist())), 256)
        for code in range(0x1CD00, 0x1CDE6):
            try:
                name = unicodedata.name(chr(code))
            except ValueError:
                self.skipTest('this Python predates Unicode 16')
            order = (0x01, 0x08, 0x02, 0x10, 0x04, 0x20, 0x40, 0x80)
            mask = sum(order[int(d) - 1] for d in name.split('-')[1])
            self.assertEqual(dots.OCTANTS[mask], code)

    def test_pack_and_unpack_agree(self):
        self.assertEqual(dots.unpack(int(dots.pack(np.array([16., 200., 300.]), 8))), (16, 200, 255))


@unittest.skipIf(np is None, 'needs numpy')
class PainterTests(unittest.TestCase):
    def setUp(self):
        self.blank = [[None] * 3 for _ in range(2)]
        self.painter = Painter(2, 3, True)

    def test_first_frame_paints_everything_but_the_last_corner(self):
        self.assertEqual(self.painter.frame(layer(2, 3, 0xFF), self.blank).count('⣿'), 5)

    def test_an_unchanged_frame_writes_nothing(self):
        self.painter.frame(layer(2, 3, 0xFF), self.blank)
        self.assertEqual(self.painter.frame(layer(2, 3, 0xFF), self.blank), '')

    def test_only_the_changed_cell_is_written(self):
        self.painter.frame(layer(2, 3, 0xFF), self.blank)
        after = layer(2, 3, 0xFF)
        after.codes[1, 1] = 0x2801
        out = self.painter.frame(after, self.blank)
        self.assertIn('\x1b[2;2H', out)
        self.assertEqual((out.count('⠁'), out.count('⣿')), (1, 0))

    def test_overlay_text_covers_dots(self):
        self.blank[0][0] = ('Q', (255, 255, 255), False, False)
        self.assertIn('Q', self.painter.frame(layer(2, 3, 0xFF), self.blank))

    def test_wall_tiles_receive_the_layer_as_cells(self):
        screen = Screen(2, 3)
        screen.set_layer(layer(2, 3, 0x01))
        cells, bgs = screen.extract(0, 1, 2, 2)
        self.assertEqual(cells[0], (0, 0, '⠁', (255, 0, 0), False, False))
        self.assertEqual((len(cells), bgs), (4, []))


if __name__ == '__main__':
    unittest.main()
