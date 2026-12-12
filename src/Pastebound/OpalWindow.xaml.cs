using System.Globalization;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Automation;
using System.Windows.Automation.Peers;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Media.Imaging;
using System.Windows.Threading;
using Button = System.Windows.Controls.Button;
using Point = System.Windows.Point;
using Size = System.Windows.Size;
using Brushes = System.Windows.Media.Brushes;
using Color = System.Windows.Media.Color;
using HorizontalAlignment = System.Windows.HorizontalAlignment;
using VerticalAlignment = System.Windows.VerticalAlignment;
using KeyEventArgs = System.Windows.Input.KeyEventArgs;
using SystemColors = System.Windows.SystemColors;
using Path = System.IO.Path;

namespace Pastebound;

internal sealed record ActionResult(bool Success, string Message);

public partial class OpalWindow : Window
{
    private readonly Inbox inbox;
    private readonly bool compact;
    private readonly Preferences prefs;
    private readonly Func<string,Receipt,Task<ActionResult>> act;
    private readonly Action<Receipt> expand;
    private readonly Action pair;
    private readonly DispatcherTimer timer=new(){Interval=TimeSpan.FromMilliseconds(100)};
    private readonly Geometry copyIcon,saveIcon;
    private readonly Geometry check=Geometry.Parse("M1 8 L6 13 16 2");
    private Screen monitor;
    private readonly double zoom;
    private readonly string greeting;
    private int remaining=8000;
    private long lastTick;
    private bool closing,busy;
    private Receipt? item;
    private List<Receipt> items=[];
    private double baseHeight;
    private const int Pad=16;
    private nint handle;
    private readonly bool animateOpen;
    private Point? sourceCenter;
    internal bool WasShown { get; private set; }
    internal bool IsClosing => closing;
    internal string? CurrentKey => item?.Key;
    internal Screen Display => monitor;
    internal Point PrintCenter => Print.PointToScreen(new Point(Print.ActualWidth/2,Print.ActualHeight/2));

    [DllImport("user32.dll",EntryPoint="GetWindowLongW")] private static extern int GetStyle(nint window,int index);
    [DllImport("user32.dll",EntryPoint="SetWindowLongW")] private static extern int SetStyle(nint window,int index,int value);
    [DllImport("user32.dll")] private static extern bool SetWindowPos(nint window,nint after,int x,int y,int cx,int cy,uint flags);
    [DllImport("user32.dll")] private static extern uint GetDpiForWindow(nint window);

    internal OpalWindow(Inbox inbox,Preferences prefs,Screen screen,bool compact,Receipt? target,
        Func<string,Receipt,Task<ActionResult>> action,Action<Receipt> expand,Action pair,string greeting,
        Point? source=null)
    {
        this.inbox=inbox;this.compact=compact;this.prefs=prefs;this.monitor=screen;
        act=action;this.expand=expand;this.pair=pair;this.greeting=greeting;
        animateOpen=!compact && source!=null;sourceCenter=source;zoom=prefs.Scale;
        InitializeComponent();
        ShowActivated=!compact;
        if(compact)Title="Pastebound · New photo";
        else {
            System.Windows.Forms.Integration.ElementHost.EnableModelessKeyboardInterop(this);
            ShowInTaskbar=true;
            Topmost=false;
        }
        copyIcon=CopyGlyph.Data;saveIcon=SaveGlyph.Data;
        var mark=new BitmapImage();
        using(var data=typeof(OpalWindow).Assembly.GetManifestResourceStream("Pastebound.Sender.icon.png")){
            mark.BeginInit();mark.CacheOption=BitmapCacheOption.OnLoad;mark.StreamSource=data;mark.EndInit();mark.Freeze();
        }
        Mark.Source=mark;Icon=mark;
        if(compact){
            // Neither WPF's default focus-on-click nor a mouse activation may move the caret.
            foreach(var b in new[]{CopyButton,SaveButton,PrintButton,CloseButton}){b.Focusable=false;b.IsTabStop=false;}
            ShowInTaskbar=false;
        } else {
            PrintButton.Visibility=Visibility.Collapsed;
            PrintHolder.HorizontalAlignment=HorizontalAlignment.Center;
            PrintHolder.Width=184;PrintHolder.Height=176;
            Print.Width=114;Print.Height=146;Front.Padding=new Thickness(5);
            Front.CornerRadius=new CornerRadius(11);PhotoFace.CornerRadius=new CornerRadius(6);
            FoilOffset.X=-14;WineOffset.X=14;
            PrintHolder.VerticalAlignment=VerticalAlignment.Top;PrintHolder.Margin=new Thickness(0,13,0,0);
            foreach(var b in new[]{Previous,Next}){b.VerticalAlignment=VerticalAlignment.Top;b.Margin=new Thickness(-5,78,-5,0);}
            Details.VerticalAlignment=VerticalAlignment.Top;Details.Margin=new Thickness(0,204,0,0);
            var fill=(RadialGradientBrush)Lustre.Background.Clone();
            fill.Center=fill.GradientOrigin=new Point(.49,.39);fill.RadiusX=.54;fill.RadiusY=.43;Lustre.Background=fill;
            When.Text="Recent photos";
            CopyButton.ToolTip="Copy image (Ctrl+C)";SaveButton.ToolTip="Save to Pictures (Ctrl+S)";
            AutomationProperties.SetAcceleratorKey(CopyButton,"Ctrl+C");
            AutomationProperties.SetAcceleratorKey(SaveButton,"Ctrl+S");
            AutomationProperties.SetAcceleratorKey(CloseButton,"Escape");
            Previous.ToolTip="Previous photo (←)";Next.ToolTip="Next photo (→)";
            CloseButton.ToolTip="Close (Esc)";
            AutomationProperties.SetHelpText(CloseButton,"Escape returns to the tray");
        }
        Previous.Visibility=Next.Visibility=compact?Visibility.Collapsed:Visibility.Visible;
        if(SystemInformation.HighContrast)Contrast();
        SourceInitialized+=(_,_)=>{
            handle=new WindowInteropHelper(this).Handle;
            if(compact){
                SetStyle(handle,-20,GetStyle(handle,-20)|0x08000000|0x80); // WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
                HwndSource.FromHwnd(handle)!.AddHook(GuardMouseActivation);
            }
            Place();
        };
        DpiChanged+=(_,_)=>Dispatcher.BeginInvoke(Place);
        Loaded+=(_,_)=>{
            WasShown=true;Place();Appear();
            if(!compact)(item==null?PairButton:CopyButton).Focus();
            if(compact){lastTick=Environment.TickCount64;timer.Start();}
        };
        IsVisibleChanged+=(_,_)=>{if(IsVisible)WasShown=true;};
        Closed+=(_,_)=>{closing=true;timer.Stop();};
        timer.Tick+=Tick;
        if(compact)Bind(target!);else Reload(target?.Key);
    }

    private nint GuardMouseActivation(nint h,int msg,nint wp,nint lp,ref bool handled)
    {
        if(msg==0x21){handled=true;return 3;} // WM_MOUSEACTIVATE / MA_NOACTIVATE, keep the click.
        return 0;
    }
    private void Contrast()
    {
        Resources["Oxblood"]=SystemColors.WindowTextBrush;
        Pearl.Background=SystemColors.WindowBrush;Pearl.BorderBrush=SystemColors.WindowTextBrush;
        Lustre.Visibility=Visibility.Hidden;
        Wordmark.Foreground=When.Foreground=Detail.Foreground=Heading.Foreground=EmptyHelp.Foreground=Foreground=SystemColors.WindowTextBrush;
        foreach(var b in new[]{Previous,Next,CloseButton,SaveButton,CopyButton,PairButton}){
            b.Foreground=SystemColors.ControlTextBrush;b.Background=SystemColors.ControlBrush;b.BorderBrush=SystemColors.WindowTextBrush;
        }
    }
    private void Place()
    {
        if(handle==0 || closing)return;
        var area=monitor.WorkingArea;
        var dpi=Math.Max(1,GetDpiForWindow(handle)/96d);
        var scale=Math.Min(zoom,Math.Min((area.Width/dpi-2*Pad)/354d,(area.Height/dpi-2*Pad)/Surface.Height));
        scale=Math.Max(.2,scale);
        TextZoom.ScaleX=TextZoom.ScaleY=scale;
        Width=Math.Ceiling(354*scale)+2*Pad;Height=Math.Ceiling(Surface.Height*scale)+2*Pad;
        var w=(int)Math.Ceiling(Width*dpi);var h=(int)Math.Ceiling(Height*dpi);
        SetWindowPos(handle,0,area.Right-w,area.Bottom-h,w,h,0x14); // keep Z order and never activate
    }
    internal void Reload(string? key=null)
    {
        if(compact||closing)return;
        items=inbox.Recent();
        if(items.Count==0){
            item=null;Body.Visibility=Actions.Visibility=Visibility.Collapsed;Empty.Visibility=Visibility.Visible;
            EmptyHelp.Text=greeting;Surface.Height=266;Place();return;
        }
        var target=items.Find(r=>r.Key==key)??items[0];
        if(item?.Key==target.Key && key!=null){UpdateArrows();return;}
        Bind(target);
    }
    internal void Reposition()
    {
        if(closing || handle==0)return;
        monitor=Screen.FromHandle(handle);
        Place();
    }
    internal void RefreshCollection(Receipt incoming)
    {
        if(!compact && !closing){
            // A receipt can already be present if the user opened Recent before the
            // dispatch ran. Preserve ordering even when two workers post out of order.
            if(!items.Exists(r=>r.Key==incoming.Key)){
                int i=items.FindIndex(r=>r.Received<incoming.Received);
                items.Insert(i<0?items.Count:i,incoming);
            }
            if(item!=null){
                UpdateArrows();
                var count=items.FindIndex(r=>r.Key==item.Key);
                if(count>0){
                    When.Text=count==1?"1 newer photo":$"{count} newer photos";
                    Announce(When);
                }
            }
        }
    }
    internal void UpdateEmpty(string message){
        if(item==null){EmptyHelp.Text=message;Announce(EmptyHelp);}
    }
    private void UpdateArrows(){
        var index=items.FindIndex(r=>r.Key==item?.Key);
        Previous.IsEnabled=!busy && index>0;Next.IsEnabled=!busy && index>=0 && index+1<items.Count;
        if(!compact)AutomationProperties.SetHelpText(Heading,$"Photo {index+1} of {items.Count}");
    }
    private void Bind(Receipt selected)
    {
        item=selected;
        if(!compact)When.Text="Recent photos";
        Empty.Visibility=Visibility.Collapsed;Body.Visibility=Actions.Visibility=Visibility.Visible;
        baseHeight=compact?218:382;Surface.Height=baseHeight;
        Heading.Text="Photo from "+selected.Sender;
        AutomationProperties.SetName(Heading,Heading.Text);
        Heading.ToolTip=Heading.Text;
        var stamp=compact?"":" · "+selected.Received.LocalDateTime.ToString("t",CultureInfo.CurrentCulture);
        var shown=FitName(selected.FileName,stamp,compact?214:318);
        SetDetail(shown+stamp,selected.FileName+stamp);
        if(compact)When.Text=Age(selected.Received);
        DisplayResult(false,false);
        var hide=compact && prefs.HideThumbnails;
        PhotoFace.Background=new SolidColorBrush(Color.FromRgb(245,226,228));
        if(!hide){
            try{
                using var file=File.OpenRead(inbox.Thumb(selected));var bitmap=new BitmapImage();
                bitmap.BeginInit();bitmap.CacheOption=BitmapCacheOption.OnLoad;bitmap.StreamSource=file;bitmap.EndInit();bitmap.Freeze();
                PhotoFace.Background=new ImageBrush(bitmap){Stretch=Stretch.UniformToFill};
            }catch(Exception ex) when(ex is IOException or UnauthorizedAccessException or NotSupportedException or FormatException){hide=true;}
        }
        PrivacyGlyph.Visibility=hide?Visibility.Visible:Visibility.Collapsed;
        if(compact)AutomationProperties.SetName(PrintButton,"Open "+selected.FileName+" in Recent photos");
        UpdateArrows();Place();
    }
    private static string Age(DateTimeOffset then){
        var elapsed=DateTimeOffset.UtcNow-then;
        return elapsed.TotalMinutes<1?"Just now":elapsed.TotalHours<1?$"{(int)elapsed.TotalMinutes} min ago":then.LocalDateTime.ToString("t");
    }
    private string FitName(string file,string time,double available)
    {
        double WidthOf(string s)=>new FormattedText(s+time,CultureInfo.CurrentCulture,System.Windows.FlowDirection.LeftToRight,
            new Typeface(Detail.FontFamily,Detail.FontStyle,Detail.FontWeight,Detail.FontStretch),Detail.FontSize,
            Detail.Foreground,VisualTreeHelper.GetDpi(this).PixelsPerDip).WidthIncludingTrailingWhitespace;
        if(WidthOf(file)<=available)return file;
        string ext=Path.GetExtension(file),stem=Path.GetFileNameWithoutExtension(file);
        for(int n=stem.Length-1;n>1;n--){
            int end=Math.Min(8,n/2);
            string shortened=stem[..(n-end)]+"…"+stem[^end..]+ext;
            if(WidthOf(shortened)<=available)return shortened;
        }
        return "…"+ext;
    }
    private static void Announce(FrameworkElement node)
    {
        if(!node.IsLoaded)return;
        var peer=UIElementAutomationPeer.FromElement(node)??UIElementAutomationPeer.CreatePeerForElement(node);
        peer?.RaiseAutomationEvent(AutomationEvents.LiveRegionChanged);
    }
    private void SetDetail(string text,string? accessible=null)
    {
        Detail.Text=text;Detail.ToolTip=accessible??text;AutomationProperties.SetName(Detail,accessible??text);
        Detail.Measure(new Size(compact?216:322,double.PositiveInfinity));
        double extra=Math.Max(0,Math.Ceiling(Detail.DesiredSize.Height)-25);
        Surface.Height=baseHeight+extra;
        if(compact){
            Details.Margin=new Thickness(106,0,0,0);
        }
        Place();Announce(Detail);
    }
    internal void ShowMessage(string text){
        if(item==null){UpdateEmpty(text);return;}
        SetDetail(text);
    }

    private void Tick(object? sender,EventArgs e){
        long now=Environment.TickCount64;var elapsed=now-lastTick;lastTick=now;
        if(!compact||closing)return;
        When.Text=Age(item!.Received);
        if(busy || IsMouseOver || IsKeyboardFocusWithin)return;
        remaining-=(int)Math.Min(elapsed,1000);
        if(remaining<=0)Dismiss();
    }
    private void KeyPressed(object sender,KeyEventArgs e){
        if(e.Key==Key.Escape){Dismiss();e.Handled=true;}
        else if(e.Key==Key.Left || e.Key==Key.Right){Navigate(e.Key==Key.Left?-1:1);e.Handled=true;}
        else if(Keyboard.Modifiers==ModifierKeys.Control && item!=null && e.Key is Key.C or Key.S){
            _=RunAction(e.Key==Key.C?"copy":"save");e.Handled=true;
        }
    }
    private void Navigate(int delta)
    {
        if(compact||busy||closing||item==null)return;
        int i=items.FindIndex(r=>r.Key==item.Key)+delta;
        if(i<0||i>=items.Count)return;
        Bind(items[i]);Announce(Heading);
        if(prefs.Motion)Tween(Print,OpacityProperty,1,120,.48);
        if(!IsKeyboardFocusWithin)CopyButton.Focus();
    }
    private void DismissClick(object sender,RoutedEventArgs e)=>Dismiss();
    private void PreviousClick(object sender,RoutedEventArgs e)=>Navigate(-1);
    private void NextClick(object sender,RoutedEventArgs e)=>Navigate(1);
    private void PairClick(object sender,RoutedEventArgs e)=>pair();
    private void PrintClick(object sender,RoutedEventArgs e){if(!closing&&!busy&&compact&&item!=null)expand(item);}
    private async void CopyClick(object sender,RoutedEventArgs e)=>await RunAction("copy");
    private async void SaveClick(object sender,RoutedEventArgs e)=>await RunAction("save");
    private void DisplayResult(bool copied,bool saved)
    {
        CopyGlyph.Data=copied?check:copyIcon;
        SaveGlyph.Data=saved?check:saveIcon;
        CopyLabel.Text=copied?"Copied":"Copy image";
        SaveLabel.Text=saved?"Saved":"Save to Pictures";
        AutomationProperties.SetName(CopyButton,copied?"Copied. Copy image again":"Copy image");
        AutomationProperties.SetName(SaveButton,saved?"Saved. Save to Pictures again":"Save to Pictures");
    }
    private async Task RunAction(string verb)
    {
        if(busy||closing||item==null)return;
        var selected=item;bool copy=verb=="copy";busy=true;
        if(!compact)UpdateArrows();
        if(prefs.Motion)PullInto(copy?CopyButton:SaveButton);
        var task=act(verb,selected);
        if(!task.IsCompleted && await Task.WhenAny(task,Task.Delay(180))!=task && !closing && selected==item)
            SetDetail(copy?"Copying image…":"Saving to Pictures…");
        var result=await task;
        busy=false;if(closing)return;
        if(!compact)UpdateArrows();
        if(selected!=item)return;
        remaining=result.Success?1600:8000;lastTick=Environment.TickCount64;
        DisplayResult(result.Success&&copy,result.Success&&!copy);
        SetDetail(result.Message);
    }
    internal void Dismiss(bool instant=false)
    {
        if(closing)return;
        closing=true;timer.Stop();
        if(instant||!prefs.Motion||!IsVisible){Close();return;}
        Tween(Lift,TranslateTransform.YProperty,19,150,Lift.Y);
        var fade=new DoubleAnimation(0,TimeSpan.FromMilliseconds(150));
        fade.Completed+=(_,_)=>{if(IsVisible)Close();};Surface.BeginAnimation(OpacityProperty,fade);
    }
    private static void Tween(DependencyObject o,DependencyProperty prop,double to,int ms,double from,double? settle=null){
        var anim=new DoubleAnimationUsingKeyFrames{FillBehavior=FillBehavior.Stop};
        anim.KeyFrames.Add(new LinearDoubleKeyFrame(from,KeyTime.FromTimeSpan(TimeSpan.Zero)));
        if(settle!=null)anim.KeyFrames.Add(new EasingDoubleKeyFrame(settle.Value,KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(ms*.75)),new CubicEase{EasingMode=EasingMode.EaseOut}));
        anim.KeyFrames.Add(new EasingDoubleKeyFrame(to,KeyTime.FromTimeSpan(TimeSpan.FromMilliseconds(ms)),new QuadraticEase{EasingMode=EasingMode.EaseOut}));
        o.SetValue(prop,to);
        if(o is Animatable a)a.BeginAnimation(prop,anim);
        else ((UIElement)o).BeginAnimation(prop,anim);
    }
    private void Appear()
    {
        if(!prefs.Motion || closing)return;
        if(animateOpen && sourceCenter is Point origin){
            // Uncover the taller pearl surface upwards. Buttons stay at the same screen coordinates.
            var travel=Surface.Height-218;
            var clip=new RectangleGeometry(new Rect(0,0,354,Surface.Height),20,20);
            Surface.Clip=clip;
            var reveal=new RectAnimation(new Rect(0,travel,354,218),clip.Rect,TimeSpan.FromMilliseconds(250))
                {EasingFunction=new QuadraticEase{EasingMode=EasingMode.EaseOut}};
            reveal.Completed+=(_,_)=>Surface.Clip=null;
            clip.BeginAnimation(RectangleGeometry.RectProperty,reveal);
            var heading=new TranslateTransform();Header.RenderTransform=heading;
            Tween(heading,TranslateTransform.YProperty,0,250,travel);
            Tween(Previous,OpacityProperty,1,245,0);Tween(Next,OpacityProperty,1,245,0);
            var start=Surface.PointFromScreen(origin);
            var end=Print.TranslatePoint(new Point(Print.ActualWidth/2,Print.ActualHeight/2),Surface);
            Tween(PrintShift,TranslateTransform.XProperty,0,250,start.X-end.X);
            Tween(PrintShift,TranslateTransform.YProperty,0,250,start.Y-end.Y);
            Tween(PrintScale,ScaleTransform.ScaleXProperty,1,250,76d/114);
            Tween(PrintScale,ScaleTransform.ScaleYProperty,1,250,70d/146);
            Tween(Details,OpacityProperty,1,230,0);
        }else {
            Tween(Surface,OpacityProperty,1,120,0);
            Tween(Lift,TranslateTransform.YProperty,0,220,19,-1.7);
        }
        Tween(FoilAngle,RotateTransform.AngleProperty,-13,248,-2,-14.4);
        Tween(WineAngle,RotateTransform.AngleProperty,10,254,-2,11.3);
        Tween(FoilOffset,TranslateTransform.XProperty,FoilOffset.X,242,0);
        Tween(WineOffset,TranslateTransform.XProperty,WineOffset.X,246,0);
        Tween(FrontAngle,RotateTransform.AngleProperty,-3,250,3,-3.8);
        Tween(Shine,TranslateTransform.XProperty,1,265,-1);
        Tween(Sweep,OpacityProperty,0,265,.55,1);
    }
    private void PullInto(Button b){
        var a=Print.TranslatePoint(new Point(Print.ActualWidth/2,Print.ActualHeight/2),Surface);
        var target=b.TranslatePoint(new Point(b.ActualWidth/2,b.ActualHeight/2),Surface);
        Mini.Background=PhotoFace.Background;
        Tween(MiniMove,TranslateTransform.XProperty,target.X-17.5,185,a.X-17.5);
        Tween(MiniMove,TranslateTransform.YProperty,target.Y-20,185,a.Y-20);
        Tween(MiniAngle,RotateTransform.AngleProperty,4,185,-7);
        Tween(MiniScale,ScaleTransform.ScaleXProperty,.2,185,1);
        Tween(MiniScale,ScaleTransform.ScaleYProperty,.2,185,1);
        Tween(Mini,OpacityProperty,0,185,.94,.84);
    }
}
