using QRCoder;

namespace Pastebound;

internal static class Ui
{
    public static Color Ink => SystemInformation.HighContrast ? SystemColors.WindowText : Color.FromArgb(39,35,36);
    public static Color Paper => SystemInformation.HighContrast ? SystemColors.Window : Color.FromArgb(251,249,247);
    public static Color Accent => SystemInformation.HighContrast ? SystemColors.Highlight : Color.FromArgb(104,31,44);
    public static Label Label(string text,float size=10,bool bold=false) => new(){Text=text,AutoSize=true,ForeColor=Ink,
        Font=new Font("Segoe UI",size,bold?FontStyle.Bold:FontStyle.Regular),Margin=new Padding(0,2,0,6),Anchor=AnchorStyles.Left};
    public static Button Button(string text,Action act,bool primary=false) {
        var b=new Button{Text=text,AutoSize=true,AutoSizeMode=AutoSizeMode.GrowAndShrink,UseVisualStyleBackColor=!primary,
            Padding=new Padding(9,5,9,5),Margin=new Padding(0,0,8,3),MinimumSize=new Size(0,37)};
        if(primary){b.FlatStyle=FlatStyle.Flat;b.BackColor=Accent;b.ForeColor=SystemInformation.HighContrast?SystemColors.HighlightText:Color.White;b.FlatAppearance.BorderSize=0;}
        b.Click+=(_,_)=>act(); return b;
    }
}
internal sealed class RecentForm : Form
{
    private readonly ListView list=new(){View=View.Details,FullRowSelect=true,MultiSelect=false,HideSelection=false,Dock=DockStyle.Fill,AccessibleName="Received photos"};
    private readonly ImageList images=new(){ImageSize=new Size(48,48),ColorDepth=ColorDepth.Depth32Bit};
    private readonly Label empty=Ui.Label("Your next photo will appear here. Choose Pair iPhone to connect your phone.",11);
    private readonly Label status=Ui.Label("");
    private readonly Button copy,save;
    private readonly Inbox inbox;
    private readonly Action<string,Receipt> act;
    public bool Quitting;
    public RecentForm(Inbox inbox,Action openPair,Action<string,Receipt> act,Icon icon)
    {
        this.inbox=inbox;this.act=act;
        Text="Pastebound"; Icon=icon; Font=new Font("Segoe UI",10); BackColor=Ui.Paper; ForeColor=Ui.Ink;
        AutoScaleMode=AutoScaleMode.Dpi; StartPosition=FormStartPosition.CenterScreen; ClientSize=new(600,438); MinimumSize=new(450,340);
        var layout=new TableLayoutPanel{Dock=DockStyle.Fill,Padding=new Padding(22,18,22,16),ColumnCount=1,RowCount=5};
        foreach(var style in new[]{new RowStyle(SizeType.AutoSize),new RowStyle(SizeType.AutoSize),new RowStyle(SizeType.Percent,100),new RowStyle(SizeType.AutoSize),new RowStyle(SizeType.AutoSize)})layout.RowStyles.Add(style);
        var header=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=2,RowCount=1,AutoSize=true};
        header.ColumnStyles.Add(new(SizeType.Percent,100));header.ColumnStyles.Add(new(SizeType.AutoSize));
        header.Controls.Add(Ui.Label("Recent photos",21,true),0,0);header.Controls.Add(Ui.Button("&Pair iPhone…",openPair),1,0);layout.Controls.Add(header,0,0);
        layout.Controls.Add(Ui.Label("Close this window to keep receiving in the system tray."),0,1);
        var area=new Panel{Dock=DockStyle.Fill,Padding=new Padding(0,7,0,9)};
        list.SmallImageList=images;list.Columns.Add("Photo",300);list.Columns.Add("Received",173);list.BackColor=SystemColors.Window;
        list.SelectedIndexChanged+=(_,_)=>Buttons(); list.Resize+=(_,_)=>list.Columns[0].Width=Math.Max(120,list.ClientSize.Width-list.Columns[1].Width-8);
        empty.AutoSize=false;empty.Dock=DockStyle.Fill;empty.TextAlign=ContentAlignment.MiddleCenter;
        area.Controls.Add(list);area.Controls.Add(empty);layout.Controls.Add(area,0,2);
        var bar=new FlowLayoutPanel{AutoSize=true,Dock=DockStyle.Fill,WrapContents=true,Margin=Padding.Empty};
        copy=Ui.Button("&Copy image",()=>Selected("copy"),true); save=Ui.Button("&Save to Pictures",()=>Selected("save"));
        bar.Controls.AddRange([copy,save]);layout.Controls.Add(bar,0,3);
        status.AccessibleRole=AccessibleRole.StatusBar;status.AutoEllipsis=false;status.MaximumSize=new(540,0);layout.Controls.Add(status,0,4);
        Controls.Add(layout);
        Resize+=(_,_)=>status.MaximumSize=new(Math.Max(220,ClientSize.Width-60),0);
        FormClosing+=(_,e)=>{if(!Quitting && e.CloseReason is CloseReason.UserClosing or CloseReason.TaskManagerClosing or CloseReason.None){e.Cancel=true;Hide();}};
        KeyPreview=true; KeyDown+=(_,e)=>{if(e.KeyCode==Keys.Escape){Hide();e.Handled=true;}};
        Reload();
    }
    public void Status(string msg){status.Text=msg;status.AccessibilityNotifyClientsSafe();}
    public void Reload()
    {
        string? previous=list.SelectedItems.Count>0?list.SelectedItems[0].Name:null;
        list.BeginUpdate();list.Items.Clear();images.Images.Clear();
        foreach(var r in inbox.Recent()){
            using var img=Image.FromFile(inbox.Thumb(r));using var tile=new Bitmap(48,48);
            using(var g=Graphics.FromImage(tile)){g.Clear(SystemColors.Window);float s=Math.Min(48f/img.Width,48f/img.Height);float w=img.Width*s,h=img.Height*s;g.DrawImage(img,(48-w)/2,(48-h)/2,w,h);}
            images.Images.Add(r.Key,(Image)tile.Clone());
            var li=new ListViewItem(r.FileName,r.Key){Tag=r,Name=r.Key};li.SubItems.Add(r.Received.LocalDateTime.ToString("g"));list.Items.Add(li);
        }
        list.EndUpdate(); empty.Visible=list.Items.Count==0;list.Visible=!empty.Visible;
        if(list.Items.Count>0)(previous!=null && list.Items.ContainsKey(previous)?list.Items[previous]!:list.Items[0]).Selected=true;
        Buttons();
    }
    private void Buttons(){copy.Enabled=save.Enabled=list.SelectedItems.Count>0;}
    private void Selected(string verb){if(list.SelectedItems.Count>0 && list.SelectedItems[0].Tag is Receipt r)act(verb,r);}
    public void Open(){Reload();Show();if(WindowState==FormWindowState.Minimized)WindowState=FormWindowState.Normal;Activate();}
}
internal static class AccessibleFeedback
{
    public static void AccessibilityNotifyClientsSafe(this Label label){if(label.IsHandleCreated)label.AccessibilityObject.RaiseAutomationNotification(
        System.Windows.Forms.Automation.AutomationNotificationKind.ActionCompleted,System.Windows.Forms.Automation.AutomationNotificationProcessing.MostRecent,label.Text);}
}
internal sealed class PairForm : Form
{
    private readonly Options options;
    private readonly Pairing pairing;
    private readonly TabControl tabs=new(){Dock=DockStyle.Fill};
    private readonly System.Windows.Forms.Timer timer=new(){Interval=1000};
    private readonly Label expiry=Ui.Label("");
    private readonly List<(PictureBox Image,TextBox Url)> codes=[];
    private DateTimeOffset until;
    public PairForm(Options options,Identity id,Pairing pairing,Icon icon)
    {
        this.options=options;this.pairing=pairing;
        Text="Pair iPhone · Pastebound";Icon=icon;Font=new Font("Segoe UI",10);BackColor=Ui.Paper;
        ClientSize=new(520,630);MinimumSize=new(450,490);StartPosition=FormStartPosition.CenterParent;AutoScaleMode=AutoScaleMode.Dpi;
        var outer=new TableLayoutPanel{Dock=DockStyle.Fill,Padding=new Padding(18),ColumnCount=1,RowCount=3};
        outer.RowStyles.Add(new(SizeType.AutoSize));outer.RowStyles.Add(new(SizeType.Percent,100));outer.RowStyles.Add(new(SizeType.AutoSize));
        outer.Controls.Add(Ui.Label("Pair your iPhone",19,true),0,0);outer.Controls.Add(tabs,0,1);
        MakeTab("1. Trust this PC","On the same Wi-Fi or LAN, scan this code with Camera and allow the certificate download. In Settings, open Profile Downloaded. Check its SHA-256 fingerprint against this PC before installing it. Then enable the root under General › About › Certificate Trust Settings.",
            string.Join(" ",Enumerable.Range(0,8).Select(i=>id.Fingerprint.Substring(i*8,8))));
        MakeTab("2. Pair iPhone",$"After trusting the certificate, scan this code with Camera and open it in Safari. Confirm Pair with {Environment.MachineName}. Keep this window open until pairing finishes.",null);
        var footer=new FlowLayoutPanel{AutoSize=true,Dock=DockStyle.Fill,Padding=new Padding(0,8,0,0)};
        footer.Controls.Add(Ui.Button("&Refresh codes",RefreshCodes));footer.Controls.Add(expiry);outer.Controls.Add(footer,0,2);Controls.Add(outer);
        KeyPreview=true;KeyDown+=(_,e)=>{if(e.KeyCode==Keys.Escape)Close();};
        timer.Tick+=(_,_)=>Tick();FormClosed+=(_,_)=>{timer.Dispose();pairing.Close();foreach(var c in codes)c.Image.Image?.Dispose();};
        RefreshCodes();timer.Start();
    }
    private void MakeTab(string title,string help,string? fingerprint)
    {
        var page=new TabPage(title){BackColor=Ui.Paper,AutoScroll=true,Padding=new Padding(12)};
        var box=new TableLayoutPanel{AutoSize=true,Dock=DockStyle.Top,ColumnCount=1,RowCount=0,Margin=Padding.Empty};
        var desc=Ui.Label(help);desc.MaximumSize=new(426,0);box.Controls.Add(desc);
        var qr=new PictureBox{Size=new(224,224),SizeMode=PictureBoxSizeMode.Zoom,BackColor=Color.White,Anchor=AnchorStyles.None,AccessibleName=title+" QR code",Margin=new Padding(4,8,4,8)};
        box.Controls.Add(qr);
        if(fingerprint!=null){box.Controls.Add(Ui.Label("Certificate SHA-256 fingerprint",9,true));var fp=new TextBox{Text=fingerprint,ReadOnly=true,Multiline=true,Height=44,Dock=DockStyle.Top,AccessibleName="Certificate fingerprint"};box.Controls.Add(fp);}
        var url=new TextBox{ReadOnly=true,Dock=DockStyle.Top,AccessibleName=title+" address",Margin=new Padding(0,8,0,0)};box.Controls.Add(url);
        page.Controls.Add(box);tabs.TabPages.Add(page);codes.Add((qr,url));
    }
    private void RefreshCodes()
    {
        var session=pairing.Open();until=session.Until;
        string[] urls=[$"http://{options.Address}:{options.Port+1}/trust/{session.Cert}.cer",options.Origin+"/#pair="+session.Invite+"&pc="+Uri.EscapeDataString(Environment.MachineName)];
        for(int i=0;i<codes.Count;i++){
            using var gen=new QRCodeGenerator();using var data=gen.CreateQrCode(urls[i],QRCodeGenerator.ECCLevel.M);
            using var png=new PngByteQRCode(data);using var mem=new MemoryStream(png.GetGraphic(7));using var img=Image.FromStream(mem);
            codes[i].Image.Image?.Dispose();codes[i].Image.Image=new Bitmap(img);codes[i].Url.Text=urls[i];
        }
        Tick();
    }
    private void Tick(){int sec=(int)Math.Max(0,(until-DateTimeOffset.UtcNow).TotalSeconds);expiry.Text=sec>0?$"Codes expire in {sec/60}m {sec%60:00}s":"Codes expired. Choose Refresh codes.";}
}
