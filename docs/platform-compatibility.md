# Plattformen · Entwicklungsstand vor 1.0

Dreamhild 1.0 wird zunächst für Windows x64 veröffentlicht. macOS 15+ (Apple Silicon) und Ubuntu 24.04 x86-64 folgen separat nach der nativen Plattformprüfung. Eine vorhandene Paketstruktur oder ein erfolgreich ausgeführtes Startprogramm ist noch kein Nachweis funktionierender Bildgenerierung auf einer Plattform.

| Plattform | Aktueller Stand |
| --- | --- |
| Windows x64 | Portable ZIP mit Dreamhild.exe. NVIDIA wird praktisch getestet; automatisierte CPU-Inferenz und Windows-Oberflächentests laufen in CI. AMD (ROCm) bleibt experimentell, solange kein vollständiger Test auf einer Radeon vorliegt. |
| macOS 15+ · Apple Silicon | Paketentwurf, noch keine integrierte native Modell-Laufzeit. Apple Metal (MPS) ist das vorgesehene Standardgerät. |
| Ubuntu 24.04 x86-64 | Paketentwurf, noch keine integrierte native Modell-Laufzeit. CPU ist das vorgesehene Standardgerät. |

## Vor Veröffentlichung der jeweiligen Plattform zu verifizieren

- Native Laufzeitinstallation, portable Pfade und Auswahl der tatsächlich verfügbaren Geräte anhand der RestoRenate-1.6-Implementierung.
- Native ComfyUI- und llama.cpp-Prozesse auf macOS und Ubuntu; keine Wiederverwendung des Windows-EXE-Pfads.
- Modell- und Workflow-Auswahl anhand nachgewiesener Unterstützung je Plattform und Rechengerät. Kein Rückschluss von einer erfolgreichen Installation auf die Unterstützung aller Bildmodelle.
- Je Plattform: frische Einrichtung, Oberfläche auf Deutsch und Englisch, Abbruch, PNG-Metadaten, Presets und Prompts, Grundbild, Hires und Upscaling sowie lokaler Prompt-Assistent. Geprüfte Einschränkungen in der Bedienungsanleitung dokumentieren.
- Veröffentlichung der verifizierten Pakete und ihrer SHA-256-Prüfsummen.

Die Windows-Referenzkataloge, Auflösungen und Workflowparameter bleiben erhalten. Die Unix-Paketentwürfe sind keine freigegebenen Downloads.
