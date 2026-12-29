from pathlib import Path
import sys

root = Path(sys.argv[1])

cap = root / "app/src/main/java/com/example/doudizhucounter/CaptureService.kt"
s = cap.read_text(encoding="utf-8")

# Keep bottom-card recognition logging, remove all opponent Joker diagnostics.
s = s.replace(
    "// 日志记录底牌识别及三种指定的大小王诊断，不记录普通牌日志。",
    "// 日志只记录底牌识别信息，不记录上下家出牌诊断。"
)
s = "\n".join(line for line in s.splitlines() if not any(name in line for name in (
    "lastUpperJokerDiagnostic", "lastLowerJokerDiagnostic", "lastLowerJokerDiagnosticAt"
))) + "\n"

a = s.find("    private val lastInAppJokerLogs = mutableMapOf<String, String>()")
if a >= 0:
    b = s.find("    override fun onCreate()", a)
    if b < 0:
        raise RuntimeError("Joker diagnostic helper boundary not found")
    s = s[:a] + s[b:]

a = s.find("            val upperJokerState =")
b = s.find("            val lowerJokerWidth =", a)
if a < 0 or b < 0:
    raise RuntimeError("Upper Joker diagnostic block not found")
s = s[:a] + s[b:]

a = s.find("            val lowerJokerState =")
b = s.find("            // 不再扫描三个头像上方的地主标识。", a)
if a < 0 or b < 0:
    raise RuntimeError("Lower Joker diagnostic block not found")
s = s[:a] + s[b:]

a = s.find("                    val jokerDelta = delta.filter")
b = s.find("                    if (accepted) {", a)
if a < 0 or b < 0:
    raise RuntimeError("Joker ledger diagnostic block not found")
s = s[:a] + (
    "                    val accepted = delta.isNotEmpty() && delta.size <= 20 && "
    "counter.addPlayed(side, delta, deltaSuits)\n"
) + s[b:]

s = s.replace(', debugTag = "JOKER_UPPER_SMALL"', "")
s = s.replace(', debugTag = "JOKER_LOWER_COLOR"', "")
s = "\n".join(line for line in s.splitlines() if line.strip() != "import android.util.Log") + "\n"
cap.write_text(s, encoding="utf-8")

rec = root / "app/src/main/java/com/example/doudizhucounter/CardImageRecognizer.kt"
rs = rec.read_text(encoding="utf-8")
old = """            val rank=when {
                redRatio>=0.18f -> "大"
                redRatio<=0.08f && inkCount>0 -> "小"
                else -> template
            }
            if(debugTag.isNotEmpty()) android.util.Log.i(debugTag,
                "bounds="+left+","+top+","+right+","+bottom+" parts="+group.size+
                " redRatio="+redRatio+" ink="+inkCount+" sample="+template+" final="+rank)
"""
new = """            // Opponent Jokers must follow the six dedicated real-game samples.
            // Do not let red-pixel ratios override a sample match: card artwork and
            // antialiasing can add red pixels to a Small Joker crop.
            val rank = if (requireStackedLetters && useOpponentSamples) template else when {
                redRatio>=0.18f -> "大"
                redRatio<=0.08f && inkCount>0 -> "小"
                else -> template
            }
"""
if old not in rs:
    raise RuntimeError("CardImageRecognizer rank/debug block not found")
rs = rs.replace(old, new, 1)
rs = "\n".join(line for line in rs.splitlines() if "debugTag: String = " not in line) + "\n"
rec.write_text(rs, encoding="utf-8")

matcher = root / "app/src/main/java/com/example/doudizhucounter/CardTemplateMatcher.kt"
ms = matcher.read_text(encoding="utf-8")
start = ms.find("    fun matchOpponentJoker(")
end = ms.find("    private fun normalize(", start)
if start < 0 or end < 0:
    raise RuntimeError("Opponent Joker matcher boundaries not found")
new_method = """    fun matchOpponentJoker(glyph: Bitmap): String? {
        if (opponentJokerTemplates.isEmpty()) return null
        val candidate = normalize(glyph)
        val scores = opponentJokerTemplates.groupBy { it.rank }.mapValues { (_, variants) ->
            variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) }
        }.toList().sortedByDescending { it.second }
        val best = scores.firstOrNull() ?: return null
        if (best.second < 0.20f) return null
        // The dedicated opponent samples decide the Joker rank; red-pixel ratios never override them.
        return best.first
    }

"""
ms = ms[:start] + new_method + ms[end:]
matcher.write_text(ms, encoding="utf-8")

main = root / "app/src/main/java/com/example/doudizhucounter/MainActivity.kt"
m = main.read_text(encoding="utf-8")
m = m.replace(
    "日志记录底牌识别及上家小王、下家王炸、下家小王扣牌三种诊断，可查看、复制和清空。",
    "日志只记录底牌识别信息，可查看、复制和清空。"
)
m = m.replace(
    "日志记录底牌识别及三种指定的大小王诊断，不记录普通牌日志。",
    "日志只记录底牌识别信息，不记录上下家出牌诊断。"
)
m = m.replace("斗地主记牌器 0.12.38", "斗地主记牌器 0.12.40")
main.write_text(m, encoding="utf-8")

gradle = root / "app/build.gradle.kts"
gs = gradle.read_text(encoding="utf-8")
if 'versionName = "0.12.38"' not in gs or "versionCode = 145" not in gs:
    raise RuntimeError("Baseline version metadata is not v0.12.38 / 145")
gs = gs.replace("versionCode = 145", "versionCode = 147", 1)
gs = gs.replace('versionName = "0.12.38"', 'versionName = "0.12.40"', 1)
gradle.write_text(gs, encoding="utf-8")

print("Patched v0.12.38 -> v0.12.40; opponent Joker samples are authoritative; bottom-card logs only; own-hand recognition unchanged.")
