BATCH STUDIO v1.0   /   Mac desktop UI update
Based on the original Batch-Studio.zip. Keep the extracted folder together.

START
Use macOS 13 or later with Python 3.11 (recommended) or 3.12.
Extract the ZIP and double-click Launch.command. If Finder cannot launch
the script, open Terminal, type cd and a space, drag the extracted folder
into Terminal, press Return, then run

    bash Launch.command

The launcher sets up .studio inside this folder, separate from other
installations. The first setup and first use of each model require internet.
Allow the initial model download to finish. Subsequent processing is local.
To run manually in an isolated Python 3.11 environment, install with
python -m pip install -r requirements.txt and then run python app.py.

WORKFLOW
1. Drop a folder or images on Ready, or use Choose folder / Select images.
2. Select a separate output folder outside the input tree. Prefer an empty
   folder. For individual files, the input root is their shared parent.
3. Choose dimensions, padding per side and background. Auto uses CPU on
   Mac. The standard model is BiRefNet General (~973 MB download).
   CPU · BiRefNet Lite (~224 MB) is recommended for lower memory use.
   CUDA requires a separate compatible GPU runtime and is not for macOS.
4. Start. Pause takes effect after the current file. Adjust settings while
   paused to change only subsequent exports. New batch returns to setup.
   The resume banner remembers the most recent unfinished batch. Starting
   another replaces that shortcut. To resume an older batch, reselect its
   source, destination and last settings. Existing v1 job records are read.
5. Click an activity row to pin a preview. Click again or press Escape to
   follow the latest result. Split aligns the original with newly exported
   results. Side by side uses the uncropped source. Previews are sampled
   up to 1600 px. The PNG itself uses the dimensions you selected.
6. Retry failed runs after processing stops. Check failed-images.csv and
   _batch_log.csv in the output folder. Keep hidden database/settings files
   for resume. Do not run two batches in the same output folder at once.

This edition keeps the v1 background removal workflow. It does not include
v3 watermark tools. The Figma sample names, counts, hardware indicators and
resume banner are populated from actual jobs. No Apple MPS acceleration is
claimed. The UI uses local Geist fonts (licenses in ui/assets) and icons
from the supplied Figma design. Python source is included.

VALIDATION
The four UI states were rendered in Chromium with sample data. Linux CPU
testing covered BiRefNet Lite and an invalid image. The full model loaded
but the test environment terminated inference. Native macOS launch, drag
and drop and file dialogs still need verification on a Mac.

The included test_workflow.py exercises the queue and export pipeline with
a stand-in foreground function in a temporary folder. Run it with
.studio/bin/python test_workflow.py after setup.
