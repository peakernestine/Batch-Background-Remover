"""Native desktop shell. The local view only receives user-selected file indices."""
import json, os, subprocess, sys, threading, time
from pathlib import Path
if getattr(sys, 'frozen', False):
    import multiprocessing
    multiprocessing.freeze_support()
    cache = Path.home()/'.batch-studio-v1'/'jit'
    cache.mkdir(parents=True,exist_ok=True)
    os.environ.setdefault('NUMBA_CACHE_DIR',str(cache))
    if sys.stderr is None or sys.stdout is None:
        sys.stdout = sys.stderr = (cache.parent/'desktop.log').open('a', buffering=1)
import webview
from webview.dom import DOMEventHandler
from engine import Batch, picture, SAVE

batch = Batch()
window = None
closing = False

def saved():
    try:
        return json.loads(SAVE.read_text())
    except (OSError, ValueError):
        return None

def short(path):
    if not path:
        return ''
    return str(path).replace(str(Path.home()),'~',1)

def select(paths,output=False):
    if batch.busy or batch.state!='Ready':
        return
    batch.busy = True
    batch.message = 'Scanning files…'
    try:
        batch.select(paths,output)
        batch.error = ''
    except Exception as exc:
        batch.error = str(exc)
    finally:
        batch.busy,batch.message = False,''

class Bridge:
    def choose(self,kind):
        if kind=='files':
            paths = window.create_file_dialog(webview.FileDialog.OPEN,allow_multiple=True,
                file_types=('Images (*.png;*.jpg;*.jpeg;*.bmp;*.webp;*.tif;*.tiff)',))
        else:
            paths = window.create_file_dialog(webview.FileDialog.FOLDER)
        if paths:
            select(paths,kind=='output')

    def command(self,action,cfg=None):
        if action=='pause':
            batch.stop.set()
            return
        if action=='open' and batch.dst and batch.dst.is_dir():
            if os.name=='nt':
                os.startfile(str(batch.dst))
            else:
                subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(batch.dst)])
            return
        if action in ('destroy','minimize','toggle_fullscreen'):
            getattr(window,action)()
            return
        if action=='clear':
            batch.error = ''
        if batch.busy:
            return
        try:
            if action=='new':
                batch.reset()
            elif action=='dismiss':
                SAVE.unlink(missing_ok=True)
            elif action=='restore':
                data = saved()
                if not data or not Path(data['dst']).is_dir():
                    raise ValueError('Reconnect the saved output drive and try again.')
                select(data['paths'])
                if batch.error:
                    return
                batch.dst = Path(data['dst'])
                batch.elapsed = data['elapsed']
                batch.cfg = data['cfg']
                batch.launch(batch.cfg)
            elif action in ('start','retry'):
                batch.launch(cfg,action=='retry')
        except Exception as exc:
            batch.error = str(exc)

    def photo(self,index,kind):
        try:
            i = int(index)
            f = batch.files[i]
            if kind=='result':
                if batch.rows[i]['status']!='done':
                    return None
                f = batch.dst/batch.rows[i]['out']
            align = None
            if kind=='aligned' and i<len(batch.rows):
                align = batch.rows[i].get('align')
            return picture(f,f.stat().st_mtime_ns,72 if kind=='thumb' else 1600,align)
        except Exception:
            return None

    def snapshot(self,mode='all',query=''):
        b = batch
        with b.lock:
            total = len(b.files)
            last = b.current
            rows = []
            preview = None
            if b.rows:
                import itertools
                seen = set()
                for i in itertools.chain([last],reversed(b.order),range(len(b.rows))):
                    if i is None or i in seen:
                        continue
                    seen.add(i)
                    r = b.rows[i]
                    if preview is None and r['status']=='done':
                        preview = dict(i=i,name=r['name'])
                    status = 'processing' if i==last else r['status']
                    if (mode=='all' or mode==status or mode=='pending' and status=='processing') and query.lower() in r['name'].lower() and len(rows)<200:
                        rows.append(dict(i=i,name=r['name'],size=r['size'],status=status,info=r['info']))
                    if len(rows)==200 and (preview or not b.done):
                        break
            restore = saved() if b.state=='Ready' else None
            return dict(state=b.state,src=short(b.src),dst=short(b.dst),name=b.src.name if b.src else 'New batch',
                count=total,done=b.done,failed=b.failed,size=b.size,elapsed=b.seconds(),busy=b.busy,
                device=b.device,loaded=b.session is not None,error=b.error,rows=rows,preview=preview,
                cfg=b.cfg,restore=restore,message=('Pausing after the current image…' if b.busy and b.stop.is_set() else b.message))

def bind():
    window.events.loaded.wait()
    def drop(event):
        paths = [f.get('pywebviewFullPath') for f in event['dataTransfer']['files']]
        if any(paths):
            select([p for p in paths if p])
        else:
            batch.error = 'Use Choose folder or Select images to open these files.'
    window.dom.document.events.drop += DOMEventHandler(drop, True, True)

def on_close():
    global closing
    if batch.busy:
        if not closing:
            closing = True
            batch.stop.set()
            def finish():
                while batch.busy:
                    time.sleep(.2)
                window.destroy()
            threading.Thread(target=finish,daemon=True).start()
        return False

if __name__=='__main__':
    if '--verify-bundle' in sys.argv:
        from rembg import remove
        from rembg.sessions.birefnet_general_lite import BiRefNetSessionGeneralLite
        import onnxruntime, numpy, cv2
        if sys.platform == 'darwin':
            from webview.platforms import cocoa
        for name in ('index.html','app.js','style.css','assets/geist.ttf','assets/cloud.svg'):
            if not (Path(__file__).parent/'ui'/name).is_file():
                raise RuntimeError('Missing interface file: '+name)
        if 'CPUExecutionProvider' not in onnxruntime.get_available_providers():
            raise RuntimeError('Missing CPU engine')
        print('Bundle check passed')
        sys.exit(0)
    screen = webview.screens[0]
    window = webview.create_window('Batch Studio',str(Path(__file__).parent.resolve()/'ui/index.html'),
        js_api=Bridge(),width=min(1440,max(1000,screen.width-40)),height=min(900,max(680,screen.height-90)),min_size=(1000,680),frameless=True,
        easy_drag=False,background_color='#0a0a0d')
    window.events.closing += on_close
    webview.start(bind,http_server=True)
