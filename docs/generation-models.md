# Festlegung der Bildmodelle für Dreamhild 1.0 (Teststand)

24 Bildmodelle in neun Familien: SDXL 7, Illustrious 3, Pony 2, SD 1.5 4, Z-Image 2, FLUX 3, Qwen-Image 1, ERNIE 1, Anima 1. Kein zusätzlicher Download oder aktiver Workflow für die vier entfernten Checkpoints. Vorhandene private Modelldateien und PNGs werden nicht ungefragt gelöscht.

## Quellen und Workflows

Die Schritte sind die tatsächlichen Inferenzschritte. Alle neuen Modelle verwenden CFG 1; ein negativer Prompt wäre wirkungslos. Das Menü bietet für diese Modelle Grundbild und anschließend unabhängiges Hochskalieren an. Die exakten Dateinamen, Byte-Größen, SHA-256-Prüfsummen und festgeschriebenen Quellrevisionen befinden sich in `assets/downloads.json`.

| Modell | Modell-/Downloadquelle | ComfyUI / Sampling | Basisgröße |
|---|---|---|---|
| ERNIE-Image-Turbo FP8 | [Baidu](https://huggingface.co/baidu/ERNIE-Image-Turbo), [Comfy-Org](https://huggingface.co/Comfy-Org/ERNIE-Image), [Bedovyy FP8](https://huggingface.co/Bedovyy/ERNIE-Image-Quantized) | [ERNIE Turbo](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_ernie_image_turbo.json): 8, Euler/simple, Prompt Enhancer aktiv | 1024 × 1024, plus alle von Baidu genannten Seitenverhältnisse |
| Qwen-Image-2512 Lightning | [Qwen](https://huggingface.co/Qwen/Qwen-Image-2512), [Comfy-Org FP8](https://huggingface.co/Comfy-Org/Qwen-Image_ComfyUI), [LightX2V 8-Step BF16](https://huggingface.co/lightx2v/Qwen-Image-2512-Lightning) | Qwen-Image-ComfyUI, [LightX2V](https://huggingface.co/lightx2v/Qwen-Image-Lightning): 8, Euler/simple, shift 3, LoRA 1 | 1328 × 1328, plus alle Qwen-Modellkartengrößen |
| FLUX.3 Image Klein INT8 | [BFL](https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy), [öffentlicher Mirror](https://huggingface.co/KoalaNation/FLUX-3-KLEIN-MODELS) | [FLUX.3 Destilliert T2I](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_flux3_klein_distilled_t2i.json): 16, Euler/simple, W4A8 Prompt-Upsampler aktiv | 1024 × 1024, ca. 1 MP |
| Anima Turbo 1.2 BF16 | [CircleStone Labs](https://huggingface.co/circlestone-labs/Anima) | [Anima Base-Vorlage](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_anima_base_v1.json), Herstellerwerte Turbo 1.2: 8, Euler/simple, eingebauter shift 3 | 1024 × 1024, ca. 1 MP |

FLUX.3 und Anima: Die Auflösungen folgen der Formel des [ResolutionSelector](https://github.com/Comfy-Org/ComfyUI/blob/v0.44.0/comfy_extras/nodes_resolution.py) bei einem Megapixel und Vielfachen von 16. **FLUX.3: von Christoph am 16.12.2026 freigegeben.** Die offizielle Vorlage gibt Vielfache von 8 vor, obwohl `EmptyFlux2LatentImage` bei 16-Schritten arbeitet. Die abgestimmten 16er-Auflösungen verhindern abgeschnittene Seitenlängen.

ERNIE verwendet seine eigene vom Comfy-Org-Repository bereitgestellte VAE mit abweichender Prüfsumme gegenüber FLUX.2. Die separate lokale Benennung vermeidet Dateikonflikte. FLUX.3 verwendet die vom offiziellen Comfy-Template vorgesehene W4A8-Variante des Prompt-Upsamplers. Der nicht gegatete Mirror entspricht den FLUX.3-Gewichten aus RestoRenate. Anima und Qwen teilen dieselbe Qwen-Image-VAE.

Die in den Graphen enthaltenen Systemtexte für die beiden modellinternen Prompt-Erweiterer stammen unverändert aus den jeweiligen verlinkten ComfyUI-Templates. Der vom Nutzer eingegebene Ausgangsprompt wird in den nativen Comfy-Knoten beibehalten, nicht durch erfundene Metadaten ergänzt.

Lizenz: ERNIE und Qwen Apache 2.0; FLUX.3 FLUX Kommunity License v1.0; Anima CircleStone Non-Commercial License 1.2. Verbindlich sind die Lizenztexte der verlinkten Modellseiten. Die Bildbeispiele für die vier neuen Modelle bleiben bis zur Quellenauswahl durch Christoph leer.

## SD 1.5 LCM · Teststand 0.5.70

Der isolierte [Vergleichslauf](https://github.com/muelli1975/Dreamhild/actions/runs/49728411184) prüfte an den vier SD-1.5-Checkpoints Basis und Latent-Hires mit vier LCM-Schritten sowie Denoise 0,55 und 0,65. Die neue Testversion ergänzt drei optionale Verfahren: LCM · Base, LCM · Hires Fix · Latent und LCM · Hires Fix · Upscaler.

Alle vier Checkpoints verwenden dieselbe [LCM-LoRA SDv1.5](https://huggingface.co/latent-consistency/lcm-lora-sdv1-5) (Modellkarte: Open RAIL++). Gemäß den [ComfyUI-LCM-Beispielen](https://comfyanonymous.github.io/ComfyUI_examples/lcm/) wird die LoRA ausschließlich auf das Modell angewendet (Stärke 1), ergänzt durch ModelSamplingDiscrete LCM (zsnr aus), LCM-Sampler, SGM Uniform und CFG 1. Der Negativprompt hat bei CFG 1 keine Wirkung. Grundbild: sechs Schritte; Hires bei 2×: vier zusätzliche Schritte bei Denoise 0,55 (Latent) beziehungsweise drei bei Denoise 0,35 (Upscaler). Grundgrößen, klassische Verfahren und Modellvorgaben bleiben unverändert.

Die konkreten 6/4- bzw. 6/3-Schritte-Einstellungen und Hires-Denoise-Werte sind Testwerte, keine behauptete Herstellerempfehlung oder nachgewiesene optimale Einstellung. Hyper-SD15 8-Step CFG bleibt ein möglicher Vergleichskandidat, falls Negativprompt und Modellcharakter wichtiger sind.
