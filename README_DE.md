# Dreamhild

[Download und SHA-256](https://github.com/muelli1975/Dreamhild/releases/latest) · [English](README.md) · [Bedienungsanleitung](docs/portable/README_DE.md)

Dreamhild ist ein portables Programm zur lokalen Bildgenerierung mit ComfyUI. Aus einem Prompt erzeugt ein Bildmodell zunächst ein Grundbild. Dieses lässt sich verfeinern, vergrößern und direkt mit seinen Varianten vergleichen. Farblooks lassen sich als zusätzliche Variante speichern. Eine optionale lokale Prompt-Assistenz hilft beim Formulieren von Bildideen.

Version 1.1 unterstützt Windows x64, macOS ab 15 auf Apple Silicon und Ubuntu 24.04 x86-64. Der Modellumfang hängt von der Plattform ab. [Plattformübersicht](docs/platform-compatibility.md)

## Schnellstart

1. Das gesamte Paket in einen beschreibbaren Ordner entpacken. Unter Windows `Dreamhild.exe`, auf dem Mac `Dreamhild.app` und unter Ubuntu `./Start.sh` starten.
2. Bildmodell und Ausgabeordner wählen. Über **Modelle vorab laden …** lassen sich Laufzeit und Modelldateien vor der ersten Berechnung herunterladen.
3. Einen Prompt eingeben oder unter **Prompt → Beispiele** auswählen und auf **Start** klicken. **F1** öffnet die Bedienhilfe mit den Tastenkürzeln.

Die Oberfläche ist auf Deutsch und Englisch verfügbar. Unter Windows stehen 24 Bildmodelle in acht Familien zur Wahl. macOS und Ubuntu bieten 17 Modelle aus SD 1.5, SDXL, Illustrious und Pony. Alle drei Pakete enthalten 21 klassische Upscaler. Die Voreinstellung für die Bildberechnung ist NVIDIA unter Windows, Apple Metal auf dem Mac und CPU unter Ubuntu. Windows und macOS bieten zusätzlich einen CPU-Modus, Windows auch einen experimentellen AMD-Modus (ROCm). Nach dem Laden der benötigten Dateien funktioniert die Bildgenerierung offline.

Dreamhilds eigener Quellcode steht unter der [MIT-Lizenz](LICENSE). Für Ressourcen von Drittanbietern gelten weiterhin deren jeweilige Lizenzen.

[Modelllizenzen](docs/model-licenses.md) · [Modellquellen](assets/downloads.json) · [Upscaler-Lizenzen](docs/upscaler-licenses.md) · [LUT-Quellen](assets/luts/CREDITS.md) · [Lizenztexte der Drittanbieter](notices/INDEX.md)
