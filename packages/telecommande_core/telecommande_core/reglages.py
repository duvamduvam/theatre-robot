"""Réglages de la télécommande (geste G3) : YAML + bornes dures ; refus = ReglagesError lisible
(le nœud sort en code 2). Le fichier de la machine : machines/telecommande/telecommande.yaml ;
les défauts sûrs : config/telecommande.yaml.

    ecran:
      png: chemin du PNG courant de l'écran (le pilote SIM l'écrit ; "" = pas de fichier)
      fb: framebuffer du pilote MATÉRIEL ("" = écran absent)
    toucher:
      peripherique: évènements evdev du toucher ("" = toucher absent)
      coins: les bruts des quatre croix de calibrage (haut_gauche, haut_droite, bas_droite,
             bas_gauche : [x, y], entiers de 0 à 4095), obligatoires avec un périphérique
    rendu_ms: période du rendu de l'écran, 100 à 500 (défaut 200)
    manche:
      modele: boitier (manche x / y) | faders (gauche / droite) — spec L4 décision 22 bis
      lineaire_max: plafond de vitesse linéaire en m/s, ]0 ; 0,29] (défaut 0,25) ; la rotation maximale
                    en est dérivée, 2 × lineaire_max / voie (D46, décision 68 : plus de clé angulaire_max)
      port: port série du manche du pilote MATÉRIEL ("" = manche absent) ; faders seulement (le
            pilote du boîtier vient en L4d-2)
      centre: [gauche, droite], le brut de chaque fader au repère, en millièmes de la demi-course,
              entiers de -300 à 300 — mesuré par `calibrer.py faders` (T4)
      zone_morte: en brut (l'échelle de la trame, -1 000 … +1 000) autour du centre, entier de 100 à
                  400 (décisions 41 et 75 : 100 au moins avec faders) — mesurée par le même script, dans la
                  même unité
    hote:
      demande: le fichier que « Éteindre » écrit pour le pilote MATÉRIEL, dans le dossier de l'hôte
               monté dans le conteneur ("" = pas d'extinction) — spec L4 décisions 40 et 58
    gant:
      port: port série du gant du pilote MATÉRIEL ("" = gant absent) — spec L4 décision 57
      touches: {action: numéro de touche}, numéros distincts de 0 à 11, obligatoires avec un port —
               relevés par `calibrer.py gant` ; `stop` toujours, les autres facultatives (décision 79) :
               suivant, stop_impro, c_est_moi, regard_libre, coupe, haut, bas, bug
      memoire: le fichier où l'écran garde la table qu'il a changée ; il prime sur `touches` ("" = le
               changement ne survit pas au redémarrage) — spec L4 décision 79

Les maxima du robot (`max_linear` 0,5 et `max_angular` 1,0 du pont web, spec L4 décision 17) bornent le
plafond : aucune configuration ne les dépasse. Depuis D46 (décision 68), la rotation est DÉRIVÉE du
plafond linéaire et de la voie (contrat.VOIE_M) ; pour qu'elle reste sous 1,0 rad/s, le plafond linéaire
s'arrête à 1,0 × 0,58 / 2 = 0,29 m/s (la borne rétrécit, elle ne monte pas). rendu_ms s'arrête à 500 : un
rendu en retard de plus d'une seconde désarme le manche (logique.RENDU_BLOQUE_MS), la période doit
laisser de la marge sous ce seuil.

Chemins du matériel (spec L4 décision 50) : vides par défaut, une famille sans chemin est `absent` ;
la sim lit le même fichier et les ignore. Comme les coins avec le toucher, le centre et la zone morte
sont obligatoires avec un port (spec L4 décisions 50 et 54) : un manche lu sans son centre conduirait
sur un repère jamais mesuré ; de même la table des touches du gant (décision 57) : sans elle, son STOP
ne serait sur aucune touche. Les coins sont écartés de 1 000 bruts au moins (les deux
de gauche des deux de droite, ceux du haut de ceux du bas) : en deçà, la conversion en pixels
divise presque par zéro — un overlay aux axes échangés donne justement cela.
"""
import yaml

from telecommande_core.contrat import VOIE_M
from telecommande_core.pilotes.trames import TOUCHES_GANT       # clavier 3 × 4 : 0 à 11, une seule source

RENDU_MS_MIN, RENDU_MS_MAX, RENDU_MS_DEFAUT = 100, 500, 200
MODELES = ("boitier", "faders")
LINEAIRE_MAX, ANGULAIRE_MAX = 0.5, 1.0          # les maxima du robot (pont web, décision 17)
PLAFOND_LINEAIRE_MAX = min(LINEAIRE_MAX, ANGULAIRE_MAX * VOIE_M / 2)     # 0,29 : ω dérivé ≤ 1,0 (D46)
MANCHE_DEFAUT = {"modele": "boitier", "lineaire_max": 0.25}
CLES_MANCHE = (*MANCHE_DEFAUT, "port", "centre", "zone_morte")
CENTRE_MAX, ZONE_MORTE_MIN, ZONE_MORTE_MAX = 300, 100, 400       # spec L4 décisions 50 et 75 (E2 : 357 mesuré)
COINS = ("haut_gauche", "haut_droite", "bas_droite", "bas_gauche")
BRUT_MAX, ECART_COINS_MIN = 4095, 1000
ACTIONS_GANT = ("suivant", "stop", "stop_impro", "c_est_moi", "regard_libre")    # spec L4 décision 57 : celles de calibrer.py
# Décision 79 : tout ce qu'une touche peut faire. Jamais armer, lâcher, GO, éteindre ni changer d'onglet.
ACTIONS_GANT_ADMISES = (*ACTIONS_GANT, "coupe", "haut", "bas", "bug")


class ReglagesError(ValueError):
    """Configuration refusée : le nœud sort en code 2."""


def _plafond(manche, cle, borne):
    valeur = manche.get(cle, MANCHE_DEFAUT[cle])
    if type(valeur) not in (int, float) or not 0 < valeur <= borne:
        raise ReglagesError(f"réglages : manche.{cle} dans ]0 ; {borne}], reçu {valeur!r}")
    return float(valeur)


def _section(brut, nom, cles):
    section = brut.get(nom, {})
    if not isinstance(section, dict) or set(section) - set(cles):
        raise ReglagesError(f"réglages : {nom} n'admet que {', '.join(cles)}, reçu {section!r}")
    return section


def _chemin(section, nom, cle):
    valeur = section.get(cle, "")
    if not isinstance(valeur, str):
        raise ReglagesError(f"réglages : {nom}.{cle} est un texte, reçu {valeur!r}")
    return valeur


def _coins(coins):
    """{nom: (x, y)} : quatre coins nommés, entiers de 0 à 4095, écartés de ECART_COINS_MIN."""
    if not isinstance(coins, dict) or set(coins) != set(COINS) or not all(
            isinstance(c, list) and len(c) == 2 and all(type(v) is int and 0 <= v <= BRUT_MAX for v in c)
            for c in coins.values()):
        raise ReglagesError(f"réglages : toucher.coins = {', '.join(COINS)} : [x, y] entiers de 0 à "
                            f"{BRUT_MAX}, reçu {coins!r}")
    hg, hd, bd, bg = (coins[nom] for nom in COINS)
    if min(abs(hd[0] - hg[0]), abs(bd[0] - bg[0]), abs(bg[1] - hg[1]), abs(bd[1] - hd[1])) < ECART_COINS_MIN:
        raise ReglagesError(f"réglages : toucher.coins écartés de {ECART_COINS_MIN} bruts au moins "
                            f"(gauche / droite, haut / bas), reçu {coins!r}")
    # Le tour des quatre coins tourne toujours du même côté : croisé ou aplati, la conversion n'a pas
    # d'inverse et tous les contacts tomberaient au milieu de l'écran, STOP compris.
    tour = (hg, hd, bd, bg)
    virages = [(b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
               for a, b, c in zip(tour, tour[1:] + tour[:1], tour[2:] + tour[:2])]
    if not (all(v > 0 for v in virages) or all(v < 0 for v in virages)):
        raise ReglagesError(f"réglages : toucher.coins croisés ou alignés, reçu {coins!r}")
    return {nom: tuple(coins[nom]) for nom in COINS}


def _faders(manche, modele):
    """{"port", "centre", "zone_morte"} du pilote série ; sans port, centre et zone morte sont None."""
    port = _chemin(manche, "manche", "port")
    if not port:
        return {"port": "", "centre": None, "zone_morte": None}
    if modele != "faders":
        raise ReglagesError("réglages : manche.port avec le modèle faders seulement (boîtier : L4d-2)")
    centre, zone = manche.get("centre"), manche.get("zone_morte")
    if not (isinstance(centre, list) and len(centre) == 2
            and all(type(v) is int and -CENTRE_MAX <= v <= CENTRE_MAX for v in centre)):
        raise ReglagesError(f"réglages : manche.centre = [gauche, droite], entiers de -{CENTRE_MAX} à "
                            f"{CENTRE_MAX}, obligatoire avec un port (calibrer.py faders), reçu {centre!r}")
    if type(zone) is not int or not ZONE_MORTE_MIN <= zone <= ZONE_MORTE_MAX:
        raise ReglagesError(f"réglages : manche.zone_morte entier de {ZONE_MORTE_MIN} à {ZONE_MORTE_MAX}, "
                            f"obligatoire avec un port (calibrer.py faders), reçu {zone!r}")
    return {"port": port, "centre": tuple(centre), "zone_morte": zone}


def table_gant(touches):
    """La table action -> touche, validée : la SEULE règle, pour le YAML et pour `gant.memoire`
    (décision 79). `stop` y est toujours : sans lui, le STOP du gant ne serait sur aucune touche."""
    if not (isinstance(touches, dict) and "stop" in touches and set(touches) <= set(ACTIONS_GANT_ADMISES)
            and all(type(n) is int and 0 <= n < TOUCHES_GANT for n in touches.values())
            and len(set(touches.values())) == len(touches)):
        raise ReglagesError(f"réglages : gant.touches = stop, et au choix {', '.join(ACTIONS_GANT_ADMISES)} : numéros "
                            f"distincts de 0 à {TOUCHES_GANT - 1}, obligatoires avec un port (calibrer.py gant), "
                            f"reçu {touches!r}")
    return dict(touches)


def _gant(gant):
    """{"port", "touches", "memoire"} du pilote série du gant ; sans port, touches vaut None."""
    port = _chemin(gant, "gant", "port")
    return {"port": port, "touches": table_gant(gant.get("touches")) if port else None,
            "memoire": _chemin(gant, "gant", "memoire")}


def valider(brut):
    """Réglages lus -> {"ecran": {"png", "fb"}, "toucher": {"peripherique", "coins"}, "rendu_ms": int,
    "manche": {"modele", "lineaire_max", "port", "centre", "zone_morte"}, "hote": {"demande"},
    "gant": {"port", "touches", "memoire"}}. Clé inconnue, type faux ou borne franchie : ReglagesError."""
    if brut is None:
        brut = {}
    if not isinstance(brut, dict) or set(brut) - {"ecran", "toucher", "rendu_ms", "manche", "hote", "gant"}:
        raise ReglagesError(f"réglages : clés admises ecran, toucher, rendu_ms, manche, hote et gant, reçu {brut!r}")
    ecran = _section(brut, "ecran", ("png", "fb"))
    toucher = _section(brut, "toucher", ("peripherique", "coins"))
    peripherique = _chemin(toucher, "toucher", "peripherique")
    if peripherique and "coins" not in toucher:
        raise ReglagesError("réglages : toucher.coins obligatoires avec un toucher (calibrer.py toucher)")
    rendu = brut.get("rendu_ms", RENDU_MS_DEFAUT)
    if type(rendu) is not int or not RENDU_MS_MIN <= rendu <= RENDU_MS_MAX:
        raise ReglagesError(f"réglages : rendu_ms entre {RENDU_MS_MIN} et {RENDU_MS_MAX}, reçu {rendu!r}")
    manche = _section(brut, "manche", CLES_MANCHE)
    modele = manche.get("modele", MANCHE_DEFAUT["modele"])
    if modele not in MODELES:
        raise ReglagesError(f"réglages : manche.modele parmi {', '.join(MODELES)}, reçu {modele!r}")
    return {"ecran": {"png": _chemin(ecran, "ecran", "png"), "fb": _chemin(ecran, "ecran", "fb")},
            "toucher": {"peripherique": peripherique,
                        "coins": _coins(toucher["coins"]) if "coins" in toucher else None},
            "rendu_ms": rendu,
            "manche": {"modele": modele, "lineaire_max": _plafond(manche, "lineaire_max", PLAFOND_LINEAIRE_MAX),
                       **_faders(manche, modele)},
            "hote": {"demande": _chemin(_section(brut, "hote", ("demande",)), "hote", "demande")},
            "gant": _gant(_section(brut, "gant", ("port", "touches", "memoire")))}


def charger(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            brut = yaml.safe_load(f)
    except (OSError, yaml.YAMLError) as erreur:
        raise ReglagesError(f"réglages illisibles : {chemin} ({erreur})") from None
    return valider(brut)
