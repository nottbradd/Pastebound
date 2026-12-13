#if !BASELINE
using System.Collections.Concurrent;
using System.Diagnostics;

namespace Pastebound;

// Run the production history controller on a console owner thread. Timings
// exclude windows, rendering, frame scheduling, accessibility and human input.
internal static class HistoryTiming
{
    internal static object Run(Inbox inbox,string mode,string? key)
    {
        var target=mode=="popup"?inbox.Find(key):null;
        var queue=new BlockingCollection<Action>();
        using var history=new RecentHistory(inbox.EnumerateRecent,inbox.Find,queue.Add);
        double? first=null,progress=null,available=null;
        string? firstKey=null;
        int changes=0;
        double largest=0;
        var watch=new Stopwatch();
        double Now()=>watch.Elapsed.TotalMilliseconds;
        history.Changed+=()=>{
            changes++;
            if(history.ShowProgress)progress??=Now();
            if(history.CanBrowse || history.Current!=null)available??=Now();
            if(history.Current!=null && first==null){
                first=Now();firstKey=history.Current.Key;
            }
        };
        watch.Start();
        history.Start(target,mode=="hint"?key:null);
        var returned=Now();
        while(history.Reading){
            if(!queue.TryTake(out var work,TimeSpan.FromSeconds(150)))throw new TimeoutException();
            var start=Now();
            work();
            // Simulate an immediate Browse action as soon as it is explicitly
            // offered. Never select on behalf of the ordinary "open" trial.
            if(mode=="browse" && history.CanBrowse && history.Reading)history.Browse();
            largest=Math.Max(largest,Now()-start);
        }
        var completed=Now();
        return new {
            mode,returnedMs=returned,progressMs=progress,availableMs=available,
            firstSelectedMs=first,completedMs=completed,largestOwnerCallbackMs=largest,
            changes,firstKey,finalKey=history.Current?.Key,newestKey=history.Newest?.Key,
            history.Count,history.Failed,history.Index
        };
    }
}
#endif
