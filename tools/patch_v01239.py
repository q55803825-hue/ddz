from pathlib import Path
import sys

root = Path(sys.argv[1])

cap = root / "app/src/main/java/com/example/doudizhucounter/CaptureService.kt"
s = cap.read_text(encoding="utf-8")

# Remove the three in-app Joker diagnostic helpers/state, keeping bottom-card logging.
for marker in ("lastUpperJokerDiagnostic", "lastLowerJokerDiagnostic"):
    lines = s.splitlines(True)
    s = "".join(line for line in lines if marker not in line)

a = s.find("    private val lastInAppJokerLogs = mutableMapOf<String, String>()")
if a >= 0:
    b = s.find("    override fun onCreate()", a)
    if b < 0:
        raise RuntimeError("Joker log helper end not found")
    s = s[:a] + s[b:]

a = s.find("            val upperJokerState = upperJokers.joinToString")
b = s.find("            // 不再扫描三个头像上方的地主标识。", a)
if a < 0 or b < 0:
    raise RuntimeError("Opponent Joker diagnostic section not found")
replacement = """            val lowerJokerWidth = zones[1].second.width
            val lowerJokerZone = Bitmap.createBitmap(zones[1].second, 0, 0, lowerJokerWidth, zones[1].second.height)
            val lowerJokers = try { imageRecognizer.recognizeJokers(lowerJokerZone, requireStackedLetters = true) } finally { lowerJokerZone.recycle() }
            val lowerOrdinary = imageRecognizer.recognize(zones[1].second, 0.52f, 0.64f, 0.018f, false, 1.0f, lowerJokers.map { it.first })
            val lowerNow = lowerJokers.map { it.second } + lowerOrdinary
"""
s = s[:a] + replacement + s[b:]

a = s.find("                    val jokerDelta = delta.filter")
b = s.find("                    if (accepted) {", a)
if a < 0 or b < 0:
    raise RuntimeError("Joker ledger diagnostics block not found")
s = s[:a] + "                    val accepted = delta.isNotEmpty() && delta.size <= 20 && counter.addPlayed(side, delta, deltaSuits)\n" + s[b:]

s = s.replace('requireStackedLetters = true, useOpponentSamples = true, debugTag = "JOKER_UPPER_SMALL"', "requireStackedLetters = true")
s = s.replace('requireStackedLetters = true, useOpponentSamples = true, debugTag = "JOKER_LOWER_COLOR"', "requireStackedLetters = true")
s = s.replace("requireStackedLetters = true, useOpponentSamples = true", "requireStackedLetters = true")
s = s.replace("日志记录底牌识别及上家小王、下家王炸、下家小王扣牌三种诊断，可查看、复制和清空。", "日志只记录底牌识别信息，可查看、复制和清空。")
cap.write_text(s, encoding="utf-8")

rec = root / "app/src/main/java/com/example/doudizhucounter/CardImageRecognizer.kt"
rs = rec.read_text(encoding="utf-8")
old = """            val template=try {
                if(useOpponentSamples) matcher.matchOpponentJoker(bitmap) else matcher.matchJoker(bitmap)
            } finally { bitmap.recycle() }
            val rank=when {
                redRatio>=0.18f -> "大"
                redRatio<=0.08f && inkCount>0 -> "小"
                else -> template
            }
            if(debugTag.isNotEmpty()) android.util.Log.i(debugTag,
                "bounds="+left+","+top+","+right+","+bottom+" parts="+group.size+
                " redRatio="+redRatio+" ink="+inkCount+" sample="+template+" final="+rank)
"""
new = """            // Opponent Joker: ignore legacy stripe crops; classify only stacked letter glyphs.
            val template=try {
                if (requireStackedLetters) null else matcher.matchJoker(bitmap)
            } finally { bitmap.recycle() }
            val rank=if (requireStackedLetters) {
                when {
                    inkCount >= 12 && redRatio >= 0.35f -> "大"
                    inkCount >= 12 && redRatio <= 0.08f -> "小"
                    else -> null
                }
            } else when {
                redRatio>=0.18f -> "大"
                redRatio<=0.08f && inkCount>0 -> "小"
                else -> template
            }
"""
if old not in rs:
    raise RuntimeError("v0.12.38 Joker matcher block not found")
rec.write_text(rs.replace(old, new, 1), encoding="utf-8")

main = root / "app/src/main/java/com/example/doudizhucounter/MainActivity.kt"
ms = main.read_text(encoding="utf-8")
ms = ms.replace("日志记录底牌识别及上家小王、下家王炸、下家小王扣牌三种诊断，可查看、复制和清空。", "日志只记录底牌识别信息，可查看、复制和清空。")
main.write_text(ms, encoding="utf-8")

gradle = root / "app/build.gradle.kts"
gs = gradle.read_text(encoding="utf-8")
if "versionCode = 145" not in gs or 'versionName = "0.12.38"' not in gs:
    raise RuntimeError("Baseline version metadata is not v0.12.38 / 145")
gradle.write_text(gs.replace("versionCode = 145", "versionCode = 146").replace('versionName = "0.12.38"', 'versionName = "0.12.39"'), encoding="utf-8")
print("Patched v0.12.38 -> v0.12.39; own-hand recognition branch untouched.")
