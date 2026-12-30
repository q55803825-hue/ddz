from pathlib import Path
import sys, base64

root = Path(sys.argv[1])
base = root / "app/src/main/java/com/example/doudizhucounter"
assets = root / "app/src/main/assets/card_templates"
assets.mkdir(parents=True, exist_ok=True)

# Real 3 glyph sample added in v0.12.54; reuse it without carrying over
# v0.12.54's shifted crop coordinates or stricter confidence thresholds.
png = (
"iVBORw0KGgoAAAANSUhEUgAAACQAAAA0BAMAAAAQ+IcwAAABCGlDQ1BJQ0MgUHJvZmlsZQAAeJxjYGA8wQAELAYMDLl5JUVB7k4KEZFRCuwPGBiBEAwSk4sLGHADoKpv1yBqL+viUYcLcKakFicD6Q9ArFIEtBxopAiQLZIOYWuA2EkQtg2IXV5SUAJkB4DYRSFBzkB2CpCtkY7ETkJiJxcUgdT3ANk2uTmlyQh3M/Ck5oUGA2kOIJZhKGYIYnBncAL5H6IkfxEDg8VXBgbmCQixpJkMDNtbGRgkbiHEVBYwMPC3MDBsO48QQ4RJQWJRIliIBYiZ0tIYGD4tZ2DgjWRgEL7AwMAVDQsIHG5TALvNnSEfCNMZchhSgSKeDHkMyQx6QJYRgwGDIYMZAKbWPz9HbOBQAAAAMFBMVEXw2NbfoaKrV1qdLTLMa2ybOUXsxLvvucKgQT3Je4O4h4e3eoLOgn66hnn52Nf35eR+1W3pAAACjklEQVR42kWRsW8cVRDGfzMb74kY7b13FBiQ7T1T0CBrj+tJkz4RUhoqp0lBQ5ImUiSEJRepEPF/YAqo7w+gQUqTwsriJhLF+R0uMMXtvl10iX2n3UexB5lmpJ/mG803H/0QQkgcjx6SFC6EEKTvofIjgOALMXCDarfCgiV4OyiMRzGVe0RkQcbY9BykP9v55+MeXYWynRmlrc2a3LciGlC/ZQV0t3zMBPOJpEZZYWA757s9j7zhK7RCYnZzHpAPwZiJU2ClUD5502CIJUbBmCyPE9vzeWAFlQK47HqGnzeAWaEAbdSjUvwZQIdk+nTXJEAKJAoxZM8Vh2sdbKCwhAuhgDQDlij4BS2IwQAelPPN5eIOiaFe71aT3p4sTwL4YTQjbCcDSMSefW5Ngb19NN77LUGA+5PuOV/4UM+bWoGf73EPGDv89kaNAMRf//K+gZGr5qVLpdPIT0fZFD560dadIQCmEBac8Q41ZQqR7EO0Ji9/+PXyPfn7rVz9P/XXg/Khpx3LgVP6XYKvDp4F7JdmguBb6pRQfXjz6EdDVV9Jv/wzjZfg/dCMKsqylDAbASUkZ8e/V4T+K+0PxdoTA/A8h/gi1toYsqc9qBO4y6pdqdzEzt4CGADMRHkmkAHgOAEOlEOzvrbe6LoagBxgZ8m7aEPvuvQ4NIO0Q3tbWJPwWQvkXvEpee4LpP5mLfTdooGrOMlAQ6yhBxkmSYphdAEN1+quAlMjuvWp2ceR+lYT730kh7JJ5PbR18HdgBB25scWiJTtW/Nainp0fDhuchjDKWVTS+I+MDbKpsDeae8yTAcK51w1p3WKNlzS1ggFAyud9W+/9y5FoGBr8798XZ2iMOCPslzcvbMoGyfAv9/XE66qwp4xAAAAAElFTkSuQmCC"
)
(assets / "3_bottom_real_01.png").write_bytes(base64.b64decode(png))

matcher = base / "CardTemplateMatcher.kt"
s = matcher.read_text()
old = """            // 3 is an open glyph (zero enclosed holes); 8 has two enclosed loops.
            // This topology check prevents a black spade 3 from winning an 8 template
            // merely because the small, low-resolution glyphs look similar.
            score -= 0.18f * kotlin.math.abs(candidate.holes - template.normalized.holes)
"""
new = """            // A printed 3 is open (zero enclosed holes), while 9 normally has one.
            // Add a targeted 3/9 topology margin without changing other rank matching.
            score -= 0.18f * kotlin.math.abs(candidate.holes - template.normalized.holes)
            if (template.rank == "3") score += if (candidate.holes == 0) 0.16f else -0.24f
            if (template.rank == "9") score += if (candidate.holes >= 1) 0.16f else -0.24f
"""
if old not in s:
    raise SystemExit("Expected topology block not found; refusing unsafe patch")
matcher.write_text(s.replace(old, new, 1))

gradle = root / "app/build.gradle.kts"
g = gradle.read_text()
if 'versionName = "0.12.53"' not in g or "versionCode = 160" not in g:
    raise SystemExit("Unexpected baseline; expected v0.12.53 / code 160")
g = g.replace('versionName = "0.12.53"', 'versionName = "0.12.55"', 1)
g = g.replace("versionCode = 160", "versionCode = 162", 1)
gradle.write_text(g)

main = base / "MainActivity.kt"
m = main.read_text()
if "斗地主记牌器 0.12.53" not in m:
    raise SystemExit("Visible version label not found")
main.write_text(m.replace("斗地主记牌器 0.12.53", "斗地主记牌器 0.12.55", 1))

rec = (base / "CardImageRecognizer.kt").read_text()
for required in (
    "278f/2048f,34f/930f,305f/2048f,64f/930f",
    "311f/2048f,34f/930f,337f/2048f,64f/930f",
    "340f/2048f,34f/930f,370f/2048f,65f/930f",
    "matcher.match(rankBitmap,0.52f,0.02f)",
):
    if required not in rec:
        raise SystemExit("v0.12.53 crop/threshold guard failed: " + required)
print("Patched v0.12.55: restored v0.12.53 crops/gates; added real 3 sample and 3-vs-9 topology scoring")
