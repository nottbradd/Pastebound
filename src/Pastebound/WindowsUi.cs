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
