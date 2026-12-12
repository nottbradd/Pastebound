# Reproducing the engineering checks

## What ran

Windows x64, OS build 10.0.26300, 12 logical processors. .NET SDK 10.0.405 and .NET, ASP.NET Core and Windows Desktop runtimes 10.0.16. Python 3.12.10, Pillow 13.0.0, requests 2.34.2, Playwright 1.66.0, pywin32 312, cryptography 51.0.1 and headless Microsoft Edge. The initial run reported 158.0.4370.61 and the final suite reported 159.0.4402.55. All photos and names in these runs were generated test data.

[Lab.csproj](../../tests/headless/Lab.csproj) links the actual receiver, profile, image, action and embedded sender sources into a distinct console process. A two-field result type stands in for the UI type. The lab has no tray or WPF window and never initialises the real program. Its event subscriber claims the normal durable notification marker and records the key. It never constructs an alert or invokes Copy. Where the benchmark builds PNG and DIB buffers, Windows may register the format name. No code opens, reads, empties or publishes to the clipboard in these tests.

The parent [lab.py](../../tests/headless/lab.py) creates one marked random temporary tree per receiver. Profile, incoming images, TLS material and export destination are beneath it. The child checks the directory name and marker, rejects reparse roots and listens on 127.0.0.1 at a random high port pair. It has redirected private pipes and no visible console. Tests kill only their own child processes. Cleanup targets the marked tree. Closing the parent abruptly can leave a temporary lab directory, which contains test data only.

The HTTP client verifies each generated CA from a test file and ignores environment proxies. Browser contexts are private and short-lived. Edge uses a synthetic camera and an exception scoped to the test leaf public key. No trust settings or system camera permissions are changed. The tests do not read the live Pastebound profile. No installed Windows app or external account is needed for transport tests.

## Repeat on Windows

Use PowerShell 7 with a local .NET 10 SDK and Edge installed. Install the pinned [Python requirements](../../tests/headless/requirements.txt) in a test environment. No installer is part of this package.

```powershell
python -m venv .work/lab-venv
$python = (Resolve-Path .work/lab-venv/Scripts/python.exe).Path
& $python -m pip install -r tests/headless/requirements.txt
./scripts/headless.ps1 -Python $python
./scripts/headless.ps1 -Python $python -Compare
./scripts/headless.ps1 -Python $python -Performance
```

The last three commands are alternatives. Run one command at a time. The default runs candidate integration, sender, image, state and stress tests. **Compare** also tests a source upgrade and rollback against the preserved pre-change source ZIP (local file), validates its hash, and expects precisely the documented baseline failures. **Performance** adds the two soaks, rapid dismissals and six timed trials. Use the optional `-DotNet` path when the SDK is outside PATH. The launcher prints a unique run directory under .work/engineering and leaves the archived evidence in place. Direct Python entry points default to docs/engineering/evidence unless PASTEBOUND_LAB_EVIDENCE is set.

The launcher builds both fixtures into shared lab output directories. Do not run concurrent copies. The baseline is the source as found at session start, not a decompilation or a reproducible-build claim about the shipped M1.5 binary. Paired comparison requires the snapshot. Default candidate tests work without it.

## How to read the tests

| Test | Assertions | Boundary |
| --- | --- | --- |
| [regression.py](../../tests/headless/regression.py) | TLS, pairing, cookie and token persistence, invalid origin, duplicates, competing IDs, two in-flight slots, interrupted upload, process kill, missing reply, write failures, collision-safe saves, image sizes, history, damaged originals, observer exception and address change | Controlled loopback and synthetic faults. No physical router or real disk exhaustion. |
| [checks.py](../../tests/headless/checks.py) | Alias lease, credential restoration, Windows rename code, failed export, CMYK and greyscale JPEG, palette, bitonal, grey, grey-alpha and RGBA PNG, EXIF transforms, malformed and oversized optional profiles | Compares thumbnail and full decoded pixels independently of clipboard publication. |
| [stress.py](../../tests/headless/stress.py) | Preparation cancellation and native block release, eight concurrent clients with back-off, eight saves of one name, malformed metadata, held original and device file, log cap and shutdown with unfinished body | Uses test-only reflection to observe completion and SafeHandle closure. No product instrumentation or clipboard action. |
| [sender.py](../../tests/headless/sender.py) | One virtual camera, offline reload with a draft, malformed acknowledgement, lost reply after commit, cache contents, stale drafts and renamed PC | Injected IndexedDB changes reproduce the same state changes as another tab. |
| [recovery.py](../../tests/headless/recovery.py) | Real 503 and 409 responses, lost reply after commit, refusing a damaged copy, restoration and same-ID retry, two open browser tabs and six layout checks | Synthetic camera. Text enlargement uses a 200% root font. The checks cover touch dimensions, horizontal overflow and control overlap. |
| [migration.py](../../tests/headless/migration.py) | Same HTTPS origin, identity, device file, drafts, service-worker versions, active JS and script hash across M1.5 → RC1 → M1.5. Checks keyboard, focus indicator, Undo and reduced motion in the browser. | Explicit worker updates and reloads. No claim about automatic update timing in Safari or Windows shell registration. |

The image fixtures have asymmetric corner markers and seeded texture. Orientation tests compare against Pillow’s independent EXIF transformation. JPEG and PNG previews must match the oriented dimensions and keep worst mean per-channel error under 9 levels on a 0–255 scale. Full-resolution copy input must match dimensions with worst mean per-channel error under 2. Save comparisons require exact original bytes. The tests exercise alpha retention, not wide-gamut colour fidelity. A synthetic 24 MiB PNG includes a valid private ancillary chunk. The over-limit request sends a declared size and waits for the server response before sending an oversized body. A client that streams immediately can see an early TLS close instead of the HTTP error.

## Measurement protocol

[bench.py](../../tests/headless/bench.py) and the [C# host](../../tests/headless/Program.cs) time Release receiver work. Baseline and candidate use the same host, seeded inputs and measurement boundaries. The timing order for the reported block is B4, C4, C5, B5, B6, C6. Trials 1–3 were an earlier development block before the PNG orientation reader and additional state checks. They are excluded from the combined comparison. Trial IDs and identical input SHA-256 values are checked before aggregation. An invalid optional metadata fallback was tightened after the timed block. None of the benchmark inputs contains that malformed field.

- **Startup** spans starting the .NET child to its ready reply after Kestrel binds. Fresh profiles include RSA generation, DPAPI and test root-file creation. Existing profiles include reading their TLS bundle. The first authenticated GET verifies readiness separately. This omits self-extraction, Windows shell registration and UI creation.
- **Idle** follows an authenticated request. Each worker waits 20 seconds between process samples. CPU is processor time divided by elapsed time as a percentage of one logical core. Windows processor-time resolution, JIT work, timers and the sample itself matter at these low values. The worker has no status polling from a phone.
- **Image operations** use Stopwatch on warmed inputs. The standalone thumbnail reads from an already decoded full bitmap and flushes a PNG. Copy decode includes the candidate’s extra digest check. Buffer construction measures both formats but omits publication. Receive preparation measures each version’s own path separately. The older path explicitly mirrors its inline Inspect, Decode and Thumbnail sequence. Native image allocations are outside .NET’s managed allocation counter.
- **Transfers** measure elapsed time from client send through client-side digest and receipt verification. Warm sequential requests share a connection and use independent IDs. Counters include server overhead, including a small sample cost. They exclude client allocations. The 160-request bursts restart the worker and warm it ten times. A separate 1,000-request run uses six alternating fixtures after 12 warm-ups and samples every 100 transfers. No forced collections occur between those batches. One small test queue retains each claimed key throughout a run. It is included in the memory figures.
- **Memory** distinguishes private committed bytes from resident working set and managed allocation traffic from retained heap. “After GC” follows forced collections and finalizers for diagnosis. The product does not force these collections. Peak working set is process-wide. The warm/release stress case takes a timed sample four seconds after 12 cycles. Independent lifetime checks observe task completion and both native handles directly.
- **Statistics** aggregate medians and nearest-rank p95 of all timed observations in the three trial pairs. Small p95 samples are sensitive to a single stall. The 1,000-request series and 12-dismissal stress runs are single comparisons. They are evidence of behaviour under these inputs, not a statistical guarantee. The [generated measurements](evidence/measurements.md) link the full raw values.

## Manual acceptance still required

Use a dedicated interactive Windows VM or disposable desktop account with an isolated network and test data. Do not use unattended desktop scripts on someone’s active session. Exercise popup and native fallback separately, notification restrictions, high contrast, lock/unlock, multiple DPI settings, physical click-through to an image-capable app and immediate Ctrl+V. Hold a Save while a new item arrives and confirm selection and arrows. Use Narrator to check updated success names. Repeat with reduced motion. Test the packaged executable after extraction and use the original version at the same address to verify rollback.

On the iPhone 11, use a separate test pairing. Verify camera access and return from suspension, visual fit, EXIF and retake, offline retry, one Windows alert, foreground paste, saved bytes and pending-shot survival after update. Confirm the OS and Safari environment before reporting results. Keep the owner’s known working origin intact.
