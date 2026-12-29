import unittest

from core import bloom
from core.screen import Screen


class ComputeGlowTests(unittest.TestCase):
    def test_dim_source_emits_nothing(self):
        self.assertEqual(bloom.compute_glow([(2, 2, (0, 60, 0))], 5, 5), {})

    def test_bright_source_lights_neighbours_not_distant_cells(self):
        glow = bloom.compute_glow([(2, 2, (255, 255, 255))], 5, 5)
        self.assertIn((2, 3), glow)
        self.assertIn((1, 2), glow)
        self.assertNotIn((0, 0), glow)

    def test_sideways_reaches_further_than_vertical(self):
        glow = bloom.compute_glow([(5, 5, (255, 255, 255))], 11, 11)
        self.assertIn((5, 7), glow)
        self.assertNotIn((7, 5), glow)

    def test_glow_is_tinted_by_source_color(self):
        r, g, b = bloom.compute_glow([(2, 2, (0, 255, 0))], 5, 5)[(2, 3)]
        self.assertEqual((r, b), (0, 0))
        self.assertGreater(g, 0)

    def test_overlapping_glows_add_and_clamp(self):
        one = bloom.compute_glow([(2, 1, (255, 255, 255))], 5, 5)[(2, 2)]
        two = bloom.compute_glow([(2, 1, (255, 255, 255)), (2, 3, (255, 255, 255))], 5, 5)[(2, 2)]
        self.assertGreater(two[0], one[0])
        many = bloom.compute_glow([(2, 1, (255, 255, 255))] * 50, 5, 5, strength=5.0)
        self.assertEqual(max(max(c) for c in many.values()), 255)

    def test_off_screen_is_dropped(self):
        glow = bloom.compute_glow([(0, 0, (255, 255, 255))], 3, 3)
        self.assertTrue(all(0 <= y < 3 and 0 <= x < 3 for y, x in glow))


class ScreenBloomTests(unittest.TestCase):
    def test_bloom_fills_only_cells_without_a_character(self):
        screen = Screen(5, 5)
        screen.set_cell(2, 2, 'A', (255, 255, 255))
        screen.set_cell(2, 3, 'B', (0, 90, 0))
        screen.apply_bloom()
        self.assertIsNone(screen._bg[2][2])
        self.assertIsNone(screen._bg[2][3])
        self.assertIsNotNone(screen._bg[2][1])

    def test_bloom_adds_to_an_existing_fill(self):
        screen = Screen(5, 5)
        screen.set_cell(2, 2, 'A', (255, 255, 255))
        screen.set_bg(2, 1, (10, 10, 10))
        screen.apply_bloom()
        self.assertTrue(all(c > 10 for c in screen._bg[2][1]))


if __name__ == '__main__':
    unittest.main()
