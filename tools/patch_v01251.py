from pathlib import Path
import sys
root=Path(sys.argv[1])
base=root/'app/src/main/java/com/example/doudizhucounter'
cap=base/'CaptureService.kt'
s=cap.read_text()
old='''                // 仅框住三张底牌外沿：不包含左侧按钮、底分文字和桌面。\n                val bottomZone = crop(full, 0.134f, 0.034f, 0.205f, 0.146f)\n                val bottomRankDetections = imageRecognizer.recognizeWithPositions(bottomZone, 0.41f)\n                cachedBottomRanks = bottomRankDetections.map { it.rank }\n                val bottomSuitDetections = imageRecognizer.recognizeSuitsWithPositions(bottomZone)\n'''
new='''                // 底牌专用裁剪：完整包含牌面顶部（旧框从 y=31 开始，切掉 A/3/Q 字形上沿），\n                // 同时向右扩展到第三张牌的完整边缘；不包含左侧按钮和底分文字。\n                // 按 2048x930 实战截图校准：x=256..440, y=16..144。\n                val bottomZone = crop(full, 0.125f, 0.018f, 0.215f, 0.155f)\n                // 底牌仅识别普通点数，不运行大小王分组；使用独立于手牌/上下家的温和阈值。\n                val bottomRankDetections = imageRecognizer.recognizeWithPositions(\n                    bottomZone, rankBandFraction = 0.32f, minConfidence = 0.52f,\n                    minMargin = 0.02f, detectJokers = false\n                )\n                cachedBottomRanks = bottomRankDetections.map { it.rank }\n                // 底牌小花色标记紧贴点数下方，旧版 0.34 的中心Y门槛把红桃/黑桃全部过滤掉。\n                val bottomSuitDetections = imageRecognizer.recognizeSuitsWithPositions(bottomZone, minCenterYFraction = 0.18f)\n'''
if old not in s: raise SystemExit('CaptureService target block not found')
cap.write_text(s.replace(old,new,1))
rec=base/'CardImageRecognizer.kt'
s=rec.read_text()
old='''    fun recognizeSuitsWithPositions(source: Bitmap): List<SuitDetection> {\n        if (source.width < 2 || source.height < 2) return emptyList()\n        val components = extractCardInkComponents(source)\n        return components\n            .filter { c ->\n                c.rect.centerY() > source.height * 0.34f &&\n'''
new='''    fun recognizeSuitsWithPositions(source: Bitmap, minCenterYFraction: Float = 0.34f): List<SuitDetection> {\n        if (source.width < 2 || source.height < 2) return emptyList()\n        val components = extractCardInkComponents(source)\n        val centerYGate = minCenterYFraction.coerceIn(0.05f, 0.70f)\n        return components\n            .filter { c ->\n                c.rect.centerY() > source.height * centerYGate &&\n'''
if old not in s: raise SystemExit('CardImageRecognizer suit block not found')
rec.write_text(s.replace(old,new,1))
gradle=root/'app/build.gradle.kts'
s=gradle.read_text()
s=s.replace('versionCode = 157','versionCode = 158',1).replace('versionName = "0.12.50"','versionName = "0.12.51"',1)
gradle.write_text(s)
print('Patched', root)
