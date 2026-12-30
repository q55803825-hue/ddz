from pathlib import Path
import sys, json
from PIL import Image

root=Path(sys.argv[1])
base=root/'app/src/main/java/com/example/doudizhucounter'
assets=root/'app/src/main/assets'
# Build a dedicated bank only from the six visible bottom cards in the two real-game screenshots.
bank=assets/'bottom_suit_templates'
bank.mkdir(parents=True, exist_ok=True)
sources=[
 ('Screenshot_20261221_220328_www.yifuzhiming126.cn.jpg', [('heart','slot1',(245,56,274,88)),('heart','slot2',(275,56,305,90)),('spade','slot3',(326,72,376,118))]),
 ('Screenshot_20261225_151034_www.yifuzhiming126.cn.jpg', [('spade','slot1',(245,56,274,88)),('diamond','slot2',(275,56,305,90)),('club','slot3',(326,72,376,118))]),
]
manifest=[]
for filename, entries in sources:
    src=root/filename
    if not src.exists(): raise SystemExit(f'missing real-game screenshot: {filename}')
    im=Image.open(src).convert('RGB')
    w,h=im.size
    for suit,slot,box in entries:
        # Scale calibrated screenshot-space boxes to the actual source dimensions.
        x1,y1,x2,y2=box
        crop=im.crop((round(x1*w/1830),round(y1*h/830),round(x2*w/1830),round(y2*h/830)))
        name=f'{suit}_{filename.split("_")[1]}_{slot}.png'
        crop.save(bank/name)
        manifest.append({'file':name,'suit':suit,'source':filename,'slot':slot,'source_size':[w,h],'crop_1830x830':list(box),'crop_size':list(crop.size)})
(bank/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')

# Separate bottom-card suit matcher; existing general suit matcher remains untouched.
matcher=base/'CardTemplateMatcher.kt'
s=matcher.read_text()
s=s.replace('    private val suitTemplates: List<SuitTemplate>\n','    private val suitTemplates: List<SuitTemplate>\n    private val bottomSuitTemplates: List<SuitTemplate>\n',1)
anchor='''        require(suitTemplates.map { it.suit }.toSet().containsAll(setOf("♠", "♥", "♣", "♦"))) {
            "Four-suit template bank incomplete"
        }
'''
insert=anchor+'''        val bottomNames = context.assets.list("bottom_suit_templates")?.filter { it.endsWith(".png") } ?: emptyList()
        bottomSuitTemplates = bottomNames.mapNotNull { name ->
            val suit = when (name.substringBefore('_')) {
                "spade" -> "♠"; "heart" -> "♥"; "club" -> "♣"; "diamond" -> "♦"; else -> return@mapNotNull null
            }
            try {
                val bitmap = context.assets.open("bottom_suit_templates/$name").use { android.graphics.BitmapFactory.decodeStream(it) }
                    ?: return@mapNotNull null
                val normalized = normalize(bitmap)
                bitmap.recycle()
                if (normalized.pixels.count { it != 0 } < 8) null else SuitTemplate(suit, normalized)
            } catch (_: Exception) { null }
        }
        require(bottomSuitTemplates.map { it.suit }.toSet().containsAll(setOf("♠", "♥", "♣", "♦"))) {
            "Bottom-card four-suit template bank incomplete"
        }
'''
if anchor not in s: raise SystemExit('suit init anchor missing')
s=s.replace(anchor,insert,1)
old='''    /** Bottom-card-only suit entry point; kept separate from other OCR call sites. */
    fun matchBottomSuit(glyph: Bitmap): String? = matchSuit(glyph, 0.01f, true)
'''
new='''    /** Bottom-card-only suit matcher. Uses only the six calibrated bottom-card samples. */
    fun matchBottomSuit(glyph: Bitmap): String? {
        if (bottomSuitTemplates.isEmpty() || glyph.width < 5 || glyph.height < 6) return null
        val candidate = normalize(glyph)
        if (candidate.pixels.count { it != 0 } < 8) return null
        val allowed = if (candidate.redRatio >= 0.45f) setOf("♥", "♦") else setOf("♠", "♣")
        val scores = bottomSuitTemplates.filter { it.suit in allowed }
            .groupBy { it.suit }
            .mapValues { (_, variants) -> variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) } }
            .toList().sortedByDescending { it.second }
        val best = scores.firstOrNull() ?: return null
        val second = scores.getOrNull(1)?.second ?: 0f
        if (best.second < 0.38f || best.second - second < 0.018f) return null
        return best.first
    }
'''
if old not in s: raise SystemExit('bottom suit method missing')
s=s.replace(old,new,1)
matcher.write_text(s)

# Correct bottom suit crop per physical slot. Third-card pip is offset right/down and is much larger.
rec=base/'CardImageRecognizer.kt'
s=rec.read_text()
old='''        data class Slot(val rank: FloatArray, val suit: FloatArray)
        val slots = listOf(
            Slot(floatArrayOf(278f/2048f,34f/930f,305f/2048f,64f/930f),
                 floatArrayOf(282f/2048f,64f/930f,300f/2048f,82f/930f)),
            Slot(floatArrayOf(311f/2048f,34f/930f,337f/2048f,64f/930f),
                 floatArrayOf(313f/2048f,64f/930f,332f/2048f,82f/930f)),
            Slot(floatArrayOf(340f/2048f,34f/930f,370f/2048f,65f/930f),
                 floatArrayOf(343f/2048f,66f/930f,365f/930f,84f/930f))
        )
'''
new='''        data class Slot(val rank: FloatArray, val suit: FloatArray)
        val slots = listOf(
            Slot(floatArrayOf(278f/2048f,34f/930f,305f/2048f,64f/930f),
                 floatArrayOf(245f/1830f,56f/830f,274f/1830f,88f/830f)),
            Slot(floatArrayOf(311f/2048f,34f/930f,337f/2048f,64f/930f),
                 floatArrayOf(275f/1830f,56f/830f,305f/1830f,90f/830f)),
            Slot(floatArrayOf(340f/2048f,34f/930f,370f/2048f,65f/930f),
                 floatArrayOf(326f/1830f,72f/830f,376f/1830f,118f/830f))
        )
'''
if old not in s: raise SystemExit('bottom slot geometry anchor missing')
s=s.replace(old,new,1)
old='''            val suitBitmap=cropBox(slot.suit)
            val suit=try { matcher.matchBottomSuit(suitBitmap) } finally { suitBitmap.recycle() }
'''
new='''            val suitBitmap=cropBox(slot.suit)
            val enlargedSuit=Bitmap.createScaledBitmap(suitBitmap, suitBitmap.width*3, suitBitmap.height*3, true)
            suitBitmap.recycle()
            val suit=try { matcher.matchBottomSuit(enlargedSuit) } finally { enlargedSuit.recycle() }
'''
if old not in s: raise SystemExit('bottom suit crop call missing')
s=s.replace(old,new,1)
rec.write_text(s)

# Expose still-tracked bottom ranks to the overlay; this is display-only.
counter=base/'CardCounter.kt'
s=counter.read_text()
s=s.replace('''    val lowerHistory: List<HistoryPlay>
)''','''    val lowerHistory: List<HistoryPlay>,
    val trackedBottomRanks: Set<String> = emptySet()
)''',1)
s=s.replace('''        return CounterViewState(remaining, upperHistory.toList(), lowerHistory.toList())''','''        return CounterViewState(remaining, upperHistory.toList(), lowerHistory.toList(), trackedBottomCards.map { it.rank }.toSet())''',1)
counter.write_text(s)
cap=base/'CaptureService.kt'
s=cap.read_text()
old='''            val highlight = count == 4 || (rank in listOf("大", "小") && bothJokersUnseen)
            val tint = if (highlight) 0xFF39FF14.toInt() else Color.WHITE
'''
new='''            val highlight = count == 4 || (rank in listOf("大", "小") && bothJokersUnseen)
            val bottomRisk = highlight && rank in state.trackedBottomRanks
            val tint = when {
                bottomRisk -> 0xFF2196F3.toInt()
                highlight -> 0xFF39FF14.toInt()
                else -> Color.WHITE
            }
'''
if old not in s: raise SystemExit('overlay tint anchor missing')
s=s.replace(old,new,1)
cap.write_text(s)

# Bump version exactly once.
gradle=root/'app/build.gradle.kts'
g=gradle.read_text()
if 'versionCode = 164' not in g or 'versionName = "0.12.57"' not in g: raise SystemExit('unexpected baseline version')
g=g.replace('versionCode = 164','versionCode = 165',1).replace('versionName = "0.12.57"','versionName = "0.12.58"',1)
gradle.write_text(g)
main=base/'MainActivity.kt'
m=main.read_text()
if '0.12.57' not in m: raise SystemExit('version label missing')
main.write_text(m.replace('0.12.57','0.12.58',1))
print('Patched v0.12.58; dedicated bottom suit assets:',len(manifest),'tracked-bottom blue tint enabled.')
