# Pastebound M1.5 verification

12 December 2026 · Windows 11 x64 · [Oxblood & Opal](../design/opal/Pastebound-Oxblood-Opal.md)

[Windows popup excerpt](evidence/Popup-motion.mp4) · [Windows reduced-motion excerpt](evidence/Popup-reduced.mp4) · [Popup](evidence/popup.png) · [Copied](evidence/copied.png) · [Recent photos](evidence/recent.png)

These clips show the Windows side of each implementation recording from 1.8 to 8.0 seconds, in real time. Both show the actual receiver on a blank test desktop. The original 10.45-second full-motion recording also shows Edge at 414 × 896 and a virtual camera using Rachel Michetti’s CC0 coffee photo. The full recordings and sender screenshots contain a computer name or a local folder path and remain in the local media archive. The [handoff GIF](../design/opal/Pastebound-Oxblood-Opal.gif) is a design reference.

The Windows client-area animation setting was off. The full-motion recording temporarily enabled it for the session. The second recording shows the original Windows preference. In both recordings the browser has motion enabled. The separate reduced-motion browser test exercised the same send flow with travel and flashes disabled.

## Package and rollback

| File | SHA-256 |
| --- | --- |
| Pastebound-M1.5-win-x64.zip | `4c55b489be46206b70669aa098b3a1e3cae4438b652a962eed3c255eeb3c741b` |
| Pastebound.exe from M1.5 | `8e069a943ea5e759b269acfeb491cfab2b84214717eea56a6acd47e71eac41ac` |
| Pastebound-M1-win-x64.zip | `686430a4b8cec15ff2475f5aa5333db0531577d7e8e078563d5ea4a36233a646` |

The unsigned, self-contained candidate and the unchanged M1 rollback are separate in `dist`. The [archive check](evidence/package.json) verifies the file list, CRCs, both M1 executable copies and the extracted candidate’s hash. The extracted executable paired, restarted, received and saved a PNG. The live M1 receiver stayed running. All test receivers used separate loopback ports, profile folders and Pictures folders. [Upgrade and rollback instructions](../windows-start.md)

## Acceptance checks

| Check | Result | Evidence |
| --- | --- | --- |
| Pair and restart | Passed | [Disposable M1 → M1.5 → M1 → M1.5](evidence/upgrade.json) kept the TLS key, paired cookie, original photo and pending draft. A fresh unpaired request got HTTP 401. |
| Receive once | Passed | With the main window closed, one camera shot produced one [custom popup](evidence/popup.png), zero native records, no clipboard change and no Pictures file. [Paint log](evidence/paint.json) |
| Copy and immediate Ctrl+V | Passed | Paint stayed foreground throughout arrival, click, paste and dismissal. [With motion](evidence/paint.json), all 115 samples identified window 1837620. [Without motion](evidence/paint-reduced.json), all 114 identified window 1772008. The test sent Ctrl+V as soon as the prepared bitmap became available, 9 ms and 8 ms after the click respectively. No refocus calls. Ctrl+S saved the [512 × 576 document](evidence/paint-document.png) with less than 0.5 mean absolute error per RGB channel. |
| Orientation and recovery from errors | Passed | A 440 × 320 JPEG with EXIF orientation 6 copied as 320 × 440. The saved JPEG matched the original bytes. Holding the clipboard busy and blocking the Pictures directory both exposed retry guidance. [Clipboard and rotation](evidence/upright.json) · [Save error](evidence/save-retry.png) |
| Save twice | Passed | [Both PNG files](evidence/dismissal.json) matched the input SHA-256. The receiver showed the full actual paths for Cove.png and Cove (2).png. |
| Hover, close, expiry and rapid arrivals | Passed | The first target stayed fixed through more than eight seconds of hover. Leaving after success released the queue. Closing and the eight-second timeout left the originals available. Replaying an ID produced no new alert. [Dismissal log](evidence/dismissal.json) |
| Tray and keyboard recovery | Passed | The actual tray icon opened the latest item. Clicking a print opened its specific receipt. Tab, arrow keys, Ctrl+S and Escape worked. A later arrival left the selected image and actions in place. [Navigation log](evidence/recovery.json) |
| Configurable native fallback | Passed | The [tray selection](evidence/native.json) survived restart. One Windows notification appeared with a thumbnail and both actions, with no custom popup. Switching back and replaying the receipt produced no further alert. |
| Quiet states | Passed | [Windows Do Not Disturb](evidence/dnd.json), [full-screen and Recent-only modes](evidence/privacy.json) suppressed banners. The next permitted arrival appeared. The test restored the original Do Not Disturb state. |
| Session-event handling | Passed | A simulated lock event sent only to the QA receiver hid the existing popup. An upload during the simulated lock remained available without a replay on unlock. [Session test](evidence/privacy.json) |
| Thumb privacy and text enlargement | Passed | [Hidden thumbnail](evidence/private-200.png) and [explicit Recent view](evidence/recent-200.png) at 200% app text scale. Automation exposed the full filename and focused Copy. The window ends at the [work-area edge](evidence/accessibility.json), with its face 16 px above the taskbar at 96 DPI. |
| Viewfinder and accessibility | Passed | [Edge](evidence/layout.json) exercised a virtual camera, simulated stream loss, reacquisition, keyboard retake and undo, 320–1440 px layouts and reduced motion. [Desktop WebKit](evidence/webkit-run.json) exercised denied camera access, restored a seeded draft and sent by keyboard. The 375 px, 200% text and 1440 px screenshots are in the local media archive. |
| Reduced motion | Passed | With Windows client-area animation off, arrival and confirmation were immediate. The full-motion test temporarily enabled the session setting and restored it. Edge recorded zero animation calls for reduced-motion send. |
| Text and control contrast | Passed | [Color-pair checks](evidence/contrast.json) measured the secondary label at 5.98 to 1 on blush and the Save outline at 3.63 to 1. The keyboard focus color on blush measured 9.27 to 1. |
| Offline and interrupted transfer | Passed | [Offline reload and dropped reply](evidence/upgrade.json) retained the same draft ID. [Killing the receiver after 4,096 bytes](evidence/interruption.json) left no partial item after restart. Two retries produced one receipt. A conflicting ID returned 409. |
| PNG contention and validation | Passed | [Sixteen requests from two clients](evidence/retry.json) produced one item. A bad digest returned 422. With a [directory held for 240 ms](evidence/rename.json), there was no early receipt. Releasing the handle allowed a single successful commit. |
| iPhone 11 running M1.5 | Not tested | The owner confirmed capture, transfer and notification on M1. This pass used a virtual camera and desktop browsers. |
| Physical lock screen, scaled display and second monitor | Not tested | One 1920 × 1080 monitor at 96 DPI was available. The tests used simulated session events and app-level text enlargement. |
| Other Windows environments | Not tested | No screen-reader listening test, OS high-contrast switch, real Focus session, per-app system banner toggle or forced custom-window creation failure was run. The native fallback was selected explicitly. |

## Findings during development

An early Paint run exposed a timing race during clipboard publication. The receiver now prepares PNG and bitmap buffers before opening the clipboard and gives both to Windows in one operation. The [four repeat runs](evidence/paint-runs.json) preceded the directory contention fix. The individual Paint logs above cover the packaged build.

One PNG request returned HTTP 500 when Windows denied the staging-directory rename. Holding a test directory open reproduced a 500 on the earlier candidate. The receiver now retries transient rename errors for up to 1.02 seconds, rechecking the transfer ID under the commit lock after each wait. The test then returned HTTP 200. The source of the original denial and the two [earlier M1 PNG errors](../specs/local-photo-transfer/acceptance.md) remains unverified.

## Remaining device checks

1. Quit M1 from the tray, start M1.5 with the same Windows account and open the existing Safari address on the iPhone 11. Confirm the new shutter and real PC name appear without another QR scan. Check that an old photo still opens in Recent photos.
2. With Paint active, send an upright shot. Check for one popup. Copy and immediately press Ctrl+V. Save twice and check the numbered second file. Repeat with iOS Reduce Motion enabled.
3. Capture while offline, reopen the page, reconnect and retry. Interrupt a send, then retry the same shot. Confirm one received item, no premature success and no second alert.
4. Check a real lock and unlock, a scaled monitor and a second display when available. Confirm suppressed photos stay private, the popup clears the taskbar and the action labels fit.

## Reproduction

Build with `scripts/build.ps1`. Install `tests/requirements.txt` and the Playwright WebKit browser in a Windows Python 3.12 environment. Use an interactive desktop with Edge and Paint. Run the scripts serially. They drive the real pointer and keyboard. The Do Not Disturb test temporarily enables that setting and restores it in a finally block. The Paint test temporarily uses the clipboard.

- `tests/opal_package.py` checks both archives and runs the extracted candidate.
- `tests/opal_camera.py` exercises layout, camera recovery and the M1 upgrade sequence.
- `tests/opal_paste.py` checks foreground handles and the document saved by Paint.
- `tests/opal_desktop.py` checks Windows actions, recovery, notification preferences, simulated session changes, retries and interrupted uploads.
- `tests/opal_commit.py` holds only the disposable receiver’s staging directory open.
- `tests/opal_contrast.py` checks contrast for the declared colors in both interfaces.
- `tests/opal_record.py` records the current Windows motion setting. Set `PASTEBOUND_COFFEE` to the CC0 coffee input to reproduce the handoff subject. Otherwise it uses the repository’s astronaut fixture.
- To exercise desktop WebKit against the candidate, run `python -c "import opal_support,runpy;runpy.run_path('webkit_smoke.py')"` from the tests directory.
