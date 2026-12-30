from pathlib import Path
import sys
root=Path(sys.argv[1]); base=root/'app/src/main/java/com/example/doudizhucounter'
cap=base/'CaptureService.kt'; cnt=base/'CardCounter.kt'; main=base/'MainActivity.kt'; gradle=root/'app/build.gradle.kts'
s=cap.read_text()
a=s.index('    private fun logBottomRecognitionProgress() {'); b=s.index('\n    override fun onCreate()',a)
s=s[:a]+'    // Bottom-card OCR diagnostics are intentionally hidden from the in-app log.\n    private fun logBottomRecognitionProgress() { }\n'+s[b:]
old='''                    val delta = multisetDelta(now, old)
                    val deltaSuits = suitsForDelta(now, currentSuits, old, oldSuits)
                    val accepted = delta.isNotEmpty() && delta.size <= 20 && counter.addPlayed(side, delta, deltaSuits)
                    if (side == "upper" && accepted && delta.contains("小")) {
                    }
                    if (accepted) {
                        previous[side] = now; previousSuits[side] = currentSuits
                    } else if (delta.isEmpty()) { previous[side] = now; previousSuits[side] = currentSuits }
'''
new='''                    val delta = multisetDelta(now, old)
                    val deltaSuits = suitsForDelta(now, currentSuits, old, oldSuits)
                    val bottomBefore = counter.trackedBottomCardsSnapshot()
                    val bottomRanksBefore = bottomBefore.map { it.rank }.toSet()
                    val relevant = delta.indices.filter { delta[it] in bottomRanksBefore }
                    val accepted = delta.isNotEmpty() && delta.size <= 20 && counter.addPlayed(side, delta, deltaSuits)
                    if (relevant.isNotEmpty()) {
                        val sideName = if (side == "upper") "上家" else "下家"
                        val cards = relevant.joinToString("、") { i -> delta[i] + deltaSuits.getOrNull(i).orEmpty().ifBlank { "（花色未识别）" } }
                        bottomRecognitionLog("${sideName}打出底牌点数候选：$cards；连续3帧稳定确认；本次新增牌=${delta.joinToString("")}")
                        if (accepted) {
                            val actions = counter.lastBottomMatchActions()
                            if (actions.isNotEmpty()) actions.forEach { bottomRecognitionLog("${sideName}处理结果：$it") }
                            else bottomRecognitionLog("${sideName}处理结果：已记账，但没有可确认的底牌花色匹配；未高绿")
                        } else bottomRecognitionLog("${sideName}处理结果：新增出牌未通过记账校验；未消耗底牌身份、未高绿")
                    }
                    if (accepted) {
                        previous[side] = now; previousSuits[side] = currentSuits
                    } else if (delta.isEmpty()) { previous[side] = now; previousSuits[side] = currentSuits }
'''
if old not in s: raise SystemExit('opponent delta anchor missing')
s=s.replace(old,new,1); cap.write_text(s)
c=cnt.read_text()
needle='    private var trackedBottomSignature: List<TrackedBottomCard> = emptyList()\n'
if needle not in c: raise SystemExit('tracked signature anchor missing')
c=c.replace(needle,needle+'    private var lastBottomMatchActions: List<String> = emptyList()\n',1)
needle='''    @Synchronized fun clearTrackedBottomCards() {
        trackedBottomCards = emptyList()
        trackedBottomSignature = emptyList()
    }
'''
if needle not in c: raise SystemExit('clear anchor missing')
c=c.replace(needle,needle+'''
    @Synchronized fun trackedBottomCardsSnapshot(): List<TrackedBottomCard> = trackedBottomCards.toList()
    @Synchronized fun lastBottomMatchActions(): List<String> = lastBottomMatchActions.toList()
''',1)
needle='''    @Synchronized fun addPlayed(side: String, ranks: List<String>, detectedSuits: List<String> = emptyList()): Boolean {
        if (ranks.isEmpty()) return false
'''
if needle not in c: raise SystemExit('addPlayed anchor missing')
c=c.replace(needle,'''    @Synchronized fun addPlayed(side: String, ranks: List<String>, detectedSuits: List<String> = emptyList()): Boolean {
        lastBottomMatchActions = emptyList()
        if (ranks.isEmpty()) return false
''',1)
old='''        val highlighted = mutableSetOf<Int>()
        if (detectedSuits.size == ranks.size) {
            ranks.forEachIndexed { index, rank ->
                val suit = detectedSuits[index]
                // An empty suit means this glyph was not confidently recognized.
                // Check other cards in this play independently; never guess a suit.
                if (suit.isNotEmpty()) {
                    val trackedIndex = trackedBottomCards.indexOfFirst { it.rank == rank && it.suit == suit }
                    if (trackedIndex >= 0) {
                        highlighted.add(index)
                        trackedBottomCards = trackedBottomCards.toMutableList().also { it.removeAt(trackedIndex) }
                    }
                }
            }
        }
'''
new='''        val highlighted = mutableSetOf<Int>()
        val actions = mutableListOf<String>()
        ranks.forEachIndexed { index, rank ->
            val candidates = trackedBottomCards.filter { it.rank == rank }
            if (candidates.isNotEmpty()) {
                val suit = detectedSuits.getOrNull(index).orEmpty()
                if (suit.isBlank()) {
                    actions.add("识别到点数$rank；对应底牌候选=${candidates.joinToString("、") { it.suit + it.rank }}；花色未识别，未消耗底牌身份、未高绿")
                } else {
                    val trackedIndex = trackedBottomCards.indexOfFirst { it.rank == rank && it.suit == suit }
                    if (trackedIndex >= 0) {
                        val exact = trackedBottomCards[trackedIndex]
                        highlighted.add(index)
                        trackedBottomCards = trackedBottomCards.toMutableList().also { it.removeAt(trackedIndex) }
                        actions.add("识别为$suit$rank；与底牌身份${exact.suit}${exact.rank}精确匹配；已正常记账；已消耗该底牌身份；出牌记录第${index+1}张已设置高绿")
                    } else actions.add("识别为$suit$rank；与待追踪底牌候选${candidates.joinToString("、") { it.suit + it.rank }}花色不一致；已正常记账；未消耗底牌身份、未高绿")
                }
            }
        }
        lastBottomMatchActions = actions.toList()
'''
if old not in c: raise SystemExit('highlight anchor missing')
c=c.replace(old,new,1)
c=c.replace('''        trackedBottomCards = emptyList(); trackedBottomSignature = emptyList()
        lastOwnDeductionReport = ""
''','''        trackedBottomCards = emptyList(); trackedBottomSignature = emptyList()
        lastBottomMatchActions = emptyList()
        lastOwnDeductionReport = ""
''',1)
cnt.write_text(c)
m=main.read_text()
if '0.12.62' not in m: raise SystemExit('main version anchor missing')
m=m.replace('0.12.62','0.12.63',1).replace('日志只记录三张底牌的逐张识别结果及未识别数量，可查看、复制和清空。','日志只显示上家、下家打出与三张底牌点数相同的牌，以及花色识别、底牌精确匹配、记账、底牌身份消耗和高绿执行结果；其他日志不显示，可查看、复制和清空。')
main.write_text(m)
g=gradle.read_text()
if 'versionName = "0.12.62"' not in g or 'versionCode = 169' not in g: raise SystemExit('version baseline mismatch')
g=g.replace('versionName = "0.12.62"','versionName = "0.12.63"',1).replace('versionCode = 169','versionCode = 170',1); gradle.write_text(g)
assert 'trackedBottomCardsSnapshot()' in c and '已设置高绿' in c
print('v0.12.63 focused opponent bottom-card processing log patch applied')
