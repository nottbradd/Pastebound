# Pastebound v0.1 local photo transfer


## Outcome

I’m halfway through a message on my Windows PC and want to show someone what I’m looking at. I take a photo on my iPhone 11, tap **Send photo**, click **Copy image** in the Windows notification, and press **Ctrl+V** where I was already typing. If I want the file instead, I click **Save to Pictures**. Either button is the confirmation.

**Milestone 1** is one real photo going from one paired iPhone to one Windows PC, with both Copy and Save working. Build this first.

**Milestone 2** finishes the approved iPhone Viewfinder, adds sending existing photos and screenshots from the iOS Share menu, and lets me switch between my remembered laptop and desktop. Batch transfers, Back Tap, and copying text from a photo can wait.

## Constraints

- **Keep transfers local.** Pair each computer once using a QR code. Use an encrypted connection and accept transfers only from paired devices. No account or cloud relay. The PC can be on Ethernet while the phone is on Wi-Fi.
- **Use the approved design.** Pastebound uses oxblood `#681F2C` for its identity. Keep the shutter white. After capture, it becomes **Send photo** in the same position, with **Retake** on the left and the named computer on the right. Follow `AGENTS.md` and use the [editable logo](../../design/pastebound-oxblood.svg), [motion reference](../../design/pastebound-transfer.gif), and [notification still](../../design/pastebound-transfer-still.png).
- **Show what actually happened.** Give immediate feedback when Send is tapped. The thumbnail moves toward the selected computer in about 220 ms. Show **Received by Desktop** only after that computer has the complete, usable image. Reduced motion skips the travel and keeps the confirmation.
- **Keep quick shots temporary.** An in-app capture shouldn’t clutter Photos. Keep an unsent shot available for retry, and leave existing library photos untouched.
- **Leave implementation choices to Developer.** Use the native iPhone sender for Milestone 1 if practical. If iOS build or signing access is missing, an iPhone Shortcut can prove the transfer while the custom Viewfinder remains outstanding. A simulator or sample upload alone doesn’t prove the real-device flow.

## Done when

| Check | Acceptance condition |
|---|---|
| **M1 · Pair** | The iPhone pairs with an awake Windows receiver and reconnects after the receiver restarts without another QR scan. An unpaired sender is rejected. |
| **M1 · Receive** | With the receiver running in the system tray and its window closed, sending one photo produces one Windows notification with a thumbnail, **Copy image**, and **Save to Pictures**. Arrival alone leaves the clipboard and Pictures folder unchanged. |
| **M1 · Copy** | Clicking **Copy image** puts the actual, correctly oriented image on the clipboard. **Ctrl+V** pastes it into an image-capable app without the receiver taking focus. |
| **M1 · Save and recover** | **Save to Pictures** writes the received file unchanged, reports where it went, and doesn’t overwrite an existing file. After dismissing or missing the popup, I can still copy or save the photo from **Recent photos** in the tray. |
| **M1 · Retry** | If the PC is unavailable or the transfer is interrupted, the phone keeps the shot, gives me a useful retry action, and never claims success early. Retrying produces one received item. |
| **M2 · Finish the iPhone experience** | On iPhone 11, I can capture, retake, send, share an existing photo or screenshot, and switch paired computers. The destination is visible before sending. Controls have accessible names, and the flow works with reduced motion. |

## Evidence to return

For **Milestone 1**, provide a runnable Windows receiver, the iPhone sender or Shortcut used, and short pairing and launch instructions. Report each M1 check as **Passed**, **Failed**, or **Not tested**. Include the device and OS versions tested, the image formats verified, and a screenshot or recording of a fresh photo pasted into a Windows app. Use the GIF above as a design reference only.

If physical iPhone testing is unavailable, finish the independently testable work and identify the exact device check that remains.
