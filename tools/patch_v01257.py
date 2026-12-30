from pathlib import Path
import sys
root = Path(sys.argv[1])
base = root / 'app/src/main/java/com/example/doudizhucounter'
cap = base / 'CaptureService.kt'
s = cap.read_text()
start = s.index('            if (bottomScanPerformed) {')
end_marker = '            val bottomNow = cachedBottomRanks\n            val bottomSuits = cachedBottomSuits'
end = s.index(end_marker, start) + len(end_marker)
new = '''            if (bottomScanPerformed) {
                lastBottomScanAtUptimeMs = nowMs
                // Always watch the three-card back image, even after OCR has completed.
                // This is what lets the next deal start without repeatedly OCR-scanning
                // already-confirmed face-up cards.
                val bottomZone = crop(full, 0.125f, 0.018f, 0.215f, 0.155f)
                cachedBottomBackVisible = detectThreeBottomCardsFaceDown(bottomZone, emptyList())
                bottomZone.recycle()

                if (cachedBottomBackVisible) {
                    bottomBackStableFrames++
                    if (!bottomBackLatched) {
                        resetForNewDealAtBidding()
                        bottomBackLatched = true
                    }
                    // A fresh face-down set means the prior deal's bottom-card result
                    // must not leak into the next round.
                    bottomRecognitionPending = false
                    cachedBottomDetections = emptyList()
                    cachedBottomRanks = emptyList()
                    cachedBottomSuits = emptyList()
                } else {
                    bottomBackStableFrames = 0
                    if (bottomBackLatched) {
                        // The backs have turned face-up: clear the previous
                        // bottom-card log, then begin exactly one recognition cycle.
                        counter.reset()
                        previous.clear(); previousSuits.clear()
                        ownCandidate = emptyList(); ownStable = 0; deductedOwnRanks = emptyList()
                        ownEmptyFrameCount = 0; cachedOwnRanks = emptyList(); lastOwnScanAtUptimeMs = 0L
                        ignoreOpponentUntilClear = false; manualResetClearFrames = 0
                        bottomBackLatched = false
                        getSharedPreferences("own_hand_debug", MODE_PRIVATE).edit().putString("lines", "").apply()
                        loggedBottomCards.clear()
                        lastBottomProgressMessage = ""
                        bottomRecognitionPending = true
                        cachedBottomDetections = emptyList()
                        cachedBottomRanks = emptyList()
                        cachedBottomSuits = emptyList()
                    }

                    // Retry only while this deal is pending. Once all six fields
                    // (3 ranks + 3 suits) are present, stop OCR until the next backs.
                    if (bottomRecognitionPending) {
                        cachedBottomDetections = imageRecognizer.recognizeBottomCards(full)
                        val allConfirmed = cachedBottomDetections.size == 3 &&
                            cachedBottomDetections.all { it.rank != null && it.suit != null }
                        cachedBottomRanks = if (allConfirmed) cachedBottomDetections.sortedBy { it.slot }.map { it.rank!! } else emptyList()
                        cachedBottomSuits = if (allConfirmed) cachedBottomDetections.sortedBy { it.slot }.map { it.suit!! } else emptyList()
                        logBottomRecognitionProgress()
                        if (allConfirmed) {
                            counter.setTrackedBottomCards(cachedBottomDetections.sortedBy { it.slot }.map { TrackedBottomCard(it.rank!!, it.suit!!) })
                            bottomRecognitionPending = false
                            cardPanel?.post { refreshOverlay() }
                        } else {
                            counter.setTrackedBottomCards(emptyList())
                        }
                    }
                }
            }
            val bottomNow = cachedBottomRanks
            val bottomSuits = cachedBottomSuits'''
s = s[:start] + new + s[end:]
cap.write_text(s)
build = root / 'app/build.gradle.kts'
b = build.read_text()
if 'versionCode = 163' not in b or 'versionName = "0.12.56"' not in b:
    raise SystemExit('unexpected source version; refusing to patch')
b = b.replace('versionCode = 163', 'versionCode = 164', 1).replace('versionName = "0.12.56"', 'versionName = "0.12.57"', 1)
build.write_text(b)
main = base / 'MainActivity.kt'
m = main.read_text()
if '0.12.56' not in m:
    raise SystemExit('version label not found')
main.write_text(m.replace('0.12.56', '0.12.57', 1))
print('v0.12.57: bottom log clears on back-to-face-up; OCR retries only while pending; stops after all 3 ranks+suits confirmed; face-down watcher remains active.')
