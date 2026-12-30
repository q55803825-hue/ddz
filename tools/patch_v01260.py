from pathlib import Path
import sys
root = Path(sys.argv[1])
base = root / 'app/src/main/java/com/example/doudizhucounter'
capture = base / 'CaptureService.kt'
s = capture.read_text(encoding='utf-8')
old = '''    private fun pairSuitsToRanks(ranks: List<RankDetection>, suits: List<SuitDetection>, zoneWidth: Int): List<String> {
        if (ranks.isEmpty() || ranks.size != suits.size) return emptyList()
        val orderedRanks = ranks.sortedBy { it.centerX }
        val orderedSuits = suits.sortedBy { it.centerX }
        if (orderedRanks.zipWithNext().any { it.second.centerX <= it.first.centerX }) return emptyList()
        if (orderedSuits.zipWithNext().any { it.second.centerX <= it.first.centerX }) return emptyList()
        val maxOffset = maxOf((zoneWidth * 0.24f).toInt(), (zoneWidth / (ranks.size + 1f) * 0.95f).toInt())
        for (i in orderedRanks.indices) {
            if (kotlin.math.abs(orderedRanks[i].centerX - orderedSuits[i].centerX) > maxOffset) return emptyList()
        }
        return orderedSuits.map { it.suit }
    }
'''
new = '''    private fun pairSuitsToRanks(ranks: List<RankDetection>, suits: List<SuitDetection>, zoneWidth: Int): List<String> {
        // Keep one suit slot per rank, but allow individual suit OCR misses.
        // A missed unrelated card must not cancel a valid bottom-card match.
        if (ranks.isEmpty()) return emptyList()
        val orderedRanks = ranks.sortedBy { it.centerX }
        val orderedSuits = suits.sortedBy { it.centerX }
        val nearestRankGap = orderedRanks.zipWithNext().map { (a, b) -> b.centerX - a.centerX }
            .filter { it > 0 }.minOrNull()
        val maxOffset = if (nearestRankGap == null) {
            (zoneWidth * 0.08f).toInt().coerceAtLeast(8)
        } else {
            minOf((zoneWidth * 0.10f).toInt(), (nearestRankGap * 0.45f).toInt()).coerceAtLeast(8)
        }
        val unused = orderedSuits.toMutableList()
        return orderedRanks.map { rank ->
            val nearest = unused.minByOrNull { kotlin.math.abs(it.centerX - rank.centerX) }
            if (nearest != null && kotlin.math.abs(nearest.centerX - rank.centerX) <= maxOffset) {
                unused.remove(nearest)
                nearest.suit
            } else ""
        }
    }
'''
if old not in s:
    raise SystemExit('pairSuitsToRanks old implementation not found')
s = s.replace(old, new, 1)
capture.write_text(s, encoding='utf-8')

counter = base / 'CardCounter.kt'
c = counter.read_text(encoding='utf-8')
old2 = '''        if (detectedSuits.size == ranks.size) {
            ranks.forEachIndexed { index, rank ->
                val suit = detectedSuits[index]
                val trackedIndex = trackedBottomCards.indexOfFirst { it.rank == rank && it.suit == suit }
                if (trackedIndex >= 0) {
                    highlighted.add(index)
                    trackedBottomCards = trackedBottomCards.toMutableList().also { it.removeAt(trackedIndex) }
                }
            }
        }
'''
new2 = '''        if (detectedSuits.size == ranks.size) {
            ranks.forEachIndexed { index, rank ->
                val suit = detectedSuits[index]
                // An empty suit means this glyph was not confidently recognized.
                // Check other cards in this play independently; never guess a suit.
                if (suit.isNotEmpty()) {
                    val trackedIndex = trackedBottomCards.indexOfFirst { it.rank == rank && it.suit == suit }
                    if (trackedIndex >= 0) {
                        highlighted.add(index)
                        trackedBottomCards = trackedBottomCards.toMutableList().also { it.removeAt(trackedIndex) }
                    }
                }
            }
        }
'''
if old2 not in c:
    raise SystemExit('CardCounter suit-match block not found')
c = c.replace(old2, new2, 1)
counter.write_text(c, encoding='utf-8')

# Existing cards are removed from the delta by rank occurrence. A temporary
# suit OCR miss on an existing card must not invalidate a newly played card.
old3 = '''        now.forEachIndexed { i, rank ->
            val suit = nowSuits.getOrNull(i)
            val oldIndex = oldPairs.indexOfFirst { it.first == rank && it.second == suit }
            if (oldIndex >= 0) oldPairs.removeAt(oldIndex) else if (suit != null) result.add(suit)
        }
'''
new3 = '''        now.forEachIndexed { i, rank ->
            val suit = nowSuits.getOrNull(i).orEmpty()
            val oldIndex = oldPairs.indexOfFirst { it.first == rank }
            if (oldIndex >= 0) oldPairs.removeAt(oldIndex) else result.add(suit)
        }
'''
if old3 not in s:
    raise SystemExit('suitsForDelta old implementation not found')
s = s.replace(old3, new3, 1)
capture.write_text(s, encoding='utf-8')

gradle = root / 'app/build.gradle.kts'
g = gradle.read_text(encoding='utf-8')
if 'versionName = "0.12.59"' not in g or 'versionCode = 166' not in g:
    raise SystemExit('Unexpected baseline version')
g = g.replace('versionName = "0.12.59"', 'versionName = "0.12.60"', 1).replace('versionCode = 166', 'versionCode = 167', 1)
gradle.write_text(g, encoding='utf-8')
main = base / 'MainActivity.kt'
m = main.read_text(encoding='utf-8')
if '0.12.59' not in m:
    raise SystemExit('MainActivity version label not found')
main.write_text(m.replace('0.12.59', '0.12.60', 1), encoding='utf-8')

assert 'return orderedRanks.map { rank ->' in s
assert 'else ""' in s
assert 'if (suit.isNotEmpty())' in c
assert 'it.rank == rank && it.suit == suit' in c
print('Patched v0.12.60: partial per-card suit pairing; exact rank+suit only.')

# Trigger v0.12.60 build after adding the dedicated workflow.
