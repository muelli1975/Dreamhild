"""Cursor-relative placement, independent of the menu width."""
from offline import OfflineTestCase
from unittest.mock import Mock, patch

from model_hints import DESCRIPTIONS, position_tooltip
from upscalers import GROUPS, UPSCALERS


class UpscalerHints(OfflineTestCase):
    def test_every_choice_has_a_distinct_bilingual_hint(self):
        keys = [key for _, group in GROUPS for key in group] + ['lanczos']
        self.assertCountEqual(keys, list(UPSCALERS))
        for lang in (0, 1):
            texts = [DESCRIPTIONS[UPSCALERS[key]][lang].strip() for key in keys]
            self.assertNotIn('', texts)
            self.assertEqual(len(set(texts)), len(keys))
            for text in texts:
                self.assertNotIn('DreamShaper', text)
                self.assertNotIn('Hires Fix', text)
        for label in UPSCALERS.values():
            de, en = DESCRIPTIONS[label]
            self.assertNotEqual(de, en)



class TooltipPlacement(OfflineTestCase):
    def test_pointer_and_monitor_edges(self):
        for area, pointer, position in (
            ((0, 0, 1024, 768), (25, 30), (39, 48)),
            ((0, 0, 1024, 768), (993, 110), (659, 128)),
            ((0, 0, 1024, 768), (30, 750), (44, 632)),
            ((0, 0, 1024, 768), (1000, 750), (666, 632)),
            ((-1600, -180, 0, 720), (-60, -100), (-394, -82)),
            ((1920, 0, 3200, 960), (3199, 959), (2865, 841)),
            ((0, 0, 1024, 768), (-760, 150), (-746, 168)),
        ):
            with self.subTest(area=area, pointer=pointer):
                window, control = Mock(), Mock()
                window.winfo_reqwidth.return_value = 320
                window.winfo_reqheight.return_value = 100
                control.winfo_pointerxy.return_value = pointer
                with patch('model_hints.pointer_work_area', return_value=area):
                    position_tooltip(window, control)
                window.geometry.assert_called_once_with(f"+{position[0]}+{position[1]}")
