BATCH STUDIO 1.0    /    Mac app builder

This download contains source and a builder, not a prebuilt Mac app.
It uses the same Figma interface and v1 background-removal workflow.
Your existing Batch Studio folder can stay where it is. Both versions
share the same per-user resume state. Close the original app before use.

ONE-TIME SETUP
1. Extract the ZIP. Keep all its files together.
2. Open Terminal. Type bash followed by a space, drag Build.command
   from the extracted folder into Terminal, then press Return.
3. After the checks pass, Finder reveals Batch Studio.app in your own
   Applications folder (~/Applications). Drag it to the Dock for easy use.

Use a Mac with macOS 13 or newer, Python 3.11 or 3.12, an internet
connection and several GB of free space for the temporary build.
The builder installs dependencies in a temporary environment. It packages
Python, the processing libraries and interface into the app. It leaves
your working installation intact. No administrator access is requested.
The app is built locally for the architecture of the selected Python.
The app is not Apple-notarized or signed with a Developer ID. The builder
checks the local bundle signature and required imports before installing.

First use of a model may require a separate download. Try CPU · BiRefNet
Lite first if memory is limited. Do not run two copies on the same job.

If installation fails, check Build.log in the extracted folder. For a
runtime failure also check ~/.batch-studio-v1/desktop.log if present.
You can still use your original Batch Studio folder.

Validation here covered the Linux packaging path. The .app build,
installation, macOS dialogs and Finder launch require a Mac.
