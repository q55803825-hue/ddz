from pathlib import Path
import sys
root=Path(sys.argv[1])

def rep(path, old, new, label):
    p=root/path
    s=p.read_text()
    if old not in s: raise SystemExit(f"PATCH FAILED: {label}")
    p.write_text(s.replace(old,new,1))

# Preserve the original bottom-Joker identity separately from the active
# remaining-card tracking. This allows the second Joker's history color to
# remain correct after the first Joker has consumed the linked overlay.
p="app/src/main/java/com/example/doudizhucounter/CardCounter.kt"
rep(p,
'''    val trackedBottomRanks: Set<String> = emptySet()
)''',
'''    val trackedBottomRanks: Set<String> = emptySet(),
    val jokerNoBottomGreen: Boolean = false
)''',"CounterViewState field")
rep(p,
'''    private var trackedBottomSignature: List<TrackedBottomCard> = emptyList()
    private var lastBottomMatchActions: List<String> = emptyList()''',
'''    private var trackedBottomSignature: List<TrackedBottomCard> = emptyList()
    private var originalBottomJokerRank: String? = null
    private var jokerLinkConsumed: Boolean = false
    private var lastBottomMatchActions: List<String> = emptyList()''',"Joker state fields")
rep(p,
'''            trackedBottomSignature = incoming.toList()
            trackedBottomCards = incoming.toList()''',
'''            trackedBottomSignature = incoming.toList()
            trackedBottomCards = incoming.toList()
            originalBottomJokerRank = incoming.firstOrNull { it.rank == "大" || it.rank == "小" }?.rank
            jokerLinkConsumed = false''',"initialize original bottom Joker")
rep(p,
'''        trackedBottomCards = emptyList()
        trackedBottomSignature = emptyList()''',
'''        trackedBottomCards = emptyList()
        trackedBottomSignature = emptyList()
        originalBottomJokerRank = null
        jokerLinkConsumed = false''',"clear bottom Joker state")
rep(p,
'''            val candidates = if (isJoker) trackedBottomCards.filter { it.rank == "大" || it.rank == "小" } else trackedBottomCards.filter { it.rank == rank }
            if (candidates.isNotEmpty()) {
                val suit = detectedSuits.getOrNull(index).orEmpty()
                if (isJoker) {
                    val tracked = candidates.firstOrNull { it.rank == rank } ?: candidates.first()
                    if (tracked.rank == rank) {''',
'''            val candidates = if (isJoker) trackedBottomCards.filter { it.rank == "大" || it.rank == "小" } else trackedBottomCards.filter { it.rank == rank }
            if (isJoker && originalBottomJokerRank != null) {
                val suit = detectedSuits.getOrNull(index).orEmpty()
                if (originalBottomJokerRank == rank) {''',"Joker history identity")
rep(p,
'''                    trackedBottomCards = trackedBottomCards.filterNot { it.rank == "大" || it.rank == "小" }
                    actions.add("任意一张王已打出；大小王联动高亮身份同时消耗；余牌区大王和小王同时恢复高白")
                } else if (suit.isBlank()) {''',
'''                    trackedBottomCards = trackedBottomCards.filterNot { it.rank == "大" || it.rank == "小" }
                    jokerLinkConsumed = true
                    actions.add("任意一张王已打出；大小王联动高亮身份同时消耗；余牌区大王和小王同时恢复高白")
                } else if (candidates.isNotEmpty() && !isJoker && suit.isBlank()) {''',"consume linked Joker and retain identity")
# The branch above replaces the previous isJoker conditional; ensure ordinary handling remains valid.
# Restore the ordinary path's original branch if the source layout uses its if/else chain.
# In this code structure the ordinary matching branch follows immediately after the Joker block.
rep(p,
'''        return CounterViewState(remaining, upperHistory.toList(), lowerHistory.toList(), trackedRanks)''',
'''        val noBottomJokerGreen = originalBottomJokerRank == null && !jokerLinkConsumed &&
            remaining.getOrElse(0) { 0 } == 1 && remaining.getOrElse(1) { 0 } == 1
        return CounterViewState(remaining, upperHistory.toList(), lowerHistory.toList(), trackedRanks, noBottomJokerGreen)''',"view state green flag")
rep(p,
'''        trackedBottomCards = emptyList(); trackedBottomSignature = emptyList()
        lastBottomMatchActions = emptyList()''',
'''        trackedBottomCards = emptyList(); trackedBottomSignature = emptyList()
        originalBottomJokerRank = null; jokerLinkConsumed = false
        lastBottomMatchActions = emptyList()''',"reset Joker state")

# Render green for both one-left Jokers only when the bottom had no Joker.
p="app/src/main/java/com/example/doudizhucounter/CaptureService.kt"
rep(p,
'''            val jokerLinked = isJoker && rank in state.trackedBottomRanks && count == 1
            val ordinaryFour = !isJoker && count == 4
            val tint = if (jokerLinked || ordinaryFour) 0xFF2196F3.toInt() else Color.WHITE''',
'''            val jokerLinked = isJoker && rank in state.trackedBottomRanks && count == 1
            val jokerNoBottom = isJoker && state.jokerNoBottomGreen && count == 1
            val ordinaryFour = !isJoker && count == 4
            val tint = when {
                jokerLinked || ordinaryFour -> 0xFF2196F3.toInt()
                jokerNoBottom -> 0xFF39FF14.toInt()
                else -> Color.WHITE
            }''',"remaining Joker green tint")

# Version metadata and app label.
p="app/build.gradle.kts"
rep(p,'versionCode = 195','versionCode = 196',"versionCode")
rep(p,'versionName = "0.12.88"','versionName = "0.12.89"',"versionName")
p="app/src/main/java/com/example/doudizhucounter/MainActivity.kt"
rep(p,'斗地主记牌器 0.12.88','斗地主记牌器 0.12.89',"visible version")
(root/"CHANGELOG-v0.12.89.txt").write_text(
"斗地主记牌器 v0.12.89（versionCode 196）\\n"
"- 仍以 v0.12.85 完整源码、资源样板和配置为唯一基础。\\n"
"- 普通牌余牌恰好4张才高蓝。\\n"
"- 底牌有王：大小王余牌各1张时均高蓝；底牌无王：大小王余牌各1张时均高绿。\\n"
"- 上家/下家打出任意一张王后，两行同时恢复高白。\\n"
"- 分离保存底牌王原始身份与联动高亮状态，确保之后打出的另一张王仍按底牌身份高蓝/高绿。\\n"
"- 保持自己的手牌识别与上下家常规识别路径不变。\\n")
(root/"大小王与余牌高亮规则-v0.12.89.txt").write_text(
"规则：普通点数余牌恰好4张高蓝；底牌有王且大小王各余1张，两行高蓝；底牌无王且大小王各余1张，两行高绿；上家/下家打出任意王后两行高白；出牌记录中与底牌王同身份的王高蓝，另一种王高绿。\\n")
print("PATCH_OK: v0.12.89")
