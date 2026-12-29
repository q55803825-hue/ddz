from __future__ import annotations
import json, re, sys
from pathlib import Path
from PIL import Image, ImageDraw

if len(sys.argv) != 2:
    raise SystemExit("usage: patch_v01245.py <v0.12.38-project-root>")
project = Path(sys.argv[1]).resolve()
repo = Path(__file__).resolve().parents[1]
joker_dir = project / "app/src/main/assets/opponent_joker_templates"
joker_dir.mkdir(parents=True, exist_ok=True)

# Six approved real-game screenshots. Screenshots 1,2,4,5 use the left columns;
# screenshots 3,6 use the right columns. Screenshot 1 is Wang-zha and supplies
# both its red Big-Joker strip and black Small-Joker strip.
samples = [
    ("Screenshot_20261225_151034_www.yifuzhiming126.cn.jpg", "大", (470,245,501,376), "s1-big-left"),
    ("Screenshot_20261225_151034_www.yifuzhiming126.cn.jpg", "小", (503,245,534,376), "s1-small-left"),
    ("Screenshot_20261225_160531_www.yifuzhiming126.cn.jpg", "小", (470,245,501,376), "s2-small-left"),
    ("Screenshot_20261225_221543_www.yifuzhiming126.cn.jpg", "大", (1330,245,1362,376), "s3-big-right"),
    ("Screenshot_20261225_221958_www.yifuzhiming126.cn.jpg", "大", (470,245,501,376), "s4-big-left"),
    ("Screenshot_20261229_025452_com.huawei.photos.jpg", "小", (470,245,501,376), "s5-small-left"),
    ("Screenshot_20261229_025545_com.huawei.photos.jpg", "小", (1330,245,1362,376), "s6-small-right"),
]
for old in joker_dir.glob("*.png"):
    old.unlink()

manifest, tiles = [], []
for i, (filename, expected, base_box, label) in enumerate(samples, 1):
    path = repo / filename
    if not path.is_file():
        raise RuntimeError(f"Missing approved screenshot: {filename}")
    with Image.open(path) as opened:
        source = opened.convert("RGB")
    sx, sy = source.width / 1830.0, source.height / 820.0
    box = tuple(int(round(v * (sx if j % 2 == 0 else sy))) for j, v in enumerate(base_box))
    crop = source.crop(box)
    if crop.width < 20 or crop.height < 80:
        raise RuntimeError(f"Bad crop dimensions for {filename}: {box} {crop.size}")
    red = dark = 0
    for r, g, b in crop.getdata():
        if r > 95 and r > g * 1.22 and r > b * 1.18:
            red += 1
        elif (r + g + b) / 3 < 165:
            dark += 1
    ink = red + dark
    ratio = red / max(1, ink)
    if ink < 100:
        raise RuntimeError(f"Crop missed the printed letters: {filename} {box}; ink={ink}")
    if expected == "大" and ratio < 0.35:
        raise RuntimeError(f"Big-Joker crop is not colored: {filename} {box}; red_ratio={ratio:.3f}")
    if expected == "小" and ratio > 0.12:
        raise RuntimeError(f"Small-Joker crop is not black/white: {filename} {box}; red_ratio={ratio:.3f}")
    name = f"{expected}_real_{i:02d}.png"
    crop.save(joker_dir / name, format="PNG")
    manifest.append({"file":name,"rank":expected,"source":filename,
        "crop_1830x820":list(base_box),"crop_actual":list(box),
        "size":list(crop.size),"red_ratio":round(ratio,4),"ink_pixels":ink,"label":label})
    enlarged = crop.resize((crop.width*4, crop.height*4))
    tile = Image.new("RGB",(180,570),"white")
    tile.paste(enlarged,((180-enlarged.width)//2,8))
    ImageDraw.Draw(tile).text((6,535),f"{name} {expected}",fill="black")
    tiles.append(tile)
    print(f"sample {name}: {filename} {box} size={crop.size} red={ratio:.3f} ink={ink}")

(joker_dir / "manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
cols=4
preview=Image.new("RGB",(cols*180,((len(tiles)+cols-1)//cols)*570),(220,220,220))
for i,tile in enumerate(tiles):
    preview.paste(tile,((i%cols)*180,(i//cols)*570))
preview.save(repo / "joker-crops-v0.12.45-preview.png")

# Verify and increment the exact requested baseline.
gradle=project/"app/build.gradle.kts"
gs=gradle.read_text(encoding="utf-8")
if 'versionName = "0.12.38"' not in gs or "versionCode = 145" not in gs:
    raise RuntimeError("Not the exact v0.12.38 / versionCode 145 baseline")
gs=gs.replace("versionCode = 145","versionCode = 152",1).replace('versionName = "0.12.38"','versionName = "0.12.45"',1)
gradle.write_text(gs,encoding="utf-8")

# Expose a crop-only classifier; no whole-zone connected-component scan is used.
recognizer=project/"app/src/main/java/com/example/doudizhucounter/CardImageRecognizer.kt"
rs=recognizer.read_text(encoding="utf-8")
anchor="    /** Detect vertical JOKER marks independently of OCR."
method='''    /** Match one fixed, letter-only opponent crop; ordinary ranks/artwork are rejected. */
    fun recognizeOpponentJokerGlyph(glyph: Bitmap): String? {
        if (glyph.width < 12 || glyph.height < 60) return null
        if (glyph.height.toFloat() / glyph.width.toFloat() < 2.6f) return null
        return matcher.matchOpponentJoker(glyph)
    }

'''
if anchor not in rs: raise RuntimeError("Recognizer insertion point missing")
rs=rs.replace(anchor,method+anchor,1)
recognizer.write_text(rs,encoding="utf-8")

matcher=project/"app/src/main/java/com/example/doudizhucounter/CardTemplateMatcher.kt"
ms=matcher.read_text(encoding="utf-8")
start=ms.find("    fun matchOpponentJoker(glyph: Bitmap): String? {")
end=ms.find("    private fun normalize(",start)
if start<0 or end<0: raise RuntimeError("Opponent Joker matcher not found")
new_method='''    fun matchOpponentJoker(glyph: Bitmap): String? {
        if (opponentJokerTemplates.isEmpty()) return null
        val candidate = normalize(glyph)
        val bestShape = opponentJokerTemplates.maxOfOrNull {
            similarity(candidate.pixels, it.normalized.pixels)
        } ?: return null
        val inkCount = candidate.pixels.count { it != 0 }
        // A complete five-letter vertical JOKER strip must match the real-game samples.
        if (bestShape < 0.68f || inkCount < 45) return null
        return when {
            candidate.redRatio >= 0.22f -> "大"
            candidate.redRatio <= 0.08f -> "小"
            else -> null
        }
    }

'''
ms=ms[:start]+new_method+ms[end:]
matcher.write_text(ms,encoding="utf-8")

capture=project/"app/src/main/java/com/example/doudizhucounter/CaptureService.kt"
cs=capture.read_text(encoding="utf-8")
cs=cs.replace("import android.graphics.Bitmap\n","import android.graphics.Bitmap\nimport android.graphics.Rect\n",1)
cs=cs.replace('''    private var lastUpperJokerDiagnostic = ""
    private var lastLowerJokerDiagnostic = ""
    private var lastLowerJokerDiagnosticAt = 0L
''','''    private var lastUpperSmallJokerLogMessage = ""
''',1)

# Replace the old diagnostic helper block with the single requested event log.
a=cs.find("    // 日志记录底牌识别及三种指定的大小王诊断，不记录普通牌日志。")
b=cs.find("    override fun onCreate()",a)
if a<0 or b<0: raise RuntimeError("Old diagnostic helper block missing")
logger='''    // Log only after an upper-player Small Joker is accepted by the ledger.
    private fun upperSmallJokerLog(message: String) {
        if (lastUpperSmallJokerLogMessage == message) return
        lastUpperSmallJokerLogMessage = message
        val prefs = getSharedPreferences("own_hand_debug", MODE_PRIVATE)
        val stamp = java.text.SimpleDateFormat("HH:mm:ss", java.util.Locale.US).format(java.util.Date())
        val old = prefs.getString("lines", "") ?: ""
        val lines = (old.lines().filter { it.isNotBlank() } + "$stamp  $message").takeLast(100)
        prefs.edit().putString("lines", lines.joinToString("\\\\n")).apply()
    }

'''
cs=cs[:a]+logger+cs[b:]

# Remove bottom-card diagnostic writes, without touching bottom-card recognition.
cs,removed=re.subn(r'^\s*bottomRecognitionLog\(".*?"\)\s*,'',cs,flags=re.M)
if removed!=3: raise RuntimeError(f"Expected 3 bottom log calls, removed {removed}")

# Replace broad whole-zone Joker detection with only the calibrated letter strips.
pattern=r'            // Opponent ranks continue using the dedicated image recognizer\..*?(?=            // 不再扫描三个头像上方的地主标识)'
replacement='''            val upperZoneLeft = (full.width * 0.245f).toInt()
            val upperZoneTop = (full.height * 0.245f).toInt()
            val upperJokers = recognizeFixedOpponentJokers(full, "upper", upperZoneLeft, upperZoneTop)
            val upperOrdinary = imageRecognizer.recognize(zones[0].second, 0.52f, 0.64f, 0.018f, false, 1.0f, upperJokers.map { it.first })
            val upperNow = upperJokers.map { it.second } + upperOrdinary

            val lowerZoneLeft = (full.width * 0.495f).toInt()
            val lowerZoneTop = (full.height * 0.245f).toInt()
            val lowerJokers = recognizeFixedOpponentJokers(full, "lower", lowerZoneLeft, lowerZoneTop)
            val lowerOrdinary = imageRecognizer.recognize(zones[1].second, 0.52f, 0.64f, 0.018f, false, 1.0f, lowerJokers.map { it.first })
            val lowerNow = lowerJokers.map { it.second } + lowerOrdinary
'''
cs,n=re.subn(pattern,replacement,cs,count=1,flags=re.S)
if n!=1: raise RuntimeError("Could not replace the v0.12.38 upper/lower Joker scan block")

anchor="    private fun resetForNewDealAtBidding() {"
helper='''    /**
     * Crop only the vertical JOKER letter strips at the six screenshot-calibrated
     * coordinates. The complete glyph must match the letter-only sample bank.
     */
    private fun recognizeFixedOpponentJokers(
        full: Bitmap,
        side: String,
        zoneLeft: Int,
        zoneTop: Int
    ): List<Pair<Rect, String>> {
        val columns = if (side == "upper") {
            listOf(0.2574f to 0.2743f, 0.2750f to 0.2918f)
        } else {
            listOf(0.7077f to 0.7240f, 0.7268f to 0.7443f)
        }
        val top = (full.height * 0.2988f).toInt()
        val bottom = (full.height * 0.4585f).toInt()
        val result = mutableListOf<Pair<Rect, String>>()
        for ((leftFraction, rightFraction) in columns) {
            val left = (full.width * leftFraction).toInt().coerceIn(0, full.width - 1)
            val right = (full.width * rightFraction).toInt().coerceIn(left + 1, full.width)
            val safeTop = top.coerceIn(0, full.height - 1)
            val safeBottom = bottom.coerceIn(safeTop + 1, full.height)
            val glyph = Bitmap.createBitmap(full, left, safeTop, right - left, safeBottom - safeTop)
            val rank = try { imageRecognizer.recognizeOpponentJokerGlyph(glyph) } finally { glyph.recycle() }
            if (rank != null) {
                result.add(Rect(left-zoneLeft, safeTop-zoneTop, right-zoneLeft, safeBottom-zoneTop) to rank)
            }
        }
        return result.sortedBy { it.first.left }
    }

'''
if anchor not in cs: raise RuntimeError("Reset insertion point missing")
cs=cs.replace(anchor,helper+anchor,1)

# One log after successful ledger acceptance, only for an upper Small Joker.
start=cs.find("                    val jokerDelta = delta.filter")
end=cs.find("                    if (accepted) {",start)
if start<0 or end<0: raise RuntimeError("Old Joker ledger diagnostics missing")
ledger='''                    val accepted = delta.isNotEmpty() && delta.size <= 20 && counter.addPlayed(side, delta, deltaSuits)
                    if (side == "upper" && accepted && delta.contains("小")) {
                        upperSmallJokerLog(if (delta.contains("大")) "上家出王炸（大王+小王）" else "上家出小王")
                    }
'''
cs=cs[:start]+ledger+cs[end:]

cs=cs.replace(
 'if (emptyFrames >= 3) { previous[side] = emptyList(); previousSuits[side] = emptyList(); previous.remove(candidateKey); previous.remove(stableKey) }',
 'if (emptyFrames >= 3) { previous[side] = emptyList(); previousSuits[side] = emptyList(); previous.remove(candidateKey); previous.remove(stableKey); if (side == "upper") lastUpperSmallJokerLogMessage = "" }',
 1)
cs=cs.replace(
 'ignoreOpponentUntilClear = true\n                manualResetClearFrames = 0',
 'ignoreOpponentUntilClear = true\n                manualResetClearFrames = 0\n                lastUpperSmallJokerLogMessage = ""',
 1)

for stale in ("jokerRecognitionLog","bottomRecognitionLog","lastUpperJokerDiagnostic","lastLowerJokerDiagnostic","lastInAppJokerLogs"):
    if stale in cs: raise RuntimeError(f"Stale diagnostic reference remains: {stale}")
if "imageRecognizer.recognizeJokers(jokerZone).take(2)" not in cs:
    raise RuntimeError("Own-hand Joker path changed unexpectedly")
capture.write_text(cs,encoding="utf-8")

main=project/"app/src/main/java/com/example/doudizhucounter/MainActivity.kt"
m=main.read_text(encoding="utf-8")
m=m.replace("斗地主记牌器 0.12.38","斗地主记牌器 0.12.45",1)
m=m.replace(
 "日志记录底牌识别及上家小王、下家王炸、下家小王扣牌三种诊断，可查看、复制和清空。",
 "日志只记录上家实际出小王后的记账结果，可查看、复制和清空。")
main.write_text(m,encoding="utf-8")

# Guard the untouched recognition paths and fixed crop calls.
final_cs=capture.read_text(encoding="utf-8")
assert 'imageRecognizer.recognize(zones[0].second, 0.52f, 0.64f, 0.018f, false' in final_cs
assert 'imageRecognizer.recognize(zones[1].second, 0.52f, 0.64f, 0.018f, false' in final_cs
assert 'imageRecognizer.recognizeJokers(jokerZone).take(2)' in final_cs
assert 'recognizeFixedOpponentJokers(full, "upper"' in final_cs
assert 'recognizeFixedOpponentJokers(full, "lower"' in final_cs
assert 'side == "upper" && accepted && delta.contains("小")' in final_cs
print("Patched exact v0.12.38 baseline to v0.12.45 / versionCode 152.")
print("Upper/lower opponents now crop only fixed vertical JOKER letter strips; red=Big, black/white=Small.")
print("Ordinary rank recognition and own-hand recognition remain unchanged.")
print("Logs only after an upper Small Joker or Wang-zha is accepted by the ledger.")
,'',cs,flags=re.M)
if removed!=3: raise RuntimeError(f"Expected 3 bottom log calls, removed {removed}")

# Replace broad whole-zone Joker detection with only the calibrated letter strips.
pattern=r'            // Opponent ranks continue using the dedicated image recognizer\\..*?(?=            // 不再扫描三个头像上方的地主标识)'
replacement='''            val upperZoneLeft = (full.width * 0.245f).toInt()
            val upperZoneTop = (full.height * 0.245f).toInt()
            val upperJokers = recognizeFixedOpponentJokers(full, "upper", upperZoneLeft, upperZoneTop)
            val upperOrdinary = imageRecognizer.recognize(zones[0].second, 0.52f, 0.64f, 0.018f, false, 1.0f, upperJokers.map { it.first })
            val upperNow = upperJokers.map { it.second } + upperOrdinary

            val lowerZoneLeft = (full.width * 0.495f).toInt()
            val lowerZoneTop = (full.height * 0.245f).toInt()
            val lowerJokers = recognizeFixedOpponentJokers(full, "lower", lowerZoneLeft, lowerZoneTop)
            val lowerOrdinary = imageRecognizer.recognize(zones[1].second, 0.52f, 0.64f, 0.018f, false, 1.0f, lowerJokers.map { it.first })
            val lowerNow = lowerJokers.map { it.second } + lowerOrdinary
'''
cs,n=re.subn(pattern,replacement,cs,count=1,flags=re.S)
if n!=1: raise RuntimeError("Could not replace the v0.12.38 upper/lower Joker scan block")

anchor="    private fun resetForNewDealAtBidding() {"
helper='''    /**
     * Crop only the vertical JOKER letter strips at the six screenshot-calibrated
     * coordinates. The complete glyph must match the letter-only sample bank.
     */
    private fun recognizeFixedOpponentJokers(
        full: Bitmap,
        side: String,
        zoneLeft: Int,
        zoneTop: Int
    ): List<Pair<Rect, String>> {
        val columns = if (side == "upper") {
            listOf(0.2574f to 0.2743f, 0.2750f to 0.2918f)
        } else {
            listOf(0.7077f to 0.7240f, 0.7268f to 0.7443f)
        }
        val top = (full.height * 0.2988f).toInt()
        val bottom = (full.height * 0.4585f).toInt()
        val result = mutableListOf<Pair<Rect, String>>()
        for ((leftFraction, rightFraction) in columns) {
            val left = (full.width * leftFraction).toInt().coerceIn(0, full.width - 1)
            val right = (full.width * rightFraction).toInt().coerceIn(left + 1, full.width)
            val safeTop = top.coerceIn(0, full.height - 1)
            val safeBottom = bottom.coerceIn(safeTop + 1, full.height)
            val glyph = Bitmap.createBitmap(full, left, safeTop, right - left, safeBottom - safeTop)
            val rank = try { imageRecognizer.recognizeOpponentJokerGlyph(glyph) } finally { glyph.recycle() }
            if (rank != null) {
                result.add(Rect(left-zoneLeft, safeTop-zoneTop, right-zoneLeft, safeBottom-zoneTop) to rank)
            }
        }
        return result.sortedBy { it.first.left }
    }

'''
if anchor not in cs: raise RuntimeError("Reset insertion point missing")
cs=cs.replace(anchor,helper+anchor,1)

# One log after successful ledger acceptance, only for an upper Small Joker.
start=cs.find("                    val jokerDelta = delta.filter")
end=cs.find("                    if (accepted) {",start)
if start<0 or end<0: raise RuntimeError("Old Joker ledger diagnostics missing")
ledger='''                    val accepted = delta.isNotEmpty() && delta.size <= 20 && counter.addPlayed(side, delta, deltaSuits)
                    if (side == "upper" && accepted && delta.contains("小")) {
                        upperSmallJokerLog(if (delta.contains("大")) "上家出王炸（大王+小王）" else "上家出小王")
                    }
'''
cs=cs[:start]+ledger+cs[end:]

cs=cs.replace(
 'if (emptyFrames >= 3) { previous[side] = emptyList(); previousSuits[side] = emptyList(); previous.remove(candidateKey); previous.remove(stableKey) }',
 'if (emptyFrames >= 3) { previous[side] = emptyList(); previousSuits[side] = emptyList(); previous.remove(candidateKey); previous.remove(stableKey); if (side == "upper") lastUpperSmallJokerLogMessage = "" }',
 1)
cs=cs.replace(
 'ignoreOpponentUntilClear = true\\n                manualResetClearFrames = 0',
 'ignoreOpponentUntilClear = true\\n                manualResetClearFrames = 0\\n                lastUpperSmallJokerLogMessage = ""',
 1)

for stale in ("jokerRecognitionLog","bottomRecognitionLog","lastUpperJokerDiagnostic","lastLowerJokerDiagnostic","lastInAppJokerLogs"):
    if stale in cs: raise RuntimeError(f"Stale diagnostic reference remains: {stale}")
if "imageRecognizer.recognizeJokers(jokerZone).take(2)" not in cs:
    raise RuntimeError("Own-hand Joker path changed unexpectedly")
capture.write_text(cs,encoding="utf-8")

main=project/"app/src/main/java/com/example/doudizhucounter/MainActivity.kt"
m=main.read_text(encoding="utf-8")
m=m.replace("斗地主记牌器 0.12.38","斗地主记牌器 0.12.45",1)
m=m.replace(
 "日志记录底牌识别及上家小王、下家王炸、下家小王扣牌三种诊断，可查看、复制和清空。",
 "日志只记录上家实际出小王后的记账结果，可查看、复制和清空。")
main.write_text(m,encoding="utf-8")

# Guard the untouched recognition paths and fixed crop calls.
final_cs=capture.read_text(encoding="utf-8")
assert 'imageRecognizer.recognize(zones[0].second, 0.52f, 0.64f, 0.018f, false' in final_cs
assert 'imageRecognizer.recognize(zones[1].second, 0.52f, 0.64f, 0.018f, false' in final_cs
assert 'imageRecognizer.recognizeJokers(jokerZone).take(2)' in final_cs
assert 'recognizeFixedOpponentJokers(full, "upper"' in final_cs
assert 'recognizeFixedOpponentJokers(full, "lower"' in final_cs
assert 'side == "upper" && accepted && delta.contains("小")' in final_cs
print("Patched exact v0.12.38 baseline to v0.12.45 / versionCode 152.")
print("Upper/lower opponents now crop only fixed vertical JOKER letter strips; red=Big, black/white=Small.")
print("Ordinary rank recognition and own-hand recognition remain unchanged.")
print("Logs only after an upper Small Joker or Wang-zha is accepted by the ledger.")
