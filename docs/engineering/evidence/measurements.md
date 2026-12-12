# Measured results

Generated from recorded values by [summarize.py](../../../tests/headless/summarize.py). See the [test method](../tests.md) for scope and limitations. B is the M1.5 source snapshot. C is the RC1 source. Times are milliseconds unless marked. Changes are C relative to B. A positive change indicates a higher reading. MiB is 1,048,576 bytes.

## Start and idle

Median of three fresh profiles, 15 restarts and three 20-second idle windows per version. The idle readings are snapshots at the end of each window. CPU uses the difference in processor time across the window.

| Measurement | B | C | Change |
| --- | ---: | ---: | ---: |
| New profile and certificate, ms | 949.76 | 808.19 | -14.9% |
| Existing profile, ms | 444.04 | 407.95 | -8.1% |
| Existing profile p95, ms | 503.01 | 505.98 | +0.6% |
| CPU, % of one logical processor | 0.23 | 0.16 | -33.3% |
| Working set, MiB | 54.70 | 55.06 | +0.7% |
| Private, MiB | 15.06 | 15.23 | +1.1% |
| Process handles | 557.00 | 556.00 | -0.2% |
| Threads | 20.00 | 20.00 | +0.0% |

## Real HTTPS transfers and history

Pooled timed observations from three runs. The tail uses nearest-rank p95. Each POST includes client hashing, loopback HTTPS, staging, verification, decoder work, durable writes and the response. The history scan reads receipt metadata only.

| Measurement | n each | B median | C median | Change | B p95 | C p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1280 × 960 RGBA PNG | 48 | 79.01 | 77.46 | -2.0% | 99.78 | 97.81 |
| 1920 × 1080 JPEG | 48 | 61.17 | 58.02 | -5.2% | 75.72 | 74.55 |
| 4032 × 3024 JPEG, EXIF 6 | 27 | 269.47 | 233.46 | -13.4% | 287.66 | 258.24 |
| 1080p JPEG steady series | 480 | 63.65 | 60.51 | -4.9% | 76.63 | 68.41 |
| Read 214 receipts | 54 | 42.91 | 44.54 | +3.8% | 47.48 | 49.58 |

### Receiver managed allocation in bytes per completed request

| Input and encoded bytes | B | C | Change |
| --- | ---: | ---: | ---: |
| 1280 × 960 RGBA PNG (2,281,841) | 2,446,146 | 101,511 | -95.9% |
| 1920 × 1080 JPEG (768,442) | 922,234 | 86,712 | -90.6% |
| 4032 × 3024 JPEG, EXIF 6 (4,480,859) | 4,639,407 | 94,132 | -98.0% |

## Image operations

Receive preparation includes the preflight, oriented decode and thumbnail on the corresponding production path. The other rows measure the full-resolution copy path and an isolated thumbnail from that bitmap. Do not add them to the receive time. Buffer preparation creates both output formats without clipboard publication.

| Operation | n each | B median | C median | Change | B p95 | C p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1280 × 960 RGBA PNG · receive preparation | 27 | 44.69 | 36.53 | -18.3% | 457.17 | 47.21 |
| 1280 × 960 RGBA PNG · copy decode | 27 | 22.81 | 27.85 | +22.1% | 25.65 | 30.23 |
| 1280 × 960 RGBA PNG · thumbnail alone | 27 | 16.50 | 16.10 | -2.4% | 471.04 | 19.33 |
| 1280 × 960 RGBA PNG · PNG + DIB buffers | 27 | 103.35 | 109.14 | +5.6% | 128.95 | 137.66 |
| 1920 × 1080 JPEG · receive preparation | 27 | 34.18 | 30.67 | -10.2% | 44.41 | 37.65 |
| 1920 × 1080 JPEG · copy decode | 27 | 15.65 | 17.95 | +14.7% | 19.19 | 20.58 |
| 1920 × 1080 JPEG · thumbnail alone | 27 | 17.94 | 18.14 | +1.2% | 21.99 | 23.83 |
| 1920 × 1080 JPEG · PNG + DIB buffers | 27 | 169.38 | 170.40 | +0.6% | 212.76 | 219.57 |
| 4032 × 3024 JPEG, EXIF 6 · receive preparation | 18 | 228.35 | 187.32 | -18.0% | 350.18 | 203.31 |
| 4032 × 3024 JPEG, EXIF 6 · copy decode | 18 | 143.95 | 143.59 | -0.2% | 176.52 | 168.22 |
| 4032 × 3024 JPEG, EXIF 6 · thumbnail alone | 18 | 82.33 | 76.09 | -7.6% | 101.90 | 87.68 |
| 4032 × 3024 JPEG, EXIF 6 · PNG + DIB buffers | 18 | 1164.59 | 1108.35 | -4.8% | 1411.53 | 1233.13 |

## Repeated work

Independent 160-request 1080p bursts with one warmed worker per run. Each cell is the median of three runs. No forced collections between start and rest. After GC is a diagnostic sample after two forced collections.

| Measurement | B | C |
| --- | ---: | ---: |
| Private MiB · start | 22.12 | 21.65 |
| Private MiB · rest | 25.46 | 34.53 |
| Private MiB · after GC | 21.96 | 31.67 |
| Working set MiB · start | 67.43 | 66.98 |
| Working set MiB · rest | 76.27 | 85.27 |
| Working set MiB · after GC | 72.22 | 81.89 |
| Managed heap MiB · start | 2.01 | 2.10 |
| Managed heap MiB · rest | 6.53 | 8.19 |
| Managed heap MiB · after GC | 2.21 | 2.47 |
| Process handles · start | 578.00 | 579.00 |
| Process handles · rest | 593.00 | 595.00 |
| Process handles · after GC | 593.00 | 595.00 |
| GDI handles · start | 3.00 | 3.00 |
| GDI handles · rest | 3.00 | 3.00 |
| GDI handles · after GC | 3.00 | 3.00 |
| Managed allocation MiB | 140.96 | 13.60 |
| Gen 2 collections | 31.00 | 0.00 |
| Receiver CPU ms | 9,687.50 | 8,906.25 |
| Peak working set MiB | 105.78 | 99.29 |

### 1,000 mixed transfers per build

One independent run per build. Twelve warm-ups precede 334 PNGs and 666 JPEGs. Each build recorded 1,012 receipts, 1,012 unique arrival claims and zero remaining staging directories. Each row below is a sample of the same process, in order.

![Private memory rises initially and settles around 28 MiB for RC1, with no sustained climb in the second half.](memory.svg)

| At | B private MiB | C private MiB | B working MiB | C working MiB | B handles | C handles | B GDI | C GDI |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Warm | 22.70 | 22.61 | 67.74 | 69.76 | 589 | 590 | 3 | 3 |
| 100 | 29.50 | 32.99 | 80.58 | 83.98 | 598 | 608 | 3 | 3 |
| 200 | 29.64 | 35.43 | 81.21 | 87.64 | 598 | 608 | 3 | 3 |
| 300 | 23.66 | 27.40 | 75.39 | 79.55 | 605 | 615 | 3 | 3 |
| 400 | 26.78 | 27.53 | 79.23 | 79.70 | 605 | 615 | 3 | 3 |
| 500 | 24.84 | 28.65 | 77.01 | 80.15 | 605 | 615 | 3 | 3 |
| 600 | 23.50 | 29.50 | 75.64 | 80.84 | 605 | 612 | 3 | 3 |
| 700 | 26.83 | 28.77 | 79.45 | 79.91 | 605 | 612 | 3 | 3 |
| 800 | 24.77 | 27.82 | 77.13 | 79.97 | 605 | 609 | 3 | 3 |
| 900 | 23.32 | 27.64 | 75.29 | 80.01 | 602 | 612 | 3 | 3 |
| 1000 | 25.86 | 27.89 | 78.16 | 80.31 | 605 | 612 | 3 | 3 |
| 4 s rest | 25.14 | 27.85 | 77.83 | 80.31 | 605 | 609 | 3 | 3 |
| After GC | 21.83 | 27.74 | 74.52 | 80.22 | 605 | 606 | 3 | 3 |

| Measurement | B | C | Change |
| --- | ---: | ---: | ---: |
| Managed allocation MiB | 719.03 | 82.81 | -88.5% |
| Gen 2 collections | 166.00 | 0.00 | -100.0% |
| Process CPU ms | 29,625.00 | 30,562.50 | +3.2% |
| Retained managed heap MiB | 2.67 | 3.08 | +15.1% |
| Private bytes after GC, MiB | 21.83 | 27.74 | +27.1% |
| Peak working set MiB | 95.93 | 94.34 | -1.7% |
| First history scan with 1,012 items, ms | 213.01 | 299.52 | +40.6% |

### Rapidly dismissed preparation

Twelve warm-and-release cycles on one 1600 × 1200 JPEG, separated by about 25 ms with four seconds to settle. One process per version. This is a stress scenario. No banner is opened and no clipboard data is published.

| Measurement | B | C | Change |
| --- | ---: | ---: | ---: |
| Process CPU ms | 2,484.38 | 562.50 | -77.4% |
| Process peak working set MiB | 206.95 | 112.27 | -45.8% |

## Raw trials

[bench-before-4](bench-before-4.json) · [bench-before-5](bench-before-5.json) · [bench-before-6](bench-before-6.json) · [soak-before](soak-before.json) · [warm-before](warm-before.json)

[bench-after-4](bench-after-4.json) · [bench-after-5](bench-after-5.json) · [bench-after-6](bench-after-6.json) · [soak-after](soak-after.json) · [warm-after](warm-after.json)
