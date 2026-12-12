# Pastebound · Oxblood and Opal

Design handoff for Developer · 12 December 2026

Keep the approved oxblood Viewfinder on the iPhone. On Windows, carry Opal’s light surface, overlapping prints and generous spacing into a custom arrival popup and Recent photos. The print should feel as though it just landed on the desktop. Keep the actions still while the print moves.

[Play the 8.65-second motion study](Pastebound-Oxblood-Opal.gif) · [Arrival popup](Pastebound-Oxblood-Opal-Popup.png) · [Recent photos](Pastebound-Oxblood-Opal-Recent.png)

![Oxblood Viewfinder and compact Pastebound arrival popup](Pastebound-Oxblood-Opal-Popup.png)

The references simulate the interaction. The wallpaper, desktop crop, clock, device bezel and sample images are scenery. Use the actual Windows desktop and the user’s own photo. The existing M1 browser sender remains the phone surface for this pass. Preserve current pairing, camera, draft, retry, receipt and storage behavior. Leave any multi-PC selector and native iPhone work for M2.

## What changes on Windows

1. Show a Pastebound-owned popup just inside the lower-right work area after a **new, verified, durable receipt**. Never display an ordinary toast alongside the popup. Keep the native notification path selectable as a fallback. If showing a custom surface fails before it becomes visible, use the fallback once when appropriate. A retry of an existing receipt must never trigger another alert.
2. Show the Pastebound mark, relative time, close control, an oriented thumbnail, sender name and filename. Truncate long names in the middle and preserve the extension. Put **Copy image** first, filled in oxblood. Keep **Save to Pictures** fully visible beside it. The whole thumbnail opens that specific receipt in Recent photos.
3. Arrival, close, timeout, Copy and Save must leave the current document usable. Never paste automatically. Copy puts the full upright image onto the clipboard and changes the label to **Copied** with **Press Ctrl+V to paste**. Save preserves the original bytes and shows the actual saved path, including any collision suffix. Show success only when the action succeeds. On failure keep the photo and both actions available, describe what failed and offer a retry.
4. Proposed timing is eight seconds at rest. Pause dismissal on hover or keyboard interaction and while an action is pending. Give successful feedback about 1.6 seconds to read. Dismissal never deletes the photo. For rapid arrivals, keep the current photo attached to its actions while a pointer or keyboard is on them. Queue or group later receipts. Every item remains accessible from the tray.
5. Respect Windows notification preferences, quiet states, full-screen presentation, session lock and monitor work areas. Avoid showing personal photo previews when suppressed. If the custom path cannot reliably respect the user's settings, defer to native delivery or keep it in Recent photos. Provide a way to hide thumbnails. Avoid a second visible alert when switching modes.

![Expanded Windows Recent photos with a warm pearl surface and oxblood-backed prints](Pastebound-Oxblood-Opal-Recent.png)

## Recent photos

Use the same print, colors, buttons and filename in the expanded view. Opening from the thumbnail targets that image. Opening via the tray starts with the latest image. The side arrows move between actual received photos. Keep **Pair iPhone** accessible from the tray and in the empty state. Keep Quit, recovery and keyboard access intact. Close returns to the tray. Make the main window available by keyboard with logical focus order, labeled controls, visible focus and Escape. Avoid a global keyboard hook or stealing focus on arrival.

## Visual reference

| Element | Target |
| --- | --- |
| Viewfinder | Near-black oxblood `#120E11`, dark red `#421420` around the controls, illuminated rim `#FF9B92` and the existing white shutter. Keep the shot free of tint. Retake stays left and the real PC name stays right. |
| Windows surfaces | A warm pearl finish from `#FFFDFB` to blush `#F5E2E4`, a narrow edge highlight and a softly tinted shadow. Use `#321621` for text, `#724A54` for secondary labels and `#681F2C` for the main action and identity. Keep natural photo colors. |
| Print | One white-edged thumbnail resting at −3° on two decorative prints turned about −13° and +10°. Use blush foil and deep oxblood for the backing. Never show earlier private photos on the backing layers. |
| Compact | About 354 × 218 device-independent pixels at ordinary text size. Start with 16 px insets, a 20 px outer radius, a 76 × 70 print, 44 px actions, 10 px button radii and an 8 px gap. Grow or reflow for text and display scaling. |
| Expanded | About 354 × 382 at ordinary text size. Enlarge the print, retain the two actions at the bottom, and add accessible previous and next controls. Use Segoe UI on Windows and system text on the iPhone. |

## Motion

| Trigger | Behavior |
| --- | --- |
| Camera ready or reconnected | Assemble the ring segments once in 220–245 ms. Quiet the illumination on disconnect and keep any draft. No idle spinning. |
| Capture | Compress and release the shutter over 175 ms, with a short shutter flash and settling corner guides. Keep **Send photo** under the same thumb. |
| Send | Immediately show the sending state. A miniature print arcs from the shutter into the destination over 220 ms. Wait for a matching receipt before confirming. An interruption keeps the same draft and transfer ID for **Retry send**. |
| Arrival | From the tray edge, lift about 19 px with a subtle settle in 220 ms. The two backing layers fan out, the photo settles, and one highlight passes along the rim. Finish by 265 ms. |
| Copy or Save | Draw a miniature print into the chosen action in 185 ms. Keep button widths fixed as the label and checkmark change. |
| Open or dismiss | Grow the selected print into Recent photos over 250 ms. On dismissal reverse toward the tray in 150 ms. |

Interrupt transitions for the next action. Follow reduced-motion settings on both devices. Replace travel, scale, rotation, flashes and light sweeps with immediate changes or a short fade, preserving status text and confirmations. The demo’s transfer delay illustrates timing only. Use actual receiver and action results in the product.

## Verification and handback

- Keep the last known M1 ZIP available. Build a separate candidate and report its hash. Preserve existing evidence and record which notification mode was under test.
- With the receiver minimized to the tray and Paint focused, receive one fresh shot. Confirm one custom popup, no second native banner, no clipboard change and no saved file. Click **Copy image** on the actual popup, then press **Ctrl+V** in the original Paint document. Record the foreground window before and after the click. The test must never refocus Paint for this check.
- Verify two byte-identical saves with different names, close and timeout recovery, two fast arrivals without a swapped action target, repeat receipt with no second alert, and the native fallback. Check the popup on a scaled display, near the taskbar and on a second monitor if available. Exercise large text, reduced motion, keyboard recovery, Do Not Disturb and lock-screen privacy. Report untested environments explicitly.
- The user confirmed an iPhone 11 capture and a Windows notification. The supplied photo shows a received JPEG in Recent photos. It does not establish popup focus, the custom design, reconnecting without another QR scan, or offline and interrupted retries. Keep those device checks open until demonstrated. Keep the personal test photo, pairing codes and local credentials out of the repository.
- Return the runnable candidate, popup and expanded-view captures, a short recording of the real interaction, results and any remaining phone steps. Include a short handoff for the private project journal. Keep the earlier intermittent PNG errors documented until their cause is verified.

## Implementation references

The [Windows notification template](https://learn.microsoft.com/en-us/windows/apps/develop/notifications/app-notifications/app-notifications-content) leaves parts of the banner under shell control. For an app-owned popup, [WinForms ShowWithoutActivation](https://learn.microsoft.com/en-us/dotnet/api/system.windows.forms.form.showwithoutactivation?view=windowsdesktop-10.0) is a starting point. Verify showing **and clicking** the popup separately. Check [Windows notification state](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/nf-shellapi-shqueryusernotificationstate) before displaying custom UI. [Focus sessions and Do Not Disturb](https://learn.microsoft.com/en-us/windows/apps/windows-app-sdk/applifecycle/focus-session) are separate states.

The sample coffee photograph is by Rachel Michetti, distributed with scikit-image under CC0.
