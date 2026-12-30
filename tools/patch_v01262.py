from pathlib import Path
import sys

root = Path(sys.argv[1])
base = root / "app/src/main/java/com/example/doudizhucounter"
capture = base / "CaptureService.kt"
recognizer = base / "CardImageRecognizer.kt"
gradle = root / "app/build.gradle.kts"
main = base / "MainActivity.kt"

s = capture.read_text(encoding="utf-8")
old = 'val upperRankDetections = imageRecognizer.recognizeWithPositions(zones[0].second, 0.52f, 0.64f, 0.018f, false, 1.0f, upperJokers.map { it.first })'
new = 'val upperRankDetections = imageRecognizer.recognizeWithPositions(zones[0].second, 0.52f, 0.64f, 0.018f, false, 1.0f, upperJokers.map { it.first }, positionAtCenter = true)'
if old not in s: raise SystemExit("upper opponent rank call anchor missing")
s = s.replace(old, new, 1)
old = 'val lowerRankDetections = imageRecognizer.recognizeWithPositions(zones[1].second, 0.52f, 0.64f, 0.018f, false, 1.0f, lowerJokers.map { it.first })'
new = 'val lowerRankDetections = imageRecognizer.recognizeWithPositions(zones[1].second, 0.52f, 0.64f, 0.018f, false, 1.0f, lowerJokers.map { it.first }, positionAtCenter = true)'
if old not in s: raise SystemExit("lower opponent rank call anchor missing")
s = s.replace(old, new, 1)
old = 'val upperNeedsSuit = upperJokers.isEmpty() && upperRankDetections.any { it.rank in trackedRanks }'
new = 'val upperNeedsSuit = upperRankDetections.any { it.rank in trackedRanks }'
if old not in s: raise SystemExit("upper suit gate anchor missing")
s = s.replace(old, new, 1)
old = 'val lowerNeedsSuit = lowerJokers.isEmpty() && lowerRankDetections.any { it.rank in trackedRanks }'
new = 'val lowerNeedsSuit = lowerRankDetections.any { it.rank in trackedRanks }'
if old not in s: raise SystemExit("lower suit gate anchor missing")
s = s.replace(old, new, 1)
capture.write_text(s, encoding="utf-8")

r = recognizer.read_text(encoding="utf-8")
old = '        excludedRects: List<Rect> = emptyList()\n    ): List<RankDetection> {'
new = '        excludedRects: List<Rect> = emptyList(),\n        positionAtCenter: Boolean = false\n    ): List<RankDetection> {'
if old not in r: raise SystemExit("recognizer signature anchor missing")
r = r.replace(old, new, 1)
old = '            try { matcher.match(bmp, minConfidence, minMargin)?.rank?.let { ordered.add(c.rect.left to it) } } finally { bmp.recycle() }'
new = '            try {\n                val positionX = if (positionAtCenter) c.rect.centerX() else c.rect.left\n                matcher.match(bmp, minConfidence, minMargin)?.rank?.let { ordered.add(positionX to it) }\n            } finally { bmp.recycle() }'
if old not in r: raise SystemExit("rank position anchor missing")
r = r.replace(old, new, 1)
recognizer.write_text(r, encoding="utf-8")

g = gradle.read_text(encoding="utf-8")
if 'versionName = "0.12.61"' not in g or "versionCode = 168" not in g:
    raise SystemExit("Unexpected v0.12.61 baseline")
g = g.replace('versionName = "0.12.61"', 'versionName = "0.12.62"', 1).replace("versionCode = 168", "versionCode = 169", 1)
gradle.write_text(g, encoding="utf-8")
m = main.read_text(encoding="utf-8")
if "0.12.61" not in m: raise SystemExit("MainActivity version label missing")
main.write_text(m.replace("0.12.61", "0.12.62", 1), encoding="utf-8")

assert "positionAtCenter = true" in s
assert "upperNeedsSuit = upperRankDetections.any" in s
assert "lowerNeedsSuit = lowerRankDetections.any" in s
assert "val positionX = if (positionAtCenter) c.rect.centerX() else c.rect.left" in r
print("Patched v0.12.62: opponent rank/suit pairing uses true glyph centers; own-hand coordinate path remains unchanged; suit scanning also works when jokers are mixed in.")
