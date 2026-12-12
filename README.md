# Pastebound

Take a photo on your iPhone, click **Copy image** on Windows, and press **Ctrl+V** in the app you were using. **Save to Pictures** keeps the received file instead. Simply receiving a photo does neither.

**M1.5.1 RC1 is a test candidate.** This branch preserves the source under review. The packaged Windows and iPhone 11 checks are open. The existing Windows build on the main branch is unchanged.

[Journal](docs/journey.md) · [Engineering report](docs/engineering/report.md) · [Tests](docs/engineering/tests.md) · [Measurements](docs/engineering/evidence/measurements.md) · [RC1 trial and rollback](docs/engineering/candidate-start.md)

The source, design studies, scripts and selected results are here. Windows binaries, private sender captures and the comparison archive remain local. The headless comparison command requires the original M1.5 source ZIP listed in the package manifest. The standard candidate test runs independently.

## M1.5 reference

The following sections describe the preceding release.

**M1.5 · Oxblood & Opal** brings the Viewfinder and a custom Windows popup to the paired Safari workflow. The Windows build passed its desktop checks. The iPhone 11 has sent a photo on M1. The [M1.5 phone checks](docs/m1.5/acceptance.md#remaining-device-checks) are still open.

[Development journal](docs/journey.md) · [Popup recording](docs/m1.5/evidence/Popup-motion.mp4) · [Windows upgrade guide](docs/windows-start.md) · [Build and verify](#build-and-verify)

This private archive contains the source, design studies and selected test evidence. Keep the Windows packages and personal photos on the local machine.

## Start the receiver

1. Extract `Pastebound-M1.5-win-x64.zip` in a separate folder. If upgrading, [quit M1 from the tray](docs/windows-start.md) before launching **Pastebound.exe** and reuse your paired Safari address. The build is unsigned and self-contained for Windows x64. New pairings follow the steps below.
2. Connect both devices to the same trusted home LAN. The PC can use Ethernet. In the receiver, select **Pair iPhone**. Allow Pastebound through Windows Firewall on your trusted private network if Windows asks. Pastebound makes no firewall or network-profile changes.
3. Follow [the iPhone setup](docs/iPhone.md). In the ZIP, open **iPhone.md**. The first tab establishes trust in this particular PC. The second pairs the phone. Once paired, both survive a receiver restart at the same address.
4. Close the window and leave the receiver running. On the phone, take a photo and choose **Send photo**. Click either action on the Windows notification. Click the tray icon, or right-click it and choose **Recent photos**, to recover a missed photo. Use **Quit Pastebound** to stop listening.

Saved files go into **Pictures → Pastebound** in your Windows account. A second save of the same name gets a suffix such as ` (2)`. The Windows status line shows the full saved path. Use Recent photos for missed or silenced arrivals. The tray’s Notifications menu switches between the custom popup, Windows notification and Recent photos only. It also controls thumbnail privacy and motion.

## What runs on the phone

The receiver serves the Viewfinder to Safari over local HTTPS. There is also a two-action Shortcuts launcher. The phone requests the rear camera, keeps a captured JPEG in local browser storage until it gets a matching receipt, and never writes to Photos. Retake offers Undo until you capture the replacement. Keep the Safari data for this address and return to the same browser if a transfer is interrupted. A signed native app, iOS Share extension and computer switching are outside this build.

## Local data and network

- The default receiver binds one private IPv4 address on port **47831**. Port **47832** serves only the public certificate while a five-minute setup code is open. It cannot receive photos. Do not forward either port on your router.
- The receiver generates a root and TLS leaf for this PC. It discards the root signing key and protects the leaf with Windows DPAPI under your account. Nothing installs into the PC or phone trust store automatically. Pairing invitations are single-use. Windows stores token hashes, and Safari uses a Secure, HttpOnly, SameSite cookie.
- Photos arrive in a staging directory. Windows verifies the full SHA-256, decodes the image and commits the original, oriented thumbnail and receipt together. Repeating a transfer ID with identical bytes returns that receipt. Different bytes with that ID are refused.
- The receiver accepts JPEG and PNG up to 24 MiB and 32 megapixels. Clipboard pixels respect EXIF orientation. Saving copies the original file bytes. The web camera captures a JPEG at the resolution Safari supplies. HEIC, Live Photos and Share-menu input are outside M1.
- Received originals and thumbnails stay in `%LOCALAPPDATA%\Pastebound\received` for Recent photos. Quit the receiver before manually clearing them. Clearing received files removes recovery copies from this PC. Files explicitly saved to Pictures are independent. Clearing the whole profile also removes pairings and TLS identity.
- If your address changes, or the 350-day leaf is renewed, check the new fingerprint and repeat setup. A DHCP reservation for the PC avoids address changes. Remove the old Pastebound profile from the phone when replacing trust or uninstalling.

## Troubleshooting

If scanning cannot connect, wake the PC, use the home Wi-Fi rather than cellular or a guest network, and check the address on the pairing screen. An isolated guest network, client isolation or a VPN adapter can prevent direct access. Use `Pastebound.exe --address 192.168.1.10` with the PC’s actual private LAN address if Windows picked another interface. For a firewall rule, restrict both local TCP ports to Pastebound, the private profile and the local subnet. Only mark a network private if you trust it.

If Safari reports a certificate error, stop and complete the fingerprint and trust steps in the iPhone guide. If the camera is blocked, allow Camera for this website in Safari and choose **Try camera again**. If sending fails, keep the shot and choose **Retry send** after reconnecting. Dismissing a Windows notification leaves the received item in Recent photos.

## Build and verify

See the [Oxblood & Opal handoff](docs/design/opal/Pastebound-Oxblood-Opal.md), [M1.5 verification and recording](docs/m1.5/acceptance.md) and [journal entry](docs/m1.5/journal.md). The M1 results below describe the original rollback build.

With a .NET 10 SDK on Windows, run `./scripts/build.ps1` in PowerShell. For a side-by-side test instance use `--profile <directory> --pictures <directory> --address 127.0.0.1 --port <port>`.

The [spec](docs/specs/local-photo-transfer/spec.md), [plan](docs/specs/local-photo-transfer/plan.md) and [acceptance report](docs/specs/local-photo-transfer/acceptance.md) are in the repository. The [desktop test](tests/run_m1.py) uses a disposable profile and Pictures directory, scans the rendered QR codes, drives Edge with a virtual camera and exercises the Windows shell and Paint. Install `tests/requirements.txt` with Python 3.12 and run `python tests/run_m1.py` on an interactive Windows desktop with Microsoft Edge and Paint installed. The test uses the clipboard temporarily, restores its previous contents and closes its test app windows.
