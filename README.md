# Dreamhild 0.2.0

Portable Windows-Testversion zur lokalen Bildgenerierung mit ComfyUI. Sie richtet sich an Windows x64 mit NVIDIA-Grafikkarte. Das Fenster läuft direkt in Dreamhild.exe. Ein lokaler ComfyUI-Prozess berechnet die Bilder.

## Erster Start

1. Das Windows-ZIP vollständig in einen kurzen, beschreibbaren Ordner entpacken, etwa D:\Dreamhild. Dreamhild.exe starten.
2. Unter **Modelle vorab laden …** die NVIDIA-Laufzeit und mindestens ein Modell wählen. CyberRealistic Pony v18.0 CoreShift und CyberIllustrious Semi-Realistic V3.0 werden aus den Hugging-Face-Repositories des Autors geladen. Für die Laufzeit und einen Checkpoint rund 20 GB freien Platz vorhalten, für Detail-Upscaler entsprechend mehr. Fehlende Downloads lassen sich auch vor dem ersten Auftrag bestätigen.
3. Vorhandene Gewichte über **Modelle vorab laden … → Modellordner wählen …** oder über **Datei zuordnen …** einbinden. Dreamhild prüft SHA-256 und verwendet passende Gewichte am vorhandenen Speicherort.
4. Prompt eingeben und **Generieren** wählen. Ein leeres Seed-Feld erzeugt einen Zufallsseed. **Übernehmen** setzt den Seed des letzten Grundbildes. Eigene Presets lassen sich mit Modell, Prompt, Seed, Größe, Verfahren und Upscaler speichern.

**Direkt generieren / Grundgröße** speichert das Grundbild ohne Hires. Für den Vergleich die Ausgabegröße und den Upscaler wählen und **Auf Grundbild anwenden** anklicken. Jede Variante verarbeitet das gespeicherte Grundbild mit dessen Prompt, Checkpoint und Seed. Beim Verfahren **Hochskalieren und verfeinern** folgen auf das Upscaling 15 Schritte mit DPM++ 2M SDE/Karras, CFG 5 und Denoise 0,30. Das entspricht dem Verfeinerungsdurchgang aus Christophs SDXL-Test mit dem gewählten Modell. Sehr große Diffusionsdurchgänge können die verfügbare GPU-Kapazität überschreiten.

Die Auswahl **2160 px Höhe** erhält das Seitenverhältnis. Bei 1216 × 832 entstehen 3157 × 2160 Pixel. Links vom Vergleichsschieber steht das Grundbild, rechts die unter der Vorschau gewählte Variante des aktuellen Grundbildes. **100 %** zeigt Details in Ausgabepixeln. Ziehen im Bild verschiebt den Ausschnitt, Ziehen an der Linie teilt den Vergleich. Ein Doppelklick passt die Ansicht wieder ein. Die Zeiten unter der Vorschau messen den Comfy-Auftrag einschließlich im Auftrag anfallender Modellladezeit und PNG-Speicherung, ohne Download und Start des Servers. Die PNG-Dateien enthalten die tatsächlich verwendeten Parameter. **Grundbild öffnen …** (Strg+O) übernimmt Grundbilder der unterstützten Modelle mit Prompt und Seed für weitere Varianten. Alle Dateien bleiben im gewählten Ausgabeordner.

**Modelle und Quellen.** Cyberdelia dokumentiert [Pony](https://cyberdelia.nl/models/cyberrealistic-pony) und [Semi-Realistic](https://cyberdelia.nl/models/cyberillustrious-semi-realistic) mit versionsbezogenen Bedingungen. Die Upscaler sind [UltraSharp](https://huggingface.co/Kim2091/UltraSharp), [VOSR 2.0](https://huggingface.co/CSWRY/VOSR) und [SeedVR2 3B INT8](https://huggingface.co/Comfy-Org/SeedVR2). Die Modellgewichte werden beim jeweiligen Anbieter bezogen. Der VOSR-Knoten und die Detail-Upscaling-Abläufe stammen aus [RestoRenate 1.5](https://github.com/muelli1975/RestoRenate/tree/v1.5). Lizenztexte stehen in vendor/ComfyUI-VOSR2 und notices.

**Fehlerdiagnose.** Im Programmordner stehen work/setup.log, work/backend.log und bei einem Fehler work/error.log. Modelle, Laufzeit, Einstellungen und Ausgabe verbleiben lokal. Downloadordner und ausführbare Dateien müssen beschreibbar sein. Bei einem Fehler den Text aus dem Dialog oder das zugehörige Protokoll angeben.
