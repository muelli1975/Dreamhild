# Dreamhild 1.0 · Plattformen

| Zielplattform | Start | Bildgenerierung | Prompt-Assistenz |
| --- | --- | --- | --- |
| Windows x64 | Dreamhild.exe | NVIDIA, CPU, AMD ROCm experimentell | CPU, NVIDIA CUDA |
| Ubuntu 24.04 x86-64 | Start.sh | CPU | CPU |
| macOS 15+ auf Apple Silicon | Dreamhild.app | Apple Metal (MPS), CPU | CPU |

Das gesamte Paket in einen beschreibbaren Ordner entpacken. Auf macOS liegen die App und ihre Laufzeit zusammen im Ordner Dreamhild. Die Mac-App ist ad hoc signiert. Für einen Umzug den ganzen Ordner verschieben. Ein Gerätewechsel wird beim Neustart wirksam.

Auf macOS und Ubuntu verwendet Dreamhild eine mitgelieferte Python-Laufzeit. Beim ersten Bildauftrag oder Vorabladen installiert es die zur Geräteauswahl passende PyTorch- und ComfyUI-Umgebung. Modelle werden anhand der hinterlegten SHA-256-Prüfsumme geprüft. Nach abgeschlossener Einrichtung arbeitet die Anwendung lokal. Die Prompt-Assistenz verwendet einen mitgelieferten nativen llama.cpp-Server und lädt das ausgewählte Sprachmodell bei Bedarf.

Bei Apple Metal läuft das Sampling auf der GPU. VAE-Kodierung und -Dekodierung laufen auf der CPU, damit auch große SDXL-Bilder verarbeitet werden können.

Der native Bildkatalog umfasst die klassischen Checkpoints der Familien SD 1.5, SDXL, Illustrious und Pony. Für Z-Image, FLUX, Qwen-Image, Anima und die vier Verfahren zur Detailrekonstruktion steht die native Freigabe aus. Die Bildmodell-Auswahl, der Vorabdownload und das Öffnen vorhandener PNG-Serien berücksichtigen diese Grenzen. Alle 21 klassischen Upscaler-Gewichte sind im Paket enthalten. Lanczos benötigt keine Modelldatei.

[Plattformvorlage RestoRenate 1.6](https://github.com/muelli1975/RestoRenate/tree/v1.6)
