#!/usr/bin/env python3
from pathlib import Path
import sys, json
from PIL import Image
root=Path(sys.argv[1])
assets=root/'app/src/main/assets'
op=assets/'opponent_suit_templates'
bottom=assets/'bottom_suit_templates'
for pattern in ('spade_1*.png','club_1*.png','club_2*.png'):
    for f in op.glob(pattern): f.unlink()
source_map={
 'spade_real_01.png': bottom/'spade_01.png',
 'spade_real_06.png': bottom/'spade_06.png',
 'club_real_03.png': bottom/'club_03.png',
}
manifest=[]
for name,src in source_map.items():
    im=Image.open(src).convert('RGBA')
    dest=op/name; im.save(dest)
    manifest.append({'file':name,'source':'bottom_suit_templates/'+src.name,'purpose':'independent opponent-only suit silhouette; copied, not modified'})
    for scale in (2,3,4):
        out=im.resize((im.width*scale,im.height*scale),Image.Resampling.LANCZOS)
        fn=dest.with_name(dest.stem+f'_{scale}x.png'); out.save(fn)
        manifest.append({'file':fn.name,'source':'bottom_suit_templates/'+src.name,'scale':scale,'resampling':'Lanczos'})
for f in sorted(op.glob('heart_*.png'))+sorted(op.glob('diamond_*.png')):
    manifest.append({'file':f.name,'source':'existing opponent-only red-suit sample'})
(op/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\\n',encoding='utf-8')
gradle=root/'app/build.gradle.kts'; s=gradle.read_text(); s=s.replace('versionCode = 180','versionCode = 181').replace('versionName = "0.12.73"','versionName = "0.12.74"'); gradle.write_text(s)
main=root/'app/src/main/java/com/example/doudizhucounter/MainActivity.kt'; s=main.read_text(); s=s.replace('斗地主记牌器 0.12.73','斗地主记牌器 0.12.74'); main.write_text(s)
(root/'CHANGELOG-v0.12.74.txt').write_text('''斗地主记牌器 v0.12.74（versionCode 181）\\n\\n- 修正上下家专用花色样板中黑桃/梅花轮廓高度相似的问题。\\n- 移除上下家模板库中旧的黑桃/梅花模糊样本，加入独立黑桃与梅花形状模板。\\n- 新模板来源为项目已有 bottom_suit_templates 素材的独立副本，不影响底牌识别模板库。\\n- 红色花色模板保留；上下家仍采用2/3/4倍一致性确认和原有置信度/分差阈值。\\n- 花色无法可靠区分时继续拒绝猜测，不消耗底牌身份、不高亮。\\n- 自己手牌、上下家点数、大小王识别、余牌记账逻辑不变。\\n''',encoding='utf-8')
