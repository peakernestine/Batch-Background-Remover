import sys,time,tempfile

from pathlib import Path
from PIL import Image
import engine,app
from engine import Batch,DEFAULT
def wait(b):
    for _ in range(300):
        if not b.busy:break
        time.sleep(.02)
    assert not b.busy and not b.error,(b.state,b.error)
def mock(im):
    time.sleep(.12)
    return im
with tempfile.TemporaryDirectory() as root:
    p=Path(root)
    engine.SAVE=app.SAVE=p/'state.json'
    src=p/'src';dst=p/'dst';src.mkdir();dst.mkdir()
    for name in ['a.jpg','a.png','b.png','c.png']:
        Image.new('RGB',(80,40),'orange').save(src/name)
    (src/'x.png').write_text('bad')
    (dst/'b.png').write_text('user file')
    b=app.batch;bridge=app.Bridge();b.model=lambda:mock
    b.select([src]);b.select([dst],True)
    c=dict(DEFAULT,width=400)
    bridge.command('start',c)
    time.sleep(.06);bridge.command('pause')
    wait(b)
    assert b.state=='Paused' and b.done==1 and app.saved()
    assert bridge.photo(0,'aligned') and bridge.photo(0,'result')
    b.reset();bridge.command('restore');wait(b)
    assert (b.done,b.failed)==(4,1) and b.state=='Completed'
    assert len(bridge.snapshot('failed')['rows'])==1
    assert (dst/'b.png').read_text()=='user file'
    assert Image.open(dst/'a.jpg.png').size==(400,400)
    assert Image.open(dst/'a.jpg.png').getbbox()==(40,120,360,280)
    Image.new('RGB',(100,100),'blue').save(src/'x.png')
    bridge.command('retry',c);wait(b)
    assert (b.done,b.failed)==(5,0)
    assert len((dst/'failed-images.csv').read_text().splitlines())==1
    b.reset();b.select([src]);b.select([src/'sub'],True)
    bridge.command('start',c);assert 'non-nested' in b.error
    print('PASS pause, resume from disk, aligned preview, duplicate names, file protection, centering, retry, reports, validation')
