from pathlib import Path
import sys
root=Path(sys.argv[1])
counter=root/'app/src/main/java/com/example/doudizhucounter/CardCounter.kt'
s=counter.read_text()
old='''        val highlighted = mutableSetOf<Int>() // green: same rank, different suit
        val blueHighlighted = mutableSetOf<Int>() // blue: exact bottom-card identity
        val actions = mutableListOf<String>()
        ranks.forEachIndexed { index, rank ->
            val candidates = trackedBottomCards.filter { it.rank == rank }
            if (candidates.isNotEmpty()) {
                val suit = detectedSuits.getOrNull(index).orEmpty()
                if (rank == "大" || rank == "小") {
                    val trackedIndex = trackedBottomCards.indexOfFirst { it.rank == rank && it.suit == null }
                    if (trackedIndex >= 0) {
                        blueHighlighted.add(index)
                        trackedBottomCards = trackedBottomCards.toMutableList().also { it.removeAt(trackedIndex) }
                        actions.add("识别为${rank}王；与底牌${rank}王身份完全一致；已正常记账并消耗该底牌身份；出牌记录第${index+1}张设置高蓝")
                    }
                } else if (suit.isBlank()) {'''
new='''        val highlighted = mutableSetOf<Int>() // green: same rank, different suit
        val blueHighlighted = mutableSetOf<Int>() // blue: exact bottom-card identity
        val actions = mutableListOf<String>()
        ranks.forEachIndexed { index, rank ->
            val isJoker = rank == "大" || rank == "小"
            val candidates = if (isJoker) trackedBottomCards.filter { it.rank == "大" || it.rank == "小" }
                             else trackedBottomCards.filter { it.rank == rank }
            if (candidates.isNotEmpty()) {
                val suit = detectedSuits.getOrNull(index).orEmpty()
                if (isJoker) {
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
                } else if (suit.isBlank()) {'''
assert old in s, 'CardCounter addPlayed block did not match'
s=s.replace(old,new,1)
old='''    @Synchronized fun trackedBottomRanks(): Set<String> = trackedBottomCards.map { it.rank }.toSet()'''
new='''    @Synchronized fun trackedBottomRanks(): Set<String> {
        val ranks = trackedBottomCards.map { it.rank }.toMutableSet()
        if (trackedBottomCards.any { it.rank == "大" || it.rank == "小" }) {
            ranks.add("大")
            ranks.add("小")
        }
        return ranks
    }'''
assert old in s, 'trackedBottomRanks implementation did not match'
counter.write_text(s.replace(old,new,1))
capture=root/'app/src/main/java/com/example/doudizhucounter/CaptureService.kt'
s=capture.read_text()
old='''            val bothJokersUnseen = jokerRows.size == 2 && jokerRows.all { (it.getChildAt(1) as? TextView)?.text?.toString() == "1" }
            val highlight = count == 4 || (rank in listOf("大", "小") && bothJokersUnseen)
            val bottomRisk = highlight && rank in state.trackedBottomRanks'''
new='''            val highlight = count == 4
            val bottomRisk = rank in state.trackedBottomRanks && count > 0'''
assert old in s, 'Joker renderer gate did not match'
s=s.replace(old,new,1)
start=s.index('    private fun logBottomRecognitionProgress() {')
end=s.index('\\n    // Reject only obviously unusable capture frames',start)
replacement='''    private fun logBottomRecognitionProgress() {
        val detections = cachedBottomDetections.sortedBy { it.slot }.associateBy { it.slot }
        val diagnostics = imageRecognizer.lastBottomRecognitionDiagnostics
        val detailBySlot = diagnostics.mapNotNull { line ->
            val match = Regex("^第(\\\\d+)张底牌：").find(line)
            match?.groupValues?.getOrNull(1)?.toIntOrNull()?.let { it to line }
        }.toMap()
        val logLines = mutableListOf<String>()
        for (slot in 1..3) {
            val card = detections[slot]
            val detail = detailBySlot[slot]
            val failure = when {
                card == null -> "本帧没有返回该张牌的识别结果"
                card.rank == null -> {
                    val reason = detail?.substringAfter("；", "")?.substringBefore("；花色=")
                    "点数识别失败；${reason?.takeIf { it.isNotBlank() } ?: "点数样板未命中或图像不清晰"}"
                }
                card.rank != "大" && card.rank != "小" && card.suit == null -> {
                    val suitReason = detail?.substringAfter("；花色=", "")?.substringAfter("；", "")
                    "点数${card.rank}识别成功；花色识别失败；${suitReason?.takeIf { it.isNotBlank() } ?: "花色样板未能确认"}"
                }
                else -> null
            }
            val line = if (failure != null) "第${slot}张底牌未识别完整：$failure；本帧单独记录，等待重试"
                else {
                    val identity = if (card!!.rank == "大" || card.rank == "小") "${card.rank}王" else "${card.suit}${card.rank}"
                    "第${slot}张底牌识别成功：$identity"
                }
            logLines.add(line)
        }
        val signature = logLines.joinToString("|")
        if (signature == lastBottomRecognitionSignature) return
        lastBottomRecognitionSignature = signature
        logLines.forEach { bottomRecognitionLog(it) }
        val allConfirmed = (1..3).all { slot ->
            val card = detections[slot]
            card != null && card.rank != null && ((card.rank == "大" || card.rank == "小") || card.suit != null)
        }
        bottomRecognitionLog(if (allConfirmed) "三张底牌识别成功" else "存在未识别牌位，已逐张记录失败原因，等待下一帧重试")
    }
'''
s=s[:start]+replacement+s[end:]
gradle=root/'app/build.gradle.kts'
g=gradle.read_text()
assert 'versionCode = 189' in g and 'versionName = "0.12.82"' in g
gradle.write_text(g.replace('versionCode = 189','versionCode = 192',1).replace('versionName = "0.12.82"','versionName = "0.12.85"',1))
main=root/'app/src/main/java/com/example/doudizhucounter/MainActivity.kt'
m=main.read_text()
assert '斗地主记牌器 0.12.82' in m
main.write_text(m.replace('斗地主记牌器 0.12.82','斗地主记牌器 0.12.85',1))
(root/'CHANGELOG-v0.12.85.txt').write_text('斗地主记牌器 v0.12.85（versionCode 192）\\n- 大小王共享底牌身份，余牌两行同时高蓝。\\n- 同色王出牌历史高蓝，异色王出牌历史高绿；身份消耗后两行同时恢复白色。\\n- 底牌三张分别记录识别成功/失败和失败原因，不输出像素统计、ROI尺寸、置信度或阈值。\\n- 不改变自己手牌识别和普通牌识别。\\n')
(root/'王炸联动规则验证-v0.12.85.txt').write_text('底牌大/小王未打出时，余牌大王和小王两行同时高蓝；同色王出牌历史高蓝，异色王出牌历史高绿；王身份消耗后两行同时白色。单张底牌失败按第1/2/3张分别说明点数失败、花色失败或本帧无结果。\\n')
print('PATCHED')
