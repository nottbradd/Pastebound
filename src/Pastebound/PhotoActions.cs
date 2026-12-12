namespace Pastebound;

// Run on the Windows UI thread. The worker only prepares the formats. Publishing
// them is a deliberate STA action. A dismissed popup can abandon queued work.
internal sealed class PhotoActions(Inbox inbox, Action<string,Exception> log,nint owner) : IDisposable
{
    private readonly SemaphoreSlim preparation=new(1,1);
    private Task<ClipboardImage>? staged;
    private CancellationTokenSource? source;
    private string? stagedKey;
    private bool copying, disposed;

    private Task<ClipboardImage> Prepare(Receipt r,CancellationToken token=default)=>Task.Run(async ()=>{
        await preparation.WaitAsync(token);
        try{
            token.ThrowIfCancellationRequested();
            using var bitmap=Photo.Decode(inbox.Original(r),r.Sha256);
            token.ThrowIfCancellationRequested();
            return new ClipboardImage(bitmap);
        }finally{preparation.Release();}
    },token);

    internal void Warm(Receipt r)
    {
        Release();
        if(disposed)return;
        source=new();
        stagedKey=r.Key;
        staged=Prepare(r,source.Token);
    }
    internal void Release()
    {
        var old=staged;
        var abandoned=source;
        staged=null;source=null;stagedKey=null;
        abandoned?.Cancel();
        if(old!=null)_=old.ContinueWith(t=>{
            if(t.IsCompletedSuccessfully)t.Result.Dispose();else _=t.Exception;
            abandoned?.Dispose();
        },TaskScheduler.Default);
    }
    public async Task<ActionResult> Run(string verb,Receipt r)
    {
        bool copy=verb=="copy";
        if(copy && copying)return new(false,"Another copy is finishing. Try Copy image again.");
        if(copy)copying=true;
        CancellationTokenSource? claimed=null;
        try {
            if(!copy){
                var path=await Task.Run(()=>inbox.Save(r));
                return new(true,"Saved to "+path);
            }
            var pending=stagedKey==r.Key?staged:null;
            if(pending!=null){
                claimed=source;
                source=null;staged=null;stagedKey=null;
            }
            using var formats=await (pending??Prepare(r));
            if(disposed)return new(false,"Pastebound is closing.");
            await formats.Publish(owner);
            return new(true,"Press Ctrl+V to paste");
        } catch(Exception ex){
            log(verb,ex);
            if(ex is InvalidDataException or FileNotFoundException)
                return new(false,"The original is missing or damaged. Restore the file on this PC and try again.");
            return new(false,copy?"Couldn’t copy the image. Check the clipboard and try Copy image again.":"Couldn’t save. Check space and access to Pictures, then try Save to Pictures again.");
        }finally{
            claimed?.Dispose();
            if(copy)copying=false;
        }
    }
    public void Dispose(){disposed=true;Release();}
}
