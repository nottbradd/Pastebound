# Pastebound M1.5.1 RC2 for Windows x64

This is an unsigned, self-contained test candidate, version 0.1.6-rc.2. Keep your working executable and ZIP. Do not run two versions against the same profile.

## Trial and rollback

Use a dedicated test PC or disposable Windows profile first. Extract the ZIP into a separate directory. For a new test pairing, use **Pair iPhone** on a trusted private network and follow iPhone.md. The receiver and phone use the same LAN, with HTTPS on port 47831 and temporary public certificate download on 47832 by default. No port forwarding is required.

For an upgrade, finish pending transfers, quit the previous version from the tray and open the new executable under the same Windows user, profile and IP address. Reopen the same paired Safari URL. Reload after the sender finishes updating. Keep website data, the profile and the existing certificate.

**Use RC1 for rollback.** First complete any repair or download and verify your pending shot. Quit RC2, open your original RC1 executable in its own folder and reload the paired URL after the sender updates. RC1 keeps damaged transfers pending but lacks repair and export. Avoid downgrading a pending transfer to M1.5 or earlier. M1.5 can acknowledge a damaged file and clear the only good copy on the phone.

## Recover an unsent shot

If sending fails, keep the page and its data. **Download photo** requests a local copy of the exact draft. If the browser supports sharing a file, **Share photo** opens a choice of destinations. Check the chosen destination yourself. Neither action confirms transfer to the PC or clears the stored shot.

If Windows identifies a missing or damaged original, **Retry send** only checks the existing copy. **Repair PC copy** explicitly sends the same bytes again. The receiver accepts this only against the matching paired receipt. It preserves any damaged original in that receipt’s folder as a separately named file beginning with “preserved-”. It checks the new bytes after publishing. Repeating that repair does not create another Recent entry or alert.

Keep the original pairing and Safari address throughout recovery. Scanning a fresh pairing code creates a new sender identity. The same photo sent under that identity can create a second record and alert.

If repair is refused, keep the phone draft and download it. Check folder access and free disk space on the PC. A conflicting or unreadable receipt requires manual review. Avoid deleting the receipt, re-pairing, clearing Safari data or choosing Retake while that draft is the only copy.

## Recent photos

Click the notification print or use the tray to open Recent photos. A large library can finish loading while you browse. The selected photo stays the target for Copy and Save when another image arrives. Use the arrow keys, **Ctrl+C** for Copy image, **Ctrl+S** for Save to Pictures and **Esc** to close. In your document press **Ctrl+V** after copying. Notification preferences remain in the tray menu.

Received files are local to your Windows profile. Save to Pictures and explicit exports can retain metadata. Check the destination’s backup settings if you need a local-only workflow.
