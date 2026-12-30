#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1]); base=root/'app/src/main/java/com/example/doudizhucounter'
def sub(file, old, new):
 p=base/file; s=p.read_text(encoding='utf-8')
 if old not in s: raise SystemExit('source block missing: '+file+' :: '+old[:100])
 p.write_text(s.replace(old,new,1),encoding='utf-8')

# Restore per-slot diagnostics from the bottom-card recognizer. These messages are
# exclusively for the three bottom cards and do not expose opponent/hand diagnostics.
sub('CardImageRecognizer.kt',
'''    fun recognizeBottomCards(full: Bitmap): List<BottomCardDetection> {
        if (full.width < 100 || full.height < 100) return emptyList()
''',
'''    var lastBottomRecognitionDiagnostics: List<String> = emptyList()
        private set

    fun recognizeBottomCards(full: Bitmap): List<BottomCardDetection> {
        lastBottomRecognitionDiagnostics = emptyList()
        if (full.width < 100 || full.height < 100) {
            lastBottomRecognitionDiagnostics = listOf("截图尺寸异常：${full.width}x${full.height}")
            return emptyList()
        }
''')
sub('CardImageRecognizer.kt',
'''        return slots.mapIndexed { index, slot ->
            val rankBitmap=cropBox(slot.rank)
''',
'''        val diagnostics = mutableListOf<String>()
        val detections = slots.mapIndexed { index, slot ->
            val rankBitmap=cropBox(slot.rank)
''')
sub('CardImageRecognizer.kt',
'''            val jokerRank = try { matcher.matchBottomJoker(jokerBitmap) } finally { jokerBitmap.recycle() }
            val rankMatch = if (jokerRank == null) {
                try { matcher.matchBottomRank(rankBitmap,0.52f,0.02f) } finally { rankBitmap.recycle() }
            } else { rankBitmap.recycle(); null }
            val rank = jokerRank ?: rankMatch?.rank
            val suit = if (rank == "大" || rank == "小") null else {
                val suitBitmap=cropBox(slot.suit)
                val enlargedSuit=Bitmap.createScaledBitmap(suitBitmap, suitBitmap.width*3, suitBitmap.height*3, true)
                suitBitmap.recycle()
                try { matcher.matchBottomSuit(enlargedSuit) } finally { enlargedSuit.recycle() }
            }
            BottomCardDetection(index+1,rank,suit,rankMatch?.confidence ?: if (jokerRank != null) 1f else 0f)
        }
''',
'''            val jokerRank = try { matcher.matchBottomJoker(jokerBitmap) } finally { jokerBitmap.recycle() }
            val rankMatch = if (jokerRank == null) {
                try { matcher.matchBottomRank(rankBitmap,0.52f,0.02f) } finally { rankBitmap.recycle() }
            } else { rankBitmap.recycle(); null }
            val rank = jokerRank ?: rankMatch?.rank
            var suitDetail = "王牌不需要花色"
            val suit = if (rank == "大" || rank == "小") null else {
                val suitBitmap=cropBox(slot.suit)
                val enlargedSuit=Bitmap.createScaledBitmap(suitBitmap, suitBitmap.width*3, suitBitmap.height*3, true)
                suitBitmap.recycle()
                try {
                    val result = matcher.matchBottomSuitWithDiagnostics(enlargedSuit)
                    suitDetail = result.second
                    result.first
                } finally { enlargedSuit.recycle() }
            }
            val rankDetail = when {
                jokerRank == "大" -> "纵向JOKER识别为大王"
                jokerRank == "小" -> "纵向JOKER识别为小王"
                rankMatch != null -> "点数${rankMatch.rank}；置信度=%.3f".format(java.util.Locale.US,rankMatch.confidence)
                else -> "王牌模板未命中且普通点数未通过0.520置信度/0.020分差门槛"
            }
            diagnostics.add("第${index+1}张底牌：点数区=${rankBitmapSafeSize(slot.rank)}；${rankDetail}；花色=${suit ?: "未识别"}；${suitDetail}")
            BottomCardDetection(index+1,rank,suit,rankMatch?.confidence ?: if (jokerRank != null) 1f else 0f)
        }
        lastBottomRecognitionDiagnostics = diagnostics
        return detections
''')
# helper for stable dimensions in diagnostic without allocating a bitmap
sub('CardImageRecognizer.kt',
'''    /** Match one fixed, letter-only opponent crop; ordinary ranks/artwork are rejected. */
''',
'''    private fun rankBitmapSafeSize(box: FloatArray): String =
        "${(box[2]-box[0]).let { (it*2048).toInt() }}x${(box[3]-box[1]).let { (it*930).toInt() }}"

    /** Match one fixed, letter-only opponent crop; ordinary ranks/artwork are rejected. */
''')

# Replace the no-op logger with concise changed-only three-slot result logs.
sub('CaptureService.kt',
'''    // Bottom-card OCR diagnostics are intentionally hidden from the in-app log.
    private fun logBottomRecognitionProgress() { }
''',
'''    // Only the three bottom-card recognition results are written to this page.
    // Repeated identical frames are suppressed; changed results and retries remain visible.
    private var bottomRecognitionAttempt = 0
    private var lastBottomRecognitionSignature = ""

    private fun logBottomRecognitionProgress() {
        bottomRecognitionAttempt++
        val detections = cachedBottomDetections.sortedBy { it.slot }
        val details = imageRecognizer.lastBottomRecognitionDiagnostics
        val signature = detections.joinToString("|") { "${it.slot}:${it.rank}:${it.suit}:${it.rankConfidence}" } +
            "#" + details.joinToString("|")
        if (signature == lastBottomRecognitionSignature) return
        lastBottomRecognitionSignature = signature
        bottomRecognitionLog("第${bottomRecognitionAttempt}次底牌识别：")
        if (details.isEmpty()) {
            bottomRecognitionLog("本次未取得三张底牌识别结果")
        } else {
            details.forEach { bottomRecognitionLog(it) }
        }
        detections.forEach { card ->
            val identity = when (card.rank) {
                "大" -> "大王"
                "小" -> "小王"
                null -> "点数未识别"
                else -> if (card.suit == null) "${card.rank}（花色未识别）" else "${card.suit}${card.rank}"
            }
            bottomRecognitionLog("第${card.slot}张底牌结果：$identity")
        }
        val allConfirmed = detections.size == 3 && detections.all {
            it.rank != null && ((it.rank == "大" || it.rank == "小") || it.suit != null)
        }
        bottomRecognitionLog(if (allConfirmed) "三张底牌全部确认成功" else "底牌未全部确认，等待下一帧重试")
    }
''')
# Reset diagnostic de-duplication on new deal/reset alongside existing state.
sub('CaptureService.kt',
'''                lastBottomProgressMessage = ""
''',
'''                lastBottomProgressMessage = ""
                bottomRecognitionAttempt = 0
                lastBottomRecognitionSignature = ""
''')
# version update
p=root/'app/build.gradle.kts'; s=p.read_text(encoding='utf-8')
if 'versionCode = 183' not in s or 'versionName = "0.12.76"' not in s: raise SystemExit('Gradle baseline mismatch')
p.write_text(s.replace('versionCode = 183','versionCode = 184').replace('versionName = "0.12.76"','versionName = "0.12.77"'),encoding='utf-8')
p=base/'MainActivity.kt'; s=p.read_text(encoding='utf-8')
if '斗地主记牌器 0.12.76' not in s: raise SystemExit('MainActivity version label mismatch')
p.write_text(s.replace('斗地主记牌器 0.12.76','斗地主记牌器 0.12.77'),encoding='utf-8')
(root/'CHANGELOG-v0.12.77.txt').write_text('''斗地主记牌器 v0.12.77（versionCode 184）

- 恢复底牌识别日志：仅显示三张底牌的识别过程、识别结果、失败原因和重试情况。
- 每张底牌记录点数/大小王识别、置信度、花色识别得分与拒绝原因。
- 对完全相同的连续帧日志去重；识别结果变化或重试结果变化时继续记录。
- 三张底牌全部确认后记录最终确认成功；未全部确认则记录等待重试。
- 保留0.12.76底牌大小王识别与王牌无花色规则。
- 不显示上家、下家出牌、大小王或花色诊断日志；不改自己的手牌识别。
- APP显示版本/versionName同步0.12.77，versionCode递增至184。
''',encoding='utf-8')
print('patched v0.12.77 bottom-card logs')
