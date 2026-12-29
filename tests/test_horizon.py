import unittest

try:
    import numpy as np

    from core import daylight
    from core.screen import Screen
    from modes.horizon import HorizonMode
except ImportError:
    np = None


class FakeApp:
    follow_accent = None
    base_speed = 0.5
    density = 7

    def __init__(self, height, width):
        self.height, self.width = height, width
        self.screen = Screen(height, width)

    def add_char(self, y, x, char, color):
        self.screen.set_cell(y, x, char, color[0])


@unittest.skipIf(np is None, 'needs numpy and Pillow')
class DaylightTests(unittest.TestCase):
    def test_lab_round_trip(self):
        rgb = np.array([[12, 200, 99], [255, 255, 255], [0, 0, 0]])
        np.testing.assert_allclose(daylight.from_lab(daylight.to_lab(rgb)), rgb, atol=0.5)

    def test_each_body_rules_its_own_hour(self):
        night, day = daylight.moment(0), daylight.moment(2)
        self.assertGreater(night['moon'], night['sun'])
        self.assertGreater(day['sun'], day['moon'])

    def test_the_day_closes_without_a_jump(self):
        a, b = daylight.moment(3.9999), daylight.moment(4)
        for key in daylight.MATERIALS + daylight.LEVELS:
            np.testing.assert_allclose(a[key], b[key], atol=1e-3)

    def test_gold_stands_out_from_the_sky_by_day(self):
        now = daylight.moment(2)
        self.assertGreater(now['gold'][1][0] - now['sky'][1][0], 0.3)

    def test_following_an_accent_keeps_the_light(self):
        now = daylight.moment(1)
        for name in daylight.MATERIALS:
            np.testing.assert_allclose(daylight.tinted(now, (120, 60, 200))[name][:, 0], now[name][:, 0])


@unittest.skipIf(np is None, 'needs numpy and Pillow')
class HorizonTests(unittest.TestCase):
    def test_draws_at_any_size_and_hour(self):
        for size in ((1, 1), (4, 10), (24, 80), (60, 40), (50, 200), (130, 358)):
            app, mode = FakeApp(*size), HorizonMode()
            for hour in (0, 1.8, 3):
                mode.hour = hour
                app.screen.clear()
                mode.render(app)
                self.assertEqual(app.screen.layer.codes.shape, size)

    def test_stacked_screens_put_the_horizon_on_the_seam(self):
        app, mode = FakeApp(130, 358), HorizonMode()
        mode.render(app)
        self.assertTrue(mode.tall)
        self.assertEqual(mode.seam_dot, 64 * 4)
        self.assertLess(mode.sun_at[1], mode.seam)
        self.assertGreater(mode.moon_at[1], mode.seam)

    def test_skip_travels_to_whole_hours(self):
        mode = HorizonMode()
        mode.hour = 0.2
        self.assertEqual(mode.skip(1), 'Hour: Dawn')
        self.assertEqual(mode.skip(1), 'Hour: Day')
        for _ in range(100):
            mode.tick(0.1)
        self.assertAlmostEqual(mode.hour % 4, 2, delta=0.2)
        mode.hour, mode._goal = 2.1, None
        self.assertEqual(mode.skip(-1), 'Hour: Dawn')


if __name__ == '__main__':
    unittest.main()
