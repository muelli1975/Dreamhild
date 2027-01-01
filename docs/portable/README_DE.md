# Dreamhild 1.3

[English](README_EN.md)

Bilder lokal aus Text erzeugen, Varianten berechnen und mehrere Aufträge nacheinander bearbeiten.

## Voraussetzungen und Start

**Ubuntu 24.04 x86-64** · Das TAR.GZ vollständig in einen beschreibbaren Ordner entpacken und im grafischen Desktop `./Start.sh` starten. Die Bildgenerierung verwendet die CPU.

**macOS 15+ auf Apple Silicon** · Das ZIP vollständig entpacken und `Dreamhild.app` im entpackten Ordner öffnen. Die Bildgenerierung verwendet standardmäßig Apple Metal.

**Windows x64** · Das ZIP vollständig in einen kurzen, beschreibbaren Ordner entpacken, etwa `D:\Dreamhild`. Dort `Dreamhild.exe` starten und einen Ausgabeordner wählen. Die Sprache lässt sich oben rechts wechseln.

Unter Windows stehen im Menü **Berechnung** NVIDIA, CPU und AMD (ROCm, experimentell) zur Wahl. Ein Gerätewechsel wird beim nächsten Programmstart wirksam. CPU und GPU merken sich Verfahren und Ausgabegröße getrennt.

**Modelle vorab laden …** zeigt den verbleibenden Downloadumfang. Das Fenster lässt sich während der Übertragung ausblenden. Sobald die Laufzeit und das gewählte Bildmodell bereitstehen, ist die Berechnung auch offline möglich. Die verwalteten Modelle liegen im Unterordner `models`.

## Erste Schritte

1. Ein Bildmodell und ein Seitenverhältnis wählen. **Prompt → Beispiele** bietet drei Vorlagen pro Modell. Eine Auswahl übernimmt die Prompttexte. Seed und Bildgröße bleiben erhalten. FLUX, Z-Image, Qwen-Image und Anima Turbo verwenden ausschließlich den positiven Prompt. Real Dream Anima V5 unterstützt auch einen Negativprompt.
2. **Base** erzeugt das Grundbild. Ein leeres Seed-Feld ergibt einen zufälligen Seed. Über **Start** beginnt eine neue Bildreihe.
3. Für eine Bearbeitung das Grundbild wählen, das Verfahren und die Zielgröße einstellen und **Variante berechnen** anklicken. Die Trennlinie mit der Maus ziehen, um Grundbild und Variante zu vergleichen. Ein Klick ins Bild versetzt die Trennlinie, ein Doppelklick auf den Griff zentriert sie. Mit dem Mausrad zoomen und mit einem Doppelklick ins Bild die Ansicht einpassen. **Z** für eine vorübergehende 100-%-Ansicht gedrückt halten. Ab zwei Varianten lässt sich oben links das linke Vergleichsbild wählen. Die Ergebnisauswahl unter dem Bild bestimmt die rechte Seite. Das ⓘ daneben öffnet die Informationen zur ausgewählten Datei.
4. Über **Bild öffnen …** lässt sich eine gespeicherte Bildreihe erneut öffnen. Die PNG-Dateien enthalten den ComfyUI-Workflow. Zusammengehörige Dateien im selben Ausgabeordner belassen, damit Dreamhild die Reihe wiederfindet.

Während einer Serie können über **Einstellungen aus PNG …** die Werte für den nächsten Entwurf geladen werden. **Auftrag anhängen** übernimmt ihn sofort mit den gewählten Seeds und Einstellungen. Die Statuszeile zeigt Auftrag, aktuelles Bild und die Gesamtzahl fertiger Bilder. **Warteschlange …** zeigt die Aufträge in Bearbeitungsreihenfolge. Wartende Aufträge lassen sich gemeinsam auswählen und mit **Entf** entfernen. **Nach Bild pausieren** hält die gesamte Warteschlange nach dem laufenden Bild an. Nach einem Fehler versucht **Fortsetzen** das betroffene Bild mit demselben Seed erneut. **Alles abbrechen** beendet die Warteschlange. Fertige Dateien bleiben erhalten.

Einzelbilder (PNG, JPEG, WebP, TIFF oder BMP) werden mit **Skalieren** geöffnet. Hires und „Skalieren“ bieten 2×, 4×, 1080, 1440, 2160 oder 4320 px Höhe sowie eine frei wählbare lange oder kurze Seite. 2160 px Höhe ist die Vorgabe. Bei Hires beziehen sich die Faktoren auf das Grundbild, bei „Skalieren“ auf das Ausgangsbild. Kleinere Ziele verwenden Lanczos, größere den gewählten Upscaler. Bei gleicher Größe wird direkt gespeichert.

**Kopie exportieren …** speichert das ausgewählte Ergebnis in voller Auflösung. PNG kopiert die Originaldatei einschließlich des ComfyUI-Workflows. JPEG, TIFF, AVIF und WebP exportieren eine separate Datei ohne Generierungsdaten.

**Gesichter und Hände verfeinern** und **Füße verfeinern** sind auf Windows für SD 1.5, SDXL, Illustrious und Pony getrennt wählbar. Das ursprüngliche Bildmodell bearbeitet erkannte Gesichter mit Denoise 0,35, Hände mit 0,50 und Füße mit 0,40. Jeder bearbeitete Ausschnitt wird mit 20 Schritten verfeinert. SAM ViT-B grenzt die Gesichtsmaske ein. Hände und Füße verwenden eine rechteckige Maske mit weichem Rand. Die erste Verwendung lädt die benötigten Detektoren und Erweiterungen. Der Fußdetektor (137 MB) wird nur für die Fußkorrektur benötigt.

Das Grundbild bleibt als Vergleich erhalten. Bei **Base** entsteht mit einer oder beiden Korrekturen eine verfeinerte Variante in derselben Größe. Bei **Skalieren** erfolgt die Korrektur vor dem Skalieren, bei **Hires Fix · Signature** am 2×-Zwischenbild vor dem Kacheldurchgang. Die anderen Hires-Verfahren korrigieren nach dem letzten Hires-Samplerschritt. Alle gewählten Korrekturen werden in der fertigen Variante gespeichert.

**Hires Fix · Signature** verwendet beim abschließenden Siax-Durchgang in allen vier SD-1.5-Profilen 512 × 512 Pixel große Kacheln im Schachbrettmuster. Pro Kachel werden 20 Schritte mit Denoise 0,20 berechnet.

Für SD 1.5, SDXL, Illustrious und Pony steht **Ultimate SD Upscale** zur Verfügung. Das Verfahren vergrößert das Grundbild mit dem gewählten Hires-Upscaler auf die doppelte Breite und Höhe. Voreingestellt ist 4× UltraSharp. Das gewählte Bildmodell verfeinert die Kacheln mit Denoise 0,25. SD 1.5 verwendet 512-Pixel-Kacheln, alle anderen Modelle 1024-Pixel-Kacheln. Die Kacheln werden im Schachbrettmuster mit 32 Pixeln Kontext und 8 Pixeln Maskenweichzeichnung bearbeitet. Die zusätzliche Nahtkorrektur ist ausgeschaltet. Bei der Arbeitsgröße wird direkt gespeichert. Für eine größere Ausgabe lässt sich der Ausgabe-Upscaler wählen, kleinere Ausgaben werden mit Lanczos skaliert.

**Hires Fix · Upscaler** verfeinert nach der Hochskalierung mit dem gewählten Bildmodell: bei SDXL, Illustrious und Pony auf 2160 px Höhe, bei SD 1.5 auf der doppelten Grundgröße. Für größere Ausgabeziele ist der Ausgabe-Upscaler wählbar. Kleinere Ausgaben werden mit Lanczos verkleinert. **Hires Fix · Latent** verfeinert im Latentraum.

Für SD 1.5 stehen zusätzlich **LCM · Base**, **LCM · Hires Fix · Upscaler** und **LCM · Hires Fix · Latent** zur Verfügung. LCM benötigt eine gemeinsame, automatisch abrufbare LoRA. Die Grundgenerierung nutzt sechs Schritte, die Hires-Verfeinerung in beiden Verfahren vier. Bei LCM ist der Reiter „Negativ“ ausgeblendet. Beim Wechsel zu einem Verfahren mit Negativprompt steht der eingegebene Text wieder zur Verfügung.

## Bedienung

### Prompts, Presets und Farblooks

Im Menü „Presets“ setzt „Alle Einstellungen zurücksetzen …“ die Programmeinstellungen und die Auswahl für sämtliche Modelle und Berechnungsgeräte zurück. Nach der Bestätigung öffnet sich das Programmfenster mit den Startvorgaben. Eigene Presets, gespeicherte Prompts, Bilder und installierte Modelle bleiben erhalten.

„Einstellungen aus PNG …“ neben „Bild öffnen …“ liest auch Forge-/AUTOMATIC1111-PNGs. Alle übernehmbaren Felder sind vorausgewählt, etwa Prompt, Negativprompt, Seed, erkanntes Modell und passende Grundgröße. Einzelne Felder lassen sich vor dem Übernehmen abwählen. Sampler- und Kachelparameter stehen dort zur Ansicht. Bei einem reinen ComfyUI-Upscale kann der Dialog Upscaler und unterstützte Zielhöhe übernehmen. Die ursprünglichen Generierungsdaten können in der genannten Eingabedatei stehen.

**Prompt → Textbausteine** ergänzt Text an der Einfügemarke. Die Bausteine aller Modellfamilien sind bei jedem Modell zugänglich. **Allgemein → Bildmedium** fügt die gewählte Beschreibung stets am Anfang des positiven Prompts ein. **Fooocus-Stile …** setzt den vorhandenen Bildprompt in die gewählte Stilvorlage ein. Die optionale **Prompt-Assistenz** erstellt lokal Entwürfe. **Prompt → Prompt übersetzen** übersetzt den positiven Prompt ins Englische, ohne die kreative Überarbeitung anzuwenden. Ausgewählte Entwürfe lassen sich in die Promptfelder übernehmen oder als Serie generieren.

Promptvorlagen speichern die Texte, Presets zusätzlich die Generierungseinstellungen. Die mitgelieferten Vorlagen sind fest integriert. Zum Übertragen eigener Promptvorlagen oder Presets die betreffende JSON-Datei nach `prompts` beziehungsweise `presets` kopieren und Dreamhild neu starten.

Unter der Vorschau einen Farblook und seine Stärke wählen. **Variante mit LUT speichern** legt das Ergebnis als zusätzliche Datei ab. **F1** zeigt die Tastenkürzel für Vorschau, Bildreihen und LUTs.

Mit „Auftrag anhängen“ die aktuellen Einstellungen für die nächste Serie festhalten. „Warteschlange …“ zeigt die Reihenfolge und den Fortschritt. Änderungen an der nächsten Eingabe wirken sich auf bereits angehängte Serien nicht aus.

## Eingabe und Ausgabe

PNG-Dateien einer Bildreihe beisammenlassen. Zum Übernehmen von Einstellungen die PNG mit dem ursprünglichen Workflow auswählen.

## Modelle und Downloads

Vor dem ersten Offline-Einsatz die benötigten Modelle und Laufzeiten vollständig laden. Das Preset StereoFine verwendet CyberIllustrious Semi-Realistic 1.1.

## Einstellungen und Datenablage

Die persönlichen Einstellungen stehen in `settings.json`. Eigene Vorlagen liegen in `prompts/` und `presets/`. Die aktive Unterhaltung einschließlich Entwürfen und Eingabe liegt in `chat/session.json`. Zur Übernahme die frühere `chat.json` bei geschlossenem Programm dorthin kopieren. „Neuer Chat“ und das Zurücksetzen der Einstellungen verwerfen die Unterhaltung. Ältere eigene Presets mit Modellnamen anstelle von Modellschlüsseln bei Bedarf neu speichern.

## Tastenkürzel

Mit Tab und Umschalt+Tab zwischen den Bedienelementen wechseln. Die Leertaste schaltet das fokussierte Kontrollkästchen um. F1 öffnet die Bedienhilfe.

## Fehlerbehebung

Bei fehlender Ausgabe zuerst den Zielpfad und den freien Speicherplatz prüfen. Bei abgebrochenen Downloads die Modellprüfung erneut aufrufen. Laufende Aufträge und unvollständige Übertragungen erhalten.

## Lizenzen und Quellen

Für den eigenen Programmcode und die eigene Dokumentation gilt die [MIT-Lizenz](LICENSE.txt). Für Komponenten und Modelle Dritter gelten deren jeweilige Bedingungen.

Dreamhilds eigener Quellcode steht unter MIT (Datei `LICENSE.txt`); für Drittanbieter-Ressourcen gelten deren eigene Lizenzen. Die Übersicht steht in `_internal/notices/INDEX.md`, die Checkpoint- und Zusatzmodelllizenzen in `_internal/docs/model-licenses.md`. Die Downloadadressen und Prüfsummen stehen im Paket unter `_internal/assets/downloads.json`, die Quellen der Beispielprompts unter `_internal/assets/examples.json`. Angaben zu den Upscaler-Lizenzen finden sich unter `_internal/docs/upscaler-licenses.md`, LUT-Quellen unter `_internal/assets/luts/CREDITS.md` und weitere Lizenztexte unter `_internal/notices`. Für DMD2 gelten die [Bedingungen des Modellanbieters](https://github.com/tianweiy/DMD2/blob/main/LICENSE.md).

[Projektseite](https://github.com/muelli1975/Dreamhild)
