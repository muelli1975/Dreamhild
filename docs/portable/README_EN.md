# Dreamhild 1.3

[Deutsch](README_DE.md)

Generate images locally from text, create variations and process queued jobs.

## Requirements and startup

**Ubuntu 24.04 x86-64** · Extract the entire TAR.GZ to a writable folder and run `./Start.sh` from a graphical desktop session. Image generation uses the CPU.

**macOS 15+ on Apple Silicon** · Extract the entire ZIP and open `Dreamhild.app` inside the extracted folder. Image generation uses Apple Metal by default.

**Windows x64** · Extract the entire ZIP into a short, writable folder such as `D:\Dreamhild`. Open `Dreamhild.exe` and choose an output folder. The language selector is in the upper right.

On Windows, under **Compute device**, choose NVIDIA, CPU or AMD (ROCm, experimental). Restart Dreamhild to apply a device change. CPU and GPU keep separate processing and output size settings.

**Download models …** shows the remaining download size. You can hide the window while files download. Once the runtime and selected image model are ready, generation works offline. Managed model files are stored in the `models` subfolder.

## First steps

1. Choose an image model and aspect ratio. **Prompt → Examples** offers three templates per model. Selecting one loads its prompt text and preserves the seed and image size. FLUX, Z-Image, Qwen-Image and Anima Turbo use a positive prompt only. Real Dream Anima V5 also supports a negative prompt.
2. Choose **Base** to generate a base image. Leave the seed empty for a random seed. Click **Start** to begin a new series.
3. To process an existing image, select the base, choose a method and target size, then click **Render variant**. Drag the divider to compare the base with the variant. Click the image to move the divider or double-click the handle to center it. Zoom with the mouse wheel or double-click the image to fit it. Hold **Z** for a temporary 100% view. With two or more variants, use the top-left menu to choose the left comparison image. The result selector below the image sets the right side. The ⓘ beside it opens information about the selected file.
4. Use **Open image …** to reopen a saved series. PNG files include the ComfyUI workflow. Keep related files together in the output folder so Dreamhild can find the series again.

While a series is running, use **Settings from PNG …** to load the next draft. **Add to queue** captures its seeds and settings immediately. The status line shows the job, current image and total images completed. **Queue …** lists jobs in processing order. Select waiting jobs together and press **Delete** to remove them. **Pause after image** pauses the entire queue after the current image. Following an error, **Resume** retries that image with the same seed. **Cancel all** stops the queue. Completed files are retained.

Single images (PNG, JPEG, WebP, TIFF or BMP) open in **Resize**. Hires and standalone resizing offer 2×, 4×, heights of 1080, 1440, 2160 or 4320 px, and a custom long or short edge. The default height is 2160 px. Scale factors refer to the base image for Hires and the input image for resizing. Smaller targets use Lanczos, larger targets use the selected upscaler, and images at the target size are saved directly.

**Export copy …** saves the selected result at full resolution. PNG copies the original file including its ComfyUI workflow. JPEG, TIFF, AVIF and WebP export a separate file without generation data.

**Refine faces and hands** and **Refine feet** are independent options on Windows for SD 1.5, SDXL, Illustrious and Pony. The original image model redraws detected faces at denoise 0.35, hands at 0.50 and feet at 0.40. Each processed region uses 20 steps. SAM ViT-B refines the face mask. Hands and feet use a rectangular mask with feathered edges. First use downloads the required detectors and extensions. Only foot refinement needs the foot detector (137 MB).

The base image is kept for comparison. With either or both options, **Base** also saves a refined variant at the same size. **Resize** refines before resizing. **Hires Fix · Signature** refines the 2× intermediate image before the tile pass. Other Hires methods refine after the final Hires sampling step. All selected corrections are saved in the final variant.

**Hires Fix · Signature** processes 512 × 512 tiles in a checkerboard pattern for the final Siax pass in all four SD 1.5 profiles, with 20 steps per tile at 0.20 denoise.

**Ultimate SD Upscale** is available for SD 1.5, SDXL, Illustrious and Pony. It uses the selected Hires upscaler (4× UltraSharp by default) to enlarge the base image to twice its width and height. The selected image model refines 512-pixel tiles for SD 1.5 and 1024-pixel tiles for all other models at 0.25 denoise. Tiles are processed in chessboard order with 32 pixels of padding and an 8-pixel mask blur. The extra seam fix pass is disabled. Save at the working size, select an output upscaler for larger images, or use Lanczos for smaller outputs.

**Hires Fix · Upscaler** refines the upscaled image with the selected image model: at a height of 2160 px for SDXL, Illustrious and Pony, or twice the base size for SD 1.5. Select an output upscaler for larger targets. Smaller exports use Lanczos. **Hires Fix · Latent** refines in latent space.

SD 1.5 additionally offers **LCM · Base**, **LCM · Hires Fix · Upscaler** and **LCM · Hires Fix · Latent**. LCM uses one shared adapter, downloaded on demand. Base generation uses six steps and Hires refinement four in both workflows. LCM hides the Negative tab. Switching back to a method that uses a negative prompt restores access to the text.

## Controls

### Prompts, presets and colour looks

In the Presets menu, “Reset all settings …” restores application defaults, including settings for every model and compute device. After confirmation the window reopens with the initial settings. Custom presets, saved prompts, images and installed models are kept.

“Settings from PNG …” next to “Open image …” also reads Forge/AUTOMATIC1111 PNGs. All available fields are preselected, including the prompt, negative prompt, seed, recognized model and compatible base size when present. Clear individual fields before applying if desired. Sampling and tile settings are shown for reference. For a ComfyUI upscale-only image, the dialog can apply the upscaler and a supported target height. The named input image may contain the original generation settings.

**Prompt → Snippets** inserts text at the cursor. Every model can access snippets from every model family. **General → Image medium** always inserts the selected description at the beginning of the positive prompt. **Fooocus styles …** applies a style template to the current prompt. The optional **Prompt Assistant** drafts descriptions locally. **Prompt → Translate prompt** translates the positive prompt into English without applying creative revision. Selected drafts can be loaded into the prompt fields or generated as a series.

Prompt templates store the text. Presets also store generation settings. The supplied templates are built in. To transfer a custom prompt template or preset, copy its JSON file into `prompts` or `presets` respectively, then restart Dreamhild.

Choose a colour look and its strength below the preview. **Save LUT variant** saves a separate file. Press **F1** for preview, series navigation and LUT shortcuts.

Use “Add to queue” to capture the current settings for the next series. The queue shows the order and progress. Editing the next input leaves previously queued series unchanged.

## Input and output

Keep PNG files from each series together. To reuse settings, choose the PNG containing the original workflow.

## Models and downloads

Download the required models and runtimes before working offline. The StereoFine preset uses CyberIllustrious Semi-Realistic 1.1.

## Settings and data

Personal settings are stored in `settings.json`. Personal templates live in `prompts/` and `presets/`. The current conversation, drafts and input are stored in `chat/session.json`. To keep an earlier chat, close the app and copy the old `chat.json` to this path. Starting a new chat or resetting the settings discards the conversation. Recreate older custom presets that used model names instead of keys as needed.

## Keyboard shortcuts

Use Tab and Shift+Tab to move between controls. Space toggles a focused checkbox. F1 opens the controls guide.

## Troubleshooting

If output is missing, check the destination path and free space first. After an interrupted download, check model availability again. Keep unfinished jobs and partial transfers.

## Licenses and sources

The original program code and documentation use the [MIT license](LICENSE.txt). Third-party components and models retain their respective terms.

Dreamhild’s own source code is MIT-licensed (file `LICENSE.txt`); third-party resources keep their own licences. See `_internal/notices/INDEX.md` and `_internal/docs/model-licenses.md` for model and component licensing. Download URLs and checksums are listed in `_internal/assets/downloads.json` and example prompt sources in `_internal/assets/examples.json`. See `_internal/docs/upscaler-licenses.md` for upscaler licensing, `_internal/assets/luts/CREDITS.md` for LUT credits and `_internal/notices` for third-party notices. For DMD2 see the [model provider's licence](https://github.com/tianweiy/DMD2/blob/main/LICENSE.md).

[Project page](https://github.com/muelli1975/Dreamhild)
