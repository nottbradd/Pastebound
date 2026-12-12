# Oxblood & Opal design system

Pastebound M1.5 · Safari Viewfinder and Windows receiver · 12 December 2026

[Colour and type](#colour-and-type) · [Viewfinder](#viewfinder) · [Windows](#opal-on-windows) · [States](#interaction-states) · [Motion](#motion) · [Accessibility](#accessibility-and-verification) · [Refinements](#refinements-for-a-future-pass)

Keep the photo natural, the shutter easy to find and the document ready to paste into. The [popup reference](../design/opal/Pastebound-Oxblood-Opal-Popup.png) establishes the illuminated white shutter, deep oxblood controls and pale desktop surface. The [Recent photos reference](../design/opal/Pastebound-Oxblood-Opal-Recent.png) enlarges the same print while the action buttons stay put. Use the [motion study](../design/opal/Pastebound-Oxblood-Opal.gif) for choreography and the [approved handoff](../design/opal/Pastebound-Oxblood-Opal.md) for timing and behaviour.

| M1.5 Viewfinder in review | M1.5 arrival and recovery |
| --- | --- |
| A white Send photo shutter between Retake and the paired computer (local screenshot) | ![Arrival with a small tilted print and two actions](../m1.5/evidence/popup.png) ![The same print enlarged in Recent photos with keyboard focus on Copy image](../m1.5/evidence/recent.png) |

These are archived captures from Edge with a virtual camera and the Windows receiver. The [M1.5 verification record](../m1.5/acceptance.md) describes their provenance. The reference wallpaper, device bezel, clock, example computer name and photo belong to the demonstration. M1.5 has one destination. Its name is informational, so omit the study’s selector chevron.

## Colour and type

The token names below describe roles. CSS uses matching custom properties where shown. Windows uses WPF resources and local values. All colours are sRGB. CSS eight-digit values put alpha last. XAML eight-digit values put alpha first. Preserve the supplied swatches. Derive future scale steps in OKLCH and check the rendered contrast after compositing.

| Role | Value | Application |
| --- | --- | --- |
| Identity · `--identity` / `Oxblood` | `#681F2C` | Mark, shutter glyph, Windows primary fill, secondary action text, focus ring |
| Shell · `--shell` | `#120E11` | Phone header and control surround. Use `#0B080A` outside the app and `#090709` behind the preview |
| Console · `--wine` | `#421420` | Lightest wine area beneath shutter, camera retry button |
| Illumination · `--rim` | `#FF9B92` | Ready ring and keyboard focus on dark surfaces |
| Ivory · `--ivory` | `#FFFDFB` | Phone text, light pearl stop and Copy label |
| Rose · `--rose` | `#F2E3E0` | Mark tile, pairing button, confirmed receipt text |
| Soft text · `--soft` | `#EDC8BF` | Connectivity, secondary icons and phone status |
| Ink | `#321621` | Windows sender and primary information |
| Secondary · `Label` | `#724A54` | Time, filename, destination path and recovery instructions |
| Blush | `#F5E2E4` | Pearl shadow tone and private preview fill |
| Boundary | `#9D6872` | Save outline on pearl |
| Action feedback | `#802C3D` hover, `#511622` pressed | Windows primary base fills before the common button tint |

Use words and a symbol where appropriate for success, failure and connection state. The interface has no separate traffic-light palette. Keep the shutter white even when offline.

| Role | Safari, relative to browser text size | Windows, Segoe UI |
| --- | --- | --- |
| Base | Apple system font, BlinkMacSystemFont, Segoe UI, sans-serif. 100% size, 1.35 line height | WPF display formatting with layout rounding. Sizes here use device-independent pixels (DIP) |
| Identity | 1.28rem, weight 650 | 15 bold |
| Status | Connection 1rem at 550. Feedback 0.95rem, regular, 550 on success | Time and Recent photos 12 regular. Detail 13 regular, 5 DIP below the sender |
| Primary information | Setup heading `clamp(1.8rem, 1.5rem + 1.5vw, 2.4rem)`, line height 1.15 | Sender 17 semibold. Empty heading 20 semibold and guidance 14 regular |
| Actions | 1rem at 600, line height 1.25. Pair at 650 | 14 semibold |

Keep button labels in sentence case. Use the actual receiver and sender names. Allow long computer names to wrap. Shorten filenames in the middle by measuring the text with its time suffix, retaining the extension and trailing distinguishing characters. Expose the full name via UI Automation and tooltip. Wrap saved paths in full, including any collision suffix.

## Viewfinder

Sources include [sender markup](../../src/Pastebound/Sender/index.html), [style rules](../../src/Pastebound/Sender/style.css) and [sender state and motion](../../src/Pastebound/Sender/sender.js). Measurements in this section use CSS pixels unless marked otherwise.

- **Frame.** Centre the app up to 38rem wide. Use a minimum height of 100dvh with a 100vh fallback. Let content grow and scroll vertically at large text sizes. The header wraps, with 1.22rem side padding, 0.9rem vertical padding plus the top safe area, and a 0.65rem gap from mark to name. Align connection state at the trailing edge.
- **Photograph.** The flexible preview has a 12rem minimum height. Contain the entire frame with its natural colour and aspect ratio. Letterboxing is intentional. Recalculate guide insets from the displayed image on resize and rotation, 5.2% horizontally and 4.8% vertically. Use 25 × 25 corners, 1.5 stroke, 5 radius and 7 centre ticks in `#FFF8EA` at 80% opacity, with a small dark shadow. Keep guides and flash out of captured pixels.
- **Console.** Use 14 top, 8 side and 13 bottom padding plus the bottom safe area. The top edge is 1 in `#A0454B`. The radial gradient centres at 50% across and 10% down, from wine to shell by 84%, with OKLCH interpolation where available. Three equal columns with a 2 gap reserve Retake or Undo on the left, the shutter in the centre and the computer on the right. Keep one 120-high icon row above the labels. Reserve at least 1.4em for centred status below.
- **Shutter.** Centre an 80-diameter disc on a 120 dial. Shade from white through ivory at 66% to `#F5E3E3`. The thin ring has radius 46 and stroke 1.3. The tick circle has radius 51.5, stroke 2.8 and dash pattern 1 / 5.47. Use the segmented outer paths from the markup. Resting ring opacity is 33%, with ticks and arcs hidden. When connected and ready, reviewing a draft or showing a receipt, set the ring to full opacity and segments to 94%. Add a narrow 8-pixel rim glow and a soft 30-pixel wine bloom only around this control.
- **Compact views.** At heights up to 580, reduce preview minimum to 9rem, remove console top padding, use a 90-high controls row and scale the dial to 72%. At widths up to 350, use 0.8rem header side padding, 1.08rem identity and 0.92rem connection text.
- **Pairing.** Keep one labelled phone-name field and the named pairing action. Inputs use a `#28181F` fill, `#AE8589` stroke and 0.4rem radius. Setup and retry buttons use 9 radius, at least 44 height and a visible focus outline. Camera help stays readable against the shell.

## Opal on Windows

Use [the shared template](../../src/Pastebound/OpalWindow.xaml) and [its layout and interaction code](../../src/Pastebound/OpalWindow.xaml.cs). Values below are DIP at ordinary text size. Screen placement uses the foreground monitor’s working area, including its taskbar exclusion.

| Element | Arrival popup | Recent photos |
| --- | --- | --- |
| Visible surface | 354 × 218 | 354 × 382 with photos, 354 × 266 when empty |
| Clear space | 16 on every side around the face for shadow. Outer window 386 × 250 at 96 DPI | Same margin. Outer window 386 × 414 with a photo |
| Header | 36 high, inset 16 left, 7 top and 9 right. Mark, 8 gap, name, age and 40 × 36 close target | Same header, showing Recent photos or a count of newer arrivals |
| Body | Insets 16 horizontally, 45 top, 70 bottom. Left print target 90 × 92, detail column starts 106 from body left | Centred 184 × 176 holder, 13 from body top. Arrows 44 × 52 at either side. Information starts 204 from body top |
| Front print | 76 × 70, white edge 3.3, outer radius 9 and inner radius 6 | 114 × 146, white edge 5, outer radius 11 and inner radius 6 |
| Actions | Copy image 144 wide, 8 gap, Save to Pictures 170 wide. Both 44 high, radius 10, inset 16 from sides and bottom | Same coordinates relative to bottom edge, even during expansion |

The 16 DIP margin belongs to the transparent window. Keep the face that far from the work-area edge. Grow the surface upwards for wrapped feedback. M1.5 requests the larger of app and Windows text scale, bounded to 100–225%, then scales the entire surface down if needed to fit the work area. For concentric curves use the outer radius less the inset, clamped to zero and rounded for the target display. The 3.3 print inset leaves 5.7, drawn at 6.

### Material and elevation

The background is opaque warm pearl. Keep all colour effects behind the photo and text. Use the following layers from back to front.

| Layer | Paint and geometry | Depth |
| --- | --- | --- |
| Pearl | Radius 20. Linear path (0.15, 0.02) to (0.87, 1). Ivory at 0%, `#FEF7F4` at 32%, blush at 76%, `#F9ECEB` at 100% | Downward shadow `#3E0C1D`, depth 5, blur 19, opacity 27% |
| Lustre | Radial wash from `#E9A9BB` at 40% opacity through `#F9C7C4` at 21% opacity at the 60% stop, fading to clear. Centre (0.17, 0.61), radii (0.59, 0.64) in compact. Centre (0.49, 0.39), radii (0.54, 0.43) in expanded | A 1 DIP white edge at 79% opacity with a 13% oxblood hairline. The animated white highlight is inset 1 with radius 19 and stroke 1.6 |
| Foil back | Radius 9. `#FFF1DA`, `#E9ACAC`, `#F7E3DD`, `#CD8596` at 0%, 34%, 60%, 100%. Rotate −13° and shift left 6 or 14 when expanded | `#692632`, depth 3, blur 10, opacity 24% |
| Wine back | Radius 9. `#481023`, `#C46C76`, oxblood at 2%, 47%, 99%. Rotate +10° and shift right 6 or 14 when expanded | `#501421`, depth 3, blur 9, opacity 22% |
| Front print | White paper rotated −3° around its centre. Fill the opening from the upright thumbnail, cropping only the preview | `#52111E`, depth 4, blur 12, opacity 32% |

Both backs are decorative. Never put another received photo on them. With **Hide thumbnails in alerts**, use a blush face with a generic image symbol in the popup and omit the image from native alerts. The miniature must inherit that choice. An explicitly opened Recent photos window can show the actual photo. The setting still leaves sender and filename visible. Choose **Recent photos only** for quiet delivery.

### Mark and iconography

Keep the [editable mark](../design/pastebound-oxblood.svg) intact. Its 64-unit rose tile has radius 13. The photo and text cursor are oxblood. Use 31 CSS pixels in the Viewfinder header and 22 DIP in Opal. The [sender SVG](../../src/Pastebound/Sender/mark.svg) matches the editable file byte for byte. Windows uses the [packaged bitmap](../../src/Pastebound/Sender/icon.png).

- Phone icons use a 24-unit view box with round joins and ends, 1.6 stroke, 28-pixel side icons and a 21-pixel connection symbol. The 34-pixel send arrow and take-another glyph use a 1.9 stroke. Leave the ready shutter plain white.
- Windows uses 15 × 15 line icons, 1.5 stroke and 8 gap to text. Use overlapping sheets for Copy, a down arrow into a tray for Save and a checkmark on success. Close is 11 × 11 and each chevron is 8 × 14 inside the larger targets. Keep decorative artwork outside the focus order.
- Treat the tray, native banner and [pairing dialog](../../src/Pastebound/WindowsUi.cs) as Windows controls. The existing pairing dialog uses Segoe UI 10 pt, heading 19 pt bold, paper `#FBF9F7`, ink `#272324`, 18 outer padding and a 224-square QR on white. Keep Trust this PC before Pair iPhone. Provide the address, fingerprint, expiry and Refresh codes recovery.

## Interaction states

### Sender

| Event | What the user sees and can do |
| --- | --- |
| Unpaired or pairing | Explain how to scan the pairing code. Show the actual PC name when available. Disable duplicate submission while pairing, retain entered text on error and explain the next step. |
| Waiting for camera | Show “Starting the camera…” and disable capture. On denial or track loss, show a way to restore access and **Try camera again**. Keep Undo available during a retake. |
| Ready and connected | Enable **Take photo** once a usable frame exists. Use “Checking…”, “Connected” or “Offline” with the signal icon. The ready rim requires both connectivity and a usable camera, draft or completed receipt. |
| Capture and review | Immediately acknowledge capture with “Keeping your shot…”. Show **Send photo** in the same position after storing the draft. Retake keeps the old draft until a replacement is stored. **Undo retake** restores the preview and focus to Send photo. |
| Sending | Show “Sending…” and the named target immediately. Lock repeat submission and retakes. A travel animation can finish while transfer continues. |
| Offline or interrupted | Quiet the rim, keep the draft and transfer ID and offer **Retry send**. Reopening a saved draft presents **Send photo** again. Never silently send on reconnect. |
| Receipt | Require matching receiver, ID, hash, length and received state. Show the checkmark and “Received by” with the real PC name, hide guides and offer **Take another**. If the PC received the photo but local draft cleanup failed, say so and allow safe retry. |

See ready (local screenshot), review (local screenshot), offline (local screenshot) and receipt (local screenshot).

### Receiver

| Event | What the user sees and can do |
| --- | --- |
| Empty | “Ready for a photo” with **Pair iPhone…**. Once paired, explain how to send a shot. Keep Pair available from the tray. |
| Verified new receipt | At most one arrival alert. The popup shows the sender, filename, print and “Just now”, then minutes, then local time. Preserve focus in the current application. No automatic clipboard write, paste or Pictures save. |
| Hover, press and focus | Use a transparent secondary surface or 90% ivory Save surface. Apply the shared oxblood tint at 6.7% on hover and 20% when pressed. Disabled controls use 57% opacity. Keyboard focus has a 2 DIP outer ring with −3 margin and radius 13. |
| Busy | Bind both actions to the selected receipt. Prevent a second operation or navigation. If still busy at 180 ms, name the work in the detail line. A later arrival must never move another photo under the pointer. |
| [Copy success](../m1.5/evidence/copied.png) | After publishing the upright full image, show a checkmark, **Copied** and “Press Ctrl+V to paste”. Let the user paste into the original document. |
| Save success | Preserve original bytes, avoid overwriting names, show a checkmark and **Saved**. Display the actual path with its numbered suffix when needed. |
| [Action failed](../m1.5/evidence/save-retry.png) | Explain the failure and recovery. Keep both actions available against the same receipt. Never show a success check on failure. |
| Rest or dismissal | Count 8 seconds of rest. Pause on hover, keyboard focus within the window or pending work. Give success 1.6 seconds of rest and errors 8 seconds. Closing or expiring leaves the item in Recent photos. |
| More arrivals | Queue later popup arrivals. Keep the active or hovered Recent selection stable and announce newer items. Opening Recent groups the backlog without replay. The print opens its own item, while the tray starts at the latest. |

[Delivery policy](../../src/Pastebound/NotificationPolicy.cs) and [tray routing](../../src/Pastebound/Program.cs) control visibility. Respect app and Windows notification settings, quiet modes, full-screen activity, session lock and monitor work areas. Suppress personal previews when in doubt. If custom presentation is unavailable, Windows delivery can take over once when permitted. Never replay an already displayed alert on retry or mode change.

## Motion

Use motion to track one image from shutter to destination, then from print to the chosen action. Keep controls stationary. These are authored durations, independent of network latency and device frame rate. A new action should interrupt earlier motion. Keep transitions under 300 ms and acknowledge input within about 400 ms. If a future flow needs a spinner, delay it about 300 ms and name the work.

**Phone easing.** Use `cubic-bezier(.22,.65,.32,1)` on the camera animations. The send arc uses `ease-in-out`, equivalent to `cubic-bezier(.42,0,.58,1)`.

| Trigger | Duration | Key poses |
| --- | --- | --- |
| Ready or reconnect | 240 ms arcs, 225 ms ticks | Once on becoming lit, rotate arcs from −24° to 0° and scale 0.88 → 1. Fade ticks and arcs 0 → 0.94. Move dash offset 18 → 0. No idle spin. |
| Capture | 175 ms | Compress the dial to 0.89 at 40%, return through 1.025 at 77%, settle at 1. Guides contract to 0.94 at 40%, then recover. |
| Flash | 135 ms | White overlay opacity 0 → 0.48 at 23% → 0. |
| Send | 220 ms | The 43 × 51 print with radius 7 and 2 white border arcs to the monitor icon. Across 13 poses with progress t from 0 to 1, raise it by 76 × 4t(1−t) pixels above the direct path. Rotate −8° → +4°, scale 0.32 → 1 → 0.32 on a sine curve and fade over the final fifth. |

**Windows easing.** Ordinary tweens use quadratic ease-out, `1 − (1 − t)²`. For three-pose effects, reach the intermediate pose at 75% of the duration with cubic ease-out, `1 − (1 − t)³`. Finish the remaining quarter with quadratic ease-out. Each segment uses its own normalized progress.

| Trigger | Duration | Key poses |
| --- | --- | --- |
| Arrival | 220 ms lift, 120 ms fade | From 19 DIP below the resting position, overshoot by 1.7 DIP and settle. Fade to opaque. |
| Fan | 248 ms foil, 254 ms wine, 250 ms front | Foil rotates −2° → −14.4° → −13°. Wine rotates −2° → +11.3° → +10°. Front rotates +3° → −3.8° → −3°. Spread the backs from centre over 242 and 246 ms respectively. |
| Edge light | 265 ms | One highlight crosses the rim from relative x = −1 to +1. Opacity 0.55 → 1 → 0. |
| Copy or Save | 185 ms | Draw a 35 × 40 miniature with a 2 white border and radius 5 from print centre to button centre. Rotate −7° → +4°, shrink 1 → 0.2, fade 0.94 → 0.84 → 0. The real result controls the label. |
| Open a print | 250 ms | Keep the source visible until the expanded window renders. Reveal the surface upwards by the height difference, normally 164 DIP. Animate the print from its original screen centre, scaling the two axes from 76/114 and 70/146 to 1. Fade details in over 230 ms and arrows over 245 ms. The shared rim sweep ends at 265 ms. |
| Browse | 120 ms | Fade the newly selected print from 0.48 to 1. The surrounding controls stay put. |
| Dismiss | 150 ms | Move down 19 DIP and fade linearly to zero. Suppression and lock require immediate removal. |

**Reduced motion.** On the web, honour `prefers-reduced-motion`, cancel running animation on change and skip flash, travel, rotation, zoom and rim assembly. On Windows, honour the app’s Reduce motion option, the OS client-area animation setting and high contrast. Use immediate state changes with the same labels and feedback time. Compare the [full-motion capture · Windows excerpt](../m1.5/evidence/Popup-motion.mp4) and [Windows reduced-motion capture · Windows excerpt](../m1.5/evidence/Popup-reduced.mp4). Both recordings use browser motion. The [separate browser run](../m1.5/evidence/layout.json) exercised reduced motion on send.

## Accessibility and verification

- **Contrast.** Ordinary text needs 4.5:1, large text and meaningful UI cues 3:1. The [M1.5 token measurements](../m1.5/evidence/contrast.json) include sender 13.27:1, secondary text 5.98:1, Copy 11.36:1, Save outline 3.63:1 and shutter label 15.30:1. Recheck real gradients, hover and pressed states. In Windows high contrast, use system brushes and native alerts when allowed.
- **Input.** Aim for 44 × 44 CSS pixels on the web. Keep visible focus 3 pixels wide with 3 offset. Use native controls with accessible names and polite status announcements. The decorative backs, guides, ribbons of light and action icons should add no redundant announcements. Make camera help and Undo reachable by keyboard.
- **Keyboard.** Keep compact alert buttons out of the keyboard focus chain so the document retains its caret. Provide keyboard access through the tray or relaunch into Recent. Initial focus is Copy with a photo, Pair when empty. The populated tab cycle follows Previous, Next, Copy, Save, Close, skipping disabled controls. Left moves to a newer photo and Right to an older one. Show **Ctrl+C**, **Ctrl+S** and **Esc** with the commands. Escape closes Recent or pairing. Leave global shortcuts alone.
- **Scaling.** Test around 350 CSS pixels wide and 580 high, plus 375 (local screenshot), 1440 (local screenshot) and 200% text (local screenshot). Preserve focus and visible actions during vertical scrolling. Check [private alert](../m1.5/evidence/private-200.png) and [expanded](../m1.5/evidence/recent-200.png) at 200%. Enlarge the hit areas with the controls. Keep paths readable without shrinking the whole window to fit.
- **Privacy.** Use synthetic or approved fixture photos in reviews. Exclude codes, addresses, personal files and clipboard contents. A change of tray mode must never create a second banner. Exercise lock, quiet modes and focus-sensitive actions only in an isolated, authorized desktop.

### Evidence reviewed in this session

This was a file-based review. I decoded all 87 frames of the 8.65-second reference GIF, compared selected poses and both approved stills with the M1.5 captures, and checked source values. At 96 DPI, the popup and Recent captures measure 386 × 250 and 386 × 414 pixels. The [Save error](../m1.5/evidence/save-retry.png) capture grows to 386 × 281. The action centre stays 54 pixels above the bottom in all three. The 375-pixel-wide enlarged-text capture measures 848 pixels high for an 812-pixel viewport, so reaching the last status line can require scrolling.

For an independent contrast spot check, I compared the left Save border at x = 184 with its immediate neighbour x = 183 in 21 rows centred 54 pixels above the bottom of each archived image. The lowest relative-luminance ratios rounded to 3.63:1 in both the popup and Recent and 3.84:1 in the hovered Save error capture. This samples the straight edge only. The [existing contrast script](../../tests/opal_contrast.py) checks declared pairs. Neither check certifies all themes, photos or display settings.

The [earlier keyboard run](../m1.5/evidence/recovery.json) and [one-monitor scale run](../m1.5/evidence/accessibility.json) are historical evidence. Live iPhone 11 layout, hardware lock, mixed-DPI displays, Windows high contrast, VoiceOver and Narrator remain open checks. This review changed no device or application settings.

## Refinements for a future pass

These are findings against the M1.5 baseline. They preserve the approved direction. Check any engineering candidate separately.

| Priority | Observation | Change and acceptance check |
| --- | --- | --- |
| High | Recent can refresh its arrows while an action is busy. In M1.5, completing that action clears the busy flag without refreshing the arrows. | Refresh enabled states at both boundaries. Delay a Save, receive another item, finish the Save and verify both eligible mouse and keyboard directions work with the original target intact. |
| High | Windows scales the entire face to fit. With a logical work area 576 DIP high, a 382 DIP expanded face fits at roughly 142% after margins even when 200% was requested. A long path further reduces the fit. | Prefer reflow, a smaller decorative print and scrollable detail over reduced text. Keep focus visible on the selected action. Test long paths at 200% on a small scaled display. This estimate is calculated from layout code. |
| Medium | The empty view retains a pairing action after successful pairing, even when it asks the user to reopen Recent for a quiet receipt. | Offer a deliberate **Show latest photo** action when appropriate. Keep Pair available in the tray and leave the image private until requested. |
| Medium | A successful button can visibly say “Copied” or “Saved” while its automation name remains the original command. Tooltips carry the shortcuts. Sender feedback can move below the fold at enlarged text sizes. | Include both the visible success word and repeat action in the accessible name. Expose shortcuts on keyboard focus. Verify announcements once, then retry using only a keyboard or screen reader. Ensure the status stays discoverable at 200%. |
| Medium | Pairing uses a separate WinForms palette. CSS, XAML and C# repeat literal colours and measurements. The existing contrast test accepts most colours by presence anywhere in a file. | Keep pairing native. Consolidate shared role definitions, bind tests to the actual control properties and retain screenshot checks for each state. Compare against the linked captures before altering any approved swatch. |
## RC1 engineering addendum

RC1 preserves the palette, geometry, shutter and motion timings. The Windows source now refreshes navigation availability at both ends of a busy action. Its accessible action names include the visible completion word and the option to repeat. Both changes compile. They still need the interactive Windows checks described above. The [new browser run](evidence/recovery.json) confirmed the 375 × 812 layout still reaches 848 pixels in height at 200% text, with no horizontal overflow. The [migration run](evidence/migration.json) exercised keyboard controls and reduced motion in headless Edge.
