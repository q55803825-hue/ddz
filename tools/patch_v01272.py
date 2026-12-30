#!/usr/bin/env python3
"""v0.12.72: rank-anchored opponent suit ROI and multi-scale matching; final source archive build."""
from pathlib import Path
import sys, json
from PIL import Image
root=Path(sys.argv[1]).resolve()
rec=root/'app/src/main/java/com/example/doudizhucounter/CardImageRecognizer.kt'
cap=root/'app/src/main/java/com/example/doudizhucounter/CaptureService.kt'
act=root/'app/src/main/java/com/example/doudizhucounter/MainActivity.kt'
gradle=root/'app/build.gradle.kts'
for p in (rec,cap,act,gradle): assert p.exists(),p
s=rec.read_text()
s=s.replace('data class RankDetection(val centerX: Int, val rank: String)', '''data class RankDetection(
    val centerX: Int,
    val rank: String,
    val glyphBounds: Rect? = null
)''')
old='''        val ordered = mutableListOf<Pair<Int, String>>()
        jokers.forEachIndexed { index, rank ->
            val x = jokerGroups.getOrNull(index)?.minOfOrNull { it.rect.left } ?: 0
            ordered.add(x to rank)
        }'''
new='''        val ordered = mutableListOf<Triple<Int, String, Rect?>>()
        jokers.forEachIndexed { index, rank ->
            val group = jokerGroups.getOrNull(index)
            val x = group?.minOfOrNull { it.rect.left } ?: 0
            val bounds = group?.let { Rect(it.minOf { p -> p.rect.left }, it.minOf { p -> p.rect.top }, it.maxOf { p -> p.rect.right }, it.maxOf { p -> p.rect.bottom }) }
            ordered.add(Triple(x, rank, bounds))
        }'''
if old not in s: raise SystemExit('ordered block missing')
s=s.replace(old,new,1)
s=s.replace('matcher.match(bmp, minConfidence, minMargin)?.rank?.let { ordered.add(positionX to it) }','matcher.match(bmp, minConfidence, minMargin)?.rank?.let { ordered.add(Triple(positionX, it, Rect(c.rect))) }',1)
s=s.replace('return ordered.sortedBy { it.first }.map { RankDetection(it.first, it.second) }','return ordered.sortedBy { it.first }.map { RankDetection(it.first, it.second, it.third) }',1)
start=s.index('    fun recognizeSuitBelowRankWithDiagnostics(source: Bitmap, rankCenterX: Int, halfWidth: Int): Pair<String?, List<String>> {')
end=s.index('\n    fun recognizeSuitsWithPositions(',start)
replacement='''    fun recognizeSuitBelowRankWithDiagnostics(source: Bitmap, rankCenterX: Int, halfWidth: Int): Pair<String?, List<String>> =
        recognizeSuitBelowRankWithDiagnostics(source, RankDetection(rankCenterX, "?"), halfWidth)

    /** Tight rank-relative crop around the small suit pip; adjacent cards are excluded. */
    fun recognizeSuitBelowRankWithDiagnostics(source: Bitmap, rank: RankDetection, halfWidth: Int): Pair<String?, List<String>> {
        val diagnostics = mutableListOf<String>()
        if (source.width < 2 || source.height < 2) return null to listOf("原始出牌区域尺寸无效=${source.width}x${source.height}")
        val bounds = rank.glyphBounds
        if (bounds == null || bounds.width() < 3 || bounds.height() < 5) {
            diagnostics.add("点数字形边界缺失或过小；安全拒绝花色识别")
            return null to diagnostics
        }
        val rankWidth = bounds.width().toFloat()
        val rankHeight = bounds.height().toFloat()
        // The previous ROI was ~78px wide and included neighboring ranks.
        // Use the measured rank center and caller's measured half-width (~17px).
        val roiHalfWidth = halfWidth.coerceIn(6, (rankWidth * 0.72f).toInt().coerceAtLeast(6))
        val left = (bounds.centerX() - roiHalfWidth).coerceAtLeast(0)
        val right = (bounds.centerX() + roiHalfWidth).coerceAtMost(source.width)
        // The pip begins immediately below the rank; retain a tiny top margin.
        val top = (bounds.bottom - 1).coerceAtLeast(0)
        val roiHeight = maxOf((rankWidth * 1.35f).toInt(), (rankHeight * 0.90f).toInt(), 18)
        val bottom = (top + roiHeight).coerceAtMost(source.height)
        if (right-left < 10 || bottom-top < 10) {
            diagnostics.add("紧凑动态花色ROI过小或越界：点数框=${bounds.flattenToString()};ROI=($left,$top)-($right,$bottom)")
            return null to diagnostics
        }
        diagnostics.add("点数框=${bounds.flattenToString()};紧凑动态小花色ROI=($left,$top)-($right,$bottom);尺寸=${right-left}x${bottom-top};仅围绕本张牌点数下方")
        val roi = Bitmap.createBitmap(source,left,top,right-left,bottom-top)
        return try {
            val minSide = (rankWidth * 0.35f).toInt().coerceAtLeast(5)
            val maxSide = (rankWidth * 1.30f).toInt().coerceAtLeast(12)
            val components = extractCardInkComponents(roi).filter { c ->
                val cx = c.rect.centerX()
                c.rect.width() >= minSide && c.rect.height() >= minSide &&
                    c.rect.width() <= maxSide && c.rect.height() <= maxSide &&
                    kotlin.math.abs(cx - roi.width / 2f) <= rankWidth * 0.48f
            }
            diagnostics.add("紧凑ROI有效花色组件=${components.size};候选框=${components.joinToString { "${it.rect.left},${it.rect.top},${it.rect.width()}x${it.rect.height()}" }};已过滤边缘碎片和相邻牌")
            if (components.size != 1) {
                diagnostics.add("有效小花色组件不是唯一一个，拒绝猜测")
                return null to diagnostics
            }
            val c=components.single()
            val glyph=Bitmap.createBitmap(c.rect.width(),c.rect.height(),Bitmap.Config.ARGB_8888)
            val px=IntArray(c.pixels.size) { i -> when(c.pixels[i]) { 2 -> Color.RED; 1 -> Color.BLACK; else -> Color.WHITE } }
            glyph.setPixels(px,0,c.rect.width(),0,0,c.rect.width(),c.rect.height())
            try {
                val matches=mutableListOf<Pair<Int,String?>>()
                val details=mutableListOf<String>()
                for(scale in listOf(2,3,4)) {
                    val enlarged=Bitmap.createScaledBitmap(glyph,glyph.width*scale,glyph.height*scale,true)
                    try {
                        val (suit,detail)=matcher.matchOpponentSuitWithDiagnostics(enlarged)
                        matches.add(scale to suit)
                        details.add("${scale}倍[$detail]")
                    } finally { enlarged.recycle() }
                }
                diagnostics.add("独立小花色原图=${glyph.width}x${glyph.height};"+details.joinToString(";"))
                val votes=matches.mapNotNull { it.second }.groupingBy { it }.eachCount()
                val result=votes.entries.singleOrNull { it.value==3 }?.key
                diagnostics.add("2/3/4倍一致性结果=${result ?: "未识别（需三尺度均通过且一致）"}")
                result to diagnostics
            } finally { glyph.recycle() }
        } catch(e:Exception) {
            diagnostics.add("紧凑动态花色识别异常=${e.javaClass.simpleName}:${e.message}")
            null to diagnostics
        } finally { roi.recycle() }
    }
'''
s=s[:start]+replacement+s[end:]
rec.write_text(s)
c=cap.read_text()
old='imageRecognizer.recognizeSuitBelowRankWithDiagnostics(zone, rank.centerX, halfWidth)'
if old not in c: raise SystemExit('capture call missing')
cap.write_text(c.replace(old,'imageRecognizer.recognizeSuitBelowRankWithDiagnostics(zone, rank, halfWidth)',1))
opp=root/'app/src/main/assets/opponent_suit_templates'
assert opp.is_dir(),opp
for src in sorted(opp.glob('*.png')):
    if src.stem.endswith(('_2x','_3x','_4x')): continue
    with Image.open(src) as im:
        im.convert('RGBA').resize((im.width*4,im.height*4),Image.Resampling.LANCZOS).save(opp/(src.stem+'_4x.png'))
mp=opp/'manifest.json'
data=json.loads(mp.read_text()) if mp.exists() else []
if isinstance(data,list):
    data.append({'note':'v0.12.71 4x assets are enlarged derivatives of existing opponent-only samples; not new live crops.','scales':[1,2,3,4]})
else:
    data['v01271_note']='4x assets are enlarged derivatives of existing opponent-only samples; not new live crops.'
    data['scales']=[1,2,3,4]
mp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
a=act.read_text()
if '斗地主记牌器 0.12.71' not in a: raise SystemExit('visible version missing')
act.write_text(a.replace('斗地主记牌器 0.12.71','斗地主记牌器 0.12.72',1))
g=gradle.read_text()
if 'versionCode = 178' not in g or 'versionName = "0.12.71"' not in g: raise SystemExit('baseline version mismatch')
gradle.write_text(g.replace('versionCode = 178','versionCode = 179',1).replace('versionName = "0.12.71"','versionName = "0.12.72"',1))
(root/'CHANGELOG-v0.12.72.txt').write_text('''v0.12.72 / versionCode 179

- APP label and Android package version updated to 0.12.71 / 178.
- Opponent rank detections retain the detected glyph bounding box.
- Upper/lower opponent suit recognition dynamically crops the small pip immediately below each rank; the full tall strip and lower-right decorative pip are excluded.
- The isolated live pip is enlarged at 2x/3x/4x and compared only with the dedicated opponent suit bank; all three scales must pass confidence/margin and agree.
- Ambiguous/missing ROI or scale disagreement returns unknown; no bottom-card identity is consumed.
- Existing opponent-only template samples receive 4x derivatives; provenance is documented.
- Own-hand recognition, joker recognition, ordinary rank templates, bottom-card recognition and accounting rules remain unchanged.
''')
print('PATCH_OK v0.12.71 versionCode 179')
