# Dreamhild desktop conventions

Before editing desktop controls, read GUI_STANDARD.md and the pinned common standard.

For model, upscaler and LUT selectors, measure the widest localized name with the actual UI font. Reserve room for the arrow, padding and adjacent controls. Avoid fixed character limits. In the Windows GUI test, check menu labels and selected text against an unconstrained control at minimum and normal sizes in both languages. Check the rendered result with long names. Upscaler hints describe suitable subjects and visual effects on generated images, using the exact model's documentation. Keep them on the selector and its menu as in RestoRenate 1.5.

Use the shared checkbox() and set_control_state() for every checkbox, including modal dialogs. The original ready.wav plays automatically after successful image processing. Downloads, cancellation and errors are silent. The output folder has a read-only path and “Auswählen …”. Do not add a sound preference, an output-folder opener or an external result viewer.

Follow the reference for focus, zoom, panning, result navigation and separate input/output folder memory. Update the actual controls, F1 help and Windows GUI checks together. Keep the portable onedir, windowed EXE as the application's entry point.

Keep generated PNGs byte-identical to the ComfyUI output. Never add application metadata, including inside the ComfyUI workflow. Use only the shared filename prefix and numeric suffixes for grouping. Preserve the ComfyUI prompt and workflow on LUT export.

Keep positive and negative prompt editors, seed, variation count and 3D glasses usable during rendering. Capture all of them before launching the worker. A click outside the active editor releases text focus as in RestoRenate. Test both while a job is running.

For preloading compare both RestoRenate src/restorenate/preload_models.py and Scalerina src/scalerina/preload_models.py. Verify partial-file accounting, background verification, an independent download window and generating with another installed model. The empty preview is black. Compare F1, focus/shortcuts, file and preset handling, busy controls, cancellation and progress with their actual reference implementations.

Catalog models use their fixed paths in the portable application directory. The preload dialog selects models and starts downloads. Only the prompt assistant has a file picker for a user-supplied GGUF chat model.

Planned device support follows RestoRenate: on Windows default to NVIDIA; offer CPU and AMD (ROCm) · experimentell when implemented. Apply device changes after restart, retain method and scaling choices separately for CPU and GPU as in RestoRenate, and filter methods/downloads by the active backend. Verify with a real device and runtime before exposing the new modes.

Embedding evaluation backlog · Keep DreamShaper 8's BadDream and UnrealisticDream editable. Compare CyberRealistic Final with CyberRealistic_Negative_New and CyberRealistic Pony v18 with CyberRealistic_Negative_PONY against the current text defaults using identical seeds and subjects. Source https://huggingface.co/cyberdelia/CyberRealistic_Negative. No automatic additions before a visual comparison and a decision.

For model examples use the user's selected sources in order. Extract the actual positive and negative fields from the image metadata. Keep the menu text-only with short German and English titles. Flag missing sources, missing prompt data or resource dependencies to the user before filling gaps or adapting prompts. Never invent examples to reach a target count.

## F1 help

Copy the labels and descriptions of equivalent controls verbatim from the corresponding current RestoRenate F1 guide (look_controls.py and language.py), in both German and English. Do not paraphrase them or add adjectives. Adapt the text only where the Dreamhild-specific functionality actually differs.

Keep the agreed 16 shortcut and gesture entries in three sections (view and results, LUT and prompt assistant). Include shortcuts, gestures and practical consequences that the control label leaves unclear. Omit button paraphrases, model descriptions, downloads and setup. When a feature changes, review the whole guide in both languages and remove redundant entries. A new control does not automatically need an F1 entry. Use neutral descriptions in both languages. In German, use infinitives for gestures and shortcuts or describe what the program does. Avoid addressing the reader and omit everyday instructions such as how to scroll. The conversational tone of the prompt assistant applies only to its chat replies. General OS shortcuts and explanations of the queue, presets and image series belong outside F1. Discuss further explanatory topics with Christoph before adding them.

## Shared desktop conventions

1. Follow the target operating system's conventions for common tasks, keyboard shortcuts, focus, navigation and dialogs.
2. Before changing a control, inspect the equivalent feature in the other applications. Reuse the established implementation and interaction where they fit this project.
3. Review earlier fixes and regression tests for the same behavior. Adapt the relevant tests and add coverage for any newly fixed defect.
4. Keep equivalent controls consistent in wording, tooltips, spacing, colors and behavior. Check the rendered interface in each supported language at minimum and normal window sizes and at relevant display scaling settings. For selectors, verify that long names fit both in the menu and after selection.
5. Preserve agreed project-specific behavior. Before departing from a standard or shared behavior, explain the concrete benefit and tradeoffs to Christoph and obtain his agreement.

## Project documentation

Keep README.md in English and README_DE.md in German. Both give the project status and a short introduction. Starting with the public 1.0 release, link to the latest GitHub Release in both languages, as in RestoRenate. Keep test builds and Actions artifacts out of both public READMEs. Maintain the portable user guides under docs/portable/ and ship README_EN.md and README_DE.md beside the executable. Model-specific settings, sources and licence details belong in the catalogue or the relevant reference document.

## Dreamhild 1.0 release platform targets

Christoph confirmed on 2026-12-16 that the public 1.0 Windows x64 release (portable ZIP, windowed onedir Dreamhild.exe) comes first. Develop and verify macOS 15+ on Apple Silicon (portable ZIP containing Dreamhild.app) and Ubuntu 24.04 x86-64 (portable TAR.GZ with Start.sh) separately afterward; these are the same target platforms as RestoRenate 1.6. Use the actual RestoRenate v1.6 platform packaging, runtime installation, device selection and prompt-assistant implementation as the reference; adapt to Dreamhild instead of copying unsupported model assumptions. Preferred defaults follow RestoRenate (Windows NVIDIA, Linux CPU, macOS Apple Metal/MPS). Offer only verified compute backends and model/workflow combinations; document platform-specific limitations. Before publishing each platform package, verify native GUI, fresh setup/download, cancellation, PNG metadata, saved presets/prompts, actual image generation, Hires/upscaling and local prompt assistant. Build checks alone do not establish device support. Publish verified packages with SHA256SUMS.txt. The Windows 1.0 release is explicitly authorized; no additional models, settings, features, legacy paths or unrelated code changes. Do not include an unverified macOS/Linux package in the initial release.

Christoph explicitly rejected ERNIE-Image-Turbo on 2026-12-16. Keep it completely out of the model menu, downloads, workflows, prompt guidance, examples and documentation. Current approved catalog: 25 image models in eight families. Christoph explicitly approved Pony Realism v2.3 ULTRA (not v2.3 Main) on 2026-12-16 as the 24th checkpoint. Use the existing Pony resolution list (1216×832 default), the author’s local sampling recommendation (30 steps, CFG 6–7, DPM++ 2M SDE Karras, CLIP skip 2), and the agreed shared workflows. No older Pony Realism alias or checkpoint. Christoph rejected both Chroma1-HD and its Flash-Heun derivative after his own tests on 2026-12-16. Do not retain their model entries, weights, workflows, aliases, defaults, or examples. Do not reintroduce a removed model or silently replace it without explicit user approval. Existing user-owned weights and images must not be deleted.

Use the existing gold grouped selection menu for output methods. Only when a model offers both conventional and optional accelerated workflows, show localized headings “Standardverfahren” and “Beschleunigte Verfahren” (LCM or DMD2 below the latter). Models offering only Base and Upscale show those two entries directly, with no heading. Preserve preset names, canonical method keys and workflow settings. Christoph approved the shared visible label “Hires Fix · Upscaler” for the former “Upscale + Refine” (SDXL, Illustrious, Pony; refine at 2160 px height, then use a selectable output upscaler for larger targets or Lanczos for smaller targets) and the existing SD 1.5 pixel-space workflow (refine at 2×). Show Base, Upscale, Hires Fix · Upscaler, Hires Fix · Latent, then Hires Fix · Latent 2-Pass or Hires Fix · Signature where supported. In the accelerated group show Base first, LCM · Hires Fix · Upscaler before LCM · Hires Fix · Latent, or DMD2 · Hires Fix after DMD2 · Base. Keep method availability, all workflow settings, canonical method keys and file naming unchanged.

Christoph confirmed the SD 1.5 LCM defaults on 2026-12-16 after his own tests: six steps for Base, and four refinement steps for both Hires Fix methods (Latent denoise 0.55, Upscaler denoise 0.35). Do not differentiate refinement step counts without a new agreement.

Follow RestoRenate's factory/custom preset separation: the four supplied processing presets (including StereoFine) and the two supplied prompt pairs are defined in the program, not shipped as JSON in the user folders on any platform. Only custom presets and prompt pairs are saved as separate files. Never overwrite or delete an imported user file merely because its name matches a factory entry. Factory settings can be applied and saved under a custom name; only custom files appear in the deletion menus. Keep the agreed factory texts and settings unchanged unless Christoph explicitly requests an update. Christoph approved the StereoFine factory preset on 2026-12-16; preserve the supplied StereoFine.json settings and both prompts verbatim, not as a bundled file in the user folder.

## Model-specific initial image sizes

Christoph's established rule: use the exact model author's supported resolution family (or the pinned official workflow), and choose its landscape 3:2 or documented nearest 3:2 bucket as the model default, not a universal pixel size or an inherited square template default. Offer a concise set of standard aspect ratios at the agreed model-specific resolution tier(s), rather than exhaustively listing every supported dimension or fine-tune-specific example. Preserve explicit user-selected compatible sizes and saved presets. Confirm any proposed deviation before implementing it. Agreed defaults as of 2026-12-16: SDXL / Illustrious / Pony 1216×832; SD 1.5 768×512; FLUX.1 Schnell and FLUX.2 Klein 1536×1024; FLUX.3 Klein, Anima Turbo and Real Dream Anima V5 1248×832 (1 MP, agreed 16-pixel alignment); Qwen-Image-2512 1584×1056 (model card). Order format choices by 3:2 first (the model-default landscape/portrait pair first), square, then other supported aspect ratios from narrower to wider, paired landscape/portrait and ordered by increasing size within each ratio; never add unsupported ratios simply for symmetry. Superseding agreement on 2026-12-16 (08:43 UTC): Z-Image Turbo and Z-Anime also start at 1536×1024; no automatic cropping or special Full-HD generation path. Christoph explicitly confirmed on 2026-12-16 that Z-Image Turbo and Z-Anime share the existing format list. Keep actual 16-aligned formats including 1920×1088 and 1280×720 selectable; no generated 1920×1080 or 1080×1920 preset. Keep model-specific sampling parameters unchanged. For new models record the source and agreed size, and add independent exact-value regression tests for the actual model defaults.

## Prompt snippets and style templates

Christoph approved the curated, source-attributed text fragments, not an additional Dreamhild style collection. Preserve all bundled Fooocus templates unchanged. Shared fragments belong in the localized General / Allgemein group, not repeated in each architecture. Retain the existing portrait negative fragment intact and the short Pony score chain. All snippet groups remain accessible regardless of selected model; omit empty groups (FLUX, Z-Image and Qwen-Image presently need no distinct snippets). On 2026-12-16 Christoph approved twelve shared, source-attributed image-medium prefixes under General / Allgemein → Image medium / Bildmedium. They remain accessible for every available image model regardless of family. A selection inserts the prefix at the beginning of the positive prompt, even if the negative editor is active; preserve all existing prompt text and do not duplicate an identical leading prefix. Do not treat these as additional full styles or per-checkpoint defaults. No new automatic prompt additions, model defaults, sampler settings or prompt-assistant system changes. Keep embeddings in their existing picker. Do not introduce Anima year/dataset tags. For Pony, source_anime, source_cartoon and rating_safe are evaluation candidates only. For Anima Turbo 1.2, compare retro artstyle, 1990s (style), anime screenshot; monochrome, greyscale, manga, screentone; and (chibi:2) with the actual checkpoint before introducing them. Reference https://spicyapi.ai/blog/anima-turbo-anime-model-tested (older Turbo version); the current author's anime coloring recommendation is version-specific. Do not claim test results that have not been obtained.

## Prompt assistant reply integrity

A conversational answer and an image brief may both be entered without a command. Keep the existing creative system prompt and genuine chat replies unchanged. If a streamed response clearly promises a prompt but returns no draft, invoke only the existing single repair attempt with a nonempty structured draft schema, preserving the announced single-prompt count where applicable. Normal explanations, clarifying questions and valid drafts must not trigger an extra model call. Christoph confirmed on 2026-12-16 that for an open image brief without an explicit requested count, the language model may freely choose the number of suitable drafts. Do not enforce a single draft or discard valid alternatives; keep explicit counts and the existing repair of an empty singular promise. Cover a neutral short image brief and an empty singular draft announcement in the regression tests, as well as successful drafts and legitimate clarification answers. Do not mistake mocked server responses for real Qwen/Gemma inference. Christoph approved a separate “Prompt übersetzen” / “Translate prompt” item beside “Prompt verbessern” / “Improve prompt”. It explicitly translates the positive editor into English using the existing translation-only instruction and temperature 0, even for short input the language detector misses. Do not invoke the creative system prompt, checkpoint writing guidance, custom project guidance, draft rewriting or image generation. Keep the negative prompt and generation settings unchanged. Apply only after a successful translation, and never overwrite a changed prompt or apply a cancelled result. This command does not create chat drafts.

## FLUX.1 Schnell precision

Christoph approved replacing the active FLUX.1 Schnell Q4_K_M GGUF with the pinned Kijai FP8 E4M3FN diffusion weights on 2026-12-16. Use native UNETLoader and preserve the separate CLIP-L, FP8 T5 and shared VAE, default 1536×1024, 4 steps, Euler/simple, CFG 1. Do not retain an alternative selectable GGUF image workflow or require its custom node. Christoph explicitly rejected legacy functionality: do not recognize the retired FLUX.1 GGUF as a supported model in PNG metadata or retain compatibility logic for its old loader. General prompt/seed import remains available. Never delete existing model files. Kandinsky and the llama.cpp prompt assistant retain their own GGUF dependencies. No changes to other checkpoints or Hires methods were approved.


## No pre-release legacy compatibility

Christoph reaffirmed on 2026-12-16: Dreamhild has not been released; do not retain migration layers, historical model aliases or deprecated workflow paths for earlier test versions. Keep one current settings/preset schema and workflow catalogue. Retain normal external PNG prompt/seed import, safe view-only handling of unrecognized results, current format validation and user-owned files. Do not silently reinterpret outdated identifiers as current workflows. Preserve explicitly selected compatible dimensions on model changes, but always use the selected model family's agreed default after switching from an automatic default.


## Release licensing

Christoph confirmed on 2026-12-16: Dreamhild’s own source code uses MIT (Copyright 2026 Christoph Mueller), like RestoRenate. Preserve independent third-party licence texts and attribution, including exact-version build-environment notices. Keep the 21 bundled classic upscaler weights unchanged, including 8× NMKD Superscale (WTFPL; exact-file converter and archive evidence) and NickelbackFS (GPL-3.0-only; exact OpenModelDB hash). Document the residual provenance / GPL corresponding-source uncertainty; do not imply additional author permission. Do not remove examples, replace model files, or change workflows without Christoph’s agreement.

Christoph confirmed on 2026-12-16 that the program icon and shared completion sound should not receive separate licence documentation, in line with his other projects. Preserve both assets unchanged.

## Development builds

Record intermediate cleanup and development milestones as source commits on the shared development branch. Build and upload only the finished, agreed version. An intermediate Windows package or additional CI build requires an explicit request for that package.

## Branch policy

- Keep `main` at the current published version. Use one shared `development/<version>` branch for the next version and, only when needed, at most one `maintenance/<version>` branch per older version still being maintained.
- Before starting work, identify the existing branch for the intended version and verify its source state. Reuse it even if it has an older name. If the correct branch is unclear, ask Christoph before creating another one.
- Commit individual fixes, documentation and help changes on the appropriate version branch. Run tests, package checks and releases from that same branch or its exact commit. Do not create separate branches for these tasks.
- Leave historical and completed test branches untouched. Present cleanup candidates and obtain Christoph's explicit approval before deleting any branch.

## Release notes

Keep layout, focus, scrollbar appearance and verification details out of public release notes.

Compare against the previous public release, including published updates to it. Describe what people can now do and which visible problems were fixed, in German first and English second, in the same file, docs/releases/<version>.md. Use this file for the public release description. Record workflow parameters, tile sizes and individual preset settings in the technical documentation. Keep those details out of release notes unless Christoph explicitly requests them.

Review each item in both languages before publishing or updating a release. Keep it only if it helps someone choose a package, decide whether to update, install or use the program, or understand a visible change. Describe the result in concrete terms. For example, say that interrupted model downloads can resume. Leave out descriptions of the downloader and its certificate checks.

Unless Christoph explicitly requests them, keep bundled script names, processing internals, CPU/GPU task allocation, logging, signing details, cosmetic changes and build or test reports in technical documentation. Keep practical requirements, limitations, necessary steps, required notices and warnings about changes to settings or possible data loss. Omit vague maintenance summaries and repeated explanations of the download table.

Keep download links and checksums together in the download section. Verify any package source link against the build records for the published files, including after package replacements. Correct outdated links and remove duplicate references. When editing the wording alone, leave release files, checksums and tags unchanged.

## Native package checks before release

Run the packaged application on every offered operating system and architecture. The first visible window must have its final geometry and controls. Use the existing release workflow to stage final archives, test them on native desktops and publish those same bytes only after every check succeeds. Apply this dependency to new release and package replacement workflows as well.
Check both the default and custom system prompt in the packaged assistant. The selected row must display the gold checkmark and the previous row must clear it.

## Package contents

Apply section “Paketinhalt und Bereinigung” of the pinned shared standard to every test build, update and release. Run the package checks on staging and on the finished archive. Review each new dependency, model and path with its consumer. Keep development tools, comparisons and backups outside the delivery. Do not refresh the allowlist automatically, remove user data or infer permission to publish from passing tests.
