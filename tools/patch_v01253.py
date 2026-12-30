from pathlib import Path
import sys

root = Path(sys.argv[1])
base = root / "app/src/main/java/com/example/doudizhucounter"
cap = base / "CaptureService.kt"
s = cap.read_text()

# Keep raw position-bearing detections so diagnostics show where the pipeline fails.
needle = "    private var cachedBottomSuits: List<String> = emptyList()"
if needle not in s: raise SystemExit("cachedBottomSuits field not found")
s = s.replace(needle, needle + """
    private var cachedBottomRankDetections: List<RankDetection> = emptyList()
    private var cachedBottomSuitDetections: List<SuitDetection> = emptyList()
""", 1)

old = '''        val ranks = cachedBottomRanks.take(3)
        val suits = cachedBottomSuits.take(3)
        val rankText = if (ranks.isEmpty()) "无" else ranks.joinToString("、")
        val suitText = if (suits.isEmpty()) "无" else suits.joinToString("、")
        val signature = "点数${ranks.size}:$rankText|花色${suits.size}:$suitText"
        if (signature != lastBottomProgressMessage) {
            bottomRecognitionLog("底牌识别：点数${ranks.size}/3（$rankText），花色${suits.size}/3（$suitText）")
            lastBottomProgressMessage = signature
        }
'''
new = '''        val ranks = cachedBottomRanks.take(3)
        val suits = cachedBottomSuits.take(3)
        val rankText = if (ranks.isEmpty()) "无" else cachedBottomRankDetections.take(3)
            .joinToString("、") { "${it.rank}@${it.centerX}" }
        val rawSuitText = if (cachedBottomSuitDetections.isEmpty()) "无" else
            cachedBottomSuitDetections.joinToString("、") { "${it.suit}@${it.centerX}" }
        val suitText = if (suits.isEmpty()) "无" else suits.joinToString("、")
        val signature = "R:${ranks.size}:$rankText|S:${cachedBottomSuitDetections.size}:$rawSuitText|P:${suits.size}:$suitText"
        if (signature != lastBottomProgressMessage) {
            bottomRecognitionLog("底牌点数：${ranks.size}/3（$rankText）；花色候选：${cachedBottomSuitDetections.size}（$rawSuitText）；成功配对：${suits.size}/3（$suitText）")
            lastBottomProgressMessage = signature
        }
'''
if old not in s: raise SystemExit("bottom progress logger block not found")
s = s.replace(old, new, 1)

old = '''                val bottomRankDetections = imageRecognizer.recognizeWithPositions(
                    bottomZone, rankBandFraction = 0.32f, minConfidence = 0.52f,
                    minMargin = 0.02f, detectJokers = false
                )
                cachedBottomRanks = bottomRankDetections.map { it.rank }
                // 底牌小花色标记紧贴点数下方，旧版 0.34 的中心Y门槛把红桃/黑桃全部过滤掉。
                val bottomSuitDetections = imageRecognizer.recognizeSuitsWithPositions(bottomZone, minCenterYFraction = 0.18f, maxHeightFraction = 0.24f)
                cachedBottomSuits = pairSuitsToRanks(bottomRankDetections, bottomSuitDetections, bottomZone.width)
'''
new = '''                // 字形实际高度约占裁剪框高度的 30%~40%；0.32 会截断 A/3/Q 下沿。
                // 放宽到 0.62，保留完整点数字形；仅作用于底牌，不改变手牌和上下家参数。
                val bottomRankDetections = imageRecognizer.recognizeWithPositions(
                    bottomZone, rankBandFraction = 0.62f, minConfidence = 0.52f,
                    minMargin = 0.02f, detectJokers = false
                )
                cachedBottomRankDetections = bottomRankDetections
                cachedBottomRanks = bottomRankDetections.map { it.rank }
                // 只取点数下方的小花色：限制组件高度，排除点数字形及牌面右下角的大装饰图案。
                val bottomSuitDetections = imageRecognizer.recognizeSuitsWithPositions(
                    bottomZone, minCenterYFraction = 0.18f, maxHeightFraction = 0.18f
                )
                cachedBottomSuitDetections = bottomSuitDetections
                // 按每张牌的X坐标找最近的唯一花色，不要求全区域候选数量刚好等于3。
                cachedBottomSuits = pairBottomSuitsToRanks(bottomRankDetections, bottomSuitDetections, bottomZone.width)
'''
if old not in s: raise SystemExit("bottom recognition block not found")
s = s.replace(old, new, 1)

needle = "    private fun pairSuitsToRanks(ranks: List<RankDetection>, suits: List<SuitDetection>, zoneWidth: Int): List<String> {"
helper = '''    private fun pairBottomSuitsToRanks(ranks: List<RankDetection>, suits: List<SuitDetection>, zoneWidth: Int): List<String> {
        if (ranks.size != 3 || suits.size < 3) return emptyList()
        val remaining = suits.toMutableList()
        val maxOffset = (zoneWidth * 0.20f).toInt().coerceAtLeast(12)
        val result = mutableListOf<String>()
        for (rank in ranks.sortedBy { it.centerX }) {
            val best = remaining.minByOrNull { kotlin.math.abs(it.centerX - rank.centerX) } ?: return emptyList()
            if (kotlin.math.abs(best.centerX - rank.centerX) > maxOffset) return emptyList()
            result.add(best.suit)
            remaining.remove(best)
        }
        return if (result.size == 3) result else emptyList()
    }

'''
if needle not in s: raise SystemExit("pair function anchor not found")
s = s.replace(needle, helper + needle, 1)
cap.write_text(s)

# Bump the actual app package version.
gradle = root / "app/build.gradle.kts"
g = gradle.read_text()
if 'versionName = "0.12.52"' not in g or "versionCode = 159" not in g:
    raise SystemExit("Unexpected baseline package version")
g = g.replace('versionName = "0.12.52"', 'versionName = "0.12.53"', 1)
g = g.replace("versionCode = 159", "versionCode = 160", 1)
gradle.write_text(g)

# Update the visible in-app version label too.
main = base / "MainActivity.kt"
m = main.read_text()
if "斗地主记牌器 0.12.52" not in m:
    raise SystemExit("Visible version label baseline not found")
m = m.replace("斗地主记牌器 0.12.52", "斗地主记牌器 0.12.53", 1)
main.write_text(m)

print("Patched v0.12.53 bottom rank scan, per-card suit pairing, and diagnostics")
