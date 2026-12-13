"""Headless receiver-to-Viewfinder checks. Use a copied lab tree and an isolated output folder."""
import argparse
import json
import os
import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("snapshot", type=Path, help="Isolated source root containing tests/headless and .work/engineering/lab-{before,after}")
parser.add_argument("build", choices=("before", "after"))
args = parser.parse_args()
snapshot = args.snapshot.resolve(strict=True)
repo = Path(__file__).resolve().parents[2]
output = Path(os.environ["PASTEBOUND_LAB_EVIDENCE"]).resolve()
if snapshot == repo or output == repo or (repo / "docs/engineering") in (output, *output.parents):
    parser.error("Use disposable builds and a new evidence directory.")
sys.path.insert(0, str(snapshot / "tests/headless"))
from lab import ART, ROOT, check, dump, receiver, sha
from sender import pin

check(ROOT == snapshot and output == ART.resolve(), "Unexpected lab paths")

# Keep the real OS picker closed. Exercise all Web Share outcomes by intercepting the
# browser API at the File boundary, including denial and a rejected capability check.
SHARE = """
if(location.protocol==='https:' && !window.picker){
window.picker={capability:sessionStorage.getItem('capability')||'files',outcome:'AbortError',opened:0};
Object.defineProperties(navigator,{
  canShare:{value:({files})=>{
    if(picker.capability==='throws')throw new Error();
    return picker.capability==='files' && files?.length===1 && files[0] instanceof File;
  }},
  share:{value:async({files:[file]})=>{
    picker.opened++;
    picker.active=navigator.userActivation.isActive;
    picker.name=file.name;
    picker.type=file.type;
    picker.bytes=file.size;
    picker.sha256=hex(await crypto.subtle.digest('SHA-256',await file.arrayBuffer()));
    if(picker.outcome)throw new DOMException('',picker.outcome);
  }}
});
window.motionStarts=0;
const animate=Element.prototype.animate;
Element.prototype.animate=function(...args){window.motionStarts++;return animate.apply(this,args)};
}
"""


def run():
    start = time.monotonic()
    version = args.build
    baseline = version == "before"
    source = (snapshot / "baseline" if baseline else snapshot) / "src/Pastebound"
    report = {
        "scope": "Synthetic camera and loopback HTTPS, stubbed file sharing, real browser downloads, alert claims only",
        "build": "RC1" if baseline else "RC2",
        "sources": {p.name: sha(p.read_bytes()) for p in
                    [source / "Inbox.cs", source / "LocalServer.cs", *(source / "Sender").glob("*")] if p.is_file()},
        "checks": {},
    }

    def verify(label, condition, **evidence):
        verdict = "Passed" if condition else "Failed"
        report["checks"][label] = dict(result=verdict, **evidence)
        report["elapsedSeconds"] = round(time.monotonic() - start, 2)
        dump("viewfinder-" + version, report)
        print(label, verdict, flush=True)
        check(condition, label)

    with receiver(version, False) as r, sync_playwright() as pw:
        downloads = r.home / "downloads"
        browser = pw.chromium.launch(headless=True, channel="msedge", downloads_path=downloads, args=[
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
            "--disable-background-networking", "--ignore-certificate-errors-spki-list=" + pin(r)])
        report.update(engine="Headless Microsoft Edge " + browser.version, labSha256=sha(r.dll.read_bytes()))
        ctx = browser.new_context(permissions=["camera"], viewport={"width": 375, "height": 812},
                                  reduced_motion="reduce", accept_downloads=True)
        ctx.add_init_script(SHARE)
        ctx.set_default_timeout(12000)
        page = ctx.new_page()
        requests = []
        page_errors = []
        ctx.on("weberror", lambda e: page_errors.append(e.error.name))

        def observe(req):
            if "/api/photos/" in req.url:
                requests.append((req.url.endswith("/repair"), req.headers.get("x-pastebound-repair")))

        ctx.on("request", observe)
        shutter = page.locator("#shutter")
        status = page.locator("#status")
        repair = page.locator("#repair")
        recovery = page.locator("#recovery")
        download = page.locator("#download")
        share = page.locator("#share")

        def mode(value, tab=page):
            button = tab.locator("#shutter")
            expect(button).to_have_attribute("data-mode", value)
            expect(button).to_be_enabled()

        def shot():
            return page.evaluate("""async()=>{
              const d=await read('draft');
              if(!d)return null;
              const bytes=d.bytes||await d.blob.arrayBuffer();
              const hash=hex(await crypto.subtle.digest('SHA-256',bytes));
              if(d.sha256!==hash)throw Error('Corrupted draft');
              return {id:d.id,name:d.name,sha256:hash,bytes:bytes.byteLength};
            }""")

        def post(button=shutter):
            with page.expect_response(lambda res: "/api/photos/" in res.url) as response:
                button.press("Enter")
            return response.value.status

        def capture():
            if page.evaluate("mode==='done'"):
                shutter.press("Enter")
            mode("capture")
            shutter.press("Space")
            mode("send")
            expect(recovery).to_be_hidden()
            return shot()

        def drop(route):
            # Deliver the exact request to our loopback receiver, then lose only the response.
            req = route.request
            check(req.url.startswith(r.origin + "/api/photos/"), "Unrecognised host")
            headers = {k: v for k, v in req.headers.items() if k.startswith("x-") or k == "content-type"}
            reply = r.session.post(req.url, headers=headers, data=req.post_data_buffer,
                                   cookies={d["name"]: d["value"] for d in ctx.cookies()}, timeout=15)
            route.abort("failed")
            check(reply.status_code == 200, "Commit failed")

        def lose_receipt(pending, damage):
            before = len(r.items())
            prior = len(r.cmd("alerts"))
            page.route("**/api/photos/*", drop, times=1)
            shutter.press("Enter")
            mode("retry")
            item, = [i for i in r.items() if i["id"] == pending["id"]]
            original = r.path(item)
            check(sha(original.read_bytes()) == pending["sha256"] and pending == shot(), "Wrong commit")
            check(len(r.items()) == before + 1 and len(r.cmd("alerts")) == prior + 1, "Duplicate arrival")
            if not baseline:
                expect(download).to_be_visible()
                expect(repair).to_be_hidden()
            # No copy of the original retained for recovery. Change the disposable file in place.
            if damage == "missing":
                original.unlink()
            elif damage == "truncated":
                with original.open("r+b") as f:
                    f.truncate(pending["bytes"] // 2)
            elif damage == "one byte":
                with original.open("r+b") as f:
                    f.seek(-1, 2)
                    end = f.read(1)[0]
                    f.seek(-1, 2)
                    f.write(bytes([end ^ 1]))
            return original

        def restored(file, pending, damage_hash, total):
            preserved = [sha(p.read_bytes()) for p in file.parent.glob("preserved-*")]
            return (sha(file.read_bytes()) == pending["sha256"] and file.stat().st_size == pending["bytes"]
                    and preserved == ([damage_hash] if damage_hash else []) and len(r.items()) == total
                    and sum(item["id"] == pending["id"] for item in r.items()) == 1
                    and (file.parent / "notified").is_file() and not shot()
                    and not page.evaluate("read('recovery').then(Boolean)"))

        page.goto(r.origin + "/#pair=" + r.cmd("pair")["invite"])
        page.locator("#pair").click()
        mode("capture")
        page.wait_for_function("navigator.serviceWorker.controller?.state==='activated'")
        pending = capture()
        file = lose_receipt(pending, "one byte")
        damaged = sha(file.read_bytes())
        verify("Lost acknowledgement after one commit", shot() == pending and len(r.items()) == 1
               and len(r.cmd("alerts")) == 1 and damaged != pending["sha256"]
               and file.stat().st_size == pending["bytes"], digest=pending["sha256"],
               damagedDigest=damaged, size=pending["bytes"], alertsBeforeRestart=len(r.cmd("alerts")))
        codes = []
        for attempt in range(3):
            if attempt == 1:
                page.reload(wait_until="domcontentloaded")
                mode("send")
                if not baseline:
                    expect(repair).to_be_visible()
            if attempt == 2:
                r.restart()
            codes.append(post())
            mode("retry")
            check(pending == shot() and sha(file.read_bytes()) == damaged, "Ordinary retry changed bytes")
        verify("Three safe retries across reload and restart",
               codes == [409] * 3 and len(r.items()) == 1 and not r.cmd("alerts")
               and all(entry == (False, None) for entry in requests),
               http=codes, alertsAfterRestart=len(r.cmd("alerts")))
        if baseline:
            verify("Reproduced RC1 limitation", not recovery.count() and not download.count() and not repair.count()
                   and page.locator("#retake").is_visible() and shutter.get_attribute("aria-label") == "Retry send",
                   localExportAvailable=False, explicitRepairAvailable=False)
            browser.close()
            return
        expect(repair).to_be_visible()
        expect(status).to_contain_text("damaged")
        expect(shutter).to_be_focused()
        verify("Only the coded damage response offers repair", len(requests) == 4 and shot() == pending)

        # The workstation label is masked only in image output. Layout is measured with its actual width.
        def screenshot(name):
            page.screenshot(path=ART / (name + ".png"), full_page=True, mask=[page.locator("#destination")],
                            mask_color="#681f2c")

        samples = []
        page.wait_for_function("connected===true")
        page.keyboard.press("Tab")
        expect(page.get_by_role("button", name="Repair PC copy")).to_be_focused()
        for width, height, percent in [(375, 812, 100), (414, 896, 100), (1440, 900, 100),
                                        (375, 812, 200), (414, 896, 200), (320, 568, 100)]:
            page.set_viewport_size({"width": width, "height": height})
            page.evaluate("p=>document.documentElement.style.fontSize=p+'%'", percent)
            page.evaluate("()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done(true))))")
            measured = page.evaluate("""()=>{
              const targets=[...document.querySelectorAll('#camera button:not([hidden]),#download')]
                .filter(e=>e.getClientRects().length>0);
              const bounds=targets.map(n=>n.getBoundingClientRect());
              return {width:innerWidth,height:innerHeight,scrollWidth:document.documentElement.scrollWidth,
                scrollHeight:document.documentElement.scrollHeight,
                minTarget:Math.floor(Math.min(...bounds.flatMap(b=>[b.width,b.height]))),
                clipped:targets.filter(e=>e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+1).map(e=>e.id),
                overlap:bounds.some((a,i)=>bounds.slice(i+1).some(b=>Math.min(a.right,b.right)>Math.max(a.left,b.left)+.5
                  && Math.min(a.bottom,b.bottom)>Math.max(a.top,b.top)+.5)),
                focusWidth:getComputedStyle(document.activeElement).outlineWidth};
            }""")
            samples.append(dict(measured, textPercent=percent))
            if width != 320:
                screenshot(f"recovery-{width}-{percent}")
        verify("Recovery reflows with large text and visible focus",
               all(s["scrollWidth"] <= s["width"] and s["minTarget"] >= 44
                   and not s["clipped"] and not s["overlap"] and s["focusWidth"] == "3px" for s in samples),
               layouts=samples)
        page.set_viewport_size({"width": 375, "height": 812})
        page.evaluate("document.documentElement.style.fontSize='100%'")
        page.keyboard.press("Tab")
        expect(page.get_by_role("link", name="Download photo")).to_be_focused()
        page.keyboard.press("Tab")
        expect(page.get_by_role("button", name="Share photo")).to_be_focused()
        verify("Keyboard order and reduced motion", page.evaluate(
            """motionStarts===0 && !document.querySelector('.flight') &&
               document.activeElement.matches(':focus-visible') && document.getElementById('status').role==='status'"""),
            tabOrder=["Retry send", "Repair PC copy", "Download photo", "Share photo"])

        # A real download needs no receiver, gallery permission or share provider.
        before_exports = len(requests)
        r.stop()
        page.reload(wait_until="domcontentloaded")
        mode("send")
        expect(page.locator("#link-state")).to_have_text("Offline")
        expect(repair).to_be_visible()
        expect(download).to_be_visible()
        verify("Offline reload retains exact shot and recovery actions", shot() == pending
               and len(requests) == before_exports and not page.evaluate("picker.opened"))
        for outcome, text in [("AbortError", "cancelled"), ("NotAllowedError", "Could not share"),
                              ("", "Check the destination")]:
            page.evaluate("s=>picker.outcome=s", outcome)
            prior = page.evaluate("picker.opened")
            share.press("Enter")
            expect(status).to_contain_text(text)
            expect(share).to_be_enabled()
            handed = page.evaluate("picker")
            verify("File share stub " + (outcome or "resolved without claiming delivery"),
                   handed["opened"] == prior + 1 and handed["active"] and handed["type"] == "image/jpeg"
                   and all(handed[k] == pending[k] for k in ["sha256", "bytes", "name"]) and shot() == pending
                   and status.get_attribute("data-kind") != "success" and len(requests) == before_exports,
                   handedDigest=handed["sha256"], bytes=handed["bytes"])
        for capability in ("throws", "unsupported"):
            page.evaluate("kind=>sessionStorage.setItem('capability',kind)", capability)
            page.reload(wait_until="domcontentloaded")
            mode("send")
            expect(share).to_be_hidden()
            expect(download).to_be_visible()
        with page.expect_download() as result:
            download.press("Enter")
        saved = result.value
        path = saved.path()
        check(downloads.resolve() in path.resolve().parents, "Download escaped its disposable directory")
        digest = sha(path.read_bytes())
        verify("Offline browser download without Web Share",
               digest == pending["sha256"] and path.stat().st_size == pending["bytes"]
               and saved.suggested_filename == pending["name"] and not saved.failure() and shot() == pending
               and status.get_attribute("data-kind") != "success" and len(requests) == before_exports,
               downloadedDigest=digest, bytes=path.stat().st_size, shareCapabilities=["throws", "unsupported"])
        saved.delete()
        screenshot("offline-download-375")
        page.evaluate("sessionStorage.removeItem('capability')")
        page.reload(wait_until="domcontentloaded")
        mode("send")
        page.locator("#retake").press("Enter")
        mode("capture")
        expect(recovery).to_be_hidden()
        page.locator("#undo").press("Enter")
        mode("send")
        expect(repair).to_be_visible()
        expect(shutter).to_be_focused()
        verify("Retake and Undo preserve the failed draft", shot() == pending and len(requests) == before_exports)
        r.start()
        page.evaluate("checkPC()")
        page.wait_for_function("connected===true")
        # Re-enter the repair handler while the first call is still waiting on IndexedDB.
        page.evaluate("document.getElementById('repair').addEventListener('click',()=>send(true),{once:true})")
        code = post(repair)
        mode("done")
        expect(shutter).to_be_focused()
        expect(recovery).to_be_hidden()
        verify("Explicit repair after export and restart, repeated action suppressed",
               code == 200 and requests[before_exports:] == [(True, "1")] and not r.cmd("alerts")
               and restored(file, pending, damaged, 1) and page.evaluate("motionStarts===0"),
               http=code, repairedDigest=sha(file.read_bytes()), alertsAfterRestart=len(r.cmd("alerts")))

        pending = capture()
        file = lose_receipt(pending, "missing")
        code = post()
        mode("retry")
        expect(repair).to_be_visible()
        verify("Missing original stays missing on ordinary retry", code == 409 and not file.exists()
               and shot() == pending and len(r.items()) == 2, http=code)
        page.route("**/api/photos/*/repair", drop, times=1)
        repair.press("Enter")
        mode("retry")
        expect(download).to_be_visible()
        verify("Lost repair acknowledgement still retains draft", sha(file.read_bytes()) == pending["sha256"]
               and len(r.cmd("alerts")) == 1 and shot() == pending and len(r.items()) == 2)
        r.restart()
        page.reload(wait_until="domcontentloaded")
        mode("send")
        expect(download).to_be_visible()
        code = post()
        mode("done")
        verify("Retry after missing-file repair and restart", code == 200 and restored(file, pending, None, 2)
               and not r.cmd("alerts"), http=code)

        pending = capture()
        file = lose_receipt(pending, "truncated")
        damaged = sha(file.read_bytes())
        check(post() == 409, "Expected a repairable record")
        mode("retry")
        page.route("**/api/photos/*/repair", lambda route: route.abort("connectionreset"), times=1)
        repair.press("Enter")
        mode("retry")
        expect(repair).to_be_hidden()
        verify("Interrupted repair before publication", shot() == pending and sha(file.read_bytes()) == damaged
               and len(r.cmd("alerts")) == 1 and len(r.items()) == 3)
        check(post() == 409, "Truncated file must remain unacknowledged")
        mode("retry")
        bad_receipt = {**pending, "status": "received", "bytes": pending["bytes"] + 1,
                       "receiver": page.evaluate("device.receiver")}
        page.route("**/api/photos/*/repair", lambda route: route.fulfill(status=200, json=bad_receipt), times=1)
        code = post(repair)
        mode("retry")
        expect(status).to_contain_text("No matching receipt")
        verify("False success with incorrect size rejected", code == 200 and shot() == pending
               and sha(file.read_bytes()) == damaged and len(r.cmd("alerts")) == 1, http=code)
        check(post() == 409, "Expected a fresh explicit repair action")
        mode("retry")

        def another_tab():
            second = ctx.new_page()
            second.goto(r.origin)
            mode("send", second)
            expect(second.locator("#repair")).to_be_visible()
            return second

        def hold_repair(tab):
            queue = []

            def pause(route):
                queue.append(route)
                tab.evaluate("document.documentElement.dataset.repairPaused='yes'")

            tab.evaluate("delete document.documentElement.dataset.repairPaused")
            tab.route("**/api/photos/*/repair", pause, times=1)
            tab.locator("#repair").press("Enter")
            expect(tab.locator("html")).to_have_attribute("data-repair-paused", "yes")
            expect(tab.locator("#shutter")).to_be_disabled()
            expect(tab.locator("#repair")).to_be_disabled()
            check(tab.locator("#download").get_attribute("href") is None, "Export still active in flight")
            return queue[0]

        second = another_tab()
        index = len(requests)
        left, right = hold_repair(page), hold_repair(second)
        left.continue_()
        right.continue_()
        mode("done")
        mode("done", second)
        verify("Two in-flight repairs of truncated original", requests[index:] == [(True, "1")] * 2
               and restored(file, pending, damaged, 3) and len(r.cmd("alerts")) == 1,
               preservedDigest=damaged, receipts=len(r.items()), alertClaimsSinceRestart=len(r.cmd("alerts")))
        second.close()

        # A replacement shot must survive even when a late tab holds the old acknowledgement.
        pending = capture()
        file = lose_receipt(pending, "one byte")
        damaged = sha(file.read_bytes())
        check(post() == 409, "Expected a repairable record")
        mode("retry")
        second = another_tab()
        stale = another_tab()
        stale_camera = another_tab()
        held = hold_repair(page)
        second.locator("#retake").press("Enter")
        mode("capture", second)
        second.locator("#shutter").press("Space")
        mode("send", second)
        replacement = shot()
        stale_camera.locator("#retake").press("Enter")
        mode("capture", stale_camera)
        stale_camera.locator("#shutter").press("Space")
        mode("send", stale_camera)
        verify("Stale retake preserves and displays the other tab's replacement",
               shot() == replacement and stale_camera.evaluate("draft.id") == replacement["id"]
               and "Another tab" in stale_camera.locator("#status").inner_text())
        stale_camera.close()
        index = len(requests)
        stale.locator("#repair").press("Enter")
        mode("send", stale)
        expect(stale.locator("#repair")).to_be_hidden()
        verify("Stale repair action stopped before upload",
               len(requests) == index and stale.evaluate("draft.id") == replacement["id"] != pending["id"])
        held.continue_()
        mode("send")
        expect(recovery).to_be_hidden()
        verify("Late repair receipt cannot clear replacement", shot() == replacement
               and page.evaluate("draft.id") == replacement["id"] and sha(file.read_bytes()) == pending["sha256"]
               and [sha(p.read_bytes()) for p in file.parent.glob("preserved-*")] == [damaged]
               and len(r.items()) == 4 and len(r.cmd("alerts")) == 2)
        second.close()
        stale.close()

        # Preserve a legacy Blob-backed draft through an incompatible response and a reload.
        page.evaluate("""async()=>{
          const {bytes,type,...fields}=await read('draft');
          await write('draft',{...fields,blob:new Blob([bytes],{type})},fields.id);
        }""")
        page.reload(wait_until="domcontentloaded")
        mode("send")
        for code, body in [(409, {"error": "Original missing or damaged."}),
                           (409, {"error": "Conflict", "code": "conflict"}),
                           (503, {"error": "Unavailable", "code": "original_damaged"})]:
            page.route("**/api/photos/*", lambda route: route.fulfill(status=code, json=body), times=1)
            check(post() == code, "Expected the incompatible response")
            mode("retry")
            expect(repair).to_be_hidden()
            expect(download).to_be_visible()
        page.reload(wait_until="domcontentloaded")
        mode("send")
        expect(download).to_be_visible()
        expect(repair).to_be_hidden()
        with page.expect_download() as result:
            download.press("Enter")
        saved = result.value
        verify("Legacy Blob export, no repair inferred from text or status alone",
               sha(saved.path().read_bytes()) == replacement["sha256"] and shot() == replacement
               and len(r.items()) == 4 and len(r.cmd("alerts")) == 2)
        saved.delete()

        file = lose_receipt(replacement, "one byte")
        damaged = sha(file.read_bytes())
        check(post() == 409, "Expected a repairable record")
        mode("retry")
        # Change the synthetic receipt between the warning and the explicit repair.
        record = file.parent / "receipt.json"
        metadata = json.loads(record.read_bytes())
        metadata["sha256"] = "0" * 64
        record.write_text(json.dumps(metadata), encoding="utf-8")
        code = post(repair)
        mode("retry")
        expect(repair).to_be_hidden()
        expect(download).to_be_visible()
        verify("Conflicting receipt refuses repair and retains export", code == 409 and shot() == replacement
               and sha(file.read_bytes()) == damaged and not list(file.parent.glob("preserved-*"))
               and len(r.items()) == 5 and len(r.cmd("alerts")) == 3, http=code)
        cache = page.evaluate("""async()=>Promise.all((await caches.keys()).map(async k=>[k,
          (await (await caches.open(k)).keys()).map(r=>new URL(r.url).pathname)]))""")
        verify("Static-only cache and no browser exceptions", not page_errors and len(cache) == 1
               and cache[0][0] == "pastebound-shell-opal-6" and set(cache[0][1]) == {
                   "/", "/style.css", "/sender.js", "/icon.png", "/mark.svg", "/manifest.webmanifest"}
               and not any(r.incoming.iterdir()), cache=cache, pageErrors=page_errors)
        browser.close()


if __name__ == "__main__":
    run()
