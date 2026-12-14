# Dreamhild 0.5.35 · Rückbau der drei Testverfahren

Referenz ist [0.5.34](https://github.com/muelli1975/Dreamhild/tree/6600b46925cfcff8ebd7818adb34fef02e318f48). Die Testversion liegt auf einem eigenen Zweig. Sie installiert keine SR-Pakete in das System-Python oder in die eingebettete ComfyUI-Laufzeit. Dreamhild fügt die geprüften Pakete nur dem Suchpfad des betreffenden ComfyUI-Prozesses hinzu.

## Programm

Für einen vollständigen Rückbau vor Übernahme des Tests direkt von 0.5.34 weiterentwickeln. Falls inzwischen andere Änderungen hinzugekommen sind, nur die Teständerungen zurücknehmen. Für einen teilweisen Rückbau die betroffenen Schlüssel aus Auswahl, Downloads, Hinweisen, Workflow, Dateinamen, Übersetzungen, Tests und Dokumentation entfernen. Die Liste der optionalen Upscaler und die Pfade werden in [upscalers.py](../upscalers.py), [storage.py](../storage.py) und [downloads.json](../assets/downloads.json) geführt. Den neuen Programmordner frisch bauen. Beim bloßen Überkopieren einer älteren EXE bleiben Dateien in `_internal` zurück.

## Bereits heruntergeladene Daten

Bei geschlossenem Programm nur die im Testkatalog verzeichneten Dateien des entfernten Modells und zugehörige `.part`-Dateien berücksichtigen. Vorher mit allen verbleibenden Katalogpfaden abgleichen. Nur leere Verzeichnisse entfernen. Eigene Dateien in demselben Ordner sowie anderweitig genutzte Modelle erhalten.

| Verfahren | Eindeutig zugeordnete Dateien und Abhängigkeiten |
| --- | --- |
| `seedvr7` | Nur `models/diffusion_models/seedvr2_7b_int8_convrot.safetensors`. Das VAE gehört auch zu 3B. |
| `hypir` | Katalogdateien in `models/hypir/`, einschließlich der lokalen SD-2.1-Komponenten. HYPIR-spezifischer Paketcache in `work/sr-cfe7bd49a6def6d0`. |
| `kandinsky` | Katalogdateien in `models/kandinsky/ImageSR-2.0-Q8/`, zusätzlich das GGUF-Wheel in `models/sr-tools/`. Der entpackte Cache `work/sr-185d4b1edf31f80a` wird auch für gemischte Aufträge verwendet. Bleibt Kandinsky erhalten, diesen Cache erhalten. |

Die vier allgemeinen Wheels in `models/sr-tools/` bleiben, solange HYPIR oder Kandinsky genutzt wird. Die Cache-Namen gelten für den Stand 0.5.35 und folgen der Prüfsummenberechnung in `Store.sr_tools`. Wenn beide Verfahren entfallen, auch die SR-Adapter und deren Ladepfade aus Programm und Build entfernen. SeedVR2 benötigt diese Zusatzpakete nicht.

## Einstellungen und Ergebnisse

In `work/verified.json` nur die Prüfeinträge entfernter Dateien bereinigen. Die temporäre `work/model-paths.yaml` wird beim nächsten Backendstart erzeugt. In `settings.json` die Felder `up` und `final_up` unter `last`, `processing_by_compute` und in benannten Presets prüfen. Nur entfallene Auswahlen auf eine verfügbare Modellvorgabe zurücksetzen. Eigene Prompts und Presets bleiben erhalten. Bilder und die darin enthaltenen historischen Workflow-Metadaten unverändert lassen. Keine kompletten Modell-, Arbeits- oder Ausgabeordner löschen.

Der vollständige Rückbau des Programmstands wurde in einer separaten Arbeitskopie gegen 0.5.34 geprüft. Die Dateizuordnung wurde mit Testdateien für alle sieben Teilmengen geprüft. Dies ist eine Anleitung für die Entwicklung. Die Testversion enthält keine automatische Löschfunktion.
