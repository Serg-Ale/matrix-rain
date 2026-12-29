"""Unit tests for core.palette's gradient derivation.

Run: python3 -m unittest discover -s tests -t .
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import palette  # noqa: E402


class ThemeGradientStopsTests(unittest.TestCase):
    def test_every_theme_has_num_shades_stops(self):
        for theme in palette.COLOR_PALETTE:
            stops = palette.theme_gradient_stops(theme)
            self.assertEqual(len(stops), palette.NUM_SHADES)

    def test_every_theme_starts_white(self):
        # Index 0 in COLOR_PALETTE is always the white head (xterm index 15).
        for theme in palette.COLOR_PALETTE:
            stops = palette.theme_gradient_stops(theme)
            self.assertEqual(stops[0], (255, 255, 255))

    def test_unknown_theme_falls_back_to_green(self):
        self.assertEqual(
            palette.theme_gradient_stops('not-a-real-theme'),
            palette.theme_gradient_stops('green'),
        )

    def test_stops_are_rgb_tuples(self):
        for rgb in palette.theme_gradient_stops('green'):
            self.assertEqual(len(rgb), 3)
            for channel in rgb:
                self.assertTrue(0 <= channel <= 255)


class ContrastRgbTests(unittest.TestCase):
    def test_known_theme(self):
        rgb = palette.contrast_rgb('green')
        self.assertEqual(len(rgb), 3)

    def test_unknown_theme_uses_default_index(self):
        from core.color import index256_to_rgb
        self.assertEqual(palette.contrast_rgb('not-a-real-theme'), index256_to_rgb(51))


if __name__ == '__main__':
    unittest.main()


class AccentTests(unittest.TestCase):
    def test_accent_stops_shape(self):
        stops = palette.accent_gradient_stops((110, 57, 198))
        self.assertEqual(len(stops), palette.NUM_SHADES)
        self.assertEqual(stops[0], (255, 255, 255))
        self.assertEqual(stops[3], (110, 57, 198))

    def test_contrast_is_hue_opposite(self):
        self.assertEqual(palette.accent_contrast_rgb((255, 0, 0)), (0, 255, 255))


class ReadAccentTests(unittest.TestCase):
    def test_reads_window_decoration_focus(self):
        import tempfile
        from core import accent
        with tempfile.NamedTemporaryFile('w', suffix='.ini', delete=False) as f:
            f.write('[Colors:Window]\nDecorationFocus=110,57,198\n[General]\nfixed=Mono,10%\n')
        try:
            self.assertEqual(accent.read_accent(f.name), (110, 57, 198))
        finally:
            os.unlink(f.name)

    def test_missing_file_is_none(self):
        from core import accent
        self.assertIsNone(accent.read_accent('/nonexistent/kdeglobals'))
        self.assertIsNone(accent.read_accent('/nonexistent/colors.toml'))

    def test_accent_read_from_omarchy_colors(self):
        import os
        import tempfile

        from core import accent
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'colors.toml')
            with open(path, 'w') as f:
                f.write('background = "#000000"\naccent = "#7b534e"\n')
            self.assertEqual(accent.read_accent(path), (0x7b, 0x53, 0x4e))
