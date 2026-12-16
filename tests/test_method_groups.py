"""Grouping must change the presentation, never the saved workflows."""
import unittest
from dreamhild_workflows import (
    CLASSIC, BASE_UPSCALE_ONLY, LATENT, LATENT_TWO_PASS, LCM_METHODS, MODELS, PROCEDURES,
    SD15, SD15_LATENT, SD15_PIXEL, TURBO, TURBO_BASE, method_groups, methods_for,
)
from language import ENGLISH


class MethodGroups(unittest.TestCase):
    def test_exact_menu_groups(self):
        for key in MODELS:
            with self.subTest(key=key):
                groups = method_groups(key)
                if key in BASE_UPSCALE_ONLY:
                    self.assertEqual(groups, ((None, PROCEDURES[:2]),))
                elif key in SD15:
                    self.assertEqual(groups, (
                        ('Standardverfahren', (*PROCEDURES[:2], SD15_LATENT, SD15_PIXEL, CLASSIC)),
                        ('Beschleunigte Verfahren', LCM_METHODS),
                    ))
                else:
                    self.assertEqual(groups, (
                        ('Standardverfahren', (*PROCEDURES, LATENT, LATENT_TWO_PASS)),
                        ('Beschleunigte Verfahren', (TURBO_BASE, TURBO)),
                    ))
                flattened = [method for _, methods in groups for method in methods]
                self.assertCountEqual(flattened, methods_for(key))
                self.assertEqual(len(flattened),len(set(flattened)))

    def test_headings_are_localized(self):
        self.assertEqual(ENGLISH['Standardverfahren'], 'Standard methods')
        self.assertEqual(ENGLISH['Beschleunigte Verfahren'], 'Accelerated methods')
