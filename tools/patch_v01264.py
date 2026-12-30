from pathlib import Path
import sys

root = Path(sys.argv[1])
base = root / "app/src/main/java/com/example/doudizhucounter"
capture = base / "CaptureService.kt"
recognizer = base / "CardImageRecognizer.kt"
gradle = root / "app/build.gradle.kts"
main = base / "MainActivity.kt"

s = capture.read_text(encoding="utf-8")
old = '''            val upperSuits = if (upperNeedsSuit) pairSuitsToRanks(upperAllDetections,
                imageRecognizer.recognizeSuitsWithPositions(zones[0].second), zones[0].second.width) else List(upperNow.size) { "" }
            val lowerSuits = if (lowerNeedsSuit) pairSuitsToRanks(lowerAllDetections,
                imageRecognizer.recognizeSuitsWithPositions(zones[1].second), zones[1].second.width) else List(lowerNow.size) { "" }
'''
new = '''            // Rank-first pipeline: only after a bottom-rank candidate is confirmed,
            // inspect the narrow card column directly below that exact rank glyph.
            // This prevents a neighboring card's suit from being paired by proximity.
            val upperSuits = if (upperNeedsSuit) recognizeSuitsBelowRanks(zones[0].second, upperAllDetections, upperNow, trackedRanks) else List(upperNow.size) { "" }
            val lowerSuits = if (lowerNeedsSuit) recognizeSuitsBelowRanks(zones[1].second, lowerAllDetections, lowerNow, trackedRanks) else List(lowerNow.size) { "" }
'''
if old not in s: raise SystemExit("global suit scan block not found")
s = s.replace(old, new, 1)
anchor = '''    /** Pair each detected suit glyph with the rank on the same card using X position.
     * If counts, order, or distance are ambiguous, return no suits (never guess). */
    private fun pairSuitsToRanks(ranks: List<RankDetection>, suits: List<SuitDetection>, zoneWidth: Int): List<String> {
'''
if anchor not in s: raise SystemExit("suit pairing helper anchor missing")
new_helper = '''    /**
     * For each confirmed ordinary rank that can match a tracked bottom card,
     * scan only the vertical strip immediately below that rank. Results remain
     * aligned to the complete left-to-right rank list; jokers/non-candidates stay blank.
     */
    private fun recognizeSuitsBelowRanks(
        zone: Bitmap,
        ranks: List<RankDetection>,
        rankValues: List<String>,
        trackedRanks: Set<String>
    ): List<String> {
        if (ranks.isEmpty() || ranks.size != rankValues.size) return List(rankValues.size) { "" }
        val ordered = ranks.sortedBy { it.centerX }
        return ordered.mapIndexed { index, rank ->
            if (rank.rank == "大" || rank.rank == "小" || rank.rank !in trackedRanks) return@mapIndexed ""
            val leftGap = if (index > 0) rank.centerX - ordered[index - 1].centerX else Int.MAX_VALUE
            val rightGap = if (index < ordered.lastIndex) ordered[index + 1].centerX - rank.centerX else Int.MAX_VALUE
            val nearestGap = minOf(leftGap, rightGap)
            val halfWidth = if (nearestGap == Int.MAX_VALUE) (zone.width * 0.055f).toInt().coerceAtLeast(8)
                else (nearestGap * 0.38f).toInt().coerceAtLeast(7)
            imageRecognizer.recognizeSuitBelowRank(zone, rank.centerX, halfWidth).orEmpty()
        }
    }

'''
s = s.replace(anchor, new_helper + anchor, 1)
capture.write_text(s, encoding="utf-8")

r = recognizer.read_text(encoding="utf-8")
anchor = '''    fun recognizeSuits(source: Bitmap): List<String> = recognizeSuitsWithPositions(source).map { it.suit }

'''
if anchor not in r: raise SystemExit("recognize suits insertion anchor missing")
method = '''    /**
     * Recognize a suit only in the narrow column below one already-recognized rank.
     * The crop is tied to that rank's horizontal center, not to the whole play zone.
     * Ambiguous/multiple suit components are rejected rather than assigned by guess.
     */
    fun recognizeSuitBelowRank(source: Bitmap, rankCenterX: Int, halfWidth: Int): String? {
        if (source.width < 2 || source.height < 2) return null
        val left = (rankCenterX - halfWidth.coerceAtLeast(4)).coerceIn(0, source.width - 1)
        val right = (rankCenterX + halfWidth.coerceAtLeast(4)).coerceIn(left + 1, source.width)
        val top = (source.height * 0.24f).toInt().coerceIn(0, source.height - 1)
        val bottom = (source.height * 0.86f).toInt().coerceIn(top + 1, source.height)
        val strip = Bitmap.createBitmap(source, left, top, right - left, bottom - top)
        return try {
            val found = recognizeSuitsWithPositions(strip, 0.06f, 0.58f)
            if (found.size == 1) found.single().suit else null
        } finally {
            strip.recycle()
        }
    }

'''
r = r.replace(anchor, anchor + method, 1)
recognizer.write_text(r, encoding="utf-8")

g = gradle.read_text(encoding="utf-8")
if 'versionName = "0.12.63"' not in g or 'versionCode = 170' not in g:
    raise SystemExit("Unexpected v0.12.63 build baseline")
g = g.replace('versionName = "0.12.63"', 'versionName = "0.12.64"', 1)
g = g.replace('versionCode = 170', 'versionCode = 171', 1)
gradle.write_text(g, encoding="utf-8")

m = main.read_text(encoding="utf-8")
if "0.12.63" not in m: raise SystemExit("MainActivity version label missing")
main.write_text(m.replace("0.12.63", "0.12.64", 1), encoding="utf-8")

assert "recognizeSuitsBelowRanks" in s
assert "recognizeSuitBelowRank" in r
print("Patched v0.12.64: opponent suit OCR runs only below each confirmed tracked-rank position; own-hand OCR unchanged.")

# trigger v0.12.64 build after workflow registration
