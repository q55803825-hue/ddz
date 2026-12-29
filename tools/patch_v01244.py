#!/usr/bin/env python3
from pathlib import Path
import base64
import re
import sys

root = Path(sys.argv[1])
repo = Path(__file__).resolve().parent.parent
asset_b64 = repo / "tools/assets/upper_big_joker_template.png.b64"
asset = root / "app/src/main/assets/upper_big_joker_template.png"
asset.parent.mkdir(parents=True, exist_ok=True)
asset.write_bytes(base64.b64decode(asset_b64.read_text(encoding="ascii")))

matcher = root / "app/src/main/java/com/example/doudizhucounter/CardTemplateMatcher.kt"
s = matcher.read_text(encoding="utf-8")
s = s.replace("    private val opponentJokerTemplates: List<Template>\n",
              "    private val opponentJokerTemplates: List<Template>\n    private val upperBigJokerTemplate: Normalized\n", 1)
needle = '''require(opponentJokerTemplates.any { it.rank == "大" } && opponentJokerTemplates.any { it.rank == "小" }) {
    "Opponent Joker sample bank incomplete"
}
    }
'''
replacement = '''require(opponentJokerTemplates.any { it.rank == "大" } && opponentJokerTemplates.any { it.rank == "小" }) {
    "Opponent Joker sample bank incomplete"
}
        val upperBigBitmap = context.assets.open("upper_big_joker_template.png").use {
            android.graphics.BitmapFactory.decodeStream(it)
        } ?: error("Upper Big Joker template missing")
        upperBigJokerTemplate = try {
            val normalized = normalize(upperBigBitmap)
            require(normalized.pixels.count { it != 0 } >= 40 && normalized.redRatio >= 0.70f) {
                "Upper Big Joker template is not a clear red vertical glyph"
            }
            normalized
        } finally { upperBigBitmap.recycle() }
    }
'''
if needle not in s: raise RuntimeError("matcher init insertion point missing")
s = s.replace(needle, replacement, 1)
needle = "    /** Uses only the six real-game samples reserved for opponent Joker detection. */\n"
method = '''    /**
     * Upper-player path: one dedicated red Big Joker sample only.
     * A valid vertical JOKER glyph without enough red ink is classified Small.
     */
    fun matchUpperBigOnlyJoker(glyph: Bitmap): String? {
        val candidate = normalize(glyph)
        val shapeScore = similarity(candidate.pixels, upperBigJokerTemplate.pixels)
        if (shapeScore < 0.20f) return null
        val redThreshold = (upperBigJokerTemplate.redRatio * 0.55f).coerceIn(0.50f, 0.65f)
        return if (candidate.redRatio >= redThreshold) "大" else "小"
    }

    /** Existing opponent sample matcher retained for the lower-player path. */
'''
if needle not in s: raise RuntimeError("matcher method insertion point missing")
s = s.replace(needle, method, 1)
matcher.write_text(s, encoding="utf-8")

recognizer = root / "app/src/main/java/com/example/doudizhucounter/CardImageRecognizer.kt"
s = recognizer.read_text(encoding="utf-8")
old = '        useOpponentSamples: Boolean = false,\n        debugTag: String = ""\n'
new = '        useOpponentSamples: Boolean = false,\n        useUpperBigOnlySample: Boolean = false\n'
if old not in s: raise RuntimeError("recognizer parameters missing")
s = s.replace(old, new, 1)
old = '                if(useOpponentSamples) matcher.matchOpponentJoker(bitmap) else matcher.matchJoker(bitmap)\n'
new = '''                when {
                    useUpperBigOnlySample -> matcher.matchUpperBigOnlyJoker(bitmap)
                    useOpponentSamples -> matcher.matchOpponentJoker(bitmap)
                    else -> matcher.matchJoker(bitmap)
                }
'''
if old not in s: raise RuntimeError("recognizer matcher call missing")
s = s.replace(old, new, 1)
old = '''            val rank=when {
                redRatio>=0.18f -> "大"
                redRatio<=0.08f && inkCount>0 -> "小"
                else -> template
            }
            if(debugTag.isNotEmpty()) android.util.Log.i(debugTag,
                "bounds="+left+","+top+","+right+","+bottom+" parts="+group.size+
                " redRatio="+redRatio+" ink="+inkCount+" sample="+template+" final="+rank)
'''
new = '''            val rank=if(useUpperBigOnlySample) template else when {
                redRatio>=0.18f -> "大"
                redRatio<=0.08f && inkCount>0 -> "小"
                else -> template
            }
'''
if old not in s: raise RuntimeError("recognizer rank override block missing")
s = s.replace(old, new, 1)
recognizer.write_text(s, encoding="utf-8")

capture = root / "app/src/main/java/com/example/doudizhucounter/CaptureService.kt"
s = capture.read_text(encoding="utf-8")
s = s.replace('''    private var lastUpperJokerDiagnostic = ""
    private var lastLowerJokerDiagnostic = ""
    private var lastLowerJokerDiagnosticAt = 0L
''', "", 1)

a = s.find("    // 日志记录底牌识别及三种指定的大小王诊断，不记录普通牌日志。")
b = s.find("    override fun onCreate()", a)
if a < 0 or b < 0: raise RuntimeError("old log helper block missing")
logger = '''    // Only log the upper player's Small Joker after it enters the ledger.
    private var lastUpperSmallJokerLogMessage = ""
    private fun upperSmallJokerLog(message: String) {
        if (lastUpperSmallJokerLogMessage == message) return
        lastUpperSmallJokerLogMessage = message
        val prefs = getSharedPreferences("own_hand_debug", MODE_PRIVATE)
        val stamp = java.text.SimpleDateFormat("HH:mm:ss", java.util.Locale.US).format(java.util.Date())
        val old = prefs.getString("lines", "") ?: ""
        val lines = (old.lines().filter { it.isNotBlank() } + "$stamp  $message").takeLast(100)
        prefs.edit().putString("lines", lines.joinToString("\\n")).apply()
    }

'''
s = s[:a] + logger + s[b:]

# Remove all bottom-card recognition log statements, but keep bottom-card logic.
s, n = re.subn(r'^\s*bottomRecognitionLog\(".*?"\)\s*$', '', s, flags=re.M)
if n != 3: raise RuntimeError(f"expected 3 bottom-card log calls, removed {n}")

old = '            val upperJokers = try { imageRecognizer.recognizeJokers(upperJokerZone, requireStackedLetters = true, useOpponentSamples = true, debugTag = "JOKER_UPPER_SMALL") } finally { upperJokerZone.recycle() }\n'
new = '            val upperJokers = try { imageRecognizer.recognizeJokers(upperJokerZone, requireStackedLetters = true, useUpperBigOnlySample = true) } finally { upperJokerZone.recycle() }\n'
if old not in s: raise RuntimeError("upper Joker call missing")
s = s.replace(old, new, 1)
s, n = re.subn(r'^\s*val upperJokerState = .*?lastUpperJokerDiagnostic = upperJokerState\s*\n\s*}\s*\n', '', s, count=1, flags=re.M|re.S)
if n != 1: raise RuntimeError("upper scan diagnostic block missing")

old = '            val lowerJokers = try { imageRecognizer.recognizeJokers(lowerJokerZone, requireStackedLetters = true, useOpponentSamples = true, debugTag = "JOKER_LOWER_COLOR") } finally { lowerJokerZone.recycle() }\n'
new = '            val lowerJokers = try { imageRecognizer.recognizeJokers(lowerJokerZone, requireStackedLetters = true, useOpponentSamples = true) } finally { lowerJokerZone.recycle() }\n'
if old not in s: raise RuntimeError("lower Joker call missing")
s = s.replace(old, new, 1)
s, n = re.subn(r'^\s*val lowerJokerState = .*?lastLowerJokerDiagnosticAt = lowerDiagNow\s*\n\s*}\s*\n', '', s, count=1, flags=re.M|re.S)
if n != 1: raise RuntimeError("lower scan diagnostic block missing")

# Replace every Joker ledger diagnostic with one log for an upper Small Joker delta only.
start = s.find('                    val jokerDelta = delta.filter')
end = s.find('                    if (accepted) {', start)
if start < 0 or end < 0: raise RuntimeError("Joker ledger diagnostic block missing")
ledger = '''                    val accepted = delta.isNotEmpty() && delta.size <= 20 && counter.addPlayed(side, delta, deltaSuits)
                    if (side == "upper" && accepted && delta.contains("小")) {
                        upperSmallJokerLog(if (delta.contains("大")) "上家出王炸（大王+小王）" else "上家出小王")
                    }
'''
s = s[:start] + ledger + s[end:]

# Suppress repeat logs until the upper play zone clears; allow a new small-Joker event afterwards.
s = s.replace(
    'if (emptyFrames >= 3) { previous[side] = emptyList(); previousSuits[side] = emptyList(); previous.remove(candidateKey); previous.remove(stableKey) }',
    'if (emptyFrames >= 3) { previous[side] = emptyList(); previousSuits[side] = emptyList(); previous.remove(candidateKey); previous.remove(stableKey); if (side == "upper") lastUpperSmallJokerLogMessage = "" }', 1)
s = s.replace(
    'ignoreOpponentUntilClear = false; manualResetClearFrames = 0',
    'ignoreOpponentUntilClear = false; manualResetClearFrames = 0; lastUpperSmallJokerLogMessage = ""', 1)
s = s.replace(
    'ignoreOpponentUntilClear = true\n        manualResetClearFrames = 0',
    'ignoreOpponentUntilClear = true\n        manualResetClearFrames = 0\n        lastUpperSmallJokerLogMessage = ""', 1)

for stale in ["bottomRecognitionLog", "jokerRecognitionLog", "debugTag", "lastUpperJokerDiagnostic", "lastLowerJokerDiagnostic"]:
    if stale in s: raise RuntimeError("stale logger reference: " + stale)
capture.write_text(s, encoding="utf-8")

main = root / "app/src/main/java/com/example/doudizhucounter/MainActivity.kt"
s = main.read_text(encoding="utf-8")
s = s.replace("斗地主记牌器 0.12.38", "斗地主记牌器 0.12.44", 1)
s = s.replace(
    "日志记录底牌识别及上家小王、下家王炸、下家小王扣牌三种诊断，可查看、复制和清空。",
    "日志只记录上家实际出小王后的识别与记账结果，可查看、复制和清空。", 1)
main.write_text(s, encoding="utf-8")

gradle = root / "app/build.gradle.kts"
s = gradle.read_text(encoding="utf-8")
if 'versionName = "0.12.38"' not in s or "versionCode = 145" not in s:
    raise RuntimeError("not the exact v0.12.38 baseline")
s = s.replace("versionCode = 145", "versionCode = 151", 1)
s = s.replace('versionName = "0.12.38"', 'versionName = "0.12.44"', 1)
gradle.write_text(s, encoding="utf-8")

cs = capture.read_text(encoding="utf-8")
assert "useUpperBigOnlySample = true" in cs
assert "useOpponentSamples = true)" in cs
assert "recognizeJokers(jokerZone).take(2)" in cs
assert "upperSmallJokerLog(" in cs
assert "bottomRecognitionLog" not in cs
assert "jokerRecognitionLog" not in cs
print("v0.12.44 patch applied: upper uses one red Big Joker sample; logs only upper Small Joker ledger events; own-hand and lower paths preserved.")
