#!/usr/bin/env python3
from pathlib import Path
import sys, json, shutil
from PIL import Image, ImageDraw

root = Path(sys.argv[1])
repo = Path(sys.argv[2])
source = repo / 'Screenshot_20261231_000843_com.huawei.photos.jpg'
if not source.is_file():
    raise SystemExit(f'missing reference screenshot: {source}')
entries = [
    # Four clean, rank-free suit glyphs from the confirmed lower "下家" played-card row.
    ('diamond', '9', (1466, 374, 1494, 415)),
    ('heart',   '8', (1513, 374, 1541, 415)),
    ('spade',   '7', (1559, 374, 1588, 415)),
    ('club',    '6', (1606, 374, 1635, 415)),
]
im = Image.open(source).convert('RGB')
if im.size != (2376, 1080):
    raise SystemExit(f'unexpected reference image size {im.size}; refusing guessed crops')
op = root / 'app/src/main/assets/opponent_suit_templates'
op.mkdir(parents=True, exist_ok=True)
refdir = root / 'reference_screenshots'
refdir.mkdir(parents=True, exist_ok=True)
shutil.copy2(source, refdir / source.name)
manifest_path = op / 'manifest.json'
manifest_text = manifest_path.read_text(encoding='utf-8').strip()
manifest_text = manifest_text.removesuffix(chr(92) + 'n')
manifest = json.loads(manifest_text)
for p in op.glob('*_real_20261231_000843_*.png'):
    p.unlink()
manifest = [m for m in manifest if 'real_20261231_000843_' not in m.get('file','')]
thumbs = []
suit_symbols = {'diamond':'♦','heart':'♥','spade':'♠','club':'♣'}
for suit, rank, box in entries:
    crop = im.crop(box)
    name = f'{suit}_real_20261231_000843_{rank}.png'
    crop.save(op / name)
    manifest.append({'file':name,'suit':suit_symbols[suit],
        'source':f'reference_screenshots/{source.name}','source_card':f'{rank}{suit_symbols[suit]}',
        'crop_box_xyxy':list(box),'purpose':'confirmed lower-player (下家) real-play suit glyph; shared by upper/lower opponents; rank-free crop only'})
    for scale in (2,3,4):
        crop.resize((crop.width*scale,crop.height*scale),Image.Resampling.LANCZOS).save(op/f'{Path(name).stem}_{scale}x.png')
    thumbs.append((rank+suit_symbols[suit],crop.resize((88,112),Image.Resampling.NEAREST)))
(op/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
preview=Image.new('RGB',(7*112,160),'white'); d=ImageDraw.Draw(preview)
for i,(label,thumb) in enumerate(thumbs):
    x=i*112+12; preview.paste(thumb,(x,28)); d.text((x+24,8),label,fill='black')
preview.save(refdir/'opponent_suit_crop_contact_sheet.png')
gradle=root/'app/build.gradle.kts'; s=gradle.read_text(encoding='utf-8')
if 'versionCode = 181' not in s or 'versionName = "0.12.74"' not in s: raise SystemExit('unexpected baseline version')
gradle.write_text(s.replace('versionCode = 181','versionCode = 182').replace('versionName = "0.12.74"','versionName = "0.12.75"'),encoding='utf-8')
main=root/'app/src/main/java/com/example/doudizhucounter/MainActivity.kt'; s=main.read_text(encoding='utf-8')
if '斗地主记牌器 0.12.74' not in s: raise SystemExit('MainActivity version label not found')
main.write_text(s.replace('斗地主记牌器 0.12.74','斗地主记牌器 0.12.75'),encoding='utf-8')
(root/'CHANGELOG-v0.12.75.txt').write_text('''斗地主记牌器 v0.12.75（versionCode 182）

- 从仓库原始实战截图 Screenshot_20261231_000843_com.huawei.photos.jpg 中，经用户确认的下家出牌区域提取四种花色样板。
- 仅保留四张干净样本：9♦、8♥、7♠、6♣；裁剪框只包含花色符号，不包含点数；每张原始裁剪图及2/3/4倍副本均保留。
- 四种样板由上家和下家共同使用；仅用于对手花色识别。
- 保存原始截图、裁剪坐标、来源牌面和contact sheet，便于以后复核及重新裁剪。
- 样本仅加入 opponent_suit_templates，上下家专用；不覆盖或修改自己的手牌模板、底牌模板。
- 仍保持现有花色置信度和分差阈值，低置信度继续拒绝猜测，不因点数相同直接高亮或消耗底牌身份。
- 版本号同步：APP显示0.12.75，versionName 0.12.75，versionCode 182。
''',encoding='utf-8')
for suit,rank,_ in entries:
    p=op/f'{suit}_real_20261231_000843_{rank}.png'
    if not p.is_file() or p.stat().st_size<40: raise SystemExit(f'bad crop: {p}')
    print('crop-check', p.name, 'bytes=', p.stat().st_size, 'size=', Image.open(p).size)
    for scale in (2,3,4):
        q=op/f'{p.stem}_{scale}x.png'
        if not q.is_file() or q.stat().st_size<40: raise SystemExit(f'bad scaled crop: {q}')
print('created 4 clean real suit crops + 12 scaled copies; preview and original screenshot preserved')
