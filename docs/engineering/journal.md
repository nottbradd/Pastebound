# 12 December 2026 · M1.5.1 engineering candidate

Reproduced a retry that could clear the phone’s only good copy after Windows lost or damaged its original. RC1 verifies stored bytes before acknowledging a duplicate, preserves the original TLS identity through address changes and keeps valid history available when a receipt is unreadable. Fixed stale-tab recovery and PNG orientation. Kept Oxblood & Opal and packaged RC1 separately.

All 53 candidate and round-trip checks passed in disposable profiles. Both versions accepted 1,000 mixed transfers. The 12 MP loopback median fell from 269 to 233 ms, with 98% less managed allocation per transfer. RC1 retained more private memory after the long run and opened large histories more slowly.

Keep the existing release active until an isolated desktop and an iPhone 11 verify notification focus, immediate paste, recovery and rollback. Documented the [design system](oxblood-opal.md) and [M2 options](m2-feasibility.md). No native code was started. [Engineering report and evidence](report.md)
