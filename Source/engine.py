"""Batch Studio v1.0 processing, with resumable jobs and preview data."""
import base64, csv, io, json, os, sqlite3, threading, time
from pathlib import Path
from functools import lru_cache
from tempfile import NamedTemporaryFile
from PIL import Image, ImageOps

EXT = {'.jpg','.jpeg','.png','.webp','.bmp','.tif','.tiff'}
DEFAULT = dict(width=2000, pad=10, ratio='1:1', bg='Transparent', device='Auto')
COLORS = {'Transparent':(0,0,0,0),'White':(255,255,255,255),'Black':(0,0,0,255)}
SAVE = Path.home()/'.batch-studio-v1'/'resume.json'

def dimensions(cfg):
    w, p = int(cfg['width']), float(cfg['pad'])/100
    a,b = map(int,cfg['ratio'].split(':'))
    h = round(w*b/a)
    if not (1<=w<=12000 and 1<=h<=12000 and 0<=p<.5 and cfg['bg'] in COLORS):
        raise ValueError('Use 1–12,000 px per dimension and 0–49% padding.')
    return w,h,p

def render(src,out,cfg,remove):
    w,h,p = dimensions(cfg)
    with Image.open(src) as original:
        im = ImageOps.exif_transpose(original).convert('RGBA')
    cut = remove(im).convert('RGBA')
    bbox = cut.getchannel('A').point(lambda x:255 if x>12 else 0).getbbox()
    if not bbox:
        raise ValueError('No foreground detected')
    cut = cut.crop(bbox)
    scale = min(w*(1-2*p)/cut.width,h*(1-2*p)/cut.height)
    cut = cut.resize((max(1,round(cut.width*scale)),max(1,round(cut.height*scale))), Image.Resampling.LANCZOS)
    canvas = Image.new('RGBA',(w,h),COLORS[cfg['bg']])
    canvas.alpha_composite(cut,((w-cut.width)//2,(h-cut.height)//2))
    out.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(dir=out.parent,delete=False) as temp:
        tmp = Path(temp.name)
    try:
        canvas.save(tmp,format='PNG')
        os.replace(tmp,out)
    finally:
        tmp.unlink(missing_ok=True)
    return json.dumps([bbox,w,h,cut.width,cut.height])

@lru_cache(maxsize=6)
def picture(path,stamp,size,align=None):
    with Image.open(path) as img:
        dims = ' × '.join(map(str,img.size))
        if align:
            (x,y,r,b),w,h,cw,ch = json.loads(align)
            original = ImageOps.exif_transpose(img).convert('RGBA')
            sx,sy = (r-x)/cw,(b-y)/ch
            scale = min(size/w,size/h,1)
            img = original.transform((round(w*scale),round(h*scale)), Image.Transform.AFFINE,
                (sx/scale,0,x-((w-cw)//2)*sx,0,sy/scale,y-((h-ch)//2)*sy),Image.Resampling.BICUBIC)
        img.draft('RGB',(size,size))
        img.thumbnail((size,size))
        buf = io.BytesIO()
        ImageOps.exif_transpose(img).convert('RGBA').save(buf,'PNG')
        return dict(url='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode(),dims=dims)

def save_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data))
    tmp.replace(path)

class Batch:
    def __init__(self):
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.session = None
        self.device = 'CPU'
        self.variant = None
        self.reset()

    def reset(self):
        self.state, self.cfg = 'Ready', DEFAULT.copy()
        self.src = self.dst = None
        self.selection = []
        self.files, self.rows, self.order = [], [], []
        self.elapsed = self.started = self.size = self.done = self.failed = 0
        self.message = self.error = ''
        self.busy = False
        self.current = None

    def select(self,paths,output=False):
        paths = [Path(p).resolve() for p in paths]
        if output:
            self.dst = paths[0]
            return
        folder = len(paths)==1 and paths[0].is_dir()
        root = paths[0] if folder else Path(os.path.commonpath([p.parent for p in paths]))
        files = sorted({p for path in paths for p in (path.rglob('*') if path.is_dir() else [path])
                        if p.suffix.lower() in EXT and p.is_file() and not p.is_symlink()})
        if not files:
            raise ValueError('No supported images found in this selection.')
        size = sum(p.stat().st_size for p in files)
        self.src, self.files, self.size = root, files, size
        self.selection = list(map(str,paths))
        self.order, self.rows = [], []

    def checkpoint(self):
        save_json(SAVE,dict(paths=self.selection,dst=str(self.dst),cfg=self.cfg,
                  name=self.src.name,count=len(self.files),processed=self.done+self.failed,
                  elapsed=self.seconds(),when=time.time()))

    def seconds(self):
        return self.elapsed + (time.monotonic()-self.started if self.started else 0)

    def prepare(self,db,continuing):
        src,dst = self.src,self.dst
        w,h,p = dimensions(self.cfg)
        marker = dst/'.batch-studio-settings.json'
        variant = 'birefnet-general-lite' if self.cfg['device']=='Lite' else 'birefnet-general'
        settings = [str(src),w,h,p,self.cfg['bg'],variant]
        if marker.exists():
            old = json.loads(marker.read_text())
            if old!=settings and not (continuing and old[0]==str(src)):
                raise ValueError('Different input or settings detected. Choose another output folder.')
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE IF NOT EXISTS jobs (key TEXT PRIMARY KEY, state TEXT, error TEXT)')
        records = {k:(s,e) for k,s,e in db.execute('SELECT key,state,error FROM jobs')}
        db.execute('CREATE TABLE IF NOT EXISTS alignment (key TEXT PRIMARY KEY, data TEXT)')
        alignment = dict(db.execute('SELECT key,data FROM alignment'))
        failures = {json.loads(k)[0] for k,(s,e) in records.items() if s=='failed'}
        known = {json.loads(k)[3]:json.loads(k)[0] for k in records}
        groups = {}
        for f in self.files:
            groups.setdefault(str(f.relative_to(src).with_suffix('.png')).casefold(),[]).append(f)
        rows,used = [],set()
        for f in self.files:
            rel = f.relative_to(src)
            out = rel.with_suffix('.png')
            if len(groups[str(out).casefold()])>1:
                out = rel.with_name(rel.name+'.png')
            base,n = out,1
            while str(out).casefold() in used or (dst/out).exists() and known.get(str(out))!=str(rel):
                out = base.with_name(base.stem+f'_{n}.png')
                n += 1
            used.add(str(out).casefold())
            st = f.stat()
            key = json.dumps([str(rel),st.st_size,st.st_mtime_ns,str(out)])
            status,error = records.get(key,('pending',''))
            if status=='pending' and str(rel) in failures:
                status = 'failed'
            if status=='done' and not (dst/out).is_file():
                status = 'pending'
            rows.append(dict(align=alignment.get(key),name=str(rel),out=str(out),key=key,status=status,info=error or '',size=st.st_size))
        save_json(marker,settings)
        with self.lock:
            self.rows = rows
            self.order = [i for i,r in enumerate(rows) if r['status']!='pending'][::-1]
            self.done = sum(r['status']=='done' for r in rows)
            self.failed = sum(r['status']=='failed' for r in rows)

    def model(self):
        import onnxruntime as ort
        from rembg import remove
        from rembg.sessions.birefnet_general import BiRefNetSessionGeneral
        cuda = 'CUDAExecutionProvider' in ort.get_available_providers()
        if self.cfg['device']=='CUDA' and not cuda:
            raise ValueError('CUDA unavailable. Select Auto or CPU.')
        device = 'CUDA' if cuda and self.cfg['device']!='CPU' else 'CPU'
        variant = 'birefnet-general'
        factory = BiRefNetSessionGeneral
        if self.cfg['device']=='Lite':
            from rembg.sessions.birefnet_general_lite import BiRefNetSessionGeneralLite
            factory = BiRefNetSessionGeneralLite
            device,variant = 'CPU','birefnet-general-lite'
        if self.session is None or self.device!=device or self.variant!=variant:
            providers = (['CUDAExecutionProvider'] if device=='CUDA' else [])+['CPUExecutionProvider']
            options = ort.SessionOptions()
            options.intra_op_num_threads = min(2,os.cpu_count() or 1)
            options.add_session_config_entry('session.disable_prepacking','1')
            options.enable_cpu_mem_arena = False
            options.enable_mem_pattern = False
            options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
            self.session = None
            model = factory(variant,options)
            self.variant = variant
            if model.inner_session.get_providers()!=providers:
                model.inner_session.set_providers(providers)
            self.session = model
            self.device = device
        return lambda im: remove(im,session=self.session)

    def launch(self,cfg,retry=False):
        if self.busy:
            return
        dimensions(cfg)
        src,dst = self.src,self.dst
        if not src or not dst or not self.files:
            raise ValueError('Choose input and output first.')
        if src==dst or src in dst.parents or dst in src.parents:
            raise ValueError('Choose separate, non-nested input and output folders.')
        previous = self.state
        self.busy = True
        self.stop.clear()
        self.cfg = cfg.copy()
        self.state,self.message,self.error = 'Processing','Checking files…',''
        threading.Thread(target=self.run,args=(previous,retry),daemon=False).start()

    def run(self,previous,retry):
        db = None
        prepared = False
        try:
            self.dst.mkdir(exist_ok=True,parents=True)
            db = sqlite3.connect(self.dst/'.batch-studio.sqlite3')
            self.prepare(db,previous!='Ready')
            prepared = True
            self.checkpoint()
            todo = [i for i,r in enumerate(self.rows) if r['status']==('failed' if retry else 'pending')]
            if previous=='Ready' and not retry:
                todo.extend(i for i,r in enumerate(self.rows) if r['status']=='failed')
            if todo:
                self.message = 'Loading BiRefNet · First use downloads the model…'
                remove = self.model()
                self.started = time.monotonic()
                self.message = ''
                for i in todo:
                    if self.stop.is_set():
                        break
                    row = self.rows[i]
                    self.current = i
                    t = time.monotonic()
                    try:
                        out = self.dst/row['out']
                        if self.dst not in out.resolve().parents:
                            raise ValueError('Unsafe output path')
                        row['align'] = render(self.files[i],out,self.cfg,remove)
                        db.execute('INSERT OR REPLACE INTO alignment VALUES (?,?)',(row['key'],row['align']))
                        status,error = 'done',''
                    except Exception as exc:
                        status,error = 'failed',str(exc)
                    duration = time.monotonic()-t
                    db.execute('INSERT OR REPLACE INTO jobs VALUES (?,?,?)',(row['key'],status,error))
                    db.commit()
                    with self.lock:
                        self.failed += int(status=='failed')-int(row['status']=='failed')
                        self.done += int(status=='done')
                        row.update(status=status,info=error or f'{duration:.2f} s')
                        self.order.append(i)
                        self.current = None
                    if len(self.order)%20==0:
                        self.checkpoint()
            self.elapsed,self.started = self.seconds(),0
            self.reports()
            if self.done+self.failed<len(self.files):
                self.checkpoint()
                self.state = 'Paused'
            else:
                SAVE.unlink(missing_ok=True)
                self.state = 'Completed'
        except Exception as exc:
            self.error = str(exc)
            self.state = ('Paused' if self.done or self.failed else 'Ready') if prepared else previous
        finally:
            if db:
                db.close()
            self.elapsed,self.started = self.seconds(),0
            self.current,self.message,self.busy = None,'',False

    def reports(self):
        for name in ['failed-images.csv','_batch_log.csv']:
            with (self.dst/name).open('w',newline='',encoding='utf-8') as file:
                writer = csv.writer(file)
                failed = name.startswith('failed')
                writer.writerow(['Source','Error'] if failed else ['Source','Status','Detail','Output'])
                for r in self.rows:
                    if failed and r['status']!='failed':
                        continue
                    fields = [r['name'],r['info']] if failed else [r[k] for k in ('name','status','info','out')]
                    writer.writerow(["'"+x if x.startswith(('=','+','-','@')) else x for x in fields])
