# Native Plattformen — Entwicklungsstand, keine Freigabe

Ziel: dieselben Plattformen wie RestoRenate 1.6. Windows bleibt unverändert.
Die Unix-Implementierung ist ein isolierter Testzweig, **kein 1.0-Release**.

| Ziel | Standard | Weitere Berechnungsart | Laufzeit |
|---|---|---|---|
| Windows x64 | NVIDIA | AMD (experimentell), CPU | bisheriges Windows-Paket |
| Ubuntu 24.04 x86-64 | CPU | CUDA und ROCm (experimentell) | getrennte native Python/PyTorch-Umgebungen |
| macOS 15+ Apple Silicon | Apple Metal (MPS) | CPU | native arm64-Python/PyTorch-Umgebungen |

CPU als Linux-Standard folgt RestoRenate: hardware- und treiberunabhängiger
Ausgangspunkt, kein Verzicht auf GPU-Beschleunigung. Die gewählte Berechnungsart
bleibt gespeichert und wird beim Neustart aktiv. Ein fehlgeschlagener
GPU-Tensortest bricht die Einrichtung ab; keine heimliche CPU-Ausweichberechnung.
CUDA und ROCm verwenden unterschiedliche PyTorch-Wheels. Für HIP ist
`torch.cuda` die PyTorch-Geräteschnittstelle, zusätzlich wird `torch.version.hip`
geprüft. Apple Metal nutzt MPS. Die Linux-Python-/Torch-Basis und ComfyUI-Revision
entsprechen RestoRenate 1.6; der Unix-Pfad verwendet keine Windows-Archive.
Die Laufzeitinstallation benötigt zusätzliche Downloads mit nicht vorher
exakt bestimmbarer Gesamtgröße.

## Vorläufige Modellmatrix (Architektur- und Abhängigkeitsprüfung)

**K** = Kandidat für den nativen Test; keine Aussage über erfolgreiches Rendering.
**P** = Präzision, Kernel, Nodes oder Quantisierung noch praktisch prüfen; deshalb
im ersten Unix-Integrationsstand zunächst nicht in Modellwahl und Downloadmenü.
**–** = nicht für den Backendpfad vorgesehen. Windows bleibt auf dem bisherigen Stand.

| Modell/Familie (alle 23 Modelle) | Linux CPU | Linux CUDA | Linux ROCm | macOS MPS | macOS CPU | Prüfbedarf |
|---|---|---|---|---|---|---|
| SD 1.5: DreamShaper 8, Photon V1, ReV Animated V2 Rebirth, CyberRealistic Final | K | K | K | K | K | klassische Checkpoints, LCM-LoRA, Latent-/Pixel-Hires, Ultimate |
| SDXL: RealVisXL, Juggernaut XL, AlbedoBase XL, Art Universe, NightVision XL, CyberRealistic XL, DreamShaper XL | K | K | K | K | K | Speicherbedarf, VAE, Hires und DMD2 |
| Illustrious: CyberIllustrious Semi-Realistic, CyberIllustrious, PerfectDeliberate | K | K | K | K | K | SDXL-Architektur; realer Bildtest je Checkpoint |
| Pony: CyberRealistic Pony, CyberRealistic Pony Semi-Realistic | K | K | K | K | K | SDXL-Architektur; realer Bildtest je Checkpoint |
| Z-Image Turbo FP8 | P | P | P | P | P | FP8-Skalierung, Cast-/Kernelpfade des Qwen-Encoders |
| Z-Anime FP8 | P | P | P | P | P | gleicher Architekturpfad, separater Checkpoint |
| FLUX.1 Schnell GGUF Q4_K_M | P | P | P | P | P | GGUF-Custom-Node und Textencoder, Plattform-Wheel |
| FLUX.2 Klein FP8 | P | P | P | P | P | FP8 und Textencoder |
| FLUX.3 Image Klein INT8 | P | P | P | P | P | INT8/convrot sowie W4A8-Prompt-Upsampler |
| Qwen-Image-2512 Lightning FP8 | P | P | P | P | P | FP8, LoRA und hoher RAM/VRAM-Bedarf |
| Anima Turbo 1.2 BF16 | P | P | P | P | P | BF16, AuraFlow/CLIP, VAE, gerätespezifische Operationen |

SDXL-basierte Checkpoints zählen als klassische Kandidaten, nicht als
bestätigte Geräteunterstützung. Auch CPU benötigt genügend RAM und ist bei
großen Modellen langsam. 12 GB VRAM des Windows-Test-PCs sind keine
allgemeingültige Systemanforderung für alle Plattformen.

| Upscaler | CPU | CUDA | ROCm | MPS | Prüfbedarf |
|---|---|---|---|---|---|
| Klassische Spandrel-Modelle inkl. UltraSharp, Nomos, ESRGAN, SwinIR, Lanczos | K | K | K | K | tatsächliche Inferenz und Kachelung |
| VOSR 2.0 | P | P | P | P | eigener VOSR-Node, Dtypes und Modelloperationen |
| SeedVR2 3B/7B INT8 | P | P | P | P | quantisierte Gewichte und Nodes |
| Kandinsky ImageSR 2.0 Q8 | – | P | – | – | CUDA-BF16-Modulation; eigene Abhängigkeiten |

Die lokale Prompt-Assistenz verwendet dieselben Modell-GGUF-Dateien und die
gleiche llama.cpp-Version wie Windows, aber einen nativen Server. In der
ersten Unix-Vorschau ist nur CPU-Textinferenz vorgesehen. Metal und CUDA
für die Sprachmodelle sind separate Freigabeprüfungen, nicht der
Bildgenerierungs-Backend-Test.

## Prüfplan vor Freigabe

- Native Paketierung für Ubuntu und Apple Silicon, Start aus einem Pfad mit
  Leerzeichen und nach Verschieben der eingerichteten Umgebung.
- Echter Torch-Gerätetest, Import der Comfy-Knoten, ggf. aussagekräftige
  Fehlermeldung im Setup-Log. Kein CPU-Fallback bei GPU-Auswahl.
- Reale Testbilder: SD 1.5 LCM Base (6 Schritte), Latent und Upscaler
  (jeweils 4 Schritte), UltraSharp, PNG-Workflow-Metadaten. Anschließend
  alle 23 Checkpoints, alle angebotenen Hires-Verfahren, alle Upscaler
  einzeln auf tatsächlich vorhandenen Geräten.
- Prompt-Assistenz: native Serverversion, Qwen/Gemma echte Anfragen,
  Abbruch, Speicherfreigabe und erneuter Start. Mac-GPU-Sprachmodell
  sowie Linux-CUDA/ROCm separat prüfen.
- Native GUI, Presets, Downloads/Abbruch, Modellkatalog und
  Wiederaufnahme. Nicht getestete Kombinationen bleiben in der
  Entwicklungsplanung. Kein automatischer 1.0-Release.

Referenz: [RestoRenate 1.6](https://github.com/muelli1975/RestoRenate/tree/v1.6),
[ComfyUI](https://github.com/Comfy-Org/ComfyUI),
[PyTorch MPS](https://docs.pytorch.org/docs/main/notes/mps.html).
