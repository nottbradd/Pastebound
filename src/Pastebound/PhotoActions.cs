namespace Pastebound;

// Prepare one full-resolution pair of clipboard formats while the alert is entering.
// The clipboard is only written on the STA in response to a deliberate Copy action.
internal sealed class PhotoActions(Inbox inbox, Action<string,Exception> log,nint owner) : IDisposable
{
    private string? stagedKey;
    private Task<ClipboardImage>? staged;

    private ClipboardImage Prepare(Receipt r)
    {
        using var bitmap=Photo.Decode(inbox.Original(r));
        return new ClipboardImage(bitmap);
    }
    internal void Warm(Receipt r)
    {
        Release();
        stagedKey=r.Key;staged=Task.Run(()=>Prepare(r));
    }
    internal void Release()
    {
        var old=staged;staged=null;stagedKey=null;
        if(old!=null)_=old.ContinueWith(t=>{if(t.IsCompletedSuccessfully)t.Result.Dispose();else _=t.Exception;},TaskScheduler.Default);
    }
    public async Task<ActionResult> Run(string verb,Receipt r)
    {
        try {
            if(verb=="save"){
                var path=await Task.Run(()=>inbox.Save(r));
                return new(true,"Saved to "+path);
            }
            var pending=stagedKey==r.Key?staged:null;
            if(pending!=null){staged=null;stagedKey=null;}
            using var formats=await (pending??Task.Run(()=>Prepare(r)));
            await formats.Publish(owner);
            return new(true,"Press Ctrl+V to paste");
        } catch(Exception ex){
            log(verb,ex);
            return new(false,verb=="copy"?"Couldn’t copy the image. Check the clipboard and try Copy image again.":"Couldn’t save. Check space and access to Pictures, then try Save to Pictures again.");
        }
    }
    public void Dispose()=>Release();
}
