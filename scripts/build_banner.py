"""Build the animated profile artwork (assets/banner-*.svg and assets/film-*.svg).

The artwork reuses the fonts and the avatar frames of the portfolio repository, so it
needs a checkout of JotaFon.github.io with `npm install` already run:

    python scripts/build_banner.py --portfolio ../JotaFon.github.io

Requires Pillow and fonttools. Everything is inlined in the SVG (text as outlines, avatar
frames as data URIs) because an SVG shown through <img> cannot load external files.
"""

import argparse
import base64
import io
import math
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 880, 250
BAND = 29
PITCH = 22
PAPER, INK, NIGHT = '#f3f3f0', '#202020', '#161616'
THEMES = {
    'light': {'page': PAPER, 'ink': INK, 'band': INK, 'hole': PAPER, 'muted': '#5b5b5b'},
    'dark': {'page': NIGHT, 'ink': PAPER, 'band': PAPER, 'hole': NIGHT, 'muted': '#a9a9a4'},
}
FONTS = {
    'display': 'node_modules/@fontsource/lilita-one/files/lilita-one-latin-400-normal.woff',
    'mono': 'node_modules/@fontsource/ibm-plex-mono/files/ibm-plex-mono-latin-400-normal.woff',
}
# The loader of the portfolio: eyes open and closed, in milliseconds.
BLINK = [(False, 1000), (True, 200), (False, 500), (True, 100), (False, 2500), (True, 150)]


def number(value):
    return f'{value:.2f}'.rstrip('0').rstrip('.')


def outline(font, text, size, x, baseline, anchor='start'):
    """Text as an SVG path, so the artwork does not depend on installed fonts."""
    glyphs = font.getGlyphSet()
    cmap = font.getBestCmap()
    scale = size / font['head'].unitsPerEm
    names = [cmap[ord(character)] for character in text]
    width = sum(glyphs[name].width for name in names) * scale
    cursor = x - width if anchor == 'end' else x
    pen = SVGPathPen(glyphs, ntos=number)

    for name in names:
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, cursor, baseline)))
        cursor += glyphs[name].width * scale

    return pen.getCommands(), width


def frame(path, size):
    """An avatar frame as a small grey + alpha PNG data URI."""
    image = Image.open(path).convert('RGBA').resize((size, size), Image.LANCZOS).convert('LA')
    buffer = io.BytesIO()
    image.save(buffer, 'PNG', optimize=True)
    return 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode()


def blink_keyframes():
    """Two opposite tracks: the frames are swapped, never stacked, because both have transparent areas."""
    total = sum(duration for _, duration in BLINK)
    elapsed = 0
    opened, shut = [], []

    for closed, duration in BLINK:
        stop = number(elapsed / total * 100)
        opened.append(f'{stop}% {{ opacity: {int(not closed)}; }}')
        shut.append(f'{stop}% {{ opacity: {int(closed)}; }}')
        elapsed += duration

    return total, ' '.join(opened), ' '.join(shut)


def holes(top, theme, width):
    return ''.join(
        f'<rect x="{x}" y="{number(top + 9.5)}" width="11" height="10" rx="2.5" fill="{theme["hole"]}"/>'
        for x in range(6, width + PITCH * 2, PITCH)
    )


def film_css():
    return (
        f'.film {{ animation: film 1.4s linear infinite; }}'
        f'@keyframes film {{ to {{ transform: translateX(-{PITCH}px); }} }}'
    )


def reel(theme):
    """A film reel drawn around the origin, so it can spin without transform-box."""
    spokes = ''.join(
        f'<circle cx="{number(23 * math.cos(math.radians(angle)))}" cy="{number(23 * math.sin(math.radians(angle)))}" r="10.5" fill="{theme["page"]}"/>'
        for angle in range(-90, 270, 72)
    )

    return (
        f'<g class="reel"><circle r="43" fill="{theme["ink"]}"/><circle r="38.5" fill="none" stroke="{theme["page"]}" stroke-width="1.5"/>'
        f'{spokes}<circle r="4.5" fill="{theme["page"]}"/></g>'
    )


# Every animation starts from the finished drawing, so a renderer that shows only the first frame loses nothing.
REDUCED = '@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }'


def banner(theme, fonts, frames, disc):
    total, opened, shut = blink_keyframes()
    label, label_width = outline(fonts['mono'], 'FULL STACK DEVELOPER', 12, 238, 71.5)
    name, _ = outline(fonts['display'], 'João Victor Fonseca', 58, 224, 140)
    tagline, _ = outline(fonts['display'], 'Web & Mobile.', 31, 225.5, 183)
    site, _ = outline(fonts['mono'], 'jotafon.com', 13, 832, 183, anchor='end')
    rule = f'stroke="{theme["band"]}" stroke-width="1.5"'

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}" role="img" aria-label="João Victor Fonseca, Full Stack Developer. Web &amp; Mobile. jotafon.com">
<style>
{film_css()}
.open {{ animation: eyes-open {total}ms step-end infinite; }}
.closed {{ opacity: 0; animation: eyes-closed {total}ms step-end infinite; }}
@keyframes eyes-open {{ {opened} }}
@keyframes eyes-closed {{ {shut} }}
.face {{ animation: bob 5s ease-in-out infinite; }}
@keyframes bob {{ 50% {{ transform: translateY(-3px); }} }}
.reel {{ animation: reel 16s linear infinite; }}
@keyframes reel {{ to {{ transform: rotate(360deg); }} }}
{REDUCED}
</style>
<clipPath id="card"><rect width="{WIDTH}" height="{HEIGHT}" rx="14"/></clipPath>
<g clip-path="url(#card)">
<rect width="{WIDTH}" height="{HEIGHT}" fill="{theme['page']}"/>
<rect width="{WIDTH}" height="{BAND}" fill="{theme['band']}"/>
<rect y="{HEIGHT - BAND}" width="{WIDTH}" height="{BAND}" fill="{theme['band']}"/>
<g class="film">{holes(0, theme, WIDTH)}{holes(HEIGHT - BAND, theme, WIDTH)}</g>
<path d="M0 {BAND + 3}H{WIDTH}M0 {HEIGHT - BAND - 3}H{WIDTH}" fill="none" {rule}/>
{f'<circle cx="121" cy="125" r="84" fill="{PAPER}"/>' if disc else ''}
<g class="face">
<image class="open" href="{frames[0]}" x="48" y="52" width="146" height="146"/>
<image class="closed" href="{frames[1]}" x="48" y="52" width="146" height="146"/>
</g>
<rect x="226" y="54" width="{number(label_width + 24)}" height="26" rx="13" fill="none" {rule.replace(theme['band'], theme['ink'])}/>
<path d="{label}" fill="{theme['ink']}"/>
<path d="{name}" fill="{theme['ink']}"/>
<path d="{tagline}" fill="{theme['page']}" stroke="{theme['ink']}" stroke-width="3" stroke-linejoin="round" paint-order="stroke"/>
<path d="{site}" fill="{theme['muted']}"/>
<g transform="translate(790 104)">{reel(theme)}</g>
</g>
</svg>
'''


def film(theme):
    """A thin strip of film, used as a closing divider."""
    height = BAND

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height}" width="{WIDTH}" height="{height}" role="img" aria-label="">
<style>
{film_css()}
{REDUCED}
</style>
<clipPath id="strip"><rect width="{WIDTH}" height="{height}" rx="8"/></clipPath>
<g clip-path="url(#strip)">
<rect width="{WIDTH}" height="{height}" fill="{theme['band']}"/>
<g class="film">{holes(0, theme, WIDTH)}</g>
</g>
</svg>
'''


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--portfolio', type=Path, default=ROOT.parent / 'JotaFon.github.io', help='path to a JotaFon.github.io checkout')
    portfolio = parser.parse_args().portfolio.resolve()

    fonts = {name: TTFont(portfolio / path) for name, path in FONTS.items()}
    frames = [frame(portfolio / 'public' / name, 292) for name in ('icon1.png', 'icon2.png')]
    assets = ROOT / 'assets'
    assets.mkdir(exist_ok=True)

    for name, theme in THEMES.items():
        for target, content in ((f'banner-{name}.svg', banner(theme, fonts, frames, disc=name == 'dark')), (f'film-{name}.svg', film(theme))):
            (assets / target).write_text(content)
            print(assets / target, f'{len(content) / 1024:.0f} KB')
