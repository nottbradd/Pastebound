## 12 December 2026 · Pastebound M1.5

Implemented Oxblood & Opal in the Safari Viewfinder and Windows Recent photos. The new popup keeps the current document focused and queues incoming photos. Copy now publishes PNG and bitmap data together. This fixed a race where an immediate Ctrl+V could leave Paint blank. The tray retains native Windows notifications, a quiet mode, thumbnail privacy and reduced motion.

Verified the Paint flow, duplicate suppression, original-byte saves and M1 rollback with disposable profiles. A PNG transfer hit a temporary directory rename failure. Bounded retries passed a controlled contention test. The earlier M1 PNG failures remain unexplained.

The iPhone 11 capture and receipt were confirmed on M1. M1.5 still needs physical phone checks for reconnects and interrupted transfers. [Test evidence](acceptance.md)
