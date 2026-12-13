'use strict';
const $=id=>document.getElementById(id);
const fragment=new URLSearchParams(location.hash.slice(1));
let invite=fragment.get('pair'), pc=fragment.get('pc')||'this PC';
if(location.hash) history.replaceState(null,'',location.pathname);
let db,device,draft,stream,previewURL,ready=false,busy=false,retaking=false,mode='capture',cameraEpoch=0;
const reduced=matchMedia('(prefers-reduced-motion: reduce)');
let connected=null,probe=0,flight;
function motion(el,frames,duration){
  if(reduced.matches||!el.animate)return;
  el.getAnimations().forEach(a=>a.cancel());
  return el.animate(frames,{duration,easing:'cubic-bezier(.22,.65,.32,1)'});
}
function illumination(){
  const lit=connected===true&&(ready||!!draft||mode==='done');
  const wasLit=$('camera').classList.contains('lit');
  $('camera').classList.toggle('lit',lit);
  if(lit&&!wasLit){
    motion($('ring').querySelector('.arcs'),[{opacity:0,transform:'rotate(-24deg) scale(.88)'},{opacity:.94,transform:'none'}],240);
    motion($('ring').querySelector('.ticks'),[{opacity:0,strokeDashoffset:18},{opacity:.94,strokeDashoffset:0}],225);
  }
  $('guides').hidden=mode==='done'||!$('camera-help').hidden;
}
function connection(ok){
  connected=ok;$('link-state').textContent=ok?'Connected':'Offline';illumination();
}
async function checkPC(){
  if(!device||document.hidden||busy)return;
  const current=++probe;
  try{
    const r=await request('/api/device',{},3000);
    if(current!==probe)return;
    if(typeof r.receiver!=='string'||!r.receiver){connection(false);return;}
    // The authenticated endpoint is unchanged when its Windows display name changes.
    if(r.receiver!==device.receiver){
      device={...device,receiver:r.receiver};
      $('destination').textContent=device.receiver;
      await write('device',device);
    }
    if(current===probe)connection(true);
  }catch{if(current===probe)connection(false);}
}
window.addEventListener('online',checkPC);
window.addEventListener('offline',()=>{++probe;connection(false);});
document.addEventListener('visibilitychange',checkPC);
setInterval(checkPC,7000);
reduced.addEventListener('change',()=>{if(reduced.matches)document.getAnimations().forEach(a=>a.cancel());});
const openDB=()=>new Promise((resolve,reject)=>{
  const r=indexedDB.open('pastebound',1);
  r.onupgradeneeded=()=>r.result.createObjectStore('state');
  r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);
});
function read(key){return new Promise((resolve,reject)=>{const r=db.transaction('state').objectStore('state').get(key);r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error);});}
function write(key,value,expectedId){return new Promise((resolve,reject)=>{
  const tx=db.transaction('state','readwrite'),os=tx.objectStore('state');
  tx.oncomplete=()=>resolve();tx.onerror=tx.onabort=()=>reject(tx.error||new Error('Could not update the saved shot.'));
  const put=()=>{
    if(key==='draft')os.delete('recovery');
    if(value==null)os.delete(key);else os.put(value,key);
  };
  // A late failure or receipt must never change another tab's replacement shot.
  if(expectedId!==undefined){
    const r=os.get('draft');
    r.onsuccess=()=>{
      if((r.result?.id||null)===expectedId){put();return;}
      tx.abort();
      reject(new DOMException('The saved shot changed.','InvalidModificationError'));
    };
  }else put();
});}
const hex=data=>Array.from(new Uint8Array(data),b=>b.toString(16).padStart(2,'0')).join('');
function status(text,kind=''){ $('status').textContent=text;$('status').dataset.kind=kind; }
const damageHelp='PC copy missing or damaged. Repair keeps any damaged file.';
function readyStatus(message){
  if(draft.failure==='damaged')status(damageHelp);
  else status(draft.failure?'Your shot is kept. Retry or save a copy.':message);
}
function shareFile(){
  try{
    if(!navigator.share||!navigator.canShare)return;
    const file=new File([draft.blob],draft.name,{type:draft.blob.type||'image/jpeg'});
    if(navigator.canShare({files:[file]}))return file;
  }catch{} // Download remains available when Web Share does not support files.
}
function recoveryControls(){
  const visible=!!(draft?.failure&&previewURL&&!retaking);
  $('recovery').hidden=!visible;
  const link=$('download');
  link.removeAttribute('href');
  if(!visible)return;
  $('repair').hidden=draft.failure!=='damaged';
  $('repair').disabled=busy;
  $('share').hidden=!shareFile();
  $('share').disabled=busy;
  link.setAttribute('aria-disabled',String(busy));
  if(!busy){link.href=previewURL;link.download=draft.name;}
}
function controls(next){
  mode=next;const label={capture:'Take photo',send:'Send photo',retry:'Retry send',sending:'Sending…',done:'Take another'}[next];
  $('shutter').dataset.mode=next;$('shutter').setAttribute('aria-label',label);$('shutter-label').textContent=label;
  $('shutter').disabled=busy||next==='capture'&&!ready;
  $('retake').hidden=!draft||retaking||next==='done';$('retake').disabled=busy;$('undo').hidden=!retaking;$('undo').disabled=busy;
  recoveryControls();illumination();
}
function stop(){cameraEpoch++;stream?.getTracks().forEach(t=>t.stop());stream=null;$('video').srcObject=null;ready=false;}
function releasePreview(){if(previewURL)URL.revokeObjectURL(previewURL);previewURL=null;$('preview').removeAttribute('src');$('preview').hidden=true;}
function showPreview(blob){releasePreview();previewURL=URL.createObjectURL(blob);$('preview').src=previewURL;$('preview').hidden=false;$('camera-help').hidden=true;}
// Fit the guides to the full, uncropped frame, including after rotating the phone.
function fitGuides(){
  const box=$('frame'),video=$('video'),preview=$('preview');
  const ratio=preview.hidden?video.videoWidth/video.videoHeight:preview.naturalWidth/preview.naturalHeight;
  if(!Number.isFinite(ratio)||!ratio)return;
  const w=box.clientWidth,h=box.clientHeight;
  const x=(w-.896*Math.min(w,h*ratio))/2,y=(h-.904*Math.min(h,w/ratio))/2;
  $('guides').style.inset=y+'px '+x+'px';
}
$('video').addEventListener('resize',fitGuides);
$('preview').addEventListener('load',fitGuides);
new ResizeObserver(fitGuides).observe($('frame'));
async function camera(){
  stop();const epoch=cameraEpoch;
  releasePreview();$('camera-help').hidden=true;controls('capture');status('Starting the camera…');
  try{
    if(!navigator.mediaDevices?.getUserMedia)throw Error('The camera needs a trusted HTTPS connection.');
    const video=$('video'), feed=await navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:{ideal:'environment'},width:{ideal:4032},height:{ideal:3024}}});
    if(epoch!==cameraEpoch){feed.getTracks().forEach(t=>t.stop());return;}
    stream=feed;
    feed.getVideoTracks()[0].addEventListener('ended',()=>{
      if(epoch!==cameraEpoch)return;
      stop();controls('capture');$('camera-help').hidden=false;
      $('camera-message').textContent='The camera stopped. Start it again to take a photo.';
      $('start').textContent='Try camera again';status(retaking?'You can still undo the retake.':'');
    },{once:true});
    video.srcObject=feed;await video.play();
    if(epoch!==cameraEpoch)return;
    ready=video.videoWidth>0;controls('capture');status(retaking?'Your previous shot is kept until you take its replacement.':'');
  }catch(e){
    if(epoch!==cameraEpoch)return;
    stop();$('camera-help').hidden=false;$('camera-message').textContent=e.name==='NotAllowedError'?'Allow Camera in Safari’s website settings, then try again.':'Camera unavailable. Check camera access, then try again.';
    $('start').textContent='Try camera again';controls('capture');status(retaking?'You can still undo the retake.':'');
  }
}
$('video').addEventListener('loadeddata',()=>{if(stream&&mode==='capture'){ready=$('video').videoWidth>0;controls(mode);}});
async function request(url,opts={},timeout=35000){
  const abort=new AbortController(),timer=setTimeout(()=>abort.abort(),timeout);
  try{
    const response=await fetch(url,{...opts,signal:abort.signal,credentials:'same-origin',cache:'no-store',redirect:'error'});
    const data=await response.json();
    if(!response.ok){
      const error=Error(data?.error||'The receiver could not finish. Retry the same shot.');
      error.damaged=response.status===409&&data?.code==='original_damaged';
      throw error;
    }
    return data;
  }catch(e){if(e instanceof TypeError||e.name==='AbortError'||e instanceof SyntaxError)throw Error('PC unavailable. Wake it, open Pastebound and check the Wi-Fi.');throw e;}
  finally{clearTimeout(timer);}
}
async function enter(){
  $('setup').hidden=true;$('camera').hidden=false;$('destination').textContent=device.receiver;
  $('connection').hidden=false;checkPC();
  if(draft){showPreview(draft.blob);controls('send');readyStatus('Your unsent photo is ready.');}
  else await camera();
}
$('pair-form').addEventListener('submit',async e=>{
  e.preventDefault();if(busy||!invite)return;busy=true;$('pair').disabled=true;$('setup-status').textContent='Pairing with '+pc+'…';
  try{
    const res=await request('/api/pair',{method:'POST',headers:{'Content-Type':'application/json','X-Pastebound':'1'},body:JSON.stringify({invite,name:$('device-name').value})});
    device={receiver:res.receiver};await write('device',device);invite=null;busy=false;await enter();
  }catch(err){$('setup-status').textContent=err.message;}finally{busy=false;$('pair').disabled=false;}
});
async function capture(){
  if(!ready||busy||!stream?.active)return;busy=true;controls(mode);status('Keeping your shot…');
  motion($('dial'),[{transform:'scale(1)'},{transform:'scale(.89)',offset:.4},{transform:'scale(1.025)',offset:.77},{transform:'scale(1)'}],175);
  motion($('flash'),[{opacity:0},{opacity:.48,offset:.23},{opacity:0}],135);
  motion($('guides'),[{transform:'scale(1)'},{transform:'scale(.94)',offset:.4},{transform:'scale(1)'}],175);
  let candidate;
  try{
    const video=$('video'),canvas=document.createElement('canvas');canvas.width=video.videoWidth;canvas.height=video.videoHeight;
    canvas.getContext('2d',{alpha:false}).drawImage(video,0,0);
    const blob=await new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error()),'image/jpeg',.95));
    const bytes=await blob.arrayBuffer(),id=crypto.randomUUID();candidate={id,name:'Photo-'+new Date().toISOString().replace(/[:.]/g,'-')+'.jpg',sha256:hex(await crypto.subtle.digest('SHA-256',bytes))};
    // ArrayBuffer also works on WebKit ports which reject Blob-backed IndexedDB records.
    await write('draft',{...candidate,bytes,type:blob.type},draft?.id||null);draft={...candidate,blob};retaking=false;stop();showPreview(blob);busy=false;controls('send');status('Ready to send');
  }catch(err){
    if(err.name==='InvalidModificationError'){
      try{
        const current=await savedShot();
        retaking=false;stop();
        showChangedShot(current,current?'Another tab changed the photo. Check this shot before sending.':'Another tab finished this shot. Take another photo.');
        return;
      }catch{} // Keep the in-memory shot and Undo available if storage is unavailable.
    }
    busy=false;controls('capture');status('Could not keep this shot on the phone. Check free storage, then take it again.');
  }
}
function travel(){
  if(reduced.matches||!Element.prototype.animate||!previewURL)return;
  flight?.cancel();
  const a=$('shutter-disc').getBoundingClientRect(),b=$('screen').getBoundingClientRect(),x=a.left+a.width/2-21,y=a.top+a.height/2-25;
  const el=new Image();el.src=previewURL;el.alt='';el.className='flight';
  document.body.append(el);
  const endX=b.left+b.width/2-21,endY=b.top+b.height/2-25;
  const animation=flight=el.animate(Array.from({length:13},(_,i)=>{
    const t=i/12,dx=x+(endX-x)*t,dy=y+(endY-y)*t-76*4*t*(1-t);
    return {transform:'translate('+dx+'px,'+dy+'px) rotate('+(12*t-8)+'deg) scale('+(.32+.68*Math.sin(Math.PI*t))+')',opacity:Math.min(1,(1-t)*5)};
  }),{duration:220,easing:'ease-in-out'});
  animation.onfinish=animation.oncancel=()=>el.remove();
}
async function savedShot(){
  const [value,marker]=await Promise.all([read('draft'),read('recovery')]);
  if(value&&!value.blob&&value.bytes){
    value.blob=new Blob([value.bytes],{type:value.type||'image/jpeg'});
    delete value.bytes;
  }
  if(value&&marker?.id===value.id&&marker.sha256===value.sha256)value.failure=marker.kind;
  return value;
}
function showChangedShot(value,message){
  draft=value;busy=false;
  if(value){showPreview(value.blob);controls('send');}
  else{releasePreview();controls('done');}
  status(message);
}
async function send(repair=false){
  if(!draft||busy||retaking||(repair&&draft.failure!=='damaged'))return;
  const shot=draft,opener=document.activeElement;
  busy=true;++probe;controls('sending');status(repair?'Repairing the PC copy…':'Sending to '+device.receiver+'…');
  let received=false;
  try{
    if(await read('draft').then(d=>d?.id)!==shot.id){
      const current=await savedShot();
      showChangedShot(current,current?'Your shot changed in another tab. Check this photo before sending.':'This shot is no longer pending. Take another photo.');
      return;
    }
    travel();
    const headers={'Content-Type':'image/jpeg','X-Pastebound':'1','X-Photo-Name':shot.name,'X-Photo-SHA256':shot.sha256};
    if(repair)headers['X-Pastebound-Repair']='1';
    const r=await request('/api/photos/'+shot.id+(repair?'/repair':''),{method:'POST',headers,body:shot.blob});
    if(r.status!=='received'||r.id!==shot.id||r.sha256!==shot.sha256||r.bytes!==shot.blob.size||r.receiver!==device.receiver)throw Error('No matching receipt came back.');
    received=true;connection(true);
    try{await write('draft',null,shot.id);}
    catch(error){
      // Another tab may have cleared this item or captured a replacement during transfer.
      const next=await savedShot();
      if(next?.id===shot.id)throw error;
      if(next){showChangedShot(next,'Previous shot received by '+r.receiver+'. Your next photo is ready.');return;}
    }
    draft=null;busy=false;controls('done');status(repair?'✓ PC copy repaired':'✓ Received by '+r.receiver,'success');
  }catch(err){
    shot.failure=err.damaged?'damaged':'failed';
    try{
      // Persist only the recovery hint. The exact draft bytes stay in their original record.
      await write('recovery',{id:shot.id,sha256:shot.sha256,kind:shot.failure},shot.id);
    }catch{
      // Even if IndexedDB is unavailable, keep offering this tab's in-memory copy.
      try{
        const current=await savedShot();
        if(current?.id!==shot.id){
          showChangedShot(current,current?'Another tab saved a new shot. Check it before sending.':'This shot is no longer pending. Take another photo.');
          return;
        }
      }catch{}
    }
    busy=false;controls('retry');
    if(err.damaged){connection(true);status(damageHelp);}
    else{
      if(!received){connection(false);checkPC();}
      status(received?'Received, but the phone could not clear its saved shot. Retry safely.':err.message+' Your shot is kept.');
    }
  }finally{
    if(document.activeElement===document.body&&(opener===$('shutter')||opener===$('repair'))){
      (opener===$('repair')&&draft?.failure==='damaged'?opener:$('shutter')).focus({preventScroll:true});
    }
  }
}
$('repair').onclick=()=>send(true);
$('download').onclick=e=>{
  if(busy||!draft?.failure||retaking){e.preventDefault();return;}
  status('Check Downloads for your copy. Your shot stays here.');
};
$('share').onclick=async()=>{
  if(busy||!draft?.failure||retaking)return;
  const file=shareFile();
  if(!file){status('Sharing unavailable. Use Download photo.');return;}
  busy=true;controls(mode);status('Choose where to share this photo.');
  try{
    // Start in the tap handler. Opening a share sheet is not proof of delivery.
    await navigator.share({files:[file]});
    status('Check the destination for your copy. Your shot stays here.');
  }catch(e){
    status(e.name==='AbortError'?'Sharing cancelled. Your shot stays here.':'Could not share. Try Download photo.');
  }finally{
    busy=false;controls(mode);
    if(document.activeElement===document.body)($('share').hidden?$('download'):$('share')).focus({preventScroll:true});
  }
};
$('shutter').onclick=()=>{if(mode==='capture')capture();else if(mode==='done')camera();else if(mode==='send'||mode==='retry')send();};
$('start').onclick=camera;
$('retake').onclick=()=>{if(!busy&&draft){retaking=true;camera();}};
$('undo').onclick=()=>{if(!busy&&draft){stop();retaking=false;showPreview(draft.blob);controls('send');readyStatus('Your previous shot is ready.');$('shutter').focus();}};
window.addEventListener('pagehide',stop);
document.addEventListener('visibilitychange',()=>{if(document.hidden){if(mode==='capture')stop();}else if(device&&!$('camera').hidden&&mode==='capture'&&!busy)camera();});
window.addEventListener('pageshow',e=>{if(e.persisted&&device&&!$('camera').hidden&&mode==='capture'&&!stream)camera();});
(async()=>{
  try{
    db=await openDB();[device,draft]=await Promise.all([read('device'),savedShot()]);
    if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{});
    if(invite){$('setup-help').textContent='Pair once to send photos directly to '+pc+' on your local network.';$('pair').textContent='Pair with '+pc;$('pair-form').hidden=false;}
    else if(device)await enter();
  }catch{ $('setup-status').textContent='Local storage is unavailable. Open this address in regular Safari and check free space.';}
})();
