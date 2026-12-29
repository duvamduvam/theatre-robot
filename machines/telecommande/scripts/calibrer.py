#!/usr/bin/env python3
"""Calibrage de la télécommande (spec L4 décision 51) : MESURE, affiche les lignes YAML à recopier dans
machines/telecommande/telecommande.yaml (commit, puis déploiement), n'écrit rien d'autre que le
framebuffer et un JSON de mesures (/home/ros2_ws/log/, soit ~/ros2_ws/log/ sur le Pi). Sous-commandes :
`toucher` (L4d-1c c-1), `faders` (c-2), `gant` (c-4).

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

`faders` (décision 55, T4) : le firmware émet le BRUT, le pilote hôte applique centre et zone morte.
Pour chaque fader, RETOURS fois : le pousser, le ramener au repère tracé SANS REGARDER, toucher l'écran ;
le brut lu à cet instant (par `MancheFaders.lire_bruts`, le pilote du nœud) est noté. `centre` = la
médiane, `zone_morte` = le plus grand écart au centre + MARGE, ZONE_MORTE_MIN au moins ; au-delà de
ZONE_MORTE_MAX, arrêt (code 1) : les faders ne tiennent pas un centre à l'aveugle, à trancher.

`gant` (décision 57) : le firmware émet les douze touches BRUTES, la table touche -> action vit dans
`gant.touches`. L'écran nomme chaque action à tour de rôle (SUIVANT, STOP, STOP IMPRO, C'EST MOI, REGARD
LIBRE) ; la première touche enfoncée ensuite, lue par `Gant.lire_fronts` (le pilote du nœud), lui est
donnée. Cinq numéros distincts, sinon arrêt (code 1, à refaire) : la règle est celle des réglages.
"""
import argparse
import json
import math
import pathlib
import statistics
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
FADERS = ("gauche", "droite")
RETOURS = 10
MARGE = 50
RETOUR_S = 60           # attente d'un retour au centre (pousser, ramener, toucher)
OUVERTURE_S = 3         # le port du manche s'ouvre dans un fil (pilote) : on l'attend au plus 3 s
PORT_MANCHE = "/hote/dev/didier-manche"
PORT_GANT = "/hote/dev/didier-gant"
TOUCHE_S = 60           # attente d'une touche du gant
LIBELLES = {"suivant": "SUIVANT", "stop": "STOP", "stop_impro": "STOP IMPRO", "c_est_moi": "C'EST MOI",
            "regard_libre": "REGARD LIBRE"}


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


def resultat_faders(retours):
    """{fader: [bruts au repère]} -> ({"centre": [g, d], "zone_morte": z}, None) ou (None, raison d'arrêt).
    Pure : testée sans Pico (test_calibrer.py)."""
    from telecommande_core import reglages
    centres = [round(statistics.median(retours[f])) for f in FADERS]
    ecart = max(abs(v - c) for f, c in zip(FADERS, centres) for v in retours[f])
    zone = max(reglages.ZONE_MORTE_MIN, ecart + MARGE)
    if zone > reglages.ZONE_MORTE_MAX:
        return None, (f"zone morte {zone} > {reglages.ZONE_MORTE_MAX} (écart {ecart}) : les faders ne "
                      f"tiennent pas un centre à l'aveugle, à trancher")
    if any(abs(c) > reglages.CENTRE_MAX for c in centres):
        return None, f"centre {centres} hors de ±{reglages.CENTRE_MAX} : repère tracé loin du milieu, à trancher"
    return {"centre": centres, "zone_morte": zone}, None


def attendre_retour(toucher, manche, fin):
    """Le dernier brut (gauche, droite) lu quand l'écran est touché ; None si rien avant `fin`."""
    dernier = None
    while time.monotonic() < fin:
        bruts = manche.lire_bruts()
        if bruts:
            dernier = bruts[-1]
        if toucher.lire_bruts():
            return dernier
        time.sleep(0.005)
    return None


def calibrer_faders(config, mesures, port):
    """Rend le code de sortie : 0 conforme, 1 à refaire (arrêt), 2 matériel absent."""
    from telecommande_core.pilotes.ecran_fb import EcranFb
    from telecommande_core.pilotes.serie import MancheFaders
    from telecommande_core.pilotes.toucher_evdev import ToucherEvdev
    fb, toucher, manche = EcranFb(), ToucherEvdev(), MancheFaders()
    fb.preparer(config)
    toucher.preparer(config)
    manche.lecteur.preparer(port)
    fin = time.monotonic() + OUVERTURE_S
    while manche.sante() != "ok" and time.monotonic() < fin:
        manche.lire_bruts()
        time.sleep(0.05)
    mesures["sante"] = {"ecran": fb.sante(), "toucher": toucher.sante(), "manche": manche.sante()}
    if set(mesures["sante"].values()) != {"ok"}:
        print("ARRÊT : écran, toucher ou manche pas `ok` :", mesures["sante"],
              "— le nœud est-il arrêté ? le firmware des faders posé ?")
        return 2
    retours = {}
    for i, fader in enumerate(FADERS):
        retours[fader] = []
        for n in range(RETOURS):
            fb.montrer(image([(f"FADER {fader.upper()}", 44, 50), ("pousse-le, ramène-le au repère", 28, 120),
                              ("sans regarder, puis touche l'écran", 28, 160), (f"{n}/{RETOURS}", 60, 250)]))
            brut = attendre_retour(toucher, manche, time.monotonic() + RETOUR_S)
            if brut is None:
                mesures["retours"] = retours
                mesures["arret"] = f"fader {fader} : aucun retour (ou aucune trame) en {RETOUR_S} s"
                fb.montrer(image([("ARRÊT", 70, 120), ("pas de retour", 34, 200)]))
                print("ARRÊT :", mesures["arret"])
                return 1
            retours[fader].append(brut[i])
            print(f"  {fader} {n + 1}/{RETOURS} : {brut[i]}")
            vider(toucher)
    mesures["retours"] = retours
    resultat, arret = resultat_faders(retours)
    if arret:
        mesures["arret"] = arret
        fb.montrer(image([("ARRÊT", 70, 120), ("centre pas tenu", 34, 200)]))
        print("ARRÊT :", arret)
        return 1
    mesures.update(resultat)
    fb.montrer(image([("CALIBRÉ", 60, 100), (f"zone morte {resultat['zone_morte']}", 40, 200)]))
    print("\nÀ recopier dans machines/telecommande/telecommande.yaml (manche), puis déployer :\n")
    print(f"  port: {port}")
    print(f"  centre: [{resultat['centre'][0]}, {resultat['centre'][1]}]")
    print(f"  zone_morte: {resultat['zone_morte']}")
    return 0


def resultat_gant(numeros, port):
    """[numéro de touche], dans l'ordre de reglages.ACTIONS_GANT -> ({"port", "touches"}, None) ou (None,
    raison d'arrêt). La règle (cinq numéros distincts de 0 à 11) est celle des réglages, pas une copie."""
    from telecommande_core import reglages
    try:
        gant = reglages.valider({"gant": {"port": port, "touches": dict(zip(reglages.ACTIONS_GANT, numeros))}})
    except reglages.ReglagesError as refus:
        return None, str(refus)
    return {cle: gant["gant"][cle] for cle in ("port", "touches")}, None


def attendre_trame(gant, fin):
    """Vrai dès qu'une trame VALIDE du gant est lue avant `fin` (relecture adverse de c-4) : la santé seule
    vaut `ok` la première seconde après l'ouverture, même sans firmware neuf. Cette première trame pose
    l'état des touches : une touche tenue au lancement ne comptera pas."""
    while time.monotonic() < fin:
        gant.lire_fronts()
        if gant.valide_t is not None:
            return True
        time.sleep(0.05)
    return False


def attendre_touche(gant, fin):
    """Le numéro de la première touche enfoncée avant `fin` ; None si aucune."""
    while time.monotonic() < fin:
        fronts = gant.lire_fronts()
        if fronts:
            return fronts[0]
        time.sleep(0.01)
    return None


def calibrer_gant(config, mesures, port):
    """Rend le code de sortie : 0 conforme, 1 à refaire (arrêt), 2 matériel absent."""
    from telecommande_core import reglages
    from telecommande_core.pilotes.ecran_fb import EcranFb
    from telecommande_core.pilotes.serie import Gant
    fb, gant = EcranFb(), Gant()
    fb.preparer(config)
    gant.lecteur.preparer(port)
    trame = attendre_trame(gant, time.monotonic() + OUVERTURE_S)
    mesures["sante"] = {"ecran": fb.sante(), "gant": gant.sante()}
    if fb.sante() != "ok" or not trame:
        print("ARRÊT : écran pas `ok`, ou aucune trame du gant en", OUVERTURE_S, "s :", mesures["sante"],
              "— le nœud est-il arrêté ? le firmware NEUF du gant posé ? (l'ancien n'émet que `<n>` à l'appui)")
        return 2
    numeros = []
    for action in reglages.ACTIONS_GANT:
        fb.montrer(image([("APPUIE SUR", 40, 80), (LIBELLES[action], 60, 170), (f"{len(numeros) + 1}/5", 40, 260)]))
        numero = attendre_touche(gant, time.monotonic() + TOUCHE_S)
        if numero is None:
            mesures["touches"] = dict(zip(reglages.ACTIONS_GANT, numeros))
            mesures["arret"] = f"{action} : aucune touche en {TOUCHE_S} s (ou aucune trame : firmware posé ?)"
            fb.montrer(image([("ARRÊT", 70, 120), ("pas de touche", 34, 200)]))
            print("ARRÊT :", mesures["arret"])
            return 1
        numeros.append(numero)
        print(f"  {LIBELLES[action]} : touche {numero}")
    mesures["touches"] = dict(zip(reglages.ACTIONS_GANT, numeros))
    resultat, arret = resultat_gant(numeros, port)
    if arret:
        mesures["arret"] = arret
        fb.montrer(image([("ARRÊT", 70, 120), ("touches à refaire", 34, 200)]))
        print("ARRÊT :", arret)
        return 1
    fb.montrer(image([("CALIBRÉ", 60, 120), ("cinq touches", 40, 200)]))
    print("\nÀ recopier dans machines/telecommande/telecommande.yaml (gant), puis déployer :\n")
    print(f"  port: {port}")
    print("  touches:")
    for action, numero in resultat["touches"].items():
        print(f"    {action}: {numero}")
    if config["gant"]["memoire"]:
        print(f"\nUne table changée à l'écran prime : effacer {config['gant']['memoire']} s'il existe.")
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("quoi", choices=["toucher", "faders", "gant"], help="ce qui se calibre")
    p.add_argument("--reglages", default=str(ICI.parents[1] / "telecommande.yaml"),
                   help="les réglages du nœud : chemins du framebuffer et du toucher")
    p.add_argument("--json", help="fichier des mesures (défaut : /home/ros2_ws/log/calibrage-<quoi>.json)")
    p.add_argument("--port", help=f"port du manche ou du gant (défaut : manche.port ou gant.port des réglages, "
                                  f"sinon {PORT_MANCHE} ou {PORT_GANT})")
    a = p.parse_args()

    racine = _sources()
    from telecommande_core import reglages
    config = reglages.charger(a.reglages)
    mesures = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "sources": str(racine), "reglages": a.reglages,
               "ecran": config["ecran"]["fb"], "toucher": config["toucher"]["peripherique"]}
    if a.quoi == "faders":
        mesures["manche"] = port = a.port or config["manche"]["port"] or PORT_MANCHE
        code = calibrer_faders(config, mesures, port)
    elif a.quoi == "gant":
        mesures["gant"] = port = a.port or config["gant"]["port"] or PORT_GANT
        code = calibrer_gant(config, mesures, port)
    else:
        code = calibrer_toucher(config, mesures)
    a.json = a.json or f"/home/ros2_ws/log/calibrage-{a.quoi}.json"
    mesures["code"] = code
    pathlib.Path(a.json).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.json).write_text(json.dumps(mesures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("mesures écrites dans", a.json)
    sys.exit(code)


if __name__ == "__main__":
    main()
