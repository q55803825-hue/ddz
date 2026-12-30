from pathlib import Path
import sys
root=Path(sys.argv[1])
base=root/'app/src/main/java/com/example/doudizhucounter'
main=base/'MainActivity.kt'
s=main.read_text().replace('斗地主记牌器 0.12.50\\n\\n','斗地主记牌器 0.12.52\\n\\n',1)
main.write_text(s)
rec=base/'CardImageRecognizer.kt'
s=rec.read_text()
s=s.replace('fun recognizeSuitsWithPositions(source: Bitmap, minCenterYFraction: Float = 0.34f): List<SuitDetection> {',
 'fun recognizeSuitsWithPositions(source: Bitmap, minCenterYFraction: Float = 0.34f, maxHeightFraction: Float = 0.48f): List<SuitDetection> {',1)
s=s.replace('c.rect.height() in 6..(source.height * 0.48f).toInt().coerceAtLeast(6) &&',
 'c.rect.height() in 6..(source.height * maxHeightFraction.coerceIn(0.08f, 0.70f)).toInt().coerceAtLeast(6) &&',1)
rec.write_text(s)
cap=base/'CaptureService.kt'
s=cap.read_text()
s=s.replace('imageRecognizer.recognizeSuitsWithPositions(bottomZone, minCenterYFraction = 0.18f)',
 'imageRecognizer.recognizeSuitsWithPositions(bottomZone, minCenterYFraction = 0.18f, maxHeightFraction = 0.24f)',1)
start=s.index('    private fun logBottomRecognitionProgress() {')
end=s.index('\\n    override fun onCreate()',start)
new='''    private fun logBottomRecognitionProgress() {
        val ranks = cachedBottomRanks.take(3)
        val suits = cachedBottomSuits.take(3)
        val rankText = if (ranks.isEmpty()) "无" else ranks.joinToString("、")
        val suitText = if (suits.isEmpty()) "无" else suits.joinToString("、")
        val signature = "点数${ranks.size}:$rankText|花色${suits.size}:$suitText"
        if (signature != lastBottomProgressMessage) {
            bottomRecognitionLog("底牌识别：点数${ranks.size}/3（$rankText），花色${suits.size}/3（$suitText）")
            lastBottomProgressMessage = signature
        }
        if (ranks.size == 3 && suits.size == 3) {
            ranks.zip(suits).forEachIndexed { index, pair ->
                val key = "$index|${pair.first}|${pair.second}"
                if (loggedBottomCards.add(key)) bottomRecognitionLog("识别出${pair.second}${pair.first}")
            }
            bottomRecognitionLog("三张底牌点数与花色均已识别")
        }
    }
'''
s=s[:start]+new+s[end:]
cap.write_text(s)
gradle=root/'app/build.gradle.kts'
g=gradle.read_text().replace('versionCode = 158','versionCode = 159',1).replace('versionName = "0.12.51"','versionName = "0.12.52"',1)
gradle.write_text(g)
print('Patched',root)
