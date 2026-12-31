from pathlib import Path
import sys

root = Path(sys.argv[1])

def replace_once(path, old, new, label):
    p = root / path
    s = p.read_text()
    if old not in s:
        raise SystemExit(f"PATCH FAILED: {label} block not found in {path}")
    p.write_text(s.replace(old, new, 1))

# 1) Bottom recognition: a merely suspected vertical Joker must not suppress
# ordinary rank matching unless the Joker template actually confirms it.
replace_once(
    "app/src/main/java/com/example/doudizhucounter/CardImageRecognizer.kt",
    """            // A likely stacked JOKER glyph must never fall through to ordinary J/9 matching.
            val rankMatch = if (jokerRank == null && !jokerCandidate) {
                try { matcher.matchBottomRank(rankBitmap,0.52f,0.02f) } finally { rankBitmap.recycle() }
            } else { rankBitmap.recycle(); null }""",
    """            // Only a positively matched Joker is a Joker. Ambiguous vertical candidates
            // must still pass through ordinary rank matching (for example 4♣).
            val rankMatch = if (jokerRank == null) {
                try { matcher.matchBottomRank(rankBitmap,0.52f,0.02f) } finally { rankBitmap.recycle() }
            } else { rankBitmap.recycle(); null }""",
    "bottom Joker candidate gate"
)
p = root / "app/src/main/java/com/example/doudizhucounter/CardImageRecognizer.kt"
s = p.read_text()
s = s.replace(
    'else -> if (jokerCandidate) "疑似竖排王字母但样板未能确认，禁止按普通点数识别" else "王牌样板未命中且普通点数未通过原有门槛"',
    'else -> if (jokerCandidate) "疑似竖排王候选未命中；普通点数也未通过匹配门槛" else "王牌样板未命中且普通点数未通过原有门槛"',
    1
)
p.write_text(s)

# 2) Improve miniature bottom-rank matching by comparing the native glyph and
# antialiased 3x enlargement, without lowering the established acceptance gates.
p = root / "app/src/main/java/com/example/doudizhucounter/CardTemplateMatcher.kt"
s = p.read_text()
start = s.index("    fun matchBottomRank(")
end = s.index("    /** Bottom-card suit match", start)
method = """    fun matchBottomRank(glyph: Bitmap, minConfidence: Float = 0.52f, minMargin: Float = 0.02f): Match? {
        if (templates.isEmpty()) return null
        val nativeCandidate = normalize(glyph)
        val enlarged = Bitmap.createScaledBitmap(glyph, (glyph.width * 3).coerceAtLeast(1),
            (glyph.height * 3).coerceAtLeast(1), true)
        val enlargedCandidate = try { normalize(enlarged) } finally { enlarged.recycle() }
        // Mini-card ranks are tiny: compare native and antialiased 3x versions.
        // Keep the original score gates to avoid guessing uncertain ranks.
        val candidates = listOf(nativeCandidate, enlargedCandidate)
        val rankTemplates = templates.filter { it.rank !in setOf("大", "小", "8") } + bottomRankTemplates
        val scores = rankTemplates.map { template ->
            val score = candidates.maxOf { candidate ->
                var value = similarity(candidate.pixels, template.normalized.pixels)
                if (template.rank == "3") value += if (candidate.holes == 0) 0.12f else -0.18f
                if (template.rank == "9") value += if (candidate.holes >= 1) 0.12f else -0.18f
                value
            }
            template to score
        }.groupBy { it.first.rank }.mapValues { (_, variants) -> variants.maxOf { it.second } }
            .toList().sortedByDescending { it.second }
        val best = scores.firstOrNull() ?: return null
        val second = scores.getOrNull(1)?.second ?: 0f
        val margin = best.second - second
        if (best.second < minConfidence || margin < minMargin) return null
        return Match(best.first, best.second, margin)
    }

"""
p.write_text(s[:start] + method + s[end:])

# 3) Remaining-card tint: ordinary ranks are blue only at exactly four remaining.
# A bottom Joker makes BOTH Joker rows blue while each still has one remaining;
# after either Joker is played, the linked bottom-Joker tracking is consumed.
p = root / "app/src/main/java/com/example/doudizhucounter/CardCounter.kt"
s = p.read_text()
old = """                    val tracked = candidates.first()
                    if (tracked.rank == rank) {"""
new = """                    val tracked = candidates.firstOrNull { it.rank == rank } ?: candidates.first()
                    if (tracked.rank == rank) {"""
if old not in s: raise SystemExit("PATCH FAILED: Joker history identity selection not found")
s = s.replace(old, new, 1)
old = """                    trackedBottomCards = trackedBottomCards.toMutableList().also { it.remove(tracked) }
                    actions.add("大小王底牌联动身份已消耗；余牌区大王和小王同时取消高蓝")"""
new = """                    trackedBottomCards = trackedBottomCards.filterNot { it.rank == "大" || it.rank == "小" }
                    actions.add("任意一张王已打出；大小王联动高亮身份同时消耗；余牌区大王和小王同时恢复高白")"""
if old not in s: raise SystemExit("PATCH FAILED: linked Joker consumption block not found")
s = s.replace(old, new, 1)
old = """        return CounterViewState(remaining, upperHistory.toList(), lowerHistory.toList(), trackedBottomCards.map { it.rank }.toSet())"""
new = """        val trackedRanks = trackedBottomCards.map { it.rank }.toMutableSet()
        if (trackedBottomCards.any { it.rank == "大" || it.rank == "小" }) {
            trackedRanks.add("大")
            trackedRanks.add("小")
        }
        return CounterViewState(remaining, upperHistory.toList(), lowerHistory.toList(), trackedRanks)"""
if old not in s: raise SystemExit("PATCH FAILED: view state tracked ranks block not found")
s = s.replace(old, new, 1)
p.write_text(s)

# 4) Render the exact requested blue rules.
p = root / "app/src/main/java/com/example/doudizhucounter/CaptureService.kt"
s = p.read_text()
old = """            val highlight = count == 4
            val bottomRisk = rank in state.trackedBottomRanks && count > 0
            val tint = when { bottomRisk -> 0xFF2196F3.toInt(); highlight -> 0xFF39FF14.toInt(); else -> Color.WHITE }"""
new = """            val isJoker = rank == "大" || rank == "小"
            val jokerLinked = isJoker && rank in state.trackedBottomRanks && count == 1
            val ordinaryFour = !isJoker && count == 4
            val tint = if (jokerLinked || ordinaryFour) 0xFF2196F3.toInt() else Color.WHITE"""
if old not in s: raise SystemExit("PATCH FAILED: remaining-card tint block not found")
p.write_text(s.replace(old, new, 1))

# 5) Bump both app version identifiers and visible in-app label.
p = root / "app/build.gradle.kts"
s = p.read_text()
if 'versionCode = 192' not in s or 'versionName = "0.12.85"' not in s:
    raise SystemExit("PATCH FAILED: unexpected 0.12.85 version metadata")
s = s.replace('versionCode = 192', 'versionCode = 195', 1)
s = s.replace('versionName = "0.12.85"', 'versionName = "0.12.88"', 1)
p.write_text(s)

p = root / "app/src/main/java/com/example/doudizhucounter/MainActivity.kt"
s = p.read_text()
if "斗地主记牌器 0.12.85" not in s:
    raise SystemExit("PATCH FAILED: visible app version label not found")
p.write_text(s.replace("斗地主记牌器 0.12.85", "斗地主记牌器 0.12.88", 1))

(root / "CHANGELOG-v0.12.88.txt").write_text(
    "斗地主记牌器 v0.12.88（versionCode 195）\n"
    "- 本版以 v0.12.85 完整源码、资源样板和配置为唯一基础。\n"
    "- 普通点数余牌仅在剩余4张时显示高蓝。\n"
    "- 底牌含任意一张王时，大王/小王两行在各余1张时同时高蓝；上家或下家打出任意一张王后，两行同时恢复高白。\n"
    "- 打出与底牌王同身份的王，出牌记录高蓝；打出另一张王，出牌记录高绿。\n"
    "- 修复疑似王候选误拦截普通点数，并增加底牌小字原图/3倍抗锯齿图匹配，保持原有识别门槛。\n"
    "- 不改变自己的手牌识别和上下家常规出牌识别路径。\n"
)
(root / "大小王与余牌高亮规则-v0.12.88.txt").write_text(
    "验证规则：\n"
    "1. 普通点数只有余牌数恰好为4时，点数和数量均显示高蓝；少于4或为0均高白。\n"
    "2. 底牌中只要有大王或小王之一，大小王两行在各自余牌数为1时同时高蓝。\n"
    "3. 上家/下家打出任意一张王后，大小王联动身份一次性消耗，两行同时恢复高白。\n"
    "4. 出牌记录中的王若与底牌王身份相同则高蓝；另一张王则高绿。\n"
    "5. 普通牌历史记录仍按既有底牌点数/花色身份规则处理。\n"
)
print("PATCH_OK: v0.12.88 from v0.12.85")
