using System.Reflection;
using System.Security.Authentication;
using System.Text.Json;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Server.Kestrel.Core;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace Pastebound;

internal sealed class LocalServer(Options options, Identity identity, Pairing pairing, Inbox inbox)
{
    private WebApplication? app;
    public event Action? Paired;
    private const string Cookie="__Host-pastebound";
    private static readonly Dictionary<string,(string File,string Mime)> Files=new(){
        ["/"]=("index.html","text/html; charset=utf-8"),["/sender.js"]=("sender.js","text/javascript"),
        ["/style.css"]=("style.css","text/css"),["/sw.js"]=("sw.js","text/javascript"),
        ["/mark.svg"]=("mark.svg","image/svg+xml"),["/icon.png"]=("icon.png","image/png"),
        ["/manifest.webmanifest"]=("manifest.webmanifest","application/manifest+json")
    };
    public async Task Start()
    {
        var builder=WebApplication.CreateSlimBuilder(new WebApplicationOptions{ Args=[], ContentRootPath=AppContext.BaseDirectory });
        builder.Logging.ClearProviders(); // Never log the invitation, request bodies or the cookie.
        builder.WebHost.ConfigureKestrel(k=>{
            k.AddServerHeader=false; k.Limits.MaxRequestBodySize=Photo.MaxBytes; k.Limits.MaxConcurrentConnections=24;
            k.Limits.RequestHeadersTimeout=TimeSpan.FromSeconds(10); k.Limits.KeepAliveTimeout=TimeSpan.FromSeconds(25);
            k.Listen(options.Address,options.Port,l=>{l.Protocols=HttpProtocols.Http1AndHttp2;
                l.UseHttps(t=>{t.ServerCertificate=identity.Server;t.SslProtocols=SslProtocols.Tls12|SslProtocols.Tls13;});});
            k.Listen(options.Address,options.Port+1,l=>l.Protocols=HttpProtocols.Http1);
        });
        app=builder.Build();
        app.Run(Handle);
        await app.StartAsync();
    }
    public async Task Stop() {
        if(app==null)return;
        using var deadline=new CancellationTokenSource(TimeSpan.FromSeconds(4));
        try {await app.StopAsync(deadline.Token);} finally {await app.DisposeAsync();}
    }
    private async Task Handle(HttpContext c)
    {
        var req=c.Request; var res=c.Response; var path=req.Path.Value ?? "";
        res.Headers.CacheControl="no-store"; res.Headers.XContentTypeOptions="nosniff"; res.Headers["Referrer-Policy"]="no-referrer";
        try {
            if(c.Connection.RemoteIpAddress is not {} remote || !Options.IsLocal(remote) ||
                req.Host.Host!=options.Address.ToString() || req.Host.Port!=c.Connection.LocalPort)
                throw new TransferError(403,"Use this receiver’s local address.");
            if(!req.IsHttps){
                const string prefix="/trust/";
                if(req.Method=="GET" && path.StartsWith(prefix,StringComparison.Ordinal) && path.EndsWith(".cer") &&
                    pairing.CanDownload(path[prefix.Length..^4])) {
                    res.ContentType="application/x-x509-ca-cert";res.Headers.ContentDisposition="attachment; filename=Pastebound-Local.cer";
                    await res.Body.WriteAsync(identity.Root);return;
                }
                throw new TransferError(404,"Use the secure pairing QR on the receiver.");
            }
            res.Headers.ContentSecurityPolicy="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob:; media-src 'self' blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'";
            res.Headers["Permissions-Policy"]="camera=(self), microphone=(), geolocation=()";
            if(req.Method=="GET" && Files.TryGetValue(path,out var asset)){
                using var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("Pastebound.Sender."+asset.File)!;
                res.ContentType=asset.Mime; await stream.CopyToAsync(res.Body,c.RequestAborted); return;
            }
            if(req.Headers.Origin.Count>0 && req.Headers.Origin.ToString()!=options.Origin)
                throw new TransferError(403,"Open the sender on this receiver.");
            if(req.Method=="POST" && req.Headers["X-Pastebound"]!="1")
                throw new TransferError(403,"Use the paired Pastebound sender.");
            if(req.Method=="POST" && path=="/api/pair"){
                if(req.ContentLength is null or > 2048 || !req.HasJsonContentType()) throw new TransferError(400,"Invalid pairing request.");
                var input=await req.ReadFromJsonAsync<PairRequest>(c.RequestAborted);
                string? token=pairing.Redeem(input?.Invite ?? "", input?.Name ?? "iPhone");
                if(token==null) throw new TransferError(403,"This pairing code expired or was already used. Open Pair iPhone on the PC for a new code.");
                res.Cookies.Append(Cookie,token,new CookieOptions{HttpOnly=true,Secure=true,SameSite=SameSiteMode.Strict,Path="/",MaxAge=TimeSpan.FromDays(365)});
                try{Paired?.Invoke();}catch(Exception e){Disk.Failure(options.Home,"Pair callback",e);}
                await res.WriteAsJsonAsync(new {receiver=Environment.MachineName,token=req.Headers["X-Pastebound-Client"]=="shortcut"?token:null}); return;
            }
            var bearer=req.Headers.Authorization.ToString();
            var peer=pairing.Authenticate(bearer.StartsWith("Bearer ",StringComparison.Ordinal)?bearer[7..]:req.Cookies[Cookie]??"");
            if(peer==null) throw new TransferError(401,"This phone is not paired. Scan a fresh pairing code on the PC.");
            if(req.Method=="GET" && path=="/api/device"){await res.WriteAsJsonAsync(new{receiver=Environment.MachineName});return;}
            if(req.Method=="POST" && path.StartsWith("/api/photos/",StringComparison.Ordinal)){
                const string suffix="/repair";
                var target=path[12..];
                bool repair=target.EndsWith(suffix,StringComparison.Ordinal);
                var transfer=repair?target[..^suffix.Length]:target;
                if(!Guid.TryParseExact(transfer,"D",out var id))throw new TransferError(404,"Unknown transfer.");
                var flag=req.Headers["X-Pastebound-Repair"];
                if(repair ? flag.Count!=1 || flag[0]!="1" : flag.Count!=0)
                    throw new TransferError(400,"Use the repair action for a damaged original.");
                var receipt=await inbox.Accept(peer,id,req.Headers["X-Photo-SHA256"].ToString(),req.Headers["X-Photo-Name"].ToString(),req.Body,req.ContentLength,c.RequestAborted,repair);
                await res.WriteAsJsonAsync(new{status="received",id=receipt.Id,sha256=receipt.Sha256,bytes=receipt.Bytes,receiver=Environment.MachineName}); return;
            }
            throw new TransferError(404,"This address is not part of Pastebound.");
        }
        catch(Exception ex) when(!res.HasStarted && !c.RequestAborted.IsCancellationRequested) {
            res.StatusCode=ex switch {TransferError e=>e.Status, Microsoft.AspNetCore.Http.BadHttpRequestException e=>e.StatusCode,
                JsonException=>400, IOException or UnauthorizedAccessException=>503, _=>500};
            if(res.StatusCode>=500)Disk.Failure(options.Home,"Receive",ex);
            var message=ex is TransferError ? ex.Message : res.StatusCode<500 ? "The request was incomplete. Retry the photo." :
                path=="/api/pair" ? "Windows could not save this pairing. Check storage access on the PC and try again." :
                "Windows could not finish receiving the photo. Check free disk space and folder access, then retry.";
            if(ex is TransferError {Code:{ } code})await res.WriteAsJsonAsync(new{error=message,code});
            else await res.WriteAsJsonAsync(new{error=message});
        }
    }
    private sealed record PairRequest(string? Invite,string? Name);
}
