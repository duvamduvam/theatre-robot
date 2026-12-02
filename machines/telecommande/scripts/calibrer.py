#!/usr/bin/env python3
"""Calibrage de la télécommande (spec L4 décision 51) : MESURE, affiche les lignes YAML à recopier dans
machines/telecommande/telecommande.yaml (commit, puis déploiement), n'écrit rien d'autre que le
framebuffer et un JSON de mesures (/home/ros2_ws/log/, soit ~/ros2_ws/log/ sur le Pi). Sous-commandes :
`toucher` (L4d-1c c-1) ; `faders` (c-2) et `gant` (c-4) viendront avec leurs pilotes.

Lancé NŒUD ARRÊTÉ (deux lecteurs du toucher, deux écrivains du framebuffer), dans un conteneur
éphémère de la même image et des mêmes montages : commande exacte dans docs/operations.md
(§ « Calibrer le toucher »). Il appelle les PILOTES (`ecran_fb`, `toucher_evdev`) avec les chemins de
telecommande.yaml : ce qui est mesuré est ce qui tournera.

`toucher` (décision 53), consignes en GROS (l'écran fait 3,5 pouces) :
1. neuf croix (colonnes 20, 240, 460 ; lignes 20, 160, 300), trois appuis par croix, médiane des bruts ;
2. les quatre coins donnent `toucher.coins` ; les cinq autres croix contrôlent la conversion :
   ECART_MAX_PX au plus, sinon arrêt et rapport (code 1, rien à recopier) ;
3. cinquante appuis francs, comptés à l'écran : 50 contacts attendus, ni 49 ni 51. Le compte passe par
   `lire_bruts`, donc par l'anti-rebond du pilote (le repli de la décision 53, appliqué après E1 le
   02/12 : un appui à moins de 60 ms d'un relâchement est ignoré) ; un autre compte malgré lui est
   hors règle de la spec : rapporté, à trancher.
"""
import argparse
import json
import math
import pathlib
import sys
import time

ICI = pathlib.Path(__file__).resolve()
COLONNES, LIGNES = (20, 240, 460), (20, 160, 300)
APPUIS_PAR_CROIX = 3
ECART_MAX_PX = 10
APPUIS_COMPTES = 50
CROIX_S = 30            # attente des trois appuis d'une croix
SILENCE_FIN_S = 10      # le compte s'arrête après 10 s sans contact (au moins un reçu)
COMPTE_MAX_S = 180


def _sources():
    """Les paquets : le dépôt (machines/telecommande/scripts -> packages/) ou le conteneur (src/)."""
    depot = ICI.parents[3] / "packages"
    racine = depot if (depot / "telecommande_core").is_dir() else pathlib.Path("/home/ros2_ws/src")
    for paquet in ("telecommande_core", "theatre_contrats", "theatre_gabarit"):
        sys.path.insert(0, str(racine / paquet))
    return racine


def image(textes, croix=None):
    """Fond noir, `textes` = [(texte, taille en px, y du centre)] centrés en blanc, une croix rouge."""
    from PIL import Image, ImageDraw, ImageFont
    from telecommande_core import ecran
    img = Image.new("RGB", (ecran.LARGEUR, ecran.HAUTEUR), "black")
    d = ImageDraw.Draw(img)
    for texte, taille, y in textes:
        police = ImageFont.truetype(str(ecran.POLICES / "UbuntuSans.ttf"), taille)
        d.text((ecran.LARGEUR // 2, y), texte, fill="white", font=police, anchor="mm")
    if croix:
        cx, cy = croix
        d.line((cx - 18, cy, cx + 18, cy), fill="red", width=4)
        d.line((cx, cy - 18, cx, cy + 18), fill="red", width=4)
    return img


def attendre(toucher, n, fin):
    """Jusqu'à `n` contacts bruts avant `fin` (time.monotonic)."""
    bruts = []
    while len(bruts) < n and time.monotonic() < fin:
        bruts += toucher.lire_bruts()
        time.sleep(0.01)
    return bruts[:n]


def vider(toucher, pause_s=0.5):
    """Le doigt se lève : ce qui arrive pendant `pause_s` est jeté (pas de contact compté à la croix suivante)."""
    fin = time.monotonic() + pause_s
    while time.monotonic() < fin:
        toucher.lire_bruts()
        time.sleep(0.01)


def neuf_croix(fb, toucher):
    """{(colonne, ligne): {"appuis": [[x, y]…], "mediane": [x, y]}} ; None si une croix reste sans ses appuis."""
    mesures = {}
    for ligne in LIGNES:
        for colonne in COLONNES:
            bruts = []
            fin = time.monotonic() + CROIX_S
            while len(bruts) < APPUIS_PAR_CROIX and time.monotonic() < fin:
                reste = APPUIS_PAR_CROIX - len(bruts)
                texte_y = 230 if ligne < 160 else 90 if ligne > 160 else 60
                fb.montrer(image([("TOUCHE LA CROIX", 40, texte_y), (f"encore {reste}", 34, texte_y + 50)],
                                 (colonne, ligne)))
                bruts += attendre(toucher, 1, fin)
            print(f"  croix ({colonne}, {ligne}) : {bruts}")
            if len(bruts) < APPUIS_PAR_CROIX:
                return None
            mesures[(colonne, ligne)] = {"appuis": [list(b) for b in bruts],
                                         "mediane": [sorted(b[0] for b in bruts)[1], sorted(b[1] for b in bruts)[1]]}
            vider(toucher)
    return mesures


def controler(mesures, coins):
    """Les cinq croix hors coins converties par le pilote : (écart en px, détail par croix)."""
    from telecommande_core.pilotes.toucher_evdev import CROIX, brut_vers_pixel
    detail = {}
    for (colonne, ligne), m in mesures.items():
        if (colonne, ligne) in CROIX.values():
            continue
        x, y = brut_vers_pixel(*m["mediane"], coins)
        detail[f"{colonne},{ligne}"] = {"pixel": [x, y], "ecart_px": round(math.hypot(x - colonne, y - ligne), 1)}
    return max(d["ecart_px"] for d in detail.values()), detail


def compter(fb, toucher):
    """Les appuis francs, comptés en GROS ; fin après SILENCE_FIN_S sans contact."""
    n, dernier, debut = 0, None, time.monotonic()
    fb.montrer(image([(f"TOUCHE {APPUIS_COMPTES} FOIS", 40, 50), ("0", 150, 190)]))
    while time.monotonic() - debut < COMPTE_MAX_S:
        if dernier is not None and time.monotonic() - dernier > SILENCE_FIN_S:
            break
        nouveaux = len(toucher.lire_bruts())
        if nouveaux:
            n, dernier = n + nouveaux, time.monotonic()
            fb.montrer(image([(f"TOUCHE {APPUIS_COMPTES} FOIS", 40, 50), (str(n), 150, 190)]))
        time.sleep(0.01)
    return n


def calibrer_toucher(config, mesures):
    """Rend le code de sortie : 0 conforme, 1 à refaire (écart ou compte), 2 matériel absent."""
    from telecommande_core import reglages
    from telecommande_core.pilotes.ecran_fb import EcranFb
    from telecommande_core.pilotes.toucher_evdev import CROIX, ToucherEvdev
    fb, toucher = EcranFb(), ToucherEvdev()
    fb.preparer(config)
    toucher.preparer(config)
    mesures["sante"] = {"ecran": fb.sante(), "toucher": toucher.sante()}
    if mesures["sante"] != {"ecran": "ok", "toucher": "ok"}:
        print("ARRÊT : écran ou toucher pas `ok` :", mesures["sante"], "— le nœud est-il arrêté ?")
        return 2
    print("1. neuf croix, trois appuis chacune")
    croix = neuf_croix(fb, toucher)
    if croix is None:
        mesures["arret"] = f"une croix sans ses {APPUIS_PAR_CROIX} appuis en {CROIX_S} s"
        fb.montrer(image([("ARRÊT", 70, 120), ("une croix sans appui", 34, 200)]))
        print("ARRÊT :", mesures["arret"])
        return 1
    mesures["croix"] = {f"{c},{l}": m for (c, l), m in croix.items()}
    coins = {nom: croix[pixel]["mediane"] for nom, pixel in CROIX.items()}
    try:
        coins = reglages.valider({"toucher": {"peripherique": config["toucher"]["peripherique"],
                                              "coins": coins}})["toucher"]["coins"]
    except reglages.ReglagesError as refus:
        mesures["arret"] = str(refus)
        fb.montrer(image([("ARRÊT", 70, 120), ("coins refusés", 34, 200)]))
        print("ARRÊT :", refus)
        return 1
    mesures["coins"] = {nom: list(v) for nom, v in coins.items()}
    ecart, mesures["controle"] = controler(croix, coins)
    print(f"2. contrôle des cinq croix hors coins : écart {ecart} px au plus (critère : {ECART_MAX_PX})")
    if ecart > ECART_MAX_PX:
        mesures["arret"] = f"écart {ecart} px > {ECART_MAX_PX}"
        fb.montrer(image([("ARRÊT", 70, 120), (f"écart {ecart:.0f} px", 40, 200)]))
        print("ARRÊT :", mesures["arret"], json.dumps(mesures["controle"], ensure_ascii=False))
        return 1
    print(f"3. {APPUIS_COMPTES} appuis francs, comptés à l'écran")
    vider(toucher)
    n = compter(fb, toucher)
    mesures["appuis_comptes"] = n
    conforme = n == APPUIS_COMPTES
    fb.montrer(image([("CALIBRÉ" if conforme else "À REFAIRE", 60, 100),
                      (f"{n} sur {APPUIS_COMPTES}", 50, 200)]))
    print(f"   {n} contacts pour {APPUIS_COMPTES} appuis :", "conforme" if conforme else
          "hors règle malgré l'anti-rebond de 60 ms (décision 53) : à rapporter, à trancher")
    print("\nÀ recopier dans machines/telecommande/telecommande.yaml (toucher.coins), puis déployer :\n")
    print("  coins:")
    for nom, (x, y) in coins.items():
        print(f"    {nom}: [{x}, {y}]")
    return 0 if conforme else 1


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("quoi", choices=["toucher"], help="ce qui se calibre (faders : c-2, gant : c-4)")
    p.add_argument("--reglages", default=str(ICI.parents[1] / "telecommande.yaml"),
                   help="les réglages du nœud : chemins du framebuffer et du toucher")
    p.add_argument("--json", default="/home/ros2_ws/log/calibrage-toucher.json", help="fichier des mesures")
    a = p.parse_args()

    racine = _sources()
    from telecommande_core import reglages
    config = reglages.charger(a.reglages)
    mesures = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "sources": str(racine), "reglages": a.reglages,
               "ecran": config["ecran"]["fb"], "toucher": config["toucher"]["peripherique"]}
    code = calibrer_toucher(config, mesures)
    mesures["code"] = code
    pathlib.Path(a.json).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.json).write_text(json.dumps(mesures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("mesures écrites dans", a.json)
    sys.exit(code)


if __name__ == "__main__":
    main()
