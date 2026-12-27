"""Textures du monde « nantes » : matières CC0 réduites, façades et feuillage dessinés par programme."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

R = np.random.default_rng(44)
POLICE = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def bruit(l, h, grain, force):
    a = R.normal(0, 1, (max(2, h // grain), max(2, l // grain)))
    im = Image.fromarray(((a - a.min()) / np.ptp(a) * 255).astype("u1")).resize((l, h), Image.BICUBIC)
    return (np.asarray(im, float) / 255 - .5) * 2 * force


def salit(im, force=10):
    a = np.asarray(im.convert("RGB"), float)
    h, l = a.shape[:2]
    a += (bruit(l, h, 90, force) + bruit(l, h, 12, force * .5) + bruit(l, h, 2, force * .4))[..., None]
    return Image.fromarray(a.clip(0, 255).astype("u1"))


def facade(mur, cadre, style, etages=4, travees=4, px=1024):
    """Tuile de 12 m × 12 m. Rend (couleur, rugosité) ; vitres lisses."""
    im, ru = Image.new("RGB", (px, px), mur), Image.new("L", (px, px), 215)
    d, r = ImageDraw.Draw(im), ImageDraw.Draw(ru)
    H, L = px / etages, px / travees
    im.paste(salit(im, 9))
    d = ImageDraw.Draw(im)
    for e in range(etages):
        y0 = e * H
        d.rectangle([0, y0 + H * .955, px, y0 + H * .985], fill=tuple(int(c * .82) for c in mur))
        for t in range(travees):
            x0 = t * L
            if style == "balcon" and (t + e) % 2 == 0:
                b = [x0 + L * .06, y0 + H * .12, x0 + L * .94, y0 + H * .95]
            elif style == "bandeau":
                b = [x0 + L * .02, y0 + H * .28, x0 + L * .98, y0 + H * .78]
            elif style == "decale":
                s = .28 * ((e * 7 + t * 3) % 3) / 2
                b = [x0 + L * (.12 + s), y0 + H * .18, x0 + L * (.55 + s), y0 + H * .86]
            else:
                b = [x0 + L * .27, y0 + H * .2, x0 + L * .73, y0 + H * .84]
            ton = int(R.integers(38, 82))
            d.rectangle([b[0] - 6, b[1] - 6, b[2] + 6, b[3] + 9], fill=tuple(int(c * .7) for c in mur))
            d.rectangle(b, fill=cadre)
            r.rectangle(b, fill=120)
            mx = (b[0] + b[2]) / 2
            for g in ([b[0] + 6, b[1] + 6, mx - 3, b[3] - 6], [mx + 3, b[1] + 6, b[2] - 6, b[3] - 6]):
                for k in range(int(g[1]), int(g[3])):       # reflet du ciel en dégradé
                    f = 1 - (k - g[1]) / (g[3] - g[1])
                    d.line([g[0], k, g[2], k], fill=(int(ton + 45 * f), int(ton + 9 + 55 * f), int(ton + 16 + 66 * f)))
                r.rectangle(g, fill=22)
                if R.random() < .4:                         # rideau
                    d.rectangle([g[0], g[1], g[2], g[1] + (g[3] - g[1]) * R.uniform(.25, .9)], fill=(196, 190, 178))
            if style == "balcon" and (t + e) % 2 == 0:
                for x in np.arange(b[0], b[2], 9):
                    d.line([x, y0 + H * .58, x, y0 + H * .95], fill=(70, 72, 74), width=2)
                d.rectangle([b[0], y0 + H * .56, b[2], y0 + H * .59], fill=(60, 62, 64))
    return im, ru


def rdc(px=1024):
    """Rez-de-chaussée vitré, tuile 12 m × 4 m."""
    im = salit(Image.new("RGB", (px, px // 3), (120, 118, 114)))
    d = ImageDraw.Draw(im)
    for t in range(4):
        x = t * px // 4
        b = [x + 14, 46, x + px // 4 - 14, px // 3 - 14]
        d.rectangle(b, fill=(42, 44, 46))
        for y in range(b[1] + 6, b[3] - 5):
            f = (y - b[1]) / (b[3] - b[1])
            d.line([b[0] + 6, y, b[2] - 6, y], fill=(int(96 - 50 * f), int(108 - 55 * f), int(116 - 56 * f)))
        d.line([(b[0] + b[2]) // 2, b[1], (b[0] + b[2]) // 2, b[3]], fill=(42, 44, 46), width=7)
    return im


def ateliers(px=2048):
    """« Ateliers et Chantiers » : pierre claire, briques, trois rangs de baies. 24 m × 12 m."""
    im = salit(Image.new("RGB", (px, px // 2), (214, 207, 192)), 8)
    d, h = ImageDraw.Draw(im), px // 2
    brique = (150, 78, 60)
    for y0, y1 in ((.0, .035), (.33, .36), (.655, .685)):
        d.rectangle([0, h * y0, px, h * y1], fill=brique)
    for t in range(8):
        x = t * px / 8
        d.rectangle([x, 0, x + px * .012, h], fill=(196, 188, 172))
        for e, (a, b) in enumerate(((.09, .30), (.41, .63), (.73, .97))):
            c = [x + px * .036, h * a, x + px * .101, h * b]
            for k in range(6):                              # harpage de brique
                yy = c[1] + (c[3] - c[1]) * k / 6
                if k % 2 == 0:
                    d.rectangle([c[0] - 16, yy, c[2] + 16, yy + (c[3] - c[1]) / 6], fill=brique)
            d.pieslice([c[0] - 8, c[1] - 34, c[2] + 8, c[1] + 40], 180, 360, fill=brique)
            d.rectangle(c, fill=(232, 230, 222))
            for i in range(3):
                for j in range(4):
                    w, v = (c[2] - c[0]) / 3, (c[3] - c[1]) / 4
                    s = int(R.integers(48, 88))
                    d.rectangle([c[0] + i * w + 4, c[1] + j * v + 4, c[0] + (i + 1) * w - 4, c[1] + (j + 1) * v - 4],
                                fill=(s, s + 10, s + 18))
    return im


def tole(coul, px=512):
    x = np.arange(px)
    o = 18 * np.sin(x / px * 2 * np.pi * 16)
    a = np.array(coul, float) + (np.tile(o, (px, 1)) + bruit(px, px, 60, 12) + bruit(px, px, 3, 5))[..., None]
    return Image.fromarray(a.clip(0, 255).astype("u1"))


def hangar_bananes(px=2048):
    """Façade du Hangar à Bananes : béton, grandes baies noires, enseignes. 48 m × 8 m."""
    h = px // 6
    im = salit(Image.new("RGB", (px, h), (158, 153, 144)), 12)
    d = ImageDraw.Draw(im)
    noms = ["LE FERRAILLEUR", "HAB GALERIE", "WAREHOUSE", "CANAILLE"]
    teintes = [(168, 54, 40), (232, 228, 220), (34, 36, 40), (222, 168, 44)]
    for t in range(8):
        x = t * px // 8
        d.rectangle([x, 0, x + 12, h], fill=(126, 122, 114))
        c = [x + 26, int(h * .34), x + px // 8 - 14, h - 5]
        d.rectangle(c, fill=(30, 32, 34))
        for i in range(4):
            w = (c[2] - c[0]) / 4
            for y in range(c[1] + 6, c[3] - 6):
                f = (y - c[1]) / (c[3] - c[1])
                d.line([c[0] + i * w + 4, y, c[0] + (i + 1) * w - 4, y],
                       fill=(int(112 - 74 * f), int(126 - 82 * f), int(136 - 88 * f)))
        if t % 2 == 0:
            k = t // 2
            d.rectangle([x + 34, h * .12, x + px // 8 - 22, h * .28], fill=teintes[k])
            d.text((x + px / 16, h * .2), noms[k], anchor="mm", font=ImageFont.truetype(POLICE, 22),
                   fill=(250, 248, 240) if k in (0, 2) else (30, 30, 30))
    return im


def feuillage(teinte, px=512, feuilles=2600):
    """Touffe de feuilles sur fond transparent."""
    im = Image.new("RGBA", (px, px), (*teinte, 0))
    order = np.sort(R.random(feuilles))
    for f in order:                                        # du fond (sombre) vers l'avant (clair)
        a, r = R.uniform(0, 2 * np.pi), R.random() ** .62 * px * .46
        x, y, L = px / 2 + r * np.cos(a), px / 2 + r * np.sin(a) * .92, px * R.uniform(.011, .021)
        g = (.5 + .75 * f) * R.uniform(.85, 1.12) * (1.1 - .3 * y / px)
        c = tuple(int(min(255, v * g)) for v in teinte)
        t = R.uniform(0, np.pi)
        u, v = np.array([np.cos(t), np.sin(t)]) * L, np.array([-np.sin(t), np.cos(t)]) * L * .42
        o = np.array([x, y])
        ImageDraw.Draw(im).polygon([tuple(o - u), tuple(o - v), tuple(o + u), tuple(o + v)], fill=(*c, 255))
    return im


def vagues(px=1024, cote=24.0):
    """Carte de normales raccordable de `cote` mètres : clapot de rivière, crêtes en travers d'un vent d'ouest."""
    f = np.fft.fftfreq(px, cote / px)
    kx, ky = np.meshgrid(f, -f)
    k = np.hypot(kx, ky)
    k[0, 0] = 1
    vent = .25 + .75 * (kx * .92 + ky * .39) ** 2 / k ** 2
    ampl = np.where((k > .12) & (k < 9), k ** -2.1 * np.exp(-(.28 / k) ** 2), 0) * np.sqrt(vent)
    h = np.fft.fft2(R.normal(size=(px, px))) * ampl
    gx, gy = (np.fft.ifft2(2j * np.pi * q * h).real for q in (kx, ky))
    pente = .085 / np.sqrt((gx ** 2 + gy ** 2).mean())
    n = np.stack([-gx * pente, -gy * pente, np.ones_like(gx)], -1)
    n /= np.linalg.norm(n, axis=2)[..., None]
    return Image.fromarray(((n * .5 + .5) * 255).round().astype("u1"))


def fresque(px=1024):
    """Panneaux peints du Carrousel : fonds marins sur cadre doré. Tuile = un panneau (5,5 m × 3,2 m)."""
    im = Image.new("RGB", (px, px // 2), (92, 62, 30))
    d, h = ImageDraw.Draw(im), px // 2
    d.rounded_rectangle([26, 26, px - 26, h - 26], 120, fill=(184, 140, 62))
    for k in range(46, h - 46):
        f = k / h
        m = 40 + max(0, 110 - k) * .5 + max(0, k - h + 150) * .4
        d.line([m + 20, k, px - m - 20, k], fill=(int(30 + 30 * f), int(150 - 60 * f), int(150 - 30 * f)))
    for _ in range(9):
        x, y, s = R.uniform(170, px - 200), R.uniform(110, h - 110), R.uniform(24, 58)
        c = [(224, 120, 50), (240, 214, 150), (196, 60, 50), (70, 60, 110)][int(R.integers(4))]
        d.ellipse([x - s, y - s * .45, x + s, y + s * .45], fill=c)
        d.polygon([(x + s * .8, y), (x + s * 1.6, y - s * .5), (x + s * 1.6, y + s * .5)], fill=c)
    return salit(im.filter(ImageFilter.GaussianBlur(1.2)), 8)


def paves(px=1024, rangs=16):
    """Pavés de granit du quai, tuile de 2,4 m : rangs de 15 cm, pierres inégales et bombées, joints sombres."""
    a, h = np.zeros((px, px, 3)), px // rangs
    teintes = np.array([(168, 158, 142), (150, 143, 132), (178, 164, 142), (138, 134, 128), (160, 146, 128)], float)
    a[:] = (74, 68, 60)
    for r in range(rangs):
        w = R.uniform(.75, 1.35, 12)
        bords = np.round(np.concatenate([[0], np.cumsum(w / w.sum())]) * px).astype(int)
        dec = int(R.integers(0, px))
        for x0, x1 in zip(bords, bords[1:]):
            l = x1 - x0 - 7
            v, u = np.mgrid[0:h - 7, 0:l]
            f = np.maximum(np.abs(u / (l - 1) * 2 - 1), np.abs(v / (h - 8) * 2 - 1))
            rond = (np.abs(u / (l - 1) * 2 - 1) ** 5 + np.abs(v / (h - 8) * 2 - 1) ** 5) < 1.15
            c = teintes[R.integers(5)] * R.uniform(.86, 1.12) * (1.06 - .34 * f ** 4)[..., None]
            cols = (np.arange(x0 + 3, x0 + 3 + l) + dec) % px
            bloc = a[r * h + 3:r * h + 3 + h - 7][:, cols]
            a[r * h + 3:r * h + 3 + h - 7, cols] = np.where(rond[..., None], c, bloc)
    a += (bruit(px, px, 3, 13) + bruit(px, px, 9, 9))[..., None]
    return a.clip(0, 255)
