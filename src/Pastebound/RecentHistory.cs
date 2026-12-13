using System.Diagnostics;

namespace Pastebound;

// The owner (the window dispatcher in production) is the only writer of visible state.
// Each scan owns its sorted set and posts independent snapshots, never a live iterator.
internal sealed class RecentHistory(
    Func<CancellationToken,IEnumerable<Receipt>> enumerate,
    Func<string,Receipt?> find,
    Action<Action> post,
    Func<string,bool>? pendingDelivery=null) : IDisposable
{
    private static readonly IComparer<Receipt> Order=Comparer<Receipt>.Create((a,b)=>{
        int byTime=b.Received.CompareTo(a.Received);
        return byTime!=0?byTime:StringComparer.Ordinal.Compare(a.Key,b.Key);
    });
    internal static bool IsNewer(Receipt a,Receipt b)=>Order.Compare(a,b)<0;

    private readonly Dictionary<string,Receipt> additions=new(StringComparer.Ordinal);
    private readonly HashSet<string> withheld=new(StringComparer.Ordinal);
    private List<Receipt> rows=[];
    private CancellationTokenSource? scan;
    private string? requested;
    private bool closed;

    internal event Action? Changed;
    internal Receipt? Current { get; private set; }
    internal Receipt? Newest=>rows.FirstOrDefault();
    internal int Count=>rows.Count;
    internal int Index {
        get {
            if(Current==null)return -1;
            int index=rows.BinarySearch(Current,Order);
            return index>=0?index:rows.FindIndex(r=>r.Key==Current.Key);
        }
    }
    internal bool Reading=>scan!=null;
    internal bool ShowProgress { get; private set; }
    internal bool Failed { get; private set; }
    internal bool Missing=>!Reading && requested!=null && Current==null;
    internal bool CanBrowse=>Current==null && Count>0 && (!Reading || (ShowProgress && requested==null));

    // A popup already has a verified transfer in memory. A remembered key is merely
    // a hint and must first be reopened. A native activation requires an exact match.
    internal void Start(Receipt? target=null,string? key=null,bool exact=false)
    {
        if(closed)return;
        StopScan();
        rows.Clear();additions.Clear();withheld.Clear();
        Current=null;requested=exact?key:null;
        Failed=ShowProgress=false;
        scan=new();
        var token=scan.Token;
        if(target!=null)Select(target);
        Changed?.Invoke();
        _=DelayProgress(token);
        _=Task.Run(()=>Read(target==null?key:null,token),token);
    }
    private void Publish(CancellationToken token,Action action)
    {
        if(!token.IsCancellationRequested)post(()=>{
            // A close or another open can occur after a callback has been queued.
            if(!token.IsCancellationRequested)action();
        });
    }
    private async Task DelayProgress(CancellationToken token)
    {
        try {
            await Task.Delay(300,token).ConfigureAwait(false);
            Publish(token,()=>{ShowProgress=true;Changed?.Invoke();});
        }catch(OperationCanceledException) when(token.IsCancellationRequested){ }
    }
    private void Read(string? key,CancellationToken token)
    {
        var sorted=new SortedSet<Receipt>(Order);
        try {
            if(key!=null && find(key) is { } known){
                Publish(token,()=>{
                    if(Current!=null || withheld.Contains(known.Key))return;
                    Select(known);Changed?.Invoke();
                });
            }
            token.ThrowIfCancellationRequested();
            var interval=Stopwatch.StartNew();
            foreach(var row in enumerate(token)){
                token.ThrowIfCancellationRequested();
                if(!sorted.Add(row))continue;
                // Make the first valid photo browsable even if the next read stalls.
                // Coalesce later updates to limit dispatcher work and announcements.
                if(sorted.Count!=1 && interval.ElapsedMilliseconds<750)continue;
                var partial=sorted.ToList();
                Publish(token,()=>Merge(partial,false,false));
                interval.Restart();
            }
            token.ThrowIfCancellationRequested();
            var final=sorted.ToList();
            Publish(token,()=>Merge(final,true,false));
        }catch(OperationCanceledException) when(token.IsCancellationRequested){ }
        catch(Exception e) when(e is IOException or UnauthorizedAccessException){
            var partial=sorted.ToList();
            Publish(token,()=>Merge(partial,true,true));
        }
    }
    private void Merge(List<Receipt> snapshot,bool complete,bool error)
    {
        rows=snapshot;
        // A file may be committed after its directory was already enumerated.
        // Keep the user's exact selection even if a later read skips that record.
        foreach(var row in additions.Values)Insert(row);
        if(Current!=null)Insert(Current);
        if(complete){
            StopScan();ShowProgress=false;Failed=error;
            additions.Clear();
            if(Current==null && !error){
                Current=requested!=null?rows.Find(r=>r.Key==requested):
                    rows.Find(r=>!withheld.Contains(r.Key) && pendingDelivery?.Invoke(r.Key)!=true);
            }
            withheld.Clear();
        }
        if(complete || ShowProgress || Current!=null)Changed?.Invoke();
    }
    private void Insert(Receipt row)
    {
        int index=rows.BinarySearch(row,Order);
        if(index<0 && !rows.Exists(r=>r.Key==row.Key))rows.Insert(~index,row);
    }
    private void Select(Receipt row)
    {
        Current=row;requested=null;
        Insert(row);
        if(Reading)additions[row.Key]=row;
    }
    internal void Arrive(Receipt incoming,bool reveal)
    {
        if(closed)return;
        Insert(incoming);
        if(Reading)additions[incoming.Key]=incoming;
        if(Current==null){
            if(reveal && (requested==null || requested==incoming.Key))Select(incoming);
            else if(Reading)withheld.Add(incoming.Key);
        }
        Changed?.Invoke();
    }
    internal void Browse()
    {
        if(closed || !CanBrowse)return;
        Select(rows[0]);Changed?.Invoke();
    }
    // Keep an exact notification lookup through a transient read failure. Only
    // an explicit Browse may substitute the latest record for a missing target.
    internal void Retry()=>Start(Current,requested,requested!=null);
    internal bool Move(int step)
    {
        int index=Index;
        if(closed || index<0 || step is not (-1 or 1) || index+step<0 || index+step>=Count)return false;
        Current=rows[index+step];Changed?.Invoke();return true;
    }
    private void StopScan()
    {
        scan?.Cancel();scan?.Dispose();scan=null;
    }
    public void Dispose()
    {
        closed=true;StopScan();Changed=null;ShowProgress=Failed=false;requested=null;
        rows.Clear();additions.Clear();withheld.Clear();Current=null;
    }
}
