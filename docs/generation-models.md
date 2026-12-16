# Festlegung der Bildmodelle für Dreamhild 1.0 (Teststand)

24 Bildmodelle in neun Familien: SDXL 7, Illustrious 3, Pony 2, SD 1.5 4, Z-Image 2, FLUX 3, Qwen-Image 1, Anima 1, Chroma 1. Kein zusätzlicher Download oder aktiver Workflow für die entfernten Checkpoints und das verworfene Modell. Vorhandene private Modelldateien und PNGs werden nicht ungefragt gelöscht.

## Quellen und Workflows

Die Schritte sind die tatsächlichen Inferenzschritte. Die destillierten neuen Modelle verwenden CFG 1; ein negativer Prompt wäre wirkungslos. Chroma1-HD verwendet dagegen CFG 3,5 und beide Promptfelder. Das Menü bietet für diese Modelle Grundbild und anschließend unabhängiges Hochskalieren an. Die exakten Dateinamen, Byte-Größen, SHA-256-Prüfsummen und festgeschriebenen Quellrevisionen befinden sich in `assets/downloads.json`.

| Modell | Modell-/Downloadquelle | ComfyUI / Sampling | Basisgröße |
|---|---|---|---|
| FLUX.1 Schnell FP8 | [Black Forest Labs](https://huggingface.co/black-forest-labs/FLUX.1-schnell), [Kijai FP8 E4M3FN](https://huggingface.co/Kijai/flux-fp8/blob/2ef6f85f9f4b94634f995ba0bfa84fd3ab865c1d/flux1-schnell-fp8-e4m3fn.safetensors) | Native ComfyUI UNETLoader: 4, CFG 1, Euler/simple; unveränderte Textencoder und VAE | 1536 × 1024 (3:2) |
| Qwen-Image-2512 Lightning | [Qwen](https://huggingface.co/Qwen/Qwen-Image-2512), [Comfy-Org FP8](https://huggingface.co/Comfy-Org/Qwen-Image_ComfyUI), [LightX2V 8-Step BF16](https://huggingface.co/lightx2v/Qwen-Image-2512-Lightning) | Qwen-Image-ComfyUI, [LightX2V](https://huggingface.co/lightx2v/Qwen-Image-Lightning): 8, Euler/simple, shift 3, LoRA 1 | 1584 × 1056 (3:2), plus alle Qwen-Modellkartengrößen |
| FLUX.3 Image Klein INT8 | [BFL](https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy), [öffentlicher Mirror](https://huggingface.co/KoalaNation/FLUX-3-KLEIN-MODELS) | [FLUX.3 Destilliert T2I](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_flux3_klein_distilled_t2i.json): 16, Euler/simple, W4A8 Prompt-Upsampler aktiv | 1248 × 832 (3:2), ca. 1 MP |
| Anima Turbo 1.2 BF16 | [CircleStone Labs](https://huggingface.co/circlestone-labs/Anima) | [Anima Base-Vorlage](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_anima_base_v1.json), Herstellerwerte Turbo 1.2: 8, Euler/simple, eingebauter shift 3 | 1248 × 832 (3:2), ca. 1 MP |

FLUX.3 und Anima: Die Auflösungen folgen der Formel des [ResolutionSelector](https://github.com/Comfy-Org/ComfyUI/blob/v0.44.0/comfy_extras/nodes_resolution.py) bei einem Megapixel und Vielfachen von 16. **FLUX.3: von Christoph am 16.12.2026 freigegeben.** Die offizielle Vorlage gibt Vielfache von 8 vor, obwohl `EmptyFlux2LatentImage` bei 16-Schritten arbeitet. Die abgestimmten 16er-Auflösungen verhindern abgeschnittene Seitenlängen. Die quadratische 1024 × 1024 bleibt auswählbar. Als Modellvorgabe dient je Modell die 3:2-Querformatgröße der Modellkarte bzw. offiziellen Vorlage. Neuere ausdrückliche Vereinbarung vom 16.12.2026 (08:43 UTC): Z-Image Turbo und Z-Anime starten beide mit 1536 × 1024 (3:2). Der automatische Beschnitt von 1920 × 1088 auf 1920 × 1080 entfällt; es werden nur direkt generierbare 16er-Auflösungen angeboten. 1920 × 1088 und 1280 × 720 bleiben auswählbar. Sampling (Z-Image Turbo: 9 Schritte, CFG 1, Euler Ancestral, Beta, Shift 3; Z-Anime: 8 Schritte) unverändert. SDXL/Illustrious/Pony: 1216 × 832 (nächstliegende SDXL-Formatgröße); SD 1.5: 768 × 512; FLUX.1/2: 1536 × 1024. Die Referenzwerte sind modellbezogen und werden in den Regressionstests unabhängig von der Auflösungsliste geprüft.

FLUX.1 Schnell: Die freigegebene FP8-E4M3FN-Variante ersetzt Q4_K_M vollständig im aktiven Bildgenerierungsworkflow. Die getrennten Dateien bewahren den bisherigen FP8-T5, CLIP-L und den mit Z-Image geteilten VAE. Ursprungslizenz Apache 2.0 (in Kijais Modellkarte ausdrücklich für Schnell bestätigt). Keine Legacy-Modellzuordnung für die frühere GGUF-Variante. PNGs mit dieser Modellangabe können nicht als kompatible FLUX.1-Grundbilder weiterverarbeitet werden; die allgemeine Übernahme vorhandener Prompts und Seeds bleibt verfügbar. Die alten lokalen GGUF-Gewichte werden nicht gelöscht. Ein GPU-Lauf auf Christophs RTX 3060 ist noch nicht verifiziert.

FLUX.3 verwendet die vom offiziellen Comfy-Template vorgesehene W4A8-Variante des Prompt-Upsamplers. Der nicht gegatete Mirror entspricht den FLUX.3-Gewichten aus RestoRenate. Anima und Qwen teilen dieselbe Qwen-Image-VAE.

Der Systemtext des modellinternen FLUX.3-Prompt-Erweiterers stammt unverändert aus der verlinkten ComfyUI-Vorlage. Der vom Nutzer eingegebene Ausgangsprompt wird in den nativen Comfy-Knoten beibehalten, nicht durch erfundene Metadaten ergänzt.

Lizenz: Qwen Apache 2.0; FLUX.3 FLUX Kommunity License v1.0; Anima CircleStone Non-Commercial License 1.2. Verbindlich sind die Lizenztexte der verlinkten Modellseiten. Die verifizierten Beispielprompts stehen in `assets/examples.json` (drei pro Modell).

## Chroma1-HD FP8

Quelle: [lodestones/Chroma1-HD](https://huggingface.co/lodestones/Chroma1-HD), [native ComfyUI-Vorlage](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_chroma_text_to_image.json) (Blob `2f33287b575671f05dbdae26aec39099814d164e`), [Comfy-Org FP8 Mixed](https://huggingface.co/Comfy-Org/Chroma1-HD). Lizenz Apache 2.0. Kein GGUF, keine Flash-Variante. 26 Schritte, CFG 3,5, Euler/beta, Shift 1, Denoise 1; T5TokenizerOptions 0/0. Positive und negative Prompts wirken. Der kurze negative Standardtext stammt aus dem Diffusers-Beispiel des Autors. Base und Upscale, keine zusätzliche Hires-Verfeinerung.

FP8 Mixed 9.193.379.316 Byte, separater offizieller FP8-Scaled-T5-XXL 5.157.348.688 Byte, identischer FLUX-VAE (SHA-256 geprüft; kein weiterer Download bei vorhandener Datei). FLUX.1 Schnell behält den bisherigen T5-Encoder. Die Comfy-Org-Vorlage startet bei 1024×1024; der [Autorenworkflow](https://huggingface.co/lodestones/Chroma1-HD/blob/main/ComfyUI_Chroma1-HD_T2I-workflow.json) enthält 1152×1152. Für Dreamhild: 1248×832 (exaktes 3:2, nahe 1 MP), Hochformat, die beiden dokumentierten Quadratgrößen und konservative 16-ausgerichtete 4:3/16:9-Paare um 1 MP. Keine vom Hersteller veröffentlichte vollständige Auflösungsliste. Volle GPU-Generierung auf der RTX 3060 noch nicht geprüft.

Die drei Beispiele sind unveränderte positive und negative Texte aus der Modellkarte, der nativen ComfyUI-Vorlage und den eingebetteten Comfy-Metadaten des [offiziellen Beispielbilds](https://comfyanonymous.github.io/ComfyUI_examples/chroma/chroma_example.png). Die Beispiele sind reine Texte; es werden keine Bilder mitgeliefert.

## Auflösungsreihenfolge

Die modellspezifischen Größen der bestehenden 23 Checkpoints bleiben unverändert. Das Menü beginnt mit der jeweils festgelegten 3:2-Größe und dem Hochformat; weitere unterstützte 3:2-Größen, Quadrate und andere Quer-/Hochformat-Paare folgen gruppiert. [Stability AI dokumentiert die neun SDXL-Größen](https://stability.ai/sdxl-aws-documentation); Qwen-Image-2512 übernimmt exakt die sieben Modellkartenformate. SD 1.5, FLUX.1/2 und Z-Image verwenden die modellabhängig vereinbarte Auswahl technisch unterstützter Größen, nicht eine universelle Bucket-Liste. FLUX.3 und Anima verwenden die 16-ausgerichteten ein-Megapixel-Größen des nativen ResolutionSelector.

## SD 1.5 LCM · Teststand 0.5.71

Der isolierte [Vergleichslauf](https://github.com/muelli1975/Dreamhild/actions/runs/49728411184) prüfte an den vier SD-1.5-Checkpoints Basis und Latent-Hires mit vier LCM-Schritten sowie Denoise 0,55 und 0,65. Die neue Testversion ergänzt drei optionale Verfahren: LCM · Base, LCM · Hires Fix · Latent und LCM · Hires Fix · Upscaler.

Alle vier Checkpoints verwenden dieselbe [LCM-LoRA SDv1.5](https://huggingface.co/latent-consistency/lcm-lora-sdv1-5) (Modellkarte: Open RAIL++). Gemäß den [ComfyUI-LCM-Beispielen](https://comfyanonymous.github.io/ComfyUI_examples/lcm/) wird die LoRA ausschließlich auf das Modell angewendet (Stärke 1), ergänzt durch ModelSamplingDiscrete LCM (zsnr aus), LCM-Sampler, SGM Uniform und CFG 1. Der Negativprompt hat bei CFG 1 keine Wirkung. Grundbild: sechs Schritte; Hires bei 2×: vier zusätzliche Schritte, Denoise 0,55 (Latent) beziehungsweise 0,35 (Upscaler). Grundgrößen, klassische Verfahren und Modellvorgaben bleiben unverändert.

Die konkreten 6/4-Schritte-Einstellungen und Hires-Denoise-Werte sind Testwerte, keine behauptete Herstellerempfehlung oder nachgewiesene optimale Einstellung. Hyper-SD15 8-Step CFG bleibt ein möglicher Vergleichskandidat, falls Negativprompt und Modellcharakter wichtiger sind.
