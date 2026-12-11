# Dreamhild desktop conventions

Before editing desktop controls, compare StereoFine's DESIGN_STANDARD_STEREOTOOLS.txt with the working RestoRenate implementation at v1.5 (theme.py, comparison.py, preload_models.py and app.py). Preserve the requested Dreamhild workflow and direct controls without a separate menu bar. Check the actual Windows build, including the compact layout, rather than relying on a screenshot of the reference app.

Use the shared checkbox() and set_control_state() for every checkbox, including modal dialogs. The original ready.wav plays automatically after successful image processing. Downloads, cancellation and errors are silent. The output folder has a read-only path and “Auswählen …”. Do not add a sound preference, an output-folder opener or an external result viewer.

Follow the reference for focus, zoom, panning, result navigation and separate input/output folder memory. Update the actual controls, F1 help and Windows GUI checks together. Keep the portable onedir, windowed EXE as the application's entry point.

Keep positive and negative prompt editors usable during rendering. Capture both strings before launching the worker. A click outside the active editor releases text focus as in RestoRenate. Test both while a job is running.
