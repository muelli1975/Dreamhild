# Negative Embeddings nach Modell

Stand 13. Dezember 2026. Die Links führen zu den geprüften Modellversionen. Die Einschätzung bezieht sich auf die Hinweise der Entwickler und die verfügbaren Metadaten ihrer Beispielbilder. Ein Galeriebeispiel allein ist keine Empfehlung für alle Motive. Der [Katalog von Cyberdelia](https://cyberdelia.nl/models) listet auch getrennte [positive und negative Illustrious-Embeddings](https://civitai.com/models/2140392) auf. Eine konkrete Empfehlung für die hier verwendeten Checkpoints ist in den Modellbeschreibungen nicht belegt.

| Gruppe | Modell | Befund und Verwendung in Dreamhild |
| --- | --- | --- |
| SDXL | [AlbedoBase XL · 3.1 Large](https://civitai.com/models/140737?modelVersionId=1041855) | Keine ausdrückliche Empfehlung für ein bestimmtes negatives Embedding gefunden. |
| SDXL | [Art Universe · 8 SDXL](https://civitai.com/models/123313?modelVersionId=2653358) | Die allgemeine Beschreibung nennt Bad-hands-5 und EasyNegative. Sie umfasst mehrere Modellfamilien. Für die verwendete XL-Version fehlt eine eindeutige Dateizuordnung. Keine automatische Übernahme der SD-1.5-Dateien. |
| SDXL | [CyberRealistic XL · v10.0](https://civitai.com/models/312530?modelVersionId=2840768) | Cyberdelia bietet ein passendes [SDXL-Embedding](https://huggingface.co/cyberdelia/essential_textual_inversions/blob/960c50a1b17d9593f4a215dc1327ec0d2ceec2f5/sdxl_cyberrealistic_simpleneg.safetensors) an. Version 2 ist eine Option zur Textvorgabe. |
| SDXL | [DreamShaper XL 1.0 Alpha 2](https://huggingface.co/Lykon/dreamshaper-xl-1-0) | Die Modellvorgaben sind leer. Die drei ausgewählten Beispielprompts verwenden die Texte von Lykon. Beim ersten und dritten Beispiel entfallen die Verweise auf BadDream und FastNegativeV2. |
| SDXL | [Juggernaut XL · Ragnarok](https://civitai.com/models/133005?modelVersionId=1759168) | Keine ausdrückliche Empfehlung für ein bestimmtes negatives Embedding gefunden. |
| SDXL | [NightVision XL · V900](https://civitai.com/models/128607?modelVersionId=577919) | Keine ausdrückliche Empfehlung für ein bestimmtes negatives Embedding gefunden. |
| SDXL | [Paradox 3 · SDXL](https://civitai.com/models/424460?modelVersionId=472912) | Keine ausdrückliche Empfehlung für ein bestimmtes negatives Embedding gefunden. |
| SDXL | [RealVisXL · V5.0](https://civitai.com/models/139562?modelVersionId=789646) | Keine ausdrückliche Empfehlung für ein bestimmtes negatives Embedding gefunden. |
| SDXL | [ZavyChromaXL v10](https://civitai.com/models/119229?modelVersionId=916744) | Zavy empfiehlt gezielte Ausschlüsse bei Bedarf. Der Negativprompt ist leer. |
| Illustrious | [CyberIllustrious · V10](https://civitai.com/models/1125067?modelVersionId=2657063) | Keine ausdrückliche Empfehlung für ein bestimmtes negatives Embedding gefunden. |
| Illustrious | [CyberIllustrious Semi-Realistic · V1.1](https://civitai.com/models/1991867?modelVersionId=2382874) | Keine ausdrückliche Empfehlung für ein bestimmtes negatives Embedding gefunden. |
| Illustrious | [PerfectDeliberate · v10](https://civitai.com/models/24350?modelVersionId=3187704) | Keine ausdrückliche Empfehlung für ein bestimmtes negatives Embedding gefunden. |
| Pony | [CyberRealistic Pony · v18.0 CoreShift](https://civitai.com/models/443821?modelVersionId=2884631) | Der Autor bietet [CyberRealistic_Negative_PONY](https://huggingface.co/cyberdelia/CyberRealistic_Negative) an. Keine ausdrückliche Empfehlung als Vorgabe für v18. Dreamhild bietet [v1](https://civitai.com/models/1531977?modelVersionId=972770) als Alternative zur Score-Variante an. Der Autor hat auch [v2](https://civitai.com/models/77976?modelVersionId=1690589) veröffentlicht. |
| Pony | [CyberRealistic Pony Semi-Realistic · v5](https://civitai.com/models/709404?modelVersionId=2833750) | Keine ausdrückliche Empfehlung für ein bestimmtes negatives Embedding gefunden. |
| Pony | [Pony Realism · v2.3 Main](https://civitai.com/models/372465?modelVersionId=1763661) | Keine ausdrückliche Empfehlung für ein bestimmtes negatives Embedding gefunden. |
| SD 1.5 | [CyberRealistic Final · SD 1.5](https://civitai.com/models/15003?modelVersionId=2681234) | In acht von zehn Galeriebeispielen steht CyberRealistic_Negative_New. Als Alternative zum Negativtext verfügbar. |
| SD 1.5 | [DreamShaper 8 · SD 1.5](https://civitai.com/models/4384?modelVersionId=128713) | BadDream ist die Empfehlung von Lykon und steht in allen zehn Galeriebeispielen. UnrealisticDream kommt in sieben, FastNegativeV2 in drei vor. Dreamhild setzt BadDream als Vorgabe und bietet UnrealisticDream optional an. |
| SD 1.5 | [Photon V1 · SD 1.5](https://civitai.com/models/84728?modelVersionId=90072) | Der Entwickler rät, negative Embeddings nur bei konkretem Bedarf zu verwenden. Dreamhild bleibt bei der Textvorgabe. |
| SD 1.5 | [Realistic Vision V5.1 · SD 1.5](https://civitai.com/models/4201?modelVersionId=130072) | Der Autor zeigt mehrere Negativtexte und Kombinationen mit BadDream und UnrealisticDream. Die Textvorgabe bleibt erhalten, beide Embeddings sind optional. |
| SD 1.5 | [ReV Animated V2 Rebirth · SD 1.5](https://civitai.com/models/7371?modelVersionId=428862) | Der Autor nennt EasyNegative, Deep Negative, bad_prompt_version2, bad-artist, bad-artist-anime und bad-quality. Dreamhild bietet EasyNegative optional an. |
| Z-Image | [Z-Anime · Distill 8-Step FP8](https://huggingface.co/SeeSee21/Z-Anime) | Der Dreamhild-Workflow hat kein eigenes Negativpromptfeld. |
| Z-Image | [Z-Image Turbo](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo) | Der Dreamhild-Workflow hat kein eigenes Negativpromptfeld. |
| FLUX | [FLUX.1 schnell](https://huggingface.co/black-forest-labs/FLUX.1-schnell) | Der Dreamhild-Workflow hat kein eigenes Negativpromptfeld. |
| FLUX | [FLUX.2 klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) | Der Dreamhild-Workflow hat kein eigenes Negativpromptfeld. |
