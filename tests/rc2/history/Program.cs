using System.Collections.Concurrent;
using System.Diagnostics;
using System.Drawing.Imaging;
using System.Net;
using System.Security.Cryptography;
using System.Text.Json;
using System.Windows.Media.Imaging;

namespace Pastebound;

// The main thread drains an explicit queue instead of starting a Windows UI.
// Production history and thumbnail callbacks must only run on this owner.
internal sealed class Owner
{
    readonly int thread=Environment.CurrentManagedThreadId;
    readonly BlockingCollection<Action> posted=new();
    public bool IsOwner=>Environment.CurrentManagedThreadId==thread;
    public void Post(Action action)=>posted.Add(action);
    public Action Take()=>posted.TryTake(out var action,15000)?action:throw new TimeoutException();
    public void Until(Func<bool> done)
    {
        var timeout=Stopwatch.StartNew();
        while(!done()){
            if(timeout.Elapsed.TotalSeconds>15)throw new TimeoutException();
            Take()();
        }
    }
    public void Drain(){while(posted.TryTake(out var action))action();}
}

internal static class Program
{
    private sealed class CheckFailed(string message):Exception(message);
    static void Check(bool ok,string reason){if(!ok)throw new CheckFailed(reason);}
    static void Wait(ManualResetEventSlim gate){if(!gate.Wait(15000))throw new IOException("Timed out at a test gate.");}
    static double Ms(Stopwatch watch)=>Math.Round(watch.Elapsed.TotalMilliseconds,2);
    static Receipt Photo(int id,int seconds)
    {
        string sender=new('1',32);
        var guid=Guid.ParseExact(id.ToString("x32"),"N");
        return new(sender+"-"+guid.ToString("N"),guid.ToString("D"),"Synthetic",
            id+".png","png",91,new string('a',64),30,20,DateTimeOffset.UnixEpoch.AddSeconds(seconds));
    }
    static RecentHistory Make(Owner owner,Func<CancellationToken,IEnumerable<Receipt>> enumerate,
        Func<string,Receipt?>? find=null)
    {
        var h=new RecentHistory(enumerate,find??(_=>null),owner.Post);
        h.Changed+=()=>Check(owner.IsOwner,"Notification escaped the owner thread");
        return h;
    }
    static object Delayed()
    {
        var owner=new Owner();
        var started=new ManualResetEventSlim();
        var readOne=new ManualResetEventSlim();
        var finish=new ManualResetEventSlim();
        var old=Photo(1,1);var newer=Photo(2,2);var latest=Photo(3,3);
        bool readOnOwner=true;
        IEnumerable<Receipt> Source(CancellationToken token)
        {
            readOnOwner=owner.IsOwner;started.Set();Wait(readOne);
            yield return old;
            Wait(finish);yield return newer;yield return latest;
        }
        using var h=Make(owner,Source);
        var watch=Stopwatch.StartNew();
        h.Start();var returned=Ms(watch);
        Wait(started);
        Check(!readOnOwner && h.Reading && h.Current==null && !h.ShowProgress,"Owner blocked or loading indicator flashed");
        owner.Until(()=>h.ShowProgress);
        var progress=Ms(watch);
        Check(progress>=270 && !h.CanBrowse,"Premature progress or browse");
        readOne.Set();
        owner.Until(()=>h.CanBrowse);
        h.Browse();var browsed=Ms(watch);
        Check(h.Current==old && h.Reading,"Browse now did not select the known item");
        var action=h.Current;
        h.Arrive(newer,true);
        Check(h.Current==action && h.Index==1,"Incoming item changed action target");
        finish.Set();owner.Until(()=>!h.Reading);
        Check(h.Current==action && h.Index==2 && h.Count==3 && !h.ShowProgress,"Completion moved selection or duplicated an arrival");
        Check(h.Move(-1) && h.Current==newer && h.Move(1) && h.Current==old,"Final arrows");
        return new{startReturnedMs=returned,progressMs=progress,browseWhileBlockedMs=browsed,selectionPreserved=true};
    }
    static object Sorted()
    {
        var owner=new Owner();
        var a=Photo(1,40);var b=Photo(2,40);var c=Photo(3,10);
        using var h=Make(owner,_=>[c,b,a]);
        var displayed=new List<Receipt>();
        h.Changed+=()=>{if(h.Current!=null)displayed.Add(h.Current);};
        h.Start();owner.Until(()=>!h.Reading);
        Check(h.Current==a && h.Count==3 && displayed.All(x=>x==a),"Provisional item selected automatically");
        Check(!h.Move(-1) && h.Move(1) && h.Current==b && h.Move(1) && h.Current==c && !h.Move(1),"Order or navigation boundary");
        Check(h.Move(-1) && h.Current==b && !h.Move(0),"Back navigation");
        return new{order="Received descending, ordinal key ascending",sawProvisionalSelection=false};
    }
    static object Popup()
    {
        var owner=new Owner();var finish=new ManualResetEventSlim();
        var target=Photo(2,20);var next=Photo(3,30);var earlier=Photo(1,10);
        int lookups=0;
        IEnumerable<Receipt> Held(CancellationToken token)
        {
            Wait(finish);yield return earlier;yield return target;
        }
        using var h=Make(owner,Held,key=>{Interlocked.Increment(ref lookups);return null;});
        var watch=Stopwatch.StartNew();
        h.Start(target,target.Key);var selected=Ms(watch);
        Check(h.Current==target && h.Reading,"Popup target waited for metadata");
        var copy=h.Current;
        h.Arrive(next,true);h.Arrive(next,true);
        Check(h.Current==copy && h.Count==2 && h.Index==1,"Incoming duplicate changed popup selection");
        finish.Set();owner.Until(()=>!h.Reading);
        Check(h.Current==copy && lookups==0 && h.Count==3 && h.Newest==next,"Popup identity lost or looked up again");
        Check(h.Move(-1) && h.Current==next && h.Move(1) && h.Move(1) && h.Current==earlier,"Arrow targets after arrival");
        return new{selectedBeforeScanMs=selected,lookups,items=h.Count};
    }
    static object Lookup()
    {
        var owner=new Owner();var findGate=new ManualResetEventSlim();var scanGate=new ManualResetEventSlim();
        bool onOwner=true;var target=Photo(1,1);var other=Photo(2,2);
        Receipt? Lookup(string key){onOwner=owner.IsOwner;Wait(findGate);return key==target.Key?target:null;}
        IEnumerable<Receipt> Scan(CancellationToken cancel){Wait(scanGate);yield return target;yield return other;}
        using var h=Make(owner,Scan,Lookup);
        h.Start(key:target.Key,exact:true);h.Arrive(other,true);
        Check(h.Current==null,"An arrival stole exact native target");
        findGate.Set();owner.Until(()=>h.Current!=null);
        Check(h.Current==target && !onOwner && h.Reading,"Native click blocked behind scan or used owner");
        scanGate.Set();owner.Until(()=>!h.Reading);
        Check(h.Current==target && h.Index==1,"Exact target switched");
        h.Start(key:"missing",exact:true);owner.Until(()=>!h.Reading);
        Check(h.Current==null && h.Missing && h.CanBrowse,"Missing native click silently retargeted");
        h.Browse();Check(h.Current==other,"Deliberate fallback unavailable");
        h.Start(key:"old-hint");owner.Until(()=>!h.Reading);
        Check(h.Current==other && !h.Missing,"Stale soft hint blocked history");
        return new{offOwnerLookup=true,exactPreserved=true,missingRequiresChoice=true,staleHintIgnored=true};
    }
    static object RetryTarget()
    {
        var owner=new Owner();
        var target=Photo(10,10);var other=Photo(11,11);
        int attempt=0;
        IEnumerable<Receipt> Source(CancellationToken cancel){
            if(++attempt==1)throw new IOException();
            yield return other;
            if(attempt==3)yield return target;
        }
        using var history=Make(owner,Source);
        history.Start(key:target.Key,exact:true);
        owner.Until(()=>!history.Reading);
        Check(history.Failed && history.Current==null,"Missing error");
        history.Retry();owner.Until(()=>!history.Reading);
        Check(history.Current==null && history.Missing && history.CanBrowse,"Retry substituted another photo");
        history.Retry();owner.Until(()=>!history.Reading);
        Check(history.Current==target && history.Index==1,"Retry lost native target");
        return new{attempts=attempt,recoveredExact=true};
    }
    static object ScanBeforeDelivery(string root)
    {
        var owner=new Owner();
        var opts=new Options(Path.Combine(root,"early"),Path.Combine(root,"unused"),IPAddress.Loopback,49002);
        var inbox=new Inbox(opts,trackDelivery:true);
        var peer=new Peer(new string('d',32),"Synthetic",new string('e',64));
        var data=Png(128,96);
        Receipt? pending=null;
        inbox.Arrived+=r=>pending=r; // The owner has not made its notification decision yet.
        using var stream=new MemoryStream(data);
        var row=inbox.Accept(peer,Guid.NewGuid(),Disk.Hex(SHA256.HashData(data)),"Photo.png",
            stream,data.Length,CancellationToken.None).GetAwaiter().GetResult();
        Check(pending==row && inbox.PendingDelivery(row.Key),"No pending receipt");
        using var history=new RecentHistory(inbox.EnumerateRecent,inbox.Find,owner.Post,inbox.PendingDelivery);
        history.Start();owner.Until(()=>!history.Reading);
        Check(history.Current==null && history.Count==1 && history.CanBrowse,"Revealed before delivery decision");
        history.Arrive(row,false);inbox.DeliveryHandled(row.Key);
        Check(history.Current==null && !inbox.PendingDelivery(row.Key),"Quiet preview revealed");
        history.Browse();Check(history.Current==row && history.Count==1,"Explicit selection failed");
        history.Start();owner.Until(()=>!history.Reading);
        Check(history.Current==row,"New explicit open failed");
        return new{beforeDecisionHidden=true,quietHidden=true,visibleOnBrowse=true};
    }
    static object Quiet()
    {
        var owner=new Owner();var gate=new ManualResetEventSlim();
        var quiet=Photo(4,4);var fresh=Photo(5,5);
        IEnumerable<Receipt> Source(CancellationToken cancel){Wait(gate);yield return quiet;}
        using var h=Make(owner,Source);
        h.Start();h.Arrive(quiet,false);gate.Set();owner.Until(()=>!h.Reading);
        Check(h.Current==null && h.CanBrowse && h.Count==1,"Quiet photo revealed without consent");
        h.Browse();Check(h.Current==quiet,"Explicit reveal failed");
        h.Arrive(fresh,false);
        Check(h.Current==quiet && h.Index==1 && h.Move(-1) && h.Current==fresh,"Quiet arrival moved an existing selection");
        return new{hiddenUntilRequested=true};
    }
    static object EmptyAndError()
    {
        var owner=new Owner();var item=Photo(8,8);
        int test=0;
        IEnumerable<Receipt> Source(CancellationToken token)=>test switch {
            0=>[],1=>throw new UnauthorizedAccessException(),2=>throw new IOException(),_=>[item]};
        using var h=Make(owner,Source);
        h.Start();owner.Until(()=>!h.Reading);
        Check(!h.Failed && !h.Missing && !h.CanBrowse && h.Current==null && !h.Move(1),"Empty state");
        h.Arrive(item,true);
        Check(h.Current==item,"Active empty window did not show a permitted arrival");
        test=1;h.Start();owner.Until(()=>!h.Reading);
        Check(h.Failed && !h.ShowProgress && h.Current==null,"Access failure mistaken for empty");
        test=2;h.Start(item);owner.Until(()=>!h.Reading);
        Check(h.Failed && h.Current==item,"Partial failure removed popup target");
        test=3;h.Start(item);owner.Until(()=>!h.Reading);
        Check(!h.Failed && h.Current==item && h.Count==1,"Retry failed");
        return new{empty=true,ordinaryArrival=true,accessFailure=true,readFailure=true,recovered=true};
    }
    static object CloseAndReopen()
    {
        var owner=new Owner();var old=Photo(1,1);var fresh=Photo(2,2);
        var blocked=new ManualResetEventSlim();var release=new ManualResetEventSlim();var returned=new ManualResetEventSlim();
        bool cancelled=false;
        IEnumerable<Receipt> Delayed(CancellationToken token)
        {
            yield return old;
            blocked.Set();Wait(release);
            cancelled=token.IsCancellationRequested;returned.Set();
            yield return old;
        }
        using var first=Make(owner,Delayed);
        int notifications=0;first.Changed+=()=>notifications++;
        first.Start();Wait(blocked);
        var stale=owner.Take();int atClose=notifications;
        first.Dispose();
        using var second=Make(owner,_=>[fresh]);
        second.Start(fresh);stale();release.Set();Wait(returned);
        owner.Until(()=>!second.Reading);owner.Drain();
        Check(cancelled && atClose==notifications && first.Current==null && !first.Reading,"Callback applied after close");
        Check(second.Count==1 && second.Current==fresh,"Previous scan touched reopened state");
        return new{cancelled,lateCallbacksApplied=notifications-atClose,selectionOnReopen=true};
    }
    static object Reload()
    {
        var owner=new Owner();var old=Photo(7,100);var fresh=Photo(2,20);
        var release=new ManualResetEventSlim();var firstBlocked=new ManualResetEventSlim();var done=new ManualResetEventSlim();
        int version=0;bool cancelled=false;
        IEnumerable<Receipt> Rows(CancellationToken token)
        {
            if(Interlocked.Increment(ref version)==1){
                yield return old;
                firstBlocked.Set();Wait(release);
                cancelled=token.IsCancellationRequested;done.Set();
                yield return old;
            }else yield return fresh;
        }
        using var h=Make(owner,Rows);
        h.Start();Wait(firstBlocked);
        var stale=owner.Take();
        h.Start(fresh);owner.Until(()=>!h.Reading);
        stale();release.Set();Wait(done);owner.Drain();
        Check(cancelled && h.Current==fresh && h.Newest==fresh && h.Count==1,"Replaced scan won");
        return new{cancelled,finalCount=h.Count};
    }
    static object LateProgress()
    {
        var owner=new Owner();var release=new ManualResetEventSlim();
        var expected=Photo(1,1);
        IEnumerable<Receipt> Rows(CancellationToken token){Wait(release);yield return expected;}
        using var h=Make(owner,Rows);
        int announcements=0;
        h.Changed+=()=>{if(h.ShowProgress)announcements++;};
        h.Start();
        // Hold the delayed callback until after the final result has been consumed.
        var progress=owner.Take();
        release.Set();owner.Until(()=>!h.Reading);progress();
        Check(!h.ShowProgress && announcements==0 && h.Current==expected,"Late loading indicator replaced final state");
        return new{lateLoadingAnnouncements=announcements};
    }
    static byte[] Png(int width,int height)
    {
        using var bitmap=new Bitmap(width,height);
        using(var g=Graphics.FromImage(bitmap))g.Clear(Color.FromArgb(255,104,31,44));
        using var data=new MemoryStream();
        bitmap.Save(data,ImageFormat.Png);return data.ToArray();
    }
    static object Thumbnails(string root)
    {
        var owner=new Owner();using var preview=new RecentThumbnail(owner.Post);
        string first=Path.Combine(root,"a.png"),second=Path.Combine(root,"b.png"),invalid=Path.Combine(root,"bad.png");
        File.WriteAllBytes(first,Png(48,36));File.WriteAllBytes(second,Png(22,35));
        var visible=new List<int>();
        void Display(BitmapSource? image)
        {
            Check(owner.IsOwner,"Preview delivered to worker");
            Check(image==null || image.IsFrozen,"Mutable image crossed threads");
            visible.Add(image?.PixelWidth??0);
        }
        preview.Load(first,Display);var stale=owner.Take();
        preview.Load(second,Display);stale();owner.Until(()=>visible.Count==1);
        Check(visible[0]==22,"Stale preview replaced latest");
        using(var held=File.Open(second,FileMode.Open,FileAccess.Read,FileShare.None)){
            preview.Load(second,Display);owner.Until(()=>visible.Count==2);
        }
        preview.Load(invalid,Display);owner.Until(()=>visible.Count==3);
        File.WriteAllBytes(invalid,Png(241,1));
        preview.Load(invalid,Display);owner.Until(()=>visible.Count==4);
        File.WriteAllBytes(invalid,Png(48,36)[..34]);
        preview.Load(invalid,Display);owner.Until(()=>visible.Count==5);
        Check(visible.Skip(1).All(x=>x==0),"Missing, locked or invalid preview did not fall back");
        preview.Load(first,Display);var late=owner.Take();preview.Dispose();late();
        Check(visible.Count==5,"Preview changed after close");
        return new{frozenOnOwner=true,staleIgnored=true,closedIgnored=true,fallbacks=4};
    }
    static object RealFolder(string root)
    {
        var opts=new Options(Path.Combine(root,"profile"),Path.Combine(root,"exports"),IPAddress.Loopback,49001);
        var inbox=new Inbox(opts);
        var peer=new Peer(new string('b',32),"Synthetic",new string('c',64));
        var data=Png(128,96);var sha=Disk.Hex(SHA256.HashData(data));
        List<Receipt> records=[];
        for(int i=1;i<=8;i++){
            using var stream=new MemoryStream(data);
            records.Add(inbox.Accept(peer,Guid.Parse(Photo(i,i).Id),sha,"Image.png",stream,data.Length,CancellationToken.None).GetAwaiter().GetResult());
        }
        string Meta(int i)=>Path.Combine(inbox.Folder(records[i]),"receipt.json");
        File.WriteAllText(Meta(0),"{");
        Disk.JsonWrite(Meta(1),records[1] with {Key="wrong"});
        using var held=File.Open(Meta(2),FileMode.Open,FileAccess.Read,FileShare.None);
        File.Delete(inbox.Thumb(records[3]));
        File.Delete(inbox.Original(records[4]));
        var owner=new Owner();
        using var h=Make(owner,inbox.EnumerateRecent,inbox.Find);
        h.Start(key:records[3].Key);
        owner.Until(()=>!h.Reading);
        Check(!h.Failed && h.Current==records[3] && h.Count==5,"Invalid record, missing file or hint broke history");
        while(h.Move(-1)){ }
        List<string> keys=[];
        do { keys.Add(h.Current!.Key); }while(h.Move(1));
        Check(inbox.Recent().Select(x=>x.Key).SequenceEqual(keys),"Ordering differs from receiver");
        Check(records.Where((_,i)=>i!=4).All(r=>File.ReadAllBytes(inbox.Original(r)).SequenceEqual(data)),"Original bytes changed");
        Check(!File.Exists(inbox.Original(records[4])) && !File.Exists(inbox.Thumb(records[3])),"History modified missing files");
        return new{transfers=records.Count,invalidMetadata=2,lockedMetadata=1,visibleRows=h.Count,
            unavailableOriginal=1,unavailablePreview=1,intactOriginals=7};
    }
    static int Main()
    {
        var root=Directory.CreateTempSubdirectory("PasteboundHistory-");
        string marker=Path.Combine(root.FullName,".disposable");
        File.WriteAllText(marker,"history");
        var checks=new Dictionary<string,object>();
        int failures=0;
        void Run(string name,Func<object> test)
        {
            try{checks[name]=new{result="Passed",details=test()};}
            catch(Exception e){
                failures++;
                checks[name]=new{result="Failed",reason=e is CheckFailed?e.Message:e.GetType().Name};
            }
        }
        try {
            Run("delayedBrowse",Delayed);
            Run("coldOrder",Sorted);
            Run("popupDuringScan",Popup);
            Run("explicitLookupAndHint",Lookup);
            Run("quietArrival",Quiet);
            Run("scanBeforeDelivery",()=>ScanBeforeDelivery(root.FullName));
            Run("retryExactTarget",RetryTarget);
            Run("emptyErrorRetry",EmptyAndError);
            Run("closeReopen",CloseAndReopen);
            Run("reloadWhileReading",Reload);
            Run("lateProgress",LateProgress);
            Run("thumbnailLifetime",()=>Thumbnails(root.FullName));
            Run("completeFolders",()=>RealFolder(root.FullName));
        }finally{
            if(root.Name.StartsWith("PasteboundHistory-",StringComparison.Ordinal)
                && root.Parent!.FullName==Path.TrimEndingDirectorySeparator(Path.GetTempPath())
                && !root.Attributes.HasFlag(FileAttributes.ReparsePoint) && File.Exists(marker))
                root.Delete(true);
            else throw new InvalidOperationException("Unexpected fixture path");
        }
        Console.WriteLine(JsonSerializer.Serialize(new{scope="RC2 headless history controller, synthetic receipts, no interactive desktop",
            runtime=Environment.Version.ToString(),passed=checks.Count-failures,failures,checks},new JsonSerializerOptions{WriteIndented=true}));
        return failures==0?0:1;
    }
}
