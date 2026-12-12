using System.ComponentModel;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;

namespace Pastebound;

// OLE delayed rendering can advertise an image before the flush finishes. Build both
// buffers up front, then publish them in one short OpenClipboard/CloseClipboard pair.
internal sealed class ClipboardImage : IDisposable
{
    private const uint DibFormat=8; // CF_DIB, also synthesized as CF_BITMAP by Windows
    private readonly Block dib,png;
    private readonly uint pngFormat;

    [DllImport("kernel32.dll",SetLastError=true)] private static extern nint GlobalAlloc(uint flags,nuint bytes);
    [DllImport("kernel32.dll",SetLastError=true)] private static extern nint GlobalLock(nint block);
    [DllImport("kernel32.dll")] private static extern bool GlobalUnlock(nint block);
    [DllImport("kernel32.dll")] private static extern nint GlobalFree(nint block);
    [DllImport("user32.dll",SetLastError=true,CharSet=CharSet.Unicode)] private static extern uint RegisterClipboardFormat(string name);
    [DllImport("user32.dll",SetLastError=true)] private static extern bool OpenClipboard(nint owner);
    [DllImport("user32.dll",SetLastError=true)] private static extern bool EmptyClipboard();
    [DllImport("user32.dll",SetLastError=true)] private static extern nint SetClipboardData(uint format,Block block);
    [DllImport("user32.dll",SetLastError=true)] private static extern bool CloseClipboard();

    private sealed class Block : SafeHandleZeroOrMinusOneIsInvalid
    {
        public Block(MemoryStream source,int skip=0):base(true)
        {
            int length=checked((int)source.Length-skip);
            SetHandle(GlobalAlloc(2,(nuint)length)); // GMEM_MOVEABLE is required for clipboard ownership.
            if(IsInvalid)throw new Win32Exception();
            var address=GlobalLock(handle);
            if(address==0)throw new Win32Exception();
            try {Marshal.Copy(source.GetBuffer(),skip,address,length);}
            finally {GlobalUnlock(handle);}
        }
        public void GiveToWindows(uint format)
        {
            if(SetClipboardData(format,this)==0)throw new Win32Exception();
            SetHandleAsInvalid(); // Windows now owns and frees this block.
        }
        protected override bool ReleaseHandle()=>GlobalFree(handle)==0;
    }

    public ClipboardImage(Bitmap upright)
    {
        pngFormat=RegisterClipboardFormat("PNG");
        if(pngFormat==0)throw new Win32Exception();
        using var stream=new MemoryStream();
        upright.Save(stream,ImageFormat.Png);
        png=new Block(stream);
        try {
            using var flat=new Bitmap(upright.Width,upright.Height,PixelFormat.Format24bppRgb);
            using(var g=Graphics.FromImage(flat)){g.Clear(Color.White);g.DrawImageUnscaled(upright,0,0);}
            stream.SetLength(0);
            flat.Save(stream,ImageFormat.Bmp);
            // CF_DIB starts with BITMAPINFOHEADER, after the 14-byte BMP file header.
            dib=new Block(stream,14);
        } catch {png.Dispose();throw;}
    }

    public async Task Publish(nint owner)
    {
        for(int attempts=0;!OpenClipboard(owner);attempts++){
            if(attempts>=8)throw new Win32Exception();
            await Task.Delay(35);
        }
        try {
            if(!EmptyClipboard())throw new Win32Exception();
            png.GiveToWindows(pngFormat);
            dib.GiveToWindows(DibFormat);
        } finally {if(!CloseClipboard())throw new Win32Exception();}
    }
    public void Dispose(){dib.Dispose();png.Dispose();}
}
