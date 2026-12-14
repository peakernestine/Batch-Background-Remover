from pathlib import Path
import sys, os
import PyInstaller.__main__
base = Path(__file__).resolve().parent
src = base/'Source'
os.chdir(base)
args = ['--name','Batch Studio','--onedir','--noconfirm','--clean','--noupx',
        '--add-data',str(src/'ui')+os.pathsep+'ui','--collect-data','webview',
        '--collect-data','jsonschema_specifications','--collect-data','certifi',
        '--collect-all','pymatting','--collect-all','rembg',
        '--hidden-import','PIL.PngImagePlugin',
        '--exclude-module','tkinter','--exclude-module','matplotlib','--exclude-module','IPython']
if sys.platform == 'darwin':
    args += ['--windowed','--icon',str(base/'BatchStudio.icns'),
             '--osx-bundle-identifier','design.batchstudio.desktop',
             '--hidden-import','webview.platforms.cocoa','--hidden-import','AppKit',
             '--hidden-import','Foundation','--hidden-import','WebKit','--hidden-import','Quartz',
             '--hidden-import','Security','--hidden-import','UniformTypeIdentifiers']
PyInstaller.__main__.run(args+[str(src/'app.py')])
