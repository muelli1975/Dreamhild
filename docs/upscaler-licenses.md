# Dreamhild · Lizenzen der Upscaler

Stand 16. Dezember 2026. Diese Übersicht bezieht sich auf die [in Dreamhild verwendeten Dateien](../assets/downloads.json). Wo eine ausdrückliche Angabe für die Gewichte fehlt, ist die Quelle als Projektangabe oder Verzeichniseintrag gekennzeichnet. Die Lizenzen der Bildgeneratoren, der Laufzeit und der übrigen Software sind getrennt zu prüfen. Aus einem Modellnamen allein lässt sich keine Freigabe für den Verkauf eines Bildes ableiten.

## Detailrekonstruktion

Alle vier Verfahren werden bei Bedarf heruntergeladen.

| Verfahren | Lizenz und Quelle |
| --- | --- |
| [SeedVR2 3B INT8](https://huggingface.co/ByteDance-Seed/SeedVR2-3B) und [7B INT8](https://huggingface.co/ByteDance-Seed/SeedVR2-7B) | Apache 2.0, auch für das [Comfy-Org-Paket](https://huggingface.co/Comfy-Org/SeedVR2) mit dem gemeinsamen VAE. |
| [Kandinsky ImageSR 2.0 Q8](https://huggingface.co/kandinskylab/Kandinsky-ImageSR-2.0-GGUF) | MIT für das Modell und den Code. Das [mitgelieferte VAE](https://github.com/kandinskylab/kandinsky-image-sr#license) stammt aus FLUX.1 schnell und steht unter Apache 2.0. |
| [VOSR 2.0](https://huggingface.co/CSWRY/VOSR) | Apache 2.0 für die eigenen Gewichte. Die verwendeten Komponenten [Qwen-Image](https://huggingface.co/Qwen/Qwen-Image), [Wan 2.1](https://github.com/Wan-Video/Wan2.1) und [DINOv2](https://github.com/facebookresearch/dinov2) haben eigene Apache-2.0-Hinweise. Dreamhild lädt für VOSR 2.0 kein SD 2.1 herunter. |

## Mitgelieferte Upscaler (21 unterschiedliche Gewichtsdateien)

| Lizenz | Modelle und Quellen |
| --- | --- |
| Apache 2.0 | [ClearRealityV1](https://huggingface.co/Kim2091/ClearRealityV1) nach der Angabe des Autors, [SwinIR-S 4×](https://huggingface.co/deepinv/swinir) |
| BSD 3-Clause | Real-ESRGAN Plus [2×](https://huggingface.co/nateraw/real-esrgan) und [4×](https://huggingface.co/Comfy-Org/Real-ESRGAN), [4× Plus Anime 6B](https://github.com/xinntao/Real-ESRGAN) nach Projektangabe. „Real-ESRGAN 4×“ nutzt dasselbe Gewicht wie der erste Schritt im Signature-Ablauf für Photon. Quelle: [Projekt von AI Forever](https://github.com/ai-forever/Real-ESRGAN). |
| CC BY 4.0 | [FaceUpDAT](https://huggingface.co/Phips/4xFaceUpDAT), [Nomos2 HQ MoSR](https://huggingface.co/Phips/4xNomos2_hq_mosr), [Nomos8kDAT](https://huggingface.co/Phips/4xNomos8kDAT), [NomosUni SPAN MultiJPG](https://huggingface.co/Phips/4xNomosUni_span_multijpg), [RealWebPhoto v4 DAT2](https://huggingface.co/Phips/4xRealWebPhoto_v4_dat2) |
| CC BY-SA 4.0 | [PurePhoto SPAN](https://openmodeldb.info/models/4x-PurePhoto-span) laut OpenModelDB |
| CC BY-NC-SA 4.0 | [UltraSharp](https://huggingface.co/Kim2091/UltraSharp), [UltraSharp V2 und V2 Lite](https://huggingface.co/Kim2091/UltraSharpV2), [AnimeSharp](https://huggingface.co/Kim2091/AnimeSharp), [Foolhardy Remacri](https://openmodeldb.info/models/4x-Remacri) laut OpenModelDB |
| GPL-3.0-only | [NickelbackFS](https://openmodeldb.info/models/4x-NickelbackFS) von BlackScout, [Originaldatensatz mit SHA-256](https://github.com/OpenModelDB/open-model-database/blob/main/data/models/4x-NickelbackFS.json) |
| WTFPL | [NMKD Siax](https://openmodeldb.info/models/4x-NMKD-Siax-CX) und [NMKD Superscale SP 4×](https://openmodeldb.info/models/4x-NMKD-Superscale) laut OpenModelDB; 8× NMKD Superscale laut Modellkonverter und Archiv (siehe unten) |

### Nachweis der beiden älteren Gewichte

- **8× NMKD Superscale (Nmkd): WTFPL**, dokumentiert für genau `8x_NMKD-Superscale_150000_G.pth` im [Modellkatalog von waifu2x-ios](https://github.com/imxieyi/waifu2x-ios-model-converter/blob/master/known_models.yaml#L3215-L3232). SHA-256 `1fb44a906b9bc4dd89d6bf8d1d28e6cc59cc58c2a28251aa88c85a38e72c8507` stimmt mit unserem Downloadmanifest und dem [nach WTFPL sortierten Archiv](https://huggingface.co/wyrde/upscales/blob/95f943408c4d39f379a8c3c1f3356ad2d6898c67/wtfpl/Nmkd/8x_NMKD-Superscale_150000_G.pth) überein. Das Konverterprojekt nennt dieselbe ursprüngliche Icedrive-Quelle wie die 4×-Variante. Eine direkt einsehbare Lizenzvergabe des Autors für die 8×-Datei liegt weiterhin nicht vor; die spezifische Zuordnung ist durch die übereinstimmenden Sekundärquellen gut belegt.
- **4× NickelbackFS (BlackScout): GPL-3.0-only**, ausdrücklich im [OpenModelDB-Datensatz](https://github.com/OpenModelDB/open-model-database/blob/main/data/models/4x-NickelbackFS.json) für die SHA-256-Prüfsumme `a177fe6c4c125ca0e5dd5d70453112ca17c9de62eb055bef70111edd220d07fa` mit ursprünglicher Google-Drive-Quelle und 72.000 Trainingsiterationen. Diese Prüfsumme stimmt exakt mit unserem unveränderten Gewicht überein. Der GPL-Text wird mitgegeben; die separat lizenzierte Datei bleibt unverändert. Ob darüber hinaus entsprechender Quellcode im Sinne der GPL bereitzustellen ist, ist bei diesem Gewicht nicht abschließend geklärt; keine unabhängig verifizierte vollständige Quellfreigabe des Autors gefunden.

Christoph hat am 16.12.2026 entschieden, die beiden Gewichte vorerst unverändert mitzuliefern. Die dokumentierte Zuordnung ist keine zusätzliche Erlaubnis oder Garantie einer vollständigen Rechteklärung.

### Urheber und vollständige Lizenztexte

| Lizenztext im Paket | Urheber / Quellen |
| --- | --- |
| [Apache-2.0](../notices/Apache-2.0.txt) | Kim2091 (ClearRealityV1), Jingyun Liang und Mitwirkende (SwinIR) |
| [BSD-3-Clause (Real-ESRGAN)](../notices/Real-ESRGAN-BSD-3-Clause.txt) | Xintao Wang (2× Plus, 4× Plus, 4× Plus Anime 6B) |
| [BSD-3-Clause (AI Forever)](../notices/AI-Forever-Real-ESRGAN-BSD-3-Clause.txt) | Sberbank AI / AI Forever (RealESRGAN_x4.pth) |
| [CC BY 4.0](../notices/CC-BY-4.0.txt) | Philip Hofmann / Phips (FaceUpDAT, Nomos2 HQ MoSR, Nomos8kDAT, NomosUni SPAN MultiJPG, RealWebPhoto v4 DAT2) |
| [CC BY-SA 4.0](../notices/CC-BY-SA-4.0.txt) | asterixcool (PurePhoto SPAN, laut OpenModelDB) |
| [CC BY-NC-SA 4.0](../notices/CC-BY-NC-SA-4.0.txt) | Kim2091 (UltraSharp, UltraSharp V2, V2 Lite, AnimeSharp); FoolhardyVEVO (Remacri) |
| [GPL v3](../notices/Fooocus-GPL-3.0.txt) | BlackScout (NickelbackFS, separates Gewicht; derselbe GPL-v3-Lizenztext) |
| [WTFPL 2.0](../notices/WTFPL-2.0.txt) | Nmkd (Siax, Superscale SP 4×, Superscale 8×) |

**Lanczos** ist ein mathematisches Skalierungsverfahren ohne eigene Modellgewichte.

[BY, NC und SA](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.de) stehen für Namensnennung, nichtkommerzielle Nutzung und Weitergabe von Bearbeitungen unter gleichen Bedingungen. Diese Angaben beziehen sich auf das jeweils lizenzierte Material. Bei der Weitergabe eines Programmpakets mit Gewichten sind auch die Lizenz- und Urheberhinweise der enthaltenen Dateien zu beachten.
