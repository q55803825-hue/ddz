from pathlib import Path
from PIL import Image
import os, sys

root = Path(sys.argv[1])
base = root / "app/src/main/java/com/example/doudizhucounter"
assets = root / "app/src/main/assets"
workspace = Path(os.environ.get("GITHUB_WORKSPACE", "."))
source_image = workspace / "Screenshot_20261230_231512.jpg"
if not source_image.exists():
    raise SystemExit(f"Missing real-game calibration screenshot: {source_image}")

# The crop is the exact first bottom-card rank box used by the live recognizer.
# It contains the red 8 only; suit and opponent/hand samples are not modified.
rank_bank = assets / "bottom_rank_templates"
rank_bank.mkdir(parents=True, exist_ok=True)
for old in rank_bank.glob("*.png"):
    old.unlink()
image = Image.open(source_image).convert("RGB")
if image.size != (2048, 930):
    raise SystemExit(f"Unexpected calibration image size: {image.size}")
rank_sample = image.crop((278, 34, 305, 64))
if rank_sample.width < 20 or rank_sample.height < 20:
    raise SystemExit("Bottom 8 calibration crop is unexpectedly small")
rank_sample.save(rank_bank / "8_red_01.png", optimize=True)
image.close()

matcher = base / "CardTemplateMatcher.kt"
s = matcher.read_text(encoding="utf-8")
if "private val bottomRankTemplates" not in s:
    anchor = "    private val bottomSuitTemplates: List<SuitTemplate>\n"
    if anchor not in s:
        raise SystemExit("bottomSuitTemplates declaration anchor missing")
    s = s.replace(anchor, anchor + "    private val bottomRankTemplates: List<Template>\n", 1)

init_anchor = '''        require(bottomSuitTemplates.map { it.suit }.toSet().containsAll(setOf("♠", "♥", "♣", "♦"))) { "Bottom-card four-suit template bank incomplete" }
'''
if "Bottom-card 8 rank template bank incomplete" not in s:
    init_extra = init_anchor + '''        val bottomRankNames = context.assets.list("bottom_rank_templates")?.filter { it.endsWith(".png") } ?: emptyList()
        bottomRankTemplates = bottomRankNames.mapNotNull { name ->
            val rank = name.substringBefore('_')
            if (rank != "8") return@mapNotNull null
            try {
                val bitmap = context.assets.open("bottom_rank_templates/$name").use { android.graphics.BitmapFactory.decodeStream(it) }
                    ?: return@mapNotNull null
                val normalized = normalize(bitmap)
                bitmap.recycle()
                if (normalized.pixels.count { it != 0 } < 12 || normalized.holes < 1) null else Template(rank, normalized)
            } catch (_: Exception) { null }
        }
        require(bottomRankTemplates.any { it.rank == "8" }) { "Bottom-card 8 rank template bank incomplete" }
'''
    if init_anchor not in s:
        raise SystemExit("bottom suit init anchor missing")
    s = s.replace(init_anchor, init_extra, 1)

old = '''        val rankTemplates = templates.filter { it.rank !in setOf("大", "小") }
        val scores = rankTemplates.map { template ->
'''
new = '''        // The first mini-card 8 has its own real-game glyph sample. Keep it
        // isolated from full-size hand templates; all other ranks retain the
        // previously verified template bank.
        val rankTemplates = templates.filter { it.rank !in setOf("大", "小", "8") } + bottomRankTemplates
        val scores = rankTemplates.map { template ->
'''
if new not in s:
    if old not in s:
        raise SystemExit("bottom rank template selection anchor missing")
    s = s.replace(old, new, 1)
matcher.write_text(s, encoding="utf-8")

gradle = root / "app/build.gradle.kts"
g = gradle.read_text(encoding="utf-8")
if 'versionName = "0.12.58"' not in g or "versionCode = 165" not in g:
    raise SystemExit("Unexpected baseline version; refusing to overwrite version")
g = g.replace('versionName = "0.12.58"', 'versionName = "0.12.59"', 1)
g = g.replace("versionCode = 165", "versionCode = 166", 1)
gradle.write_text(g, encoding="utf-8")

main = base / "MainActivity.kt"
m = main.read_text(encoding="utf-8")
if "0.12.58" not in m:
    raise SystemExit("MainActivity v0.12.58 label not found")
main.write_text(m.replace("0.12.58", "0.12.59", 1), encoding="utf-8")

print("Patched v0.12.59: added a dedicated real-game first-bottom-card red 8 rank template.")
