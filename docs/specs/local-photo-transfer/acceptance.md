# Milestone 1 acceptance

Tested on 11 December 2026. The receiver and both Windows actions are runnable. **Physical iPhone 11 acceptance remains open.** The sender used for the desktop run took a fresh frame from a labelled virtual camera. The supplied design GIF was never used as test evidence.

| M1 check | Result | Evidence |
|---|---|---|
| Pair | **Not tested** | No physical iPhone was available. The test decoded both QR images from the actual pairing window, matched the root fingerprint, paired over TLS 1.3 and reused the same cookie after killing and restarting the receiver. An unpaired upload returned 401 and a consumed invitation returned 403. [Protocol results](evidence/windows-run.json) |
| Receive | **Passed** | With the receiver window closed, one JPEG produced one Windows notification record. Its [live banner](evidence/windows-banner.png) showed the photo, **Copy image** and **Save to Pictures**. Arrival left the clipboard sequence unchanged and created no picture. [Windows results](evidence/windows-run.json) |
| Copy | **Passed** | Clicking **Copy image** on the live banner returned focus to the same Paint document without opening Pastebound or clicking back into Paint. A real **Ctrl+V** pasted the 512 × 576 image. Paint’s saved result differed from the decoded original by less than half a level per RGB channel on average. Separately, an EXIF orientation-6 JPEG stored at 440 × 320 copied upright at 320 × 440. [Paint screenshot](evidence/paint-banner-paste.png) · [live-banner check](evidence/banner-run.json) · [EXIF check](evidence/windows-run.json) |
| Save and recover | **Passed** | **Save to Pictures** preserved the received bytes and an existing file, adding a numbered suffix. The tray reopened **Recent photos** after a missed notification. Both actions worked there and Windows reported the full save path. A separate extracted-ZIP test saved twice into the actual Windows Pictures known folder and verified both SHA-256 hashes. [Recent photos](evidence/recent-photos.png) · [packaged run](evidence/packaged-run.json) |
| Retry | **Not tested** | No physical phone retry was run. In the real sender on desktop Edge, an offline PC left the shot available after reloading. Dropping the reply *after* the PC committed the photo produced no early success. Retrying added no second receipt. Killing the receiver after 4,096 request bytes left no partial item after restart. Two retries then produced one item. [Interruption results](evidence/windows-run.json) |

## Test environment

- MSI MS-7C95 desktop, Windows 11 Pro x64 **10.0.26300.10075**, Microsoft Paint **11.2609.441.0**, Microsoft Edge **158.0.4370.61**. The test restored the pre-existing clipboard. Fault injection used a disposable profile and Pictures folder.
- Playwright desktop WebKit **27.2** exercised keyboard pairing, denied-camera recovery, restored draft storage and an acknowledged JPEG upload. This run used a seeded draft and a browser-context certificate exception. The TLS chain was verified separately against the QR-supplied root. [WebKit results](evidence/webkit-run.json)
- The packaged executable also listened on the PC’s actual private LAN address. A client on that same Windows host exercised the native Shortcut’s bearer-token and file-derived-ID protocol. The iPhone actions themselves were not run. [Package hashes and results](evidence/packaged-run.json)
- The live-banner focus check used the exact executable in the release ZIP. In a separate check using **Notification Center**, Windows kept the shell in front and the harness returned to Paint before pasting. The live-banner test explicitly forbids that refocus.
- Two earlier development runs returned HTTP 500 on a PNG upload. The cause was not isolated. The release passed the normal PNG path and [16 duplicate PNG requests from two concurrent clients](evidence/concurrent-retry.json), with one stored item and no staging files left behind.
- Verified formats were **JPEG**, including EXIF orientation 6, and **PNG**. The web sender captures JPEG. HEIC and Live Photos are outside M1.
- The [375 px sender](evidence/sender-375.png) and [desktop sender](evidence/sender-1440.png) use the approved oxblood mark and the shutter and destination positions from the [notification still](../../design/pastebound-transfer-still.png). Reduced-motion mode, Undo retake, keyboard focus and 200% text were exercised. Desktop WebKit widths included both sides of the 650 px breakpoint.

## What remains on the iPhone

Record the iOS version, verify the certificate fingerprint on the phone, pair by Camera QR and reconnect after restarting the PC. Take a new portrait photo on the physical iPhone 11, send it across Wi-Fi to the PC, click Copy and capture its paste into Paint. Repeat with the PC unavailable, then with an interrupted send. Confirm the phone retains its shot, leaves Photos unchanged and produces exactly one receipt on retry. The [iPhone instructions](../../iPhone.md) give the steps.
