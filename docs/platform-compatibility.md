# Dreamhild 1.2 · Plattformen

| Zielplattform | Start | Bildgenerierung | Prompt-Assistenz |
| --- | --- | --- | --- |
| Windows x64 | Dreamhild.exe | NVIDIA, CPU, AMD ROCm experimentell | CPU, NVIDIA CUDA |
| Ubuntu 24.04 x86-64 | Start.sh | CPU | CPU |
| macOS 15+ auf Apple Silicon | Dreamhild.app | Apple Metal (MPS), CPU | CPU |

Das gesamte Paket in einen beschreibbaren Ordner entpacken. Auf macOS liegen die App und ihre Laufzeit zusammen im Ordner Dreamhild. Die Mac-App ist ad hoc signiert. Für einen Umzug den ganzen Ordner verschieben. Ein Gerätewechsel wird beim Neustart wirksam.

Auf macOS und Ubuntu verwendet Dreamhild eine mitgelieferte Python-Laufzeit. Beim ersten Bildauftrag oder Vorabladen installiert es die zur Geräteauswahl passende PyTorch- und ComfyUI-Umgebung. Modelle werden anhand der hinterlegten SHA-256-Prüfsumme geprüft. Nach abgeschlossener Einrichtung arbeitet die Anwendung lokal. Die Prompt-Assistenz verwendet einen mitgelieferten nativen llama.cpp-Server und lädt das ausgewählte Sprachmodell bei Bedarf.

Bei klassischen Checkpoints mit Apple Metal läuft das Sampling auf der GPU. VAE-Kodierung und -Dekodierung laufen auf der CPU, damit auch große SDXL-Bilder verarbeitet werden können.

Der native Bildkatalog umfasst die klassischen Checkpoints der Familien SD 1.5, SDXL, Illustrious und Pony sowie SANA 1.5 und SANA-Sprint mit Base und Skalieren. Für Z-Image, FLUX, Qwen-Image, Anima und die vier Verfahren zur Detailrekonstruktion steht die native Freigabe aus. Die Bildmodell-Auswahl, der Vorabdownload und das Öffnen vorhandener PNG-Serien berücksichtigen diese Grenzen. Alle 21 klassischen Upscaler-Gewichte sind im Paket enthalten. Lanczos benötigt keine Modelldatei.

## Frühere native Paketprüfung der klassischen Modelle

Die Prüfungen liefen mit entpackten Archiven auf Ubuntu 24.04 x86-64 und auf einem virtualisierten Apple M1 mit macOS 15 und 7 GiB Arbeitsspeicher. Alle 17 klassischen Checkpoints erzeugten auf Ubuntu mit CPU und auf macOS mit Metal und CPU ein PNG. Für die Katalogprüfung wurden kompakte Testbilder verwendet, auf dem Mac zum Teil mit drei Sampling-Schritten. Geprüft wurden außerdem die klassischen Upscaler, die ComfyUI-Metadaten sowie die Übersetzung im Promptfeld mit Qwen und Gemma bei geschlossenem Assistenzfenster.

[Modell- und Upscalerprüfungen](https://github.com/muelli1975/Dreamhild/actions/runs/49969618890) · [Ubuntu-SDXL-Wiederholung](https://github.com/muelli1975/Dreamhild/actions/runs/49975234218) · [Ergänzende Mac-Modelltests](https://github.com/muelli1975/Dreamhild/actions/runs/49986175070) · [Übersetzung und verschobene Laufzeit](https://github.com/muelli1975/Dreamhild/actions/runs/49980398514)

Das Standardpreset mit Juggernaut XL erzeugte über die Schaltfläche Start auf Ubuntu und mit dem korrigierten macOS-Paket ein PNG mit 1216 × 832 Pixeln. Auf dem Mac wurde der VAE-Schritt auf die CPU verlegt, nachdem Metal bei der Dekodierung dieser Bildgröße abbrach. DreamShaper 8 bei 768 × 512 Pixeln sowie die LCM-Verfeinerung im Latent- und Pixelraum wurden auf beiden Plattformen geprüft.

[Ubuntu-Standardpreset](https://github.com/muelli1975/Dreamhild/actions/runs/49982517500/job/154066722877) · [Korrigiertes macOS-Archiv und Regressionstest](https://github.com/muelli1975/Dreamhild/actions/runs/49990473153)

[Plattformvorlage RestoRenate 1.6](https://github.com/muelli1975/RestoRenate/tree/v1.6)
