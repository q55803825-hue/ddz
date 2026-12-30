#!/usr/bin/env python3
"""Patch v0.12.69 into v0.12.70: component-independent opponent suit fallback."""
from pathlib import Path
import sys
root = Path(sys.argv[1]).resolve()
rec = root / "app/src/main/java/com/example/doudizhucounter/CardImageRecognizer.kt"
act = root / "app/src/main/java/com/example/doudizhucounter/MainActivity.kt"
gradle = root / "app/build.gradle.kts"
assert rec.exists() and act.exists() and gradle.exists()
s = rec.read_text()
old = '''            val found = recognizeSuitsWithPositions(strip, 0.06f, 0.58f, useBottomTemplates = true, diagnostics = diagnostics)
            val result = if (found.size == 1) found.single().suit else null
            diagnostics.add("花色候选数量=${found.size};候选=${found.joinToString { it.suit + "@" + it.centerX }};最终=${result ?: "未识别"}")
            result to diagnostics
'''
new = '''            val found = recognizeSuitsWithPositions(strip, 0.06f, 0.58f, useBottomTemplates = true, diagnostics = diagnostics)
            var result = if (found.size == 1) found.single().suit else null
            diagnostics.add("旧组件路径结果：候选数量=${found.size};候选=${found.joinToString { it.suit + "@" + it.centerX }};结果=${result ?: "未识别"}")
            // 备用路径直接匹配整条点数下方窄裁剪，不依赖连通域提取。
            // 2x/3x都必须通过置信度和分差门槛，且结果一致才确认。
            if (result == null) {
                val direct2 = Bitmap.createScaledBitmap(strip, strip.width * 2, strip.height * 2, true)
                val direct3 = Bitmap.createScaledBitmap(strip, strip.width * 3, strip.height * 3, true)
                try {
                    val (suit2, detail2) = matcher.matchOpponentSuitWithDiagnostics(direct2)
                    val (suit3, detail3) = matcher.matchOpponentSuitWithDiagnostics(direct3)
                    diagnostics.add("上下家花色备用直匹配：原裁剪=${strip.width}x${strip.height};不经过连通域；2倍[$detail2];3倍[$detail3]")
                    result = if (suit2 != null && suit2 == suit3) suit2 else null
                    diagnostics.add("备用直匹配最终=${result ?: "未识别（两尺度不一致或未过阈值）"}")
                } finally {
                    direct2.recycle()
                    direct3.recycle()
                }
            }
            diagnostics.add("花色最终结果=${result ?: "未识别"}")
            result to diagnostics
'''
if old not in s: raise SystemExit("recognizeSuit block not found; refusing unsafe patch")
rec.write_text(s.replace(old, new, 1))
a = act.read_text()
a2 = a.replace("斗地主记牌器 0.12.67", "斗地主记牌器 0.12.70")
if a == a2: raise SystemExit("APP visible version label not found")
act.write_text(a2)
g = gradle.read_text().replace("versionCode = 176", "versionCode = 177").replace('versionName = "0.12.69"', 'versionName = "0.12.70"')
if 'versionCode = 177' not in g or 'versionName = "0.12.70"' not in g: raise SystemExit("Gradle version update failed")
gradle.write_text(g)
(root / "CHANGELOG-v0.12.70.txt").write_text("""v0.12.70 / versionCode 177

- APP visible label and Android package versions updated to 0.12.70 / 177.
- Keep the existing component-based opponent suit recognition as the first path.
- If components fail or are ambiguous, use a direct crop-to-template fallback that bypasses connected-component extraction.
- The fallback uses only the dedicated opponent suit bank at 2x and 3x; both scales must independently pass confidence and margin gates and agree.
- Unknown/ambiguous results do not consume bottom-card identities.
- Own-hand, joker, ordinary-rank, bottom-card recognition templates and accounting logic are otherwise unchanged.
""")
print("PATCH_OK v0.12.70 versionCode 177")
