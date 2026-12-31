from pathlib import Path
import sys
r=Path(sys.argv[1])
f=r/'app/src/main/java/com/example/doudizhucounter/CardCounter.kt'
s=f.read_text()
needle='            val candidates = trackedBottomCards.filter { it.rank == rank }'
assert needle in s, 'candidate line missing'
s=s.replace(needle, '            val isJoker = rank == "大" || rank == "小"\n            val candidates = if (isJoker) trackedBottomCards.filter { it.rank == "大" || it.rank == "小" } else trackedBottomCards.filter { it.rank == rank }',1)
a=s.index('                if (rank == "大" || rank == "小") {')
b=s.index('                } else if (suit.isBlank()) {',a)
branch='''                if (isJoker) {
                    val tracked = candidates.first()
                    if (tracked.rank == rank) {
                        blueHighlighted.add(index)
                        actions.add("识别为${rank}王；与底牌${tracked.rank}王颜色相同；正常记账；出牌记录第${index+1}张高蓝")
                    } else {
                        highlighted.add(index)
                        actions.add("识别为${rank}王；与底牌${tracked.rank}王颜色不同；正常记账；出牌记录第${index+1}张高绿")
                    }
                    trackedBottomCards = trackedBottomCards.toMutableList().also { it.remove(tracked) }
                    actions.add("大小王底牌联动身份已消耗；余牌区大王和小王同时取消高蓝")
'''
s=s[:a]+branch+s[b:]
needle='    @Synchronized fun trackedBottomRanks(): Set<String> = trackedBottomCards.map { it.rank }.toSet()'
assert needle in s, 'trackedBottomRanks line missing'
s=s.replace(needle, '''    @Synchronized fun trackedBottomRanks(): Set<String> {
        val ranks = trackedBottomCards.map { it.rank }.toMutableSet()
        if (trackedBottomCards.any { it.rank == "大" || it.rank == "小" }) { ranks.add("大"); ranks.add("小") }
        return ranks
    }''',1)
f.write_text(s)
f=r/'app/src/main/java/com/example/doudizhucounter/CaptureService.kt'
s=f.read_text()
a=s.index('            val bothJokersUnseen =')
b=s.index('\n            val tint =',a)
s=s[:a]+'''            val highlight = count == 4
            val bottomRisk = rank in state.trackedBottomRanks && count > 0'''+s[b:]
a=s.index('    private fun logBottomRecognitionProgress() {')
b=s.index('\n    // Reject only obviously unusable capture frames',a)
log='''    private fun logBottomRecognitionProgress() {
        val detections = cachedBottomDetections.sortedBy { it.slot }.associateBy { it.slot }
        val diagnostics = imageRecognizer.lastBottomRecognitionDiagnostics
        val detailBySlot = diagnostics.mapNotNull { line ->
            Regex("^第(\\\\d+)张底牌：").find(line)?.groupValues?.getOrNull(1)?.toIntOrNull()?.let { it to line }
        }.toMap()
        val lines = (1..3).map { slot ->
            val card = detections[slot]
            val detail = detailBySlot[slot]
            when {
                card == null -> "第${slot}张底牌未识别：本帧没有返回该张牌的识别结果，等待重试"
                card.rank == null -> {
                    val reason = detail?.substringAfter("；", "")?.substringBefore("；花色=")
                    "第${slot}张底牌未识别：点数识别失败；${reason?.takeIf { it.isNotBlank() } ?: "点数样板未命中或图像不清晰"}；等待重试"
                }
                card.rank != "大" && card.rank != "小" && card.suit == null -> {
                    val reason = detail?.substringAfter("；花色=", "")?.substringAfter("；", "")
                    "第${slot}张底牌未识别完整：点数${card.rank}成功，花色失败；${reason?.takeIf { it.isNotBlank() } ?: "花色样板未能确认"}；等待重试"
                }
                else -> "第${slot}张底牌识别成功：${if (card!!.rank == "大" || card.rank == "小") card.rank + "王" else card.suit + card.rank}"
            }
        }
        val signature = lines.joinToString("|")
        if (signature == lastBottomRecognitionSignature) return
        lastBottomRecognitionSignature = signature
        lines.forEach { bottomRecognitionLog(it) }
        val allConfirmed = (1..3).all { slot ->
            val card = detections[slot]
            card != null && card.rank != null && ((card.rank == "大" || card.rank == "小") || card.suit != null)
        }
        bottomRecognitionLog(if (allConfirmed) "三张底牌识别成功" else "存在未识别牌位，已逐张记录失败原因，等待下一帧重试")
    }
'''
s=s[:a]+log+s[b:]
f.write_text(s)
g=r/'app/build.gradle.kts'; t=g.read_text()
assert 'versionCode = 189' in t and 'versionName = "0.12.82"' in t
g.write_text(t.replace('versionCode = 189','versionCode = 192',1).replace('versionName = "0.12.82"','versionName = "0.12.85"',1))
m=r/'app/src/main/java/com/example/doudizhucounter/MainActivity.kt'; t=m.read_text()
assert '斗地主记牌器 0.12.82' in t
m.write_text(t.replace('斗地主记牌器 0.12.82','斗地主记牌器 0.12.85',1))
(r/'CHANGELOG-v0.12.85.txt').write_text('v0.12.85 / versionCode 192\\n大小王共用底牌身份，余牌两行同时高蓝；同色出牌蓝、异色出牌绿；身份消耗后两行白。三张底牌逐张输出识别成功或失败原因，不输出像素统计、ROI、置信度或阈值。\\n')
(r/'王炸联动规则验证-v0.12.85.txt').write_text('底牌任一王未出时，大王与小王余牌同时高蓝；同色王历史蓝，异色王历史绿；王身份消耗后两行同时白。底牌每一张分别记录点数/花色成功或失败原因。\\n')
print('PATCH_OK')
