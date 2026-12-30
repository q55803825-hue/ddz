from pathlib import Path
import sys, json
root=Path(sys.argv[1]); base=root/'app/src/main/java/com/example/doudizhucounter'
matcher=base/'CardTemplateMatcher.kt'; rec=base/'CardImageRecognizer.kt'; gradle=root/'app/build.gradle.kts'
# Create an isolated opponent-only bank from the existing real-card suit crops.
# Store original, 2x and 3x Lanczos versions; never alter bottom_suit_templates.
from PIL import Image
asset=root/'app/src/main/assets/opponent_suit_templates'; asset.mkdir(parents=True,exist_ok=True)
source=root/'app/src/main/assets/suit_templates'; manifest=[]
for f in sorted(source.glob('*.png')):
    im=Image.open(f).convert('RGBA')
    im.save(asset/f.name); manifest.append({'file':f.name,'source':'suit_templates/'+f.name,'scale':1})
    for scale in (2,3):
        im.resize((im.width*scale,im.height*scale),Image.Resampling.LANCZOS).save(asset/f'{f.stem}_{scale}x.png')
        manifest.append({'file':f'{f.stem}_{scale}x.png','source':'suit_templates/'+f.name,'scale':scale,'resampling':'Lanczos'})
(asset/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
s=matcher.read_text(encoding='utf-8')
old='''    private val bottomSuitTemplates: List<SuitTemplate>
    private val bottomRankTemplates: List<Template>'''
new='''    private val bottomSuitTemplates: List<SuitTemplate>
    private val opponentSuitTemplates: List<SuitTemplate>
    private val bottomRankTemplates: List<Template>'''
assert old in s; s=s.replace(old,new,1)
anchor='''        require(bottomSuitTemplates.map { it.suit }.toSet().containsAll(setOf("♠", "♥", "♣", "♦"))) { "Bottom-card four-suit template bank incomplete" }'''
insert=anchor+'''
        // Isolated opponent-only bank: original, 2x and 3x real-card samples.
        val opponentSuitNames = context.assets.list("opponent_suit_templates")?.filter { it.endsWith(".png") } ?: emptyList()
        opponentSuitTemplates = opponentSuitNames.mapNotNull { name ->
            val suit = when (name.substringBefore('_')) { "spade" -> "♠"; "heart" -> "♥"; "club" -> "♣"; "diamond" -> "♦"; else -> return@mapNotNull null }
            try {
                val bitmap = context.assets.open("opponent_suit_templates/$name").use { android.graphics.BitmapFactory.decodeStream(it) } ?: return@mapNotNull null
                val normalized = normalize(bitmap); bitmap.recycle()
                if (normalized.pixels.count { it != 0 } < 8) null else SuitTemplate(suit, normalized)
            } catch (_: Exception) { null }
        }
        require(opponentSuitTemplates.map { it.suit }.toSet().containsAll(setOf("♠", "♥", "♣", "♦"))) { "Opponent four-suit template bank incomplete" }'''
assert anchor in s; s=s.replace(anchor,insert,1)
anchor='''    /** Dedicated big/small joker matching; ordinary rank templates are excluded. */'''
method='''    /** Opponent-only suit matcher with confidence and margin diagnostics. */
    fun matchOpponentSuitWithDiagnostics(glyph: Bitmap): Pair<String?, String> {
        if (opponentSuitTemplates.isEmpty()) return null to "上下家专用花色模板库为空"
        if (glyph.width < 4 || glyph.height < 5) return null to "上下家花色输入尺寸过小=${glyph.width}x${glyph.height}"
        val candidate = normalize(glyph)
        val ink = candidate.pixels.count { it != 0 }
        if (ink < 8) return null to "有效花色笔画像素不足=$ink"
        val allowed = if (candidate.redRatio >= 0.45f) setOf("♥", "♦") else setOf("♠", "♣")
        val scores = opponentSuitTemplates.filter { it.suit in allowed }.groupBy { it.suit }
            .mapValues { (_, variants) -> variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) } }
            .toList().sortedByDescending { it.second }
        val best = scores.firstOrNull() ?: return null to "没有可用候选"
        val second = scores.getOrNull(1)?.second ?: 0f
        val margin = best.second - second
        val detail = "专用模板候选=" + scores.joinToString { it.first + "=" + "%.3f".format(java.util.Locale.US,it.second) } +
            ";最高=" + "%.3f".format(java.util.Locale.US,best.second) + ";分差=" + "%.3f".format(java.util.Locale.US,margin) +
            ";颜色族=" + (if(candidate.redRatio>=0.45f) "红" else "黑") + ";有效像素=$ink"
        if (best.second < 0.46f || margin < 0.035f) return null to "$detail;低于可靠阈值，拒绝猜测"
        return best.first to detail
    }

'''+anchor
assert anchor in s; s=s.replace(anchor,method,1); matcher.write_text(s,encoding='utf-8')
s=rec.read_text(encoding='utf-8')
old='''        val enlarged = Bitmap.createScaledBitmap(bitmap, w * 3, h * 3, true)
        bitmap.recycle()
        return try {
            val (suit, detail) = matcher.matchBottomSuitWithDiagnostics(enlarged)
            diagnostics?.add("花色组件原尺寸=${w}x${h};放大3倍后=${enlarged.width}x${enlarged.height};模板比对=$detail")
            suit
        } finally { enlarged.recycle() }'''
new='''        val enlarged2 = Bitmap.createScaledBitmap(bitmap, w * 2, h * 2, true)
        val enlarged3 = Bitmap.createScaledBitmap(bitmap, w * 3, h * 3, true)
        return try {
            val (suit2, detail2) = matcher.matchOpponentSuitWithDiagnostics(enlarged2)
            val (suit3, detail3) = matcher.matchOpponentSuitWithDiagnostics(enlarged3)
            diagnostics?.add("上下家专用花色样板：原组件=${w}x${h};2倍=${enlarged2.width}x${enlarged2.height}[$detail2];3倍=${enlarged3.width}x${enlarged3.height}[$detail3]")
            if (suit2 != null && suit2 == suit3) suit2 else null
        } finally { bitmap.recycle(); enlarged2.recycle(); enlarged3.recycle() }'''
assert old in s; s=s.replace(old,new,1); rec.write_text(s,encoding='utf-8')
s=gradle.read_text(encoding='utf-8')
assert 'versionName = "0.12.68"' in s and 'versionCode = 175' in s
s=s.replace('versionName = "0.12.68"','versionName = "0.12.69"',1).replace('versionCode = 175','versionCode = 176',1)
gradle.write_text(s,encoding='utf-8')
print('Applied v0.12.69 isolated opponent suit bank and 2x/3x consensus matcher.')
