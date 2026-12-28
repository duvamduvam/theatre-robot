#!/usr/bin/env python3
"""Longueurs de coupe du cahier de câblage, CALCULÉES sur le modèle (David, 21/11 : pas de
gabarit carton, pas de mesure au ruban des fils).

Méthode (étude intérieur §12, 04/12 : les fils suivent des CHEMINS NOMMÉS)
--------------------------------------------------------------------------
Chaque extrémité du cahier est un point (x, y, z) en mm dans le repère du robot :
  origine = centre du torse, au niveau du HAUT DU CADRE MÉTALLIQUE (la référence de toutes
  les cotes de David) ; x vers l'avant (la porte audio, côté roues motrices), y vers la
  gauche du robot, z vers le haut. La caisse est en dessous (z de −150 à 0).
Chaque chemin de câbles du §12.3 (goulottes des pans, colonnes, ceintures, lisses, passages de
charnière, chemins de la caisse) est une polyligne de CHEMINS ci-dessous. La colonne `chemin`
du cahier donne, de `de` vers `a`, la suite des codes que le fil emprunte. Le fil :
  1. quitte son appareil par un BOUT LIBRE jusqu'au point le plus proche du premier chemin ;
  2. suit chaque chemin, passe au suivant là où les deux sont le plus proches ;
  3. rejoint l'appareil d'arrivée par un second bout libre.
Un bout libre va en angles droits ; parmi les six ordres x/y/z (même longueur), le tracé prend
le premier qui ne traverse ni le volume central du torse ni une plaque hors lumière (contrôle
de agencement_3d.py, mêmes règles : `defauts_segment`). « PLAQUE » et « DIRECT » = aucun chemin
de goulotte : un seul bout libre (fil qui ne quitte pas sa plaque, ou court sur un pan).
Longueur de coupe = trajet × 1,20 + 10 cm (boucle de service, dénudage, erreurs de mon
modèle), arrondie aux 5 cm SUPÉRIEURS. Couper à cette longueur puis raccourcir sur place :
un fil trop long se replie, un fil trop court se jette.

Cotes MESURÉES (étude §7 bis) : largeur entre pans 320 ; étages 320 et 430 ; tablette 560 ;
caisse 400 × 400 × 150 ouverte sur le torse ; épaules 480, cou 720, arceau 780, ampli 200,
mixette 440, armement 510, coup-de-poing 520 ; roues motrices à l'avant.
HYPOTHÈSES : marquées « H » ; celles qui attendent une cote de David sont marquées
« H — à confirmer par David » ; H1 (servos des bras), H2 (pack ↔ moteurs) et H3 (au-dessus du
pack) ont été MESURÉES par David le 20/12 (étude §12.7). Une erreur d'hypothèse de 10 cm reste couverte par la marge sur un fil de plus
de 50 cm.

Usage : python3 longueurs.py           → affiche le tableau
        python3 longueurs.py --ecrire  → (ré)écrit longueur_cm de tous les fils à couper, sauf MESUREES
"""
from __future__ import annotations

import csv
import functools
import itertools
import math
import sys
from pathlib import Path

CAHIER = Path(__file__).with_name("cahier-cablage.csv")
MARGE_RELATIVE = 1.20
MARGE_CM = 10
PAS_CM = 5
# seuls les fils à fabriquer reçoivent une longueur ; les câbles existants (antennes, HP…) restent
A_COUPER = {"a_cabler", "a_commander"}
# longueurs relevées sur un objet réel : jamais écrasées par le calcul
MESUREES = {"L02", "G33", "G34", "G35", "G36"}   # nappe de la pile ; ponts « − » / FG des convertisseurs : 5 cm

# --- Torse et étages (mm) ----------------------------------------------------------------
R2 = math.sqrt(2)
DEMI = 160                       # demi-largeur intérieure du torse (320 mesurés)
PROF_DIAG = 91.9                 # etage.scad : profondeur d'un pan diagonal (octogone régulier)
XB = DEMI - PROF_DIAG            # 68,1 : bout d'un pan diagonal (arête avec le pan latéral)
K_DIAG = DEMI + XB               # pan diagonal arrière : |y| − x = 228,1 ; de porte : |y| + x = 228,1
MILIEU_DIAG = (DEMI + XB) / 2    # 114,05 : milieu d'un pan diagonal
RETRAIT = 12.5                   # axe d'une goulotte de 25 de profondeur vissée sur un pan
RECUL = 30                       # §12.1 point 3 : la plaque recule de 30 le long des pans diagonaux arrière
K_PLAQUE = K_DIAG - RECUL * R2   # bord de plaque coupé : |y| − x ≤ 185,7
X_PLAQUE = (-157, 62)            # plaque : 3 de jeu au pan arrière ; bord avant au bout des pans latéraux
Y_PLAQUE = 159                   # 318 de large (1 de jeu par côté)
# contour d'une plaque d'étage (5 pans, recul de 30 le long des pans diagonaux arrière)
ETAGE_CONTOUR = [(X_PLAQUE[0], -(K_PLAQUE + X_PLAQUE[0])), (Y_PLAQUE - K_PLAQUE, -Y_PLAQUE),
                 (X_PLAQUE[1], -Y_PLAQUE), (X_PLAQUE[1], Y_PLAQUE), (Y_PLAQUE - K_PLAQUE, Y_PLAQUE),
                 (X_PLAQUE[0], K_PLAQUE + X_PLAQUE[0])]
ETAGES = {320: (315, 320), 430: (425, 430)}    # dessus de plaque → (dessous, dessus), PMMA 5 mm

Z_ETAGE_MILIEU = 320 + 20        # dessus des cartes posées sur l'étage 320
Z_ETAGE_HAUT = 430 + 20
Z_PI = 430 - 5 - 4 - 10           # Pi suspendus sous l'étage haut (plaque 5 + support 4 + demi-Pi)
X_CARTES = -32                   # cartes 100 × 100 « au fond » : le plus loin possible sans déborder du
                                 # recul (coin arrière de la carte Audio, |y| = 103 : 103 + 82 ≤ 185,7)
PILE_DEMI = 50                   # demi-côté des cartes 100 × 100 de la pile (centrée en y = 0)
Z_RAIL = 430 + 5                 # serre-câbles posés sur la plaque 430
X_EPINE = -35                    # H2 (20/12) : rangée des convertisseurs et épine 24 V, 5 d'air avec le pack (face avant à −90)
# Posture (MESURÉ par David, 28/12) : bas de la caisse à 180 du sol devant, 80 derrière. Tout le
# corps penche donc en arrière de 14,5°. Le plan reste dans le repère de la CAISSE (haut du cadre à
# plat) : ce sont le sol et les roues qui y sont penchés. Les trois roues sont identiques, Ø 230.
GARDE_AVANT, GARDE_ARRIERE = 180, 80
ROUE_R = 115
PENTE = math.asin((GARDE_AVANT - GARDE_ARRIERE) / 400)


def depuis_le_sol(avance: float, hauteur: float) -> tuple[float, float]:
    """(x, z) du plan d'un point donné à l'horizontale depuis l'arête avant-basse de la caisse
    (`avance`, négatif = derrière) et en hauteur au-dessus du sol, mm."""
    h, c, s = hauteur - GARDE_AVANT, math.cos(PENTE), math.sin(PENTE)
    return 200 + avance * c + h * s, -150 - avance * s + h * c


ESSIEU = depuis_le_sol(-45, ROUE_R)           # roues motrices : SOUS la caisse (photo bout-small) ; avance estimée
ROUE_FOLLE = depuis_le_sol(-595, ROUE_R)      # roue arrière : avance estimée sur photo, comme dans la sim
VOIE = 580                       # entre milieux des roues motrices : WHEEL_SEPARATION de wheels.py (0,58 m)
Z_CAISSE = -100                  # barres et relais de la caisse


def diag(cote: int, s: float, retrait: float = RETRAIT) -> tuple[float, float]:
    """Point d'un pan diagonal ARRIÈRE (cote +1 gauche, −1 droit) : s mm depuis son milieu, vers
    le pan latéral si s > 0 ; `retrait` mm vers l'intérieur du torse."""
    x = -MILIEU_DIAG + s / R2 + retrait / R2
    y = cote * (MILIEU_DIAG + s / R2 - retrait / R2)
    return (x, y)


def _a(xy: tuple[float, float], z: float) -> tuple[float, float, float]:
    return (xy[0], xy[1], z)


# --- Chemins de câbles nommés (étude §12.3) ------------------------------------------------
# points = polyligne suivie par le fil ; pan = volume de 25 × 25 réservé contre un pan ;
# goulotte = à lamelles avec couvercle (les trois colonnes) ; gouttiere = ouverte vers le haut, suit
# les angles des pans d'une seule pièce ; ni l'un ni l'autre = serre-câbles sur embases vissées.
# Tout est imprimé : plans/elec/goulottes (David, 23/12) ;
# boite = ses tronçons droits (axe x, y ou z) entrent dans le contrôle des chevauchements
# (les colonnes et la porte, posées sur des pans à 45°, n'y entrent pas : boîte englobante fausse).
Y_LAT = DEMI - RETRAIT                       # 147,5 : axe d'une goulotte d'un pan latéral
X_AR = -DEMI + RETRAIT                       # −147,5 : axe d'une goulotte du pan arrière
K_PORTE = K_DIAG - RETRAIT * R2              # 210,4 : axe des fils d'un pan diagonal de porte
CHARN = (XB + 20 / R2 - RETRAIT / R2, DEMI - 20 / R2 - RETRAIT / R2)   # sur la porte, à 20 de l'arête

COL_P = diag(-1, 27.5)                       # colonne puissance, côté pan droit
COL_C = diag(-1, -35)                        # colonne commande, à 30 de COL-P, côté pan arrière
COL_D = diag(+1, 0)                          # colonne données, pan diagonal arrière gauche


def _ceinture(z: float) -> list:
    return [_a(diag(-1, 60), z), _a(diag(-1, -60), z), _a(diag(+1, -60), z), _a(diag(+1, 60), z)]


def _lisse(cote: int, z: float) -> list:
    # part du pan diagonal (là où passent les colonnes), longe le pan latéral jusqu'au bord avant
    return [_a(diag(cote, -50), z), _a(diag(cote, 60), z), (X_PLAQUE[1], cote * Y_LAT, z)]


# Lumières des plaques : code → (étage, x, y, longueur x, largeur y). Seuls endroits où un fil
# traverse une plaque (hors cheminées du recul) ; chacune est aussi un chemin (verticale).
LUMIERES = {
    "LUM-430": (430, -40, 35, 12, 60),     # nappe GPIO du Pi 4 (L01) et son 5 V (P22), derrière le Pi 4 (H : à caler sur le support)
    "LUM-430D": (430, -32, -104, 26, 8),   # H : nappe L03 « verticale à l'aplomb, à droite » de la pile (§12.4) — passage à valider
}

CHEMINS: dict[str, dict] = {
    "COL-P": {"points": [_a(COL_P, 0), _a(COL_P, 560)], "pan": True, "goulotte": True},
    "COL-C": {"points": [_a(COL_C, 0), _a(COL_C, 560)], "pan": True, "goulotte": True},
    "COL-D": {"points": [_a(COL_D, 15),   # au-dessus de la SD-50 12 V, qui dépasse de 12 avec son râtelier
               _a(COL_D, 560)], "pan": True, "goulotte": True},
    "CEINT-B": {"points": _ceinture(57.5), "pan": True, "gouttiere": True, "boite": True},     # de 45 à 70
    "CEINT-H": {"points": _ceinture(532.5), "pan": True, "gouttiere": True, "boite": True},    # de 520 à 545
    "LIS-D320": {"points": _lisse(-1, 357.5), "pan": True, "gouttiere": True, "boite": True},  # de 345 à 370
    "LIS-G320": {"points": _lisse(+1, 357.5), "pan": True, "gouttiere": True, "boite": True},
    "LIS-D430": {"points": _lisse(-1, 397.5), "pan": True, "gouttiere": True, "boite": True},  # de 385 à 410
    "LIS-G430": {"points": _lisse(+1, 397.5), "pan": True, "gouttiere": True, "boite": True},
    # les deux montées s'arrêtent SOUS leur boîte : les entrées (colonne C3) sont en bas des boîtes
    "MONT-D": {"points": [(-30, -Y_LAT, 0), (-30, -Y_LAT, 75)], "pan": True, "boite": True},
    "MONT-G": {"points": [(20, Y_LAT, 0), (20, Y_LAT, 100)], "pan": True, "boite": True},
    # gaines tressées de charnière, libres entre un serre-câble sur le pan gauche et le premier de la porte : elles plient
    "CHARN-B": {"points": [(50, Y_LAT, 185), (*CHARN, 185)], "souple": True},                    # entre 150 et 220
    "CHARN-H": {"points": [(50, Y_LAT, 397.5), (*CHARN, 397.5)], "souple": True},                # entre 380 et 415
    # porte : serre-câbles vissés sur le bois, SANS goulotte (David, 24/12 : deux câbles en bas, trois
    # en haut, rien entre les deux). Basse vers l'ampli (pan diagonal droit), haute vers la mixette.
    "PORTE-B": {"points": [(*CHARN, 185), (*CHARN, 150), (DEMI - RETRAIT, K_PORTE - DEMI + RETRAIT, 150),
                           (DEMI - RETRAIT, -(K_PORTE - DEMI + RETRAIT), 150), (130, -(K_PORTE - 130), 150)],
                "pan": True},
    "PORTE-H": {"points": [(*CHARN, 397.5), (*CHARN, 440), (DEMI - RETRAIT, K_PORTE - DEMI + RETRAIT, 440),
                           (DEMI - RETRAIT, 55, 440)], "pan": True},
    # bord droit de la pile, DESSUS de la plaque 430 (serre-câbles, 5 au-dessus de la plaque) : les
    # fils de la pile vers la colonne COL-P longent la pile au pourtour de 5 mm (celui de `depart`),
    # dans la bande de 20 mm laissée entre la pile et le servo du bras droit (H1 mesuré 20/12),
    # puis derrière la pile jusqu'au pied de COL-P. Posés sur la plaque, ils sont dans la bande des
    # NAPPES : le puits central reste vide, comme avant le centrage de la pile.
    "PILE-D": {"points": [(X_CARTES + 50 + 5, -(PILE_DEMI + 5), Z_RAIL), (COL_P[0], -(PILE_DEMI + 5), Z_RAIL),
                          (*COL_P, Z_RAIL)]},
    # bord avant de la plaque 430, dessous (serre-câbles) : les prises des Pi y arrivent
    "BORD-430": {"points": [(58, -Y_LAT, 420), (58, Y_LAT, 420)]},
    # dessous de la plaque 320, bord droit (serre-câbles, 22/12) : de COL-P aux prises du routeur
    "SOUS-320": {"points": [_a(COL_P, 300), (-60, -138, 300), (48, -138, 300)]},
    "DOS": {"points": [(-185, 45, 345), (-145, 45, 345)], "traversee": True},   # œillets du pan arrière
    "TETE-D": {"points": [_a(COL_P, 560), _a(COL_P, 600), (-20, -40, 640), (-20, -40, 700)]},
    "TETE-G": {"points": [_a(COL_D, 560), _a(COL_D, 600), (-20, 40, 640), (-20, 40, 700)]},
    # caisse
    # (24/12, David : « les fils ne restent pas comme ça au milieu ») : chaque chemin de la caisse est
    # POSÉ sur le fond, une paroi ou un support ; agencement_3d.fils_en_l_air() le contrôle.
    # couloir 24 V : au fond, tout droit du pack aux SmartDrive, entre les deux boîtes
    "CAI-24": {"points": [(-102, -88, -4), (-102, -88, -122), (-80, -88, -143), (78, -88, -143)]},   # descend contre le pack et sa butée
    # des convertisseurs et de la boîte caisse à la montée MONT-D, SANS enjamber le couloir : bord avant
    # haut du pack, puis dessus de la boîte moteurs
    "CAI-D": {"points": [(-85, -66, -4), (-102, -72, -4), (-102, -140, -4), (-80, -146, -44), (-30, -150, -44), (-30, -150, 0)]},
    # 24 V des SmartDrive : suite du couloir, puis monte contre leur flanc droit
    "CAI-SD": {"points": [(78, -88, -143), (120, -74, -143), (120, -74, -28)]},
    # sur le pied de la boîte caisse, puis peigne du râtelier côté pack, au-dessus des SD-50 (dépassent de 12)
    "CAI-CONV": {"points": [(X_EPINE - 41.5, -62, -4), (X_EPINE - 41.5, -10, -4), (X_EPINE - 41.5, -10, 15), (X_EPINE - 41.5, 138, 15)]},
    # pied des pans, rive droite sous le rebord, puis fond de l'allée derrière les moteurs
    "CAI-MOT": {"points": [(-128, -92, 6), (-64, -156, 6), (-64, -156, -14), (-52, -188, -14), (80, -188, -14), (80, -188, -147), (80, 138, -147)]},
    # monte contre la SD-150, puis fait le tour de la tablette de l'Odométrie
    "CAI-ODO": {"points": [(80, 138, -147), (40, 138, -147), (40, 138, -20), (40, 77, -20), (112, 77, -20)]},
    # commande des SmartDrive : sous le rebord avant, au-dessus du moteur droit, loin du 24 V
    "CAI-AV": {"points": [(80, -188, -12), (188, -188, -12), (188, 20, -12)]},
    "CAI-G": {"points": [(-110, 185, -15), (160, 185, -15)], "pan": True, "gouttiere": True, "boite": True},  # sous le rebord gauche
    "CAI-AR": {"points": [(-185, 165, -60), (-185, 165, -22), (-100, 150, -22), (-88, 134, -5), (-76.5, 134, 12)]},   # charge 24 V : coin arrière gauche, puis dessus de la SD-150
}
for _code, (_z, _x, _y, _dx, _dy) in LUMIERES.items():
    CHEMINS[_code] = {"points": [(_x, _y, _z + 10), (_x, _y, _z - 5 - 10)]}
# la nappe L03 ne fait pas que traverser l'étage 430 : elle descend à la verticale jusqu'à la carte
# Moteurs, collée au bord droit de la pile. Seul chemin PERMIS dans le volume central (déclaré ici,
# visible au dessin) : le contrôle l'accepte parce qu'il est nommé, pas parce qu'il est court.
CHEMINS["LUM-430D"] = {"points": [(-32, -104, 440), (-32, -104, Z_ETAGE_MILIEU + 10)], "permis": True}
# codes du cahier qui ne sont pas des goulottes : le fil reste sur sa plaque ou court sur un pan
SANS_CHEMIN = {"PLAQUE", "DIRECT", "—", ""}
ALIAS = {"TÊTE-D": "TETE-D", "TÊTE-G": "TETE-G"}

# --- Volume central (étude §12.1 point 2 : le centre reste vide, c'est le puits de la main) ---
# Prisme du milieu du torse, au-dessus du cadre et sous la tablette, hors pans et porte. Seules
# exceptions : les NAPPES, épaisseurs collées à une plaque (un fil posé sur sa plaque ou tenu
# dessous suit la plaque), et l'abord immédiat (20 mm) de l'appareil au bout du fil.
VOLUME_CENTRAL = {"x": (-100, 118), "y_abs": 105, "z": (20, 555), "porte": 195}   # porte : |y| + x ≤ 195
NAPPES = [(285, 350), (395, 460)]
ABORD = 20
# Ouverture de la porte (§12.3, « rien dans l'ouverture de la porte ») : entre le bord avant des
# plaques et ce qui est vissé sur la porte (25 réservés aux serre-câbles), aux hauteurs balayées par une plaque
# qui sort.
OUVERTURE_PORTE = {"x": (X_PLAQUE[1], DEMI - 25), "porte": K_DIAG - 25 * R2, "z": [(230, 370), (420, 440)]}

# --- Appareils posés À PLAT sur un pan diagonal de la porte (boîtes ORIENTÉES) --------------
# L'ampli Focal n'est pas aligné sur les axes : il est debout contre le pan de porte droit
# (pan(−45) de agencement_3d.py, plan |y| + x = K_DIAG), dos plaqué sur la face intérieure du pan.
# Repère du pan : u = distance au centre selon la normale (vers l'extérieur, direction −45°),
# v = position le long du pan (vers l'avant du robot si > 0). TAILLES garde la boîte ENGLOBANTE
# alignée (abord des fils) ; l'empreinte exacte sert au dessin et aux chevauchements.
ANGLE_PAN_DROIT = -45
U_FACE_PAN = K_DIAG / R2             # 161,3 : face intérieure du pan de porte, dans le modèle du cahier
# dim = (épaisseur vers l'intérieur, largeur le long du pan, hauteur)
ORIENTEES = {
    # fiche docs/hardware/datasheets/focal-impulse-4320-fiche.pdf : 175 × 66,5 × 47 mm. Pas de
    # goulotte derrière : les serre-câbles de la porte (PORTE-B) s'arrêtent à v = 35, l'ampli est contre le bois.
    # v = −10 (décidé à l'implantation) : centré (v = 0), son coin avant-intérieur entrerait de
    # 8 mm dans la boîte du gros HP central ; décalé de 10 vers l'arrière il le frôle sans le toucher
    "ampli": {"dim": (47.0, 66.5, 175.0), "v": -10.0, "z": 200.0},
}


def _repere_pan(u: float, v: float) -> tuple[float, float]:
    """(u, v) du pan droit de porte → (x, y) du torse (rotation de −45° autour de z)."""
    c = math.cos(math.radians(ANGLE_PAN_DROIT))
    s = math.sin(math.radians(ANGLE_PAN_DROIT))
    return (u * c - v * s, u * s + v * c)


def empreinte_orientee(nom: str) -> list[tuple[float, float]]:
    """Les 4 coins (x, y) du pied d'une boîte orientée, dans l'ordre du pourtour."""
    ep, larg, _ = ORIENTEES[nom]["dim"]
    uc, v = U_FACE_PAN - ep / 2, ORIENTEES[nom]["v"]
    return [_repere_pan(uc + su * ep / 2, v + sv * larg / 2) for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def centre_oriente(nom: str) -> tuple[float, float, float]:
    ep, _, _ = ORIENTEES[nom]["dim"]
    x, y = _repere_pan(U_FACE_PAN - ep / 2, ORIENTEES[nom]["v"])
    return (round(x, 1), round(y, 1), ORIENTEES[nom]["z"])


def englobante_orientee(nom: str) -> tuple[float, float, float]:
    """Dimensions (x, y, z) de la boîte alignée qui contient la boîte orientée."""
    xs, ys = zip(*empreinte_orientee(nom))
    return (round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1), ORIENTEES[nom]["dim"][2])


def borne_orientee(nom: str, rep: str | None, cote: str) -> tuple:
    """Bornier de l'ampli (H : à confirmer sur l'appareil) = sur le PETIT côté BAS, au milieu de
    la face du dessous ; les bornes s'alignent le long du pan, rangées comme `borne`."""
    ep, larg, haut = ORIENTEES[nom]["dim"]
    c = centre_oriente(nom)
    rang, n = _rangs().get((rep, cote), (0, 1)) if rep else (0, 1)
    pas = min(10.0, max(larg - 10, 0) / max(n - 1, 1))
    dx, dy = _repere_pan(0, (rang - (n - 1) / 2) * pas)
    return (round(c[0] + dx, 1), round(c[1] + dy, 1), c[2] - haut / 2)


# --- Points du modèle (mm) -------------------------------------------------------------
DEMI_CAISSE = 200
LARGEUR_ENTRE_MOTEURS = 200      # H : estimée, à mesurer par David dans la caisse (au moins 170 pour la pile et ses câbles)
PTS: dict[str, tuple[float, float, float]] = {
    # caisse (§12.2) : ce qu'on entretient est DEVANT ou face au puits ; le pack, qu'on ne touche
    # jamais, au FOND. D'arrière en avant : pack et sa butée, rangée des convertisseurs
    # debout, allée libre, moteurs et SmartDrive contre la paroi avant.
    # H2 — mesuré par David le 20/12 : 180 libres entre la butée du pack (−90) et l'arrière des
    # moteurs (90). Pack mesuré SORTI le 28/12 (82 × 320 × 144) : debout contre le fond, de −190 à
    # −108, puis sa cornière de butée jusqu'à −90, ce qui retombe sur la mesure du 20/12. La
    # rangée des convertisseurs avec l'épine 24 V sont à x = −35 : 5 d'air avec le pack (barre de
    # 100 : −85 contre −90), 76 entre les SD-50 (avant à 13,5) et les moteurs.
    # Les trois SD-50 ont reculé de 10 vers la droite (y 14, 62, 110) : à x = −35 leur avant (13,5)
    # aurait touché la montée MONT-G (x ≥ 7,5, y ≥ 135) ; il reste 6 avec elle, 5 avec le fusible général.
    # 24/12, David : « les moteurs sont trop larges » : réducteur, pignon et chaîne sont DEHORS
    # (photo docs/pictures/wheel-motor.jpg). Dedans il ne reste que le corps, ≈ 100 (H) :
    # LARGEUR_ENTRE_MOTEURS est À MESURER dans la caisse.
    "moteur_g": (140, (DEMI_CAISSE + LARGEUR_ENTRE_MOTEURS / 2) / 2, -85),
    "moteur_d": (140, -(DEMI_CAISSE + LARGEUR_ENTRE_MOTEURS / 2) / 2, -85),
    "reducteur_g": (140, 216.5, -85),
    "reducteur_d": (140, -216.5, -85),
    # vissés DIRECT sur la paroi avant, entre les moteurs, l'un devant l'autre (David, 24/12) :
    # bornier en haut, platine contre la paroi, 10 d'air entre les deux (entretoises métal)
    "smartdrive_d": (176.5, 0, -85),
    "smartdrive_g": (119.5, 0, -85),
    # À PLAT au-dessus du moteur gauche (David, 24/12), pendue sous le coin de tôle avant gauche :
    # prises JST au bord arrière et USB vers le milieu, toutes dans l'ouverture (x + y < 228)
    "odometrie": (95, 127, -13),
    "roue_g": (86, 206, -112),          # capteur inductif : DEHORS, contre la paroi, face à la roue (H)
    "roue_d": (86, -206, -112),
    "lidar": (233, 0, -75),              # DEHORS, fixé sur la face avant de la caisse (paroi à 200)
    "conv_150": (-19, 172, -90),         # 9 d'air avec le moteur gauche (22/12 : il n'en restait que 1) ; SD-150B-12 sur la tranche, tout à gauche, sous le rail audio (à côté du pack)
    "conv_12v": (X_EPINE, 110, -67.5),     # SD-50 debout, bornier en haut, 10 d'air entre elles (§12.2)
    "conv_5v_vision": (X_EPINE, 62, -67.5),
    "conv_5v_ctrl": (X_EPINE, 14, -67.5),
    # chaîne 24 V à droite (22/12) : les deux boîtes imprimées DEBOUT sur le fond, face à face, et une
    # allée de 85 entre elles où la main descend sur les fiches ; à l'avant de l'allée, fusible
    # général puis relais, à gauche du couloir. Le 24 V va du pack au fusible, à la boîte caisse, au relais, à la boîte moteurs.
    "fusible_general": (3, -38, -120),
    "barre_caisse": (-51, -30, -79.4),         # boîte « caisse », 24 V permanent : dos aux convertisseurs
    "relais": (45, -38, -130),          # devant le fusible (24/12) : le couloir 24 V reste droit et vide
    "barre_moteurs": (-40, -145, -101.5),      # boîte « moteurs », après le relais : dos au pan droit
    "pack": (-149, -20, -77.5),          # 20 vers la droite : à y = 0 il toucherait la SD-150 et son berceau
    # chargeur Victron Blue Smart IP65 24/5 : RANGÉ, pas branché à bord (David, 28/12). Le pack monte
    # à −5,5 : plus de place au-dessus. On le sort par la porte pour charger, prise à l'arrière.
    "chargeur": (0, 48, 284.5),
    # embase 24 V à l'arrière de la caisse, DEHORS, dans le coin gauche que le pack laisse libre
    "prise_charge": (-208, 170, -60),
    # bas du torse : les deux boîtes IMPRIMÉES (plans/elec/bornier-distribution, choix de David du
    # 07/11 : embases vertes 2 points à brides, fusibles 5×20, cosses M5), à plat contre un pan,
    # rangées verticales, entrées en bas. Contrôle : pan DROIT, 5 rangées, de 75 à 208.
    # Audio : pan GAUCHE, 2 rangées, de 100 à 233 (rail séparé, §12.6 point 4).
    "boite_distribution": (0, -145, 141.6),
    "dist_audio": (20, 145, 166.6),
    # routeur À PLAT sous la plaque 320, à droite (22/12 : il a laissé le pan arrière au VoiceTone),
    # sous la carte Moteurs et non sous la carte Audio (parasites 4G) ; prises et voyants vers la
    # porte, en retrait de 32 du bord de la plaque pour les fiches RJ45 ; 7 d'air au-dessus (ailettes)
    "routeur": (-20, -62.5, 285.5),
    # étages — pile Puissance-sur-Sécurité au fond de 430, CENTRÉE (H1 mesuré 20/12 : servos à 90
    # vers l'intérieur des deux côtés, il reste 20 de chaque côté de la pile), cartes Moteurs et Audio au fond de 320
    "securite": (X_CARTES, 0, Z_ETAGE_HAUT),            # pile : Sécurité dessous…
    "puissance": (X_CARTES, 0, Z_ETAGE_HAUT + 25),      # …Puissance dessus (nappe L02 de 5 cm)
    "securite_j52": (X_CARTES, -50, Z_ETAGE_HAUT),       # H : nappe vers la carte Moteurs, bord droit de la pile
    # Pi 4 et Pi 5 CÔTE À CÔTE, suspendus sous l'étage haut, prises vers la porte (David 21/11)
    "pi4": (15, 35, Z_PI),
    "pi5": (15, -35, Z_PI),
    "moteurs": (X_CARTES, -51, Z_ETAGE_MILIEU),           # à l'aplomb de la pile (décision 05/11)
    "moteurs_j53": (X_CARTES, -101, Z_ETAGE_MILIEU),      # H : arrivée de la nappe L03, bord droit
    "audio": (X_CARTES, 53, Z_ETAGE_MILIEU),
    # VoiceTone (140 × 90 × 60) DEBOUT au fond (David, 22/12), contre le pan arrière, au-dessus de la
    # ceinture basse (70) : de 75 à 215, molettes vers la porte, prises EN HAUT (octaver.jpg) ;
    # ses fiches montent jusqu'à ≈ 285, il reste 30 sous l'étage 320
    "voicetone": (-126, 0, 145),
    # servos des bras (ASME) à l'intérieur, sous la tablette, contre les pans latéraux (§12.2) :
    # H1 MESURÉ par David le 20/12 : servo + moteur à ≈ 90 vers l'intérieur, de 455 à 550 de haut
    # (depuis le haut de la caisse) ; 100 de long centrés sur l'épaule reste H (non mesuré)
    "servo_bras_g": (0, DEMI - 45, 502.5),
    "servo_bras_d": (0, -DEMI + 45, 502.5),
    "blx4": (-DEMI - 18 - 30, 0, 450),               # DEHORS, sur le dos (David 21/11) ; hauteur H
    # porte audio (intérieur) : mixette en haut au centre, gros HP central, ampli EN BAS, à plat
    # sur le pan diagonal de porte opposé à la charnière (inside-view.jpg, §12.2) : boîte
    # ORIENTÉE à −45° (voir ORIENTEES), ce point en est le centre
    "ampli": centre_oriente("ampli"),
    "mixette": (140, 0, 440),
    "isolateur": (150, 0, 345),           # H : entre le HP central et la mixette
    "hp": (130, 0, 255),                  # gros HP central (≈, diamètre non mesuré)
    # hors torse (cotes de David depuis le haut du cadre)
    "cou": (0, 0, 720),
    "tete_led": (60, 0, 740),
    "yeux": (60, 0, 760),
    "arceau": (0, 0, 780),
    "webcam": (DEMI, 0, 545),             # H : buste, devant la bouche, sous la tablette (H5 : voir L18)
    "camera_csi": (40, 0, 575),           # H : plaque sous la tête
    # boutons : sur les pans DIAGONAUX arrière, sous la ceinture haute (22/12 : à x = −100 sur un pan
    # latéral ils étaient dessinés dans le vide, ce pan s'arrête à −66, et le servo du bras l'occupe)
    "armement": _a(diag(-1, -7.5, 0), 500),          # entre COL-C et COL-P
    "coup_de_poing": _a(diag(+1, 43, 0), 492),   # H : flanc gauche, en arrière du servo du bras (symétrique de l'armement)
    # klaxon : DEHORS, sur le pan diagonal arrière DROIT du robot (David 21/12 : « derrière, en
    # dessous du deuxième niveau, sur le deuxième pan sur la gauche » — SA gauche, face au robot),
    # entre COL-C et COL-P ; sous l'étage 430 (z 360-420). Pan de 18, épaisseur du klaxon 60.
    "klaxon": _a(diag(-1, 0, -(18 + 30)), 390),
    # relais auto 12 V du klaxon (19/12 : la carte Audio ne porte plus son courant, K3 ne commande
    # que la bobine) : DEDANS (David, 22/12), vissé sur le pan droit, au-dessus de la boîte
    # contrôle et contre COL-P ; seuls les deux fils du klaxon (P44, G32) traversent le pan
    "relais_klaxon": (-45, -(DEMI - 15), 255),
    # 4 antennes du routeur (2 4G, 2 Wi-Fi, pas de GPS : David, 27/12) sur la plaque noire, derrière
    # la tête ; place exacte H, lue sur photo
    "antennes": (-90, -95, 640),
    "dos": (-DEMI, 0, 500),               # H : pan arrière, en haut
}

# Dimensions des boîtes (x profondeur vers la porte, y largeur, z hauteur), en mm : servent au
# dessin (agencement_3d.py, agencement_freecad.py), aux chevauchements et à l'abord des fils.
TAILLES = {
    "pack": (82, 320, 144),             # mesuré par David le 28/12, pack sorti ; debout, en travers
    "fusible_general": (30, 60, 60),    # ≈
    "relais": (40, 40, 40),             # ≈ (relais 40 A pas encore choisi)
    "barre_moteurs": (86.2, 30, 89),    # boite-bornier.scad, BOITE="moteurs" : 4 rangées
    # MY1016Z2 (David 21/11) : 133 + arbre 18, Ø ≈ 100 ; ≈ 100 dedans, réducteur ≈ 33 dehors (H)
    "moteur_g": (100, DEMI_CAISSE - LARGEUR_ENTRE_MOTEURS / 2, 110),
    "moteur_d": (100, DEMI_CAISSE - LARGEUR_ENTRE_MOTEURS / 2, 110),
    "reducteur_g": (100, 33, 110),
    "reducteur_d": (100, 33, 110),
    "smartdrive_g": (47, 125, 107),     # SmartDrive40 125 × 107 × 47 avec platine (fiche lue le 08/11), debout contre la paroi avant
    "smartdrive_d": (47, 125, 107),
    "conv_5v_ctrl": (97, 38, 159),      # SD-50B : 159 × 97 × 38 (fiche), DEBOUT : dépasse du cadre de 9 (David 20/11)
    "conv_5v_vision": (97, 38, 159),
    "conv_12v": (97, 38, 159),
    "conv_150": (199, 50, 110),         # SD-150B-12 : 199 × 110 × 50 (fiche), sur la tranche
    "barre_caisse": (66.2, 30, 133.25), # boite-bornier.scad, BOITE="caisse" : 3 rangées
    "boite_distribution": (106.2, 30, 133.25),   # boite-bornier.scad, BOITE="controle" : 5 rangées
    "dist_audio": (46.2, 30, 133.25),            # boite-bornier.scad, BOITE="audio" : 2 rangées
    "routeur": (100, 105, 45),          # mesuré 105 × 45 × 100, à plat
    "prise_charge": (16, 30, 30),       # ≈ XT60 de panneau et son capuchon
    "chargeur": (190, 95, 47),          # Victron Blue Smart IP65 24/5 : 190 × 95 × 47 (fiche), à plat
    "securite": (100, 100, 20),
    "puissance": (100, 100, 20),
    "pi4": (85, 56, 20),
    "pi5": (85, 56, 20),
    "moteurs": (100, 100, 20),
    "audio": (100, 100, 20),
    "odometrie": (92, 84, 16),          # odometry.kicad_pcb : 92 × 84, trous à 84 × 76 ; épaisseur ≈
    "voicetone": (60, 90, 140),         # VoiceTone C1 : 140 × 90 × 60, debout
    "servo_bras_g": (100, 90, 95),      # H1 mesuré 20/12 (90 vers l'intérieur, 455 → 550) ; longueur 100 H
    "servo_bras_d": (100, 90, 95),
    "blx4": (60, 100, 40),              # ≈
    # Focal Impulse 4.320 : 175 × 66,5 × 47 (fiche), debout, dos au pan de porte à −45° : ICI la
    # boîte englobante alignée (abord des fils) ; la boîte exacte est dans ORIENTEES
    "ampli": englobante_orientee("ampli"),
    "mixette": (40, 100, 140),          # David 21/11 : 100 × 140, debout sur le pan ; épaisseur ≈
    "isolateur": (20, 50, 25),
    "hp": (60, 130, 130),               # ≈ gros HP central (non mesuré)
    "lidar": (60, 60, 45),              # ≈
    "armement": (20, 20, 25),
    "coup_de_poing": (28, 28, 40),     # Ø 40 vu de face, sur un pan à 45°
    "klaxon": (60, 60, 60),             # ≈ (60 d'épaisseur hors du pan)
    "relais_klaxon": (30, 30, 30),      # ≈ relais auto ISO 30 A (modèle pas encore choisi)
    "dos": (10, 60, 30),
    "antennes": (20, 60, 100),          # ≈ encombrement du groupe, lu sur photo
}


# --- Supports imprimés (22/12) ---------------------------------------------------------------
# nom → (appareils tenus, [(centre, taille), …]). Dessinés, et contrôlés contre tout ce qu'ils ne
# tiennent pas. PETG. Les SmartDrive n'en ont pas : vissés sur la caisse.
SUPPORTS = {
    # le reste : plans/elec/supports-interieur/supports.scad, dessiné dans CE repère
    "Berceau de la SD-150": ({"conv_150"}, [((-19, 170.35, -147.5), (206, 52.3, 5)), ((-120.5, 170.35, -142.5), (3, 52.3, 15)),
                                            ((82.5, 170.35, -142.5), (3, 52.3, 15)), ((-36, 145.45, -142.5), (172, 2.5, 15)),
                                            *[((x, 140, -147.5), (22, 12, 5)) for x in (-70, 35)]]),
    "Ratelier des SD-50": ({"conv_5v_ctrl", "conv_5v_vision", "conv_12v"},
                           [((-34.25, 62.65, -148.5), (103.5, 140.7, 3)), ((15.75, 62.65, -75), (3.5, 140.7, 150)),
                            ((-85, 62.65, -142.5), (2, 140.7, 15)),
                            *[((-34.25, y, -110), (103.5, e, 80)) for y, e in ((-6.6, 2.2), (38, 5), (86, 5), (131.25, 3.5))]]),
    # cornière alu vissée au fond, EXISTANTE (photo de David, 28/12) : le pack est calé contre elle ; longueur et ailes H
    "Butee du pack (existante)": ({"pack"}, [((-98.5, -20, -148.5), (17, 300, 3)), ((-106.5, -20, -138), (3, 300, 24))]),
    # sous la plaque 320, à gauche, en face du routeur : le chargeur au-dessus, ses deux cordons enroulés dessous
    "Bac du chargeur": ({"chargeur"}, [((-26.5, 48, 223.5), (93, 105, 3)), ((-26.5, 48, 259.5), (93, 99, 3)),
                                       *[((-26.5, y, 268.5), (93, 3, 93)) for y in (-3, 99)],
                                       *[((-26.5, y, 313), (93, 12.5, 4)) for y in (1.75, 94.25)]]),
    # plateau de 3, plots de 4, deux oreilles vissées d'en haut à travers la tôle, hors du torse
    "Tablette de l'Odometrie": ({"odometrie"}, [((102, 127, -26.5), (112, 84, 3)), *[((150, y, -14), (16, 16, 22)) for y in (112, 160)],
                                                *[((x, y, -23), (8, 8, 4)) for x in (53, 137) for y in (89, 165)]]),
    "Pied de la boite caisse": ({"barre_caisse"}, [((-51, -37, -148), (73, 52, 4)), ((-51, -13, -77.3), (73, 4, 145.4)), ((-51, -19.5, -10.4), (73, 17, 4))]),
    "Pied de la boite moteurs": ({"barre_moteurs"}, [((-40, -138, -148), (93, 52, 4)), ((-40, -162, -99.3), (93, 4, 101.4)), ((-40, -155.5, -54.6), (93, 17, 4))]),
    # dosseret vissé au pan arrière, tablette au-dessus de la ceinture basse, sangle
    "Support du VoiceTone": ({"voicetone"}, [((-158, 0, 130.5), (4, 122, 119)), ((-126, 0, 73), (68, 98, 4)), ((-93.75, 0, 76.5), (3.5, 98, 11))]),
    # berceau sous la plaque 320 : le routeur glisse vers la porte
    "Support du routeur": ({"routeur"}, [((-26.5, -117, 287.5), (93, 3, 55)), ((-26.5, -8, 287.5), (93, 3, 55)), ((-26.5, -62.5, 261.5), (93, 112, 3)),
                                         ((-26.5, -112.25, 313), (93, 12.5, 4)), ((-26.5, -12.75, 313), (93, 12.5, 4))]),
    # les rails ne tiennent les plaques que sur leurs 86 mm avant, les cartes pèsent derrière :
    # la plaque se pose à l'arrière sur ce taquet du pan arrière (elle coulisse dessus)
    **{f"Appui arriere {e}": (set(), [((-150, 0, e - 15.5), (20, 100, 21)), ((-158, 0, e - 32.5), (4, 100, 13))]) for e in (320, 430)},
}

PAS_ATTACHES = 50                # un serre-câbles tous les 50 mm au plus


def troncons_pan(code: str) -> list[dict]:
    """Tronçons d'un chemin tenu contre un pan : p, q (axe), n (normale du pan qui le porte).
    La section de 25 × 25 est à plat contre ce pan : à 45° sur les pans diagonaux."""
    sortie, pts = [], CHEMINS[code]["points"]
    for p, q in zip(pts, pts[1:]):
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        a = max((k * math.pi / 4 for k in range(8)), key=lambda a: mx * math.cos(a) + my * math.sin(a))
        sortie.append({"p": p, "q": q, "n": (math.cos(a), math.sin(a)), "larg": 25})
    return sortie


def attaches(code: str) -> list[dict]:
    """Serre-câbles d'un chemin sans goulotte ni gouttière : anneaux de 5 mm, à 15 mm au moins des angles."""
    sortie = []
    for tr in troncons_pan(code):
        p, q = tr["p"], tr["q"]
        d = math.dist(p, q)
        n = max(1, math.ceil((d - 30) / PAS_ATTACHES) + 1) if d > 40 else 1
        for k in range(n):
            s = d / 2 if n == 1 else 15 + (d - 30) * k / (n - 1)
            a, b = max(0, s - 2.5) / d, min(d, s + 2.5) / d
            sortie.append({**tr, "p": tuple(p[i] + (q[i] - p[i]) * a for i in range(3)),
                           "q": tuple(p[i] + (q[i] - p[i]) * b for i in range(3))})
    return sortie


def point(nom: str) -> tuple[float, float, float]:
    return PTS[nom]


# --- Bornes : là où le fil se branche sur l'appareil (14/12) ------------------------------
# Avant le 14/12 chaque fil partait du CENTRE de sa boîte (« on voit juste des boîtes »). Il
# arrive maintenant sur un connecteur de carte, à sa place relevée dans KiCad, ou sur une borne
# de la face de l'appareil tournée vers son chemin.
#
# Connecteurs des cartes, relevés dans pcb/kicad rév. C (dépôt didier, daf2be9) le 14/12 :
# repère → (x, y, rotation, genre, nombre de broches), en mm dans le repère KiCad de la carte
# (0 à 100, y vers le bas), (x, y) = broche 1. Genre : BOR bornier 5,08 ; IDC nappe ; HDR
# barrette 2,54 / JST ; RCA.
CONNECTEURS = {
    "puissance": {"J29": (89.4, 60, 90, "BOR", 2), "J40": (80, 29, 0, "BOR", 2), "J37": (70, 10.6, 180, "BOR", 2),
                  "J33": (60, 89.4, 0, "BOR", 3), "J35": (58, 79, 0, "BOR", 2), "J20": (42, 10.6, 180, "BOR", 6),
                  "J27": (40, 89.4, 0, "BOR", 3), "J30": (89.4, 76, 90, "BOR", 2), "J32": (93, 38, 0, "HDR", 2),
                  "J28": (19, 47, 0, "BOR", 2), "J26": (22, 89.4, 0, "BOR", 2), "J36": (56, 10.6, 180, "BOR", 2),
                  "J34": (24, 79, 0, "BOR", 2), "J50": (9, 84, 180, "IDC", 8), "J38": (84, 10.6, 180, "BOR", 2),
                  "J39": (90, 29, 0, "BOR", 2), "J21": (10.6, 50, -90, "BOR", 2), "J25": (80, 89.4, 0, "BOR", 2)},
    "securite": {"J42": (48, 10.6, 180, "BOR", 2), "J41": (30, 10.6, 180, "BOR", 2), "J52": (91, 50, 0, "IDC", 8),
                 "J13": (50, 80, 0, "HDR", 4), "J10": (24, 90, 180, "HDR", 4), "J1": (10.5, 22, 0, "IDC", 20),
                 "J14": (62, 80, 0, "HDR", 4), "J51": (91, 16, 0, "IDC", 8), "J43": (66, 10.6, 180, "BOR", 2),
                 "J12": (36, 85.62, 180, "HDR", 4)},
    "moteurs": {"J53": (91, 50, 0, "IDC", 8), "J11": (86, 76, 0, "HDR", 4)},
    "audio": {"J4": (6, 30, 0, "RCA", 2), "J1": (56, 10.6, 180, "BOR", 2), "J7": (56, 89.4, 0, "BOR", 2),
              "J2": (87, 10.6, 180, "BOR", 4), "J8": (73, 89.4, 0, "BOR", 2), "J5": (6, 42, 0, "RCA", 2),
              "J3": (6, 18, 0, "RCA", 2), "J6": (6, 80, 0, "RCA", 2), "J9": (28, 89.4, 0, "BOR", 2)},
}
GENRES = {  # pas entre broches, largeur, hauteur au-dessus de la carte ; axe des broches à rotation 0
    "BOR": (5.08, 10, 12, (1, 0)), "IDC": (2.54, 9, 9, (0, 1)), "HDR": (2.54, 5, 8.5, (0, 1)), "RCA": (0, 13, 13, (1, 0)),
}
# Orientation des cartes sur leur étage, composants en haut : (u, v) = position KiCad − 50 →
# décalage (x, y) dans le modèle. Sécurité et Moteurs : J52 / J53 au bord droit (nappe L03,
# §12.4) ; Puissance : tournée de 180° sur la Sécurité (J50 au-dessus de J51, check_stack.py).
# Il en sort : borniers de puissance (J20, J36-J38) côté pan arrière, près de COL-P.
# Audio : H, RCA vers la porte.
ORIENT_CARTE = {
    "securite": lambda u, v: (-v, -u), "moteurs": lambda u, v: (-v, -u),
    "puissance": lambda u, v: (v, u), "audio": lambda u, v: (-u, v),
}
EP_PCB = 1.6


def connecteur(carte: str, j: str) -> dict:
    """Centre, axe des broches, taille et dessus d'un connecteur de carte, dans le modèle."""
    xk, yk, rot, genre, n = CONNECTEURS[carte][j]
    pas, larg, haut, axe0 = GENRES[genre]
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    ax = (axe0[0] * c + axe0[1] * s, -axe0[0] * s + axe0[1] * c)    # rotation KiCad (y vers le bas)
    mx, my = xk + ax[0] * (n - 1) * pas / 2, yk + ax[1] * (n - 1) * pas / 2
    f = ORIENT_CARTE[carte]
    dx, dy = f(mx - 50, my - 50)
    axe = f(*ax)
    p, t = PTS[carte], TAILLES[carte]
    z0 = p[2] - t[2] / 2 + EP_PCB
    return {"centre": (p[0] + dx, p[1] + dy, z0 + haut / 2), "axe": axe, "haut": haut,
            "long": max((n - 1) * pas + 5, larg), "larg": larg, "dessus": z0 + haut}


# Modules PCA9685 enfichés sur la carte Moteurs (22/12, David : « la carte en dessous n'est pas
# dessinée ? » : les fils partaient du milieu de la carte, dans le vide). Place relevée dans
# carrier-m.kicad_pcb (supports M1 et M2, trous HM1-HM4) : adresse → (x, y) du centre, repère KiCad.
# H, module du commerce 62,5 × 25,4 : broche 1 (GND) du support en haut, donc bornier V+ au milieu
# du grand bord côté y faible, 16 canaux en 4 groupes sur l'autre grand bord, canal 0 côté support.
MODULES_PCA = {"0x40": (43.7, 22.35), "0x41": (43.7, 52.35)}
PCA_LONG, PCA_LARG = 62.5, 25.4
PCA_DESSOUS = 8.5                # hauteur du support femelle
PAS_FILS_PCA = 3.6               # fils d'un même module écartés pour rester lisibles


def _pca_vers_modele(x: float, y: float) -> tuple[float, float]:
    dx, dy = ORIENT_CARTE["moteurs"](x - 50, y - 50)
    return (PTS["moteurs"][0] + dx, PTS["moteurs"][1] + dy)


def _pca_canal(adresse: str, canal: int) -> tuple[float, float]:
    x, y = MODULES_PCA[adresse]
    return (x + (canal + canal // 4 - 9) * 2.54, y + 9)       # 16 canaux + 3 vides d'un pas


def _pca_z() -> float:
    """Dessus de la plaque d'un module."""
    return PTS["moteurs"][2] - TAILLES["moteurs"][2] / 2 + EP_PCB + PCA_DESSOUS + EP_PCB


def pieces_pca() -> list[dict]:
    """Volumes à dessiner : plaque du module, bornier V+, quatre groupes de 4 canaux."""
    o, z = [], _pca_z()
    for adr, (x, y) in MODULES_PCA.items():
        role = {"0x40": "roues", "0x41": "servos"}[adr]
        # dans le modèle le grand côté du module est selon y (ORIENT_CARTE["moteurs"])
        o.append({"nom": f"PCA9685 {adr} {role}", "centre": (*_pca_vers_modele(x, y), z - EP_PCB / 2),
                  "taille": (PCA_LARG, PCA_LONG, EP_PCB), "couleur": "#1f4e9e", "etiquette": f"PCA {role}"})
        o.append({"nom": f"PCA9685 {adr} bornier V+", "centre": (*_pca_vers_modele(x, y - 9), z + 5),
                  "taille": (8, 10, 10), "couleur": "#27ae60"})
        for g in range(4):
            a, b = _pca_canal(adr, 4 * g), _pca_canal(adr, 4 * g + 3)
            o.append({"nom": f"PCA9685 {adr} canaux {4 * g}-{4 * g + 3}",
                      "centre": (*_pca_vers_modele((a[0] + b[0]) / 2, a[1]), z + 4),
                      "taille": (7.6, 10.2, 8), "couleur": "#34495e"})
    return o


def borne_pca(texte: str) -> tuple | None:
    """Borne d'un fil sur un module PCA9685 : son canal, ou le bornier V+ / GND du module servos."""
    import re
    m = re.search(r"(0x4[01]) cana(?:l|ux) (\d+)", texte)
    if m:
        return (*_pca_vers_modele(*_pca_canal(m.group(1), int(m.group(2)))), _pca_z() + 8)
    m = re.search(r"bornier (V\+|GND) du PCA", texte)
    if m:
        x, y = MODULES_PCA["0x41"]
        return (*_pca_vers_modele(x + (2.54 if m.group(1) == "GND" else -2.54), y - 9), _pca_z() + 10)
    return None


def _depart_pca(q: tuple) -> list[tuple]:
    """Le fil sort par le haut de sa fiche puis file tout droit vers le bord droit de la carte ;
    les fils d'un même module sont décalés l'un de l'autre."""
    c, t = PTS["moteurs"], TAILLES["moteurs"]
    bord = c[1] - t[1] / 2 - 5
    prises = sorted({b for b in _bornes_pca() if abs(b[0] - q[0]) < 0.1}, key=lambda b: b[1])
    x = q[0] - prises.index(q) * PAS_FILS_PCA
    return [q, (x, q[1], q[2]), (x, bord, q[2])]


@functools.lru_cache(maxsize=None)
def _bornes_pca() -> tuple:
    with CAHIER.open(encoding="utf-8", newline="") as f:
        return tuple(b for ligne in csv.DictReader(f, delimiter=";") if ligne["statut"] in A_COUPER
                     for cote in ("de", "a") if localiser(ligne[cote]) == "moteurs"
                     for b in [borne_pca(ligne[cote])] if b)


def _masse(texte: str) -> bool:
    return "−" in texte or "GND" in texte or texte.startswith("Barre de masse")


@functools.lru_cache(maxsize=None)
def _rangs() -> dict:
    """Rang de chaque bout de fil parmi ceux qui arrivent au même appareil : les bornes se
    rangent côte à côte, un retour « − » juste à côté de son « + » (« paire avec Pxx »)."""
    import re
    bouts: dict[str, list] = {}
    with CAHIER.open(encoding="utf-8", newline="") as f:
        for ligne in csv.DictReader(f, delimiter=";"):
            if ligne["statut"] not in A_COUPER:
                continue
            m = re.search(r"paire avec (P\d+)", ligne["note"])
            cle = (m.group(1) + "~" if m else ligne["repere"])
            for bout_ in ("de", "a"):
                nom = localiser(ligne[bout_])
                if nom:
                    bouts.setdefault(nom, []).append((cle, ligne["repere"], bout_))
    rangs = {}
    for nom, liste in bouts.items():
        liste.sort()
        for k, (_, rep, bout_) in enumerate(liste):
            rangs[(rep, bout_)] = (k, len(liste))
    return rangs


# --- Boîtes de distribution imprimées -------------------------------------------------------
# Cotes de plans/elec/bornier-distribution/boite-bornier.scad (relevées le 07/11 sur la boîte
# grise d'origine) : une grille, rangées au pas de 20, cinq colonnes. C1 et C2 = embases vertes
# 2 points à brides (un départ : + et − dans la même fiche), F1 et F2 = porte-fusibles 5×20,
# C3 = entrée (embase, ou deux vis M5 à cosses au-delà de 2,5 mm²).
G_PAS, G_PAROI, G_HAUT = 20, 3, 30
G_FENTE_X0, G_FUS_X0, G_COSSE_ECART, G_BROCHE = 13.5, 11, 16, 5.08
G_COL = {"C1": 17, "F1": 40.5, "C2": 64, "F2": 87.5, "C3": 111, "CM": 60}   # pas de 23,5 (embase mesurée 30 × 17, 18/12)
G_ETOILE_X, G_ETOILE_PROF = 70, 17.5          # vis M6 d'étoile, sur la paroi du haut
# boîte : sens de la face visible sur l'axe y (+1 = pan droit, face vers l'intérieur), rangées
BOITES = {"boite_distribution": {"face": +1, "rangees": ("24 V", "12 V CONTROLE", "12 V SECURITE", "5 V CONTROLE", "5 V VISION")},
          "dist_audio": {"face": -1, "rangees": ("12 V AUDIO", "12 V AUDIO")},
          "barre_caisse": {"face": -1, "rangees": ("24 V PERMANENT",) * 3},
          "barre_moteurs": {"face": +1, "rangees": ("24 V MOTEURS",) * 4}}
SUR_LE_FOND = {"barre_caisse", "barre_moteurs"}   # posées au fond de la caisse : tout sort par le haut
# (rangée, colonne) → (genre, libellé) ; genre : embase | fusible | cosses | libre
GRILLE = {
    "boite_distribution": {
        (0, "C1"): ("embase", "Routeur"), (0, "F1"): ("fusible", "3 A"),
        (0, "C2"): ("embase", "Puissance 24 V"), (0, "F2"): ("fusible", "1 A"), (0, "C3"): ("embase", "ENTREE 24 V"),
        (1, "C1"): ("embase", "Puissance J28"), (1, "F1"): ("fusible", "10 A"),
        (1, "C2"): ("embase", "Puissance J20 12 V"), (1, "F2"): ("fusible", "10 A"), (1, "C3"): ("embase", "ENTREE 12 V"),
        (2, "C1"): ("embase", "Puissance J21"), (2, "F1"): ("fusible", "3 A"),
        (3, "C2"): ("embase", "Puissance J20 5 V"), (3, "F2"): ("fusible", "10 A"), (3, "C3"): ("embase", "ENTREE 5 V"),
        (4, "C2"): ("embase", "Pi 5"), (4, "F2"): ("fusible", "10 A"), (4, "C3"): ("embase", "ENTREE 5 V"),
    },
    "dist_audio": {
        (0, "C1"): ("embase", "Carte Audio"), (0, "F1"): ("fusible", "2 A"),
        (0, "C2"): ("embase", "VoiceTone"), (0, "F2"): ("fusible", "2 A"), (0, "C3"): ("cosses", "ENTREE SD-150"),
        (1, "C1"): ("embase", "Klaxon"), (1, "F1"): ("fusible", "10 A"),     # 19/12 : relais klaxon (P43, G32)
        (1, "C2"): ("cosses", "vers ETOILE"), (1, "C3"): ("cosses", "Ampli"),
    },
    # 24 V permanent (19/12), perces_caisse() : C3 = goujons M6 (+ : P02 pack, P03 vers le relais ;
    # − : G01, G09). Les 40 A passent d'une cosse à l'autre : ils ne traversent pas la boîte.
    "barre_caisse": {
        (0, "C1"): ("embase", "SD-50B-5 contrôle"), (0, "F1"): ("fusible", "5 A"),
        (0, "C2"): ("embase", "SD-50B-5 vision"), (0, "F2"): ("fusible", "5 A"), (0, "C3"): ("cosses", "goujons M6"),
        (1, "C1"): ("embase", "SD-50B-12"), (1, "F1"): ("fusible", "5 A"),
        (1, "C2"): ("embase", "SD-150B-12"), (1, "F2"): ("fusible", "10 A"),
        (2, "C1"): ("embase", "torse 24 V"), (2, "F1"): ("fusible", "5 A"),
        (2, "C2"): ("embase", "prise de charge"), (2, "F2"): ("fusible", "10 A"),
    },
    # 24 V après le relais, perces_moteurs() : ASME sur fiches, SmartDrive sur vis M5 (colonne CM)
    "barre_moteurs": {
        (0, "C1"): ("embase", "ASME bras gauche"), (0, "F1"): ("fusible", "7,5 A"), (0, "CM"): ("cosses", "entrée relais"),
        (1, "C1"): ("embase", "ASME bras droit"), (1, "F1"): ("fusible", "7,5 A"), (1, "CM"): ("cosses", "SmartDrive gauche"),
        (2, "C1"): ("embase", "ASME cou"), (2, "F1"): ("fusible", "7,5 A"), (2, "CM"): ("cosses", "SmartDrive droit"),
        (3, "C1"): ("embase", "libre"), (3, "F1"): ("fusible", "7,5 A"),
    },
}
# (repère, boîte) → (rangée, colonne, pôle) ; "ETOILE" = la vis M6 ; "DOS" = fil soudé au dos
_BD, _DA, _BC, _BM = "boite_distribution", "dist_audio", "barre_caisse", "barre_moteurs"
PLACES = {
    ("P14", _BD): (0, "C1", "+"), ("G18", _BD): (0, "C1", "-"), ("P15", _BD): (0, "C2", "+"),
    ("P40", _BD): (0, "C3", "+"), ("G10", _BD): (0, "C3", "-"),
    ("P25", _BD): (1, "C1", "+"), ("G22", _BD): (1, "C1", "-"), ("P18", _BD): (1, "C2", "+"), ("G07", _BD): (1, "C2", "-"),
    ("P17", _BD): (1, "C3", "+"), ("G03", _BD): (1, "C3", "-"),
    ("P36", _BD): (2, "C1", "+"), ("G30", _BD): (2, "C1", "-"),
    ("P20", _BD): (3, "C2", "+"), ("P19", _BD): (3, "C3", "+"), ("G02", _BD): (3, "C3", "-"),
    ("P21", _BD): (4, "C2", "+"), ("G20", _BD): (4, "C2", "-"), ("P41", _BD): (4, "C3", "+"), ("G04", _BD): (4, "C3", "-"),
    ("G31", _BD): (0, "ETOILE", "-"), ("P37", _BD): (0, "DOS", "+"),
    ("P29", _DA): (0, "C1", "+"), ("G26", _DA): (0, "C1", "-"), ("P30", _DA): (0, "C2", "+"), ("G27", _DA): (0, "C2", "-"),
    ("P42", _DA): (0, "C3", "+"), ("G05", _DA): (0, "C3", "-"),
    ("P28", _DA): (1, "C3", "+"), ("G25", _DA): (1, "C3", "-"), ("G31", _DA): (1, "C2", "-"),
    ("P43", _DA): (1, "C1", "+"), ("G32", _DA): (1, "C1", "-"),
    ("P10", _BC): (0, "C1", "+"), ("G14", _BC): (0, "C1", "-"), ("P11", _BC): (0, "C2", "+"), ("G15", _BC): (0, "C2", "-"),
    ("P12", _BC): (1, "C1", "+"), ("G16", _BC): (1, "C1", "-"), ("P13", _BC): (1, "C2", "+"), ("G17", _BC): (1, "C2", "-"),
    ("P40", _BC): (2, "C1", "+"), ("G10", _BC): (2, "C1", "-"), ("P16", _BC): (2, "C2", "+"), ("G19", _BC): (2, "C2", "-"),
    ("P02", _BC): (0, "C3", "+"), ("P03", _BC): (0, "C3", "+"), ("G01", _BC): (0, "C3", "-"), ("G09", _BC): (0, "C3", "-"),
    ("P07", _BM): (0, "C1", "+"), ("G11", _BM): (0, "C1", "-"), ("P08", _BM): (1, "C1", "+"), ("G12", _BM): (1, "C1", "-"),
    ("P09", _BM): (2, "C1", "+"), ("G13", _BM): (2, "C1", "-"),
    ("P04", _BM): (0, "CM", "+"), ("G09", _BM): (0, "CM", "-"), ("P05", _BM): (1, "CM", "+"), ("G06", _BM): (1, "CM", "-"),
    ("P06", _BM): (2, "CM", "+"), ("G08", _BM): (2, "CM", "-"),
}


def place_boite(nom: str, r: int, col: str, pole: str = "+") -> dict:
    """Centre d'un emplacement de la grille dans le modèle, et point où le fil s'y branche.
    Rangée 0 côté porte ; colonnes de haut (C1) en bas (C3) ; face visible vers l'intérieur."""
    p, t, f = PTS[nom], TAILLES[nom], BOITES[nom]["face"]
    face = p[1] + f * t[1] / 2
    if col == "ETOILE":
        q = (p[0] + t[0] / 2 - G_PAROI - G_ETOILE_X, face - f * G_ETOILE_PROF, p[2] + t[2] / 2)
        return {"centre": q, "borne": q}
    if col == "DOS":
        q = (p[0], p[1], p[2])
        return {"centre": q, "borne": q}
    genre = GRILLE[nom][(r, col)][0]
    x = p[0] + t[0] / 2 - G_PAROI - ((G_FENTE_X0 if genre == "embase" else G_FUS_X0) + G_PAS * r)
    z = p[2] + t[2] / 2 - G_PAROI - G_COL[col]
    dz = (G_COSSE_ECART if genre == "cosses" else G_BROCHE) / 2 * (1 if pole == "+" else -1)
    return {"centre": (x, face, z), "borne": (x, face + f * 10, z + dz), "genre": genre, "col": col}


def pieces_boite(nom: str) -> list[dict]:
    """Ce qui est monté sur la face d'une boîte, pour le dessin : embases vertes (bride de 28),
    porte-fusibles (tête de 15), paires de vis M5, vis d'étoile. Tailles ≈, positions = le plan."""
    f, sortie = BOITES[nom]["face"], []
    for (r, col), (genre, libelle) in GRILLE[nom].items():
        x, y, z = place_boite(nom, r, col)["centre"]
        nom_piece = f"{BOITES[nom]['rangees'][r]} : {libelle}"
        if genre == "embase":
            sortie.append({"nom": nom_piece, "libelle": libelle, "centre": (x, y + f * 6, z), "taille": (9, 12, 28), "couleur": "#27ae60"})
        elif genre == "fusible":
            sortie.append({"nom": nom_piece, "libelle": libelle, "centre": (x, y + f * 4, z), "taille": (15, 8, 15), "couleur": "#c0392b"})
        elif genre == "cosses":
            for k, s in enumerate((1, -1)):
                sortie.append({"nom": nom_piece + (" +" if s > 0 else " −"), "libelle": libelle if k == 0 else "",
                               "centre": (x, y + f * 4, z + s * G_COSSE_ECART / 2), "taille": (10, 8, 10), "couleur": "#b8860b"})
    if any(c == "ETOILE" for (_, b), (_, c, _) in PLACES.items() if b == nom):
        x, y, z = place_boite(nom, 0, "ETOILE")["centre"]
        sortie.append({"nom": "Etoile de masse (vis M6)", "libelle": "ETOILE M6", "centre": (x, y, z + 5), "taille": (12, 12, 10), "couleur": "#b8860b"})
    return sortie


def _depart_boite(nom: str, q: tuple) -> list[tuple]:
    p, t, f = PTS[nom], TAILLES[nom], BOITES[nom]["face"]
    face = p[1] + f * t[1] / 2
    if abs(q[1] - (face + f * 10)) > 0.01:                 # étoile, dos : pas de fiche
        return [q]
    col = min({c for _, c in GRILLE[nom]}, key=lambda c: abs(p[2] + t[2] / 2 - G_PAROI - G_COL[c] - q[2]))
    y = face + f * {"C2": 22, "CM": 16, "C3": 30 if nom in SUR_LE_FOND else 14}.get(col, 14)   # C2 passe devant C1
    if nom in SUR_LE_FOND and col in ("C3", "CM"):         # cosses : la main passe par l'allée
        return [q, (q[0], y, q[2])]
    if nom in SUR_LE_FOND:
        return [q, (q[0], y, q[2]), (q[0], y, p[2] + t[2] / 2 + 8)]
    z = p[2] - t[2] / 2 - 8 if col == "C3" else p[2] + t[2] / 2 + 8
    return [q, (q[0], y, q[2]), (q[0], y, z)]


# Appareils dont les prises sont sur une face CONNUE (22/12), et non sur celle tournée vers le fil :
# VoiceTone, dessus, dans l'ordre lu sur octaver.jpg (MIC, OUT, POWER de gauche à droite vu de la
# porte, donc de −y à +y) ; routeur, face avant vers la porte (ordre des prises : H).
FICHES = {   # repère → (décalage y depuis le centre, longueur de fiche droite)
    "voicetone": {"A02": (-28, 70), "A03": (0, 70), "P30": (26, 40), "G27": (30, 40)},
    # sortie du BMS au bout droit de la face avant, en face de l'allée 24 V (H : à lire sur le pack)
    "pack": {"P01": (-68, 8), "G01": (-80, 8)},
    # (prise, sortie) depuis le centre : USB-C COUDÉ vers le milieu ; JST (odometry.kicad_pcb) au bord arrière
    "odometrie": {"L13": ((28, -42, 0), (0, -8, 0)), "L14": ((-40, 31, 3), (-15, 0, 0)), "L15": ((-40, 14, 3), (-15, 0, 0)),
                  "P27": ((-40, -17, 3), (-15, 0, 0)), "G24": ((-40, -20, 3), (-15, 0, 0))},
    # borniers en haut ; ordre des bornes : H, à lire sur l'appareil
    "smartdrive_g": {"P05": ((0, -50, 53.5), (0, 0, 8)), "G06": ((0, -38, 53.5), (0, 0, 8)), "L06": ((0, 0, 53.5), (0, 0, 8)), "P38": ((0, 48, 53.5), (0, 0, 8))},
    "smartdrive_d": {"P06": ((0, -50, 53.5), (0, 0, 8)), "G08": ((0, -38, 53.5), (0, 0, 8)), "P39": ((0, -20, 53.5), (0, 0, 8)), "L07": ((0, 12, 53.5), (0, 0, 8))},
    "routeur": {"P14": (-44, 20), "G18": (-39, 20), "L16": (-20, 25), "L17": (-4, 25)},
}


def _fiche(nom: str, rep: str) -> tuple[tuple, tuple]:
    """(prise, bout de la fiche) d'un fil sur un appareil de FICHES."""
    (dy, longueur), p, t = FICHES[nom][rep], PTS[nom], TAILLES[nom]
    if isinstance(dy, tuple):
        q = tuple(p[i] + dy[i] for i in range(3))
        return q, tuple(q[i] + longueur[i] for i in range(3))
    if nom == "voicetone":
        q = (p[0], p[1] + dy, p[2] + t[2] / 2)
        return q, (q[0], q[1], q[2] + longueur)
    q = (p[0] + t[0] / 2, p[1] + dy, p[2])
    return q, (q[0] + longueur, q[1], q[2])


def borne(nom: str, texte: str, vers, rep: str | None = None, cote: str = "de") -> tuple:
    """Point où le fil se branche : connecteur de carte (KiCad) si le texte le nomme, sinon une
    borne sur la face de l'appareil tournée vers `vers`, rangée selon `_rangs`."""
    import re
    carte = {"securite_j52": "securite", "moteurs_j53": "moteurs"}.get(nom, nom)
    m = re.search(r"\b(J\d+)\b", texte)
    if carte in CONNECTEURS and m and m.group(1) in CONNECTEURS[carte]:
        c = connecteur(carte, m.group(1))
        d = 2.54 if _masse(texte) else -2.54          # « − » et « + » sur deux broches voisines
        return (c["centre"][0] + c["axe"][0] * d, c["centre"][1] + c["axe"][1] * d, c["dessus"])
    if nom == "moteurs" and (b := borne_pca(texte)):
        return b
    p, t = PTS[nom], TAILLES.get(nom)
    if not t:
        return p
    if nom in ORIENTEES:                     # boîte à −45° : bornier sur son petit côté bas
        return borne_orientee(nom, rep, cote)
    if rep in FICHES.get(nom, {}):
        return _fiche(nom, rep)[0]
    if (rep, nom) in PLACES:                 # boîte imprimée : le fil a SON emplacement sur la grille
        return place_boite(nom, *PLACES[(rep, nom)])["borne"]
    d = [vers[i] - p[i] for i in range(3)]
    i = max(range(3), key=lambda k: abs(d[k]) / (t[k] / 2 + 1))
    q = list(p)
    q[i] += math.copysign(t[i] / 2, d[i] or 1)
    autres = [k for k in range(3) if k != i]
    k = max(autres, key=lambda k: (k != 2, t[k]))      # bornes en ligne, à l'horizontale si possible
    rang, n = _rangs().get((rep, cote), (0, 1)) if rep else (0, 1)
    pas = min(10.0, max(t[k] - 10, 0) / max(n - 1, 1))
    q[k] += (rang - (n - 1) / 2) * pas
    return tuple(q)


def depart(nom: str, q: tuple, vers: tuple) -> list[tuple]:
    """Sur une carte, le fil quitte son connecteur à plat, perpendiculairement à la rangée de
    broches et vers le bord le plus proche, jusqu'à 5 mm au-delà du bord, puis CONTOURNE la carte
    jusqu'au côté tourné vers `vers` : il ne passe jamais par-dessus les composants (vu le 14/12
    sur le premier dessin des connecteurs)."""
    if nom in BOITES:                        # boîte imprimée : la fiche sort droit de la plaque, puis
        return _depart_boite(nom, q)         # le fil file à la verticale (départs en haut, entrées en bas)
    if nom == "moteurs" and q in _bornes_pca():
        return _depart_pca(q)
    for rep in FICHES.get(nom, {}):          # la fiche sort droit avant que le câble tourne
        if _fiche(nom, rep)[0] == q:
            return list(_fiche(nom, rep))
    carte = {"securite_j52": "securite", "moteurs_j53": "moteurs"}.get(nom, nom)
    if carte not in CONNECTEURS:
        return [q]
    j = min(CONNECTEURS[carte], key=lambda j: math.dist(connecteur(carte, j)["centre"][:2], q[:2]))
    ax = connecteur(carte, j)["axe"]
    perp = (-ax[1], ax[0])
    c, t = PTS[carte], TAILLES[carte]
    rel = (q[0] - c[0]) * perp[0] + (q[1] - c[1]) * perp[1]
    s = 1 if rel >= 0 else -1
    i = 0 if abs(perp[0]) > 0.5 else 1
    bord = c[i] + s * perp[i] * (t[i] / 2 + 5)
    sortie = list(q)
    sortie[i] = bord
    pts = [q, tuple(sortie)]
    # pourtour de la carte, 5 mm au large ; côté tourné vers la destination
    lim = [(c[k] - t[k] / 2 - 5, c[k] + t[k] / 2 + 5) for k in (0, 1)]
    dehors = [(lim[k][0] - vers[k], k, 0) for k in (0, 1)] + [(vers[k] - lim[k][1], k, 1) for k in (0, 1)]
    _, k_vise, s_vise = max(dehors)
    cote = (i, 0 if s * perp[i] < 0 else 1)
    if cote != (k_vise, s_vise):
        autre = 1 - k_vise
        if cote[0] == k_vise:          # côté opposé : deux coins, par le côté le plus proche de la destination
            via = 0 if abs(vers[autre] - lim[autre][0]) < abs(vers[autre] - lim[autre][1]) else 1
            coin1 = list(pts[-1]); coin1[autre] = lim[autre][via]
            pts.append(tuple(coin1))
        coin = list(pts[-1]); coin[k_vise] = lim[k_vise][s_vise]
        pts.append(tuple(coin))
    return pts


# Extrémités du cahier → point du modèle (premier motif qui correspond). None = pas de fil.
EXTREMITES = [
    ("Pack", "pack"), ("Fusible général", "fusible_general"),
    ("Relais 40 A", "relais"), ("Bobine du relais", "relais"), ("Relais klaxon", "relais_klaxon"),
    ("Barre 24 V moteurs", "barre_moteurs"), ("Barre 24 V permanente (caisse)", "barre_caisse"), ("Barre 24 V permanente", "boite_distribution"),
    ("Distribution : rail 12 V audio", "dist_audio"), ("Distribution", "boite_distribution"),
    ("SmartDrive40 gauche", "smartdrive_g"), ("SmartDrive40 droit", "smartdrive_d"),
    ("SmartDrive40 ×2", "smartdrive_g"),
    ("ASME bras gauche", "servo_bras_g"), ("ASME bras droit", "servo_bras_d"), ("ASME cou", "cou"),
    ("SD-50B-5 n°2", "conv_5v_ctrl"), ("SD-50B-5 n°1", "conv_5v_vision"),
    ("SD-50B-12", "conv_12v"), ("SD-150B-12", "conv_150"),
    ("Routeur", "routeur"), ("Antennes 4G", "antennes"), ("Antennes Wi-Fi", "antennes"),
    ("Fusible amont", "boite_distribution"), ("Barre de masse", "boite_distribution"),
    ("Carte Puissance", "puissance"), ("Carte Sécurité J52", "securite_j52"), ("Carte Sécurité", "securite"),
    ("Carte Moteurs J53", "moteurs_j53"), ("Carte Moteurs", "moteurs"),
    ("Carte Audio", "audio"), ("Carte Odométrie", "odometrie"),
    ("Pi 5", "pi5"), ("Pi 4", "pi4"),
    ("Ruban LED", "tete_led"), ("Servo œil", "yeux"),
    ("Ampli Focal", "ampli"), ("Haut-parleurs", "hp"), ("Isolateur", "isolateur"),
    ("Mixette", "mixette"), ("VoiceTone", "voicetone"), ("TC Helicon VoiceTone", "voicetone"),
    ("Récepteur Shure", "blx4"), ("Récepteur BLX4", "blx4"), ("Antenne BLX4", "blx4"),
    ("Moteur de roue gauche", "moteur_g"), ("Moteur de roue droite", "moteur_d"),
    ("Capteur inductif roue gauche", "roue_g"), ("Capteur inductif roue droite", "roue_d"),
    ("Webcam", "webcam"), ("ReSpeaker", "arceau"), ("Caméra OV5647", "camera_csi"),
    ("Lidar", "lidar"), ("Bouton coup-de-poing", "coup_de_poing"),
    ("Bouton d'armement", "armement"), ("Dos", "dos"),
    ("Prise de charge", "prise_charge"), ("Klaxon", "klaxon"), ("—", None),
]


def localiser(texte: str) -> str | None:
    for motif, nom in EXTREMITES:
        if texte.startswith(motif):
            return nom
    raise KeyError(f"extrémité inconnue du modèle : {texte!r}")


def codes(chemin: str) -> list[str]:
    """Suite des chemins nommés d'une ligne du cahier (« COL-P → TÊTE-D »)."""
    sortie = []
    for brut in chemin.split("→"):
        code = ALIAS.get(brut.strip(), brut.strip())
        if code in SANS_CHEMIN:
            continue
        if code not in CHEMINS:
            raise KeyError(f"chemin inconnu : {code!r} (codes du §12.3 : {', '.join(sorted(CHEMINS))})")
        sortie.append(code)
    return sortie


# --- Règles de tracé (les mêmes servent au contrôle de agencement_3d.py) --------------------
Boite = tuple[tuple[float, float], tuple[float, float], tuple[float, float]]


def abord(nom: str) -> Boite:
    """Volume de l'appareil élargi de ABORD : un fil y entre forcément."""
    p, t = PTS[nom], TAILLES.get(nom, (0, 0, 0))
    return tuple((p[i] - t[i] / 2 - ABORD, p[i] + t[i] / 2 + ABORD) for i in range(3))


def dans(c, b: Boite) -> bool:
    return all(b[i][0] <= c[i] <= b[i][1] for i in range(3))


def dans_volume_central(c) -> bool:
    v = VOLUME_CENTRAL
    if not (v["x"][0] <= c[0] <= v["x"][1] and abs(c[1]) <= v["y_abs"] and v["z"][0] <= c[2] <= v["z"][1]):
        return False
    if abs(c[1]) + c[0] > v["porte"]:
        return False
    return not any(a <= c[2] <= b for a, b in NAPPES)


def dans_ouverture_porte(c) -> bool:
    o = OUVERTURE_PORTE
    return (o["x"][0] < c[0] < o["x"][1] and abs(c[1]) < Y_PLAQUE and abs(c[1]) + c[0] < o["porte"]
            and any(a <= c[2] <= b for a, b in o["z"]))


def dans_torse(c) -> bool:
    """Intérieur de l'octogone (faces intérieures des pans, porte fermée), cadre → tablette."""
    x, y = c[0], abs(c[1])
    return abs(x) <= DEMI + 0.5 and y <= DEMI + 0.5 and y - x <= K_DIAG + 0.5 and y + x <= K_DIAG + 0.5


TRAVERSEES = [c for c, ch in CHEMINS.items() if ch.get("traversee")]


def dans_plaque(x: float, y: float) -> bool:
    return X_PLAQUE[0] <= x <= X_PLAQUE[1] and abs(y) <= Y_PLAQUE and abs(y) - x <= K_PLAQUE


def dans_lumiere(etage: int, x: float, y: float) -> bool:
    return any(z == etage and abs(x - lx) <= dx / 2 and abs(y - ly) <= dy / 2
               for z, lx, ly, dx, dy in LUMIERES.values())


def defauts_segment(p, q, abords: list[Boite]) -> list[str]:
    """Ce qu'un tronçon de fil n'a pas le droit de faire : percer une plaque hors lumière (la
    plaque coulisse : un fil qui la traverse l'empêche de sortir), traverser le volume central
    (le puits de la main) hors nappe et hors abord de son appareil, passer dans l'ouverture de
    la porte (hors abord de son appareil), traverser un pan ailleurs qu'à un passe-fil prévu ou
    à l'abord de son appareil (bouton, klaxon… fixés sur le pan)."""
    defauts = []
    for etage, (dessous, dessus) in ETAGES.items():
        zm = (dessous + dessus) / 2
        if (p[2] - zm) * (q[2] - zm) < 0:
            t = (zm - p[2]) / (q[2] - p[2])
            x, y = p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])
            if dans_plaque(x, y) and not dans_lumiere(etage, x, y):
                defauts.append(f"perce l'étage {etage} en ({x:.0f}, {y:.0f})")
    n = max(1, math.ceil(math.dist(p, q) / 5))
    for k in range(n + 1):
        c = tuple(p[i] + (q[i] - p[i]) * k / n for i in range(3))
        if dans_volume_central(c) and not any(dans(c, b) for b in abords):
            defauts.append(f"traverse le volume central en ({c[0]:.0f}, {c[1]:.0f}, {c[2]:.0f})")
            break
    for k in range(n + 1):
        c = tuple(p[i] + (q[i] - p[i]) * k / n for i in range(3))
        if dans_ouverture_porte(c) and not any(dans(c, b) for b in abords):
            defauts.append(f"passe dans l'ouverture de la porte en ({c[0]:.0f}, {c[1]:.0f}, {c[2]:.0f})")
            break
    permis = abords + [_emprise(t) for t in TRAVERSEES]
    for k in range(n):
        c1 = tuple(p[i] + (q[i] - p[i]) * k / n for i in range(3))
        c2 = tuple(p[i] + (q[i] - p[i]) * (k + 1) / n for i in range(3))
        if (0 < c1[2] < 560 and 0 < c2[2] < 560 and dans_torse(c1) != dans_torse(c2)
                and not any(dans(c1, b) or dans(c2, b) for b in permis)):
            defauts.append(f"traverse un pan en ({c2[0]:.0f}, {c2[1]:.0f}, {c2[2]:.0f})")
            break
    return defauts


# --- Tracé ------------------------------------------------------------------------------
PAS_ECH = 5


@functools.lru_cache(maxsize=None)
def _echantillons(code: str) -> list[tuple[tuple, float]]:
    """Points de la polyligne tous les ≤ 5 mm, avec leur abscisse curviligne."""
    pts, sortie, s = CHEMINS[code]["points"], [], 0.0
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b)
        n = max(1, math.ceil(d / PAS_ECH))
        for k in range(n):
            sortie.append((tuple(a[i] + (b[i] - a[i]) * k / n for i in range(3)), s + d * k / n))
        s += d
    sortie.append((tuple(pts[-1]), s))
    return sortie


def _plus_proche(code: str, c) -> tuple[tuple, float]:
    """Projection exacte de c sur la polyligne (pas sur un échantillon : sinon le fil fait un
    crochet de quelques mm pour rejoindre le point de grille, vu le 15/12 sur la boîte)."""
    pts, meilleur, s = CHEMINS[code]["points"], None, 0.0
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b)
        t = 0.0 if d == 0 else max(0.0, min(1.0, sum((c[i] - a[i]) * (b[i] - a[i]) for i in range(3)) / d ** 2))
        q = tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
        if meilleur is None or math.dist(q, c) < math.dist(meilleur[0], c) - 1e-9:
            meilleur = (q, s + d * t)
        s += d
    return meilleur


@functools.lru_cache(maxsize=None)
def _jonction(a: str, b: str) -> tuple[tuple, float, tuple, float]:
    """Là où le fil passe du chemin a au chemin b : la paire de points la plus proche."""
    ea, eb = _echantillons(a), _echantillons(b)
    pa, pb = min(itertools.product(ea, eb), key=lambda ab: math.dist(ab[0][0], ab[1][0]))
    return pa[0], pa[1], pb[0], pb[1]


def _emprise(code: str) -> Boite:
    pts = CHEMINS[code]["points"]
    return tuple((min(p[i] for p in pts) - 1, max(p[i] for p in pts) + 1) for i in range(3))


def _le_long(code: str, s1: float, s2: float) -> list[tuple]:
    """Morceau de la polyligne entre deux abscisses, dans le sens de parcours."""
    pts = CHEMINS[code]["points"]
    cumul = [0.0]
    for a, b in zip(pts, pts[1:]):
        cumul.append(cumul[-1] + math.dist(a, b))

    def en(s):
        for k in range(len(pts) - 1):
            if s <= cumul[k + 1] or k == len(pts) - 2:
                d = cumul[k + 1] - cumul[k]
                t = 0 if d == 0 else (s - cumul[k]) / d
                return tuple(pts[k][i] + (pts[k + 1][i] - pts[k][i]) * t for i in range(3))

    lo, hi = sorted((s1, s2))
    morceau = [en(lo)] + [tuple(pts[k]) for k in range(len(pts)) if lo < cumul[k] < hi] + [en(hi)]
    return morceau if s1 <= s2 else morceau[::-1]


ORDRES = ["xyz", "yxz", "zxy", "zyx", "xzy", "yzx"]


Z_CAISSE = 20
PORTEE = 15                      # à moins de 15 mm d'une surface, un fil est tenu ou posé dessus


@functools.lru_cache(maxsize=None)
def _volumes(cle=None) -> tuple:
    """Appareils et supports, en (nom, boîte) ; la clé (positions) évite un cache périmé."""
    v = [(n, tuple((p[i] - TAILLES[n][i] / 2, p[i] + TAILLES[n][i] / 2) for i in range(3)))
         for n, p in PTS.items() if n in TAILLES and n not in ORIENTEES]
    v += [(n, tuple((c[i] - t[i] / 2, c[i] + t[i] / 2) for i in range(3))) for n, (_, pc) in SUPPORTS.items() for c, t in pc]
    v += [(n, tuple((pc["centre"][i] - pc["taille"][i] / 2, pc["centre"][i] + pc["taille"][i] / 2) for i in range(3)))
          for n in SUR_LE_FOND for pc in pieces_boite(n)]
    return tuple(v)


def etat_caisse(p, q) -> list[tuple[float, bool, frozenset]]:
    """Dans la caisse et au pied du torse (z < 20 ; au-dessus, c'est le volume central), tronçon p → q par pas de 5 mm : (longueur, en l'air ?, volumes traversés)."""
    if min(p[2], q[2]) >= Z_CAISSE:
        return []
    vols, sortie = _volumes(tuple(sorted(PTS.items()))), []
    n = max(1, math.ceil(math.dist(p, q) / 5))
    for k in range(n):
        c = [p[i] + (q[i] - p[i]) * (k + 0.5) / n for i in range(3)]
        if c[2] >= Z_CAISSE:
            continue
        d = min(DEMI_CAISSE - abs(c[0]), DEMI_CAISSE - abs(c[1]), c[2] + 150)
        if c[2] >= 0:                                            # pans du torse
            d = min(d, DEMI - abs(c[0]), DEMI - abs(c[1]), (K_DIAG - abs(c[0]) - abs(c[1])) / R2)
        elif abs(c[0]) + abs(c[1]) > K_DIAG or c[0] > DEMI:        # sous la tôle du dessus
            d = min(d, -c[2])
        dans_ = set()
        for nom, b in vols:
            e = math.sqrt(sum(max(b[i][0] - c[i], 0, c[i] - b[i][1]) ** 2 for i in range(3)))
            d = min(d, e)
            if all(b[i][0] + 2 < c[i] < b[i][1] - 2 for i in range(3)):
                dans_.add(nom)
        sortie.append((math.dist(p, q) / n, d > PORTEE, frozenset(dans_)))
    return sortie


def bout(p, q, abords: list[Boite]) -> list[tuple]:
    """Bout libre en angles droits : l'ordre d'axes qui respecte defauts_segment, et dans la caisse
    celui qui ne traverse rien et reste le plus près des surfaces."""
    candidats = []
    for ordre in ORDRES:
        pts, cur = [tuple(p)], list(p)
        for axe in ordre:
            i = "xyz".index(axe)
            if cur[i] != q[i]:
                cur[i] = q[i]
                pts.append(tuple(cur))
        n = 1000 * sum(len(defauts_segment(a, b, abords)) for a, b in zip(pts, pts[1:]))
        n += sum(d * (10 * len(dans_) + air) for a, b in zip(pts, pts[1:]) for d, air, dans_ in etat_caisse(a, b))
        if n == 0:
            return pts
        candidats.append((n, pts))
    return min(candidats, key=lambda c: c[0])[1]


def trace_detaille(de: str, a: str, chemin: str, ligne: dict | None = None) -> list[tuple[list[tuple], list[Boite]]]:
    """Trajet d'un fil en morceaux (points, abords permis) : bout libre, chemins et passages
    de l'un à l'autre, bout libre. Sert au calcul des longueurs, au dessin ET au contrôle.
    Avec la `ligne` du cahier, le fil part de sa borne (`borne`) au lieu du centre de la boîte."""
    pa, pb = point(de), point(a)
    za, zb = abord(de), abord(a)
    suite = codes(chemin)
    if ligne is not None:
        va = _plus_proche(suite[0], pa)[0] if suite else pb
        vb = _plus_proche(suite[-1], pb)[0] if suite else pa
        pa = borne(de, ligne["de"], va, ligne["repere"], "de")
        pb = borne(a, ligne["a"], vb, ligne["repere"], "a")
        ext_a, ext_b = depart(de, pa, va), depart(a, pb, vb)[::-1]
        morceaux = trace_detaille_points(ext_a[-1], ext_b[0], za, zb, suite)
        if len(ext_a) > 1:
            morceaux.insert(0, (ext_a, [za]))
        if len(ext_b) > 1:
            morceaux.append((ext_b, [zb]))
        return morceaux
    return trace_detaille_points(pa, pb, za, zb, suite)


def trace_detaille_points(pa, pb, za, zb, suite) -> list[tuple[list[tuple], list[Boite]]]:
    """Cœur de trace_detaille, entre deux points donnés."""
    if not suite:
        return [(bout(pa, pb, [za, zb]), [za, zb])]
    morceaux = []
    entree, s_in = _plus_proche(suite[0], pa)
    morceaux.append((bout(pa, entree, [za]), [za]))
    for k, code in enumerate(suite):
        if k + 1 < len(suite):
            sortie, s_out, entree_suiv, s_in_suiv = _jonction(code, suite[k + 1])
        else:
            sortie, s_out = _plus_proche(code, pb)
        morceaux.append((_le_long(code, s_in, s_out), [_emprise(code)] if CHEMINS[code].get("permis") else []))
        if k + 1 < len(suite):
            morceaux.append((bout(sortie, entree_suiv, []), []))
            s_in = s_in_suiv
    morceaux.append((bout(sortie, pb, [zb]), [zb]))
    return morceaux


def trace(de: str, a: str, chemin: str, ligne: dict | None = None) -> list[tuple]:
    """Points successifs du trajet d'un fil (sans doublons)."""
    pts: list[tuple] = []
    for morceau, _ in trace_detaille(de, a, chemin, ligne):
        for p in morceau:
            if not pts or math.dist(pts[-1], p) > 0.01:
                pts.append(p)
    return pts


def adoucir(pts: list[tuple], rayon: float) -> list:
    """Pour le DESSIN seulement (24/12, « on dirait de la plomberie ») : chaque angle droit devient un
    arc. Renvoie des tronçons : (p, q) droit, (p, milieu, q) arc."""
    sortie, cur = [], tuple(pts[0])
    for k in range(1, len(pts) - 1):
        a, b, c = pts[k - 1], pts[k], pts[k + 1]
        la, lc = math.dist(a, b), math.dist(b, c)
        r = min(rayon, la * 0.49, lc * 0.49)
        e = tuple(b[i] + (a[i] - b[i]) * r / la for i in range(3))
        s = tuple(b[i] + (c[i] - b[i]) * r / lc for i in range(3))
        cosinus = sum((a[i] - b[i]) * (c[i] - b[i]) for i in range(3)) / la / lc
        if r < 0.5 or abs(cosinus) > 0.985:             # tout droit, demi-tour, ou coin minuscule
            sortie.append((cur, b))
            cur = b
            continue
        # milieu de l'arc tangent aux deux côtés, sur la bissectrice
        demi = math.acos(cosinus) / 2
        m = tuple((e[i] + s[i]) / 2 for i in range(3))
        lb = math.dist(b, m)
        dist_mil = r / math.cos(demi) - r * math.tan(demi)
        sortie += [(cur, e), (e, tuple(b[i] + (m[i] - b[i]) * dist_mil / lb for i in range(3)), s)]
        cur = s
    sortie.append((cur, tuple(pts[-1])))
    return [t for t in sortie if math.dist(t[0], t[-1]) > 0.3]


def trace_dessin(de: str, a: str, chemin: str, ligne: dict, rang: int) -> list:
    """Le trajet de `trace`, décalé selon son rang pour que les fils d'un faisceau se voient côte à
    côte au lieu de se superposer ; les deux bouts restent sur leur borne. Coins arrondis."""
    pts = trace(de, a, chemin, ligne)
    u, v = 4.5 * (rang % 4 - 1.5), 4.5 * (rang // 4 % 3 - 1)
    dec = (u, v, (u - v) / 2)
    pts = [p if k in (0, len(pts) - 1) else tuple(p[i] + dec[i] for i in range(3)) for k, p in enumerate(pts)]
    return adoucir(pts, 30 if ligne["section_mm2"] in ("4", "6") else 20)


def rangs_dessin(lignes: list[dict]) -> dict[str, int]:
    """Rang de chaque fil parmi ceux qui empruntent le même premier chemin."""
    vus, sortie = {}, {}
    for ligne in lignes:
        cle = (codes(ligne["chemin"]) or [ligne["repere"]])[0]
        sortie[ligne["repere"]] = vus[cle] = vus.get(cle, -1) + 1
    return sortie


def colliers(code: str, pas: float = 60) -> list[dict]:
    """Serre-câbles d'un chemin sans goulotte, un tous les 60 mm : centre et taille d'un anneau plat."""
    sortie, pts = [], CHEMINS[code]["points"]
    if CHEMINS[code].get("souple"):       # gaine de charnière : tenue sur le pan fixe ; l'autre bout l'est par la porte
        return [{"centre": pts[0], "taille": (4, 20, 20)}]
    for p, q in zip(pts, pts[1:]):
        d = math.dist(p, q)
        if d < 30:
            continue
        n = max(1, round(d / pas))
        axe = max(range(3), key=lambda i: abs(q[i] - p[i]))
        for k in range(n):
            t = (k + 0.5) / n
            sortie.append({"centre": tuple(p[i] + (q[i] - p[i]) * t for i in range(3)),
                           "taille": tuple(4 if i == axe else 20 for i in range(3))})
    return sortie


def chemin_mm(de: str, a: str, chemin: str, ligne: dict | None = None) -> float:
    pts = trace(de, a, chemin, ligne)
    return sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))


def longueur_coupe_cm(mm: float) -> int:
    cm = mm / 10 * MARGE_RELATIVE + MARGE_CM
    return int(math.ceil(cm / PAS_CM) * PAS_CM)


def main() -> int:
    ecrire = "--ecrire" in sys.argv[1:]
    with CAHIER.open(encoding="utf-8", newline="") as f:
        lecteur = csv.DictReader(f, delimiter=";")
        champs = lecteur.fieldnames
        lignes = list(lecteur)
    total, remplis, sans = 0, 0, []
    for ligne in lignes:
        codes(ligne["chemin"])            # un code inconnu arrête tout, même sur une ligne non tracée
        de, a = localiser(ligne["de"]), localiser(ligne["a"])
        if de is None or a is None:
            sans.append(ligne["repere"])
            continue
        if ligne["statut"] not in A_COUPER:
            continue
        mm = chemin_mm(de, a, ligne["chemin"], ligne)
        cm = longueur_coupe_cm(mm)
        deja = ligne["longueur_cm"].strip()
        garde = ligne["repere"] in MESUREES
        print(f"{ligne['repere']:4} {mm/10:6.0f} cm de chemin → coupe {cm:4d} cm"
              f"{'   (mesuré ' + deja + ' cm, gardé)' if garde else ''}   {ligne['de'][:30]} → {ligne['a'][:30]}")
        if not garde:
            total += cm
            if ecrire:
                ligne["longueur_cm"] = str(cm)
                remplis += 1
    print(f"\nSans place connue (pas de longueur) : {', '.join(sans)}")
    print(f"Total à couper (fils sans longueur) : {total / 100:.1f} m")
    if ecrire:
        with CAHIER.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=champs, delimiter=";", lineterminator="\n")
            w.writeheader()
            w.writerows(lignes)
        print(f"{remplis} longueur(s) écrite(s) dans {CAHIER.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
