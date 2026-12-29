from pathlib import Path
import sys

root = Path(sys.argv[1])

matcher = root / "app/src/main/java/com/example/doudizhucounter/CardTemplateMatcher.kt"
s = matcher.read_text(encoding="utf-8")
old = """    fun matchOpponentJoker(glyph: Bitmap): String? {
        if (opponentJokerTemplates.isEmpty()) return null
        val candidate = normalize(glyph)
        val scores = opponentJokerTemplates.groupBy { it.rank }.mapValues { (_, variants) ->
            variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) }
        }.toList().sortedByDescending { it.second }
        val best = scores.firstOrNull() ?: return null
        if (best.second < 0.20f) return null
        return when {
            candidate.redRatio >= 0.20f -> "大"
            candidate.redRatio < 0.10f -> "小"
            else -> best.first
        }
    }
"""
new = """    fun matchOpponentJoker(glyph: Bitmap, protectSmallSample: Boolean = false): String? {
        if (opponentJokerTemplates.isEmpty()) return null
        val candidate = normalize(glyph)
        val scores = opponentJokerTemplates.groupBy { it.rank }.mapValues { (_, variants) ->
            variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) }
        }.toList().sortedByDescending { it.second }
        val best = scores.firstOrNull() ?: return null
        if (best.second < 0.20f) return null
        // On the upper player's small-Joker path, trust the dedicated real-game
        // small-Joker sample. Red pixels from compression/nearby card artwork must
        // not promote that matched Small Joker to Big Joker.
        if (protectSmallSample && best.first == "小") return "小"
        return when {
            candidate.redRatio >= 0.20f -> "大"
            candidate.redRatio < 0.10f -> "小"
            else -> best.first
        }
    }
"""
if old not in s: raise RuntimeError("Expected v0.12.38 opponent matcher not found")
s=s.replace(old,new,1)
matcher.write_text(s,encoding="utf-8")

recognizer = root / "app/src/main/java/com/example/doudizhucounter/CardImageRecognizer.kt"
s = recognizer.read_text(encoding="utf-8")
s=s.replace('''        useOpponentSamples: Boolean = false,
        debugTag: String = ""
''','''        useOpponentSamples: Boolean = false,
        protectUpperSmallSample: Boolean = false
''',1)
s=s.replace('''                if(useOpponentSamples) matcher.matchOpponentJoker(bitmap) else matcher.matchJoker(bitmap)
''','''                if(useOpponentSamples) matcher.matchOpponentJoker(bitmap, protectSmallSample = protectUpperSmallSample) else matcher.matchJoker(bitmap)
''',1)
old = '''            val rank=when {
                redRatio>=0.18f -> "大"
                redRatio<=0.08f && inkCount>0 -> "小"
                else -> template
            }
            if(debugTag.isNotEmpty()) android.util.Log.i(debugTag,
                "bounds="+left+","+top+","+right+","+bottom+" parts="+group.size+
                " redRatio="+redRatio+" ink="+inkCount+" sample="+template+" final="+rank)
'''
new = '''            val rank=if(protectUpperSmallSample && template=="小") "小" else when {
                redRatio>=0.18f -> "大"
                redRatio<=0.08f && inkCount>0 -> "小"
                else -> template
            }
'''
if old not in s: raise RuntimeError("Expected v0.12.38 recognizer rank/debug block not found")
s=s.replace(old,new,1)
recognizer.write_text(s,encoding="utf-8")

capture = root / "app/src/main/java/com/example/doudizhucounter/CaptureService.kt"
s = capture.read_text(encoding="utf-8")
s=s.replace('''    private var lastUpperJokerDiagnostic = ""
    private var lastLowerJokerDiagnostic = ""
    private var lastLowerJokerDiagnosticAt = 0L
''',"",1)
s=s.replace("// 日志记录底牌识别及三种指定的大小王诊断，不记录普通牌日志。","// 日志只记录底牌识别信息，不记录上下家出牌诊断。",1)
a=s.find("    private val lastInAppJokerLogs = mutableMapOf<String, String>()")
b=s.find("    override fun onCreate()",a)
if a<0 or b<0: raise RuntimeError("Joker diagnostic logger block not found")
s=s[:a]+s[b:]

old='''            val upperJokers = try { imageRecognizer.recognizeJokers(upperJokerZone, requireStackedLetters = true, useOpponentSamples = true, debugTag = "JOKER_UPPER_SMALL") } finally { upperJokerZone.recycle() }
            val upperOrdinary = imageRecognizer.recognize(zones[0].second, 0.52f, 0.64f, 0.018f, false, 1.0f, upperJokers.map { it.first })
                      val upperNow = upperJokers.map { it.second } + upperOrdinary
            val upperJokerState = upperJokers.joinToString(";") { "${it.second}@${it.first.left},${it.first.top},${it.first.right},${it.first.bottom}" }
            if (upperJokerState != lastUpperJokerDiagnostic) {
                jokerRecognitionLog("upper-small", "上家小王诊断：王牌识别=" + upperJokerState +
                    "；王牌数量=" + upperJokers.size + "；最终出牌=" + upperNow)
                lastUpperJokerDiagnostic = upperJokerState
            }
'''
new='''            val upperJokers = try { imageRecognizer.recognizeJokers(upperJokerZone, requireStackedLetters = true, useOpponentSamples = true, protectUpperSmallSample = true) } finally { upperJokerZone.recycle() }
            val upperOrdinary = imageRecognizer.recognize(zones[0].second, 0.52f, 0.64f, 0.018f, false, 1.0f, upperJokers.map { it.first })
            val upperNow = upperJokers.map { it.second } + upperOrdinary
'''
if old not in s: raise RuntimeError("Expected v0.12.38 upper Joker recognition/log block not found")
s=s.replace(old,new,1)
s=s.replace('''            val lowerJokers = try { imageRecognizer.recognizeJokers(lowerJokerZone, requireStackedLetters = true, useOpponentSamples = true, debugTag = "JOKER_LOWER_COLOR") } finally { lowerJokerZone.recycle() }
''','''            val lowerJokers = try { imageRecognizer.recognizeJokers(lowerJokerZone, requireStackedLetters = true, useOpponentSamples = true) } finally { lowerJokerZone.recycle() }
''',1)
old='''            val lowerJokerState = lowerJokers.joinToString(";") { "${it.second}@${it.first.left},${it.first.top},${it.first.right},${it.first.bottom}" }
            val lowerDiagNow = android.os.SystemClock.uptimeMillis()
            if (lowerJokerState != lastLowerJokerDiagnostic) {
                if (lowerJokers.size >= 2) jokerRecognitionLog("lower-bomb-scan",
                    "下家王炸诊断：识别到两列王牌=" + lowerJokerState + "；最终出牌=" + lowerNow)
                if (lowerJokers.any { it.second == "小" }) jokerRecognitionLog("lower-small-color",
                    "下家小王颜色诊断：识别=" + lowerJokerState + "；最终出牌=" + lowerNow)
                lastLowerJokerDiagnostic = lowerJokerState
                lastLowerJokerDiagnosticAt = lowerDiagNow
            }
'''
if old not in s: raise RuntimeError("Expected v0.12.38 lower Joker diagnostic block not found")
s=s.replace(old,"",1)
a=s.find("            val jokerDelta = delta.filter")
b=s.find("                    if (accepted) {",a)
if a<0 or b<0: raise RuntimeError("Expected ledger Joker diagnostics not found")
ledger=s[a:b]
if "jokerRecognitionLog" not in ledger: raise RuntimeError("Ledger diagnostic block mismatch")
s=s[:a]+'''                    val accepted = delta.isNotEmpty() && delta.size <= 20 && counter.addPlayed(side, delta, deltaSuits)
'''+s[b:]
capture.write_text(s,encoding="utf-8")

main = root / "app/src/main/java/com/example/doudizhucounter/MainActivity.kt"
s = main.read_text(encoding="utf-8")
s=s.replace("日志记录底牌识别及上家小王、下家王炸、下家小王扣牌三种诊断，可查看、复制和清空。","日志只显示底牌识别信息，可查看、复制和清空。")
s=s.replace("日志记录底牌识别及三种指定的大小王诊断，不记录普通牌日志。","日志只显示底牌识别信息，不记录上下家出牌信息。")
s=s.replace("斗地主记牌器 0.12.38","斗地主记牌器 0.12.41")
main.write_text(s,encoding="utf-8")

gradle=root/"app/build.gradle.kts"
s=gradle.read_text(encoding="utf-8")
if 'versionName = "0.12.38"' not in s or "versionCode = 145" not in s:
    raise RuntimeError("The supplied source is not the exact v0.12.38 baseline")
s=s.replace("versionCode = 145","versionCode = 148",1).replace('versionName = "0.12.38"','versionName = "0.12.41"',1)
gradle.write_text(s,encoding="utf-8")

# Guard against accidental edits to unrelated opponent logic and own-hand call paths.
assert 'protectUpperSmallSample = true' in capture.read_text(encoding="utf-8")
assert 'useOpponentSamples = true) } finally { lowerJokerZone.recycle() }' in capture.read_text(encoding="utf-8")
assert 'if(protectUpperSmallSample && template=="小") "小" else when' in recognizer.read_text(encoding="utf-8")
assert 'private fun bottomRecognitionLog(message: String)' in capture.read_text(encoding="utf-8")
assert 'jokerRecognitionLog' not in capture.read_text(encoding="utf-8")
print("Applied narrow v0.12.41 patch from exact v0.12.38: protect only upper small-Joker sample from red-pixel promotion; preserve lower/own recognition; bottom-card logs only.")
