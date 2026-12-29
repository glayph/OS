#!/usr/bin/env python3
"""Layout decisions of meowos-displays, from captured xrandr output."""
import importlib.machinery
import importlib.util
import pathlib
import unittest

path = str(pathlib.Path(__file__).parent.parent / 'desktop/shell/meowos-displays')
loader = importlib.machinery.SourceFileLoader('displays', path)
displays = importlib.util.module_from_spec(importlib.util.spec_from_loader('displays', loader))
loader.exec_module(displays)


def plan(*lines):
    return ' '.join(displays.plan(displays.parse('\n'.join(lines))))


class Layout(unittest.TestCase):
    def test_scale_follows_pixel_density(self):
        for pixels, size, wanted in (('1920x1080', '527mm x 296mm', 100),    # 24" desktop
                                     ('1920x1080', '344mm x 193mm', 125),    # 15.6" laptop
                                     ('1920x1080', '294mm x 165mm', 150),    # 13.3" laptop
                                     ('3840x2160', '344mm x 193mm', 200),    # 4K laptop
                                     ('1280x720', '0mm x 0mm', 100),         # VM
                                     ('1080x1920', '296mm x 527mm', 100)):   # rotated
            line = f'eDP-1 connected primary {pixels}+0+0 (normal left) {size}'
            self.assertEqual(displays.recommended_scale(line), wanted, (pixels, size))

    def test_highest_refresh_rate_is_chosen(self):
        query = '\n'.join(['eDP-1 connected primary 1920x1080+0+0 (normal) 344mm x 193mm',
                           '   1920x1080     60.00*+  90.00    59.94  ',
                           '   1280x720     120.00    60.00  ',
                           'DP-1 disconnected (normal left)'])
        self.assertEqual(' '.join(displays.fastest(query)), '--output eDP-1 --mode 1920x1080 --rate 90.00')
        self.assertEqual(displays.fastest(query.replace('60.00*+  90.00', '60.00 +  90.00*')), [])

    def test_single_screen_is_left_alone(self):
        self.assertEqual(plan('eDP-1 connected primary 1920x1080+0+0 (normal) 344mm x 193mm'), '')

    def test_mirrored_screens_are_extended(self):
        self.assertEqual(plan('HDMI-1 connected 1920x1080+0+0', 'eDP-1 connected 1920x1080+0+0'),
                         '--output eDP-1 --auto --primary --pos 0x0 --output HDMI-1 --auto --right-of eDP-1')

    def test_new_screen_is_switched_on(self):
        self.assertIn('--output DP-1 --auto --right-of eDP-1',
                      plan('eDP-1 connected primary 1920x1080+0+0', 'DP-1 connected (normal left)'))

    def test_unplugged_screen_is_switched_off(self):
        self.assertIn('--output DP-1 --off',
                      plan('eDP-1 connected primary 1920x1080+0+0', 'DP-1 disconnected 1920x1080+1920+0'))

    def test_extended_layout_is_kept(self):
        self.assertEqual(plan('eDP-1 connected primary 1920x1080+0+0', 'DP-1 connected 1280x1024+1920+0'), '')


if __name__ == '__main__':
    unittest.main()
