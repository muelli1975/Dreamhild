# Dreamhild

[Download and SHA-256](https://github.com/muelli1975/Dreamhild/releases/latest) · [Deutsch](README_DE.md) · [User guide](docs/portable/README_EN.md)

Dreamhild is a portable application for generating images locally with ComfyUI. Choose an image model, write a prompt and generate a base image. You can refine or upscale the result, compare variants side by side and save a colour look. An optional local prompt assistant helps draft image descriptions.

Version 1.1 supports Windows x64, macOS 15 or later on Apple Silicon, and Ubuntu 24.04 x86-64. Available model families depend on the platform. [Platform overview](docs/platform-compatibility.md)

## Quick start

1. Extract the entire archive to a writable folder. Open `Dreamhild.exe` on Windows, `Dreamhild.app` on macOS, or run `./Start.sh` on Ubuntu.
2. Select an image model and an output folder. **Download models …** lets you fetch the runtime and model files in advance.
3. Enter a prompt or select **Prompt → Examples**, then click **Start**. Press **F1** for controls and keyboard shortcuts.

The interface is available in English and German. Windows offers 24 image models across eight families. macOS and Ubuntu offer 17 models from SD 1.5, SDXL, Illustrious and Pony. All three packages include 21 classic upscalers. The default processing device is NVIDIA on Windows, Apple Metal on macOS and CPU on Ubuntu. Windows and macOS also offer CPU processing. Windows additionally offers experimental AMD (ROCm) support. Generation runs offline once the required files are installed.

Dreamhild’s own source code is [MIT-licensed](LICENSE). Third-party resources remain under their respective licences.

[Model licences](docs/model-licenses.md) · [Model sources](assets/downloads.json) · [Upscaler licences](docs/upscaler-licenses.md) · [LUT credits](assets/luts/CREDITS.md) · [Third-party notices](notices/INDEX.md)
