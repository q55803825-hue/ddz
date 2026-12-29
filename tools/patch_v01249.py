from pathlib import Path
import sys
from PIL import Image

if len(sys.argv) != 2:
    raise SystemExit('usage: patch_v01249.py <project-root>')
project = Path(sys.argv[1])
repo = Path(__file__).resolve().parents[1]
cap = project / 'app/src/main/java/com/example/doudizhucounter/CaptureService.kt'
s = cap.read_text(encoding='utf-8')
if 'lastUpperSmallJokerLogMessage' not in s or 'recognizeFixedOpponentJokers(full, "lower"' not in s:
    raise SystemExit('Unexpected source baseline; expected v0.12.48')

s = s.replace('    private var lastUpperSmallJokerLogMessage = ""\n',
              '    private val loggedBottomCards = mutableSetOf<String>()\n    private var lastBottomProgressMessage = ""\n', 1)
start = s.index('    // Log only after an upper-player Small Joker is accepted by the ledger.')
end = s.index('    override fun onCreate()', start)
helper = '''    // The in-app log is reserved exclusively for the three bottom cards.
    private fun bottomRecognitionLog(message: String) {
        val prefs = getSharedPreferences("own_hand_debug", MODE_PRIVATE)
        val stamp = java.text.SimpleDateFormat("HH:mm:ss", java.util.Locale.US).format(java.util.Date())
        val old = prefs.getString("lines", "") ?: ""
        val lines = (old.lines().filter { it.isNotBlank() } + "$stamp  $message").takeLast(100)
        prefs.edit().putString("lines", lines.joinToString("\\n")).apply()
    }

    private fun logBottomRecognitionProgress() {
        val ranks = cachedBottomRanks.take(3)
        val suits = cachedBottomSuits.take(3)
        val paired = minOf(ranks.size, suits.size)
        for (i in 0 until paired) {
            val rank = ranks[i]
            val suit = suits[i]
            val key = "$i|$rank|$suit"
            if (loggedBottomCards.add(key)) bottomRecognitionLog("识别出${suit}${rank}")
        }
        val missing = 3 - paired
        val progress = if (missing > 0) "底牌识别进度：已识别${paired}张，还有${missing}张未识别" else "三张底牌已全部识别"
        if (progress != lastBottomProgressMessage) {
            bottomRecognitionLog(progress)
            lastBottomProgressMessage = progress
        }
    }

'''
s = s[:start] + helper + s[end:]
s = s.replace('                lastUpperSmallJokerLogMessage = ""\n',
              '                loggedBottomCards.clear()\n                lastBottomProgressMessage = ""\n', 1)
s = s.replace('; if (side == "upper") lastUpperSmallJokerLogMessage = ""', '', 1)
s = s.replace('''                        upperSmallJokerLog(if (delta.contains("大")) "上家出王炸（大王+小王）" else "上家出小王")
''', '', 1)
s = s.replace('''                        bottomRecognitionPending = true
                        val success = cachedBottomRanks.size == 3 && cachedBottomSuits.size == 3
''', '''                        bottomRecognitionPending = true
                        loggedBottomCards.clear()
                        lastBottomProgressMessage = ""
                        logBottomRecognitionProgress()
                        val success = cachedBottomRanks.size == 3 && cachedBottomSuits.size == 3
''', 1)
s = s.replace('''                    counter.setTrackedBottomCards(cachedBottomRanks.zip(cachedBottomSuits).map { TrackedBottomCard(it.first, it.second) })

                    bottomRecognitionPending = false
''', '''                    counter.setTrackedBottomCards(cachedBottomRanks.zip(cachedBottomSuits).map { TrackedBottomCard(it.first, it.second) })

                    logBottomRecognitionProgress()
                    bottomRecognitionPending = false
''', 1)
s = s.replace('''                    cardPanel?.post { refreshOverlay() }
                }
            }
            val bottomNow = cachedBottomRanks
''', '''                    cardPanel?.post { refreshOverlay() }
                }
                if (!cachedBottomBackVisible && bottomRecognitionPending) logBottomRecognitionProgress()
            }
            val bottomNow = cachedBottomRanks
''', 1)
s = s.replace('''            // Six approved screenshots show only one lower-player Joker letter strip.
            // The left candidate is empty felt and must never be classified as a card.
            listOf(0.7290f to 0.7410f)''', '''            // Lower Wang-zha has adjacent red Big-Joker and black/white Small-Joker glyphs.
            listOf(0.7093f to 0.7213f, 0.7290f to 0.7410f)''', 1)
for stale in ('jokerRecognitionLog', 'lastUpperSmallJokerLogMessage', 'lastInAppJokerLogs'):
    if stale in s:
        raise SystemExit('Stale non-bottom logger remains: ' + stale)
if s.count('bottomRecognitionLog(') < 3:
    raise SystemExit('Bottom-card incremental logger was not installed')
cap.write_text(s, encoding='utf-8')

main = project / 'app/src/main/java/com/example/doudizhucounter/MainActivity.kt'
m = main.read_text(encoding='utf-8')
m = m.replace('斗地主记牌器 0.12.48', '斗地主记牌器 0.12.49', 1)
m = m.replace('日志只记录上家实际出小王后的记账结果，可查看、复制和清空。',
              '日志只记录三张底牌的逐张识别结果及未识别数量，可查看、复制和清空。', 1)
main.write_text(m, encoding='utf-8')

gradle = project / 'app/build.gradle.kts'
g = gradle.read_text(encoding='utf-8')
if 'versionCode = 155' not in g or 'versionName = "0.12.48"' not in g:
    raise SystemExit('Unexpected version metadata; refusing to overwrite')
g = g.replace('versionCode = 155', 'versionCode = 156', 1).replace('versionName = "0.12.48"', 'versionName = "0.12.49"', 1)
gradle.write_text(g, encoding='utf-8')

shot = repo / 'Screenshot_20261228_151943_com.huawei.photos.jpg'
if not shot.is_file():
    raise SystemExit('Missing lower Wang-zha screenshot in repository checkout')
asset_dir = project / 'app/src/main/assets/opponent_joker_templates'
asset_dir.mkdir(parents=True, exist_ok=True)
with Image.open(shot) as im:
    im = im.convert('RGB')
    sx, sy = im.width / 1830.0, im.height / 820.0
    samples = [('大', (1298,254,1320,362), 'lower-wangzha-big.png'),
               ('小', (1334,254,1356,362), 'lower-wangzha-small.png')]
    for rank, box, name in samples:
        actual = tuple(round(v * (sx if i % 2 == 0 else sy)) for i, v in enumerate(box))
        crop = im.crop(actual)
        red = sum(1 for r,g,b in crop.getdata() if r > 95 and r > g*1.22 and r > b*1.18)
        ink = sum(1 for r,g,b in crop.getdata() if (r+g+b)/3 < 165 or (r > 95 and r > g*1.22 and r > b*1.18))
        ratio = red / max(1, ink)
        if ink < 100 or (rank == '大' and ratio < .35) or (rank == '小' and ratio > .12):
            raise SystemExit(f'Joker crop validation failed: {name}, red_ratio={ratio:.3f}, ink={ink}')
        crop.save(asset_dir / name, format='PNG')
        print(f'added {name}: crop={actual}, red_ratio={ratio:.3f}, ink={ink}')

print('Patched v0.12.48 -> v0.12.49 / versionCode 156')
print('Only bottom-card recognition is logged; each newly paired rank+suit is logged once.')
print('Lower player scans both Big-Joker and Small-Joker letter columns.')
