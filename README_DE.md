# Dreamhild

[Download und SHA-256](https://github.com/muelli1975/Dreamhild/releases/latest) · [English](README.md) · [Bedienungsanleitung](docs/portable/README_DE.md)

Dreamhild ist ein portables Windows-Programm zur lokalen Bildgenerierung mit ComfyUI. Aus einem Prompt erzeugt ein Bildmodell zunächst ein Grundbild. Dieses lässt sich verfeinern, vergrößern und direkt mit seinen Varianten vergleichen. Farblooks lassen sich als zusätzliche Variante speichern. Eine optionale lokale Prompt-Assistenz hilft beim Formulieren von Bildideen.

Die erste Veröffentlichung ist Version 1.0 für Windows x64. macOS (Apple Silicon) und Ubuntu folgen nach separaten Plattformprüfungen.

## Schnellstart

1. Das Windows-x64-ZIP in einen beschreibbaren Ordner entpacken und `Dreamhild.exe` starten.
2. Bildmodell und Ausgabeordner wählen. Über **Modelle vorab laden …** lassen sich Laufzeit und Modelldateien vor der ersten Berechnung herunterladen.
3. Einen Prompt eingeben oder unter **Prompt → Beispiele** auswählen und auf **Start** klicken. **F1** öffnet die Bedienhilfe mit den Tastenkürzeln.

Die Oberfläche ist auf Deutsch und Englisch verfügbar. 24 Bildmodelle in acht Familien und 21 klassische Upscaler stehen zur Auswahl; große Modellgewichte und die ComfyUI-Laufzeit werden bei Bedarf heruntergeladen. Für die Berechnung ist NVIDIA voreingestellt. CPU und AMD (ROCm, experimentell) stehen ebenfalls zur Wahl. Nach dem Laden der benötigten Dateien funktioniert die Bildgenerierung offline.

Dreamhilds eigener Quellcode steht unter der [MIT-Lizenz](LICENSE). Für Ressourcen von Drittanbietern gelten weiterhin deren jeweilige Lizenzen.

[Modelllizenzen](docs/model-licenses.md) · [Modellquellen](assets/downloads.json) · [Upscaler-Lizenzen](docs/upscaler-licenses.md) · [LUT-Quellen](assets/luts/CREDITS.md) · [Lizenztexte der Drittanbieter](notices/INDEX.md)
