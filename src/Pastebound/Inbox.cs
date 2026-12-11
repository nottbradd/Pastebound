using System.Buffers.Binary;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Security.Cryptography;
using System.Text.RegularExpressions;

namespace Pastebound;

internal sealed class TransferError(int status, string message) : Exception(message) { public int Status { get; } = status; }
internal sealed record Receipt(string Key, string Id, string Sender, string FileName, string Format, long Bytes, string Sha256, int Width, int Height, DateTimeOffset Received);

internal static class Photo
{
    public const int MaxBytes = 24 * 1024 * 1024;
    // Bound decoded memory before asking Windows to decode an untrusted image.
    private static bool DimensionsOk(long w, long h) => w > 0 && h > 0 && w <= 16384 && h <= 16384 && w*h <= 32_000_000;
    public static string Inspect(ReadOnlySpan<byte> b)
    {
        if (b.Length > 32 && b[..8].SequenceEqual(new byte[]{137,80,78,71,13,10,26,10}) &&
            b.Slice(12,4).SequenceEqual("IHDR"u8) && b[^8..^4].SequenceEqual("IEND"u8) &&
            DimensionsOk(BinaryPrimitives.ReadUInt32BigEndian(b[16..]), BinaryPrimitives.ReadUInt32BigEndian(b[20..]))) return "png";
        if (b.Length > 6 && b[0]==255 && b[1]==216 && b[^2]==255 && b[^1]==217) {
            int p=2;
            while(p+4<b.Length && b[p]==255) {
                while(p<b.Length && b[p]==255) p++;
                if(p+3>b.Length) break;
                int marker=b[p++];
                if(marker==0xda || marker==0xd9) break;
                int len=BinaryPrimitives.ReadUInt16BigEndian(b[p..]);
                if(len<2 || p+len>b.Length) break;
                if(marker is 0xc0 or 0xc1 or 0xc2 && len>=8 && DimensionsOk(BinaryPrimitives.ReadUInt16BigEndian(b[(p+5)..]), BinaryPrimitives.ReadUInt16BigEndian(b[(p+3)..]))) return "jpg";
                p+=len;
            }
        }
        throw new TransferError(415,"Send a complete JPEG or PNG up to 32 megapixels.");
    }

    public static Bitmap Decode(string path)
    {
        using var file=File.OpenRead(path);
        using var src=Image.FromStream(file,true,true);
        var orient = src.PropertyIdList.Contains(0x112) ? src.GetPropertyItem(0x112)?.Value : null;
        int o = orient is {Length:>=2} ? BitConverter.ToUInt16(orient,0) : 1;
        src.RotateFlip(o switch { 2=>RotateFlipType.RotateNoneFlipX, 3=>RotateFlipType.Rotate180FlipNone,
            4=>RotateFlipType.Rotate180FlipX, 5=>RotateFlipType.Rotate90FlipX, 6=>RotateFlipType.Rotate90FlipNone,
            7=>RotateFlipType.Rotate270FlipX, 8=>RotateFlipType.Rotate270FlipNone, _=>RotateFlipType.RotateNoneFlipNone });
        var result=new Bitmap(src.Width,src.Height,PixelFormat.Format32bppArgb);
        using var g=Graphics.FromImage(result); g.CompositingMode=CompositingMode.SourceCopy;
        g.DrawImage(src,new Rectangle(0,0,src.Width,src.Height),0,0,src.Width,src.Height,GraphicsUnit.Pixel);
        return result;
    }
    public static void Thumbnail(Bitmap image,string path)
    {
        double scale=Math.Min(1,240.0/Math.Max(image.Width,image.Height));
        using var thumb=new Bitmap(Math.Max(1,(int)Math.Round(image.Width*scale)),Math.Max(1,(int)Math.Round(image.Height*scale)));
        using(var g=Graphics.FromImage(thumb)){g.InterpolationMode=InterpolationMode.HighQualityBicubic; g.DrawImage(image,0,0,thumb.Width,thumb.Height);}
        using var s=new FileStream(path,FileMode.CreateNew); thumb.Save(s,ImageFormat.Png); s.Flush(true);
    }
    public static string Name(string? name,string format)
    {
        var stem=Path.GetFileNameWithoutExtension(Path.GetFileName(name ?? ""));
        stem=new string(stem.Where(c=>char.IsLetterOrDigit(c)||c is '-' or '_' or ' ' or '.').Take(72).ToArray()).Trim(' ','.');
        if(stem.Length==0 || Regex.IsMatch(stem,@"^(CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³])($|\.)",RegexOptions.IgnoreCase|RegexOptions.CultureInvariant)) stem="Photo";
        return stem+"."+format;
    }
}

internal sealed class Inbox
{
    private readonly string inbox, incoming, pictures;
    private readonly object commit=new();
    private readonly SemaphoreSlim slots=new(2);
    public event Action<Receipt>? Arrived;
    public Inbox(Options opts)
    {
        inbox=Path.Combine(opts.Home,"received"); incoming=Path.Combine(opts.Home,"incoming"); pictures=opts.Pictures;
        Directory.CreateDirectory(inbox); Directory.CreateDirectory(incoming);
        foreach(string d in Directory.EnumerateDirectories(incoming,"stage-*"))
            if(!File.GetAttributes(d).HasFlag(FileAttributes.ReparsePoint)) Directory.Delete(d,true);
    }
    public string Folder(Receipt r)=>Path.Combine(inbox,r.Key);
    public string Original(Receipt r)=>Path.Combine(Folder(r),"original."+r.Format);
    public string Thumb(Receipt r)=>Path.Combine(Folder(r),"thumbnail.png");
    public Receipt? Find(string? key) {
        if(key==null || !Regex.IsMatch(key,"^[a-f0-9]{32}-[a-f0-9]{32}$")) return null;
        string file=Path.Combine(inbox,key,"receipt.json"); return File.Exists(file)?Disk.Read<Receipt>(file):null;
    }
    public List<Receipt> Recent()=>Directory.EnumerateDirectories(inbox).Select(d=>Find(Path.GetFileName(d))).OfType<Receipt>().OrderByDescending(r=>r.Received).ToList();
    public bool WasNotified(Receipt r)=>File.Exists(Path.Combine(Folder(r),"notified"));
    public void Notified(Receipt r)=>Disk.Write(Path.Combine(Folder(r),"notified"),[]);
    public async Task<Receipt> Accept(Peer peer,Guid id,string digest,string? name,Stream body,long? length,CancellationToken cancel)
    {
        if(length is > Photo.MaxBytes) throw new TransferError(413,"This photo exceeds the 24 MiB limit.");
        if(!Regex.IsMatch(digest,"^[a-f0-9]{64}$")) throw new TransferError(400,"A SHA-256 photo digest is required.");
        if(!await slots.WaitAsync(0,cancel)) throw new TransferError(429,"The receiver is finishing another photo. Retry in a moment.");
        string key=peer.Id+"-"+id.ToString("N"), stage=Path.Combine(incoming,"stage-"+Guid.NewGuid().ToString("N"));
        try {
            Directory.CreateDirectory(stage); var part=Path.Combine(stage,"upload.tmp"); long bytes=0;
            using var hasher=IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            using(var outFile=new FileStream(part,FileMode.CreateNew,FileAccess.Write,FileShare.None,65536,true)) {
                byte[] chunk=new byte[65536]; int n;
                while((n=await body.ReadAsync(chunk,cancel))>0) {
                    bytes+=n; if(bytes>Photo.MaxBytes) throw new TransferError(413,"This photo exceeds the 24 MiB limit.");
                    hasher.AppendData(chunk,0,n); await outFile.WriteAsync(chunk.AsMemory(0,n),cancel);
                }
                outFile.Flush(true);
            }
            if(bytes==0 || length.HasValue && bytes!=length || !Disk.Equal(Disk.Hex(hasher.GetHashAndReset()),digest))
                throw new TransferError(422,"The complete photo did not arrive. Retry the same shot.");
            Receipt? Existing() {
                var old=Find(key);
                if(old!=null && old.Sha256!=digest) throw new TransferError(409,"This transfer ID already belongs to another photo.");
                return old;
            }
            lock(commit) { if(Existing() is {} old) return old; }
            string format=Photo.Inspect(await File.ReadAllBytesAsync(part,cancel)); int width,height;
            try {
                using var bitmap=Photo.Decode(part); width=bitmap.Width; height=bitmap.Height;
                Photo.Thumbnail(bitmap,Path.Combine(stage,"thumbnail.png"));
            } catch(Exception ex) when(ex is ArgumentException or OutOfMemoryException or System.Runtime.InteropServices.ExternalException) {
                throw new TransferError(415,"Windows could not decode the photo. Try a JPEG or PNG.");
            }
            var receipt=new Receipt(key,id.ToString("D"),peer.Name,Photo.Name(name,format),format,bytes,digest,width,height,DateTimeOffset.UtcNow);
            File.Move(part,Path.Combine(stage,"original."+format)); Disk.JsonWrite(Path.Combine(stage,"receipt.json"),receipt);
            lock(commit){
                if(Existing() is {} old) return old;
                Directory.Move(stage,Folder(receipt)); // One same-volume rename publishes bytes, thumbnail and receipt together.
            }
            Arrived?.Invoke(receipt); return receipt;
        } finally { try { if(Directory.Exists(stage)) Directory.Delete(stage,true); } finally { slots.Release(); } }
    }
    public string Save(Receipt r)
    {
        Directory.CreateDirectory(pictures);
        var tmp=Path.Combine(pictures,".pastebound-"+Guid.NewGuid().ToString("N")+".tmp");
        try {
            using(var src=File.OpenRead(Original(r))) using(var dst=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None)){src.CopyTo(dst);dst.Flush(true);}
            for(int i=1;;i++){
                var name=i==1?r.FileName:$"{Path.GetFileNameWithoutExtension(r.FileName)} ({i}){Path.GetExtension(r.FileName)}";
                var dest=Path.Combine(pictures,name);
                try{ File.Move(tmp,dest,false); return dest; }
                catch(IOException) when(File.Exists(dest) || Directory.Exists(dest)){ }
            }
        } finally { File.Delete(tmp); }
    }
}
