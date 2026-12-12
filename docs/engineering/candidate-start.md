# Pastebound M1.5.1 RC1 for Windows x64

This unsigned, self-contained engineering candidate is for validation. The internal application version is 0.1.6-rc.1. The visual design, pairing format and receiver ports are unchanged.

## Try the candidate

1. Keep the existing M1 and M1.5 folders and archives. Extract this ZIP to its own new folder. Finish any transfer before changing versions.
2. In the tray choose **Quit Pastebound**. Never run two versions on one profile. Start the new **Pastebound.exe** under the same Windows user, on the same trusted private network and address. Use the same options if you previously chose a profile or address.
3. Open the paired Safari address. Leave website data and certificates intact. Reload again once the sender updates. A new PC or changed address requires fingerprint verification. For a first pairing, use **Pair iPhone** and follow the included iPhone.md. The optional Shortcuts recipe is in native-shortcuts.md.
4. Take a photo, select **Send photo**, then choose **Copy image** and press **Ctrl+V** in your document after **Copied**. **Save to Pictures** preserves the received file and its metadata. Open **Recent photos** from the tray to recover a missed alert. Check the tray’s **Notifications** submenu for native, custom and quiet options.

## If something goes wrong

Keep a failed shot open. Correct connectivity, free space or folder access, then retry that shot. If Windows reports a damaged original or receipt, preserve both copies. Restore the matching PC file from a known backup before retrying. Do not clear Safari, delete a receipt or re-pair to work around a storage error. If pairing data is unreadable, check access or restore the matching devices.json from backup with the app closed.

## Roll back

Finish pending sends first. Quit RC1 in the tray and launch the previous M1.5 executable from its own directory at the original IP address. Reopen the same Safari URL and reload after the sender updates. M1 is also available if needed. The older releases ignore writer.lock and alternate-address identity files. Keep the original profile. Prior versions can replace the primary identity if started at a different address, and lack the new checks for damaged receipts and originals. Reverting the executable does not undo files saved or photos received.
