#!/usr/bin/env python3
"""Génère schema-alim.svg : la distribution d'énergie de Didier, câble par câble.

Section, fusible et tension viennent de cahier-cablage.csv : le schéma ne recopie aucun
chiffre, il ne peut donc pas s'écarter du cahier. Le script refuse de produire le fichier
si une ligne de puissance ou de masse du cahier n'est pas dessinée.

Trait plein = ligne du cahier. Pointillé = câble ABSENT du cahier, proposé le 07/11, rien
n'est tranché. Couleurs : celles du cahier (étude intérieur §5), le jaune assombri pour
rester lisible sur fond blanc.

Usage : python3 schema_alim.py   (écrit schema-alim.svg à côté du cahier)
"""
import csv
from html import escape
from pathlib import Path

ICI = Path(__file__).parent
LIGNES = {l["repere"]: l for l in csv.DictReader(
    (ICI / "cahier-cablage.csv").open(encoding="utf-8"), delimiter=";")}
COULEUR = {"24V": "#c00000", "24V_MOT": "#e07000", "12V": "#a08a00",
           "12V_AUDIO": "#7a2fb0", "12V_SECU": "#c07a00", "230V": "#6b4f2a", "5V": "#1f5fd0", "": "#000000"}
LARGEUR, HAUTEUR = 1870, 1910
svg, dessines = [], set()


def texte(x, y, t, taille=13, ancre="start", gras=False, couleur="#000"):
    svg.append(f'<text x="{x}" y="{y}" font-size="{taille}" text-anchor="{ancre}" fill="{couleur}"'
               f'{" font-weight=\"bold\"" if gras else ""}>{escape(t)}</text>')


def boite(x, y, l, h, lignes, fond="#f2f2f2"):
    svg.append(f'<rect x="{x}" y="{y}" width="{l}" height="{h}" rx="4" fill="{fond}" stroke="#444"/>')
    y0 = y + h / 2 - (len(lignes) - 1) * 8 + 4
    for i, t in enumerate(lignes):
        texte(x + l / 2, y0 + i * 16, t, 13, "middle", gras=(i == 0))


def trait(points, couleur, epaisseur=2.5, pointille=False):
    p = " ".join(f"{x},{y}" for x, y in points)
    d = ' stroke-dasharray="9 6"' if pointille else ""
    svg.append(f'<polyline points="{p}" fill="none" stroke="{couleur}" stroke-width="{epaisseur}"{d}/>')


def fusible(x, y, calibre, couleur):
    svg.append(f'<rect x="{x - 21}" y="{y - 10}" width="42" height="20" fill="#fff" stroke="{couleur}" stroke-width="2"/>')
    texte(x, y + 5, f"{calibre} A", 12, "middle", True)


def etiquette(rep):
    """« P10 · 1,5 mm² · 5 A » : tout vient du cahier."""
    l = LIGNES[rep]
    dessines.add(rep)
    morceaux = [rep, f"{l['section_mm2'].replace('.', ',')} mm²"]
    if l["fusible_A"]:
        morceaux.append(f"{l['fusible_A'].replace('.', ',')} A")
    return " · ".join(morceaux)


def cable(rep, points, x_txt=None, y_txt=None):
    """Un câble du cahier, étiqueté par défaut au-dessus de son premier segment."""
    couleur = COULEUR[LIGNES[rep]["tension"]]
    trait(points, couleur, 3 if LIGNES[rep]["section_mm2"] in ("4", "6") else 2.5)
    x = x_txt if x_txt is not None else points[0][0] + 6
    y = y_txt if y_txt is not None else points[0][1] - 6
    texte(x, y, etiquette(rep), 12, couleur=couleur)
    return couleur


def zone(x, y, l, h, nom):
    svg.append(f'<rect x="{x}" y="{y}" width="{l}" height="{h}" rx="8" fill="#fafaf4" stroke="#bbb" stroke-dasharray="3 4"/>')
    texte(x + 10, y + 19, nom, 13, gras=True, couleur="#666")


# --- En-tête et légende
texte(30, 34, "Didier : distribution d'énergie, câble par câble (un seul point de distribution, 03/12/2026)", 22, gras=True)
texte(30, 56, "Chaque convertisseur monte UN câble à la boîte de distribution ; tous les départs en partent, "
              "un fusible par départ.  Trait plein : ligne du cahier (repère · section · fusible).  "
              "Pointillé : absent du cahier, proposé.", 13)
x = 30
for nom, cle in (("24 V permanent", "24V"), ("24 V moteurs", "24V_MOT"), ("12 V contrôle", "12V"),
                 ("12 V sécurité", "12V_SECU"), ("12 V audio", "12V_AUDIO"), ("5 V", "5V"),
                 ("230 V", "230V"), ("masse", "")):
    trait([(x, 76), (x + 34, 76)], COULEUR[cle], 4)
    texte(x + 40, 81, nom, 13)
    x += 150

# --- Partie 1 : le côté plus, en trois colonnes
texte(30, 112, "1. Le côté plus", 18, gras=True)
BP, BM = 260, 580          # barre 24 V permanente de la caisse, barre 24 V moteurs
CONV_X, CONV_L = 460, 130  # convertisseurs, dans la caisse
RX = 850                   # rails de la boîte de distribution
CH_X, CH_L = 1240, 230     # charges alimentées par la boîte
SC_X, SC_L = 1650, 180     # charges alimentées par une carte
zone(20, 120, 585, 1095, "CAISSE")
zone(620, 470, 585, 745, "BOÎTE DE DISTRIBUTION (bas du torse)")
zone(1220, 120, 630, 1095, "CHARGES")

# Pack, charge, fusible général : en colonne à gauche de la barre
boite(30, 200, 120, 40, ["Prise de charge", "24 V, à l'arrière"])   # chargeur dehors (David, 28/12)
cable("P16", [(150, 220), (184, 220)], 98, 262)
fusible(205, 220, LIGNES["P16"]["fusible_A"], COULEUR["24V"])
trait([(226, 220), (BP, 220)], COULEUR["24V"])
boite(30, 290, 120, 60, ["Pack 24 V", "+ BMS"], "#ffe9e9")
cable("P01", [(90, 350), (90, 400)], 98, 380)
fusible(90, 410, 40, COULEUR["24V"])
cable("P02", [(90, 420), (90, 450), (BP, 450)], 98, 444)
trait([(BP, 150), (BP, 1030)], COULEUR["24V"], 7)
texte(BP + 8, 1050, "Barre 24 V permanente (caisse)", 12, "middle", True)

# Arrêt d'urgence et 24 V moteurs : ne passent pas par la boîte
boite(330, 155, 110, 50, ["Relais 40 A", "arrêt d'urgence"], "#ffe9e9")
cable("P03", [(BP, 180), (330, 180)], 266, 148)
trait([(BM, 150), (BM, 435)], COULEUR["24V_MOT"], 7)
texte(BM, 144, "Barre 24 V moteurs", 12, "middle", True)
cable("P04", [(440, 180), (BM, 180)], 446)
CHARGES_M = (("P05", "SmartDrive40 gauche"), ("P06", "SmartDrive40 droit"), ("P07", "ASME bras gauche"),
             ("P08", "ASME bras droit"), ("P09", "ASME cou (bouche)"))
for i, (rep, nom) in enumerate(CHARGES_M):
    y = 172 + i * 60
    fusible(BM + 50, y, LIGNES[rep]["fusible_A"].replace(".", ","), COULEUR["24V_MOT"])
    trait([(BM, y), (BM + 29, y)], COULEUR["24V_MOT"])
    cable(rep, [(BM + 71, y), (CH_X, y)], BM + 78)
    boite(CH_X, y - 21, CH_L, 42, [nom])
    if rep in ("P05", "P06"):              # sorties M+/M− vers les moteurs de roue (P38/P39)
        sortie = "P38" if rep == "P05" else "P39"
        cable(sortie, [(CH_X + CH_L, y), (SC_X, y)], CH_X + CH_L + 6)
        boite(SC_X, y - 21, SC_L, 42, ["Moteur roue " + ("G" if rep == "P05" else "D")])
texte(BM + 78, 458, "24 V moteurs : après le relais, ne passe pas par la boîte", 12,
      couleur=COULEUR["24V_MOT"])

# Les convertisseurs, dans la caisse : fil court depuis la barre, un câble monte à la boîte
CONVERTISSEURS = (("P12", "P17", ["SD-50B-12", "contrôle, 4,2 A"], "#fff7d6", 615, 140, 685),
                  ("P10", "P19", ["SD-50B-5 n°2", "contrôle"], "#e8f0ff", 775, 40, 795),
                  ("P11", "P41", ["SD-50B-5 n°1", "vision"], "#e8f0ff", 865, 40, 885),
                  ("P13", "P42", ["SD-150B-12", "audio, à acheter"], "#f1e6fa", 945, 140, 1015))
for entree, sortie, nom, fond, y, h, y_in in CONVERTISSEURS:
    fusible(BP + 40, y_in, LIGNES[entree]["fusible_A"], COULEUR["24V"])
    trait([(BP, y_in), (BP + 19, y_in)], COULEUR["24V"])
    cable(entree, [(BP + 61, y_in), (CONV_X, y_in)], BP + 67)
    boite(CONV_X, y, CONV_L, h, nom, fond)


def rail(nom, couleur, y_haut, y_bas):
    """Un rail de la boîte : barre verticale, son nom au-dessus."""
    trait([(RX, y_haut - 12), (RX, y_bas + 12)], couleur, 7)
    texte(RX, y_haut - 18, nom, 12, "middle", True, couleur)


def depart(rep, y, x_fin=CH_X):
    """Un départ fusiblé du rail : fusible, puis le câble vers la charge."""
    couleur = COULEUR[LIGNES[rep]["tension"]]
    fusible(RX + 50, y, LIGNES[rep]["fusible_A"].replace(".", ","), couleur)
    trait([(RX, y), (RX + 29, y)], couleur)
    cable(rep, [(RX + 71, y), (x_fin, y)], RX + 78)


# Rail 24 V : arrive de la barre de la caisse (P40)
rail("rail 24 V", COULEUR["24V"], 520, 575)
cable("P40", [(BP, 520), (RX, 520)], BP + 6)
depart("P14", 520)
boite(CH_X, 500, CH_L, 40, ["Routeur RUT955"])
# P37 = rail → porte-fusible 1 A (fusible amont de la carte) ; P15 en part vers la carte
cable("P37", [(RX, 575), (1039, 575)], RX + 6)
fusible(1060, 575, LIGNES["P37"]["fusible_A"], COULEUR["24V"])
cable("P15", [(1081, 575), (CH_X, 575)], 1088)

# Rail 12 V contrôle : derrière le fusible amont 10 A, dans la boîte
fusible(780, 635, LIGNES["P17"]["fusible_A"], COULEUR["12V"])
cable("P17", [(CONV_X + CONV_L, 635), (759, 635)], CONV_X + CONV_L + 6)
trait([(801, 635), (RX, 635)], COULEUR["12V"])
rail("rail 12 V contrôle", COULEUR["12V"], 635, 735)
cable("P18", [(RX, 635), (CH_X, 635)], RX + 78)   # départ direct : son fusible est l'amont 10 A
depart("P25", 685)
depart("P36", 735)                                # départ dédié de la boucle d'arrêt (12V-SECU)

# Rail 5 V contrôle : derrière le fusible amont 10 A
fusible(780, 795, LIGNES["P19"]["fusible_A"], COULEUR["5V"])
cable("P19", [(CONV_X + CONV_L, 795), (759, 795)], CONV_X + CONV_L + 6)
trait([(801, 795), (RX, 795)], COULEUR["5V"])
rail("rail 5 V contrôle", COULEUR["5V"], 795, 795)
cable("P20", [(RX, 795), (CH_X, 795)], RX + 78)   # départ direct : son fusible est l'amont 10 A

boite(CH_X, 555, CH_L, 280, ["Carte Puissance", "J20 : 24V_IN, +12V ×2, +5V", "J21 12V-SECU", "J28 VSERVO-IN-EXT"],
      "#e7f5e7")
RETOURS_CARTE = {"P22": "G21", "P26": "G23", "P27": "G24"}   # J26, J29, J25 : GND de la carte, à côté du +
for rep, nom, y in (("P22", "Pi 4", 575), ("P23", "Ruban LED bas", 625), ("P24", "Ruban LED yeux", 675),
                    ("P26", "Carte Moteurs V+ (yeux)", 725), ("P27", "Carte Odométrie J5", 775)):
    cable(rep, [(CH_X + CH_L, y), (SC_X, y)], CH_X + CH_L + 6)
    boite(SC_X, y - 20, SC_L, 40, [nom])
    retour = RETOURS_CARTE.get(rep)        # le retour appairé, tracé 10 px sous son plus
    if retour:
        cable(retour, [(CH_X + CH_L, y + 10), (SC_X, y + 10)], CH_X + CH_L + 6, y + 23)
trait([(CH_X + CH_L, 815), (SC_X, 815)], COULEUR["24V"])
texte(CH_X + CH_L + 6, 829, "J32, sous F5 de la carte", 12, couleur=COULEUR["24V"])
boite(SC_X, 795, SC_L, 40, ["Mini-voltmètre"])

# Rail 5 V vision
rail("rail 5 V vision", COULEUR["5V"], 885, 885)
cable("P41", [(CONV_X + CONV_L, 885), (RX, 885)], CONV_X + CONV_L + 6)
depart("P21", 885)
boite(CH_X, 865, CH_L, 40, ["Pi 5 (USB-C)"])

# Rail 12 V audio, séparé des autres 12 V
rail("rail 12 V audio (séparé)", COULEUR["12V_AUDIO"], 965, 1180)
cable("P42", [(CONV_X + CONV_L, 965), (RX, 965)], CONV_X + CONV_L + 6)
depart("P28", 965)
boite(CH_X, 945, CH_L, 40, ["Ampli Focal (+12 V, REM)"])
depart("P29", 1045)
boite(CH_X, 1000, CH_L, 90, ["Carte Audio", "J1, J7, J8"], "#e7f5e7")
# Bobine du relais klaxon (K3) et BLX4 : chacun reçoit son plus et son retour appairé (G28 sous
# P31, G29 sous P32)
for plus, retour, y, nom, y_boite in (("P31", "G28", 1015, "Relais klaxon, bobine", 1005), ("P32", "G29", 1060, "Récepteur Shure BLX4", 1050)):
    cable(plus, [(CH_X + CH_L, y), (SC_X, y)], CH_X + CH_L + 6)
    cable(retour, [(CH_X + CH_L, y + 20), (SC_X, y + 20)], CH_X + CH_L + 6, y + 14)
    boite(SC_X, y_boite, SC_L, 40, [nom])
depart("P30", 1130)
boite(CH_X, 1110, CH_L, 40, ["TC Helicon VoiceTone C1"])
# Klaxon (19/12) : son courant part du rail par son propre fusible, passe le contact 30 → 87 du
# relais externe, et ne traverse plus la carte Audio ; son retour G32 va direct à la barre − audio
depart("P43", 1180)
boite(CH_X, 1160, CH_L, 40, ["Relais klaxon, contact 30 → 87"])
cable("P44", [(CH_X + CH_L, 1180), (SC_X, 1180)], CH_X + CH_L + 6)
boite(SC_X, 1160, SC_L, 40, ["Klaxon"])

# --- Partie 2 : les retours de masse
# Domaine pack : pack − → barre − de la caisse → UN câble (G10) vers l'étoile de la boîte ;
# les moteurs, les ASME et les entrées des convertisseurs en dérivent. Domaine contrôle et
# charges du torse : l'étoile, qui les alimente directement.
Y0 = 1240
texte(30, Y0, "2. Les retours de masse", 18, gras=True)
E = Y0 + 150                                  # hauteur de l'étoile
trait([(330, E), (1640, E)], "#000", 10)
texte(335, E + 26, "Barre de masse en étoile (boîte de distribution)", 14, gras=True)
HAUT = (("G02", "SD-50B-5 n°2 sortie −", 340), ("G03", "SD-50B-12 sortie −", 540),
        ("G04", "SD-50B-5 n°1 sortie −", 760), ("G07", "Carte Puissance J20 GND ×2", 1180))
for rep, nom, x in HAUT:
    boite(x, Y0 + 30, 190, 44, [nom])
    cable(rep, [(x + 95, Y0 + 74), (x + 95, E)], x + 102, Y0 + 100)
texte(435, Y0 + 24, "domaine contrôle", 12, couleur="#666")
texte(855, Y0 + 24, "domaine vision", 12, couleur="#666")


def barre_moins(x1, x2, y, nom, x_nom):
    """Une barre « − » : trait noir épais, son nom juste au-dessus."""
    trait([(x1, y), (x2, y)], "#000", 8)
    texte(x_nom, y - 15, nom, 12, "middle", True)


def descente(rep, x, y_barre, y_boite, lignes, haut=False, l=140):
    """Un câble de masse entre une barre et sa boîte, étiqueté à côté du trait."""
    cable(rep, [(x, y_barre), (x, y_boite)], x + 6, y_barre + 40)
    boite(x - l / 2, y_boite, l, 44, lignes)


# Charges du torse, alimentées en − depuis l'étoile (une branche par charge)
for rep, x, lignes in (("G18", 1075, ["Routeur RUT955", "fiche verte −"]), ("G20", 1245, ["Pi 5 (USB-C)", "−"]),
                       ("G22", 1415, ["Carte Puissance", "J28 GND"]), ("G30", 1585, ["Carte Puissance", "J21 GND"])):
    descente(rep, x, E, E + 70, lignes, l=150)

# Barre − de la caisse : reçoit le pack, donne les entrées − des convertisseurs, UN câble vers l'étoile
BC = E + 150
barre_moins(300, 900, BC, "Barre 24 V permanente (caisse) −", 590)
boite(40, BC - 28, 150, 56, ["Pack −", "sortie BMS"], "#ffe9e9")
cable("G01", [(190, BC), (300, BC)], 196, BC - 6)
boite(40, BC + 50, 150, 50, ["Prise de charge", "−"])
cable("G19", [(312, BC), (312, BC + 75), (190, BC + 75)], 196, BC + 69)
cable("G10", [(780, BC), (780, E)], 786, E + 100)
for rep, x, lignes in (("G14", 400, ["SD-50B-5 n°2", "entrée −"]), ("G15", 550, ["SD-50B-5 n°1", "entrée −"]),
                       ("G16", 700, ["SD-50B-12", "entrée −"]), ("G17", 850, ["SD-150B-12", "entrée −"])):
    descente(rep, x, BC, BC + 90, lignes)
# Pont entre les bornes 2 (entrée −) et 3 (FG, boîtier métallique) de chaque convertisseur
for rep, x in (("G33", 400), ("G34", 550), ("G35", 700), ("G36", 850)):
    cable(rep, [(x - 25, BC + 134), (x - 25, BC + 148), (x + 25, BC + 148), (x + 25, BC + 134)], x + 30, BC + 147)
texte(335, BC + 178, "G33 à G36 : pont court entrée − / FG (boîtier) sur le bornier ; jamais vers un − de sortie", 12, couleur="#666")
texte(335, BC + 162, "entrées isolées des sorties : pas de boucle avec G02 à G05", 12, couleur="#666")

# Barre − des moteurs : reliée au plus court à la barre − de la caisse (le relais ne coupe pas le −)
barre_moins(1000, 1700, BC, "Barre 24 V moteurs −", 1350)
cable("G09", [(900, BC), (1000, BC)], 904, BC - 6)
for rep, x, lignes in (("G06", 1070, ["SmartDrive40", "gauche, B−"]), ("G08", 1220, ["SmartDrive40", "droit, B−"]),
                       ("G11", 1370, ["ASME bras gauche", "−"]), ("G12", 1520, ["ASME bras droit", "−"]),
                       ("G13", 1670, ["ASME cou", "(tambour bouche) −"])):
    descente(rep, x, BC, BC + 90, lignes)

# Rail 12 V audio : sa barre − reçoit le − du SD-150B-12 (G05, à côté du + P42), alimente les
# trois charges audio et rejoint l'étoile par UN fil, G31 (§12.6 point 4). Tracé de G31 par la
# droite, sous les barres de la caisse, pour ne croiser aucun autre câble.
BA = E + 370
barre_moins(330, 910, BA, "Barre − du rail 12 V audio (boîte)", 620)
boite(40, BA - 28, 150, 56, ["SD-150B-12", "sortie −"])
cable("G05", [(190, BA), (330, BA)], 196, BA - 6)
for rep, x, lignes in (("G25", 400, ["Ampli Focal", "−"]), ("G26", 550, ["Carte Audio", "J1 GND"]),
                       ("G27", 700, ["TC Helicon", "VoiceTone C1 −"]), ("G32", 850, ["Klaxon −", "(direct)"])):
    descente(rep, x, BA, BA + 70, lignes)
cable("G31", [(910, BA), (1780, BA), (1780, E), (1640, E)], 1700, BA - 6)
texte(1000, BA - 8, "domaine audio : un seul fil vers l'étoile", 12, couleur="#666")

# Le schéma n'a pas le droit d'oublier une ligne du cahier.
attendues = {r for r, l in LIGNES.items() if l["famille"] in ("puissance", "masse")}
manquantes = attendues - dessines
assert not manquantes, f"lignes du cahier non dessinées : {sorted(manquantes)}"

(ICI / "schema-alim.svg").write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{LARGEUR}" height="{HAUTEUR}" '
    f'viewBox="0 0 {LARGEUR} {HAUTEUR}" font-family="sans-serif">'
    f'<title>Didier : distribution d\'énergie, câble par câble</title>'
    f'<rect width="{LARGEUR}" height="{HAUTEUR}" fill="#fff"/>' + "".join(svg) + "</svg>\n",
    encoding="utf-8")
print(f"schema-alim.svg : {len(dessines)} lignes du cahier dessinées")
