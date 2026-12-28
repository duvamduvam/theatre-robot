#!/usr/bin/env python3
"""Plan 3D du nouvel agencement intérieur de Didier (demande de David, 21/11).

Génère `agencement-3d/agencement.scad` (à ouvrir dans OpenSCAD pour tourner autour) et quatre
rendus PNG. UNE SEULE SOURCE : les points et les trajets de `longueurs.py` — le dessin montre
exactement ce qui a servi à calculer les longueurs du cahier. Un appareil déplacé là-bas bouge
ici au prochain lancement.

Ce plan est un plan d'IMPLANTATION, pas une maquette : les appareils sont des boîtes aux
dimensions connues (mesurées ou fiche) ou approchées (marquées ≈ dans TAILLES), placées aux
points du modèle. Les roues et la tête sont schématiques.

Usage : python3 agencement_3d.py           → .scad + PNG (OpenSCAD requis)
        python3 agencement_3d.py --scad    → .scad seulement
"""
from __future__ import annotations

import csv
import math
import subprocess
import sys
from pathlib import Path

import longueurs as L

ICI = Path(__file__).parent
SORTIE = ICI.parent / "agencement-3d"

# Dimensions des boîtes : dans longueurs.py (elles servent aussi à l'abord des fils).
TAILLES = L.TAILLES

NOMS = {
    "pack": "Pack", "smartdrive_g": "SD40", "moteur_g": "Moteur G", "moteur_d": "Moteur D", "reducteur_g": "Red. G", "reducteur_d": "Red. D",
    "conv_150": "SD-150", "conv_12v": "SD50 12V", "conv_5v_ctrl": "SD50 5V",
    "conv_5v_vision": "SD50 5V vis", "routeur": "Routeur", "antennes": "Antennes 4G/Wi-Fi", "barre_caisse": "Barre 24V caisse", "dist_audio": "Boite audio", "chargeur": "Chargeur (range)", "prise_charge": "Prise de charge", "boite_distribution": "Distribution",
    "servo_bras_g": "Servo bras G", "servo_bras_d": "Servo bras D", "hp": "HP central",
    "puissance": "Puissance", "securite": "Securite", "moteurs": "Moteurs", "audio": "Audio",
    "pi4": "Pi 4", "pi5": "Pi 5", "odometrie": "Odometrie", "voicetone": "VoiceTone", "blx4": "BLX4",
    "ampli": "Ampli", "mixette": "Mixette", "lidar": "Lidar", "armement": "Armement",
    "coup_de_poing": "Coup-de-poing", "klaxon": "Klaxon", "relais_klaxon": "Relais klaxon", "relais": "Relais 40A",
    "fusible_general": "Fus. 40A",
}
COULEURS_PIECE = {"chargeur": "#0b6fd6", "prise_charge": "#f1c40f",
                  "conv_12v": "#e67e22", "conv_150": "#e67e22"}   # les deux convertisseurs 12 V   # sinon gris sur gris (David, 24/12)

COULEURS_BOITE = {
    "pack": "#c0392b", "moteur": "#34495e", "conv": "#7f8c8d", "carte": "#27ae60", "pi": "#16a085",
    "audio": "#8e44ad", "secu": "#e67e22", "autre": "#95a5a6",
}
COULEURS_FIL = {"puissance": "#d62728", "logique": "#1f77b4", "audio": "#9467bd", "masse": "#222222"}
# vissé sur la porte audio : s'en va avec elle quand on l'ouvre
SUR_LA_PORTE = {"ampli", "mixette", "isolateur", "hp"}
# rails PETG des étages : sur les seuls pans latéraux (etage.scad : RAIL_LONG = 124, à 3 du pan diagonal)
RAIL_X = (-65, 59)


def COULEUR_CHEMIN(code: str) -> str:
    """Puissance et commande à droite en rouge, données et audio à gauche en bleu, le reste gris."""
    if code in ("COL-P", "COL-C", "MONT-D", "LIS-D320", "LIS-D430", "TETE-D") or code.startswith("CAI-"):
        return "#c0392b"
    if code in ("COL-D", "LIS-G320", "LIS-G430", "MONT-G", "TETE-G", "CHARN-B", "CHARN-H", "PORTE-B", "PORTE-H", "DOS"):
        return "#2e86c1"
    return "#7f8c8d"


def famille_boite(nom: str) -> str:
    if nom == "pack":
        return "pack"
    if nom.startswith(("moteur_", "reducteur_")):
        return "moteur"
    if nom.startswith("conv") or nom.startswith("smartdrive") or nom in ("relais", "fusible_general",
                                                                          "barre_moteurs", "boite_distribution"):
        return "conv"
    if nom in ("puissance", "securite", "moteurs", "audio", "odometrie"):
        return "carte"
    if nom.startswith("pi"):
        return "pi"
    if nom in ("voicetone", "blx4", "ampli", "mixette", "isolateur", "klaxon", "relais_klaxon", "hp"):
        return "audio"
    if nom in ("armement", "coup_de_poing", "lidar"):
        return "secu"
    return "autre"


def scad() -> str:
    o = ["// GÉNÉRÉ par docs/hardware/cablage/agencement_3d.py — ne pas éditer à la main.",
         "// Repère : origine = centre du torse au HAUT DU CADRE, x vers la porte (avant, roues),",
         "// y vers la gauche du robot, z vers le haut. Mesures de David du 08 au 21/11.",
         "$fn = 32;",
         "MONTRER_TORSE = true;   // false pour voir l'intérieur sans les pans",
         "MONTRER_PORTE = false;  // true = porte audio fermée (bleutée) ; false = ouverte",
         "EQUIPEMENT_PORTE = true; // false = sans ce qui est vissé sur la porte (vue porte ouverte : la porte l'emporte)",
         "MONTRER_FILS = true;",
         "ZMAX = 2000;            // ne montre que ce qui est sous cette hauteur (vue de la caisse)",
         "ETIQ_ROT = [90, 0, 90]; // orientation des étiquettes (face à la porte par défaut)",
         "",
         "module boite(c, t, col, a=1) if (c[2] <= ZMAX) color(col, a) translate([c[0]-t[0]/2, c[1]-t[1]/2, c[2]-t[2]/2]) cube(t);",
         "module fil(a, b, r, col) if (max(a[2], b[2]) <= ZMAX) color(col) hull() { translate(a) sphere(r, $fn = 8); translate(b) sphere(r, $fn = 8); }",
         "module etiquette(p, t) if (p[2] <= ZMAX + 20) color(\"#000\") translate(p) rotate(ETIQ_ROT) linear_extrude(1)"
         " text(t, size = 16, halign = \"center\");",
         ""]
    # caisse métallique 400 × 400 × 150, ouverte sur le torse. PAS de difference() : dans la
    # fenêtre d'OpenSCAD, les faces creusées perdent couleur et transparence et cachent tout
    # (vu par David le 21/11). Chaque paroi est une pièce à part.
    o += ["// caisse métallique (tôle larmée), ouverte dessus : fond + 4 parois séparées",
          "color(\"#b03a2e\", 0.25) {",
          "  translate([-200, -200, -153]) cube([400, 400, 3]);",
          "  for (s = [-1, 1]) translate([-200, s > 0 ? 197 : -200, -150]) cube([400, 3, 150]);",
          "  for (s = [-1, 1]) translate([s > 0 ? 197 : -200, -197, -150]) cube([3, 394, 150]);",
          "}",
          "color(\"#222\") for (z = [-150, -3]) { for (s = [-1, 1]) translate([-203, s > 0 ? 197 : -203, z]) cube([406, 6, 3]);"
          " for (s = [-1, 1]) translate([s > 0 ? 197 : -203, -197, z]) cube([6, 394, 3]); }"]
    o += ["color(\"#b03a2e\", 0.3) translate([0, 0, -3]) linear_extrude(3) polygon(["
          + ", ".join(f"[{x:.1f}, {y:.1f}]" for x, y in TOLE_AVANT) + "]);  // tôle du dessus, avant"]
    # trois roues identiques Ø 230 et le sol, penché dans ce repère (28/12 : 180 devant, 80 derrière)
    (xe, ze), (xf, zf), (xs, zs) = L.ESSIEU, L.ROUE_FOLLE, L.depuis_le_sol(-275, 0)
    o += ["// trois roues Ø 230 : motrices à l'avant, folle à l'arrière ; caisse à 180 du sol devant, 80 derrière (David 28/12)",
          f"for (s = [-1, 1]) color(\"#333\") translate([{xe:.1f}, s * {L.VOIE / 2}, {ze:.1f}]) rotate([90, 0, 0])"
          f" cylinder(r = {L.ROUE_R}, h = 50, center = true);",
          f"color(\"#333\") translate([{xf:.1f}, 0, {zf:.1f}]) rotate([90, 0, 0]) cylinder(r = {L.ROUE_R}, h = 50, center = true);",
          f"color(\"#999\", 0.35) translate([{xs:.1f}, 0, {zs:.1f}]) rotate([0, {math.degrees(L.PENTE):.2f}, 0])"
          " translate([-450, -400, -2]) cube([900, 800, 2]);  // sol"]
    # torse octogonal : 8 pans de sapin 18 mm posés un par un (pas de difference(), voir la
    # caisse) ; intérieur 320 entre pans, 560 de haut ; porte = les 3 pans avant (0°, ±45°)
    larg_pan = 2 * 178 * math.tan(math.radians(22.5))      # 147,5 ≈ 145 mesurés à l'extérieur
    o += ["// torse octogonal en sapin 18 mm (320 entre pans, 560 de haut) ; porte = les 3 pans avant",
          "module pan(a) rotate([0, 0, a]) translate([160, -" + f"{larg_pan/2:.1f}" + ", 0]) cube([18, " + f"{larg_pan:.1f}" + ", 560]);",
          "if (MONTRER_TORSE) {",
          "  for (a = [90, 135, 180, 225, 270]) color(\"#d4a373\", 0.25) pan(a);",
          "  if (MONTRER_PORTE) for (a = [-45, 0, 45]) color(\"#5dade2\", 0.2) pan(a);",
          "}",
          "if (ZMAX > 560) color(\"#d4a373\", 0.35) translate([0, 0, 560]) rotate([0, 0, 22.5])"
          f" cylinder(r = {178 / math.cos(math.radians(22.5)):.1f}, h = 18, $fn = 8);  // tablette"]
    # étages plexi coulissants à 320 et 430 : 318 de large, 5 mm, reculés de 30 le long des pans
    # diagonaux arrière (étude §12.1 point 3 : deux cheminées pour les colonnes)
    contour = "[" + ",".join(f"[{x:.1f},{y:.1f}]" for x, y in L.ETAGE_CONTOUR) + "]"
    o += ["// étages en PMMA 5 mm à 320 et 430, coulissants vers la porte, reculés de 30 le long des pans diagonaux",
          f"for (z = [320, 430]) if (z <= ZMAX) color(\"#aee6ff\", 0.45) translate([0,0,z-5]) linear_extrude(5)"
          f" polygon({contour});",
          "// rails PETG sur les pans latéraux (remplacent les tasseaux 300 et 430) ; tasseau à 30 gardé",
          f"for (z = [320, 430], s = [-1, 1]) if (z <= ZMAX) color(\"#f39c12\") translate([{RAIL_X[0]}, s*155-4, z-12]) cube([{RAIL_X[1] - RAIL_X[0]}, 8, 12]);",
          "for (s = [-1, 1]) if (ZMAX >= 30) color(\"#8d6e63\") translate([-114, s*150-10, 20]) cube([176, 20, 20]);"]
    # chemins de câbles nommés (étude §12.3) : goulottes (colonnes) en volume, le reste en trait fin
    o.append("// chemins de câbles (§12.3) : goulottes 25 de section, gaines et attaches en trait fin")
    o.append("module troncon(a, b, c, col) if (min(a[2], b[2]) <= ZMAX) color(col, 0.35)"
             " hull() { translate(a) cube(c, center = true); translate(b) cube(c, center = true); }")
    for code, ch in L.CHEMINS.items():
        c = 25 if ch.get("goulotte") or ch.get("gouttiere") else 6
        col = COULEUR_CHEMIN(code)
        si = "if (EQUIPEMENT_PORTE) " if code.startswith("PORTE-") else ""
        if not ch.get("pan"):             # serre-câbles seulement (24/12) : en trait plein, on le prenait pour un tuyau
            for k in L.colliers(code):
                o.append(f"{si}boite({[round(v, 1) for v in k['centre']]}, {list(k['taille'])}, \"#111\");")
        for p, q in zip(ch["points"], ch["points"][1:]) if ch.get("pan") else []:
            o.append(f"{si}troncon([{p[0]:.1f},{p[1]:.1f},{p[2]:.1f}], [{q[0]:.1f},{q[1]:.1f},{q[2]:.1f}], {c}, \"{col}\");")
        p = ch["points"][0]
        if ch.get("pan"):
            o.append(f"{si}etiquette([{p[0]:.0f}, {p[1]:.0f}, {p[2] + 30:.0f}], \"{code}\");")
    # appareils
    o.append("// appareils (boîtes : dimensions mesurées ou ≈, voir TAILLES dans le générateur)")
    for nom, p in L.PTS.items():
        t = TAILLES.get(nom)
        if not t:
            continue
        col = COULEURS_PIECE.get(nom) or COULEURS_BOITE[famille_boite(nom)]
        si = "if (EQUIPEMENT_PORTE) " if nom in SUR_LA_PORTE else ""
        if nom in L.CONNECTEURS:          # carte : plaque + connecteurs à leur place KiCad (14/12)
            z0 = p[2] - t[2] / 2
            o.append(f"boite([{p[0]}, {p[1]}, {z0 + L.EP_PCB / 2:.1f}], [{t[0]}, {t[1]}, {L.EP_PCB}], \"#1e8449\");")
            for j in L.CONNECTEURS[nom]:
                c = L.connecteur(nom, j)
                tc = (c["long"], c["larg"]) if abs(c["axe"][0]) > 0.5 else (c["larg"], c["long"])
                cc = {"BOR": "#27ae60", "IDC": "#2c3e50", "HDR": "#34495e", "RCA": "#d4ac0d"}[L.CONNECTEURS[nom][j][3]]
                o.append(f"boite([{c['centre'][0]:.1f}, {c['centre'][1]:.1f}, {c['centre'][2]:.1f}], "
                         f"[{tc[0]:.1f}, {tc[1]:.1f}, {c['haut']}], \"{cc}\");")
            for pc in L.pieces_pca() if nom == "moteurs" else []:
                c, tt = pc["centre"], pc["taille"]
                o.append(f"boite([{c[0]:.1f}, {c[1]:.1f}, {c[2]:.1f}], [{tt[0]}, {tt[1]}, {tt[2]}], \"{pc['couleur']}\");")
        elif nom in L.BOITES:             # boîte imprimée : coque + embases, fusibles, cosses à leur place
            o.append(f"boite([{p[0]}, {p[1]}, {p[2]}], [{t[0]}, {t[1]}, {t[2]}], \"#bdc3c7\");")
            for pc in L.pieces_boite(nom):
                c, tt = pc["centre"], pc["taille"]
                o.append(f"boite([{c[0]:.1f}, {c[1]:.1f}, {c[2]:.1f}], [{tt[0]}, {tt[1]}, {tt[2]}], \"{pc['couleur']}\");")
        elif nom in L.ORIENTEES:          # boîte à plat sur un pan diagonal : tournée autour de z, dos au pan
            ep, larg, haut = L.ORIENTEES[nom]["dim"]
            o.append(f"{si}color(\"{col}\") rotate([0, 0, {L.ANGLE_PAN_DROIT}]) translate([{L.U_FACE_PAN - ep:.2f},"
                     f" {L.ORIENTEES[nom]['v'] - larg / 2:.2f}, {p[2] - haut / 2:.1f}]) cube([{ep}, {larg}, {haut}]);")
        else:
            o.append(f"{si}boite([{p[0]}, {p[1]}, {p[2]}], [{t[0]}, {t[1]}, {t[2]}], \"{col}\");")
        if nom in NOMS:
            o.append(f"{si}etiquette([{p[0] + t[0]/2 + 2}, {p[1]}, {p[2] + t[2]/2 + 4}], \"{NOMS[nom]}\");")
    o.append("// supports imprimés")
    for nom, (_, pieces) in L.SUPPORTS.items():
        for c, t in pieces:
            o.append(f"boite([{c[0]}, {c[1]}, {c[2]}], [{t[0]}, {t[1]}, {t[2]}], \"#f39c12\", 0.8);  // {nom}")
    # tête, bras, cou : repères schématiques
    o += ["// hors torse : épaules (480), cou (720), arceau de tête (780) — repères",
          "if (ZMAX > 400) {",
          f"for (s = [-1, 1]) color(\"#444\") translate([0, s*{L.DEMI + 38}, 480]) rotate([90,0,0]) cylinder(r=25, h=40, center=true);",
          "color(\"#444\") translate([0, 0, 720]) cylinder(r = 30, h = 30, center = true);",
          "color(\"#999\", 0.4) translate([0, 0, 780]) rotate([0, 90, 0]) rotate_extrude(angle=180) translate([90,0]) circle(4);", "}"]
    # fils
    o.append("// fils du cahier, le long des trajets qui ont servi au calcul des longueurs")
    o.append("if (MONTRER_FILS) {")
    with L.CAHIER.open(encoding="utf-8", newline="") as f:
        lignes = [ligne for ligne in csv.DictReader(f, delimiter=";") if ligne["statut"] in L.A_COUPER]
        rangs = L.rangs_dessin(lignes)
        for ligne in lignes:
            de, a = L.localiser(ligne["de"]), L.localiser(ligne["a"])
            if de is None or a is None:
                continue
            pts = L.trace(de, a, ligne["chemin"], ligne)
            col = COULEURS_FIL.get(ligne["famille"], "#000")
            r = 3 if ligne["section_mm2"] in ("4", "6") else 1.6
            o.append(f"  // {ligne['repere']} : {ligne['de'][:40]} → {ligne['a'][:40]}")
            for nom, q in ((de, pts[0]), (a, pts[-1])):     # borne de l'appareil (les cartes ont leurs connecteurs)
                if nom not in L.CONNECTEURS and nom not in L.BOITES and nom not in ("securite_j52", "moteurs_j53"):
                    o.append(f"  boite([{q[0]:.1f},{q[1]:.1f},{q[2]:.1f}], [7, 7, 7], \"#2c3e50\");")
            for tr in L.trace_dessin(de, a, ligne["chemin"], ligne, rangs[ligne["repere"]]):
                for p, q in zip(tr, tr[1:]):
                    o.append(f"  fil([{p[0]:.0f},{p[1]:.0f},{p[2]:.0f}], [{q[0]:.0f},{q[1]:.0f},{q[2]:.0f}], {r}, \"{col}\");")
    o.append("}")
    return "\n".join(o) + "\n"


VUES = {
    # nom : (rotation caméra [rx, ry, rz] pour --camera tournante, options -D)
    "porte-ouverte": ("70,0,55", ["EQUIPEMENT_PORTE=false"]),
    "arriere-sans-pans": ("70,0,235", ["MONTRER_TORSE=false", "ETIQ_ROT=[90,0,-90]"]),
    "cote-droit-sans-pans": ("90,0,0", ["MONTRER_TORSE=false", "ETIQ_ROT=[90,0,0]"]),
    "caisse-vue-de-dessus": ("0,0,0", ["MONTRER_TORSE=false", "ZMAX=15", "ETIQ_ROT=[0,0,0]"]),
}


# Paires qui se touchent VOLONTAIREMENT (pile de cartes, borniers d'une même boîte…)
CONTACTS_PREVUS = {frozenset(p) for p in (("securite", "puissance"),)}


def boites_pan() -> dict[str, list]:
    """Tronçons droits (selon x, y ou z) des chemins tenus sur un pan droit : 25 × 25 réservés autour
    de leur axe. Les colonnes et la porte (pans à 45°) n'y sont pas : leur boîte englobante
    couvrirait des voisins qu'elles ne touchent pas."""
    boites = {}
    for code, ch in L.CHEMINS.items():
        if not ch.get("boite"):
            continue
        for k, (p, q) in enumerate(zip(ch["points"], ch["points"][1:])):
            axes = [i for i in range(3) if abs(p[i] - q[i]) > 0.01]
            if len(axes) != 1:
                continue
            boites[f"{code}#{k}"] = [(min(p[i], q[i]), max(p[i], q[i])) if i in axes
                                    else (p[i] - 12.5, p[i] + 12.5) for i in range(3)]
    return boites


def pieds_pan() -> list[tuple]:
    """(clé, pourtour x-y, (z bas, z haut)) des chemins de pan que boites_pan() ne couvre pas :
    colonnes verticales et tronçons sur un pan diagonal."""
    sortie = []
    for code, ch in L.CHEMINS.items():
        if not ch.get("pan"):
            continue
        for k, tr in enumerate(L.troncons_pan(code)):
            p, q, (nx, ny), w = tr["p"], tr["q"], tr["n"], tr["larg"]
            if f"{code}#{k}" in boites_pan():
                continue
            if p[2] != q[2]:                      # verticale : la section, vue de dessus
                t, bouts, z = (-ny, nx), ((p, -w / 2), (p, w / 2)), (min(p[2], q[2]), max(p[2], q[2]))
            else:                                 # horizontale : la longueur × la profondeur
                t, bouts, z = (0, 0), ((p, 0), (q, 0)), (p[2] - w / 2, p[2] + w / 2)
            (a, sa), (b, sb) = bouts
            pied = [(c[0] + s * t[0] + d * nx, c[1] + s * t[1] + d * ny)
                    for c, s, d in ((a, sa, -12.5), (b, sb, -12.5), (b, sb, 12.5), (a, sa, 12.5))]
            sortie.append((f"{code}#{k}", pied, z))
    return sortie


# Ce qui part avec chaque étage quand on le tire vers la porte
EMPORTE = {320: ("moteurs", "audio", "routeur", "chargeur"), 430: ("securite", "puissance", "pi4", "pi5")}
# Ce qu'on doit pouvoir sortir par le haut, main dans le puits
SORT_PAR_LE_HAUT = ("smartdrive_g", "smartdrive_d", "conv_5v_ctrl", "conv_5v_vision", "conv_12v",
                    "fusible_general", "relais", "barre_caisse", "barre_moteurs")
# Les deux boîtes imprimées basculent d'abord vers l'allée : leur pied les tient par un rebord vissé au-dessus
# (dx, dy) ; le SmartDrive de derrière recule d'abord de sous le rebord avant, une fois l'autre retiré
BASCULE = {"barre_caisse": (0, -20), "barre_moteurs": (0, 32), "smartdrive_d": (-57, 0)}
APRES = {"smartdrive_d": {"smartdrive_g"}}
REBORD_AVANT = [(160, 200), (-200, 200), (-3, 0)]      # tôle du dessus, du torse à la paroi avant (H)
# la même avec ses deux coins, vus sur docs/pictures/inside-view.jpg : ils couvrent le haut des moteurs
TOLE_AVANT = [(160, L.K_DIAG - 160), (L.K_DIAG - 200, 200), (200, 200), (200, -200), (L.K_DIAG - 200, -200), (160, 160 - L.K_DIAG)]


def sorties_bloquees() -> list[str]:
    """Maintenance : porte ouverte, un étage sort-il droit devant, et les appareils de la caisse
    par le haut (jusqu'à 200 au-dessus du cadre) sans buter sur un voisin ?"""
    def vol(c, t):
        return [(c[i] - t[i] / 2, c[i] + t[i] / 2) for i in range(3)]

    def croise(a, b, axes):
        return all(a[i][0] < b[i][1] - 0.5 and b[i][0] < a[i][1] - 0.5 for i in axes)
    appareils = {n: vol(p, TAILLES[n]) for n, p in L.PTS.items() if n in TAILLES and n not in SUR_LA_PORTE}
    supports = {f"{n}#{k}": vol(*pc) for n, (_, pcs) in L.SUPPORTS.items() for k, pc in enumerate(pcs)}
    fixes = {**appareils, **supports, **boites_pan(), "rebord avant": REBORD_AVANT}
    defauts = []
    for etage, noms in EMPORTE.items():
        part = {n: appareils[n] for n in noms}
        part.update({k: v for k, v in supports.items() if L.SUPPORTS[k.split("#")[0]][0] & set(noms)})
        part["plaque"] = [L.X_PLAQUE, (-L.Y_PLAQUE, L.Y_PLAQUE), (etage - 5, etage)]
        for n, v in part.items():
            for f, w in fixes.items():
                if f not in part and w[0][1] > v[0][0] and croise(v, w, (1, 2)):
                    defauts.append(f"étage {etage} : {n} bute sur {f}")
    for n in SORT_PAR_LE_HAUT:
        v, d = appareils[n], BASCULE.get(n, (0, 0))
        v = [tuple(b + d[0] for b in v[0]), tuple(b + d[1] for b in v[1]), v[2]]
        for f, w in fixes.items():
            if f != n and f not in APRES.get(n, ()) and v[2][1] - 0.5 <= w[2][0] < 200 and croise(v, w, (0, 1)):
                defauts.append(f"{n} ne sort pas par le haut : {f}")
    return defauts


def _pied(boite, nom: str) -> list[tuple[float, float]]:
    """Pourtour (x, y) d'une boîte : celui de sa vraie orientation pour un appareil de L.ORIENTEES
    (la boîte englobante de l'ampli à −45° mordrait sur des voisins qu'il ne touche pas), sinon
    le rectangle aligné."""
    if nom in L.ORIENTEES:
        return L.empreinte_orientee(nom)
    (x0, x1), (y0, y1) = boite[0], boite[1]
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _se_chevauchent(pa, pb, tol: float = 0.5) -> bool:
    """Deux polygones convexes (x, y) se recouvrent de plus de `tol` mm (théorème de l'axe séparateur)."""
    for poly in (pa, pb):
        for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
            nx, ny = y1 - y0, x0 - x1
            n = math.hypot(nx, ny)
            ra = [(x * nx + y * ny) / n for x, y in pa]
            rb = [(x * nx + y * ny) / n for x, y in pb]
            if not (min(ra) < max(rb) - tol and min(rb) < max(ra) - tol):
                return False
    return True


def chevauchements() -> list[str]:
    """Deux appareils ne peuvent pas occuper le même volume : le plan 3D a déjà caché ainsi un
    Pi dans une carte (21/11). Renvoie les paires en collision (boîtes alignées, sauf les boîtes
    orientées de L.ORIENTEES, comparées par leur vrai pourtour)."""
    boites = {}
    for nom, p in L.PTS.items():
        t = TAILLES.get(nom)
        if t:
            boites[nom] = [(p[i] - t[i] / 2, p[i] + t[i] / 2) for i in range(3)]
    boites.update(boites_pan())
    pieds, tenus = {}, {}
    for nom, (tient, pieces) in L.SUPPORTS.items():
        for k, (c, t) in enumerate(pieces):
            boites[f"{nom}#{k}"] = [(c[i] - t[i] / 2, c[i] + t[i] / 2) for i in range(3)]
            tenus[f"{nom}#{k}"] = tient
    # chemins tenus sur un pan à 45° et colonnes : vrai pourtour, comparé aux appareils seulement
    # (les ceintures et les lisses CROISENT les colonnes : leurs fils passent entre les lamelles)
    for cle, pied, z in pieds_pan():
        boites[cle] = [(min(x for x, _ in pied), max(x for x, _ in pied)),
                       (min(y for _, y in pied), max(y for _, y in pied)), z]
        pieds[cle] = pied
    chemins = set(pieds) | set(boites_pan())
    for s, cote in ((1, "gauche"), (-1, "droit")):       # tôle du dessus, au-dessus des moteurs
        pieds[f"tole avant {cote}"] = [(x, s * y) for x, y in TOLE_AVANT[:3]]
        boites[f"tole avant {cote}"] = [(28, 200), (28, 200) if s > 0 else (-200, -28), (-3, 0)]
    noms, conflits = sorted(boites), []
    for i, a in enumerate(noms):
        for b in noms[i + 1:]:
            if frozenset((a, b)) in CONTACTS_PREVUS or a.split("#")[0] == b.split("#")[0]:
                continue
            if b in tenus.get(a, ()) or a in tenus.get(b, ()) or ((a in pieds or b in pieds) and {a, b} <= chemins):
                continue
            if not (boites[a][2][0] < boites[b][2][1] - 0.5 and boites[b][2][0] < boites[a][2][1] - 0.5):
                continue
            if _se_chevauchent(pieds.get(a) or _pied(boites[a], a), pieds.get(b) or _pied(boites[b], b)):
                conflits.append(f"{a} ↔ {b}")
    return conflits


def fils_hors_chemins(trace_detaille=None, abord=None) -> list[str]:
    """Étude §12.6 point 1 : sur l'ancien modèle, des fils tirés en ligne droite perçaient les
    plaques et traversaient le milieu du torse. Aucun tronçon de fil ne doit traverser le volume
    central (le puits de la main, hors nappes collées aux plaques et hors abord de son propre
    appareil) ni percer un étage ailleurs que dans une lumière prévue (L.defauts_segment).
    `trace_detaille` et `abord` se remplacent pour éprouver le contrôle sur un autre modèle."""
    trace_detaille = trace_detaille or L.trace_detaille
    defauts = []
    with L.CAHIER.open(encoding="utf-8", newline="") as f:
        for ligne in csv.DictReader(f, delimiter=";"):
            de, a = L.localiser(ligne["de"]), L.localiser(ligne["a"])
            if de is None or a is None or ligne["statut"] not in L.A_COUPER:
                continue
            for morceau, abords in trace_detaille(de, a, ligne["chemin"], ligne):
                for p, q in zip(morceau, morceau[1:]):
                    for d in L.defauts_segment(p, q, abords):
                        defauts.append(f"{ligne['repere']} : {d}")
    return defauts


LIBRE_MAX = 90                   # mm : au-delà, un fil sans attache pend et se prend dans la main


def fils_en_l_air() -> list[str]:
    """Caisse (24/12, David : « les fils ne restent pas comme ça au milieu ») : un fil suit le fond,
    une paroi ou un support, et ne traverse aucun appareil."""
    defauts = []
    with L.CAHIER.open(encoding="utf-8", newline="") as f:
        for ligne in csv.DictReader(f, delimiter=";"):
            de, a = L.localiser(ligne["de"]), L.localiser(ligne["a"])
            if de is None or a is None or ligne["statut"] not in L.A_COUPER:
                continue
            pts, libre, pire, dedans = L.trace(de, a, ligne["chemin"], ligne), 0.0, 0.0, set()
            for p, q in zip(pts, pts[1:]):
                for d, air, volumes in L.etat_caisse(p, q):
                    libre = libre + d if air else 0.0
                    pire = max(pire, libre)
                    dedans |= volumes - {de, a}
            if pire > LIBRE_MAX:
                defauts.append(f"{ligne['repere']} : {pire:.0f} mm en l'air dans la caisse")
            defauts += [f"{ligne['repere']} traverse {n}" for n in sorted(dedans)]
    return defauts


def main() -> int:
    conflits = chevauchements()
    if conflits:
        print("CHEVAUCHEMENTS dans le modèle :\n  " + "\n  ".join(conflits))
        return 1
    hors = fils_hors_chemins()
    if hors:
        print("FILS HORS CHEMINS (volume central ou plaque percée) :\n  " + "\n  ".join(hors))
        return 1
    air = fils_en_l_air()
    if air:
        print("FILS EN L'AIR OU À TRAVERS UN APPAREIL (caisse) :\n  " + "\n  ".join(air))
        return 1
    bloques = sorties_bloquees()
    if bloques:
        print("SORTIES BLOQUÉES (maintenance) :\n  " + "\n  ".join(bloques))
        return 1
    SORTIE.mkdir(exist_ok=True)
    fichier = SORTIE / "agencement.scad"
    fichier.write_text(scad(), encoding="utf-8")
    print(f"{fichier} écrit")
    if "--scad" in sys.argv[1:]:
        return 0
    rendus = {}
    for nom, (rot, defs) in VUES.items():
        # caméra « tournante » : translation 0, rotation, distance ; --viewall cadre le tout
        cadrage = (["--camera=0,0,-60,0,0,0,1300"] if "ZMAX=15" in defs
                   else [f"--camera=0,0,250,{rot},3000", "--viewall", "--autocenter"])
        cmd = ["openscad", "-o", str(SORTIE / f"agencement-{nom}.png"), *cadrage, "--imgsize=1400,1400", "--colorscheme=Tomorrow",
               "--projection=o"]
        for d in defs:
            cmd += ["-D", d]
        rendus[nom] = subprocess.Popen([*cmd, str(fichier)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for nom, rendu in rendus.items():
        if rendu.wait():
            print(f"ÉCHEC du rendu {nom}")
            return 1
        print(f"agencement-{nom}.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
