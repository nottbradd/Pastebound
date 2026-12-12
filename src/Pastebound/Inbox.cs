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
    // Check the envelope and pixel budget without allocating a byte[] the size of the upload.
    // This is only a preflight. Windows must still decode the complete file.
    private static string Inspect(Stream file,out int orientation)
    {
        orientation=0;
        static TransferError Invalid()=>new(415,"Send a complete JPEG or PNG up to 32 megapixels.");
        if(file.Length<8)throw Invalid();
        Span<byte> header=stackalloc byte[24];
        file.ReadExactly(header[..8]);
        if(file.Length>32 && header[..8].SequenceEqual(new byte[]{137,80,78,71,13,10,26,10})){
            file.ReadExactly(header[8..]);
            if(!header.Slice(12,4).SequenceEqual("IHDR"u8) ||
                !DimensionsOk(BinaryPrimitives.ReadUInt32BigEndian(header[16..]),BinaryPrimitives.ReadUInt32BigEndian(header[20..])))
                throw Invalid();
            file.Position=file.Length-8;
            file.ReadExactly(header[..4]);
            if(!header[..4].SequenceEqual("IEND"u8))throw Invalid();
            orientation=PngOrientation.Read(file);
            return "png";
        }
        if(header[0]!=255 || header[1]!=216)throw Invalid();
        file.Position=file.Length-2;
        if(file.ReadByte()!=255 || file.ReadByte()!=217)throw Invalid();
        file.Position=2;
        while(file.Position+4<file.Length && file.ReadByte()==255){
            int marker;
            do { marker=file.ReadByte(); } while(marker==255);
            if(marker is -1 or 0xda or 0xd9 || file.Position+2>file.Length)break;
            file.ReadExactly(header[..2]);
            int length=BinaryPrimitives.ReadUInt16BigEndian(header);
            if(length<2 || file.Position+length-2>file.Length)break;
            if(marker is 0xc0 or 0xc1 or 0xc2){
                if(length<8)break;
                file.ReadExactly(header[..5]);
                if(DimensionsOk(BinaryPrimitives.ReadUInt16BigEndian(header[3..]),BinaryPrimitives.ReadUInt16BigEndian(header[1..])))return "jpg";
                break;
            }
            file.Position+=length-2;
        }
        throw Invalid();
    }

    private static void Orient(Image src,int o)
    {
        if(o==0 && src.PropertyIdList.Contains(0x112) && src.GetPropertyItem(0x112)?.Value is {Length:>=2} bytes)
            o=BitConverter.ToUInt16(bytes,0);
        if(o is >=2 and <=8)
            src.RotateFlip(o switch { 2=>RotateFlipType.RotateNoneFlipX, 3=>RotateFlipType.Rotate180FlipNone,
                4=>RotateFlipType.Rotate180FlipX, 5=>RotateFlipType.Rotate90FlipX, 6=>RotateFlipType.Rotate90FlipNone,
                7=>RotateFlipType.Rotate270FlipX, _=>RotateFlipType.Rotate270FlipNone });
    }

    public static Bitmap Decode(string path,string? expected=null)
    {
        using var file=File.OpenRead(path);
        if(expected!=null){
            if(file.Length>MaxBytes || !Disk.Equal(Disk.Hex(SHA256.HashData(file)),expected))
                throw new InvalidDataException("Stored photo does not match the receipt.");
            file.Position=0;
        }
        Inspect(file,out int orientation);
        file.Position=0;
        using var src=Image.FromStream(file,true,true);
        Orient(src,orientation);
        var result=new Bitmap(src.Width,src.Height,PixelFormat.Format32bppArgb);
        try {
            using var g=Graphics.FromImage(result);
            g.CompositingMode=CompositingMode.SourceCopy;
            g.DrawImage(src,new Rectangle(0,0,src.Width,src.Height),0,0,src.Width,src.Height,GraphicsUnit.Pixel);
            return result;
        }catch { result.Dispose();throw; }
    }

    public static (string Format,int Width,int Height) Prepare(string path,string preview)
    {
        using var file=File.OpenRead(path);
        var format=Inspect(file,out int orientation);
        file.Position=0;
        try {
            using var src=Image.FromStream(file,true,true);
            if(!DimensionsOk(src.Width,src.Height))throw new TransferError(415,"This image is too large.");
            Orient(src,orientation);
            // Draw directly from the oriented decoder while its backing stream remains open.
            Thumbnail(src,preview);
            return (format,src.Width,src.Height);
        } catch(Exception ex) when(ex is ArgumentException or OutOfMemoryException or System.Runtime.InteropServices.ExternalException) {
            throw new TransferError(415,"Windows could not decode the photo. Try a JPEG or PNG.");
        }
    }
    public static void Thumbnail(Image image,string path)
    {
        double scale=Math.Min(1,240.0/Math.Max(image.Width,image.Height));
        using var thumb=new Bitmap(Math.Max(1,(int)Math.Round(image.Width*scale)),Math.Max(1,(int)Math.Round(image.Height*scale)));
        using(var g=Graphics.FromImage(thumb)){g.InterpolationMode=InterpolationMode.HighQualityBicubic; g.DrawImage(image,0,0,thumb.Width,thumb.Height);}
        using var s=new FileStream(path,FileMode.CreateNew);
        try { thumb.Save(s,ImageFormat.Png); }
        catch(System.Runtime.InteropServices.ExternalException ex){throw new IOException("Could not store the thumbnail.",ex);}
        s.Flush(true);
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
    private readonly string inbox, incoming, pictures, home;
    private readonly object commit=new();
    private readonly SemaphoreSlim slots=new(2);
    private static readonly int[] RenameDelays={20,40,80,160,320,400};
    private static bool Contended(Exception e)=>e is IOException or UnauthorizedAccessException &&
        (e.HResult & 0xffff) is 5 or 32 or 33; // access denied, sharing violation or lock violation
    public event Action<Receipt>? Arrived;
    public Inbox(Options opts)
    {
        home=opts.Home;
        inbox=Path.Combine(opts.Home,"received"); incoming=Path.Combine(opts.Home,"incoming"); pictures=opts.Pictures;
        Directory.CreateDirectory(inbox); Directory.CreateDirectory(incoming);
        foreach(string d in Directory.EnumerateDirectories(incoming,"stage-*"))
            if(Guid.TryParseExact(Path.GetFileName(d)[6..],"N",out _))DiscardStage(d);
    }
    private static void DiscardStage(string path)
    {
        try {
            if(Directory.Exists(path) && !File.GetAttributes(path).HasFlag(FileAttributes.ReparsePoint))
                Directory.Delete(path,true);
        } catch(Exception e) when(e is IOException or UnauthorizedAccessException) {
            // A retained staging directory is private. Retry cleanup on the next launch.
            // Cleanup must never turn a valid duplicate receipt into an HTTP 500.
        }
    }
    public string Folder(Receipt r)=>Path.Combine(inbox,r.Key);
    public string Original(Receipt r)=>Path.Combine(Folder(r),"original."+r.Format);
    public string Thumb(Receipt r)=>Path.Combine(Folder(r),"thumbnail.png");
    private static readonly Regex KeyPattern=new(@"\A[a-f0-9]{32}-[a-f0-9]{32}\z");
    private static readonly Regex DigestPattern=new(@"\A[a-f0-9]{64}\z");
    private static bool Valid(Receipt r,string key)=>
        r.Key==key && Guid.TryParseExact(r.Id,"D",out var id) && key.EndsWith(id.ToString("N"),StringComparison.Ordinal) &&
        r.Sender is {Length:>0 and <=40} && r.Format is "png" or "jpg" && r.Bytes is >0 and <=Photo.MaxBytes &&
        r.Width is >0 and <=16384 && r.Height is >0 and <=16384 && (long)r.Width*r.Height<=32_000_000 &&
        r.Sha256!=null && DigestPattern.IsMatch(r.Sha256) && r.FileName is {Length:>0 and <=76} &&
        r.FileName==Photo.Name(r.FileName,r.Format);

    public Receipt? Find(string? key)
    {
        if(key==null || !KeyPattern.IsMatch(key))return null;
        return ReadReceipt(new DirectoryInfo(Path.Combine(inbox,key)));
    }
    private static Receipt? ReadReceipt(DirectoryInfo dir)
    {
        var key=dir.Name;
        var file=new FileInfo(Path.Combine(dir.FullName,"receipt.json"));
        try {
            if(!dir.Exists || dir.Attributes.HasFlag(FileAttributes.ReparsePoint) ||
               !file.Exists || file.Attributes.HasFlag(FileAttributes.ReparsePoint) || file.Length>8192)return null;
            var r=Disk.Read<Receipt>(file.FullName);
            return r!=null && Valid(r,key)?r:null;
        }catch(Exception ex) when(ex is IOException or UnauthorizedAccessException or System.Text.Json.JsonException or ArgumentException){
            // Isolate the bad row without changing any of the user's stored files.
            return null;
        }
    }
    public List<Receipt> Recent()
    {
        try {
            return new DirectoryInfo(inbox).EnumerateDirectories().Where(d=>KeyPattern.IsMatch(d.Name))
                .Select(ReadReceipt).OfType<Receipt>().OrderByDescending(r=>r.Received).ToList();
        }catch(Exception e) when(e is IOException or UnauthorizedAccessException){
            Disk.Failure(home,"Recent",e);
            return [];
        }
    }
    // Claim the existing M1 marker before any visual side effect. A crash can leave a
    // missed popup recoverable in Recent photos, never a duplicate after restart.
    public bool ClaimAlert(Receipt r)
    {
        var file=Path.Combine(Folder(r),"notified");
        try{using var marker=new FileStream(file,FileMode.CreateNew,FileAccess.Write,FileShare.Read);marker.Flush(true);return true;}
        catch(IOException) when(File.Exists(file)){return false;}
    }
    public async Task<Receipt> Accept(Peer peer,Guid id,string digest,string? name,Stream body,long? length,CancellationToken cancel)
    {
        if(length is > Photo.MaxBytes) throw new TransferError(413,"This photo exceeds the 24 MiB limit.");
        if(!DigestPattern.IsMatch(digest)) throw new TransferError(400,"A SHA-256 photo digest is required.");
        if(!await slots.WaitAsync(0,cancel)) throw new TransferError(429,"The receiver is finishing another photo. Retry in a moment.");
        string key=peer.Id+"-"+id.ToString("N"), stage=Path.Combine(incoming,"stage-"+Guid.NewGuid().ToString("N"));
        try {
            Directory.CreateDirectory(stage); var part=Path.Combine(stage,"upload.tmp"); long bytes=0;
            using var hasher=IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            using(var outFile=new FileStream(part,FileMode.CreateNew,FileAccess.Write,FileShare.None,65536,true)) {
                var pool=System.Buffers.ArrayPool<byte>.Shared;
                var chunk=pool.Rent(65536);
                try {
                    int n;
                    while((n=await body.ReadAsync(chunk.AsMemory(0,65536),cancel))>0) {
                        bytes+=n; if(bytes>Photo.MaxBytes) throw new TransferError(413,"This photo exceeds the 24 MiB limit.");
                        hasher.AppendData(chunk,0,n); await outFile.WriteAsync(chunk.AsMemory(0,n),cancel);
                    }
                } finally {pool.Return(chunk,clearArray:true);}
                outFile.Flush(true);
            }
            if(bytes==0 || length.HasValue && bytes!=length || !Disk.Equal(Disk.Hex(hasher.GetHashAndReset()),digest))
                throw new TransferError(422,"The complete photo did not arrive. Retry the same shot.");
            Receipt? Existing() {
                if(!Directory.Exists(Path.Combine(inbox,key)))return null;
                var old=Find(key);
                if(old==null)throw new TransferError(409,"The saved receipt is unreadable. Keep this shot and check the receiver storage.");
                if(old.Sha256!=digest || old.Bytes!=bytes)throw new TransferError(409,"This transfer ID already belongs to another photo.");
                return old;
            }
            if(Existing() is {} existing)return await VerifyReplay(existing,cancel);
            cancel.ThrowIfCancellationRequested();
            var (format,width,height)=Photo.Prepare(part,Path.Combine(stage,"thumbnail.png"));
            var receipt=new Receipt(key,id.ToString("D"),peer.Name,Photo.Name(name,format),format,bytes,digest,width,height,DateTimeOffset.UtcNow);
            File.Move(part,Path.Combine(stage,"original."+format)); Disk.JsonWrite(Path.Combine(stage,"receipt.json"),receipt);
            for(int attempt=0;;attempt++){
                // A Windows handle can briefly prevent a directory rename even after our streams close.
                // Wait outside the lock, then re-check for a concurrent commit of this transfer ID.
                Receipt? winner;
                lock(commit){
                    winner=Existing();
                    if(winner==null){
                        try {
                            Directory.Move(stage,Folder(receipt)); // Publish bytes, thumbnail and receipt together.
                            break;
                        } catch(Exception ex) when(attempt<RenameDelays.Length && Contended(ex)){ }
                    }
                }
                if(winner!=null)return await VerifyReplay(winner,cancel);
                await Task.Delay(RenameDelays[attempt],cancel);
            }
            // Once committed, a failed UI callback must not change the transport result.
            try {Arrived?.Invoke(receipt);} catch(Exception ex){Disk.Failure(home,"Arrival",ex);}
            return receipt;
        } finally { try { DiscardStage(stage); } finally { slots.Release(); } }
    }
    private async Task<Receipt> VerifyReplay(Receipt old,CancellationToken cancel)
    {
        // The sender discards its draft on success. A receipt alone cannot establish that the
        // original still exists. Never replace damaged data or take the commit lock while hashing.
        var path=Original(old);
        if(File.Exists(path) && !File.GetAttributes(path).HasFlag(FileAttributes.ReparsePoint)){
            await using var stream=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read,65536,true);
            if(stream.Length==old.Bytes &&
                Disk.Equal(Disk.Hex(await SHA256.HashDataAsync(stream,cancel)),old.Sha256))return old;
        }
        throw new TransferError(409,"The original on this PC is missing or damaged. Keep the shot and restore the original before retrying.");
    }
    public string Save(Receipt r)
    {
        Directory.CreateDirectory(pictures);
        var tmp=Path.Combine(pictures,".pastebound-"+Guid.NewGuid().ToString("N")+".tmp");
        try {
            using(var src=File.OpenRead(Original(r)))
            using(var dst=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None))
            using(var hash=IncrementalHash.CreateHash(HashAlgorithmName.SHA256)){
                if(src.Length!=r.Bytes)throw new InvalidDataException("Stored photo has a different size.");
                var buffer=new byte[65536];
                int n;
                while((n=src.Read(buffer))>0){hash.AppendData(buffer,0,n);dst.Write(buffer,0,n);}
                if(dst.Length!=r.Bytes || !Disk.Equal(Disk.Hex(hash.GetHashAndReset()),r.Sha256))
                    throw new InvalidDataException("The stored original no longer matches its receipt.");
                dst.Flush(true);
            }
            for(int i=1;;i++){
                var name=i==1?r.FileName:$"{Path.GetFileNameWithoutExtension(r.FileName)} ({i}){Path.GetExtension(r.FileName)}";
                var dest=Path.Combine(pictures,name);
                try{ File.Move(tmp,dest,false); return dest; }
                catch(IOException) when(File.Exists(dest) || Directory.Exists(dest)){ }
            }
        } finally { File.Delete(tmp); }
    }
}
