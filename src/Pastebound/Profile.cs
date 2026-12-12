using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Text.Json;

namespace Pastebound;

internal sealed record Options(string Home, string Pictures, IPAddress Address, int Port)
{
    public string Origin => $"https://{Address}:{Port}";
    public static bool IsLocal(IPAddress address)
    {
        if (address.IsIPv4MappedToIPv6) address = address.MapToIPv4();
        if (IPAddress.IsLoopback(address)) return true;
        var b = address.GetAddressBytes();
        return b.Length == 4 && (b[0] == 10 || b[0] == 192 && b[1] == 168 ||
            b[0] == 172 && b[1] is >= 16 and <= 31);
    }
    public static Options Read(string[] args)
    {
        string? Arg(string key) { int i = Array.IndexOf(args, key); return i >= 0 && i + 1 < args.Length ? args[i+1] : null; }
        var home = Arg("--profile") ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Pastebound");
        var pictures = Arg("--pictures") ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyPictures), "Pastebound");
        var local = NetworkInterface.GetAllNetworkInterfaces().Where(n => n.OperationalStatus == OperationalStatus.Up &&
            n.NetworkInterfaceType != NetworkInterfaceType.Loopback).OrderByDescending(n => n.GetIPProperties().GatewayAddresses.Count > 0)
            .SelectMany(n => n.GetIPProperties().UnicastAddresses).Select(u => u.Address)
            .FirstOrDefault(a => a.AddressFamily == AddressFamily.InterNetwork && IsLocal(a));
        var ip = Arg("--address") is { } a ? IPAddress.Parse(a) : local ?? IPAddress.Loopback;
        int port = int.Parse(Arg("--port") ?? "47831");
        if (ip.AddressFamily != AddressFamily.InterNetwork || !IsLocal(ip) || port is < 1024 or > 65534)
            throw new ArgumentException("Choose an IPv4 address on your private LAN and a port from 1024 to 65534.");
        return new(Path.TrimEndingDirectorySeparator(Path.GetFullPath(home)), Path.GetFullPath(pictures), ip, port);
    }
}

internal static class Disk
{
    private static readonly object logGate=new();
    public static FileStream AcquireProfile(string home)=>
        new(Path.Combine(home,"writer.lock"),FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None);
    public static void Failure(string home,string operation,Exception error)
    {
        try{
            lock(logGate){
                var file=new FileInfo(Path.Combine(home,"receiver.log"));
                if(file.Exists && (file.Length>=256*1024 || file.Attributes.HasFlag(FileAttributes.ReparsePoint)))return;
                File.AppendAllText(file.FullName,$"{DateTimeOffset.UtcNow:u} {operation}: {error.GetType().Name} {error.HResult:X8}\n");
            }
        }catch(Exception e) when(e is IOException or UnauthorizedAccessException){ }
    }
    internal static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    public static void Write(string path, byte[] data)
    {
        string tmp = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try {
            using (var f = new FileStream(tmp, FileMode.CreateNew, FileAccess.Write, FileShare.None)) { f.Write(data); f.Flush(true); }
            File.Move(tmp, path, true);
        } finally { File.Delete(tmp); }
    }
    public static void JsonWrite<T>(string path, T value) => Write(path, JsonSerializer.SerializeToUtf8Bytes(value, Json));
    public static T Read<T>(string path) => JsonSerializer.Deserialize<T>(File.ReadAllBytes(path), Json)!;
    public static string Hex(byte[] value) => Convert.ToHexString(value).ToLowerInvariant();
    public static string Hash(string value) => Hex(SHA256.HashData(Encoding.UTF8.GetBytes(value)));
    public static string RandomToken() => Hex(RandomNumberGenerator.GetBytes(32));
    public static bool Equal(string a, string b) => CryptographicOperations.FixedTimeEquals(Encoding.UTF8.GetBytes(a), Encoding.UTF8.GetBytes(b));
}

internal sealed class Identity : IDisposable
{
    public X509Certificate2 Server { get; }
    public byte[] Root { get; }
    public string Fingerprint => Disk.Hex(SHA256.HashData(Root)).ToUpperInvariant();
    public Identity(Options options)
    {
        var file = Path.Combine(options.Home, "identity.dat");
        var entropy = "Pastebound local TLS v1"u8.ToArray();
        Bundle Read(string path){
            var json=ProtectedData.Unprotect(File.ReadAllBytes(path),entropy,DataProtectionScope.CurrentUser);
            return JsonSerializer.Deserialize<Bundle>(json)??throw new InvalidDataException("Unreadable receiver identity.");
        }
        // A temporary network change or offline startup must never replace the paired
        // identity. M1 and M1.5 continue to understand the original identity.dat.
        var old=File.Exists(file)?Read(file):null;
        if(old!=null && old.Address!=options.Address.ToString()){
            file=Path.Combine(options.Home,"identity-"+Disk.Hash(options.Address.ToString())[..24]+".dat");
            old=File.Exists(file)?Read(file):null;
        }
        if (old!=null) {
            var cert = X509CertificateLoader.LoadPkcs12(old.Pfx, "", X509KeyStorageFlags.UserKeySet);
            if (old.Address == options.Address.ToString() && cert.NotAfter.ToUniversalTime() > DateTime.UtcNow.AddDays(1)) {
                Root = old.Root; Server = cert; return;
            }
            cert.Dispose();
        }
        var now = DateTimeOffset.UtcNow;
        // Only the public root survives issuance. The persisted key belongs to a non-CA TLS leaf.
        using var rootKey = RSA.Create(3072);
        var rootReq = new CertificateRequest("CN=Pastebound " + Environment.MachineName + " Local Root", rootKey, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
        rootReq.CertificateExtensions.Add(new X509BasicConstraintsExtension(true, true, 0, true));
        rootReq.CertificateExtensions.Add(new X509KeyUsageExtension(X509KeyUsageFlags.KeyCertSign, true));
        rootReq.CertificateExtensions.Add(new X509SubjectKeyIdentifierExtension(rootReq.PublicKey, false));
        using var ca = rootReq.CreateSelfSigned(now.AddDays(-1), now.AddYears(2));
        using var leafKey = RSA.Create(2048);
        var req = new CertificateRequest("CN=Pastebound Receiver", leafKey, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
        var san = new SubjectAlternativeNameBuilder(); san.AddIpAddress(options.Address); req.CertificateExtensions.Add(san.Build());
        req.CertificateExtensions.Add(new X509BasicConstraintsExtension(false,false,0,true));
        req.CertificateExtensions.Add(new X509EnhancedKeyUsageExtension(new OidCollection {new Oid("1.3.6.1.5.5.7.3.1")}, false));
        req.CertificateExtensions.Add(new X509KeyUsageExtension(X509KeyUsageFlags.DigitalSignature | X509KeyUsageFlags.KeyEncipherment, true));
        using var pub = req.Create(ca, now.AddHours(-1), now.AddDays(350), RandomNumberGenerator.GetBytes(16));
        using var leaf = pub.CopyWithPrivateKey(leafKey);
        Root = ca.Export(X509ContentType.Cert);
        var pfx = leaf.Export(X509ContentType.Pfx, "");
        Disk.Write(file, ProtectedData.Protect(JsonSerializer.SerializeToUtf8Bytes(new Bundle(options.Address.ToString(), Root, pfx)), entropy, DataProtectionScope.CurrentUser));
        // Windows Schannel requires a named key container during the handshake.
        Server = X509CertificateLoader.LoadPkcs12(pfx, "", X509KeyStorageFlags.UserKeySet);
    }
    private record Bundle(string Address, byte[] Root, byte[] Pfx);
    public void Dispose() => Server.Dispose();
}

internal sealed record Peer(string Id, string Name, string TokenHash);
internal sealed class Pairing
{
    private readonly string file;
    private readonly object gate = new();
    private List<Peer> peers;
    private string? invite, certTicket;
    private DateTimeOffset until;
    public bool Unavailable { get; }
    public const string Recovery="Pairing data could not be read. Check access or restore devices.json from your backup, then relaunch. Received photos are still available.";
    public bool HasPeers { get { lock(gate) return peers.Count != 0; } }
    public Pairing(string home)
    {
        file=Path.Combine(home,"devices.json");
        try {
            peers=Disk.Read<List<Peer>>(file);
            if(peers==null || peers.Any(p=>p==null || !Guid.TryParseExact(p.Id,"N",out _) ||
                p.Id!=p.Id.ToLowerInvariant() || p.Name is not {Length:>0 and <=40} ||
                p.TokenHash is not {Length:64} || !p.TokenHash.All(char.IsAsciiHexDigit)))
                throw new InvalidDataException();
        }catch(FileNotFoundException){peers=[];}
        catch(Exception e) when(e is JsonException or InvalidDataException or IOException or UnauthorizedAccessException){
            // Never silently reset unreadable credentials or overwrite them on re-pair.
            peers=[];Unavailable=true;Disk.Failure(home,"Read pairings",e);
        }
    }
    public (string Invite, string Cert, DateTimeOffset Until) Open()
    {
        if(Unavailable)throw new InvalidDataException(Recovery);
        lock(gate) { until = DateTimeOffset.UtcNow.AddMinutes(5); return (invite=Disk.RandomToken(), certTicket=Disk.RandomToken(), until); }
    }
    public void Close() { lock(gate) { invite = certTicket = null; } }
    public bool CanDownload(string ticket) { lock(gate) return certTicket != null && DateTimeOffset.UtcNow < until && Disk.Equal(certTicket,ticket); }
    public string? Redeem(string code, string name)
    {
        lock(gate) {
            if (invite == null || DateTimeOffset.UtcNow >= until || !Disk.Equal(invite,code)) return null;
            var token = Disk.RandomToken();
            var clean = new string(name.Where(c => char.IsLetterOrDigit(c) || c is ' ' or '-' or '’' or '\'').Take(40).ToArray()).Trim();
            var updated = peers.Append(new Peer(Guid.NewGuid().ToString("N"), clean.Length==0 ? "iPhone" : clean, Disk.Hash(token))).ToList();
            Disk.JsonWrite(file, updated); peers = updated; invite = certTicket = null; return token;
        }
    }
    public Peer? Authenticate(string token) { if(token.Length != 64) return null; var hash = Disk.Hash(token); lock(gate) return peers.Find(p => Disk.Equal(p.TokenHash,hash)); }
}
