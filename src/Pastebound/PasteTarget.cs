using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;

namespace Pastebound;

// A Windows notification can leave its shell host in the foreground after a background
// action. Remember only the last app window handle and PID. Never inspect titles or input.
internal sealed class PasteTarget : IDisposable
{
    private delegate void WinEvent(nint hook,uint evt,nint hwnd,int obj,int child,uint thread,uint time);
    [DllImport("user32")] private static extern nint SetWinEventHook(uint min,uint max,nint module,WinEvent proc,uint process,uint thread,uint flags);
    [DllImport("user32")] private static extern bool UnhookWinEvent(nint hook);
    [DllImport("user32")] private static extern nint GetForegroundWindow();
    [DllImport("user32")] private static extern uint GetWindowThreadProcessId(nint hwnd,out uint pid);
    [DllImport("user32",CharSet=CharSet.Unicode)] private static extern int GetClassName(nint hwnd,StringBuilder name,int max);
    [DllImport("user32")] private static extern bool IsWindowVisible(nint hwnd);
    [DllImport("user32")] private static extern bool IsIconic(nint hwnd);
    [DllImport("user32")] private static extern bool SetForegroundWindow(nint hwnd);
    private readonly WinEvent handler;
    private readonly nint hook;
    private (nint Window,uint Process) last;
    private readonly System.Windows.Forms.Timer settle=new(){Interval=60};
    private (nint Window,uint Process) target;
    private int ticks;
    public PasteTarget(){
        handler=(_,_,window,_,_,_,_)=>Observe(window);
        hook=SetWinEventHook(3,3,0,handler,0,0,0); // EVENT_SYSTEM_FOREGROUND, out of context
        Observe(GetForegroundWindow());settle.Tick+=(_,_)=>RestoreIfShell();
    }
    private static bool IsShell(nint h,uint pid){
        var name=new StringBuilder(128);GetClassName(h,name,name.Capacity);
        if(name.ToString() is "Shell_TrayWnd" or "Shell_SecondaryTrayWnd" or "Progman" or "WorkerW" or
            "ApplicationManager_DesktopShellWindow" or "TopLevelWindowForOverflowXamlIsland" or "ControlCenterWindow")return true;
        if(name.ToString()!="Windows.UI.Core.CoreWindow")return false;
        try{using var p=Process.GetProcessById((int)pid);return p.ProcessName is "ShellExperienceHost" or "ShellHost" or "StartMenuExperienceHost";}
        catch(Exception e) when(e is ArgumentException or InvalidOperationException or System.ComponentModel.Win32Exception){return false;}
    }
    private void Observe(nint h){
        if(h==0)return;
        GetWindowThreadProcessId(h,out uint pid);
        if(pid!=Environment.ProcessId && !IsShell(h,pid))last=(h,pid);
    }
    public void AfterNotificationCopy(){
        target=last;ticks=0;
        if(target.Window!=0){settle.Start();RestoreIfShell();}
    }
    public void BeforeNotification(){Observe(GetForegroundWindow());}
    private void RestoreIfShell(){
        if(++ticks>7 || !IsWindowVisible(target.Window) || IsIconic(target.Window)){settle.Stop();return;}
        GetWindowThreadProcessId(target.Window,out uint owner);
        if(owner!=target.Process){settle.Stop();return;}
        var current=GetForegroundWindow();if(current==0 || current==target.Window)return;
        GetWindowThreadProcessId(current,out uint foregroundPid);
        if(IsShell(current,foregroundPid))SetForegroundWindow(target.Window);
        else settle.Stop(); // Respect a user who selected another real application.
    }
    public void Dispose(){settle.Dispose();if(hook!=0)UnhookWinEvent(hook);GC.KeepAlive(handler);}
}
