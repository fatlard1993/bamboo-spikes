#!/usr/bin/env python3
"""Generate Bamboo Spikes' mod menu icon: the spike block as a player sees it
in the inventory, drawn from the mod's own block model and texture, standing
on a dirt floor with a skeleton's skull and a bone among its posts: the trap
and what it killed.

The block is not redrawn by hand. The script reads the mod's
models/block/bamboo_spikes_up.json (the model the item and the upright block
use) and its 32x32 bamboo_spikes.png, and casts every pixel of a fixed
isometric view onto the model's boxes, the same three faces the inventory
shows, top lit and the two sides shaded the way the game shades them, with a
one pixel dark line where one post stands in front of another. Every texel
is a whole number of pixels: the mod's texture, the half size skull, and the
bone (16 pixels lying over half a block) all come out 2 pixels a texel
across, the dirt 4. The skull, bone and dirt come out of the vanilla jar.

Pure stdlib PNG reader and writer (zlib + struct) so it runs without Pillow,
the same script generated art approach as the rest of the suite.
Deterministic: re-running produces identical bytes. Nothing is smoothed.

Usage: python3 generate_icon.py [path/to/minecraft.jar]
"""

import glob
import json
import os
import struct
import sys
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "src/main/resources/assets/bamboo-spikes-justfatlard")
OUT = os.path.join(ASSETS, "icon.png")
MODEL = os.path.join(ASSETS, "models/block/bamboo_spikes_up.json")
TEXTURE = os.path.join(ASSETS, "textures/block/bamboo_spikes.png")

SIZE = 128
CLEAR = (0, 0, 0, 0)
_JAR = None


def minecraft_version():
    """The version this mod targets, so the icon is cut from the same jar the
    mod is built against rather than whatever happens to be cached."""
    path = os.path.join(HERE, "gradle.properties")
    if not os.path.exists(path):
        return None
    for line in open(path):
        key, sep, value = line.partition("=")
        if sep and key.strip() == "minecraft_version":
            return value.strip()
    return None


def find_jar():
    """Loom caches the remapped Minecraft jars after a build; that is where the
    vanilla art comes from. Override with an argument or $MINECRAFT_JAR."""
    global _JAR
    if _JAR:
        return _JAR
    if len(sys.argv) > 1:
        _JAR = sys.argv[1]
        return _JAR
    if os.environ.get("MINECRAFT_JAR"):
        _JAR = os.environ["MINECRAFT_JAR"]
        return _JAR
    cache = os.path.expanduser("~/.gradle/caches/fabric-loom")
    names = ("minecraft-merged.jar", "minecraft-client.jar")
    found = []
    version = minecraft_version()
    if version:
        for name in names:
            found += glob.glob(os.path.join(cache, version, name))
    if not found:
        for name in names:
            found += glob.glob(os.path.join(cache, "*", name))
    if not found:
        sys.exit("no cached Minecraft jar found: build the mod once, "
                 "or pass a jar path as the first argument")
    _JAR = max(found, key=os.path.getmtime)
    return _JAR


def vanilla(name):
    """Read assets/minecraft/textures/<name> out of the vanilla jar."""
    with zipfile.ZipFile(find_jar()) as jar:
        return decode_png(jar.read("assets/minecraft/textures/" + name))


def decode_png(data):
    """Minimal PNG reader: no interlacing, every colour type and bit depth
    vanilla actually ships. Returns rows of RGBA tuples."""
    pos = 8
    idat = b""
    width = height = depth = ctype = None
    palette = trns = None
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            width, height, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
            assert interlace == 0, "interlaced PNG not supported"
        elif tag == b"PLTE":
            palette = body
        elif tag == b"tRNS":
            trns = body
        elif tag == b"IDAT":
            idat += body
        elif tag == b"IEND":
            break

    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
    stride = (width * channels * depth + 7) // 8
    step = max(1, (channels * depth) // 8)
    raw = zlib.decompress(idat)
    out = bytearray(stride * height)
    prev = bytearray(stride)
    p = 0
    for y in range(height):
        filt = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if filt == 1:
            for i in range(step, stride):
                line[i] = (line[i] + line[i - step]) & 0xFF
        elif filt == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif filt == 3:
            for i in range(stride):
                a = line[i - step] if i >= step else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif filt == 4:
            for i in range(stride):
                a = line[i - step] if i >= step else 0
                b = prev[i]
                c = prev[i - step] if i >= step else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        out[y * stride:(y + 1) * stride] = line
        prev = line

    pixels = []
    if depth < 8:
        per = 8 // depth
        mask = (1 << depth) - 1
        for y in range(height):
            base = y * stride
            row = []
            for x in range(width):
                i = x * channels
                value = (out[base + i // per] >> (8 - depth * (i % per + 1))) & mask
                if ctype == 3:
                    r, g, b = palette[value * 3:value * 3 + 3]
                    a = trns[value] if trns and value < len(trns) else 255
                    row.append((r, g, b, a))
                else:
                    v = value * 255 // mask
                    row.append((v, v, v, 255))
            pixels.append(row)
        return pixels

    for y in range(height):
        base = y * stride
        row = []
        for x in range(width):
            i = base + x * channels
            if ctype == 6:
                row.append(tuple(out[i:i + 4]))
            elif ctype == 2:
                row.append((out[i], out[i + 1], out[i + 2], 255))
            elif ctype == 4:
                row.append((out[i], out[i], out[i], out[i + 1]))
            elif ctype == 0:
                row.append((out[i], out[i], out[i], 255))
            else:
                r, g, b = palette[out[i] * 3:out[i] * 3 + 3]
                a = trns[out[i]] if trns and out[i] < len(trns) else 255
                row.append((r, g, b, a))
        pixels.append(row)
    return pixels


def write_png(path, pixels):
    """pixels: rows of RGBA tuples."""
    height = len(pixels)
    width = len(pixels[0])
    raw = b"".join(b"\x00" + b"".join(bytes(px) for px in row) for row in pixels)

    def chunk(tag, body):
        c = tag + body
        return struct.pack(">I", len(body)) + c + struct.pack(">I", zlib.crc32(c))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    print("wrote %s (%dx%d)" % (path, width, height))



# The view. A model unit (1/16 block) is A pixels across the screen along a
# horizontal edge and B pixels tall, the 2:1 isometric pixel art draws its
# blocks in. The mod's texture has 2 texels per model unit, so A = 4 makes
# each of its texels 2 pixels wide, and B = 6 makes it 3 pixels tall: whole
# numbers both ways, and close to the inventory's own 30 degree tilt.
A = 4
B = 6

# How the game lights the three faces an inventory block shows.
LIGHT = {"up": 1.0, "south": 0.8, "east": 0.6}

OUTLINE = (12, 13, 10, 255)


def model_boxes():
    """The mod's own block model, every element as a box with the uv the
    model gives each visible face. uv is in 1/16 of the texture, as in the
    JSON; the texture is 32 pixels, so 2 texels per uv unit."""
    tex = decode_png(open(TEXTURE, "rb").read())
    per = len(tex[0]) / 16.0
    model = json.load(open(MODEL))
    boxes = []
    for el in model["elements"]:
        faces = {}
        for face in ("up", "south", "east"):
            u1, v1, u2, v2 = el["faces"][face]["uv"]
            faces[face] = (tex, (u1 * per, v1 * per, u2 * per, v2 * per))
        boxes.append((tuple(el["from"]), tuple(el["to"]), faces, "spike"))
    return boxes


def skull(x, y, z):
    """A skeleton's head at half size, 4 model units on a side, so its skin
    comes out at the mod texture's own density (2 pixels a texel). Its face
    is to the south, the viewer's left."""
    skin = vanilla("entity/skeleton/skeleton.png")
    faces = {
        "up": (skin, (8, 0, 16, 8)),
        "south": (skin, (8, 8, 16, 16)),   # the face
        "east": (skin, (16, 8, 24, 16)),   # its left side
    }
    return ((x, y, z), (x + 4, y + 4, z + 4), faces, "skull")


def lying(item, x, y, z, flip=False):
    """An item lying flat on the dirt: its 16 pixel sprite over 8 x 8 model
    units, 2 texels a unit like the block. Only the top face is drawn."""
    sprite = vanilla("item/" + item + ".png")
    uv = (16, 0, 0, 16) if flip else (0, 0, 16, 16)
    return ((x, y, z), (x + 8, y + 0.05, z + 8), {"up": (sprite, uv)}, "item")


def texel(tex, uv, s, t):
    """Sample the uv rectangle at fractions s, t across it."""
    u1, v1, u2, v2 = uv
    u = u1 + s * (u2 - u1)
    v = v1 + t * (v2 - v1)
    lo_u, hi_u = min(u1, u2), max(u1, u2)
    lo_v, hi_v = min(v1, v2), max(v1, v2)
    iu = min(max(int(u // 1), int(lo_u)), int(-(-hi_u // 1)) - 1)
    iv = min(max(int(v // 1), int(lo_v)), int(-(-hi_v // 1)) - 1)
    return tex[iv][iu]


def render(boxes, width, height, ox, oy):
    """Cast each pixel centre along the view onto every visible face; the
    nearest opaque hit wins. Screen: u = ox + (x - z) * A, v = oy + (x + z)
    * A / 2 - y * B; the viewer looks along -(1, A / B, 1). Returns colours
    and, per pixel, what kind of thing was hit."""
    floor = vanilla(FLOOR)
    canvas = [[CLEAR] * width for _ in range(height)]
    kinds = [[None] * width for _ in range(height)]
    for py in range(height):
        for px in range(width):
            pu = (px + 0.5 - ox) / A
            pv = py + 0.5 - oy
            hits = []
            for idx, (lo, hi, faces, kind) in enumerate(boxes):
                x0, y0, z0 = lo
                x1, y1, z1 = hi
                if "up" in faces:
                    s = 2.0 * (pv + y1 * B) / A
                    x, z = (s + pu) / 2, (s - pu) / 2
                    if x0 <= x <= x1 and z0 <= z <= z1:
                        hits.append((x + z + y1 * A / B, "up", faces["up"], (kind, idx),
                                     (x - x0) / (x1 - x0), (z - z0) / (z1 - z0)))
                if "south" in faces:
                    x = pu + z1
                    y = ((x + z1) * A / 2.0 - pv) / B
                    if x0 <= x <= x1 and y0 <= y <= y1:
                        hits.append((x + z1 + y * A / B, "south", faces["south"], (kind, idx),
                                     (x - x0) / (x1 - x0), (y1 - y) / (y1 - y0)))
                if "east" in faces:
                    z = x1 - pu
                    y = ((x1 + z) * A / 2.0 - pv) / B
                    if z0 <= z <= z1 and y0 <= y <= y1:
                        hits.append((x1 + z + y * A / B, "east", faces["east"], (kind, idx),
                                     (z1 - z) / (z1 - z0), (y1 - y) / (y1 - y0)))
            hits.sort(key=lambda h: -h[0])
            for depth, face, (tex, uv), kind, fs, ft in hits:
                r, g, b, a = texel(tex, uv, fs, ft)
                if a < 128:
                    continue
                k = LIGHT[face]
                canvas[py][px] = (int(r * k), int(g * k), int(b * k), 255)
                kinds[py][px] = (kind[0], kind[1], depth)
                break
            else:
                # nothing in the way: the floor, y = 0, tiled one texel a unit
                s = 2.0 * pv / A
                x, z = (s + pu) / 2, (s - pu) / 2
                r, g, b, _ = floor[int(z // 1) % 16][int(x // 1) % 16]
                canvas[py][px] = (int(r * DIM), int(g * DIM), int(b * DIM), 255)
    return canvas, kinds


def outline(canvas, kinds, wanted):
    """A one pixel dark line on the far side of every edge where a post (or
    the skull, or a bone) stands in front of something else, so the posts
    keep apart instead of melting into one green mass."""
    h, w = len(canvas), len(canvas[0])
    out = [row[:] for row in canvas]
    for y in range(h):
        for x in range(w):
            me = kinds[y][x]
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < w and 0 <= ny < h):
                    continue
                n = kinds[ny][nx]
                if n is None or n[0] not in wanted:
                    continue
                if me is None or (n[1] != me[1] and n[2] > me[2] + 0.5):
                    out[y][x] = OUTLINE
                    break
    return out


# The floor of the pit: vanilla dirt, one texel per model unit, in shadow so
# the yellow-green posts and the bone white stand off it.
FLOOR = "block/dirt.png"
DIM = 0.4

# Where the model's origin lands on the 128 pixel canvas: the block centred
# across, its tallest post near the top, room in front for what it killed.
OX = 64
OY = 42


def build_icon():
    boxes = model_boxes() + [
        # what is left of the last thing that walked in: a bone on the dirt
        # in front of the posts, and the skull among the short ones
        lying("bone", 6, 0, 14),
        skull(13, 0, 10),
    ]
    canvas, kinds = render(boxes, SIZE, SIZE, OX, OY)
    return outline(canvas, kinds, ("spike", "skull", "item"))


if __name__ == "__main__":
    write_png(OUT, build_icon())
