using System.Buffers.Binary;
using System.Windows.Media.Imaging;

namespace Pastebound;

// Both the popup and Recent photos use the same small, already-oriented PNG.
// Decode it completely off the dispatcher. Only a frozen image may cross threads.
internal sealed class RecentThumbnail(Action<Action> post) : IDisposable
{
    private CancellationTokenSource? pending;

    internal void Load(string path,Action<BitmapSource?> display)
    {
        Cancel();
        pending=new();
        var token=pending.Token;
        _=Task.Run(()=>{
            BitmapSource? result=null;
            try {
                using var file=File.OpenRead(path);
                if(!token.IsCancellationRequested)result=Read(file);
            }catch(Exception e) when(e is IOException or UnauthorizedAccessException or NotSupportedException
                or FormatException or ArgumentException or InvalidOperationException
                or System.Runtime.InteropServices.COMException){
                // A lost or unreadable preview must not prevent Copy or Save.
            }
            if(!token.IsCancellationRequested)post(()=>{
                if(token.IsCancellationRequested)return;
                Cancel();
                display(result);
            });
        },token);
    }
    private static BitmapSource? Read(Stream stream)
    {
        // Only an app-generated thumbnail belongs here. Avoid decoding an original
        // substituted for a preview, including a small compressed file with huge dimensions.
        if(stream.Length is <33 or >1024*1024)return null;
        Span<byte> header=stackalloc byte[24];
        stream.ReadExactly(header);
        if(!header[..8].SequenceEqual(new byte[]{137,80,78,71,13,10,26,10}) ||
            !header.Slice(12,4).SequenceEqual("IHDR"u8) ||
            BinaryPrimitives.ReadUInt32BigEndian(header[16..]) is 0 or >240 ||
            BinaryPrimitives.ReadUInt32BigEndian(header[20..]) is 0 or >240)return null;
        stream.Position=0;
        var decoder=new PngBitmapDecoder(stream,BitmapCreateOptions.None,BitmapCacheOption.OnLoad);
        var image=decoder.Frames[0];
        if(!image.IsFrozen)image.Freeze();
        return image;
    }
    internal void Cancel()
    {
        pending?.Cancel();pending?.Dispose();pending=null;
    }
    public void Dispose()=>Cancel();
}
