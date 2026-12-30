from pathlib import Path
import sys

root=Path(sys.argv[1])
base=root/'app/src/main/java/com/example/doudizhucounter'

# Add a dedicated per-card OCR path; it never scans the surrounding dark frame.
rec=base/'CardImageRecognizer.kt'
s=rec.read_text()
needle='data class SuitDetection(val centerX: Int, val suit: String)\n'
if needle not in s: raise SystemExit('SuitDetection declaration not found')
s=s.replace(needle, needle+'data class BottomCardDetection(val slot: Int, val rank: String?, val suit: String?, val rankConfidence: Float = 0f)\n',1)
method=r'''
    /**
     * Recognize each of the three mini bottom cards independently.
     * The fixed crops are calibrated from the user's 2048x930 gameplay screenshot.
     * They isolate rank and small suit pips, avoiding the dark frame that previously
     * connected into a giant component and caused every rank to be discarded.
     */
    fun recognizeBottomCards(full: Bitmap): List<BottomCardDetection> {
        if (full.width < 100 || full.height < 100) return emptyList()
        data class Slot(val rank: FloatArray, val suit: FloatArray)
        val slots = listOf(
            Slot(floatArrayOf(278f/2048f,34f/930f,305f/2048f,64f/930f),
                 floatArrayOf(282f/2048f,64f/930f,300f/2048f,82f/930f)),
            Slot(floatArrayOf(311f/2048f,34f/930f,337f/2048f,64f/930f),
                 floatArrayOf(313f/2048f,64f/930f,332f/2048f,82f/930f)),
            Slot(floatArrayOf(340f/2048f,34f/930f,370f/2048f,65f/930f),
                 floatArrayOf(343f/2048f,66f/930f,365f/2048f,84f/930f))
        )
        fun cropBox(box: FloatArray): Bitmap {
            val left=(full.width*box[0]).toInt().coerceIn(0,full.width-1)
            val top=(full.height*box[1]).toInt().coerceIn(0,full.height-1)
            val right=(full.width*box[2]).toInt().coerceIn(left+1,full.width)
            val bottom=(full.height*box[3]).toInt().coerceIn(top+1,full.height)
            return Bitmap.createBitmap(full,left,top,right-left,bottom-top)
        }
        return slots.mapIndexed { index, slot ->
            val rankBitmap=cropBox(slot.rank)
            val rankMatch=try { matcher.match(rankBitmap,0.52f,0.02f) } finally { rankBitmap.recycle() }
            val suitBitmap=cropBox(slot.suit)
            val suit=try { matcher.matchSuit(suitBitmap,0.01f,true) } finally { suitBitmap.recycle() }
            BottomCardDetection(index+1,rankMatch?.rank,suit,rankMatch?.confidence ?: 0f)
        }
    }

'''
anchor='    /** Match one fixed, letter-only opponent crop; ordinary ranks/artwork are rejected. */\n'
if anchor not in s: raise SystemExit('recognizer insertion anchor not found')
s=s.replace(anchor,method+anchor,1)
rec.write_text(s)

# For bottom mini cards, use ink colour to restrict suit matching to red or black pair.
matcher=base/'CardTemplateMatcher.kt'
s=matcher.read_text()
old='''    fun matchSuit(glyph: Bitmap): String? {
        if (suitTemplates.isEmpty() || glyph.width < 4 || glyph.height < 5) return null
        val candidate = normalize(glyph)
        if (candidate.pixels.count { it != 0 } < 8) return null
        val scores = suitTemplates.groupBy { it.suit }.mapValues { (_, variants) ->
            variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) }
        }.toList().sortedByDescending { it.second }
        val best = scores.firstOrNull() ?: return null
        val second = scores.getOrNull(1)?.second ?: 0f
        // Low-confidence or ambiguous symbols are left unclassified; callers then
        // refuse bottom-card highlighting rather than guessing a suit.
        if (best.second < 0.48f || best.second - second < 0.035f) return null
        return best.first
    }
'''
new='''    fun matchSuit(glyph: Bitmap, minMargin: Float = 0.035f, useColorFamily: Boolean = false): String? {
        if (suitTemplates.isEmpty() || glyph.width < 4 || glyph.height < 5) return null
        val candidate = normalize(glyph)
        if (candidate.pixels.count { it != 0 } < 8) return null
        val allowed = if (!useColorFamily) null else if (candidate.redRatio >= 0.45f)
            setOf("♥", "♦") else setOf("♠", "♣")
        val selected = if (allowed == null) suitTemplates else suitTemplates.filter { it.suit in allowed }
        val scores = selected.groupBy { it.suit }.mapValues { (_, variants) ->
            variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) }
        }.toList().sortedByDescending { it.second }
        val best = scores.firstOrNull() ?: return null
        val second = scores.getOrNull(1)?.second ?: 0f
        if (best.second < 0.42f || best.second - second < minMargin) return null
        return best.first
    }
'''
if old not in s: raise SystemExit('matchSuit implementation not found')
matcher.write_text(s.replace(old,new,1))

cap=base/'CaptureService.kt'
s=cap.read_text()
needle='    private var cachedBottomSuits: List<String> = emptyList()\n'
if needle not in s: raise SystemExit('cached suit field not found')
s=s.replace(needle,needle+'    private var cachedBottomDetections: List<BottomCardDetection> = emptyList()\n',1)

start=s.index('    private fun logBottomRecognitionProgress() {')
end=s.index('\n    override fun onCreate()',start)
logger='''    private fun logBottomRecognitionProgress() {
        val cards=cachedBottomDetections.sortedBy { it.slot }
        val detail=if(cards.isEmpty()) "未取得底牌图像" else cards.joinToString("；") { card ->
            "第" + card.slot + "张：点数" + (card.rank ?: "未识别") + "、花色" + (card.suit ?: "未识别")
        }
        val rankCount=cards.count { it.rank != null }
        val suitCount=cards.count { it.suit != null }
        val signature=detail + "|" + rankCount + "|" + suitCount
        if(signature != lastBottomProgressMessage) {
            bottomRecognitionLog("底牌逐张识别：" + detail + "（点数" + rankCount + "/3，花色" + suitCount + "/3）")
            lastBottomProgressMessage=signature
        }
        if(cards.size==3 && cards.all { it.rank != null && it.suit != null }) {
            cards.forEach { card ->
                val key=card.slot.toString() + "|" + card.rank + "|" + card.suit
                if(loggedBottomCards.add(key)) bottomRecognitionLog("识别出" + card.suit + card.rank)
            }
            bottomRecognitionLog("三张底牌点数与花色均已逐张确认")
        }
    }
'''
s=s[:start]+logger+s[end:]

old='''                val bottomRankDetections = imageRecognizer.recognizeWithPositions(
                    bottomZone, rankBandFraction = 0.32f, minConfidence = 0.52f,
                    minMargin = 0.02f, detectJokers = false
                )
                cachedBottomRanks = bottomRankDetections.map { it.rank }
                // 底牌小花色标记紧贴点数下方，旧版 0.34 的中心Y门槛把红桃/黑桃全部过滤掉。
                val bottomSuitDetections = imageRecognizer.recognizeSuitsWithPositions(bottomZone, minCenterYFraction = 0.18f, maxHeightFraction = 0.24f)
                cachedBottomSuits = pairSuitsToRanks(bottomRankDetections, bottomSuitDetections, bottomZone.width)
'''
new='''                // 三张底牌分别裁剪点数与小花色，不再把牌框/深色背景合并成一个识别区。
                cachedBottomDetections = imageRecognizer.recognizeBottomCards(full)
                val allConfirmed = cachedBottomDetections.size == 3 &&
                    cachedBottomDetections.all { it.rank != null && it.suit != null }
                cachedBottomRanks = if (allConfirmed) cachedBottomDetections.map { it.rank!! } else emptyList()
                cachedBottomSuits = if (allConfirmed) cachedBottomDetections.map { it.suit!! } else emptyList()
'''
if old not in s: raise SystemExit('old bottom rank/suit scan not found')
s=s.replace(old,new,1)
s=s.replace('counter.setTrackedBottomCards(cachedBottomRanks.zip(cachedBottomSuits).map { TrackedBottomCard(it.first, it.second) })',
            'counter.setTrackedBottomCards(cachedBottomDetections.sortedBy { it.slot }.map { TrackedBottomCard(it.rank!!, it.suit!!) })')
cap.write_text(s)

# Bump package and visible dashboard label.
gradle=root/'app/build.gradle.kts'
g=gradle.read_text()
if 'versionName = "0.12.52"' not in g or 'versionCode = 159' not in g:
    raise SystemExit('Unexpected base version')
g=g.replace('versionName = "0.12.52"','versionName = "0.12.53"',1).replace('versionCode = 159','versionCode = 160',1)
gradle.write_text(g)
main=base/'MainActivity.kt'
m=main.read_text()
if '斗地主记牌器 0.12.52' not in m: raise SystemExit('Visible version label not found')
main.write_text(m.replace('斗地主记牌器 0.12.52','斗地主记牌器 0.12.53',1))
print('Patched v0.12.53: per-card rank/suit crops, colour-family suit match, slot diagnostics')

# Build trigger after validation marker fix.
