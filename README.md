# Pastebound

Take a photo with your iPhone and send it over your local network. On Windows, click **Copy image** and press **Ctrl+V** in the app you were using, or choose **Save to Pictures**. Receiving a photo leaves your clipboard and Pictures folder alone.

**[Download Pastebound for Windows x64 · RC2](https://raw.githubusercontent.com/nottbradd/Pastebound/de7576dd770575521254012ce072c063751ee733/Pastebound-M1.5.1-rc2-win-x64.zip)** · [Checksums](https://github.com/nottbradd/Pastebound/blob/de7576dd770575521254012ce072c063751ee733/SHA256SUMS.txt) · [iPhone setup](docs/iPhone.md)

M1.5.1 RC2 is an unsigned, self-contained Windows test build. The ZIP is about 84.5 MiB. The iPhone sender runs in regular Safari. GitHub’s green **Code** menu downloads the source. Use the link above for the executable.

![Pastebound notification with a camera sample and two actions](docs/m1.5/evidence/popup.png)

## Set up a laptop or desktop

1. Download the Windows ZIP on the computer that should receive photos. Select **Extract All**, keep the extracted folder and open **Pastebound.exe**. Quit older copies from the tray before switching.
2. Connect the iPhone and computer to the same trusted network. Choose **Pair iPhone** on that computer. Follow [the pairing guide](docs/iPhone.md) for both QR codes. Before trusting the single Pastebound certificate, compare every group of its SHA-256 fingerprint with the one shown on the computer. Stop if anything differs.
3. Open the sender in regular Safari. Confirm the intended computer is shown, take a photo and tap **Send photo**. Wait for the receipt. Try **Copy image** on the Windows popup and paste into your document.
4. Bookmark the plain paired address in Safari, without a pairing code. Pair each additional computer separately and label its bookmark. Choose the bookmark for the computer you want to use.

The receiver stays in the Windows tray after the window closes. **Recent photos** brings back dismissed arrivals. Use the arrow keys to browse, **Ctrl+C** to copy, **Ctrl+S** to save and **Esc** to close. Use **Quit Pastebound** to stop receiving.

## If a transfer stalls

Keep the draft and the original Safari address. Check that the receiver is running, then choose **Retry send**. RC2 offers **Download photo** and, on supported devices, **Share photo** for an unsent original. **Repair PC copy** can restore a matching damaged transfer. [Read the RC2 recovery and rollback guide](docs/rc2/start.md) before switching builds with a pending shot.

## Where photos go

The receiver stores originals, thumbnails and receipts on that PC in `%LOCALAPPDATA%\Pastebound\received`. Saving to Pictures creates a separate copy in **Pictures → Pastebound**. Files can retain metadata. See your Windows backup settings for any synced folders. The public repository contains source, build downloads and selected design and test material. Using Pastebound sends photos directly to the paired computer.

## For developers

[RC2 source](https://github.com/nottbradd/Pastebound/tree/codex/m1.5.1-rc2) · [Development journal](docs/journey.md) · [Oxblood & Opal studies](docs/design/opal/Pastebound-Oxblood-Opal.md) · [Windows popup recording](docs/m1.5/evidence/Popup-motion.mp4)

The RC2 source is on `codex/m1.5.1-rc2`. The default branch retains the earlier M1.5 source for the development history. To build the candidate, check out the RC2 branch and run `./scripts/build.ps1` in PowerShell on Windows with a .NET 10 SDK. The developer build creates the Windows package under `dist`. The [third-party notices](THIRD-PARTY-NOTICES.txt) are included in the download.
