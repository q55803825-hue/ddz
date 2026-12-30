#!/usr/bin/env python3
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve()
rec=root/'app/src/main/java/com/example/doudizhucounter/CardImageRecognizer.kt'
cap=root/'app/src/main/java/com/example/doudizhucounter/CaptureService.kt'
act=root/'app/src/main/java/com/example/doudizhucounter/MainActivity.kt'
gradle=root/'app/build.gradle.kts'
s=rec.read_text()
old='private fun extractCardInkComponents(source: Bitmap): List<Component>'
new='private fun extractCardInkComponents(source: Bitmap, maxComponentWidthFraction: Float = 0.55f): List<Component>'
assert old in s
s=s.replace(old,new,1)
old='bw > w * 0.55f || bh > h * 0.85f'
new='bw > w * maxComponentWidthFraction.coerceIn(0.55f, 0.98f) || bh > h * 0.85f'
assert old in s
s=s.replace(old,new,1)
old='val components = extractCardInkComponents(roi).filter { c ->'
new='val components = extractCardInkComponents(roi, 0.92f).filter { c ->'
assert old in s
s=s.replace(old,new,1)
rec.write_text(s)
c=cap.read_text()
needle='    private val lastSuitDiagnosticsAt = mutableMapOf<String, Long>()'
assert needle in c
c=c.replace(needle,needle+'''
    private var lastOpponentScanSummary: String? = null
    private var lastSuitScanSummary: String? = null
    private val lastSuitDiagnosticSignature = mutableMapOf<String, String>()''',1)
old='''                    bottomRecognitionLog("对手出牌点数扫描：待追踪点数=$trackedRanks；底牌身份=${counter.trackedBottomCardsSnapshot().joinToString { it.suit + it.rank }}；上家=${upperAllDetections.joinToString { it.rank + "@" + it.centerX }}；下家=${lowerAllDetections.joinToString { it.rank + "@" + it.centerX }}")'''
new='''                    val scanSummary = "对手出牌点数扫描：待追踪点数=$trackedRanks；底牌身份=${counter.trackedBottomCardsSnapshot().joinToString { it.suit + it.rank }}；上家=${upperAllDetections.joinToString { it.rank + "@" + it.centerX }}；下家=${lowerAllDetections.joinToString { it.rank + "@" + it.centerX }}"
                    if (scanSummary != lastOpponentScanSummary) { lastOpponentScanSummary = scanSummary; bottomRecognitionLog(scanSummary) }'''
assert old in c
c=c.replace(old,new,1)
old='''        bottomRecognitionLog("${sideName}开始底牌花色扫描：区域=${zone.width}x${zone.height}；已追踪底牌=${bottomCards.joinToString { it.suit + it.rank }}；候选点数=${ordered.joinToString { it.rank + "@" + it.centerX }}")'''
new='''        val scanSummary = "${sideName}开始底牌花色扫描：区域=${zone.width}x${zone.height}；已追踪底牌=${bottomCards.joinToString { it.suit + it.rank }}；候选点数=${ordered.joinToString { it.rank + "@" + it.centerX }}"
        if (scanSummary != lastSuitScanSummary) { lastSuitScanSummary = scanSummary; bottomRecognitionLog(scanSummary) }'''
assert old in c
c=c.replace(old,new,1)
old='''            if (debugNow - (lastSuitDiagnosticsAt[debugKey] ?: 0L) >= 1000L) {
                lastSuitDiagnosticsAt[debugKey] = debugNow
                bottomRecognitionLog("${sideName}点数${rank.rank}命中待追踪底牌点数：中心X=${rank.centerX}；最近邻间距=$nearestGap；花色裁剪半宽=$halfWidth；结果=${suit ?: "未识别"}")
                detail.forEach { bottomRecognitionLog("$sideName${rank.rank}花色步骤：$it") }
            }'''
new='''            val signature = "${rank.centerX}|$nearestGap|$halfWidth|$suit|${detail.joinToString("|")}"
            if (signature != lastSuitDiagnosticSignature[debugKey] || debugNow - (lastSuitDiagnosticsAt[debugKey] ?: 0L) >= 15000L) {
                lastSuitDiagnosticsAt[debugKey] = debugNow
                lastSuitDiagnosticSignature[debugKey] = signature
                bottomRecognitionLog("${sideName}点数${rank.rank}命中待追踪底牌点数：中心X=${rank.centerX}；最近邻间距=$nearestGap；花色裁剪半宽=$halfWidth；结果=${suit ?: "未识别"}")
                detail.forEach { bottomRecognitionLog("$sideName${rank.rank}花色步骤：$it") }
            }'''
assert old in c
c=c.replace(old,new,1)
cap.write_text(c)
a=act.read_text()
assert '斗地主记牌器 0.12.72' in a
act.write_text(a.replace('斗地主记牌器 0.12.72','斗地主记牌器 0.12.73',1))
g=gradle.read_text()
assert 'versionCode = 179' in g and 'versionName = "0.12.72"' in g
gradle.write_text(g.replace('versionCode = 179','versionCode = 180',1).replace('versionName = "0.12.72"','versionName = "0.12.73"',1))
(root/'CHANGELOG-v0.12.73.txt').write_text("""v0.12.73 / versionCode 180

- Fixes the zero-component cause in the 34px tight ROI: the generic ink extractor rejected connected components wider than 55% (~18px), while the actual small suit pip is about 25px wide.
- The opponent suit ROI now allows up to 92% component width; all other extractor callers retain the original 55% limit. Existing center/size filters still reject neighboring-card fragments.
- Retains 2x/3x/4x opponent-only template matching; all scales must pass and agree.
- Suppresses identical repeated opponent scan and suit scan logs; changed states log immediately, with a 15-second heartbeat for unchanged per-rank diagnostics.
- Own-hand recognition, joker recognition, ordinary rank templates, bottom-card recognition and accounting rules remain unchanged.
""")
print('PATCH_OK v0.12.73 versionCode 180')
