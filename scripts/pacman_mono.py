"""Repaint the Pac-Man contribution graph in the ink-and-paper palette of the banner.

The generator only ships GitHub's green themes, so the workflow runs this on its output:

    python3 scripts/pacman_mono.py dist/pacman-contribution-graph.svg dist/pacman-contribution-graph-dark.svg

A file whose name ends in "-dark.svg" gets the dark palette, which is the negative of the
light one. Standard library only, so the workflow needs no install step.
"""

import base64
import re
import struct
import sys
import zlib
from pathlib import Path

PAPER, INK, NIGHT = '#f3f3f0', '#202020', '#161616'
THEMES = {
    'light': {
        'page': PAPER,
        'ink': INK,
        # GitHub light theme -> greys: page, empty cell, the four contribution levels, walls, labels
        'swap': {'#ffffff': PAPER, '#ebedf0': '#dededa', '#9be9a8': '#b4b4af', '#40c463': '#858581', '#30a14e': '#52524f', '#216e39': INK, '#000000': INK, '#57606a': '#5b5b5b'},
        'ghosts': {'blinky': INK, 'pinky': '#52524f', 'inky': '#858581', 'clyde': '#a3a39e', 'scared': '#858581'},
    },
    'dark': {
        'page': NIGHT,
        'ink': PAPER,
        'swap': {'#0d1117': NIGHT, '#161b22': '#272727', '#0e4429': '#4a4a47', '#006d32': '#7d7d79', '#26a641': '#b4b4af', '#39d353': PAPER, '#ffffff': PAPER, '#8b949e': '#a9a9a4'},
        'ghosts': {'blinky': PAPER, 'pinky': '#c9c9c5', 'inky': '#9c9c98', 'clyde': '#7d7d79', 'scared': '#858581'},
    },
}


def rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def chunks(raw):
    position = 8

    while position < len(raw):
        length, kind = struct.unpack('>I4s', raw[position:position + 8])
        yield kind, raw[position + 8:position + 8 + length]
        position += 12 + length


def decode(raw):
    """Rows of RGBA bytes from an 8-bit, non-interlaced RGBA PNG (what the generator embeds)."""
    header = dict(chunks(raw))[b'IHDR']
    width, height, depth, colour_type, _, _, interlace = struct.unpack('>IIBBBBB', header)

    if (depth, colour_type, interlace) != (8, 6, 0):
        raise ValueError('unsupported PNG layout')

    data = zlib.decompress(b''.join(body for kind, body in chunks(raw) if kind == b'IDAT'))
    stride = width * 4
    rows, previous, position = [], bytearray(stride), 0

    for _ in range(height):
        kind = data[position]
        line = bytearray(data[position + 1:position + 1 + stride])
        position += 1 + stride

        for x in range(stride):
            left = line[x - 4] if x >= 4 else 0
            up = previous[x]
            corner = previous[x - 4] if x >= 4 else 0

            if kind == 1:
                predicted = left
            elif kind == 2:
                predicted = up
            elif kind == 3:
                predicted = (left + up) // 2
            elif kind == 4:
                a, b, c = abs(up - corner), abs(left - corner), abs(left + up - 2 * corner)
                predicted = left if a <= b and a <= c else up if b <= c else corner
            else:
                predicted = 0

            line[x] = (line[x] + predicted) & 255

        rows.append(line)
        previous = line

    return width, height, rows


def encode(width, height, rows):
    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body))

    data = zlib.compress(b''.join(b'\x00' + bytes(row) for row in rows), 9)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)) + chunk(b'IDAT', data) + chunk(b'IEND', b'')


def repaint_sprite(name, raw, theme):
    """Ghost sprites: one grey per ghost for the body, the page colour for the eyes."""
    width, height, rows = decode(raw)
    ghost = name.split('-')[1]
    eyes_only = ghost == 'eyes'
    body = rgb(theme['ghosts'].get(ghost, theme['ink']))
    # Loose eyes travel over the bare page, so they are drawn in ink with a page-coloured pupil.
    white = rgb(theme['ink'] if eyes_only else theme['page'])
    pupil = rgb(theme['page'] if eyes_only else theme['ink'])

    for row in rows:
        for x in range(0, width * 4, 4):
            red, green, blue, alpha = row[x:x + 4]

            if alpha == 0:
                continue

            if min(red, green, blue) > 170:
                colour = white
            elif ghost == 'scared':
                colour = body if blue > 150 and red < 110 else white
            elif max(red, green, blue) < 60 or (blue > 150 and red < 110 and green < 130):
                colour = pupil
            else:
                colour = body

            row[x:x + 3] = bytes(colour)

    return encode(width, height, rows)


def repaint(svg, theme):
    def sprite(match):
        try:
            data = repaint_sprite(match.group(1), base64.b64decode(match.group(3)), theme)
        except Exception as error:  # an unexpected sprite keeps its colours instead of breaking the run
            print(f'  kept {match.group(1)} as generated: {error}')
            return match.group(0)

        return match.group(1).join(('<symbol id="', '"')) + match.group(2) + base64.b64encode(data).decode()

    svg = re.sub(r'<symbol id="([^"]+)"([^>]*>\s*<image href="data:image/png;base64,)([^"]+)', sprite, svg)

    swap = theme['swap']
    svg = re.sub(r'#[0-9a-fA-F]{6}\b(?![0-9a-fA-F])', lambda match: swap.get(match.group(0).lower(), match.group(0)), svg)

    # Pac-Man: an outlined disc normally, a solid one while a power pellet is active.
    names = {'yellow': theme['page'], 'red': theme['ink']}
    svg = re.sub(r'values="([^"]*)"', lambda match: 'values="' + ';'.join(names.get(token, token) for token in match.group(1).split(';')) + '"', svg)
    svg = svg.replace('fill="yellow"', f'fill="{theme["page"]}" stroke="{theme["ink"]}" stroke-width="1.6" stroke-linejoin="round"')

    # The backdrop becomes a rounded card, like the banner.
    return svg.replace(f'<rect width="100%" height="100%" fill="{theme["page"]}"/>', f'<rect width="100%" height="100%" rx="18" fill="{theme["page"]}"/>', 1)


if __name__ == '__main__':
    for target in map(Path, sys.argv[1:]):
        theme = THEMES['dark' if target.stem.endswith('-dark') else 'light']
        target.write_text(repaint(target.read_text(), theme))
        print(target)
