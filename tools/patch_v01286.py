from pathlib import Path
import subprocess, sys
r=Path(sys.argv[1])
# First reapply all 0.12.85 fixes (Joker cross-colour accounting, linked remaining-row tint,
# and per-bottom-card recognition logs) to the 0.12.82 baseline.
subprocess.run([sys.executable, str(Path(__file__).with_name('patch_v01285b.py')), str(r)], check=True)
# Fix the UI state: expose the linked Joker pair, not only the exact bottom Joker.
f=r/'app/src/main/java/com/example/doudizhucounter/CardCounter.kt'
s=f.read_text()
old='''        return CounterViewState(remaining, upperHistory.toList(), lowerHistory.toList(), trackedBottomCards.map { it.rank }.toSet())'''
new='''        return CounterViewState(remaining, upperHistory.toList(), lowerHistory.toList(), trackedBottomRanks())'''
assert old in s, 'viewState tracked-bottom state line missing'
s=s.replace(old,new,1)
f.write_text(s)
# Improve opponent ordinary-rank recall for small 6/4 glyphs; keep own-hand path unchanged.
f=r/'app/src/main/java/com/example/doudizhucounter/CaptureService.kt'
s=f.read_text()
old='''imageRecognizer.recognizeWithPositions(zones[0].second, 0.52f, 0.64f, 0.018f, false'''
new='''imageRecognizer.recognizeWithPositions(zones[0].second, 0.58f, 0.60f, 0.012f, false'''
assert old in s, 'upper opponent rank settings missing'
s=s.replace(old,new,1)
old='''imageRecognizer.recognizeWithPositions(zones[1].second, 0.52f, 0.64f, 0.018f, false'''
new='''imageRecognizer.recognizeWithPositions(zones[1].second, 0.58f, 0.60f, 0.012f, false'''
assert old in s, 'lower opponent rank settings missing'
s=s.replace(old,new,1)
f.write_text(s)
# Version metadata
f=r/'app/build.gradle.kts'
s=f.read_text()
assert 'versionCode = 192' in s and 'versionName = "0.12.85"' in s
s=s.replace('versionCode = 192','versionCode = 193',1).replace('versionName = "0.12.85"','versionName = "0.12.86"',1)
f.write_text(s)
f=r/'app/src/main/java/com/example/doudizhucounter/MainActivity.kt'
s=f.read_text()
assert '斗地主记牌器 0.12.85' in s
f.write_text(s.replace('斗地主记牌器 0.12.85','斗地主记牌器 0.12.86',1))
(r/'CHANGELOG-v0.12.86.txt').write_text('斗地主记牌器 v0.12.86（versionCode 193）\\n- 修正余牌栏状态传递：底牌任一王未出时，大王和小王余牌同时高蓝。\\n- 对手普通牌识别扩大点数扫描带并适度放宽匹配门槛，重点改善小尺寸6、4漏识别；仅影响上家/下家，不改自己的手牌识别。\\n- 保留0.12.85的大小王出牌蓝/绿联动与底牌逐张识别日志。\\n')
(r/'王炸联动规则验证-v0.12.86.txt').write_text('底牌为小王：大王余牌剩1张时大、小两行同时高蓝。底牌为大王：小王余牌剩1张时大、小两行同时高蓝。底牌任一王未出时两行均高蓝；同色王出牌历史高蓝，异色王出牌历史高绿；身份消耗后两行同时白。\\n对手点数识别：6、4仍按普通点数识别；扩大对手区域点数扫描范围并放宽匹配阈值，不触及自己手牌路径。\\n')
print('PATCH_OK')
