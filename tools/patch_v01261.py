from pathlib import Path
import sys
root = Path(sys.argv[1])
base = root / "app/src/main/java/com/example/doudizhucounter"
capture = base / "CaptureService.kt"
s = capture.read_text(encoding="utf-8")

old = '''            val upperOrdinary = upperRankDetections.map { it.rank }
            val upperNow = upperJokers.map { it.second } + upperOrdinary
'''
new = '''            val upperOrdinary = upperRankDetections.map { it.rank }
            // Merge joker and ordinary detections in physical left-to-right order.
            // Suit slots must have exactly the same order/count as the rank list.
            val upperAllDetections = (upperJokers.map { RankDetection(it.first.centerX(), it.second) } + upperRankDetections).sortedBy { it.centerX }
            val upperNow = upperAllDetections.map { it.rank }
'''
if old not in s: raise SystemExit("upper rank merge anchor missing")
s = s.replace(old, new, 1)

old = '''            val lowerOrdinary = lowerRankDetections.map { it.rank }
            val lowerNow = lowerJokers.map { it.second } + lowerOrdinary
'''
new = '''            val lowerOrdinary = lowerRankDetections.map { it.rank }
            val lowerAllDetections = (lowerJokers.map { RankDetection(it.first.centerX(), it.second) } + lowerRankDetections).sortedBy { it.centerX }
            val lowerNow = lowerAllDetections.map { it.rank }
'''
if old not in s: raise SystemExit("lower rank merge anchor missing")
s = s.replace(old, new, 1)

old = '''            val upperSuits = if (upperNeedsSuit) pairSuitsToRanks(upperRankDetections,
                imageRecognizer.recognizeSuitsWithPositions(zones[0].second), zones[0].second.width) else emptyList()
            val lowerSuits = if (lowerNeedsSuit) pairSuitsToRanks(lowerRankDetections,
                imageRecognizer.recognizeSuitsWithPositions(zones[1].second), zones[1].second.width) else emptyList()
'''
new = '''            val upperSuits = if (upperNeedsSuit) pairSuitsToRanks(upperAllDetections,
                imageRecognizer.recognizeSuitsWithPositions(zones[0].second), zones[0].second.width) else List(upperNow.size) { "" }
            val lowerSuits = if (lowerNeedsSuit) pairSuitsToRanks(lowerAllDetections,
                imageRecognizer.recognizeSuitsWithPositions(zones[1].second), zones[1].second.width) else List(lowerNow.size) { "" }
'''
if old not in s: raise SystemExit("suit mapping call anchor missing")
s = s.replace(old, new, 1)

start = s.index("    private fun pairSuitsToRanks(")
end = s.index("\n    private fun suitsForDelta(", start)
newfun = '''    private fun pairSuitsToRanks(ranks: List<RankDetection>, suits: List<SuitDetection>, zoneWidth: Int): List<String> {
        // Compare every detected card independently by horizontal position.
        // Missing suit OCR on one card leaves only that card blank; other cards
        // still retain their own suit for exact bottom-card comparison.
        if (ranks.isEmpty()) return emptyList()
        val orderedRanks = ranks.sortedBy { it.centerX }
        val orderedSuits = suits.sortedBy { it.centerX }
        val gaps = orderedRanks.zipWithNext().map { (a, b) -> b.centerX - a.centerX }.filter { it > 0 }
        val nearestGap = gaps.minOrNull()
        val maxOffset = if (nearestGap == null) {
            (zoneWidth * 0.16f).toInt().coerceAtLeast(10)
        } else {
            minOf((zoneWidth * 0.18f).toInt(), (nearestGap * 0.58f).toInt()).coerceAtLeast(10)
        }
        val unused = orderedSuits.toMutableList()
        return orderedRanks.map { rank ->
            if (rank.rank == "大" || rank.rank == "小") return@map ""
            val nearest = unused.minByOrNull { kotlin.math.abs(it.centerX - rank.centerX) }
            if (nearest != null && kotlin.math.abs(nearest.centerX - rank.centerX) <= maxOffset) {
                unused.remove(nearest)
                nearest.suit
            } else ""
        }
    }
'''
s = s[:start] + newfun + s[end:]

old = '''        now.forEachIndexed { i, rank ->
            val suit = nowSuits.getOrNull(i).orEmpty()
            val oldIndex = oldPairs.indexOfFirst { it.first == rank }
            if (oldIndex >= 0) oldPairs.removeAt(oldIndex) else result.add(suit)
        }
'''
new = '''        now.forEachIndexed { i, rank ->
            val suit = nowSuits.getOrNull(i).orEmpty()
            // Prefer physical identity when both rank and suit are known.
            // If current suit OCR missed, fall back to rank only for delta tracking.
            val oldIndex = if (suit.isNotEmpty()) {
                oldPairs.indexOfFirst { it.first == rank && it.second == suit }
                    .takeIf { it >= 0 } ?: oldPairs.indexOfFirst { it.first == rank }
            } else oldPairs.indexOfFirst { it.first == rank }
            if (oldIndex >= 0) oldPairs.removeAt(oldIndex) else result.add(suit)
        }
'''
if old not in s: raise SystemExit("suitsForDelta loop anchor missing")
s = s.replace(old, new, 1)
capture.write_text(s, encoding="utf-8")

gradle = root / "app/build.gradle.kts"
g = gradle.read_text(encoding="utf-8")
if 'versionName = "0.12.60"' not in g or "versionCode = 167" not in g:
    raise SystemExit("Unexpected v0.12.60 baseline")
g = g.replace('versionName = "0.12.60"', 'versionName = "0.12.61"', 1).replace("versionCode = 167", "versionCode = 168", 1)
gradle.write_text(g, encoding="utf-8")
main = base / "MainActivity.kt"
m = main.read_text(encoding="utf-8")
if "0.12.60" not in m: raise SystemExit("MainActivity version label missing")
main.write_text(m.replace("0.12.60", "0.12.61", 1), encoding="utf-8")

assert "upperAllDetections" in s and "lowerAllDetections" in s
assert "List(upperNow.size) { \"\" }" in s
assert 'rank.rank == "大" || rank.rank == "小"' in s
assert 'it.first == rank && it.second == suit' in s
print("Patched v0.12.61: rank/suit are aligned per physical card, left-to-right, including joker placeholders.")

# Trigger v0.12.61 build after adding its workflow.
