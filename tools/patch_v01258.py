from pathlib import Path
from PIL import Image
import json, os, sys
root=Path(sys.argv[1]); base=root/'app/src/main/java/com/example/doudizhucounter'
assets=root/'app/src/main/assets'; ws=Path(os.environ.get('GITHUB_WORKSPACE','.'))
bank=assets/'bottom_suit_templates'; bank.mkdir(parents=True,exist_ok=True)
for f in bank.glob('*.png'): f.unlink()
samples=[
 ('spade','Screenshot_20261225_151034_www.yifuzhiming126.cn.jpg',(248,58,270,84)),
 ('diamond','Screenshot_20261225_151034_www.yifuzhiming126.cn.jpg',(279,58,302,84)),
 ('club','Screenshot_20261225_151034_www.yifuzhiming126.cn.jpg',(332,74,372,116)),
 ('heart','Screenshot_20261221_220328_www.yifuzhiming126.cn.jpg',(248,58,270,84)),
 ('heart','Screenshot_20261221_220328_www.yifuzhiming126.cn.jpg',(279,58,302,84)),
 ('spade','Screenshot_20261221_220328_www.yifuzhiming126.cn.jpg',(332,74,372,116))]
def ink(c):
 r,g,b=c; return (r>95 and r>g*1.22 and r>b*1.16) or (r+g+b<435)
def components(mask,w,h):
 seen=bytearray(w*h); out=[]
 for i,v in enumerate(mask):
  if not v or seen[i]: continue
  q=[i]; seen[i]=1; pts=[]
  while q:
   j=q.pop(); pts.append(j); x=j%w; y=j//w
   for dy in (-1,0,1):
    for dx in (-1,0,1):
     nx=x+dx; ny=y+dy
     if 0<=nx<w and 0<=ny<h:
      k=ny*w+nx
      if mask[k] and not seen[k]: seen[k]=1; q.append(k)
  out.append(pts)
 return out
manifest=[]
for n,(suit,file,box) in enumerate(samples,1):
 src=ws/file
 if not src.exists(): raise SystemExit('Missing screenshot '+str(src))
 im=Image.open(src).convert('RGB'); x1,y1,x2,y2=box
 crop=im.crop((round(x1*im.width/1830),round(y1*im.height/830),round(x2*im.width/1830),round(y2*im.height/830)))
 w,h=crop.size; comps=components([int(ink(c)) for c in crop.getdata()],w,h)
 if not comps: raise SystemExit(f'No suit glyph in {file} {box}')
 pts=max(comps,key=len)
 if len(pts)<12: raise SystemExit(f'Weak suit glyph {suit} ink={len(pts)}')
 xs=[p%w for p in pts]; ys=[p//w for p in pts]; l=max(0,min(xs)-2); t=max(0,min(ys)-2); r=min(w,max(xs)+3); b=min(h,max(ys)+3)
 out=Image.new('L',(r-l,b-t),0); pix=out.load()
 for p in pts: pix[p%w-l,p//w-t]=255
 out.resize((out.width*4,out.height*4),Image.Resampling.NEAREST).save(bank/f'{suit}_{n:02d}.png')
 manifest.append({'file':f'{suit}_{n:02d}.png','suit':suit,'source':file,'crop_1830x830':box,'ink_pixels':len(pts),'scale':4})
if {x['suit'] for x in manifest}!={'spade','heart','club','diamond'}: raise SystemExit('Four suit classes missing')
(bank/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
matcher=base/'CardTemplateMatcher.kt'; s=matcher.read_text()
if 'private val bottomSuitTemplates' not in s:
 s=s.replace('    private val suitTemplates: List<SuitTemplate>\n','    private val suitTemplates: List<SuitTemplate>\n    private val bottomSuitTemplates: List<SuitTemplate>\n',1)
anchor='''        require(suitTemplates.map { it.suit }.toSet().containsAll(setOf("♠", "♥", "♣", "♦"))) {
            "Four-suit template bank incomplete"
        }
'''
extra=anchor+'''        val bottomNames = context.assets.list("bottom_suit_templates")?.filter { it.endsWith(".png") } ?: emptyList()
        bottomSuitTemplates = bottomNames.mapNotNull { name ->
            val suit = when (name.substringBefore('_')) { "spade" -> "♠"; "heart" -> "♥"; "club" -> "♣"; "diamond" -> "♦"; else -> return@mapNotNull null }
            try {
                val bitmap = context.assets.open("bottom_suit_templates/$name").use { android.graphics.BitmapFactory.decodeStream(it) } ?: return@mapNotNull null
                val normalized = normalize(bitmap); bitmap.recycle()
                if (normalized.pixels.count { it != 0 } < 12) null else SuitTemplate(suit, normalized)
            } catch (_: Exception) { null }
        }
        require(bottomSuitTemplates.map { it.suit }.toSet().containsAll(setOf("♠", "♥", "♣", "♦"))) { "Bottom-card four-suit template bank incomplete" }
'''
if 'Bottom-card four-suit template bank incomplete' not in s:
 if anchor not in s: raise SystemExit('suit init anchor missing')
 s=s.replace(anchor,extra,1)
old='    fun matchBottomSuit(glyph: Bitmap): String? = matchSuit(glyph, 0.01f, true)'
new='''    fun matchBottomSuit(glyph: Bitmap): String? {
        if (bottomSuitTemplates.isEmpty() || glyph.width < 5 || glyph.height < 6) return null
        val candidate = normalize(glyph)
        if (candidate.pixels.count { it != 0 } < 12) return null
        val allowed = if (candidate.redRatio >= 0.45f) setOf("♥", "♦") else setOf("♠", "♣")
        val scores = bottomSuitTemplates.filter { it.suit in allowed }.groupBy { it.suit }
            .mapValues { (_, variants) -> variants.maxOf { similarity(candidate.pixels, it.normalized.pixels) } }
            .toList().sortedByDescending { it.second }
        val best = scores.firstOrNull() ?: return null; val second = scores.getOrNull(1)?.second ?: 0f
        if (best.second < 0.48f || best.second - second < 0.035f) return null
        return best.first
    }'''
if 'best.second < 0.48f' not in s:
 if old not in s: raise SystemExit('bottom suit matcher anchor missing')
 s=s.replace(old,new,1)
matcher.write_text(s)
rec=base/'CardImageRecognizer.kt'; s=rec.read_text()
old='''            Slot(floatArrayOf(340f/2048f,34f/930f,370f/2048f,65f/930f),
                 floatArrayOf(343f/2048f,66f/930f,365f/930f,84f/930f))'''
new='''            Slot(floatArrayOf(340f/2048f,34f/930f,370f/2048f,65f/930f),
                 floatArrayOf(332f/1830f,74f/830f,372f/1830f,116f/830f))'''
if new not in s:
 import re
 pattern=r'            Slot\(floatArrayOf\(340f/2048f,34f/930f,370f/2048f,65f/930f\),\s*floatArrayOf\([^\n]+\)\)'
 replacement_slot = """            Slot(floatArrayOf(340f/2048f,34f/930f,370f/2048f,65f/930f),
                 floatArrayOf(332f/1830f,74f/830f,372f/1830f,116f/830f))"""
 s2,n=re.subn(pattern,lambda _m: replacement_slot,s,count=1)
 if n!=1: raise SystemExit('third suit slot not found by structural matcher')
 s=s2
old='''            val suitBitmap=cropBox(slot.suit)
            val suit=try { matcher.matchBottomSuit(suitBitmap) } finally { suitBitmap.recycle() }'''
new='''            val suitBitmap=cropBox(slot.suit)
            val enlargedSuit=Bitmap.createScaledBitmap(suitBitmap, suitBitmap.width*3, suitBitmap.height*3, true)
            suitBitmap.recycle()
            val suit=try { matcher.matchBottomSuit(enlargedSuit) } finally { enlargedSuit.recycle() }'''
if 'val enlargedSuit=Bitmap.createScaledBitmap(suitBitmap' not in s:
 if old not in s: raise SystemExit('suit enlargement anchor missing')
 s=s.replace(old,new,1)
rec.write_text(s)
counter=base/'CardCounter.kt'; s=counter.read_text()
s=s.replace('''    val lowerHistory: List<HistoryPlay>
)''','''    val lowerHistory: List<HistoryPlay>,
    val trackedBottomRanks: Set<String> = emptySet()
)''',1)
if 'fun trackedBottomRanks()' not in s:
 s=s.replace('''    @Synchronized fun ownDeductionReport() = lastOwnDeductionReport
''','''    @Synchronized fun trackedBottomRanks(): Set<String> = trackedBottomCards.map { it.rank }.toSet()

    @Synchronized fun ownDeductionReport() = lastOwnDeductionReport
''',1)
s=s.replace('''        return CounterViewState(remaining, upperHistory.toList(), lowerHistory.toList())''','''        return CounterViewState(remaining, upperHistory.toList(), lowerHistory.toList(), trackedBottomCards.map { it.rank }.toSet())''',1)
counter.write_text(s)
cap=base/'CaptureService.kt'; s=cap.read_text()
old='''            val upperSuits = if (upperJokers.isEmpty()) pairSuitsToRanks(upperRankDetections,
                imageRecognizer.recognizeSuitsWithPositions(zones[0].second), zones[0].second.width) else emptyList()
            val lowerSuits = if (lowerJokers.isEmpty()) pairSuitsToRanks(lowerRankDetections,
                imageRecognizer.recognizeSuitsWithPositions(zones[1].second), zones[1].second.width) else emptyList()'''
new='''            val trackedRanks = counter.trackedBottomRanks()
            val upperNeedsSuit = upperJokers.isEmpty() && upperRankDetections.any { it.rank in trackedRanks }
            val lowerNeedsSuit = lowerJokers.isEmpty() && lowerRankDetections.any { it.rank in trackedRanks }
            val upperSuits = if (upperNeedsSuit) pairSuitsToRanks(upperRankDetections,
                imageRecognizer.recognizeSuitsWithPositions(zones[0].second), zones[0].second.width) else emptyList()
            val lowerSuits = if (lowerNeedsSuit) pairSuitsToRanks(lowerRankDetections,
                imageRecognizer.recognizeSuitsWithPositions(zones[1].second), zones[1].second.width) else emptyList()'''
if 'val upperNeedsSuit' not in s:
 if old not in s: raise SystemExit('opponent suit scan anchor missing')
 s=s.replace(old,new,1)
old='''            val highlight = count == 4 || (rank in listOf("大", "小") && bothJokersUnseen)
            val tint = if (highlight) 0xFF39FF14.toInt() else Color.WHITE'''
new='''            val highlight = count == 4 || (rank in listOf("大", "小") && bothJokersUnseen)
            val bottomRisk = highlight && rank in state.trackedBottomRanks
            val tint = when { bottomRisk -> 0xFF2196F3.toInt(); highlight -> 0xFF39FF14.toInt(); else -> Color.WHITE }'''
if 'val bottomRisk = highlight && rank in state.trackedBottomRanks' not in s:
 if old not in s: raise SystemExit('overlay tint anchor missing')
 s=s.replace(old,new,1)
cap.write_text(s)
gradle=root/'app/build.gradle.kts'; g=gradle.read_text()
if 'versionCode = 164' not in g or 'versionName = "0.12.57"' not in g: raise SystemExit('Unexpected baseline version')
gradle.write_text(g.replace('versionCode = 164','versionCode = 165',1).replace('versionName = "0.12.57"','versionName = "0.12.58"',1))
main=base/'MainActivity.kt'; m=main.read_text()
if '0.12.57' not in m: raise SystemExit('MainActivity version label missing')
main.write_text(m.replace('0.12.57','0.12.58',1))
print('Patched v0.12.58 with six isolated suit glyph samples and conditional opponent suit OCR.')
