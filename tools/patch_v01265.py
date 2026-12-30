from pathlib import Path
import sys

root = Path(sys.argv[1])
base = root / "app/src/main/java/com/example/doudizhucounter"
matcher = base / "CardTemplateMatcher.kt"
recognizer = base / "CardImageRecognizer.kt"
gradle = root / "app/build.gradle.kts"
main = base / "MainActivity.kt"

m = matcher.read_text(encoding="utf-8")
old = '''    /** Match one isolated suit glyph against four real-game suit samples. */
    fun matchSuit(glyph: Bitmap, minMargin: Float = 0.035f, useColorFamily: Boolean = false): String? {
        if (suitTemplates.isEmpty() || glyph.width < 4 || glyph.height < 5) return null
        val candidate = normalize(glyph)
        if (candidate.pixels.count { it != 0 } < 8) return null
        val allowed = if (!useColorFamily) null else if (candidate.redRatio >= 0.45f)
            setOf("♥", "♦") else setOf("♠", "♣")
        val selected = if (allowed == null) suitTemplates else suitTemplates.filter { it.suit in allowed }
        val scores = selected.groupBy { it.suit }.mapValues { (_, variants) ->
            variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) }
        }.toList().sortedByDescending { it.second }
        val best = scores.firstOrNull() ?: return null
        val second = scores.getOrNull(1)?.second ?: 0f
        if (best.second < 0.42f || best.second - second < minMargin) return null
        return best.first
    }
'''
new = '''    /** Match an opponent-card suit against BOTH ordinary and bottom-card real-game samples.
     * The bottom-only bank was previously loaded but never consulted by opponent OCR.
     * Colour family is used only when the glyph has clear red/black evidence; otherwise
     * the result is rejected instead of guessing between red and black suits. */
    fun matchSuit(glyph: Bitmap, minMargin: Float = 0.035f, useColorFamily: Boolean = false): String? {
        if (suitTemplates.isEmpty() || glyph.width < 4 || glyph.height < 5) return null
        val candidate = normalize(glyph)
        if (candidate.pixels.count { it != 0 } < 8) return null
        val allTemplates = suitTemplates + bottomSuitTemplates
        val selected = if (!useColorFamily) allTemplates else {
            when {
                candidate.redRatio >= 0.22f -> allTemplates.filter { it.suit == "♥" || it.suit == "♦" }
                candidate.redRatio <= 0.08f -> allTemplates.filter { it.suit == "♠" || it.suit == "♣" }
                else -> return null
            }
        }
        val scores = selected.groupBy { it.suit }.mapValues { (_, variants) ->
            variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) }
        }.toList().sortedByDescending { it.second }
        val best = scores.firstOrNull() ?: return null
        val second = scores.getOrNull(1)?.second ?: 0f
        if (best.second < 0.42f || best.second - second < minMargin) return null
        return best.first
    }

    /** Opponent-only suit matcher: includes all dedicated bottom-card samples. */
    fun matchOpponentSuit(glyph: Bitmap): String? = matchSuit(glyph, minMargin = 0.03f, useColorFamily = true)
'''
if old not in m: raise SystemExit("matchSuit block not found; refusing unsafe patch")
m = m.replace(old, new, 1)
matcher.write_text(m, encoding="utf-8")

r = recognizer.read_text(encoding="utf-8")
old_call = "return try { matcher.matchSuit(bitmap) } finally { bitmap.recycle() }"
if old_call not in r: raise SystemExit("suit classifier call not found")
r = r.replace(old_call, "return try { matcher.matchOpponentSuit(bitmap) } finally { bitmap.recycle() }", 1)
recognizer.write_text(r, encoding="utf-8")

g = gradle.read_text(encoding="utf-8")
if 'versionName = "0.12.64"' not in g or "versionCode = 171" not in g:
    raise SystemExit("Unexpected v0.12.64 baseline; no version changes applied")
g = g.replace('versionName = "0.12.64"', 'versionName = "0.12.65"', 1).replace("versionCode = 171", "versionCode = 172", 1)
gradle.write_text(g, encoding="utf-8")

main_text = main.read_text(encoding="utf-8")
if "0.12.64" in main_text:
    main.write_text(main_text.replace("0.12.64", "0.12.65", 1), encoding="utf-8")

assert "suitTemplates + bottomSuitTemplates" in m
assert "matchOpponentSuit(bitmap)" in r
print("Patched v0.12.65: opponent suit OCR now matches against both template banks with strict red/black family gating; versionCode 172.")
