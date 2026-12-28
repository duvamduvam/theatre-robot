"""Matières de Didier et des objets du jeu : couleurs relevées sur les photos, images dessinées par programme."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from textures import POLICE, R, bruit, salit


def bois(teinte, px=512, contraste=1.0):
    """Veines verticales, tuile de 0,5 m (uv = 2)."""
    x = np.linspace(0, 1, px, endpoint=False)
    onde = sum(np.sin(2 * np.pi * (k * x + R.random())) / k ** .7 for k in (3, 5, 9, 17, 31, 47)) / 3
    y = np.linspace(0, 2 * np.pi, px)[:, None]
    dev = (np.sin(y) * 5 + np.sin(2 * y + 1) * 3).astype(int)
    v = onde[(np.arange(px)[None] + dev) % px] * 16
    fil = np.repeat(bruit(px, px, 2, 9)[::16], 16, axis=0)[:px]          # fibres étirées
    a = np.array(teinte, float) + (contraste * (v + fil))[..., None] * (1, .85, .6)
    return Image.fromarray(a.clip(0, 255).astype("u1"))


def relief(h, force):
    """Carte de normales d'une carte de hauteur (raccordable)."""
    gx, gy = ((np.roll(h, -1, a) - np.roll(h, 1, a)) * force for a in (1, 0))
    n = np.stack([-gx, gy, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=2)[..., None]
    return Image.fromarray(((n * .5 + .5) * 255).astype("u1"))


def larmee(teinte, px=512, pas=4):
    """Tôle larmée : groupes de cinq larmes, tournés d'un quart de tour un sur deux. Tuile de 0,16 m (uv = 6,25)."""
    im = Image.new("L", (px, px), 0)
    d, c = ImageDraw.Draw(im), px / pas
    for i in range(pas):
        for j in range(pas):
            for k in range(5):
                e, s = (k - 2) * c * .17, 1 if (i + j) % 2 else -1
                l = c * (.40 - .05 * abs(k - 2))
                x, y = (i + .5) * c + e * .7, (j + .5) * c + e * .7 * -s
                d.line([x - l * .7, y - l * .7 * s, x + l * .7, y + l * .7 * s], fill=255, width=int(c * .065))
    h = np.asarray(im.filter(ImageFilter.GaussianBlur(px / 256)), float) / 255
    a = np.array(teinte, float) + (h * 34 + bruit(px, px, 40, 8))[..., None]
    return Image.fromarray(a.clip(0, 255).astype("u1")), relief(h, 2.2)


def grille_led(px=256):
    """Diffuseur blanc, damier de LED à peine visible. Tuile = 8 LED (0,085 m, uv = 11,8)."""
    im = Image.new("RGB", (px, px), (226, 223, 214))
    d, c = ImageDraw.Draw(im), px / 8
    for i in range(8):
        for j in range(8):
            d.rectangle([i * c + c * .2, j * c + c * .2, i * c + c * .8, j * c + c * .8], fill=(212, 209, 201))
    return im.filter(ImageFilter.GaussianBlur(1.5))


def grain(teinte, force=14, px=256):
    return Image.fromarray((np.array(teinte, float) + (bruit(px, px, 2, force) + bruit(px, px, 24, force))[..., None]).clip(0, 255).astype("u1"))


def toutes():
    t, tr = larmee((146, 30, 38))
    return {
        # Didier
        "sapin": dict(image=bois((196, 140, 82)), uv=2, rugosite=.45),
        "acajou": dict(image=bois((132, 70, 48), contraste=.7), uv=2, rugosite=.4),
        "lame": dict(image=bois((214, 164, 104)), uv=2, rugosite=.5),
        "larmee": dict(image=t, relief=tr, uv=6.25, rugosite=.42, metal=.1),
        "acier_noir": dict(couleur=(.045, .045, .05), rugosite=.55),
        "acier": dict(couleur=(.66, .66, .65), metal=.25, rugosite=.35),
        "fonte": dict(couleur=(.48, .47, .45), metal=.2, rugosite=.55),
        "laiton": dict(couleur=(.55, .42, .22), metal=.2, rugosite=.4),
        "pneu": dict(image=grain((44, 43, 42), 10), uv=6, rugosite=.95),
        "jante": dict(couleur=(.62, .05, .06), rugosite=.4),
        "membrane": dict(couleur=(.03, .03, .032), rugosite=.8),
        "diffuseur": dict(image=grille_led(), uv=11.8, rugosite=.55),
        "chapeau": dict(image=grain((34, 52, 82), 7), uv=4, rugosite=.6),
        "cou_bleu": dict(couleur=(.03, .30, .52), rugosite=.25),
        "coque_oeil": dict(couleur=(.36, .09, .12), rugosite=.38),
        "face_oeil": dict(image=grain((214, 212, 208), 9), uv=8, rugosite=.6),
        "servo": dict(couleur=(.035, .035, .04), rugosite=.4),
        "fil_rouge": dict(couleur=(.75, .05, .04), rugosite=.5),
        "fil_jaune": dict(couleur=(.85, .65, .05), rugosite=.5),
        "led": dict(couleur=(.8, .8, .77), rugosite=.6),
    }


def police(t):
    return ImageFont.truetype(POLICE, t)


def affiche_chat(l=704, h=896):
    """Le chat à lunettes, vert sur violet."""
    im = Image.new("RGB", (l, h), (112, 34, 164))
    d = ImageDraw.Draw(im)
    for k in range(18):
        a = k * np.pi / 9
        d.polygon([(l / 2, 420), (l / 2 + 900 * np.cos(a), 420 + 900 * np.sin(a)), (l / 2 + 900 * np.cos(a + .17), 420 + 900 * np.sin(a + .17))], fill=(130, 48, 184))
    v, f = (58, 190, 84), (30, 116, 52)
    d.polygon([(190, 330), (205, 130), (340, 250)], fill=v)
    d.polygon([(514, 330), (499, 130), (364, 250)], fill=v)
    d.polygon([(215, 290), (222, 180), (300, 250)], fill=f)
    d.polygon([(489, 290), (482, 180), (404, 250)], fill=f)
    d.ellipse([160, 210, 544, 590], fill=v)
    for x in (258, 446):
        d.ellipse([x - 82, 318, x + 82, 470], fill=(250, 226, 60), outline=(20, 18, 24), width=17)
        d.ellipse([x - 13, 346, x + 13, 442], fill=(16, 16, 18))
    d.line([334, 390, 370, 390], fill=(20, 18, 24), width=17)
    d.polygon([(332, 488), (372, 488), (352, 512)], fill=(226, 90, 130))
    d.arc([302, 490, 352, 540], 0, 160, fill=(20, 40, 24), width=7)
    d.arc([352, 490, 402, 540], 20, 180, fill=(20, 40, 24), width=7)
    for s in (-1, 1):
        for k in (-1, 0, 1):
            d.line([352 + s * 62, 512 + k * 13, 352 + s * 216, 505 + k * 36], fill=(236, 240, 230), width=5)
    d.text((l / 2, 690), "IL TE", anchor="mm", font=police(104), fill=(252, 232, 70))
    d.text((l / 2, 800), "REGARDE", anchor="mm", font=police(104), fill=(252, 232, 70))
    return salit(im, 5)


def plan_info(l=1300, h=750):
    im = Image.new("RGB", (l, h), (240, 238, 230))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, l, 118], fill=(24, 58, 112))
    d.text((40, 60), "ÎLE DE NANTES", anchor="lm", font=police(62), fill="white")
    d.text((l - 40, 60), "Vous êtes ici", anchor="rm", font=police(40), fill=(255, 214, 60))
    ile = [(60, 470), (190, 330), (430, 250), (700, 230), (800, 300), (770, 400), (560, 520), (300, 610), (110, 590)]
    d.rectangle([40, 150, 840, h - 40], fill=(150, 196, 220))
    d.polygon(ile, fill=(226, 218, 188), outline=(120, 110, 90))
    for _ in range(46):
        x, y = R.uniform(200, 720), R.uniform(290, 520)
        d.rectangle([x, y, x + R.uniform(12, 44), y + R.uniform(10, 26)], fill=(196, 160, 128))
    d.line([(690, 300), (520, 400), (330, 480), (150, 540)], fill=(214, 40, 34), width=9)
    d.ellipse([500, 380, 540, 420], fill=(214, 40, 34), outline="white", width=5)
    for k, t in enumerate(("1  Les Nefs", "2  Le Grand Éléphant", "3  Le Carrousel", "4  La grue jaune", "5  Les Anneaux", "6  Hangar à Bananes", "7  La Titan grise")):
        d.text((880, 180 + k * 72), t, font=police(33), fill=(30, 40, 60))
    return salit(im, 4)


def cadran(px=512):
    im = Image.new("RGB", (px, px), (244, 243, 236))
    d, c = ImageDraw.Draw(im), px / 2
    for k in range(60):
        a, r = k * np.pi / 30, .80 if k % 5 == 0 else .87
        d.line([c + c * r * np.cos(a), c + c * r * np.sin(a), c + c * .92 * np.cos(a), c + c * .92 * np.sin(a)], fill=(24, 24, 28), width=13 if k % 5 == 0 else 4)
    for a, r, w in ((-60, .52, 19), (90 - 52, .76, 13)):                 # arrêtée
        a = np.radians(a)
        d.line([c - c * .1 * np.cos(a), c - c * .1 * np.sin(a), c + c * r * np.cos(a), c + c * r * np.sin(a)], fill=(20, 20, 24), width=w)
    d.ellipse([c - 17, c - 17, c + 17, c + 17], fill=(190, 30, 26))
    return salit(im, 4)


def graffiti(l=1700, h=1000):
    im = salit(Image.new("RGB", (l, h), (172, 168, 160)), 15)
    d = ImageDraw.Draw(im)
    for _ in range(26):
        x, y, r = R.uniform(120, l - 120), R.uniform(230, h - 230), R.uniform(70, 210)
        d.ellipse([x - r, y - r * .7, x + r, y + r * .7], fill=[(224, 40, 142), (30, 190, 226), (250, 208, 40)][int(R.integers(3))])
    im = im.filter(ImageFilter.GaussianBlur(12))
    d, x = ImageDraw.Draw(im), 120
    for k, (c, t) in enumerate(zip("ZORG44", (520, 440, 470, 450, 360, 390))):
        f, y = police(t), h * .54 + (-1) ** k * 34
        for w, coul in ((46, (250, 250, 250)), (30, (24, 16, 40))):
            d.text((x, y), c, anchor="lm", font=f, fill=coul, stroke_width=w, stroke_fill=coul)
        d.text((x, y), c, anchor="lm", font=f, fill=[(246, 60, 150), (40, 200, 236), (252, 214, 50), (90, 214, 90), (250, 120, 40), (180, 90, 240)][k])
        x += t * .60
    for _ in range(22):                                                   # coulures
        x, y = R.uniform(140, l - 140), R.uniform(h * .62, h * .74)
        d.line([x, y, x, y + R.uniform(40, 190)], fill=[(246, 60, 150), (40, 200, 236), (24, 16, 40)][int(R.integers(3))], width=7)
    return im


def ecriteau(texte, fond, encre, l=512, h=384, t=70):
    im = Image.new("RGB", (l, h), fond)
    d = ImageDraw.Draw(im)
    d.rectangle([14, 14, l - 14, h - 14], outline=encre, width=9)
    d.multiline_text((l / 2, h / 2), texte, anchor="mm", align="center", font=police(t), fill=encre, spacing=16)
    return salit(im, 6)


def ciel_dans_flaque(px=512):
    n = sum(bruit(px, px, g, 1 / k) for k, g in ((1, 170), (2, 80), (4, 34)))
    f = np.clip(n * .8 + .45, 0, 1)[..., None]
    a = np.array((104, 124, 142)) * (1 - f) + np.array((196, 204, 208)) * f
    a = np.concatenate([a, a[::-1]])                                      # en miroir : sans raccord visible
    return Image.fromarray(np.concatenate([a, a[:, ::-1]], 1).clip(0, 255).astype("u1")).resize((px, px))


def herbe(px=512):
    a = np.array((74, 122, 44), float) + (bruit(px, px, 3, 34) + bruit(px, px, 60, 14))[..., None] * (1, 1, .5)
    return Image.fromarray(a.clip(0, 255).astype("u1"))


def objets():
    m = toutes()
    plat = lambda im, **k: dict(image=im, rugosite=.6, **k)               # image entière : UV de 0 à 1
    m.update({
        "bois_gris": dict(image=bois((150, 116, 78)), uv=2, rugosite=.75), "bois_fonce": dict(image=bois((96, 64, 40)), uv=2, rugosite=.6),
        "rouge": dict(couleur=(.62, .035, .03), rugosite=.38), "blanc": dict(couleur=(.86, .86, .83), rugosite=.5),
        "jaune": dict(couleur=(.88, .62, .03), rugosite=.45), "vert": dict(couleur=(.05, .36, .11), rugosite=.45),
        "gris": dict(couleur=(.30, .31, .33), rugosite=.5), "violet": dict(couleur=(.30, .06, .50), rugosite=.5),
        "orange": dict(image=grain((240, 96, 18), 8), uv=3, rugosite=.5), "plastique": dict(couleur=(.90, .38, .07), rugosite=.28),
        "plastique_fonce": dict(couleur=(.40, .13, .03), rugosite=.3), "caoutchouc": dict(couleur=(.035, .035, .037), rugosite=.85),
        "toile_rouge": dict(image=grain((186, 34, 28), 9), uv=3, rugosite=.9), "toile_ecrue": dict(image=grain((232, 224, 204), 9), uv=3, rugosite=.9),
        "marbre": dict(image=grain((222, 219, 210), 14), uv=2, rugosite=.25), "rotin": dict(image=bois((178, 128, 72), contraste=1.6), uv=6, rugosite=.7),
        "plume": dict(image=grain((128, 132, 142), 16), uv=5, rugosite=.8), "plume_claire": dict(image=grain((168, 172, 180), 14), uv=5, rugosite=.8),
        "plume_noire": dict(couleur=(.07, .07, .085), rugosite=.7), "gorge": dict(couleur=(.10, .30, .25), metal=.3, rugosite=.3), "patte": dict(couleur=(.72, .22, .18), rugosite=.6),
        "sable": dict(image=grain((206, 178, 126), 20), uv=1.5, rugosite=1.0), "herbe": dict(image=herbe(), uv=1, rugosite=1.0),
        "brin": dict(couleur=(.20, .42, .09), rugosite=.9), "globe": dict(couleur=(1, 1, .97), emission=(.75, .73, .66), rugosite=.3),
        "tole_rouge": dict(image=grain((158, 34, 28), 12), uv=1, rugosite=.55), "beton": dict(image=grain((166, 162, 154), 16), uv=1, rugosite=.95),
        "ciel": dict(image=ciel_dans_flaque(), uv=.4, rugosite=.08), "mouille": dict(image=grain((92, 88, 82), 10), uv=2, rugosite=.35),
        "chat": plat(affiche_chat()), "plan": plat(plan_info()), "cadran": plat(cadran()), "tag": plat(graffiti()),
        "interdit": plat(ecriteau("PELOUSE\nINTERDITE", (196, 32, 26), (248, 246, 240))),
        "fragile": plat(ecriteau("FRAGILE\nNANTES", (172, 130, 82), (150, 28, 22), t=92)),
        "maree": plat(ecriteau("NANU 440 721 3\n22G1", (158, 34, 28), (236, 230, 222), 768, 256, 66)),
    })
    return m
