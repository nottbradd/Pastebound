# The Pastebound journal

## 11 December 2026 · From camera to cursor

Pastebound started with a familiar interruption. A message is half written on the PC, the thing worth photographing is right there, and sending the picture to yourself means leaving the conversation twice. The original brief was a phone camera with a destination and a Windows popup with two choices.

That led to an early decision about consent. Taking the photo and tapping **Send photo** belongs on the iPhone. Windows waits for **Copy image** or **Save to Pictures**. Either click confirms what the person wants. Until then, their clipboard and Pictures folder should stay as they were. **Recent photos** gives them somewhere to go if they miss the popup.

### Why the shutter changed

| First phone draft | Revised Viewfinder |
| --- | --- |
| <img src="design/early-camera-study.png" width="175" alt="First camera study with a wide yellow Take another button under the photo"> | <img src="design/white-shutter-study.png" width="175" alt="Revised camera study with a round white shutter and the destination at its right"> |

The yellow button drew attention away from the photograph. The revised Viewfinder gave that space to the image and put a familiar white shutter within reach of the thumb. In the approved flow, **Send photo** takes the shutter’s place after capture. **Retake** sits on the left and the computer’s name stays visible on the right. An alternative [contact sheet](design/contact-sheet-study.png) explored choosing pictures already on the phone. It was set aside for the later sharing flow.

### The name, mark and movement

The [three logo studies](design/logo-studies.svg) explored Frame Ferry, Pocket Slip and Pastebound. Pastebound earned its name at the PC end of the journey. The [chosen mark](design/pastebound-oxblood.svg) pairs a small photograph with a text cursor, right where the image is about to land. Oxblood `#681F2C` replaced blue for the identity. The shutter stayed white.

The [animation study](design/pastebound-transfer.gif) follows a coffee cup from capture to a Windows message. A thumbnail travels toward the selected computer in about 220 ms. The receipt has a separate job. **Received by Desktop** should appear only after the receiver acknowledges a usable image. With reduced motion, the confirmation still appears and the thumbnail stays put. The [still frame](design/pastebound-transfer-still.png) shows the two notification actions. Both are design references.

The [v0.1 spec](specs/local-photo-transfer/spec.md) split the work into two milestones. First prove one fresh shot from an iPhone 11 can reach one Windows PC. Then finish the native phone experience, share existing photos and screenshots, and switch between a remembered laptop and desktop.

*Design image credits.* The mockups use the coffee photograph by Rachel Michetti, Chelsea by Stefan van der Walt and the brick texture by CC0Textures, distributed with scikit-image under CC0.
