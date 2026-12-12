"""Disposable real HTTPS receiver core, with no shell integration or access to real profiles."""
import contextlib, hashlib, io, json, os, pathlib, random, shutil, socket, ssl, subprocess, tempfile, threading, time, uuid
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
from PIL import Image, ImageDraw, ImageOps, ImageChops, ImageStat
import requests

ROOT=pathlib.Path(__file__).resolve().parents[2]
ART=pathlib.Path(os.environ.get('PASTEBOUND_LAB_EVIDENCE',ROOT/'docs/engineering/evidence'))
ART.mkdir(parents=True,exist_ok=True)
def dump(name, obj):
    out=ART/(name+'.json')
    tmp=out.with_suffix('.partial')
    tmp.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf8')
    for delay in (0,.02,.04,.08,.16,.32,.4):
        if delay:time.sleep(delay)
        try:
            tmp.replace(out)
            return
        except PermissionError:
            if delay==.4:raise

def check(value,why):
    if not value:raise AssertionError(why)
def until(fn,seconds=6):
    end=time.monotonic()+seconds
    while True:
        value=fn()
        if value:return value
        if time.monotonic()>end:raise AssertionError('State wait timed out')
        time.sleep(.016)
def fixture(w=640,h=480,fmt='PNG',orientation=None,alpha=False,seed=321,quality=92,**kw):
    # Synthetic gradients, asymmetric corner markers and deterministic texture.
    rng=random.Random(seed)
    small=(max(1,w//4),max(1,h//4))
    img=Image.frombytes('RGB',small,rng.randbytes(small[0]*small[1]*3)).resize((w,h),Image.Resampling.BILINEAR)
    d=ImageDraw.Draw(img)
    for (x,y),color in zip([(0,0),(w*3//4,0),(0,h*3//4),(w*3//4,h*3//4)],['red','green','blue','yellow']):
        d.rectangle((x,y,x+w//4,y+h//4),color)
    if alpha:img.putalpha(Image.linear_gradient('L').resize((w,h)))
    if orientation:
        exif=Image.Exif();exif[274]=orientation;kw['exif']=exif
    out=io.BytesIO();img.save(out,fmt,quality=quality,**kw)
    return out.getvalue()
def free_port():
    for _ in range(80):
        port=random.randrange(49001,64000)
        with socket.socket() as s,socket.socket() as t:
            try:s.bind(('127.0.0.1',port));t.bind(('127.0.0.1',port+1));return port
            except OSError:pass
    raise RuntimeError('No test port')
def sha(b):return hashlib.sha256(b).hexdigest()
def headers(body,name,hashvalue=None):
    return {'X-Pastebound':'1','X-Photo-SHA256':hashvalue or sha(body),'X-Photo-Name':name,'Content-Type':'application/octet-stream'}

class Receiver:
    def __init__(self,version):
        self.dll=ROOT/'.work/engineering'/('lab-'+version)/'Lab.dll'
        check(self.dll.is_file(),'Build Lab.dll first')
        self.proc=None
        self.port=free_port()
        self.home=pathlib.Path(tempfile.gettempdir())/('PasteboundLab-'+uuid.uuid4().hex)
        self.home.mkdir();(self.home/'.disposable').touch()
        self.profile=self.home/'profile';self.inbox=self.profile/'received';self.incoming=self.profile/'incoming'
        self.pictures=self.home/'export';self.cert=self.home/'test.pem'
        self.origin=f'https://127.0.0.1:{self.port}'
        self.lock=threading.Lock()
        self.session=self.client()
    def client(self):
        s=requests.Session();s.verify=str(self.cert);s.trust_env=False
        return s
    def start(self):
        check(self.proc is None,'Already running')
        self.proc=subprocess.Popen([str(pathlib.Path(os.environ['DOTNET_ROOT'])/'dotnet.exe'),str(self.dll),self.home.name,str(self.port)],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf8',
            creationflags=subprocess.CREATE_NO_WINDOW,cwd=self.home)
        data=self.read()
        check(data.get('ready'),'No ready signal')
        import base64
        raw=base64.b64decode(data['root'])
        if not self.cert.exists():self.cert.write_text(ssl.DER_cert_to_PEM_cert(raw))
        self.root_hash=sha(raw)
    def read(self):
        def timeout():
            if self.proc and self.proc.poll() is None:self.proc.kill()
        timer=threading.Timer(45,timeout);timer.start()
        try:
            line=self.proc.stdout.readline()
            check(line,'Worker exited without response')
            return json.loads(line)
        finally:timer.cancel()
    def cmd(self,text):
        with self.lock:
            self.proc.stdin.write(text+'\n');self.proc.stdin.flush()
            return self.read()
    def stop(self,kill=False):
        if not self.proc:return
        p=self.proc
        try:
            if p.poll() is None:
                if kill:p.kill()
                else:p.stdin.close()
                try:p.wait(12)
                except subprocess.TimeoutExpired:p.kill();p.wait();raise
                if not kill:check(p.returncode==0,'Unclean stop')
        finally:
            p.stdout.close();p.stdin.close();self.proc=None
            self.session.adapters['https://'].close()
    def restart(self,kill=False):self.stop(kill);self.start()
    def pair(self,client=None,name='Synthetic',shortcut=False):
        c=client or self.session
        invite=self.cmd('pair')['invite']
        res=c.post(self.origin+'/api/pair',json={'invite':invite,'name':name},
            headers={'X-Pastebound':'1',**({'X-Pastebound-Client':'shortcut'} if shortcut else {})},timeout=10)
        check(res.status_code==200,'Pair failed')
        return res.json()
    def post(self,body,id=None,name='Sample.png',client=None,digest=None):
        id=id or str(uuid.uuid4());c=client or self.session
        res=c.post(self.origin+'/api/photos/'+id,headers=headers(body,name,digest),data=body,timeout=25)
        if res.ok:
            info=res.json()
            check(info['status']=='received' and info['id']==id and info['bytes']==len(body) and info['sha256']==sha(body),'Mismatched receipt')
        return res
    def send(self,*args,**kw):
        response=self.post(*args,**kw);check(response.status_code==200,'Unexpected status '+str(response.status_code))
        return response.json()
    def items(self):return [json.loads(p.read_bytes()) for p in self.inbox.glob('*/receipt.json')]
    def path(self,r):return self.inbox/r['key']/('original.'+r['format'])
    def partial(self,body,id,take=256):
        sock=ssl.create_default_context(cafile=str(self.cert)).wrap_socket(
            socket.create_connection(('127.0.0.1',self.port),timeout=15),server_hostname='127.0.0.1')
        data=f'POST /api/photos/{id} HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\nConnection: close\r\nContent-Length: {len(body)}\r\nCookie: __Host-pastebound={self.session.cookies["__Host-pastebound"]}\r\n'
        data+=''.join(f'{k}: {v}\r\n' for k,v in headers(body,'Fixture.png').items())+'\r\n'
        sock.sendall(data.encode()+body[:take]);return sock
    def close(self):
        try:self.stop()
        finally:
            self.session.close()
            check(self.home.parent==pathlib.Path(tempfile.gettempdir()) and (self.home/'.disposable').is_file(),'Lab cleanup guard')
            for n in range(8):
                try:shutil.rmtree(self.home);break
                except OSError:
                    if n==7:raise
                    time.sleep(.2)
@contextlib.contextmanager
def receiver(version,paired=True):
    r=Receiver(version)
    try:
        r.start()
        if paired:r.pair()
        yield r
    finally:r.close()
