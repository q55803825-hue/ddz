from pathlib import Path
import sys
root=Path(sys.argv[1])
base=root/'app/src/main/java/com/example/doudizhucounter'
cap=base/'CaptureService.kt'; rec=base/'CardImageRecognizer.kt'; mat=base/'CardTemplateMatcher.kt'
gradle=root/'app/build.gradle.kts'; main=base/'MainActivity.kt'

s=cap.read_text(encoding='utf-8')
s=s.replace('    private var lastBottomProgressMessage = ""',
'''    private var lastBottomProgressMessage = ""
    private var lastOpponentBottomDebugAtUptimeMs = 0L
    private val lastSuitDiagnosticsAt = mutableMapOf<String, Long>()''',1)
s=s.replace('recognizeSuitsBelowRanks(zones[0].second, upperAllDetections, upperNow, trackedRanks)',
            'recognizeSuitsBelowRanks(zones[0].second, upperAllDetections, upperNow, trackedRanks, "上家")')
s=s.replace('recognizeSuitsBelowRanks(zones[1].second, lowerAllDetections, lowerNow, trackedRanks)',
            'recognizeSuitsBelowRanks(zones[1].second, lowerAllDetections, lowerNow, trackedRanks, "下家")')
s=s.replace('''            val trackedRanks = counter.trackedBottomRanks()
            val upperNeedsSuit''','''            val trackedRanks = counter.trackedBottomRanks()
            if (trackedRanks.isNotEmpty() && (upperNow.isNotEmpty() || lowerNow.isNotEmpty())) {
                val debugNow = android.os.SystemClock.uptimeMillis()
                if (debugNow - lastOpponentBottomDebugAtUptimeMs >= 1000L) {
                    lastOpponentBottomDebugAtUptimeMs = debugNow
                    bottomRecognitionLog("对手出牌点数扫描：待追踪点数=$trackedRanks；底牌身份=${counter.trackedBottomCardsSnapshot().joinToString { it.suit + it.rank }}；上家=${upperAllDetections.joinToString { it.rank + "@" + it.centerX }}；下家=${lowerAllDetections.joinToString { it.rank + "@" + it.centerX }}")
                }
            }
            val upperNeedsSuit''',1)
start=s.index('    private fun recognizeSuitsBelowRanks(')
end=s.index('\n    /** Pair each detected suit glyph',start)
s=s[:start]+'''    private fun recognizeSuitsBelowRanks(
        zone: Bitmap,
        ranks: List<RankDetection>,
        rankValues: List<String>,
        trackedRanks: Set<String>,
        sideName: String
    ): List<String> {
        if (ranks.isEmpty() || ranks.size != rankValues.size) {
            bottomRecognitionLog("${sideName}花色扫描中止：点数检测数量与点数列表不一致；检测数=${ranks.size}；点数数=${rankValues.size}")
            return List(rankValues.size) { "" }
        }
        val ordered = ranks.sortedBy { it.centerX }
        val bottomCards = counter.trackedBottomCardsSnapshot()
        bottomRecognitionLog("${sideName}开始底牌花色扫描：区域=${zone.width}x${zone.height}；已追踪底牌=${bottomCards.joinToString { it.suit + it.rank }}；候选点数=${ordered.joinToString { it.rank + "@" + it.centerX }}")
        return ordered.mapIndexed { index, rank ->
            if (rank.rank == "大" || rank.rank == "小" || rank.rank !in trackedRanks) return@mapIndexed ""
            val leftGap = if (index > 0) rank.centerX - ordered[index - 1].centerX else Int.MAX_VALUE
            val rightGap = if (index < ordered.lastIndex) ordered[index + 1].centerX - rank.centerX else Int.MAX_VALUE
            val nearestGap = minOf(leftGap, rightGap)
            val halfWidth = if (nearestGap == Int.MAX_VALUE) (zone.width * 0.055f).toInt().coerceAtLeast(8)
                else (nearestGap * 0.38f).toInt().coerceAtLeast(7)
            val (suit, detail) = imageRecognizer.recognizeSuitBelowRankWithDiagnostics(zone, rank.centerX, halfWidth)
            val debugKey = "$sideName:${rank.rank}"
            val debugNow = android.os.SystemClock.uptimeMillis()
            if (debugNow - (lastSuitDiagnosticsAt[debugKey] ?: 0L) >= 1000L) {
                lastSuitDiagnosticsAt[debugKey] = debugNow
                bottomRecognitionLog("${sideName}点数${rank.rank}命中待追踪底牌点数：中心X=${rank.centerX}；最近邻间距=$nearestGap；花色裁剪半宽=$halfWidth；结果=${suit ?: "未识别"}")
                detail.forEach { bottomRecognitionLog("$sideName${rank.rank}花色步骤：$it") }
            }
            suit.orEmpty()
        }
    }
''' + s[end:]
s=s.replace('''                    val accepted = delta.isNotEmpty() && delta.size <= 20 && counter.addPlayed(side, delta, deltaSuits)
                    if (relevant.isNotEmpty()) {''','''                    if (relevant.isNotEmpty()) {
                        val sideName = if (side == "upper") "上家" else "下家"
                        bottomRecognitionLog("${sideName}进入底牌匹配记账：新增点数=${delta.joinToString(",")};对应花色=${deltaSuits.joinToString(",") { it.ifBlank { "?" } }};待追踪身份=${bottomBefore.joinToString { it.suit + it.rank }}")
                    }
                    val accepted = delta.isNotEmpty() && delta.size <= 20 && counter.addPlayed(side, delta, deltaSuits)
                    if (relevant.isNotEmpty()) {''',1)
cap.write_text(s,encoding='utf-8')

m=mat.read_text(encoding='utf-8')
old='''    /** Bottom-card-only suit entry point; kept separate from other OCR call sites. */
    fun matchBottomSuit(glyph: Bitmap): String? {
        if (bottomSuitTemplates.isEmpty() || glyph.width < 5 || glyph.height < 6) return null
        val candidate = normalize(glyph)
        if (candidate.pixels.count { it != 0 } < 12) return null
        val allowed = if (candidate.redRatio >= 0.45f) setOf("♥", "♦") else setOf("♠", "♣")
        val scores = bottomSuitTemplates.filter { it.suit in allowed }.groupBy { it.suit }
            .mapValues { (_, variants) -> variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) } }
            .toList().sortedByDescending { it.second }
        val best = scores.firstOrNull() ?: return null; val second = scores.getOrNull(1)?.second ?: 0f
        if (best.second < 0.48f || best.second - second < 0.035f) return null
        return best.first
    }
'''
new='''    /** Bottom-card suit match with score diagnostics for the opponent debug log. */
    fun matchBottomSuitWithDiagnostics(glyph: Bitmap): Pair<String?, String> {
        if (bottomSuitTemplates.isEmpty()) return null to "模板库为空"
        if (glyph.width < 5 || glyph.height < 6) return null to "模板输入尺寸过小=${glyph.width}x${glyph.height}"
        val candidate = normalize(glyph)
        val inkCount = candidate.pixels.count { it != 0 }
        val allowed = if (candidate.redRatio >= 0.45f) setOf("♥", "♦") else setOf("♠", "♣")
        val scores = bottomSuitTemplates.filter { it.suit in allowed }.groupBy { it.suit }
            .mapValues { (_, variants) -> variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) } }
            .toList().sortedByDescending { it.second }
        val best = scores.firstOrNull()
        val second = scores.getOrNull(1)?.second ?: 0f
        val scoreText = scores.joinToString { "${it.first}=%.3f".format(java.util.Locale.US, it.second) }
        val head = "放大图=${glyph.width}x${glyph.height};有效像素=$inkCount;红色比例=%.3f".format(java.util.Locale.US,candidate.redRatio)+";颜色限定=$allowed;得分[$scoreText]"
        if (inkCount < 12) return null to "$head;拒绝：有效像素少于12"
        if (best == null) return null to "$head;拒绝：没有可比较模板"
        val margin = best.second - second
        if (best.second < 0.48f) return null to "$head;拒绝：最高分%.3f低于0.480".format(java.util.Locale.US,best.second)
        if (margin < 0.035f) return null to "$head;拒绝：第一二名差值%.3f低于0.035".format(java.util.Locale.US,margin)
        return best.first to "$head;通过：${best.first};最高分%.3f;差值%.3f".format(java.util.Locale.US,best.second,margin)
    }
    fun matchBottomSuit(glyph: Bitmap): String? = matchBottomSuitWithDiagnostics(glyph).first
'''
if old not in m: raise SystemExit('matchBottomSuit anchor missing')
m=m.replace(old,new,1); mat.write_text(m,encoding='utf-8')

r=rec.read_text(encoding='utf-8')
start=r.index('    fun recognizeSuitBelowRank(')
end=r.index('\n    fun recognizeSuitsWithPositions(',start)
r=r[:start]+'''    fun recognizeSuitBelowRank(source: Bitmap, rankCenterX: Int, halfWidth: Int): String? =
        recognizeSuitBelowRankWithDiagnostics(source, rankCenterX, halfWidth).first

    fun recognizeSuitBelowRankWithDiagnostics(source: Bitmap, rankCenterX: Int, halfWidth: Int): Pair<String?, List<String>> {
        val diagnostics = mutableListOf<String>()
        if (source.width < 2 || source.height < 2) return null to listOf("原始出牌区域尺寸无效=${source.width}x${source.height}")
        val left = (rankCenterX - halfWidth.coerceAtLeast(4)).coerceIn(0, source.width - 1)
        val right = (rankCenterX + halfWidth.coerceAtLeast(4)).coerceIn(left + 1, source.width)
        val top = (source.height * 0.24f).toInt().coerceIn(0, source.height - 1)
        val bottom = (source.height * 0.86f).toInt().coerceIn(top + 1, source.height)
        diagnostics.add("原图=${source.width}x${source.height};点数中心X=$rankCenterX;裁剪框=($left,$top)-($right,$bottom);裁剪尺寸=${right-left}x${bottom-top}")
        val strip = Bitmap.createBitmap(source, left, top, right - left, bottom - top)
        return try {
            val found = recognizeSuitsWithPositions(strip, 0.06f, 0.58f, useBottomTemplates = true, diagnostics = diagnostics)
            val result = if (found.size == 1) found.single().suit else null
            diagnostics.add("花色候选数量=${found.size};候选=${found.joinToString { it.suit + "@" + it.centerX }};最终=${result ?: "未识别"}")
            result to diagnostics
        } catch (e: Exception) {
            diagnostics.add("花色识别异常=${e.javaClass.simpleName}:${e.message}")
            null to diagnostics
        } finally { strip.recycle() }
    }
''' + r[end:]
# Add optional diagnostics collector to component extraction and filtering.
old_sig='''    fun recognizeSuitsWithPositions(
        source: Bitmap,
        minCenterYFraction: Float = 0.34f,
        maxHeightFraction: Float = 0.48f,
        useBottomTemplates: Boolean = false
    ): List<SuitDetection> {
        if (source.width < 2 || source.height < 2) return emptyList()
        val components = extractCardInkComponents(source)
        val centerYGate = minCenterYFraction.coerceIn(0.05f, 0.70f)
        return components
            .filter { c ->
                c.rect.centerY() > source.height * centerYGate &&
                    c.rect.height() in 6..(source.height * maxHeightFraction.coerceIn(0.08f, 0.70f)).toInt().coerceAtLeast(6) &&
                    c.rect.width() <= (source.width * 0.16f).toInt().coerceAtLeast(8)
            }
            .sortedBy { it.rect.centerX() }
            .mapNotNull { component -> classifySuitShape(component, useBottomTemplates)?.let { SuitDetection(component.rect.centerX(), it) } }
    }
'''
new_sig='''    fun recognizeSuitsWithPositions(
        source: Bitmap, minCenterYFraction: Float = 0.34f, maxHeightFraction: Float = 0.48f,
        useBottomTemplates: Boolean = false, diagnostics: MutableList<String>? = null
    ): List<SuitDetection> {
        if (source.width < 2 || source.height < 2) { diagnostics?.add("花色输入尺寸无效=${source.width}x${source.height}"); return emptyList() }
        val components = extractCardInkComponents(source)
        val centerYGate = minCenterYFraction.coerceIn(0.05f, 0.70f)
        val maxH = (source.height * maxHeightFraction.coerceIn(0.08f, 0.70f)).toInt().coerceAtLeast(6)
        val maxW = (source.width * 0.16f).toInt().coerceAtLeast(8)
        diagnostics?.add("连通域提取数量=${components.size};筛选条件中心Y>${(source.height*centerYGate).toInt()},高度6..$maxH,宽度<=$maxW")
        val accepted = mutableListOf<Component>()
        components.forEachIndexed { i, c ->
            val okY = c.rect.centerY() > source.height * centerYGate
            val okH = c.rect.height() in 6..maxH
            val okW = c.rect.width() <= maxW
            diagnostics?.add("连通域#${i}框=${c.rect.left},${c.rect.top},${c.rect.width()}x${c.rect.height()};像素=${c.ink};红色像素=${c.red};筛选Y=$okY,H=$okH,W=$okW")
            if (okY && okH && okW) accepted.add(c)
        }
        diagnostics?.add("通过尺寸筛选的花色组件=${accepted.size}")
        return accepted.sortedBy { it.rect.centerX() }.mapNotNull { component ->
            classifySuitShape(component, useBottomTemplates, diagnostics)?.let { SuitDetection(component.rect.centerX(), it) }
        }
    }
'''
if old_sig not in r: raise SystemExit('recognizeSuitsWithPositions anchor missing')
r=r.replace(old_sig,new_sig,1)
old_class='''    private fun classifySuitShape(c: Component, useBottomTemplates: Boolean = false): String? {
        val w = c.rect.width(); val h = c.rect.height()
        if (w < 5 || h < 6) return null
        val bitmap = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val pixels = IntArray(w * h) { i ->
            when (c.pixels[i]) {
                2 -> Color.RED
                1 -> Color.BLACK
                else -> Color.WHITE
            }
        }
        bitmap.setPixels(pixels, 0, w, 0, 0, w, h)
        if (!useBottomTemplates) return try { matcher.matchSuit(bitmap) } finally { bitmap.recycle() }
        val enlarged = Bitmap.createScaledBitmap(bitmap, w * 3, h * 3, true)
        bitmap.recycle()
        return try { matcher.matchBottomSuit(enlarged) } finally { enlarged.recycle() }
    }
'''
new_class='''    private fun classifySuitShape(c: Component, useBottomTemplates: Boolean = false, diagnostics: MutableList<String>? = null): String? {
        val w = c.rect.width(); val h = c.rect.height()
        if (w < 5 || h < 6) { diagnostics?.add("组件尺寸过小，跳过模板匹配=${w}x${h}"); return null }
        val bitmap = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
        val pixels = IntArray(w * h) { i -> when (c.pixels[i]) { 2 -> Color.RED; 1 -> Color.BLACK; else -> Color.WHITE } }
        bitmap.setPixels(pixels, 0, w, 0, 0, w, h)
        if (!useBottomTemplates) return try { matcher.matchSuit(bitmap) } finally { bitmap.recycle() }
        val enlarged = Bitmap.createScaledBitmap(bitmap, w * 3, h * 3, true)
        bitmap.recycle()
        return try {
            val (suit, detail) = matcher.matchBottomSuitWithDiagnostics(enlarged)
            diagnostics?.add("花色组件原尺寸=${w}x${h};放大3倍后=${enlarged.width}x${enlarged.height};模板比对=$detail")
            suit
        } finally { enlarged.recycle() }
    }
'''
if old_class not in r: raise SystemExit('classifySuitShape anchor missing')
r=r.replace(old_class,new_class,1); rec.write_text(r,encoding='utf-8')

b=gradle.read_text(encoding='utf-8')
if 'versionName = "0.12.66"' not in b or 'versionCode = 173' not in b: raise SystemExit('Unexpected v0.12.66 baseline')
b=b.replace('versionName = "0.12.66"','versionName = "0.12.67"',1).replace('versionCode = 173','versionCode = 174',1)
gradle.write_text(b,encoding='utf-8')
if main.exists():
    t=main.read_text(encoding='utf-8')
    if '0.12.66' in t: main.write_text(t.replace('0.12.66','0.12.67',1),encoding='utf-8')
print('Applied v0.12.67 detailed opponent bottom-card recognition logs')
