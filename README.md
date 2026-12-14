# Batch Studio

A local desktop app for batch background removal with BiRefNet. Select folders or individual images, adjust the output size and padding, and compare the original with the PNG result. You can pause a job, resume it later, or retry failed images.

## Run from source on macOS

Use macOS 13 or later with Python 3.11 or 3.12. From the repository root run

```bash
bash Source/Launch.command
```

The launcher creates an isolated environment on first use. Initial dependency installation and the first download of each model require internet access. Choose **CPU · BiRefNet Lite** for lower memory use.

## Build the Mac app

```bash
bash Build.command
```

The builder uses a temporary environment and installs the local app in your personal Applications folder. See [build instructions](README.txt) and the [processing guide](Source/README.txt).

## Check the workflow

After the first source launch, run

```bash
Source/.studio/bin/python Source/test_workflow.py
```

The test uses a stand-in for foreground extraction and temporary files. It checks saved progress, alignment, output naming, retries and reports without downloading a model.

The interface includes Geist and Geist Mono. Their licenses are in [the assets folder](Source/ui/assets).
