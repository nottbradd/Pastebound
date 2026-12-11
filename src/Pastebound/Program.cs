using System.Drawing.Imaging;
using System.Reflection;
using Microsoft.Toolkit.Uwp.Notifications;

namespace Pastebound;

internal static class Program
{
    [STAThread]
    private static void Main(string[] args)
    {
        ApplicationConfiguration.Initialize();
        try {
            var opts=Options.Read(args);Directory.CreateDirectory(opts.Home);
            var key="Local\\Pastebound-"+Disk.Hash(opts.Home.ToUpperInvariant())[..24];
            using var mutex=new Mutex(true,key,out bool owner);
            if(!owner){if(!args.Any(a=>a.Contains("ToastActivated",StringComparison.OrdinalIgnoreCase)) && EventWaitHandle.TryOpenExisting(key+"-open",out var ev)){using(ev)ev.Set();}return;}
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
    private readonly PasteTarget pasteTarget=new();
    private readonly NotifyIcon tray;
    private readonly Icon mark;
    private readonly RecentForm recent;
    private PairForm? pair;
    private readonly RegisteredWaitHandle wake;
    private bool shuttingDown,online;
    public Receiver(Options options,EventWaitHandle open)
    {
        this.options=options;
        identity=new Identity(options);pairing=new Pairing(options.Home);inbox=new Inbox(options);server=new LocalServer(options,identity,pairing,inbox);
        using var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("Pastebound.Icon")!;mark=new Icon(stream);
        _=dispatch.Handle;
        recent=new RecentForm(inbox,OpenPair,Action,mark);
        var menu=new ContextMenuStrip();menu.Items.Add("Recent photos",null,(_,_)=>recent.Open());menu.Items.Add("Pair iPhone…",null,(_,_)=>OpenPair());
        menu.Items.Add(new ToolStripSeparator());menu.Items.Add("Quit Pastebound",null,(_,_)=>ExitThread());
        tray=new NotifyIcon{Text="Pastebound · Starting",Icon=mark,ContextMenuStrip=menu,Visible=true};
        tray.MouseClick+=(_,e)=>{if(e.Button==MouseButtons.Left)recent.Open();};
        wake=ThreadPool.RegisterWaitForSingleObject(open,(_,_)=>Post(recent.Open),null,Timeout.Infinite,false);
        server.Paired+=()=>Post(()=>{pair?.Close();recent.Status("iPhone paired. You can close this window.");});
        inbox.Arrived+=r=>Post(()=>{if(recent.Visible)recent.Reload();Notify(r);});
        try { ToastNotificationManagerCompat.OnActivated+=Activation; }
        catch(Exception ex){Log("Notification registration",ex);}
        Post(async ()=>{
            try {
                await server.Start();online=true;tray.Text="Pastebound · Ready to receive";
                recent.Status(System.Net.IPAddress.IsLoopback(options.Address)?"Listening on this PC only. Connect to a private LAN for iPhone transfers.":$"Listening on {options.Address} · {Environment.MachineName}");
                foreach(var r in inbox.Recent().Where(r=>!inbox.WasNotified(r)))Notify(r);
                if(!pairing.HasPeers && !ToastNotificationManagerCompat.WasCurrentProcessToastActivated())recent.Open();
            } catch(Exception ex){tray.Text="Pastebound · Receiver offline";recent.Open();recent.Status("Could not listen on the local address. Quit, check the network or port, then relaunch. "+ex.GetBaseException().Message);Log("Listener",ex);}
        });
    }
    private void Post(Action callback){if(!shuttingDown && !dispatch.IsDisposed)dispatch.BeginInvoke(callback);}
    private void OpenPair(){
        if(!online){recent.Open();return;}
        if(pair is {IsDisposed:false}){pair.Activate();return;}
        pair=new PairForm(options,identity,pairing,mark);
        if(recent.Visible)pair.Show(recent);else pair.Show();
    }
    private void Log(string what,Exception ex){try{File.AppendAllText(Path.Combine(options.Home,"receiver.log"),$"{DateTimeOffset.Now:u} {what}: {ex.GetType().Name} {ex.GetBaseException().Message}\n");}catch(IOException){}}
    private void Notify(Receipt r)
    {
        try {
            pasteTarget.BeforeNotification();
            var toast=new ToastContentBuilder().AddArgument("item",r.Key)
                .AddText("Photo from "+r.Sender).AddText(r.FileName)
                .AddAppLogoOverride(new Uri(new Uri(inbox.Thumb(r)).AbsoluteUri),ToastGenericAppLogoCrop.None)
                .AddButton(new ToastButton().SetContent("Copy image").AddArgument("action","copy").SetBackgroundActivation())
                .AddButton(new ToastButton().SetContent("Save to Pictures").AddArgument("action","save").SetBackgroundActivation());
            toast.Show(t=>{t.Tag=Disk.Hash(r.Key)[..16];t.Group="photos";});
            inbox.Notified(r);
        } catch(Exception ex){Log("Show notification",ex);recent.Status("Photo received. Windows could not show its notification. Use Recent photos.");}
    }
    private void Activation(ToastNotificationActivatedEventArgsCompat e)
    {
        var args=ToastArguments.Parse(e.Argument);
        Post(()=>{
            if(args.TryGetValue("item",out var key) && inbox.Find(key) is {} r && args.TryGetValue("action",out var verb) && verb is "copy" or "save"){
                Action(verb,r);if(verb=="copy")pasteTarget.AfterNotificationCopy();
            }
            else recent.Open();
        });
    }
    private void Action(string verb,Receipt r)
    {
        try{
            if(verb=="copy"){
                using var bitmap=Photo.Decode(inbox.Original(r));
                using var png=new MemoryStream();bitmap.Save(png,ImageFormat.Png);png.Position=0;
                // Supply a lossless PNG and a native bitmap for older Windows paste targets.
                using var flat=new Bitmap(bitmap.Width,bitmap.Height,PixelFormat.Format24bppRgb);
                using(var g=Graphics.FromImage(flat)){g.Clear(Color.White);g.DrawImageUnscaled(bitmap,0,0);}
                var data=new DataObject();data.SetData("PNG",false,png);data.SetImage(flat);Clipboard.SetDataObject(data,true,8,40);
                recent.Status("Image copied. Press Ctrl+V where you want to paste.");
            }else{
                var path=inbox.Save(r);recent.Status("Saved to "+path);
                if(!recent.Visible)tray.ShowBalloonTip(3500,"Photo saved",path,ToolTipIcon.Info);
            }
        }catch(Exception ex){Log(verb,ex);string msg=verb=="copy"?"Clipboard busy or unavailable. Try Copy image again from Recent photos.":"Could not save. Check available space and access to Pictures, then try again from Recent photos.";
            recent.Status(msg);tray.ShowBalloonTip(5000,"Photo is still in Recent photos",msg,ToolTipIcon.Warning);}
    }
    protected override void ExitThreadCore()
    {
        shuttingDown=true;wake.Unregister(null);pair?.Close();recent.Quitting=true;recent.Close();tray.Visible=false;tray.Dispose();
        try{Task.Run(server.Stop).GetAwaiter().GetResult();}catch(Exception ex){Log("Shutdown",ex);}
        identity.Dispose();pasteTarget.Dispose();dispatch.Dispose();mark.Dispose();base.ExitThreadCore();
    }
}
