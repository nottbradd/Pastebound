# Pastebound engineering handback

12 December 2026 · Australia/Sydney · For Pastebound Chat

**Recommendation — keep the working release in place.** M1.5.1 RC1 is ready for an isolated interactive Windows and iPhone 11 trial. It fixes a verified risk of losing the last good copy of a photo. The new desktop executable has not been run on the owner’s desktop. Treat it as a candidate until focus, notifications and real-device transfer pass on a dedicated test setup.

Candidate package (local file) · [Launch and rollback](candidate-start.md) · [Package verification](evidence/package.json) · [Ranked audit](audit.md) · [Test protocol](tests.md) · [Measurements](evidence/measurements.md) · [Design system](oxblood-opal.md) · [M2 feasibility](m2-feasibility.md)

## What changed

**The most important fix concerns retries.** In the original source, a matching receipt returned success even after the PC original was missing, truncated or modified without changing length. Safari could then discard the remaining good image. All three cases returned HTTP 200 on M1.5. The candidate checks the stored bytes and SHA-256 before acknowledging the same ID. All three now return 409. The browser kept its draft through a reload and completed the original transfer after the PC file was restored. There was one arrival claim. The candidate never overwrites a damaged original automatically. [Receiver evidence](evidence/regression-after.json) · [Browser-to-storage recovery](evidence/recovery.json)

| Priority | Finding | Candidate decision |
| --- | --- | --- |
| High | Windows selecting another IP could replace the original trusted identity. | Retain the primary DPAPI file. Cache alternate addresses separately. Reuse valid credentials when returning to the original address. |
| High | Corrupt history could block all Recent photos. Damaged credentials could disrupt recovery. Two writers could interfere with staging. | Validate each receipt, leave unreadable rows intact, reject pairing on damaged credentials and acquire a profile file lease before cleanup. |
| Medium | A replaced draft could remain stuck on Retry. A cleared draft could be sent again. A renamed computer looked offline. | Check the current draft before sending, reconcile conditional deletion after acknowledgement and refresh the label from the authenticated origin. |
| Medium | A failed UI callback could report failure after publication. Storage errors were unclear and detailed logs could contain paths. | Isolate observer failure, return actionable 503 responses for storage I/O and limit new diagnostic entries to operational metadata. |
| Medium | Windows ignored seven PNG orientations. Dismissed alerts continued preparing large image buffers. | Add bounded PNG orientation handling, avoid a full-size bitmap during receive, and serialise and cancel abandoned copy preparation. |
| Medium | History rescans on arrivals could delay the UI. Navigation could stay disabled after Save. | Insert new arrivals in order, refresh navigation when busy changes, align accessible completion names and reposition without reactivating Recent. These UI changes compile and still need interactive verification. |

The [full audit](audit.md) ranks the remaining weaknesses, maps first-party modules and traces data from Safari through staging, storage, notification, Copy and Save. The [manifest](evidence/package.json) identifies the 12 changed or new product files. The source in this workspace is the candidate. The original product source is preserved in a separate snapshot (local file).

## Test results

**53 of 53 named checks passed in the candidate and cross-version suites.** The comparable M1.5 snapshot passed 16 of 25. The other 28 checks are additional candidate or migration coverage. Counts refer to named cases, some of which contain many assertions. Performance observations and archive checks are separate.

| Suite | M1.5 | RC1 or round trip | What the result establishes |
| --- | --- | --- | --- |
| [Receiver baseline](evidence/regression-before.json) and [candidate](evidence/regression-after.json) | 8 passed, 5 failed | 13 passed | Pair and restart, transfer correctness, staged failures, integrity, limits and races. Baseline failures were path logging, history isolation, damaged originals, callback errors and identity replacement. |
| [Browser baseline](evidence/sender-before.json) and [candidate](evidence/sender-after.json) | 6 passed, 3 failed | 9 passed | Draft retention, cache contents, lost acknowledgement and three sender-state fixes. |
| [Additional baseline](evidence/additional-before.json) and [candidate](evidence/additional-after.json) | 2 passed, 1 failed | 7 passed | JPEG and PNG variants, orientation and copy-ready pixels, profile lease, credential recovery, failed export and Windows rename probe. |
| [Resource and storage stress](evidence/stress.json) | Not tested as a suite | 8 passed | Eight simultaneous clients, eight concurrent saves, interrupted shutdown, blocked credentials, exclusive original, malformed records, log limit and buffer release. |
| [End-to-end browser recovery](evidence/recovery.json) | Not tested as a suite | 8 passed | Real 503, lost reply, real 409, damaged copy refusal, restoration, second tab, six viewport and text configurations. |
| [M1.5 → RC1 → M1.5](evidence/migration.json) | Cross-version | 8 passed | Same test credentials and TLS, pending shot in both directions, unchanged originals, one receipt per send, keyboard and reduced motion. |

Selected observations from the actual runs follow.

- **Duplicate and simultaneous requests.** Thirty-two requests for one ID plus a post-restart replay produced one stored item. A competing payload returned 409. Forty distinct arrivals completed with two workers. An eight-client burst completed 24 sends with retry after 429. Eight concurrent exports kept an existing file and produced eight unique suffixed files.
- **Interruption and recovery.** The lab dropped a body, killed the receiver mid-upload and again after publication, discarded replies, and performed a graceful stop with an unfinished body. No partial receipt was accepted. Restart cleaned the generated stage and preserved the retry ID. Locking the pairing file caused a 503, then the same invitation succeeded after release. Both peers authenticated after restart.
- **PNG incident.** A controlled Windows handle caused a sharing violation at rename. The existing 1.02-second retry budget recovered from holds of 30, 120, 240 and 460 ms. A 1.3-second hold exhausted it. M1.5 returned 500 and RC1 returned 503. Both accepted the subsequent same-ID retry exactly once. This isolates a reproducible mechanism. **The historical cause of the earlier two PNG failures remains unknown.** [Analysis](audit.md#png-storage-investigation)
- **Image fidelity.** All eight EXIF orientations passed for JPEG and PNG in the candidate. Tests cover progressive and CMYK JPEG, palette and alpha PNG, a 1 × 1 image, 16,384 px edges, 32,000,000 pixels and 24 MiB. Excess dimensions and over-limit bytes were rejected. Encoded originals remained intact. The tests check decoded copy input and native buffer disposal. They never paste into another program.
- **Upgrade timing.** Two early Edge reload attempts stalled. Diagnostics also showed old and new service-worker caches could coexist during replacement. The final test explicitly waits for activation and verifies the running script and fetched hash. Repeated round trips passed. Natural update timing in iPhone Safari remains unverified. Reload after update and keep site data.
- **Release integrity.** Release compilation produced zero warnings and errors. Publication produced a self-contained, unsigned Windows x64 executable. All five ZIP entries passed CRC and content checks. The seven pre-session hashes for M1 and M1.5 archives, executable copies and manifests still matched.

## Performance and resource use

These are **receiver-core measurements** on Windows with real loopback HTTPS and synthetic inputs. They exclude phone Wi-Fi, desktop UI and single-file extraction. Three alternating trials per version provide medians, plus one longer mixed workload each. [All timings, tails and counters](evidence/measurements.md) · [Method and limitations](tests.md#measurement-protocol)

| Metric | M1.5 | RC1 |
| --- | ---: | ---: |
| New profile with certificate | 949.76 ms | 808.19 ms |
| Existing profile ready | 444.04 ms | 407.95 ms |
| Idle working set | 54.70 MiB | 55.06 MiB |
| Idle CPU, one logical core | 0.23% | 0.16% |
| 1280 × 960 RGBA PNG transfer | 79.01 ms | 77.46 ms |
| 1920 × 1080 JPEG transfer | 61.17 ms | 58.02 ms |
| 4032 × 3024 JPEG transfer | 269.47 ms | 233.46 ms |
| Same 12 MP JPEG, p95 | 287.66 ms | 258.24 ms |
| Same 12 MP JPEG, receive preparation | 228.35 ms | 187.32 ms |
| Same 12 MP JPEG, thumbnail alone | 82.33 ms | 76.09 ms |
| Same 12 MP JPEG, managed allocation per POST | 4,639,407 B | 94,132 B |
| Same 12 MP JPEG, prepared PNG and DIB buffers | 1,164.59 ms | 1,108.35 ms |
| 214-item history scan | 42.91 ms | 44.54 ms |
| First scan of 1,012 receipts, one sample | 213.01 ms | 299.52 ms |
| Twelve rapid dismissals, peak working set | 206.95 MiB | 112.27 MiB |

**Why keep the image changes.** Avoiding full-file managed reads and the extra full-resolution bitmap reduced measured allocation per 12 MP request by 98.0%. Median end-to-end loopback time fell 13.4%. In a separate steady 1080p workload the median fell from 63.65 to 60.51 ms over 480 transfers per version. Idle CPU differences are close to timer granularity. RSA timing and isolated long disk stalls varied. Small timing differences should not drive release decisions.

**What got worse.** Validation costs work. The small PNG copy decode rose from 22.81 to 27.85 ms and the 1080p JPEG copy decode from 15.65 to 17.95 ms. History scans cost more, especially the single 1,012-item sample. Opening Recent remains synchronous even though arrivals no longer require a full rescan. Large dual-format preparation still takes about a second on the synthetic image. Test a click immediately after arrival as well as a click after prewarming.

**Memory over time.** Both workers accepted 1,000 measured requests plus 12 warm-ups. Each had 334 PNG and 666 JPEG successes in the measured series, 1,012 unique claims in total and zero leftover stages. Managed allocation fell from 719.03 to 82.81 MiB. Full generation collections before the diagnostic collection fell from 166 to zero. Process CPU increased 3.2% in this single comparison. After forced collection private memory was **21.83 versus 27.74 MiB** and managed heap was 2.67 versus 3.08 MiB. RC1’s private memory peaked among samples at 35.43 MiB after 200 transfers, then ranged from 27.40 to 29.50 MiB for the remaining samples. GDI handles held at three. Total handles ended at 605 and 606 after collection. The run showed no continuing rise in the second half. Higher retained memory is real. A long-lived shell, multiple monitors and repeated real clipboard ownership changes remain unmeasured.

![Private memory over 1,000 mixed transfers, with M1.5 in dashed blue and RC1 in oxblood](evidence/memory.svg)

## M1 acceptance status for this candidate

The owner already confirmed one physical iPhone 11 capture, Windows transfer and notification on the earlier release. [Earlier M1.5 desktop evidence](../m1.5/acceptance.md) remains useful historical context. The following statuses apply strictly to the complete acceptance conditions on RC1.

| Original check | RC1 status | Evidence and missing step |
| --- | --- | --- |
| Pair | **Not tested** | Automated TLS pairing, rejection and reconnection passed. Repeat from the physical iPhone using a separate pairing. |
| Receive | **Not tested** | Durable commits and one arrival claim per ID passed. Confirm one visible banner, focus and no implicit Copy or Save on an isolated desktop. |
| Copy | **Not tested** | Orientation, integrity, prewarming, cancellation and buffer closure passed. Verify actual Copy and immediate Ctrl+V with keyboard focus in another application. |
| Save and recover | **Not tested** | Exact bytes, collisions, lock release and history recovery passed. Verify tray navigation, save path, failure UI and recovery after dismissal. |
| Retry | **Not tested** | Headless Edge and interrupted HTTPS passed. Confirm real Safari suspension, Wi-Fi interruption, same-ID resend and exactly one Windows alert. |

No production M2 work was performed. The desktop checks were deliberately left to a disposable interactive Windows environment to protect the owner’s session. Also check native fallback, Windows notification restrictions, lock, sleep and wake, high contrast, Narrator, scaled displays and reduced motion. On the phone check VoiceOver, camera interruption, high-resolution captures and the Home Screen flow. The [test guide](tests.md#manual-acceptance-still-required) gives the follow-up sequence.

## Design and next architecture

The [Oxblood & Opal design system](oxblood-opal.md) records colour roles, type, surfaces, shadows, offsets, print geometry, radii, icon weight, shutter illumination, easing and timings. It distinguishes reference values from implementation and gives state-by-state acceptance checks. RC1 retains the approved appearance. At 200% text the headless 375 × 812 review needed 848 pixels of height. Keep vertical scrolling available and address small-display Windows reflow before further decoration.

Keep the Windows receiver as the owner of durable receipts. Continue using one immutable original per authenticated peer and transfer ID. Notifications remain optional, and explicit Copy or Save remains the user’s decision. Prioritise an interactive acceptance run, safer history loading and a deliberate approach to retention, revocation and recovery. The local library has no quota or expiry. Originals may contain location metadata. DPAPI protects the TLS material. Local images and exported files rely on Windows folder protections and the owner’s backup settings.

For a future native sender, use SwiftUI, AVFoundation, a Share extension and a small shared module with a persistent destination-bound outbox. Keep Windows as the primary workstation and use a supported Mac for signed hardware trials. The [feasibility assessment](m2-feasibility.md) compares Windows and hosted workflows, signing, current Australian costs, Share limits, local discovery and trust, background delivery, native transitions, migration and [official Apple toolchain support](https://developer.apple.com/xcode/system-requirements). Apple [lists iPhone 11 as compatible with iOS 27](https://support.apple.com/guide/iphone/iphone-models-compatible-with-ios-27-iphe3fa5df43/27/ios/27). The actual installed OS is unknown.

| Proposed step | Exit evidence |
| --- | --- |
| RC1 trial | Dedicated desktop and real iPhone pass M1 acceptance, including notifications and rollback. |
| Reliability follow-up | Profile history at 1,000 and 5,000 items, keep focus stable during async loading, measure large copy latency and agree on storage and revocation controls. |
| M2.0 · Signing proof | Establish Mac access and the phone OS, sign both targets, verify App Group and Keychain capabilities and a trusted local transfer. |
| M2.1 · Camera | Recover an interrupted foreground capture and send once on the iPhone 11. |
| M2.2 · Share | Share one existing image or screenshot with explicit conversion and durable recovery. |
| M2.3 · Computers | Verify receiver identity, destination switching, offline behaviour and safe renewal. Discovery may propose a destination. It cannot authorise one. |
| M2.4 · Distribution | Rehearse signed updates and rollback with the Safari path intact. Decide on unattended transfers only after proving destination and redirect safety. |

### Decisions for the owner and Pastebound Chat

1. **RC1 promotion.** Keep M1.5 available until dedicated desktop and physical phone checks pass. Decide whether to schedule that trial.
2. **Storage.** Choose how long to retain received originals, whether users need explicit peer revocation now, and what to do with location metadata on future library shares. Recommended default is no automatic deletion or silent conversion.
3. **Native budget.** Confirm the installed iPhone OS and whether a supported Mac can be borrowed. Start with a local signing proof. Apple’s [Personal Team limits](https://developer.apple.com/support/compare-memberships/) include seven-day provisioning. The [Australian developer listing](https://apps.apple.com/au/app/apple-developer/id640199958) showed A$144.99 for annual membership. Defer payment until a sustained beta is justified.
4. **Native scope.** Keep explicit Send and foreground delivery initially. Reverify trust after a change until receiver identity continuity is independently proven. Keep Safari usable throughout the transition.

## Package and rollback

- **RC1** is Pastebound-M1.5.1-rc1-win-x64.zip (local file), 88,580,920 bytes, internal version 0.1.6-rc.1. SHA-256 manifest (local file). ZIP hash `92f8666eeceb76bf13d02525284d9495e9a07429ba700178581666abdfd247d0`.
- **Rollback** archives are M1.5 (local file) and M1 (local file). The [pre-change hashes](evidence/rollback-before.txt) and [post-publication verification](evidence/package.json) match.
- **No change is needed to the running receiver.** For a future approved switch, finish pending sends, quit from the tray, extract to a separate folder and launch only one version under the same account at the original address. Reopen the existing Safari URL and reload after the worker updates. To roll back, quit RC1 and relaunch M1.5 from its original folder. Keep site data, the Windows profile and certificates. Older versions may overwrite the primary identity if the IP differs and lack RC1’s damaged-replay protection.
- Source edits and evidence are local. No GitHub operations, account creation, purchases, Windows preferences or power changes were made. No live receiver, pairing, photo library, desktop or clipboard content was used for testing. The [journal](journal.md) is ready for Pastebound Chat to review and publish if appropriate.
