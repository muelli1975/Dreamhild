# Dreamhild · Third-party notices and credits

Dreamhild's own source code is licensed under MIT (Copyright 2026 Christoph Mueller; see LICENSE at the package/repository root). Third-party works and model weights retain their own licences. Inclusion in the ZIP does not make them MIT-licensed.

## Model weights and resources

- [Upscaler licence inventory](../docs/upscaler-licenses.md) — bundled weights, authors, sources, exact-file evidence and full licence texts.
- [Model licences](../docs/model-licenses.md) — separately downloaded checkpoints, LoRAs, embeddings and underlying restrictions; remaining rights questions.
- [Download manifest](../assets/downloads.json) — precise sources, byte lengths and SHA-256 checksums.
- [LUT credits](../assets/luts/CREDITS.md) and [manifest](../assets/luts/manifest.json) — each LUT's creator, origin, licence and checksum. 25 CC BY-SA 4.0, 25 CC0 1.0; preserve attribution.
- [Example prompt credits](../assets/examples.json) — source/author information, not a blanket redistribution licence.

## Bundled software and style data

- Six unchanged Fooocus style files in assets/fooocus: [lllyasviel/Fooocus](https://github.com/lllyasviel/Fooocus/tree/ae05379cc97bc4361ec8b4ec90193dab21be763f/sdxl_styles), matched byte-for-byte against that revision. Distributed under [GPL-3.0](Fooocus-GPL-3.0.txt), with their source JSON files, not under Dreamhild's MIT licence.
- [ComfyUI-TiledDiffusion, revision a155b1b](https://github.com/shiimizu/ComfyUI-TiledDiffusion/tree/a155b1bac39147381aeaa52b9be42e545626a44f). Unmodified backend source. The upstream README specifies [CC BY-NC-SA 4.0](CC-BY-NC-SA-4.0.txt) for MultiDiffusion, Mixture of Diffusers and Tiled VAE, and GPLv3 for the remaining code.
- [ComfyUI_UltimateSDUpscale](https://github.com/ssitu/ComfyUI_UltimateSDUpscale) (GPL v3; [upstream licence](../vendor/hires/ComfyUI_UltimateSDUpscale/LICENSE)) and its vendored [Coyote-A/ultimate-upscale-for-automatic1111](https://github.com/Coyote-A/ultimate-upscale-for-automatic1111) ([licence](../vendor/hires/ComfyUI_UltimateSDUpscale/repositories/ultimate_sd_upscale/LICENSE)); source is included. These run as separate ComfyUI backend components.
- [ComfyUI-VOSR2](https://github.com/ylchen333/ComfyUI-VOSR2) ([Apache 2.0](../vendor/ComfyUI-VOSR2/LICENSE)), with source adaptations from RestoRenate (see the source files); accompanying [EVA](EVA-MIT.txt), [rotary-embedding-torch](rotary-embedding-torch-MIT.txt) and DINOv2 notices.
- [RestoRenate](https://github.com/muelli1975/RestoRenate), Christoph Mueller: [MIT](RestoRenate-MIT.txt); retained for reused components.
- ComfyUI is separately installed on Windows, with its upstream source and licence; the Unix engineering preview includes upstream source. [ComfyUI](https://github.com/Comfy-Org/ComfyUI).
- [llama.cpp b13171](https://github.com/ggml-org/llama.cpp/tree/b13171), [MIT](llama.cpp-MIT.txt), downloaded on demand on Windows. Installation also preserves upstream licence/NOTICE files present in the downloaded archives. The Unix preview builds it from source.
- [PyInstaller 6.22.2](https://github.com/pyinstaller/pyinstaller/tree/v6.22.2): [COPYING and licence exception](PyInstaller-6.22.2-COPYING.txt). The Windows executable uses its bootloader.
- [Actual build-environment licences](runtime/INDEX.md): generated during packaging from the installed Python interpreter and dependencies, including Pillow and NumPy's third-party notices. Additional upstream notices: [CPython baseline](CPython-3.12.10.txt), [Windows CRT](CPython-Windows-CRT.txt), [Tcl](Tcl-8.6-license.terms) and [Tk](Tk-8.6-license.terms). The installed interpreter's licence in runtime/ is authoritative for the actual packaged version.

## Full licence texts

- [Apache 2.0](Apache-2.0.txt)
- [CC BY 4.0](CC-BY-4.0.txt)
- [CC BY-SA 4.0](CC-BY-SA-4.0.txt)
- [CC BY-NC-SA 4.0](CC-BY-NC-SA-4.0.txt)
- [CC BY-NC-ND 4.0](CC-BY-NC-ND-4.0.txt)
- [CC0 1.0](CC0-1.0.txt)
- [WTFPL 2.0](WTFPL-2.0.txt)
- [GPL v3](Fooocus-GPL-3.0.txt)
- [Real-ESRGAN BSD 3-Clause](Real-ESRGAN-BSD-3-Clause.txt)
- [AI Forever Real-ESRGAN BSD 3-Clause](AI-Forever-Real-ESRGAN-BSD-3-Clause.txt)
- [SDXL CreativeML Open RAIL++-M](SDXL-CreativeML-Open-RAIL++-M.txt)
- [Stable Diffusion CreativeML Open RAIL-M](Stable-Diffusion-CreativeML-Open-RAIL-M.txt)
