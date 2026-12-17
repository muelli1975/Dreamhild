"""Grouping must change the presentation, never the saved workflows."""
import unittest
from dreamhild_workflows import (
    CLASSIC, DISTILLED, LATENT, LATENT_TWO_PASS, LCM_BASE, LCM_LATENT, LCM_PIXEL,
    TILED, METHOD_NAMES, MODELS, PROCEDURES,
    SD15, SD15_LATENT, SD15_PIXEL, TURBO, TURBO_BASE, method_groups, methods_for,
)
from language import ENGLISH


class MethodGroups(unittest.TestCase):
    def test_exact_menu_groups(self):
        for key in MODELS:
            with self.subTest(key=key):
                groups = method_groups(key)
                if key in DISTILLED:
                    expected = (*PROCEDURES[:2], TILED) if key in ('flux', 'schnell') else PROCEDURES[:2]
                    self.assertEqual(groups, ((None, expected),))
                elif key in SD15:
                    self.assertEqual(groups, (
                        ('Standardverfahren', (*PROCEDURES[:2], SD15_PIXEL, TILED, SD15_LATENT, CLASSIC)),
                        ('Beschleunigte Verfahren', (LCM_BASE, LCM_PIXEL, LCM_LATENT)),
                    ))
                else:
                    self.assertEqual(groups, (
                        ('Standardverfahren', (*PROCEDURES, TILED, LATENT, LATENT_TWO_PASS)),
                        ('Beschleunigte Verfahren', (TURBO_BASE, TURBO)),
                    ))
                flattened = [method for _, methods in groups for method in methods]
                self.assertCountEqual(flattened, methods_for(key))
                self.assertEqual(len(flattened),len(set(flattened)))
                labels = [METHOD_NAMES[method] for method in flattened]
                self.assertEqual(len(labels), len(set(labels)))
                if key in DISTILLED:
                    expected = ['Base', 'Upscale', TILED] if key in ('flux', 'schnell') else ['Base', 'Upscale']
                elif key in SD15:
                    expected = ['Base', 'Upscale', 'Hires Fix · Upscaler', TILED,
                                'Hires Fix · Latent', 'Hires Fix · Ultimate',
                                'LCM · Base', 'LCM · Hires Fix · Upscaler', 'LCM · Hires Fix · Latent']
                else:
                    expected = ['Base', 'Upscale', 'Hires Fix · Upscaler', TILED,
                                'Hires Fix · Latent', 'Hires Fix · Latent 2-Pass',
                                'DMD2 · Base', 'DMD2 · Hires Fix']
                self.assertEqual(labels, expected)

    def test_headings_are_localized(self):
        self.assertEqual(ENGLISH['Standardverfahren'], 'Standard methods')
        self.assertEqual(ENGLISH['Beschleunigte Verfahren'], 'Accelerated methods')
