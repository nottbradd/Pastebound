# Pastebound M1 for Windows x64

1. Extract all files to a folder you intend to keep. Launch **Pastebound.exe**. This is a self-contained, unsigned build.
2. Put the iPhone and PC on the same trusted home network. On Windows choose **Pair iPhone**. Follow [the iPhone setup](iPhone.md) to verify the PC’s certificate and scan its one-use pairing code.
3. Close the receiver window. It will stay in the tray. Take a photo on the phone and tap **Send photo**. On the Windows notification, click **Copy image** and press **Ctrl+V** in your app, or click **Save to Pictures**.
4. Click the tray icon for **Recent photos** if you miss a banner. Saved originals go into **Pictures → Pastebound**. Names already in use get a numbered suffix. Right-click the tray icon and choose **Quit Pastebound** to stop the receiver.

The iPhone sender runs in regular Safari. Its Home Screen Shortcut takes two actions to set up. A [native camera Shortcut recipe](native-shortcuts.md) is also included.

Keep both devices on the same LAN and the PC awake. If Windows asks about the firewall, allow Pastebound on your trusted private network. The receiver uses TCP 47831 for HTTPS and 47832 for public-certificate setup. Leave port forwarding off. Pastebound never changes firewall rules.

If the QR code shows a VPN or other incorrect address, quit and launch `Pastebound.exe --address <the PC’s private IPv4 address>`. A DHCP reservation keeps that address stable. If Safari shows a certificate warning, repeat the fingerprint check in the iPhone guide before continuing. To remove the app, quit it, delete the extracted folder and remove the Pastebound certificate profile from the phone. Removing `%LOCALAPPDATA%\Pastebound` also deletes received recovery copies, device pairings and the receiver identity.
