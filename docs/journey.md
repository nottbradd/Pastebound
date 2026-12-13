# The Pastebound journal

## 11 December 2026 · From camera to cursor

Pastebound started with a familiar interruption. A message is half written on the PC, the thing worth photographing is right there, and sending the picture to yourself means leaving the conversation twice. The original brief was a phone camera with a destination and a Windows popup with two choices.

That led to an early decision about consent. Taking the photo and tapping **Send photo** belongs on the iPhone. Windows waits for **Copy image** or **Save to Pictures**. Either click confirms what the person wants. Until then, their clipboard and Pictures folder should stay as they were. **Recent photos** gives them somewhere to go if they miss the popup.

### Why the shutter changed

| First phone draft | Revised Viewfinder |
| --- | --- |
| <img src="design/early-camera-study.png" width="175" alt="First camera study with a wide yellow Take another button under the photo"> | <img src="design/white-shutter-study.png" width="175" alt="Revised camera study with a round white shutter and the destination at its right"> |

The yellow button drew attention away from the photograph. The revised Viewfinder gave that space to the image and put a familiar white shutter within reach of the thumb. In the approved flow, **Send photo** takes the shutter’s place after capture. **Retake** sits on the left and the computer’s name stays visible on the right. An alternative [contact sheet](design/contact-sheet-study.png) explored choosing pictures already on the phone. It was set aside for the later sharing flow.

### The name, mark and movement

The [three logo studies](design/logo-studies.svg) explored Frame Ferry, Pocket Slip and Pastebound. Pastebound earned its name at the PC end of the journey. The [chosen mark](design/pastebound-oxblood.svg) pairs a small photograph with a text cursor, right where the image is about to land. Oxblood `#681F2C` replaced blue for the identity. The shutter stayed white.

The [animation study](design/pastebound-transfer.gif) follows a coffee cup from capture to a Windows message. A thumbnail travels toward the selected computer in about 220 ms. The receipt has a separate job. **Received by Desktop** should appear only after the receiver acknowledges a usable image. With reduced motion, the confirmation still appears and the thumbnail stays put. The [still frame](design/pastebound-transfer-still.png) shows the two notification actions. Both are design references.

The [v0.1 spec](specs/local-photo-transfer/spec.md) split the work into two milestones. First prove one fresh shot from an iPhone 11 can reach one Windows PC. Then finish the native phone experience, share existing photos and screenshots, and switch between a remembered laptop and desktop.

*Design image credits.* The mockups use the coffee photograph by Rachel Michetti, Chelsea by Stefan van der Walt and the brick texture by CC0Textures, distributed with scikit-image under CC0.

## 11 December 2026 · The first Windows build

The [M1 plan](specs/local-photo-transfer/plan.md) put the Windows receiver in the system tray. The PC serves a camera page over local HTTPS, so the first sender can run in Safari without a signed iOS app. The phone keeps its draft until the PC returns a matching receipt. The [iPhone guide](iPhone.md) covers setup and the [build script](../scripts/build.ps1) produces an unsigned, self-contained Windows x64 ZIP.

| M1 check | What the build demonstrated |
| --- | --- |
| Pair | **Open on iPhone 11.** A Windows test client scanned the two displayed QR codes and reconnected after the receiver restarted. |
| Receive | **Passed on Windows.** With the window closed, one photo produced [one banner](specs/local-photo-transfer/evidence/windows-banner.png). The clipboard and Pictures folder stayed unchanged on arrival. |
| Copy | **Passed on Windows.** Clicking **Copy image** on the live banner left the same Paint document ready for **Ctrl+V**. The [pasted image](specs/local-photo-transfer/evidence/paint-banner-paste.png) came from a fresh virtual-camera capture. In the separate Notification Center test, Windows kept the shell in front and the test returned focus to Paint. |
| Save and recover | **Passed on Windows.** Two saves preserved the original bytes in two separately named files. A dismissed banner left the photo in [Recent photos](specs/local-photo-transfer/evidence/recent-photos.png). |
| Retry | **Open on iPhone 11.** Desktop Edge kept the shot through an outage and reload. When the reply was dropped after receipt, retrying left one item on the PC. |

The [acceptance report](specs/local-photo-transfer/acceptance.md) records the Windows build, JPEG and PNG coverage, and the limits of the desktop WebKit test. Two early PNG uploads returned HTTP 500. The cause is still unknown. On the packaged build, [16 matching PNG requests from two clients](specs/local-photo-transfer/evidence/concurrent-retry.json) returned receipts for one stored item.

### Checking the build for the archive

A separate [package check](specs/local-photo-transfer/evidence/archive-review.json) matched both the local ZIP and its executable to the published checksums in the [original test record](specs/local-photo-transfer/evidence/packaged-run.json). Every ZIP entry passed its CRC check.

The executable from that ZIP was launched on the same Windows PC with a fresh profile, an empty test Pictures folder and a loopback connection. A test client paired from the two QR codes, sent the [public PNG fixture](../tests/fixtures/README.md), restarted the receiver and resent the same photo with the same transfer ID. Both receipts matched. Windows kept one byte-identical original, left no partial transfer and made no change to the clipboard or test Pictures folder. This run covered a receiver restart on Windows. A clean Windows VM and a physical iPhone were outside this check.

### The original M1 phone checklist

Follow the [phone checklist](iPhone.md#physical-iphone-11-check) to pair the physical iPhone 11, restart the Windows receiver and send a fresh portrait shot without scanning again. Paste it into the same Paint document from the live banner. Then try a shot with the PC offline and a send interrupted in progress. After each retry, check that the phone kept the shot until confirmation, that Photos stayed unchanged and that Windows received it once. Add the iOS version, Windows build and result to the acceptance report.

The first commits archive the designs and working build as they stood when this journal opened. The Share menu and switching computers are planned for M2.

## 12 December 2026 · Oxblood & Opal

A real iPhone 11 took the photo. The PC showed an alert, and the JPEG appeared in Recent photos. That was the first report from the phone on M1. It also made the next design problem obvious. The system banner looked much like every other Windows alert.

### A photo lands on the desktop

The [design study](design/opal/Pastebound-Oxblood-Opal.md) kept the oxblood Viewfinder and borrowed Opal’s pearl surface for Windows. A small print settles onto an oxblood backing. The two buttons stay still so the pointer can aim at **Copy image** as soon as the photo appears. Click the print to see the stack in [Recent photos](m1.5/evidence/recent.png).

![M1.5 custom Windows popup with a coffee photo and the actions Copy image and Save to Pictures](m1.5/evidence/popup.png)

[Watch the Windows popup](m1.5/evidence/Popup-motion.mp4) · [See the reduced-motion version](m1.5/evidence/Popup-reduced.mp4) · [Compare the original motion study](design/opal/Pastebound-Oxblood-Opal.gif)

The clips show the actual Windows receiver with a virtual camera as the source. The fastest part of the interaction exposed a bug. An immediate **Ctrl+V** could leave Paint blank. The receiver now prepares both clipboard formats before opening the clipboard. Across the final two runs, Paint kept focus for all 229 samples. The clipboard changed 9 ms and 8 ms after the click. [Implementation notes](m1.5/journal.md) · [Verification report](m1.5/acceptance.md)

### One reload made a difference

We checked the [packages and test logs](m1.5/evidence/archive-check.json), then ran a [separate upgrade test](m1.5/evidence/normal-reload.json) with an isolated Windows profile, a virtual camera and desktop Edge. We took a photo in M1 and switched to the packaged M1.5 receiver with that photo still unsent. Opening the same address showed the cached M1 controls. One ordinary reload brought up M1.5 with the same photo and pairing. The test never requested a service worker update.

We then stopped the receiver, tried sending, and reloaded offline. The draft survived. After restart, a single retry produced one matching receipt. The draft cleared and the test Pictures folder stayed empty. Alerts were disabled for this run.

### Next on the iPhone 11

Check the [upgrade in regular Safari](windows-start.md) with the existing pairing. Try the popup over Paint with a portrait photo, save twice from Recent photos, then check an offline draft and a send interrupted in progress. The M1 phone result and the Edge upgrade test leave these M1.5 phone checks open. Physical lock and multi-display checks are also pending.

## 12 December 2026 · What happens if the phone has the last copy?

M1.5 could confirm a retry from a receipt even when the PC no longer had the original photo. The phone could then clear the last intact copy. The [M1.5.1 RC1 engineering candidate](https://github.com/nottbradd/Pastebound/blob/codex/m1.5.1-rc1/docs/engineering/report.md) checks the actual file before confirming a retry. The candidate stays on a separate branch while the desktop and iPhone 11 checks remain open.

### A photo with no backup

The engineering test put the original file back before the final retry. In a second test, we withheld that backup. A virtual camera in desktop Edge sent a photo to the isolated RC1 receiver. We dropped the reply after the receiver stored it, then changed one byte in the test file. The first retry, a retry after reload, and one after restarting the receiver all returned HTTP 409. The draft on the sender still matched the original hash.

That protects the photo, but leaves a person without a backup choosing between **Retake** and **Retry send**. Neither recovers the original. The next step is a way to save the intact draft directly from the phone. [Recovery observations](reviews/rc1/no-backup.json)

### What 1,000 photos tell us

The [package and test review](reviews/rc1/review.json) matched all five candidate archive entries, 21 source hashes and seven rollback hashes. The recorded tests show 53 passing candidate and migration cases. The older version failed nine of the 25 comparable checks. The timed portion of RC1’s 1,000-transfer burst lasted 52 seconds, followed by about four seconds of rest. A longer test should measure what happens to memory and first-send latency across repeated idle periods.

We also timed [five metadata scans at each of two sizes](reviews/rc1/receipt-scan.json). At 5,000 synthetic receipts, the first scan immediately after creating the files took 27.7 seconds. The four repeats took 0.85 to 0.98 seconds. The cause of that first delay is still open. Recent photos calls this scan on the UI thread, making it worth testing how quickly someone can see, select and copy a photo while history loads.

These follow-up tests ran the receiver core on loopback. The packaged desktop window, physical iPhone and real notification focus still need a separate trial.

## 13 December 2026 · A first transfer on RC2

An iPhone 11 reopened the existing Safari sender without a new pairing. A portrait JPEG arrived on Windows once. The original on disk matched the receipt’s byte count and SHA-256. The live photo and connection information stay off GitHub. Orientation across capture and paste still needs a controlled check.

RC2 adds an escape route for a stranded draft. The sender can offer the exact original for download or sharing. If a matching original on the PC is missing or damaged, an explicit repair can restore the bytes while preserving the damaged file. Recent photos can start showing entries before the full history finishes loading.

The lab recorded 53 existing and 51 targeted checks passing. RC1 completed a four-hour receiver run. RC2 completed 222 minutes in a separate run. Each verified 81 originals and receipts. These were isolated receiver tests. The live transfer above was a separate phone check.

[Windows x64 download](https://raw.githubusercontent.com/nottbradd/Pastebound/de7576dd770575521254012ce072c063751ee733/Pastebound-M1.5.1-rc2-win-x64.zip) · [RC2 source](https://github.com/nottbradd/Pastebound/tree/codex/m1.5.1-rc2) · [Test summary](rc2/checks.json) · [Recovery guide](rc2/start.md)
