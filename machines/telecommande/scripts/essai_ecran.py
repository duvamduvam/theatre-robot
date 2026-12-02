#!/usr/bin/env python3
"""Essai d'écran de la télécommande (lot L4d-1b, spec L4 décision 4 et §12.2 décision 34), AVANT
d'écrire les pilotes écran et toucher. Lancé à la main, DANS le conteneur du Pi (Pillow, numpy et
evdev y sont ; /dev de l'hôte y est en lecture seule sous /hote/dev) :

    sudo docker exec -it dadou-telecommande-container \
        python3 /home/ros2_ws/src/telecommande/conf/scripts/essai_ecran.py

Trois temps, mesures écrites dans un JSON (par défaut /home/ros2_ws/log/essai-ecran.json, soit
~/ros2_ws/log/ sur le Pi) et résumées à la fin :
1. les dix vues de référence de telecommande_core (test/vues.py), rendues par `ecran.rendre`,
   comparées aux PNG de test/references/, copiées dans le framebuffer ; puis `--images` rendus
   complets chronométrés (rendu Pillow, conversion, copie) -> images par seconde ;
2. les quatre coins (`--coins`, par défaut) : une cible par coin, valeurs brutes du toucher (la
   calibration de la décision 37) ;
3. `--duree` secondes de toucher libre : chaque appui est dessiné là où il tombe ; délais mesurés :
   horodatage noyau de l'évènement -> lecture, et -> image copiée dans le framebuffer.
   Le délai doigt -> évènement (échantillonnage du contrôleur tactile) ne se mesure pas en
   logiciel : il faudrait une caméra ; le délai évènement -> affiché est ce que le pilote ajoutera.

Toucher (02/12, T42) : l'écran KeDei KD0350AV02, XPT2046 en SPI lu par le pilote `ads7846` (overlay
de machine.yml, axes redressés par le noyau), lien /dev/input/didier-toucher. Un appui = BTN_TOUCH à
1, émis par ads7846 au premier échantillon d'un appui, avec ABS_X/ABS_Y ; ABS_PRESSURE n'est pas lu.
Le toucher libre dessine le brut converti SANS échanger les axes : un cercle loin du doigt dit un
overlay mal redressé (swapxy, invx, invy), pas une conversion à corriger ici.

Verdict (décision 34) : 5 images/s ou plus et toucher sous 200 ms -> `rendu_ms: 200` ; entre 2 et 5
-> rendu_ms monte (500 au plus) ; sous 2 -> repli pygame (§9). Rien n'est écrit ailleurs que dans
le framebuffer et le JSON ; aucun nœud ROS n'est lancé ni contacté.
"""
import argparse
import json
import math
import pathlib
import select
import sys
import time

ICI = pathlib.Path(__file__).resolve()
LARGEUR, HAUTEUR = 480, 320


def _sources():
    """Les paquets : le dépôt (machines/telecommande/scripts -> packages/) ou le conteneur (src/)."""
    depot = ICI.parents[3] / "packages"
    racine = depot if (depot / "telecommande_core").is_dir() else pathlib.Path("/home/ros2_ws/src")
    for paquet in ("telecommande_core", "theatre_contrats", "theatre_gabarit"):
        sys.path.insert(0, str(racine / paquet))
    sys.path.insert(0, str(racine / "telecommande_core" / "test"))
    return racine


class Framebuffer:
    """Un framebuffer Linux : géométrie relue dans /sys/class/graphics/<fbN>/, image copiée d'un bloc."""

    def __init__(self, chemin):
        self.chemin = chemin
        sysfs = pathlib.Path("/sys/class/graphics") / pathlib.Path(chemin).name
        self.nom = (sysfs / "name").read_text().strip()
        self.largeur, self.hauteur = (int(v) for v in (sysfs / "virtual_size").read_text().split(","))
        self.bpp = int((sysfs / "bits_per_pixel").read_text())
        self.pas = int((sysfs / "stride").read_text()) if (sysfs / "stride").exists() else \
            self.largeur * self.bpp // 8
        self.f = open(chemin, "r+b", buffering=0)

    def convertir(self, image):
        import numpy as np
        if image.size != (self.largeur, self.hauteur):   # 480 × 320 dessiné, HDMI en 720 × 480
            image = image.resize((self.largeur, self.hauteur))
        rgb = np.asarray(image.convert("RGB"), dtype=np.uint16)
        if self.bpp == 16:                       # RGB565 petit-boutiste (fbtft, vc4)
            pixels = ((rgb[..., 0] >> 3) << 11) | ((rgb[..., 1] >> 2) << 5) | (rgb[..., 2] >> 3)
            lignes = pixels.astype("<u2").tobytes()
            octets = self.largeur * 2
        elif self.bpp == 32:                     # XRGB8888 : B, G, R, X en mémoire
            bgrx = np.zeros(rgb.shape[:2] + (4,), dtype=np.uint8)
            bgrx[..., 0], bgrx[..., 1], bgrx[..., 2] = rgb[..., 2], rgb[..., 1], rgb[..., 0]
            lignes = bgrx.tobytes()
            octets = self.largeur * 4
        else:
            raise SystemExit(f"profondeur {self.bpp} bits non prise en charge")
        if self.pas == octets:
            return lignes
        bourre = b"\0" * (self.pas - octets)
        return b"".join(lignes[i:i + octets] + bourre for i in range(0, len(lignes), octets))

    def copier(self, donnees):
        self.f.seek(0)
        self.f.write(donnees)


def _ms(debut):
    return (time.perf_counter() - debut) * 1000


def essai_images(fb, ecran, vues, references, n):
    """Les vues de référence une par une (vue à l'œil), puis n rendus complets chronométrés."""
    from PIL import Image
    identiques = {}
    for nom, vue in vues.items():
        image = ecran.rendre(vue)
        ref = references / f"{nom}.png"
        identiques[nom] = ref.exists() and Image.open(ref).convert("RGB").tobytes() == \
            image.convert("RGB").tobytes()
        fb.copier(fb.convertir(image))
        print(f"  {nom:10s} affichée, identique à la référence : {identiques[nom]}")
        time.sleep(0.6)
    rendu, conversion, copie = [], [], []
    liste = list(vues.values())
    debut_total = time.perf_counter()
    for i in range(n):
        t = time.perf_counter()
        image = ecran.rendre(liste[i % len(liste)])
        rendu.append(_ms(t))
        t = time.perf_counter()
        donnees = fb.convertir(image)
        conversion.append(_ms(t))
        t = time.perf_counter()
        fb.copier(donnees)
        copie.append(_ms(t))
    total_s = time.perf_counter() - debut_total

    def stats(v):
        v = sorted(v)
        return {"moyenne_ms": round(sum(v) / len(v), 1), "max_ms": round(v[-1], 1),
                "p95_ms": round(v[min(len(v) - 1, int(0.95 * len(v)))], 1)}
    return {"identiques_aux_references": identiques, "n": n, "images_par_s": round(n / total_s, 2),
            "rendu": stats(rendu), "conversion": stats(conversion), "copie": stats(copie)}


def trouver_toucher(chemin):
    import evdev
    if chemin:
        return evdev.InputDevice(chemin)
    racine = pathlib.Path("/hote/dev/input") if pathlib.Path("/hote/dev/input").is_dir() else \
        pathlib.Path("/dev/input")
    if (racine / "didier-toucher").exists():     # le lien de la règle udev : pas de devinette
        return evdev.InputDevice(str(racine / "didier-toucher"))
    for ev in sorted(racine.glob("event*")):
        dev = evdev.InputDevice(str(ev))
        caps = dev.capabilities().get(evdev.ecodes.EV_ABS, [])
        codes = {c[0] if isinstance(c, tuple) else c for c in caps}
        if {evdev.ecodes.ABS_X, evdev.ecodes.ABS_Y} <= codes and "HDMI" not in dev.name:
            return dev
    raise SystemExit(f"aucun toucher (ABS_X/ABS_Y) dans {racine} : overlay ads7846 chargé ? "
                     "(grep -A4 ADS7846 /proc/bus/input/devices ; dmesg | grep ads7846)")


def appuis(dev, fin):
    """Rend (x, y, horodatage noyau en s, heure de lecture en s) à chaque APPUI (BTN_TOUCH 1), position
    prise au SYN_REPORT qui le suit ; s'arrête à `fin` (time.time())."""
    from evdev import ecodes
    x = y = None
    appui, t_evt = False, None
    while time.time() < fin:
        if not select.select([dev.fd], [], [], 0.1)[0]:
            continue
        for e in dev.read():
            if e.type == ecodes.EV_ABS and e.code == ecodes.ABS_X:
                x = e.value
            elif e.type == ecodes.EV_ABS and e.code == ecodes.ABS_Y:
                y = e.value
            elif e.type == ecodes.EV_KEY and e.code == ecodes.BTN_TOUCH and e.value == 1:
                appui, t_evt = True, e.timestamp()
            elif e.type == ecodes.EV_SYN and appui and x is not None:
                appui = False
                yield x, y, t_evt, time.time()


def gros_texte(image, texte, y, zoom=4):
    """La consigne en GROS, centrée (police par défaut agrandie `zoom` fois : l'écran fait 3,5 pouces,
    la consigne en petit n'était pas lue — toucher libre resté sans appui le 02/12)."""
    from PIL import Image, ImageDraw
    w = int(ImageDraw.Draw(image).textlength(texte)) + 2
    petit = Image.new("RGB", (w, 12), "black")
    ImageDraw.Draw(petit).text((1, 0), texte, fill="white")
    grand = petit.resize((w * zoom, 12 * zoom), Image.NEAREST)
    image.paste(grand, ((LARGEUR - grand.width) // 2, y))


def image_cible(cx, cy, texte):
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (LARGEUR, HAUTEUR), "black")
    gros_texte(image, "TOUCHE LA CROIX", HAUTEUR // 2 - 24)
    d = ImageDraw.Draw(image)
    d.line((cx - 15, cy, cx + 15, cy), fill="red", width=3)
    d.line((cx, cy - 15, cx, cy + 15), fill="red", width=3)
    return image


def essai_coins(fb, dev, delai_s):
    coins = {"haut_gauche": (20, 20), "haut_droite": (LARGEUR - 20, 20),
             "bas_droite": (LARGEUR - 20, HAUTEUR - 20), "bas_gauche": (20, HAUTEUR - 20)}
    brut = {}
    for nom, (cx, cy) in coins.items():
        fb.copier(fb.convertir(image_cible(cx, cy, f"touchez la croix ({nom})")))
        print(f"  touchez la croix {nom} ({delai_s} s au plus)")
        for x, y, _, _ in appuis(dev, time.time() + delai_s):
            brut[nom] = {"pixel": [cx, cy], "brut": [x, y]}
            print(f"    brut {x}, {y}")
            break
        else:
            print("    rien")
        time.sleep(0.5)                          # le doigt se lève : on vide le tampon
        while select.select([dev.fd], [], [], 0)[0]:
            list(dev.read())
    return brut


def vers_pixel(x, y, coins, absinfo):
    """Brut -> pixel : par les coins mesurés s'il y en a deux opposés, sinon par les bornes evdev.
    ABS_X donne la colonne, ABS_Y la ligne : jamais d'échange ici (ancienne devinette par les écarts de
    la diagonale : 1946 contre 1950 sur le KD0350BV01, elle échangeait des axes déjà droits)."""
    if "haut_gauche" in coins and "bas_droite" in coins:
        (px0, py0), (bx0, by0) = coins["haut_gauche"]["pixel"], coins["haut_gauche"]["brut"]
        (px1, py1), (bx1, by1) = coins["bas_droite"]["pixel"], coins["bas_droite"]["brut"]
        return (px0 + (x - bx0) * (px1 - px0) / ((bx1 - bx0) or 1),
                py0 + (y - by0) * (py1 - py0) / ((by1 - by0) or 1))
    ax, ay = absinfo
    return ((x - ax.min) * LARGEUR / ((ax.max - ax.min) or 1), (y - ay.min) * HAUTEUR / ((ay.max - ay.min) or 1))


def essai_toucher(fb, dev, coins, duree_s):
    from evdev import ecodes
    from PIL import Image, ImageDraw
    absinfo = (dev.absinfo(ecodes.ABS_X), dev.absinfo(ecodes.ABS_Y))
    image = Image.new("RGB", (LARGEUR, HAUTEUR), "black")
    gros_texte(image, "TOUCHE PARTOUT", HAUTEUR // 2 - 48)
    gros_texte(image, f"{duree_s} secondes", HAUTEUR // 2 + 8, zoom=3)
    d = ImageDraw.Draw(image)
    fb.copier(fb.convertir(image))
    print(f"  touchez l'écran où vous voulez pendant {duree_s} s")
    lecture, affiche = [], []
    for x, y, t_evt, t_lu in appuis(dev, time.time() + duree_s):
        px, py = vers_pixel(x, y, coins, absinfo)
        d.ellipse((px - 8, py - 8, px + 8, py + 8), outline="lime", width=3)
        fb.copier(fb.convertir(image))
        t_aff = time.time()
        lecture.append((t_lu - t_evt) * 1000)
        affiche.append((t_aff - t_evt) * 1000)
        print(f"    appui brut {x}, {y} -> pixel {px:.0f}, {py:.0f} ; évènement -> affiché {affiche[-1]:.0f} ms")
    if not affiche:
        return {"appuis": 0}
    return {"appuis": len(affiche), "absinfo_x": [absinfo[0].min, absinfo[0].max],
            "absinfo_y": [absinfo[1].min, absinfo[1].max],
            "evenement_vers_lecture_ms_max": round(max(lecture), 1),
            "evenement_vers_affiche_ms_moyenne": round(sum(affiche) / len(affiche), 1),
            "evenement_vers_affiche_ms_max": round(max(affiche), 1)}


def verdict(images_par_s, toucher_ms):
    """Décision 34, chiffres de la spec. Un toucher à 200 ms ou plus n'y a pas de règle : signalé."""
    if images_par_s < 2:
        return "repli pygame (§9) : sous 2 images/s"
    if toucher_ms is not None and toucher_ms >= 200:
        return f"toucher à {toucher_ms:.0f} ms (critère : sous 200 ms) : hors règle de la spec, à trancher"
    reserve = "" if toucher_ms is not None else ", toucher NON mesuré"
    if images_par_s >= 5:
        return f"rendu_ms: 200 (5 images/s ou plus{reserve})"
    rendu = min(500, math.ceil(1000 / images_par_s / 10) * 10)
    return f"rendu_ms: {rendu} (entre 2 et 5 images/s{reserve})"


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    defaut_fb = "/hote/dev/fb0" if pathlib.Path("/hote/dev/fb0").exists() else "/dev/fb0"
    p.add_argument("--fb", default=defaut_fb, help=f"framebuffer du HDMI (défaut {defaut_fb})")
    p.add_argument("--toucher", default="", help="périphérique evdev (défaut : le premier à ABS_X/ABS_Y)")
    p.add_argument("--images", type=int, default=50, help="rendus chronométrés (défaut 50)")
    p.add_argument("--sans-coins", action="store_true", help="sauter les quatre coins")
    p.add_argument("--coin-s", type=int, default=15, help="attente par coin, en s (défaut 15)")
    p.add_argument("--duree", type=int, default=30, help="toucher libre, en s (0 = sauter ; défaut 30)")
    p.add_argument("--json", default="/home/ros2_ws/log/essai-ecran.json", help="fichier des mesures")
    a = p.parse_args()

    racine = _sources()
    from telecommande_core import ecran
    from vues import REFERENCES, vues

    fb = Framebuffer(a.fb)
    mesures = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "sources": str(racine),
               "framebuffer": {"chemin": a.fb, "nom": fb.nom, "taille": [fb.largeur, fb.hauteur],
                               "bpp": fb.bpp, "pas": fb.pas}}
    print(f"framebuffer {a.fb} : {fb.nom}, {fb.largeur} x {fb.hauteur}, {fb.bpp} bits")
    if fb.largeur * HAUTEUR != fb.hauteur * LARGEUR:      # 3:2 attendu (720 × 480 agrandi)
        mesures["arret"] = f"taille {fb.largeur} x {fb.hauteur}, rapport 3:2 attendu"
        print("ARRÊT :", mesures["arret"], "(video=HDMI-A-1:720x480@60 absent de cmdline.txt, ou ignoré)")
    else:
        print("1. images de référence puis rendus chronométrés")
        mesures["images"] = essai_images(fb, ecran, vues(), REFERENCES, a.images)
        toucher = None
        try:
            dev = trouver_toucher(a.toucher)
            mesures["toucher_peripherique"] = {"chemin": dev.path, "nom": dev.name}
            print(f"toucher : {dev.path} ({dev.name})")
            coins = {} if a.sans_coins else (print("2. les quatre coins") or essai_coins(fb, dev, a.coin_s))
            mesures["coins"] = coins
            if a.duree > 0:
                print("3. toucher libre")
                mesures["toucher"] = essai_toucher(fb, dev, coins, a.duree)
                toucher = mesures["toucher"].get("evenement_vers_affiche_ms_max")
        except SystemExit as e:
            mesures["toucher_erreur"] = str(e)
            print("toucher :", e)
        mesures["verdict"] = verdict(mesures["images"]["images_par_s"], toucher)
    pathlib.Path(a.json).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.json).write_text(json.dumps(mesures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(mesures, ensure_ascii=False, indent=2))
    print("mesures écrites dans", a.json)


if __name__ == "__main__":
    main()
