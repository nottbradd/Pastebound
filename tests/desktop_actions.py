import os,re,subprocess,time
from PIL import Image,ImageGrab
import win32api,win32con,win32gui
from comtypes import COMError
from pywinauto import Desktop
from windows_support import UI, eventually, painted,EVIDENCE

def visible_windows():
    result=[];win32gui.EnumWindows(lambda h,_:result.append(h) if win32gui.IsWindowVisible(h) else None,None);return result

def shortcut(mod,key):
    win32api.keybd_event(mod,0,0,0);win32api.keybd_event(key,0,0,0);win32api.keybd_event(key,0,win32con.KEYEVENTF_KEYUP,0);win32api.keybd_event(mod,0,win32con.KEYEVENTF_KEYUP,0)

class Paint:
    def __init__(self,home):
        self.file=home/('Pastebound-QA-'+home.name[-7:]+'.png');Image.new('RGB',(512,576),'white').save(self.file)
        subprocess.Popen(['mspaint.exe',str(self.file)])
        self.hwnd=eventually(lambda:next((h for h in visible_windows() if self.file.stem in win32gui.GetWindowText(h) and 'Paint' in win32gui.GetWindowText(h)),0),18)
        time.sleep(.45)  # The packaged app creates its top-level HWND before its canvas is ready.
        try:self.focus()
        except Exception:self.close();raise
    def focus(self):
        w=Desktop(backend='win32').window(handle=self.hwnd)
        win32gui.ShowWindow(self.hwnd,win32con.SW_RESTORE)
        if win32gui.GetForegroundWindow()!=self.hwnd:
            try:UI.window(handle=self.hwnd).set_focus()
            except Exception:pass
        if win32gui.GetForegroundWindow()!=self.hwnd:
            try:w.set_focus()
            except Exception:pass
        if win32gui.GetForegroundWindow()!=self.hwnd:
            # A click on this QA document's caption establishes the real keyboard target.
            win32gui.SetWindowPos(self.hwnd,win32con.HWND_TOPMOST,36,36,920,880,win32con.SWP_SHOWWINDOW)
            try:
                def caption():
                    x,y,_,_=win32gui.GetWindowRect(self.hwnd)
                    for dx in (380,320,245,180):
                        point=(x+dx,y+16)
                        if win32gui.GetAncestor(win32gui.WindowFromPoint(point),win32con.GA_ROOT)==self.hwnd:return point
                point=eventually(caption,5)
                win32api.SetCursorPos(point);win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN,0,0);win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP,0,0)
            finally:win32gui.SetWindowPos(self.hwnd,win32con.HWND_NOTOPMOST,0,0,0,0,win32con.SWP_NOMOVE|win32con.SWP_NOSIZE)
        eventually(lambda:win32gui.GetForegroundWindow()==self.hwnd,4)
        left,top,right,bottom=win32gui.GetWindowRect(self.hwnd)
        win32api.SetCursorPos(((left+right)//2,(top+bottom)//2))
    def paste(self):
        assert win32gui.GetForegroundWindow()==self.hwnd,'Paint lost focus before Ctrl+V'
        shortcut(win32con.VK_CONTROL,ord('V'));time.sleep(.65)
    def save(self):
        assert win32gui.GetForegroundWindow()==self.hwnd
        shortcut(win32con.VK_CONTROL,ord('S'))
        def has_photo():
            with Image.open(self.file) as im:return im.convert('L').getextrema()[0]<150
        eventually(has_photo,8)
    def close(self):
        if win32gui.IsWindow(self.hwnd):win32gui.PostMessage(self.hwnd,win32con.WM_CLOSE,0,0)

def toast_button(file_name,action,title,timeout=2):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        # These WinRT shell surfaces are absent from EnumWindows on some Windows builds.
        h=win32gui.FindWindow('Windows.UI.Core.CoreWindow',title)
        if h:
            root=UI.window(handle=h)
            try:elements=root.descendants()
            except COMError:
                time.sleep(.15);continue  # The shell can rebuild its UIA surface between reads.
            if title=='New notification':
                for tile in (e for e in elements if e.element_info.automation_id in ('NormalToastView','ToastView')):
                    contents=tile.descendants()
                    if not any(file_name in (e.element_info.name or '') for e in contents):continue
                    button=next((e for e in contents if e.element_info.control_type=='Button' and e.element_info.name==action),None)
                    if button:return button,h
            anchor=next((e for e in elements if e.element_info.control_type=='ListItem' and file_name in (e.element_info.name or '')),None)
            if anchor:
                bs=anchor.descendants(control_type='Button')
                button=next((b for b in bs if b.element_info.name==action),None)
                if button:return button,h
                exp=next((b for b in bs if b.element_info.automation_id=='ExpandButton' and 'expand' in b.element_info.name.lower()),None)
                if exp:exp.invoke();time.sleep(.3)
            else:
                group=next((e for e in elements if e.element_info.name=='Notifications from Pastebound'),None)
                if group:
                    more=next((e for e in group.descendants(control_type='Button') if e.element_info.automation_id=='SeeMoreLessButton' and e.element_info.name.startswith('+')),None)
                    if more:more.invoke();time.sleep(.25)
        time.sleep(.1)
    return None

def click_notice(file_name,action):
    found=toast_button(file_name,action,'New notification',15)
    via='popup'
    if not found:
        clock=next(e for e in UI.window(handle=win32gui.FindWindow('Shell_TrayWnd',None)).descendants(control_type='Button') if e.element_info.name.startswith('Clock'))
        via='Notification Center'
        for _ in range(3):
            found=toast_button(file_name,action,'Notification Center',1.2)
            if found:break
            clock.invoke();time.sleep(.45)
    if not found:raise AssertionError('Windows did not expose the '+action+' button for the test photo')
    button,h=found
    if via=='popup':
        if action=='Copy image':
            tile=button.parent()
            while tile and tile.element_info.automation_id!='NormalToastView':tile=tile.parent()
            if tile and any(file_name in (e.element_info.name or '') for e in tile.descendants()):
                rect=tile.rectangle();ImageGrab.grab((rect.left,rect.top,rect.right,rect.bottom)).save(EVIDENCE/'windows-banner.png')
        if action=='Copy image':button.click_input()
        else:button.invoke()
    else:button.invoke()
    return via

def open_from_tray(pid):
    bar=UI.window(handle=win32gui.FindWindow('Shell_TrayWnd',None))
    def icon(root):
        return next((e for e in root.descendants(control_type='Button') if (e.element_info.name or '').startswith('Pastebound')),None)
    target=icon(bar)
    if not target:
        opened=win32gui.FindWindow('TopLevelWindowForOverflowXamlIsland',None)
        if opened and win32gui.IsWindowVisible(opened):target=icon(UI.window(handle=opened))
    if not target:
        expand=next((e for e in bar.descendants(control_type='Button') if any(s in (e.element_info.name or '').lower() for s in ('hidden icons','system tray overflow'))),None)
        if not expand:raise AssertionError('Windows did not expose the hidden tray icons')
        expand.invoke()
        overflow=eventually(lambda:(h:=win32gui.FindWindow('TopLevelWindowForOverflowXamlIsland',None)) and win32gui.IsWindowVisible(h) and h,4)
        target=eventually(lambda:icon(UI.window(handle=overflow)),4)
    target.invoke()  # Windows' default action for the actual notification-area icon.
