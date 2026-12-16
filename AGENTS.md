# Dreamhild desktop conventions

Before editing desktop controls, compare StereoFine's DESIGN_STANDARD_STEREOTOOLS.txt with the working RestoRenate implementation at v1.5 (theme.py, comparison.py, preload_models.py and app.py). Preserve the requested Dreamhild workflow and direct controls without a separate menu bar. Check the actual Windows build, including the compact layout, rather than relying on a screenshot of the reference app.

For model, upscaler and LUT selectors, measure the widest localized name with the actual UI font. Reserve room for the arrow, padding and adjacent controls. Avoid fixed character limits. In the Windows GUI test, check menu labels and selected text against an unconstrained control at minimum and normal sizes in both languages. Check the rendered result with long names. Upscaler hints describe suitable subjects and visual effects on generated images, using the exact model's documentation. Keep them on the selector and its menu as in RestoRenate 1.5.

Use the shared checkbox() and set_control_state() for every checkbox, including modal dialogs. The original ready.wav plays automatically after successful image processing. Downloads, cancellation and errors are silent. The output folder has a read-only path and “Auswählen …”. Do not add a sound preference, an output-folder opener or an external result viewer.

Follow the reference for focus, zoom, panning, result navigation and separate input/output folder memory. Update the actual controls, F1 help and Windows GUI checks together. Keep the portable onedir, windowed EXE as the application's entry point.

Keep generated PNGs byte-identical to the ComfyUI output. Never add application metadata, including inside the ComfyUI workflow. Use only the shared filename prefix and numeric suffixes for grouping. Preserve the ComfyUI prompt and workflow on LUT export.

Keep positive and negative prompt editors, seed, variation count and 3D glasses usable during rendering. Capture all of them before launching the worker. A click outside the active editor releases text focus as in RestoRenate. Test both while a job is running.

For preloading compare both RestoRenate v1.5 preload_models.py and Scalerina release-candidate/1.1 src/preload_models.py. Verify partial-file accounting, background verification, an independent download window and generating with another installed model. The empty preview is black. Compare F1, focus/shortcuts, file and preset handling, busy controls, cancellation and progress with their actual reference implementations.

Catalog models use their fixed paths in the portable application directory. The preload dialog selects models and starts downloads. Only the prompt assistant has a file picker for a user-supplied GGUF chat model.

Planned device support follows RestoRenate: on Windows default to NVIDIA; offer CPU and AMD (ROCm) · experimentell when implemented. Apply device changes after restart, retain method and scaling choices separately for CPU and GPU as in RestoRenate, and filter methods/downloads by the active backend. Verify with a real device and runtime before exposing the new modes.

Embedding evaluation backlog · Keep DreamShaper 8's BadDream and UnrealisticDream editable. Compare CyberRealistic Final with CyberRealistic_Negative_New and CyberRealistic Pony v18 with CyberRealistic_Negative_PONY against the current text defaults using identical seeds and subjects. Source https://huggingface.co/cyberdelia/CyberRealistic_Negative. No automatic additions before a visual comparison and a decision.

For model examples use the user's selected sources in order. Extract the actual positive and negative fields from the image metadata. Keep the menu text-only with short German and English titles. Flag missing sources, missing prompt data or resource dependencies to the user before filling gaps or adapting prompts. Never invent examples to reach a target count.

## F1 help

Copy the labels and descriptions of equivalent controls verbatim from the actual RestoRenate 1.5 F1 guide (look_controls.py and language.py), in both German and English. Do not paraphrase them or add adjectives. Adapt the text only where the Dreamhild-specific functionality actually differs, and keep the prompt/preset explanation to the distinction between prompt texts and model, generation and output settings.

Keep the four agreed sections for results and navigation, LUTs, models and prompts, and the prompt assistant. Include shortcuts, gestures and practical consequences that the control label leaves unclear. Omit button paraphrases, model descriptions, downloads and setup. When a feature changes, review the whole guide in both languages and remove redundant entries. A new control does not automatically need an F1 entry. Use neutral descriptions in both languages. In German, use infinitives for gestures and shortcuts or describe what the program does. Avoid addressing the reader and omit everyday instructions such as how to scroll. The conversational tone of the prompt assistant applies only to its chat replies. The two supplementary notes cover image series and prompt templates versus presets. Discuss further explanatory topics with Christoph before adding them.

## Shared desktop conventions

1. Follow the target operating system's conventions for common tasks, keyboard shortcuts, focus, navigation and dialogs.
2. Before changing a control, inspect the equivalent feature in the other applications. Reuse the established implementation and interaction where they fit this project.
3. Review earlier fixes and regression tests for the same behavior. Adapt the relevant tests and add coverage for any newly fixed defect.
4. Keep equivalent controls consistent in wording, tooltips, spacing, colors and behavior. Check the rendered interface in each supported language at minimum and normal window sizes and at relevant display scaling settings. For selectors, verify that long names fit both in the menu and after selection.
5. Preserve agreed project-specific behavior. Before departing from a standard or shared behavior, explain the concrete benefit and tradeoffs to Christoph and obtain his agreement.

## Project documentation

Keep README.md in English and README_DE.md in German. Both give the project status and a short introduction. Starting with the public 1.0 release, link to the latest GitHub Release in both languages, as in RestoRenate. Keep test builds and Actions artifacts out of both public READMEs. Maintain the portable user guides under docs/portable/ and ship README_EN.md and README_DE.md beside the executable. Model-specific settings, sources and licence details belong in the catalogue or the relevant reference document.

## Dreamhild 1.0 release platform targets

Christoph has agreed that 1.0 should ship on the same platforms as RestoRenate 1.6: Windows x64 (portable ZIP, windowed onedir Dreamhild.exe), macOS 15+ on Apple Silicon (portable ZIP containing Dreamhild.app), and Ubuntu 24.04 x86-64 (portable TAR.GZ with Start.sh). Use the actual RestoRenate v1.6 platform packaging, runtime installation, device selection and prompt-assistant implementation as the reference; adapt to Dreamhild instead of copying unsupported model assumptions. Preferred defaults follow RestoRenate (Windows NVIDIA, Linux CPU, macOS Apple Metal/MPS). Offer only verified compute backends and model/workflow combinations; document platform-specific limitations. Before 1.0, verify native GUI, fresh setup/download, cancellation, PNG metadata, saved presets/prompts, actual image generation, Hires/upscaling and local prompt assistant on all three platforms. Build checks alone do not establish device support. Publish the three packages with SHA256SUMS.txt. Do not start release builds solely for this planning note.

Christoph explicitly rejected ERNIE-Image-Turbo on 2026-12-16. Keep it completely out of the model menu, downloads, workflows, prompt guidance, examples and documentation. Current approved catalog: 23 image models in eight families; do not reintroduce a removed model or silently replace it without explicit user approval. Existing user-owned weights and images must not be deleted.

Use the existing gold grouped selection menu for output methods. Only when a model offers both conventional and optional accelerated workflows, show localized headings “Standardverfahren” and “Beschleunigte Verfahren” (LCM or DMD2 below the latter). Models offering only Base and Upscale show those two entries directly, with no heading. Preserve preset names, canonical method keys and workflow settings.

Christoph confirmed the SD 1.5 LCM defaults on 2026-12-16 after his own tests: six steps for Base, and four refinement steps for both Hires Fix methods (Latent denoise 0.55, Upscaler denoise 0.35). Do not differentiate refinement step counts without a new agreement.

Follow RestoRenate's factory/custom preset separation: the four supplied processing presets (including StereoFine) and the two supplied prompt pairs are defined in the program, not shipped as JSON in the user folders on any platform. Only custom presets and prompt pairs are saved as separate files. Never overwrite or delete an imported user file merely because its name matches a factory entry. Factory settings can be applied and saved under a custom name; only custom files appear in the deletion menus. Keep the agreed factory texts and settings unchanged unless Christoph explicitly requests an update. Christoph approved the StereoFine factory preset on 2026-12-16; preserve the supplied StereoFine.json settings and both prompts verbatim, not as a bundled file in the user folder.

## Model-specific initial image sizes

Christoph's established rule: use the exact model author's supported resolution family (or the pinned official workflow), and choose its landscape 3:2 or documented nearest 3:2 bucket as the model default, not a universal pixel size or an inherited square template default. Retain all other supported formats, and preserve explicit user-selected compatible sizes and saved presets. Confirm any proposed deviation before implementing it. Agreed defaults as of 2026-12-16: SDXL / Illustrious / Pony 1216×832; SD 1.5 768×512; FLUX.1 Schnell and FLUX.2 Klein 1536×1024; FLUX.3 Klein and Anima Turbo 1248×832 (1 MP, agreed 16-pixel alignment); Qwen-Image-2512 1584×1056 (model card). Superseding agreement on 2026-12-16 (08:43 UTC): Z-Image Turbo and Z-Anime also start at 1536×1024; no automatic cropping or special Full-HD generation path. Keep actual 16-aligned formats including 1920×1088 and 1280×720 selectable; no generated 1920×1080 or 1080×1920 preset. Keep model-specific sampling parameters unchanged. For new models record the source and agreed size, and add independent exact-value regression tests for the actual model defaults.

## Prompt snippets and style templates

Christoph approved the curated, source-attributed text fragments, not an additional Dreamhild style collection. Preserve all bundled Fooocus templates unchanged. Shared fragments belong in the localized General / Allgemein group, not repeated in each architecture. Retain the existing portrait negative fragment intact and the short Pony score chain. All snippet groups remain accessible regardless of selected model; omit empty groups (FLUX, Z-Image and Qwen-Image presently need no distinct snippets). No new automatic prompt additions, model defaults, sampler settings or prompt-assistant system changes. Keep embeddings in their existing picker. Do not introduce Anima year/dataset tags. For Pony, source_anime, source_cartoon and rating_safe are evaluation candidates only. For Anima Turbo 1.2, compare retro artstyle, 1990s (style), anime screenshot; monochrome, greyscale, manga, screentone; and (chibi:2) with the actual checkpoint before introducing them. Reference https://spicyapi.ai/blog/anima-turbo-anime-model-tested (older Turbo version); the current author's anime coloring recommendation is version-specific. Do not claim test results that have not been obtained.

## FLUX.1 Schnell precision

Christoph approved replacing the active FLUX.1 Schnell Q4_K_M GGUF with the pinned Kijai FP8 E4M3FN diffusion weights on 2026-12-16. Use native UNETLoader and preserve the separate CLIP-L, FP8 T5 and shared VAE, default 1536×1024, 4 steps, Euler/simple, CFG 1. Do not retain an alternative selectable GGUF image workflow or require its custom node. Christoph explicitly rejected legacy functionality: do not recognize the retired FLUX.1 GGUF as a supported model in PNG metadata or retain compatibility logic for its old loader. General prompt/seed import remains available. Never delete existing model files. Kandinsky and the llama.cpp prompt assistant retain their own GGUF dependencies. No changes to other checkpoints or Hires methods were approved.


## No pre-release legacy compatibility

Christoph reaffirmed on 2026-12-16: Dreamhild has not been released; do not retain migration layers, historical model aliases or deprecated workflow paths for earlier test versions. Keep one current settings/preset schema and workflow catalogue. Retain normal external PNG prompt/seed import, safe view-only handling of unrecognized results, current format validation and user-owned files. Do not silently reinterpret outdated identifiers as current workflows. Preserve explicitly selected compatible dimensions on model changes, but always use the selected model family's agreed default after switching from an automatic default.
