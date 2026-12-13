"""Bake equirectangular Solar System Scope maps into lit sphere sprites."""
import math
from pathlib import Path
from PIL import Image

SRC = Path(__file__).with_name("src")
OUT = Path(__file__).resolve().parent

def load(name):
    return Image.open(SRC / name).convert("RGB")

def rehue(im, rgb):
    tr, tg, tb = rgb
    out = Image.new("RGB", im.size)
    src, dst = im.load(), out.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b = src[x, y]
            lum = (0.3 * r + 0.59 * g + 0.11 * b) / 255
            grain = (r - (r + g + b) / 3) * 0.45
            dst[x, y] = (
                max(0, min(255, int(tr * (0.25 + 0.9 * lum) + grain))),
                max(0, min(255, int(tg * (0.25 + 0.9 * lum) + grain * 0.6))),
                max(0, min(255, int(tb * (0.25 + 0.9 * lum) + grain * 0.3))),
            )
    return out

def bake(src, size, light=( -0.35, -0.42, 0.84)):
    w, h = src.size
    pix = src.load()
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    op = out.load()
    lx, ly, lz = light
    norm = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / norm, ly / norm, lz / norm
    for y in range(size):
        ny = (y + 0.5) / size * 2 - 1
        for x in range(size):
            nx = (x + 0.5) / size * 2 - 1
            r2 = nx * nx + ny * ny
            if r2 > 1:
                continue
            nz = math.sqrt(1 - r2)
            shade = 0.22 + 0.78 * max(0, nx * lx + ny * ly + nz * lz)
            shade *= 0.55 + 0.45 * nz
            lon = math.atan2(nx, nz)
            lat = math.asin(max(-1, min(1, -ny)))
            u = (lon / math.pi + 1) / 2
            v = 0.5 - lat / math.pi
            sx = min(w - 1, int(u * w))
            sy = min(h - 1, int(v * h))
            pr, pg, pb = pix[sx, sy]
            edge = 1 if r2 < 0.9 else max(0, (1 - r2) / 0.1)
            op[x, y] = (
                min(255, int(pr * shade)),
                min(255, int(pg * shade)),
                min(255, int(pb * shade)),
                int(255 * edge),
            )
    return out

def tint_moon(sprite, rgb, amount):
    out = sprite.copy()
    pix = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = pix[x, y]
            if not a:
                continue
            pix[x, y] = (
                int(r * (1 - amount) + rgb[0] * amount),
                int(g * (1 - amount) + rgb[1] * amount),
                int(b * (1 - amount) + rgb[2] * amount),
                a,
            )
    return out

def main():
    sun = load("Solarsystemscope_texture_2k_sun.jpg")
    bake(rehue(sun, (72, 196, 150)), 220).save(OUT / "sun-chinese.png")
    bake(rehue(sun, (236, 148, 64)), 220).save(OUT / "sun-english.png")
    bake(rehue(sun, (86, 156, 228)), 220).save(OUT / "sun-math.png")
    planets = {
        "earth": "Solarsystemscope_texture_2k_earth_daymap.jpg",
        "mars": "Solarsystemscope_texture_2k_mars.jpg",
        "jupiter": "Solarsystemscope_texture_2k_jupiter.jpg",
        "saturn": "Solarsystemscope_texture_2k_saturn.jpg",
        "neptune": "Solarsystemscope_texture_2k_neptune.jpg",
        "mercury": "Solarsystemscope_texture_2k_mercury.jpg",
        "moon": "Solarsystemscope_texture_2k_moon.jpg",
    }
    for key, filename in planets.items():
        bake(load(filename), 128).save(OUT / f"{key}.png")
    moon = bake(load("Solarsystemscope_texture_2k_moon.jpg"), 64)
    moon.save(OUT / "sat-none.png")
    for name, rgb in {
        "sat-weak": (196, 112, 72),
        "sat-consolidating": (212, 168, 84),
        "sat-proficient": (120, 196, 150),
        "sat-high": (236, 228, 196),
    }.items():
        tint_moon(moon, rgb, 0.55).save(OUT / f"{name}.png")
    print("baked", len(list(OUT.glob('*.png'))))

if __name__ == "__main__":
    main()
