# Dreamhild

[Download and SHA-256](https://github.com/muelli1975/Dreamhild/releases/latest) · [Deutsch](README_DE.md) · [User guide](docs/portable/README_EN.md)

Dreamhild is a portable Windows x64 application for generating images locally with ComfyUI. Choose an image model, write a prompt and generate a base image. You can refine or upscale the result, compare variants side by side and save a colour look. An optional local prompt assistant helps draft image descriptions.

The first release is version 1.0 for Windows x64. macOS (Apple Silicon) and Ubuntu will follow after separate platform verification.

## Quick start

1. Extract the Windows x64 ZIP to a writable folder and open `Dreamhild.exe`.
2. Select an image model and an output folder. **Download models …** lets you fetch the runtime and model files in advance.
3. Enter a prompt or select **Prompt → Examples**, then click **Start**. Press **F1** for controls and keyboard shortcuts.

The interface is available in English and German. Choose from 24 image models in eight families and 21 classic upscalers; large model weights and the ComfyUI runtime are downloaded on demand. NVIDIA is the default processing device. CPU and experimental AMD (ROCm) modes are also available. Generation runs offline once the required files are installed.

Dreamhild’s own source code is [MIT-licensed](LICENSE). Third-party resources remain under their respective licences.

[Model licences](docs/model-licenses.md) · [Model sources](assets/downloads.json) · [Upscaler licences](docs/upscaler-licenses.md) · [LUT credits](assets/luts/CREDITS.md) · [Third-party notices](notices/INDEX.md)
