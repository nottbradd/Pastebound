"""Desktop acceptance support for the published Opal candidate. Disposable profiles only."""
import windows_support as w
M1=w.EXE
w.EXE=w.ROOT/'dist/Pastebound-M1.5-win-x64/Pastebound.exe'
w.EVIDENCE=w.ROOT/'docs/m1.5/evidence'
w.EVIDENCE.mkdir(exist_ok=True,parents=True)
from windows_support import *
from desktop_actions import Paint, shortcut
import contextlib, uuid, win32api, threading
from PIL import ImageGrab
PNG=(ROOT/'tests/fixtures/astronaut.png').read_bytes()
WORK=win32api.GetMonitorInfo(win32api.MonitorFromPoint((0,0)))['Work']
fg=win32gui.GetForegroundWindow
popup_title='Pastebound · New photo'

class Trial(Receiver):
    def main(self):return app_window(self.proc.pid,'Pastebound')
    def pop(self):return app_window(self.proc.pid,popup_title)
    def wait(self):
        def check():
            try:return self.s.get(self.origin+'/api/device',timeout=2).ok
            except requests.RequestException:return False
        eventually(check,15)
    def restart(self,exe=EXE,**settings):
        self.stop()
        if settings:(self.profile/'notifications.json').write_text(json.dumps(settings))
        self.args[0]=str(exe);self.start();self.wait()
    def pair(self):
        url,_=self.qr()
        self.s=requests.Session();self.s.verify=str(self.cert);self.s.trust_env=False
        self.s.post(self.origin+'/api/pair',json={'invite':parse_qs(urlsplit(url).fragment)['pair'][0],'name':'iPhone 11'},headers={'X-Pastebound':'1'},timeout=5).raise_for_status()
        return url
    def send(self,name='Studio.png',data=PNG,id=None,digest=None):
        id=id or str(uuid.uuid4());digest=digest or hashlib.sha256(data).hexdigest()
        headers={'X-Pastebound':'1','X-Photo-SHA256':digest,'X-Photo-Name':name,'Content-Type':'image/png' if name.endswith('.png') else 'image/jpeg'}
        res=self.s.post(self.origin+'/api/photos/'+id,data=data,headers=headers,timeout=12)
        assert res.ok,(res.status_code,res.text)
        assert res.json()['id']==id and res.json()['sha256']==digest
        return next(a for a in self.items() if a['id']==id)
    def log(self):
        p=self.profile/'receiver.log'
        if p.exists():print(p.read_text()[-600:])
        wins=[]
        win32gui.EnumWindows(lambda h,_:wins.append((win32gui.GetClassName(h),win32gui.GetWindowText(h))) if win32process.GetWindowThreadProcessId(h)[1]==self.proc.pid and win32gui.IsWindowVisible(h) else None,None)
        print('windows',wins,'alive',self.proc.poll(),'items',len(self.items()),'notices',[len(self.notices(i['key'])) for i in self.items()])
        for h in wins:
            if 'could not start' in h[1]:
                print([win32gui.GetWindowText(c) for c in children(app_window(self.proc.pid,h[1]))])
@contextlib.contextmanager
def trial(exe=EXE):
    pos=win32gui.GetCursorPos()
    with tempfile.TemporaryDirectory(prefix='PasteboundQA-') as temp:
        r=Trial(pathlib.Path(temp).resolve());r.args[0]=str(exe)
        try:
            r.start();yield r
        except:
            r.log();raise
        finally:
            r.stop();win32api.SetCursorPos(pos)
def control(h,id):
    return UI.window(handle=h).child_window(auto_id=id).wrapper_object()
def label(h,id='Detail'):
    return control(h,id).element_info.name
def point(h,id):
    b=control(h,id).rectangle()
    return ((b.left+b.right)//2,(b.top+b.bottom)//2)
def move(h,id):
    p=point(h,id);win32api.SetCursorPos(p);time.sleep(.07)
    assert win32gui.GetAncestor(win32gui.WindowFromPoint(p),win32con.GA_ROOT)==h
def click(h,id):
    move(h,id)
    win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN,0,0)
    time.sleep(.045);win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP,0,0)
def away():win32api.SetCursorPos((WORK[2]//2,WORK[3]//2))
def key(h,key):
    assert fg()==h, 'Unexpected foreground window'
    win32api.keybd_event(key,0,0,0);win32api.keybd_event(key,0,win32con.KEYEVENTF_KEYUP,0);time.sleep(.14)
def grab(h,name):
    time.sleep(.36)
    bounds=win32gui.GetWindowRect(h)
    assert win32gui.GetAncestor(win32gui.WindowFromPoint(point(h,'Close')),win32con.GA_ROOT)==h
    ImageGrab.grab(bounds,include_layered_windows=True).save(EVIDENCE/(name+'.png'))
@contextlib.contextmanager
def backdrop(width=850,height=920):
    ready=threading.Event();events=threading.Event();handles=[]
    def run():
        with background_window(width,height) as hwnd:
            handles.append(hwnd);ready.set()
            while not events.wait(.012):win32gui.PumpWaitingMessages()
    bg=threading.Thread(target=run,daemon=True);bg.start()
    try:
        assert ready.wait(5)
        hwnd=handles[0]
        p=(WORK[2]-100,WORK[3]-100)
        if fg()!=hwnd:
            win32gui.SetWindowPos(hwnd,win32con.HWND_TOPMOST,0,0,0,0,win32con.SWP_NOMOVE|win32con.SWP_NOSIZE)
            try:
                assert win32gui.WindowFromPoint(p)==hwnd
                win32api.SetCursorPos(p)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN,0,0)
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP,0,0)
                eventually(lambda:fg()==hwnd,2)
            finally:
                win32gui.SetWindowPos(hwnd,win32con.HWND_NOTOPMOST,0,0,0,0,win32con.SWP_NOMOVE|win32con.SWP_NOSIZE)
                away()
        yield handles[0]
    finally:events.set();bg.join(3)
@contextlib.contextmanager
def background_window(width,height):
    """Blank QA workspace behind translucent window shadows. No other desktop content."""
    bg=win32gui.CreateSolidBrush(0x413344)
    cls=win32gui.WNDCLASS();cls.lpszClassName='OpalTest'+uuid.uuid4().hex;cls.hbrBackground=bg
    cls.hInstance=win32api.GetModuleHandle(None);cls.lpfnWndProc=win32gui.DefWindowProc
    atom=win32gui.RegisterClass(cls)
    h=win32gui.CreateWindowEx(win32con.WS_EX_TOOLWINDOW,atom,'Opal QA',win32con.WS_POPUP,
          WORK[2]-width,WORK[3]-height,width,height,0,0,cls.hInstance,None)
    try:
        win32gui.ShowWindow(h,win32con.SW_SHOW);win32gui.UpdateWindow(h)
        win32gui.PumpWaitingMessages();away();yield h
    finally:
        win32gui.DestroyWindow(h);win32gui.UnregisterClass(atom,cls.hInstance)

def own_handles(pid):
    handles=[]
    win32gui.EnumWindows(lambda h,_:handles.append(h) if win32process.GetWindowThreadProcessId(h)[1]==pid else None,None)
    return handles

def tray_button(r):
    # Resolve this process's NotifyIcon HWND and ID, even if another Pastebound version is running.
    class NI(ct.Structure):
        _fields_=[('cb',wt.DWORD),('hwnd',wt.HWND),('id',wt.UINT),('guid',ct.c_byte*16)]
    def rect():
        for h in own_handles(r.proc.pid):
            ni=NI();ni.cb=ct.sizeof(NI);ni.hwnd=h;ni.id=1;rc=wt.RECT()
            if ct.windll.shell32.Shell_NotifyIconGetRect(ct.byref(ni),ct.byref(rc))==0:
                return ((rc.left+rc.right)//2,(rc.top+rc.bottom)//2)
    def icon(root):
        x,y=eventually(rect,3)
        for b in root.descendants(control_type='Button'):
            if not b.element_info.name.startswith('Pastebound'):continue
            box=b.rectangle()
            if box.left<=x<box.right and box.top<=y<box.bottom:return b
    bar=UI.window(handle=win32gui.FindWindow('Shell_TrayWnd',None))
    button=icon(bar)
    if not button:
        expand=next(b for b in bar.descendants(control_type='Button') if any(term in b.element_info.name.lower() for term in ('hidden icons','system tray overflow')))
        if not win32gui.IsWindowVisible(win32gui.FindWindow('TopLevelWindowForOverflowXamlIsland',None)):
            expand.invoke();time.sleep(.6)
        overflow=win32gui.FindWindow('TopLevelWindowForOverflowXamlIsland',None)
        assert win32gui.IsWindowVisible(overflow)
        button=eventually(lambda:icon(UI.window(handle=overflow)),4)
    return button
def tray(r):
    tray_button(r).invoke()
    return eventually(r.main,4)
