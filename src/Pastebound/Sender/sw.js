/* The cache contains only the sender shell. Credentials, photos and API receipts never enter it. */
const version='pastebound-shell-opal-3';
const files=['/','/sender.js','/style.css','/mark.svg','/icon.png','/manifest.webmanifest'];
self.addEventListener('install',e=>e.waitUntil(caches.open(version).then(c=>c.addAll(files)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('pastebound-shell-')&&k!==version).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
 const u=new URL(e.request.url);
 if(e.request.method==='GET'&&u.origin===location.origin&&files.includes(u.pathname))
   e.respondWith(caches.open(version).then(async c=>(await c.match(u.pathname))||fetch(e.request)));
});
