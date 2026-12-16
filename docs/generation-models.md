# Festlegung der Bildmodelle für Dreamhild 1.0 (Teststand)

23 Bildmodelle in acht Familien (24. Platz noch offen): SDXL 7, Illustrious 3, Pony 2, SD 1.5 4, Z-Image 2, FLUX 3, Qwen-Image 1, Anima 1. Kein zusätzlicher Download oder aktiver Workflow für die entfernten Modelle. Vorhandene private Modelldateien und PNGs werden nicht ungefragt gelöscht.

## Grundgrößen

3:2 im Querformat ist die bevorzugte Standardgröße innerhalb der modellbezogenen Auflösungsauswahl. SDXL, Illustrious und Pony behalten 1216 × 832; SD 1.5 behält 768 × 512. Z-Image Turbo und Z-Anime verwenden 1536 × 1024 und ausschließlich durch 16 teilbare Seiten (einschließlich 1920 × 1088 und 1280 × 720). Keine automatische Anpassung oder Beschneidung der Grundbilder. Die individuellen Sampler, Schritte, Scheduler, CFG-Werte und Hires-Workflows bleiben unverändert.

## Quellen und Workflows

Die Schritte sind die tatsächlichen Inferenzschritte. Alle neuen Modelle verwenden CFG 1; ein negativer Prompt wäre wirkungslos. Das Menü bietet für diese Modelle Grundbild und anschließend unabhängiges Hochskalieren an. Die exakten Dateinamen, Byte-Größen, SHA-256-Prüfsummen und festgeschriebenen Quellrevisionen befinden sich in `assets/downloads.json`.

| Modell | Modell-/Downloadquelle | ComfyUI / Sampling | Basisgröße |
|---|---|---|---|
| Qwen-Image-2512 Lightning | [Qwen](https://huggingface.co/Qwen/Qwen-Image-2512), [Comfy-Org FP8](https://huggingface.co/Comfy-Org/Qwen-Image_ComfyUI), [LightX2V 8-Step BF16](https://huggingface.co/lightx2v/Qwen-Image-2512-Lightning) | Qwen-Image-ComfyUI, [LightX2V](https://huggingface.co/lightx2v/Qwen-Image-Lightning): 8, Euler/simple, shift 3, LoRA 1 | 1584 × 1056, plus alle Qwen-Modellkartengrößen |
| FLUX.3 Image Klein INT8 | [BFL](https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy), [öffentlicher Mirror](https://huggingface.co/KoalaNation/FLUX-3-KLEIN-MODELS) | [FLUX.3 Destilliert T2I](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_flux3_klein_distilled_t2i.json): 16, Euler/simple, W4A8 Prompt-Upsampler aktiv | 1248 × 832, ca. 1 MP |
| Anima Turbo 1.2 BF16 | [CircleStone Labs](https://huggingface.co/circlestone-labs/Anima) | [Anima Base-Vorlage](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_anima_base_v1.json), Herstellerwerte Turbo 1.2: 8, Euler/simple, eingebauter shift 3 | 1248 × 832, ca. 1 MP |

FLUX.3 und Anima: Die Auflösungen folgen der Formel des [ResolutionSelector](https://github.com/Comfy-Org/ComfyUI/blob/v0.44.0/comfy_extras/nodes_resolution.py) bei einem Megapixel und Vielfachen von 16. **FLUX.3: von Christoph am 16.12.2026 freigegeben.** Die offizielle Vorlage gibt Vielfache von 8 vor, obwohl `EmptyFlux2LatentImage` bei 16-Schritten arbeitet. Die abgestimmten 16er-Auflösungen verhindern abgeschnittene Seitenlängen.

FLUX.3 verwendet die vom offiziellen Comfy-Template vorgesehene W4A8-Variante des Prompt-Upsamplers. Der nicht gegatete Mirror entspricht den FLUX.3-Gewichten aus RestoRenate. Anima und Qwen teilen dieselbe Qwen-Image-VAE.

Der Systemtext des modellinternen Prompt-Erweiterers stammt unverändert aus dem verlinkten FLUX.3-ComfyUI-Template. Der vom Nutzer eingegebene Ausgangsprompt wird in den nativen Comfy-Knoten beibehalten, nicht durch erfundene Metadaten ergänzt.

Lizenz: Qwen Apache 2.0; FLUX.3 FLUX Kommunity License v1.0; Anima CircleStone Non-Commercial License 1.2. Verbindlich sind die Lizenztexte der verlinkten Modellseiten. Die Bildbeispiele für die drei neuen Modelle bleiben bis zur Quellenauswahl durch Christoph leer.

## Offener Entwicklungspunkt: SD 1.5 Turbo und Hires

[LCM-LoRA SDv1.5](https://huggingface.co/latent-consistency/lcm-lora-sdv1-5) ist der erste Kandidat für CPU-Nutzung. Die vom Autor empfohlene Vier-Schritte-Inferenz ohne CFG entspricht in ComfyUI CFG 1. Die [LCM-Comfy-Beispiele](https://comfyanonymous.github.io/ComfyUI_examples/lcm/) empfehlen den lcm-Sampler und sgm_uniform oder simple. Erster Test: 4 Schritte, CFG 1, lcm, sgm_uniform, LoRA 1.0. [Hyper-SD15 8-Step CFG](https://huggingface.co/ByteDance/Hyper-SD) ist der Vergleichskandidat, falls der Negativprompt und der bisherige Modellcharakter wichtiger sind.

Hires-Vorschlag, noch nicht implementiert: bestehende SD-1.5-Grundgrößen unverändert, nach dem ersten Durchgang 2× LatentUpscaleBy, dieselbe LCM-LoRA, vier weitere tatsächliche Schritte auf einem geeigneten Teilschedule. Der isolierte [Vergleichslauf](https://github.com/muelli1975/Dreamhild/actions/runs/49728411184) prüft 0,55 und 0,65 ohne separaten Upscaler zwischen den beiden Durchgängen. Keine behauptete Herstellerempfehlung für diese konkreten Hires-Werte. Test mit identischen Motiven und Seeds auf den vier verbleibenden SD-1.5-Checkpoints (Basis, LCM-Basis, Standard-Latent-Hires, LCM-Hires mit 0,55 und 0,65), vergleichbare Auflösungen und reale CPU-Laufzeit. Nur nach Freigabe und Sichtkontrolle integrieren.
