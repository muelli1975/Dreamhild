"""Grouping must change the presentation, never the saved workflows."""
from offline import OfflineTestCase
from dreamhild_workflows import (
    SIGNATURE, ULTIMATE, DISTILLED, LATENT, LATENT_TWO_PASS, LCM_BASE, LCM_LATENT, LCM_PIXEL,
    METHOD_NAMES, MODELS, PROCEDURES,
    SD15, SD15_LATENT, SD15_PIXEL, TURBO, TURBO_BASE, method_groups, methods_for,
)
from language import ENGLISH


class MethodGroups(OfflineTestCase):
    def test_exact_menu_groups(self):
        for key in MODELS:
            with self.subTest(key=key):
                groups = method_groups(key)
                if key in DISTILLED or key == 'realanima':
                    self.assertEqual(groups, ((None, PROCEDURES[:2]),))
                elif key in SD15:
                    self.assertEqual(groups, (
                        ('Standardverfahren', (*PROCEDURES[:2], SD15_PIXEL, SD15_LATENT, ULTIMATE, SIGNATURE)),
                        ('Beschleunigte Verfahren', (LCM_BASE, LCM_PIXEL, LCM_LATENT)),
                    ))
                else:
                    self.assertEqual(groups, (
                        ('Standardverfahren', (*PROCEDURES, LATENT, LATENT_TWO_PASS, ULTIMATE)),
                        ('Beschleunigte Verfahren', (TURBO_BASE, TURBO)),
                    ))
                flattened = [method for _, methods in groups for method in methods]
                self.assertCountEqual(flattened, methods_for(key))
                self.assertEqual(len(flattened),len(set(flattened)))
                labels = [METHOD_NAMES[method] for method in flattened]
                self.assertEqual(len(labels), len(set(labels)))
                if key in DISTILLED or key == 'realanima':
                    expected = ['Base', 'Skalieren']
                elif key in SD15:
                    expected = ['Base', 'Skalieren', 'Hires Fix · Upscaler',
                                'Hires Fix · Latent', 'Ultimate SD Upscale', 'Hires Fix · Signature',
                                'LCM · Base', 'LCM · Hires Fix · Upscaler', 'LCM · Hires Fix · Latent']
                else:
                    expected = ['Base', 'Skalieren', 'Hires Fix · Upscaler',
                                'Hires Fix · Latent', 'Hires Fix · Latent 2-Pass', 'Ultimate SD Upscale',
                                'DMD2 · Base', 'DMD2 · Hires Fix']
                self.assertEqual(labels, expected)

    def test_headings_are_localized(self):
        self.assertEqual(ENGLISH['Standardverfahren'], 'Standard methods')
        self.assertEqual(ENGLISH['Beschleunigte Verfahren'], 'Accelerated methods')
