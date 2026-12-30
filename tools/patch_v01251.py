#!/usr/bin/env python3
from pathlib import Path
from PIL import Image, ImageDraw
import json, sys

root = Path(sys.argv[1]).resolve()
refs = Path(sys.argv[2]).resolve()
base = root / "app/src/main/java/com/example/doudizhucounter"

def replace_once(path, old, new, label):
    s = path.read_text(encoding="utf-8")
    if old not in s:
        raise SystemExit(f"{label}: source block not found")
    path.write_text(s.replace(old, new, 1), encoding="utf-8")

cap = base / "CaptureService.kt"
old = """                val bottomRankDetections = imageRecognizer.recognizeWithPositions(bottomZone, 0.41f)
                cachedBottomRanks = bottomRankDetections.map { it.rank }
                val bottomSuitDetections = imageRecognizer.recognizeSuitsWithPositions(bottomZone)
"""
new = """                // Three bottom cards overlap; whole-strip OCR joins card shadows to ranks.
                // Isolate each rank corner and use a bottom-only template bank.
                val bottomRankDetections = mutableListOf<RankDetection>()
                val rankTop = (bottomZone.height * 0.0165f).toInt().coerceAtLeast(1)
                val rankBottom = (bottomZone.height * 0.322f).toInt().coerceAtLeast(rankTop + 1)
                for (slot in 0..2) {
                    val slotLeft = (slot * bottomZone.width * 0.23f).toInt() + (bottomZone.width * 0.024f).toInt()
                    val slotRight = (slot * bottomZone.width * 0.23f).toInt() + (bottomZone.width * 0.207f).toInt()
                    val left = slotLeft.coerceIn(0, bottomZone.width - 1)
                    val right = slotRight.coerceIn(left + 1, bottomZone.width)
                    val rankCrop = Bitmap.createBitmap(bottomZone, left, rankTop, right - left, rankBottom - rankTop)
                    try {
                        val found = imageRecognizer.recognizeBottomRankWithPositions(rankCrop)
                        if (found.size == 1) bottomRankDetections.add(RankDetection(left + found[0].centerX, found[0].rank))
                    } finally { rankCrop.recycle() }
                }
                cachedBottomRanks = bottomRankDetections.sortedBy { it.centerX }.map { it.rank }
                val bottomSuitDetections = imageRecognizer.recognizeBottomSuitsWithPositions(bottomZone)
"""
replace_once(cap, old, new, "CaptureService bottom scan")

matcher_file = base / "CardTemplateMatcher.kt"
m = matcher_file.read_text(encoding="utf-8")
decl = "    private val suitTemplates: List<SuitTemplate>\n"
if decl not in m: raise SystemExit("CardTemplateMatcher property point missing")
m = m.replace(decl, decl + "    private val bottomRankTemplates: List<Template>\n", 1)
old_init = """        require(suitTemplates.map { it.suit }.toSet().containsAll(setOf("♠", "♥", "♣", "♦"))) {
            "Four-suit template bank incomplete"
        }
"""
new_init = """        require(suitTemplates.map { it.suit }.toSet().containsAll(setOf("♠", "♥", "♣", "♦"))) {
            "Four-suit template bank incomplete"
        }
        val bottomRankNames = context.assets.list("bottom_rank_templates")?.filter { it.endsWith(".png") } ?: emptyList()
        bottomRankTemplates = bottomRankNames.mapNotNull { name ->
            val fileRank = name.substringBefore('_')
            val rank = if (fileRank == "10") "0" else fileRank
            if (rank !in setOf("2", "A", "K", "Q", "J", "0", "9", "8", "7", "6", "5", "4", "3")) return@mapNotNull null
            try {
                val bitmap = context.assets.open("bottom_rank_templates/$name").use { android.graphics.BitmapFactory.decodeStream(it) }
                    ?: return@mapNotNull null
                val normalized = normalize(bitmap)
                bitmap.recycle()
                if (normalized.pixels.count { it != 0 } < 5) null else Template(rank, normalized)
            } catch (_: Exception) { null }
        }
"""
if old_init not in m: raise SystemExit("CardTemplateMatcher init point missing")
m = m.replace(old_init, new_init, 1)
joker_point = "    /** Dedicated big/small joker matching; ordinary rank templates are excluded. */\n"
method = """    /** Bottom-card-only rank bank; does not alter own-hand or opponent recognition. */
    fun matchBottomRank(glyph: Bitmap, minConfidence: Float = 0.40f, minMargin: Float = 0.015f): Match? {
        if (bottomRankTemplates.isEmpty()) return null
        val candidate = normalize(glyph)
        val scores = bottomRankTemplates.map { template ->
            val score = similarity(candidate.pixels, template.normalized.pixels) -
                0.18f * kotlin.math.abs(candidate.holes - template.normalized.holes)
            template to score
        }.groupBy { it.first.rank }
            .mapValues { (_, values) -> values.maxOf { it.second } }
            .toList().sortedByDescending { it.second }
        if (scores.isEmpty()) return null
        val best = scores[0]
        val second = scores.getOrNull(1)?.second ?: 0f
        val margin = best.second - second
        if (best.second < minConfidence || margin < minMargin) return null
        return Match(best.first, best.second, margin)
    }

"""
if joker_point not in m: raise SystemExit("CardTemplateMatcher method point missing")
m = m.replace(joker_point, method + joker_point, 1)
matcher_file.write_text(m, encoding="utf-8")

rec_file = base / "CardImageRecognizer.kt"
r = rec_file.read_text(encoding="utf-8")
point = "    fun recognizeSuits(source: Bitmap): List<String> = recognizeSuitsWithPositions(source).map { it.suit }\n"
methods = """    /** One ordinary rank in an already isolated bottom-card corner. */
    fun recognizeBottomRankWithPositions(source: Bitmap): List<RankDetection> {
        if (source.width < 4 || source.height < 5) return emptyList()
        val candidates = mergeHorizontalComponents(extractComponents(source, source.height))
        if (candidates.size != 1) return emptyList()
        val component = candidates.single()
        val width = component.rect.width()
        val height = component.rect.height()
        val glyph = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        val pixels = IntArray(width * height) { i ->
            when (component.pixels[i]) { 2 -> Color.RED; 1 -> Color.BLACK; else -> Color.WHITE }
        }
        glyph.setPixels(pixels, 0, width, 0, 0, width, height)
        val rank = try {
            matcher.matchBottomRank(glyph)?.rank ?: matcher.match(glyph, 0.41f, 0.015f)?.rank
        } finally { glyph.recycle() }
        return rank?.let { listOf(RankDetection(component.rect.left, it)) } ?: emptyList()
    }

    /** Three fixed small-suit ROIs; only used for the exposed bottom cards. */
    fun recognizeBottomSuitsWithPositions(source: Bitmap): List<SuitDetection> {
        if (source.width < 30 || source.height < 30) return emptyList()
        val xRanges = listOf(0.0473f to 0.1716f, 0.2722f to 0.3965f, 0.5089f to 0.6391f)
        val top = (source.height * 0.3058f).toInt().coerceIn(0, source.height - 1)
        val bottom = (source.height * 0.4876f).toInt().coerceIn(top + 1, source.height)
        val found = mutableListOf<SuitDetection>()
        xRanges.forEach { (leftFraction, rightFraction) ->
            val left = (source.width * leftFraction).toInt().coerceIn(0, source.width - 1)
            val right = (source.width * rightFraction).toInt().coerceIn(left + 1, source.width)
            val glyph = Bitmap.createBitmap(source, left, top, right - left, bottom - top)
            val suit = try { matcher.matchSuit(glyph) } finally { glyph.recycle() }
            if (suit != null) found.add(SuitDetection((left + right) / 2, suit))
        }
        return found
    }

"""
if point not in r: raise SystemExit("CardImageRecognizer insertion point missing")
r = r.replace(point, methods + point, 1)
rec_file.write_text(r, encoding="utf-8")

suit_labels = {
 "Screenshot_20261225_151034_www.yifuzhiming126.cn.jpg": ["spade","diamond","club"],
 "Screenshot_20261225_160531_www.yifuzhiming126.cn.jpg": ["club","diamond","heart"],
 "Screenshot_20261225_221543_www.yifuzhiming126.cn.jpg": ["spade","heart","spade"],
 "Screenshot_20261225_221958_www.yifuzhiming126.cn.jpg": ["diamond","club","club"],
 "Screenshot_20261228_151943_com.huawei.photos.jpg": ["club","club","diamond"],
 "Screenshot_20261229_025452_com.huawei.photos.jpg": ["club","diamond","heart"],
 "Screenshot_20261229_025545_com.huawei.photos.jpg": ["spade","heart","spade"],
}
suit_boxes = {
 "Screenshot_20261225_151034_www.yifuzhiming126.cn.jpg": [(10,40,27,57),(48,39,64,57),(88,39,105,57)],
 "Screenshot_20261225_160531_www.yifuzhiming126.cn.jpg": [(10,39,27,57),(48,39,64,57),(88,40,106,57)],
 "Screenshot_20261225_221543_www.yifuzhiming126.cn.jpg": [(10,40,27,57),(47,40,65,57),(88,41,105,57)],
 "Screenshot_20261225_221958_www.yifuzhiming126.cn.jpg": [(11,39,27,57),(48,39,64,57),(88,39,105,57)],
 "Screenshot_20261228_151943_com.huawei.photos.jpg": [(10,39,27,57),(48,39,64,57),(88,39,104,56)],
 "Screenshot_20261229_025452_com.huawei.photos.jpg": [(10,39,27,57),(48,40,65,57),(88,39,105,56)],
 "Screenshot_20261229_025545_com.huawei.photos.jpg": [(10,41,27,57),(47,39,64,56),(88,41,105,57)],
}
rank_labels = {
 "Screenshot_20261225_151034_www.yifuzhiming126.cn.jpg": ["A","6","10"],
 "Screenshot_20261225_160531_www.yifuzhiming126.cn.jpg": ["3","6","5"],
 "Screenshot_20261225_221543_www.yifuzhiming126.cn.jpg": ["7","6","K"],
 "Screenshot_20261225_221958_www.yifuzhiming126.cn.jpg": ["4","4","Q"],
 "Screenshot_20261228_151943_com.huawei.photos.jpg": ["9","6","10"],
 "Screenshot_20261229_025452_com.huawei.photos.jpg": ["3","6","5"],
 "Screenshot_20261229_025545_com.huawei.photos.jpg": ["7","6","K"],
}
rank_boxes = {
 "Screenshot_20261225_151034_www.yifuzhiming126.cn.jpg": [(9,8,32,36),(49,7,67,37),(86,7,111,36)],
 "Screenshot_20261225_160531_www.yifuzhiming126.cn.jpg": [(9,7,32,36),(49,7,67,37),(86,7,111,36)],
 "Screenshot_20261225_221543_www.yifuzhiming126.cn.jpg": [(9,8,32,36),(48,8,67,37),(86,8,111,36)],
 "Screenshot_20261225_221958_www.yifuzhiming126.cn.jpg": [(10,7,32,36),(49,7,67,37),(86,7,111,36)],
 "Screenshot_20261228_151943_com.huawei.photos.jpg": [(9,7,32,36),(49,7,67,37),(86,7,111,36)],
 "Screenshot_20261229_025452_com.huawei.photos.jpg": [(9,7,32,36),(49,7,67,37),(86,7,111,36)],
 "Screenshot_20261229_025545_com.huawei.photos.jpg": [(9,8,32,36),(48,7,67,37),(86,8,111,36)],
}
def write_bank(folder, labels, boxes, minimum_per_class=3):
    folder.mkdir(parents=True, exist_ok=True)
    for p in folder.glob("*.png"): p.unlink()
    counts = {}
    manifest = []
    preview_items = []
    for filename, classes in labels.items():
        source = refs / filename
        if not source.is_file(): raise SystemExit(f"missing screenshot {source}")
        im = Image.open(source).convert("RGB")
        w,h = im.size
        zone = im.crop((int(w*0.134), int(h*0.034), int(w*0.205), int(h*0.146)))
        for slot, cls in enumerate(classes):
            l,t,rr,b = boxes[filename][slot]
            box = (max(0,l-1), max(0,t-1), min(zone.width,rr+1), min(zone.height,b+1))
            glyph = zone.crop(box)
            counts[cls] = counts.get(cls,0) + 1
            name = f"{cls}_{counts[cls]:02d}.png"
            glyph.save(folder/name, format="PNG", optimize=True)
            manifest.append({"class":cls,"file":name,"source":filename,"crop":list(box),"slot":slot+1,"size":list(glyph.size)})
            preview_items.append((cls,name,glyph.copy()))
    if any(counts.get(k,0) < minimum_per_class for k in set(sum(labels.values(), []))):
        raise SystemExit(f"template bank incomplete: {counts}")
    (folder/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    cols=6; cw=120; ch=112
    preview=Image.new("RGB",(cols*cw,((len(preview_items)+cols-1)//cols)*ch),"white")
    draw=ImageDraw.Draw(preview)
    for i,(cls,name,glyph) in enumerate(preview_items):
        x=(i%cols)*cw; y=(i//cols)*ch
        glyph.thumbnail((76,76))
        preview.paste(glyph,(x+(cw-glyph.width)//2,y+22))
        draw.text((x+3,y+3),cls,fill="black")
        draw.text((x+3,y+94),name,fill="black")
    preview.save(folder/"preview.png")

write_bank(root/"app/src/main/assets/suit_templates", suit_labels, suit_boxes)
write_bank(root/"app/src/main/assets/bottom_rank_templates", rank_labels, rank_boxes, minimum_per_class=1)

gradle = root/"app/build.gradle.kts"
g = gradle.read_text(encoding="utf-8").replace("versionCode = 157","versionCode = 158").replace('versionName = "0.12.50"','versionName = "0.12.51"')
if 'versionCode = 158' not in g or 'versionName = "0.12.51"' not in g: raise SystemExit("version update failed")
gradle.write_text(g,encoding="utf-8")
main = base/"MainActivity.kt"
main.write_text(main.read_text(encoding="utf-8").replace("斗地主记牌器 0.12.50","斗地主记牌器 0.12.51"),encoding="utf-8")
print("v0.12.51 patch applied: isolated ranks + 17 small-suit samples + 21 bottom-rank samples")
