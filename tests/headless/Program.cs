using System.Collections.Concurrent;
using System.Diagnostics;
using System.Net;
using System.Runtime.InteropServices;
using System.Text.Json;

namespace Pastebound;

// Same two-field response type as the UI. Never call Run("copy") from this program.
internal sealed record ActionResult(bool Success,string Message);

// No desktop entry point, hooks, clipboard publication, notifications or settings.
// The parent owns this temporary tree and receives lab responses over private pipes.
internal static class Lab
{
    [DllImport("user32.dll")] private static extern uint GetGuiResources(nint handle,uint kind);
    private static void Reply(object result) => Console.WriteLine(JsonSerializer.Serialize(result,Disk.Json));

    private static object Sample(){
        using var p=Process.GetCurrentProcess();
        return new { elapsed=Stopwatch.GetTimestamp(), cpuMs=p.TotalProcessorTime.TotalMilliseconds,
            working=p.WorkingSet64, peak=p.PeakWorkingSet64, privateBytes=p.PrivateMemorySize64,
            handles=p.HandleCount, gdi=GetGuiResources(p.Handle,0), threads=p.Threads.Count,
            managed=GC.GetTotalMemory(false), allocated=GC.GetTotalAllocatedBytes(true), gen2=GC.CollectionCount(2) };
    }

    // Test-only observation. Keep production classes free of instrumentation.
    private static T Field<T>(object source,string name) =>
        (T)source.GetType().GetField(name,System.Reflection.BindingFlags.Instance |
            System.Reflection.BindingFlags.NonPublic)!.GetValue(source)!;

    private static async Task<object> Retirement(PhotoActions actions, Receipt target)
    {
        var tasks=new List<Task<ClipboardImage>>();
        for(int i=0;i<10;i++){
            actions.Warm(target);
            var task=Field<Task<ClipboardImage>>(actions,"staged");
            tasks.Add(task);
            if(i==0 || i==9)await task.WaitAsync(TimeSpan.FromSeconds(12));
            actions.Release();
        }
        try {await Task.WhenAll(tasks).WaitAsync(TimeSpan.FromSeconds(15));}
        catch(OperationCanceledException){ }
        var blocks=tasks.Where(t=>t.IsCompletedSuccessfully).SelectMany(t=>
            new[]{Field<SafeHandle>(t.Result,"png"),Field<SafeHandle>(t.Result,"dib")}).ToArray();
        for(int i=0;i<200 && blocks.Any(b=>!b.IsClosed);i++)await Task.Delay(10);
        return new {total=tasks.Count,cancelled=tasks.Count(t=>t.IsCanceled),completed=tasks.Count(t=>t.IsCompletedSuccessfully),
            faulted=tasks.Count(t=>t.IsFaulted),closed=blocks.Count(b=>b.IsClosed)};
    }

    public static async Task Main(string[] args){
        var temp=Path.GetFullPath(Path.GetTempPath());
        if(args.Length!=2 || !System.Text.RegularExpressions.Regex.IsMatch(args[0],@"\APasteboundLab-[a-f0-9]{32}\z")
            || !int.TryParse(args[1],out var port) || port is < 49000 or > 65000)throw new ArgumentException();
        var home=Path.Combine(temp,args[0]);
        if(!File.Exists(Path.Combine(home,".disposable")) || File.GetAttributes(home).HasFlag(FileAttributes.ReparsePoint))
            throw new InvalidOperationException();
        var opts=new Options(Path.Combine(home,"profile"),Path.Combine(home,"export"),IPAddress.Loopback,port);
        Directory.CreateDirectory(opts.Home);
#if !BASELINE
        using var lease=Disk.AcquireProfile(opts.Home);
#endif
        using var identity=new Identity(opts);
        var pair=new Pairing(opts.Home);
        var inbox=new Inbox(opts);
        var seen=new ConcurrentQueue<string>();
        inbox.Arrived+=r=>{if(inbox.ClaimAlert(r))seen.Enqueue(r.Key);};
        var server=new LocalServer(opts,identity,pair,inbox);
        using var actions=new PhotoActions(inbox,(_,_)=>{},0);
        await server.Start();
        Reply(new{ready=true,root=Convert.ToBase64String(identity.Root)});
        try {
            while(Console.ReadLine() is {} line && line!="stop"){
                var cmd=line.Split(' ');
                try {
                    switch(cmd[0]){
                        case "sample": Reply(Sample()); break;
                        case "warm":
                            var target=inbox.Recent().First();
                            for(int i=0;i<12;i++){
                                actions.Warm(target);
                                await Task.Delay(25);
                                actions.Release();
                            }
                            Reply(true);break;
                        case "retire":Reply(await Retirement(actions,inbox.Recent().First()));break;
                        case "saveBurst":
                            var saveTarget=inbox.Recent().First();
                            var paths=await Task.WhenAll(Enumerable.Range(0,8).Select(_=>Task.Run(()=>inbox.Save(saveTarget))));
                            Reply(paths.Select(p=>Path.GetFileName(p)));break;
#if !BASELINE
                        case "historyProbe":
                            Reply(HistoryTiming.Run(inbox,cmd[1],cmd.ElementAtOrDefault(2)));
                            break;
                        case "orientation":
                            using(var metadata=File.OpenRead(Path.Combine(home,"metadata.png")))
                                Reply(PngOrientation.Read(metadata));
                            break;
#endif
                        case "move":
                            Directory.Move(Path.Combine(home,"hold"),Path.Combine(home,"moved"));Reply(true);break;
                        case "pixels":
                            var rec=inbox.Find(cmd[1])!;
#if BASELINE
                            using(var bitmap=Photo.Decode(inbox.Original(rec)))
#else
                            using(var bitmap=Photo.Decode(inbox.Original(rec),rec.Sha256))
#endif
                                bitmap.Save(Path.Combine(home,"decoded.png"),System.Drawing.Imaging.ImageFormat.Png);
                            Reply(true);break;
                        case "saveAction":Reply(await actions.Run("save",inbox.Find(cmd[1])!));break;
#if !BASELINE
                        case "lock":
                            using(var again=Disk.AcquireProfile(opts.Home+Path.DirectorySeparatorChar))Reply(false);
                            break;
#endif
                        case "collected":
                            GC.Collect(); GC.WaitForPendingFinalizers(); GC.Collect();
                            Reply(Sample()); break;
                        case "pair":
                            var (invite,cert,_)=pair.Open(); Reply(new {invite,cert}); break;
                        case "close":pair.Close();Reply(true);break;
                        case "alerts":Reply(seen.ToArray());break;
                        case "badObserver":
                            inbox.Arrived+=_=>throw new IOException("synthetic observer");
                            Reply(true);break;
                        case "claim":Reply(inbox.ClaimAlert(inbox.Find(cmd[1])!));break;
                        case "save":Reply(Path.GetFileName(inbox.Save(inbox.Find(cmd[1])!)));break;
                        case "recent":
                            var start=Stopwatch.GetTimestamp();
                            var rs=inbox.Recent();
                            Reply(new{ms=Stopwatch.GetElapsedTime(start).TotalMilliseconds,count=rs.Count,keys=rs.Select(x=>x.Key)});break;
                        case "bench":
                            var source=Path.Combine(home,"sample");
                            var thumb=Path.Combine(home,"bench.png");
                            var before=Stopwatch.GetTimestamp();
#if BASELINE
                            using(var img=Photo.Decode(source)){
#else
                            using(var img=Photo.Decode(source,cmd[1])){
#endif
                                var decoded=Stopwatch.GetTimestamp();
                                Photo.Thumbnail(img,thumb);
                                var thumbnail=Stopwatch.GetTimestamp();
                                using var clip=new ClipboardImage(img); // construct only, never publish
                                var buffers=Stopwatch.GetTimestamp();
                                File.Delete(thumb);
                                var prepareStart=Stopwatch.GetTimestamp();
#if BASELINE
                                Photo.Inspect(await File.ReadAllBytesAsync(source));
                                using(var second=Photo.Decode(source))Photo.Thumbnail(second,thumb);
#else
                                Photo.Prepare(source,thumb);
#endif
                                var prepared=Stopwatch.GetTimestamp();
                                File.Delete(thumb);
                                Reply(new {decode=Stopwatch.GetElapsedTime(before,decoded).TotalMilliseconds,
                                    thumbnail=Stopwatch.GetElapsedTime(decoded,thumbnail).TotalMilliseconds,
                                    buffers=Stopwatch.GetElapsedTime(thumbnail,buffers).TotalMilliseconds,
                                    prepare=Stopwatch.GetElapsedTime(prepareStart,prepared).TotalMilliseconds});
                            }
                            break;
                        case "address":
                            using(var other=new Identity(opts with { Address=IPAddress.Parse("127.0.0.2") }))
                            using(var repeat=new Identity(opts with { Address=IPAddress.Parse("127.0.0.2") }))
                                Reply(new{changed=identity.Fingerprint!=other.Fingerprint,reused=other.Fingerprint==repeat.Fingerprint});break;
                        default:throw new ArgumentException();
                    }
                } catch(Exception e){Reply(new {error=e.GetType().Name,hr=e.HResult});}
            }
        } finally { await server.Stop(); }
    }
}
