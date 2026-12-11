# Native camera Shortcut

The [two-action Safari launcher](iPhone.md) is the shortest setup. These optional Shortcuts use Apple’s **Take Photo** action and the same receiver API directly. You can assemble them on the iPhone without installing an unsigned file or using a Mac. The receiver protocol was exercised on Windows. These Apple actions still need a run on an actual iPhone.

Create **On My iPhone → Pastebound** in Files. In every file action below, select that same local folder. It stores a private pairing credential and one unsent picture. Keep it out of iCloud Drive and do not share its contents. Complete the certificate step in the pairing window first.

## Pair Pastebound

1. Add **Scan QR/Barcode**. Scan the second code in the receiver. **Get Text from Input** gives the full address, including its fragment.
2. Use **Match Text** on that text with `^https://[0-9.]+:[0-9]+` and name the first match `Origin`. Match `(?<=#pair=)[0-9a-f]{64}` on the same original text and name the first match `Invite`.
3. Use **Get Contents of URL** with the URL `[Origin]/api/pair`, method **POST**, and JSON body. Add text fields `invite` = `Invite` and `name` = your phone’s name. Add headers `X-Pastebound` = `1` and `X-Pastebound-Client` = `shortcut`.
4. Use **Get Dictionary Value** for `token` and `receiver` in the response. If either is missing, **Show Alert** with the response’s `error` and **Stop This Shortcut**. The one-use code expires after five minutes.
5. Make a **Dictionary** with `origin`, `token` and `receiver` from the preceding steps. **Get Text from Input** for the dictionary, then **Set Name** to `pair.json` and **Save File** in the selected local folder with **Ask Where to Save** off. This stored credential is for this PC only.

## Send photo

1. **Get File from Folder** for `pair.json` and **Get Dictionary from Input**. Read `origin`, `token` and `receiver` as named variables.
2. **Get File from Folder** for `pending.jpg` with **Error If Not Found** off. **If** it has no value, **Take Photo** with the back camera and preview enabled. **Convert Image** to JPEG once, **Set Name** to `pending.jpg`, then **Save File** to the selected local folder. Leave out the Save to Photo Album action. End the If.
3. **Get File from Folder** for `pending.jpg` again. Name this file variable `Shot`. Use **Choose from Menu** with **Send photo to [receiver]** and **Keep for later**. The latter stops the Shortcut and leaves the file in place. After an interrupted send, running this Shortcut again opens the same pending shot.
4. In the send branch, **Generate Hash** of the file `Shot` using **SHA256**. Use **Change Case → lowercase** and name it `Digest`. Use **Replace Text** with regular expressions on `Digest`, replacing `^(.{8})(.{4})(.{4})(.{4})(.{12}).*$` with `$1-$2-$3-$4-$5`. Name the result `TransferID`. These file-derived IDs make retries of identical bytes refer to the same receipt.
5. **Get Contents of URL** at `[origin]/api/photos/[TransferID]` with method **POST** and request body **File** = `Shot`. Set the headers below. Send the exact file you hashed.

   | Header | Value |
   |---|---|
   | Authorization | `Bearer [token]` |
   | X-Pastebound | `1` |
   | X-Photo-SHA256 | `Digest` |
   | X-Photo-Name | `Photo-[TransferID].jpg` |
   | Content-Type | `image/jpeg` |

6. From the JSON response, check `status` equals `received`, `id` equals `TransferID`, `sha256` equals `Digest` and `receiver` matches the saved receiver. Use nested **If** actions or stop on the first mismatch. On mismatch, show **Shot kept. Run Send photo to retry.** If iOS itself stops at a network error, the pending file still exists because no action has deleted it.
7. Only after those checks, **Delete Files** on `Shot` and **Show Result** with **Received by [receiver]**. This deletes the temporary file created by this Shortcut. It cannot affect an existing library photo.

Apple’s [Shortcuts API guide](https://support.apple.com/en-au/guide/shortcuts/apd58d46713f/ios) describes assigning request bodies in Get Contents of URL. For a custom viewfinder, reduced-motion feedback and Undo retake, use the camera sender included in the receiver.
