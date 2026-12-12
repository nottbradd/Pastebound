using System.Reflection;
using Microsoft.Toolkit.Uwp.Notifications;
using Microsoft.Win32;

namespace Pastebound;

internal static class Program
{
    [STAThread]
    private static void Main(string[] args)
    {
        ApplicationConfiguration.Initialize();
        try {
            var opts=Options.Read(args);Directory.CreateDirectory(opts.Home);
            // Keep M1's single-instance name, wake event and profile. Never run two writers.
            var key="Local\\Pastebound-"+Disk.Hash(opts.Home.ToUpperInvariant())[..24];
            using var mutex=new Mutex(true,key,out bool owner);
            if(!owner){
                if(!args.Any(a=>a.Contains("ToastActivated",StringComparison.OrdinalIgnoreCase)) &&
                    EventWaitHandle.TryOpenExisting(key+"-open",out var ev)){using(ev)ev.Set();}
                return;
            }
            // Session and path aliases can bypass a named mutex. Acquire the directory
            // lease before anyone can open credentials or clean another upload's stage.
            using var lease=Disk.AcquireProfile(opts.Home);
            using var wake=new EventWaitHandle(false,EventResetMode.AutoReset,key+"-open");
            using var app=new Receiver(opts,wake);Application.Run(app);mutex.ReleaseMutex();
        } catch(Exception ex) {MessageBox.Show(ex.GetBaseException().Message,"Pastebound could not start",MessageBoxButtons.OK,MessageBoxIcon.Error);}
    }
}

internal sealed class Receiver : ApplicationContext
{
    private readonly Options options;
    private readonly Identity identity;
    private readonly Pairing pairing;
    private readonly Inbox inbox;
    private readonly LocalServer server;
    private readonly Control dispatch=new();
    private PasteTarget? pasteTarget;
    private readonly NotifyIcon tray;
    private readonly Icon mark;
    private readonly PhotoActions actions;
    private readonly Queue<Receipt> pending=new();
    private readonly System.Windows.Forms.Timer watch=new(){Interval=350};
    private readonly string settingsPath;
    private Preferences settings;
    private OpalWindow? recent,popup;
    private PairForm? pair;
    private readonly RegisteredWaitHandle wake;
    private volatile bool shuttingDown;
    private bool online,started;
    private string greeting="Choose Pair iPhone to connect your phone on this network.";

    public Receiver(Options options,EventWaitHandle open)
    {
        this.options=options;
        identity=new Identity(options);pairing=new Pairing(options.Home);inbox=new Inbox(options);
        server=new LocalServer(options,identity,pairing,inbox);actions=new PhotoActions(inbox,Log,dispatch.Handle);
        settingsPath=Path.Combine(options.Home,"notifications.json");
        try { settings=File.Exists(settingsPath)?Disk.Read<Preferences>(settingsPath)??throw new InvalidDataException("Empty preferences."):new(); }
        catch(Exception e){settings=new(Quiet:true,HideThumbnails:true);Log("Preferences",e);}
        using var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("Pastebound.Icon")!;
        mark=new Icon(stream);
        tray=new NotifyIcon{Text="Pastebound · Starting",Icon=mark,ContextMenuStrip=Menu(),Visible=true};
        tray.MouseClick+=(_,e)=>{if(e.Button==MouseButtons.Left)OpenRecent();};
        wake=ThreadPool.RegisterWaitForSingleObject(open,(_,_)=>Post(()=>OpenRecent()),null,Timeout.Infinite,false);
        server.Paired+=()=>Post(()=>{
            pair?.Close();greeting="Your phone is paired. Send a photo to see it here.";recent?.UpdateEmpty(greeting);
        });
        inbox.Arrived+=r=>Post(()=>Receive(r));
        watch.Tick+=(_,_)=>{if(popup!=null && NotificationPolicy.Choose(settings)!=Delivery.Opal)Silence();};
        SystemEvents.SessionSwitch+=SessionSwitch;
        SystemEvents.DisplaySettingsChanged+=DisplayChanged;
        try { ToastNotificationManagerCompat.OnActivated+=Activation; }
        catch(Exception ex){Log("Notification registration",ex);}
        Post(async ()=>{
            try {
                if(pairing.Unavailable){
                    started=true;tray.Text="Pastebound · Check pairing data";
                    greeting=Pairing.Recovery;OpenRecent();recent?.ShowMessage(greeting);return;
                }
                await server.Start();online=true;started=true;tray.Text="Pastebound · Ready to receive";
                if(shuttingDown)return;
                if(pairing.HasPeers)greeting="Send a photo from your paired iPhone to see it here.";
                if(!pairing.HasPeers && !ToastNotificationManagerCompat.WasCurrentProcessToastActivated())OpenRecent();
            } catch(Exception ex){
                started=true;tray.Text="Pastebound · Receiver offline";
                greeting="Could not start the receiver. Check your network or port, then relaunch. "+ex.GetBaseException().Message;
                OpenRecent();recent?.ShowMessage(greeting);Log("Listener",ex);
            }
        });
    }
    private ContextMenuStrip Menu()
    {
        var m=new ContextMenuStrip();
        m.Items.Add("&Recent photos",null,(_,_)=>OpenRecent());
        m.Items.Add("&Pair iPhone…",null,(_,_)=>OpenPair());
        var modes=new ToolStripMenuItem("&Notifications");
        void Choice(string label,Func<bool> selected,Func<Preferences> choose){
            var option=new ToolStripMenuItem(label);
            option.Click+=(_,_)=>Configure(choose());
            modes.DropDownOpening+=(_,_)=>option.Checked=selected();
            modes.DropDownItems.Add(option);
        }
        Choice("Pastebound popup",()=>!settings.Native&&!settings.Quiet,()=>settings with{Native=false,Quiet=false});
        Choice("Windows notification",()=>settings.Native&&!settings.Quiet,()=>settings with{Native=true,Quiet=false});
        Choice("Recent photos only",()=>settings.Quiet,()=>settings with{Quiet=true});
        modes.DropDownItems.Add(new ToolStripSeparator());
        Choice("Hide thumbnails in alerts",()=>settings.HideThumbnails,()=>settings with{HideThumbnails=!settings.HideThumbnails});
        Choice("Reduce motion",()=>settings.ReduceMotion,()=>settings with{ReduceMotion=!settings.ReduceMotion});
        m.Items.Add(modes);
        m.Items.Add(new ToolStripSeparator());m.Items.Add("&Quit Pastebound",null,(_,_)=>ExitThread());
        return m;
    }
    private void Configure(Preferences value)
    {
        try{Disk.JsonWrite(settingsPath,value);}
        catch(Exception ex){Log("Settings",ex);MessageBox.Show("Check the profile folder permissions and try again.","Couldn’t save notification preferences");return;}
        settings=value;Silence(); // Never reissue an existing alert in the other mode.
        if(!value.Native || value.Quiet){pasteTarget?.Dispose();pasteTarget=null;}
        if(recent!=null){var key=recent.CurrentKey;recent.Dismiss(true);OpenRecent(key);}
    }
    private void SessionSwitch(object sender,SessionSwitchEventArgs e)
    {
        if(e.Reason is SessionSwitchReason.SessionLock or SessionSwitchReason.ConsoleDisconnect or SessionSwitchReason.RemoteDisconnect){
            NotificationPolicy.Locked=true;
            Post(()=>{Silence();recent?.Dismiss(true);pair?.Close();});
        }else if(e.Reason is SessionSwitchReason.SessionUnlock or SessionSwitchReason.ConsoleConnect or SessionSwitchReason.RemoteConnect)
            NotificationPolicy.Locked=false;
    }
    private void DisplayChanged(object? s,EventArgs e)=>Post(()=>{
        Silence();
        recent?.Reposition();
    });
    private void Post(Action callback){
        if(shuttingDown || dispatch.IsDisposed)return;
        try {dispatch.BeginInvoke(()=>{if(!shuttingDown)callback();});}
        catch(InvalidOperationException) when(shuttingDown || dispatch.IsDisposed){ }
    }
    private void OpenPair()
    {
        if(!NotificationPolicy.Interactive)return;
        if(!online){if(started){OpenRecent();recent?.ShowMessage(greeting);}return;}
        if(pair is {IsDisposed:false}){pair.Activate();return;}
        pair=new PairForm(options,identity,pairing,mark);pair.Show();pair.Activate();
    }
    private void Log(string what,Exception ex)
    {
        Disk.Failure(options.Home,what,ex);
    }
    private void Silence()
    {
        pending.Clear();watch.Stop();popup?.Dismiss(true);
    }
    private void OpenRecent(string? key=null)
    {
        if(!NotificationPolicy.Interactive)return;
        var screen=popup?.Display??NotificationPolicy.Monitor;
        var source=key!=null && popup?.CurrentKey==key?popup.PrintCenter:(System.Windows.Point?)null;
        var origin=source.HasValue?popup:null;
        pending.Clear();
        if(origin==null)popup?.Dismiss(true);
        if(recent is {IsClosing:false}){
            recent.Reload(key);recent.Activate();origin?.Dismiss(true);return;
        }
        var view=new OpalWindow(inbox,settings,screen,false,inbox.Find(key),actions.Run,_=>{},OpenPair,greeting,source);
        recent=view;
        if(origin!=null){
            // Keep the first print on screen while Windows creates the expanded HWND.
            origin.IsHitTestVisible=false;
            view.ContentRendered+=(_,_)=>origin.Dismiss(true);
            view.Closed+=(_,_)=>origin.Dismiss(true);
        }
        view.Closed+=(_,_)=>{if(recent==view)recent=null;};
        view.Show();view.Activate();
    }
    private void Receive(Receipt r)
    {
        try{
            if(!inbox.ClaimAlert(r))return;
            var mode=NotificationPolicy.Choose(settings);
            if(recent is {IsClosing:false} open){
                open.RefreshCollection(r);
                // Don't cover an action the user is about to press with another photo.
                // A quiet receipt must not automatically reveal a preview in an empty window.
                if(open.CurrentKey==null){
                    if(mode==Delivery.RecentOnly){
                        open.UpdateEmpty("Open Recent photos from the tray to see the latest photo.");
                        return;
                    }
                    if(open.IsActive || open.IsMouseOver){open.Reload();return;}
                    open.Dismiss(true);
                }
                else if(open.IsActive || open.IsMouseOver)return;
            }
            if(mode==Delivery.RecentOnly)return;
            if(mode==Delivery.Windows){Native(r);return;}
            pending.Enqueue(r);Pump();
        }catch(Exception e){Log("Arrival",e);}
    }
    private void Pump()
    {
        if(shuttingDown || popup!=null || !pending.TryDequeue(out var r))return;
        if(NotificationPolicy.Choose(settings)!=Delivery.Opal){pending.Clear();return;}
        OpalWindow? view=null;
        try{
            actions.Warm(r);
            view=new OpalWindow(inbox,settings,NotificationPolicy.Monitor,true,r,actions.Run,photo=>OpenRecent(photo.Key),OpenPair,greeting);
            popup=view;
            view.Closed+=(_,_)=>{
                if(popup!=view)return;
                popup=null;watch.Stop();actions.Release();Post(Pump);
            };
            view.Show();watch.Start();
        } catch(Exception ex) {
            bool seen=view?.WasShown==true;
            Log("Popup",ex);popup=null;actions.Release();
            try {view?.Close();} catch(Exception close){Log("Popup close",close);}
            if(!seen && NotificationPolicy.Choose(settings)!=Delivery.RecentOnly)Native(r);
            Post(Pump);
        }
    }
    private void Native(Receipt r)
    {
        try{
            (pasteTarget??=new PasteTarget()).BeforeNotification();
            var toast=new ToastContentBuilder().AddArgument("item",r.Key)
                .AddText("Photo from "+r.Sender).AddText(r.FileName);
            if(!settings.HideThumbnails)toast.AddAppLogoOverride(new Uri(new Uri(inbox.Thumb(r)).AbsoluteUri),ToastGenericAppLogoCrop.None);
            toast.AddButton(new ToastButton().SetContent("Copy image").AddArgument("action","copy").SetBackgroundActivation())
                .AddButton(new ToastButton().SetContent("Save to Pictures").AddArgument("action","save").SetBackgroundActivation());
            toast.Show(t=>{t.Tag=Disk.Hash(r.Key)[..16];t.Group="photos";});
        }catch(Exception ex){Log("Windows notification",ex);}
    }
    private void Activation(ToastNotificationActivatedEventArgsCompat e)
    {
        var args=ToastArguments.Parse(e.Argument);
        Post(async ()=>{
            if(args.TryGetValue("item",out var key) && inbox.Find(key) is {} r && args.TryGetValue("action",out var verb) && verb is "copy" or "save"){
                var result=await actions.Run(verb,r);
                if(verb=="copy"&&result.Success)pasteTarget?.AfterNotificationCopy();
                if(recent?.CurrentKey==key)recent.ShowMessage(result.Message);
                else if((verb=="save"||!result.Success) && popup==null && NotificationPolicy.Choose(settings)==Delivery.Windows)
                    tray.ShowBalloonTip(3500,result.Success?"Photo saved":"Photo kept in Recent photos",result.Message,result.Success?ToolTipIcon.Info:ToolTipIcon.Warning);
            } else OpenRecent(key);
        });
    }
    protected override void ExitThreadCore()
    {
        shuttingDown=true;wake.Unregister(null);SystemEvents.SessionSwitch-=SessionSwitch;SystemEvents.DisplaySettingsChanged-=DisplayChanged;
        Silence();watch.Dispose();pair?.Close();recent?.Dismiss(true);tray.Visible=false;tray.Dispose();
        try{Task.Run(server.Stop).GetAwaiter().GetResult();}catch(Exception ex){Log("Shutdown",ex);}
        identity.Dispose();actions.Dispose();pasteTarget?.Dispose();dispatch.Dispose();mark.Dispose();base.ExitThreadCore();
    }
}
