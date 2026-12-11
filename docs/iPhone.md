# Pair an iPhone with Pastebound

Keep the receiver open on a trusted local network. Use regular Safari on the phone. The computer name on the pairing screen should be the computer you intend to use.

1. In **Pair iPhone → 1. Trust this PC**, scan the first code with the iPhone Camera. Allow the certificate download. In Settings, open **Profile Downloaded** (or **General → VPN & Device Management**). Inspect the certificate details. Its SHA-256 fingerprint must match all eight groups shown on the PC. Install only the single matching Pastebound certificate. If the fingerprint or payload differs, cancel.
2. Under **Settings → General → About → Certificate Trust Settings**, enable trust for that Pastebound root. [Apple’s certificate trust instructions](https://support.apple.com/en-au/102390) explain this separate step. The receiver does not need a trusted root from any other PC.
3. On Windows choose **2. Pair iPhone**. Scan its code with Camera and open the HTTPS page in Safari. Name the phone and tap **Pair with [computer name]**. Allow local network or camera access if asked. Choose **Refresh codes** if five minutes have passed. The code is consumed when pairing succeeds.
4. Tap the white shutter, check the photo and destination, then tap **Send photo**. The check mark appears only after the PC acknowledges that photo’s ID, size and digest. A failed send leaves the shot available for retry, including after reopening the sender. The address shown in Safari after pairing contains no invitation.

## Make a Home Screen Shortcut

In Apple Shortcuts, create **Pastebound**. Add **URL** with the paired address from Safari, including `https://` and the port. Use the plain address ending in `/`. Add **Open URLs** with that URL as its input. Choose **Add to Home Screen**. This launcher opens the camera sender in your existing Safari session. No Mac, signing service or iCloud Shortcut link is required. If Safari is not your default browser, bookmark the paired page in Safari and launch that bookmark instead.

The sender does not touch the Photos library. Your unsent shot lives in this website’s device storage. Clearing Safari data or using a different browser or origin can remove access to it. Keep regular Safari and the same receiver address until the receipt arrives.

If you prefer Apple’s native **Take Photo** action, [the standalone Shortcuts recipe](native-shortcuts.md) covers pairing, local storage and acknowledged sends without Safari. Its physical-device check remains open.

## Physical iPhone 11 check

After pairing, quit and relaunch the Windows receiver. Close its window, leave Paint or your message in focus, and take a new, visibly upright photo with the phone. Send it, click **Copy image**, and press **Ctrl+V**. Save a screenshot of the paste, with permission from anyone in the photo. Then send a second shot, dismiss its banner and open **Recent photos** from the tray. Save twice to confirm that both names survive.

For retry, take a shot and quit the receiver before sending. Confirm that the phone keeps the shot and offers retry. Reopen the receiver, retry and check that only one new photo appears. Record the iOS version and the Windows build alongside the results.
