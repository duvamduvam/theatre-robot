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

# Dimensions des boîtes (x profondeur vers la porte, y largeur, z hauteur), en mm.
TAILLES = {
    "pack": (100, 280, 75),             # mesuré (280 × 100 × ≈75), couché en travers
    "fusible_general": (60, 30, 60),    # ≈
    "relais": (40, 40, 40),             # ≈ (relais 40 A pas encore choisi)
    "barre_moteurs": (100, 20, 40),     # ≈
    "moteur_g": (100, 151, 110),        # MY1016Z2 SANS pattes (David 21/11) : 133 + arbre 18, Ø ≈ 100, réducteur ≈ 110
    "moteur_d": (100, 151, 110),
    "smartdrive_g": (85, 25, 60),       # ≈ debout
    "smartdrive_d": (85, 25, 60),       # ≈ debout
    "conv_5v_ctrl": (97, 38, 159),      # SD-50B : 159 × 97 × 38 (fiche), DEBOUT sur un bout : 159 de haut, dépasse de 9 (« remonte de 160 », David 20/11)
    "conv_5v_vision": (97, 38, 159),
    "conv_12v": (97, 38, 159),
    "conv_150": (199, 50, 110),         # SD-150B-12 À ACHETER : 199 × 110 × 50 (fiche), sur la tranche ; place NON décidée
    "barre_caisse": (100, 20, 40),      # barre 24 V permanente de la caisse
    "dist_audio": (90, 40, 30),         # rail 12 V audio, boîtier à part contre le pan gauche
    "barre_24v": (90, 40, 60),          # boîte de distribution, face à la porte (≈)
    "etoile": (60, 30, 30),
    "fusibles_amont": (90, 40, 40),
    "routeur": (45, 105, 100),
    "prise_230": (30, 50, 30),          # ≈ embase secteur avec interrupteur
    "chargeur": (47, 190, 95),          # Victron Blue Smart IP65 24/5 : 190 × 95 × 47 mm, 0,9 kg (fiche Victron)          # mesuré 105 × 45 × 100
    "securite": (100, 100, 20),
    "puissance": (100, 100, 20),
    "pi4": (85, 56, 20),
    "pi5": (85, 56, 20),
    "moteurs": (100, 100, 20),
    "audio": (100, 100, 20),
    "odometrie": (15, 70, 50),          # ≈ debout contre la paroi avant
    "voicetone": (60, 70, 45),          # ≈
    "blx4": (60, 100, 40),              # ≈
    "ampli": (40, 70, 180),             # David 21/11 : 70 de large × 180 de long, debout sur le pan ; épaisseur ≈
    "mixette": (40, 100, 140),          # David 21/11 : 100 × 140, debout sur le pan ; épaisseur ≈
    "isolateur": (20, 50, 25),
    "lidar": (60, 60, 45),              # ≈
    "armement": (30, 25, 25),
    "coup_de_poing": (30, 40, 40),
    "klaxon": (60, 60, 60),             # ≈ (60 d'épaisseur hors du pan)
    "dos": (10, 60, 30),
}

NOMS = {
    "pack": "Pack", "smartdrive_g": "SD40", "moteur_g": "Moteur G", "moteur_d": "Moteur D",
    "conv_150": "SD-150", "conv_12v": "SD50 12V", "conv_5v_ctrl": "SD50 5V",
    "conv_5v_vision": "SD50 5V vis", "routeur": "Routeur", "barre_caisse": "Barre 24V caisse", "dist_audio": "Rail 12V audio", "chargeur": "Chargeur 230V", "prise_230": "Prise 230V", "barre_24v": "Distribution 24V", "etoile": "Masse",
    "puissance": "Puissance", "securite": "Securite", "moteurs": "Moteurs", "audio": "Audio",
    "pi4": "Pi 4", "pi5": "Pi 5", "odometrie": "Odometrie", "voicetone": "VoiceTone", "blx4": "BLX4",
    "ampli": "Ampli", "mixette": "Mixette", "lidar": "Lidar", "armement": "Armement",
    "coup_de_poing": "Coup-de-poing", "klaxon": "Klaxon", "relais": "Relais 40A",
    "fusible_general": "Fus. 40A",
}

COULEURS_BOITE = {
    "pack": "#c0392b", "moteur": "#34495e", "conv": "#7f8c8d", "carte": "#27ae60", "pi": "#16a085",
    "audio": "#8e44ad", "secu": "#e67e22", "autre": "#95a5a6",
}
COULEURS_FIL = {"puissance": "#d62728", "logique": "#1f77b4", "audio": "#9467bd", "masse": "#222222"}


def famille_boite(nom: str) -> str:
    if nom == "pack":
        return "pack"
    if nom.startswith("moteur_"):
        return "moteur"
    if nom.startswith("conv") or nom.startswith("smartdrive") or nom in ("relais", "fusible_general",
                                                                          "barre_moteurs", "barre_24v"):
        return "conv"
    if nom in ("puissance", "securite", "moteurs", "audio", "odometrie"):
        return "carte"
    if nom.startswith("pi"):
        return "pi"
    if nom in ("voicetone", "blx4", "ampli", "mixette", "isolateur", "klaxon"):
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
         "MONTRER_FILS = true;",
         "ZMAX = 2000;            // ne montre que ce qui est sous cette hauteur (vue de la caisse)",
         "ETIQ_ROT = [90, 0, 90]; // orientation des étiquettes (face à la porte par défaut)",
         "",
         "module boite(c, t, col, a=1) if (c[2] <= ZMAX) color(col, a) translate([c[0]-t[0]/2, c[1]-t[1]/2, c[2]-t[2]/2]) cube(t);",
         "module fil(a, b, r, col) if (max(a[2], b[2]) <= ZMAX) color(col) hull() { translate(a) sphere(r); translate(b) sphere(r); }",
         "module etiquette(p, t) if (p[2] <= ZMAX + 20) color(\"#000\") translate(p) rotate(ETIQ_ROT) linear_extrude(1)"
         " text(t, size = 16, halign = \"center\");",
         ""]
    # caisse métallique 400 × 400 × 150, ouverte sur le torse. PAS de difference() : dans la
    # fenêtre d'OpenSCAD, les faces creusées perdent couleur et transparence et cachent tout
    # (vu par David le 21/11). Chaque paroi est une pièce à part.
    o += ["// caisse métallique (tôle larmée), ouverte dessus : fond + 4 parois séparées",
          "color(\"#b03a2e\", 0.25) {",
          "  translate([-200, -200, -150]) cube([400, 400, 3]);",
          "  for (s = [-1, 1]) translate([-200, s > 0 ? 197 : -200, -150]) cube([400, 3, 150]);",
          "  for (s = [-1, 1]) translate([s > 0 ? 197 : -200, -197, -150]) cube([3, 394, 150]);",
          "}",
          "color(\"#222\") for (z = [-150, -3]) { for (s = [-1, 1]) translate([-203, s > 0 ? 197 : -203, z]) cube([406, 6, 3]);"
          " for (s = [-1, 1]) translate([s > 0 ? 197 : -203, -197, z]) cube([6, 394, 3]); }"]
    # roues motrices à l'avant, roue folle à l'arrière (schématiques)
    o += ["// roues motrices à l'AVANT (David 21/11), roue folle à l'arrière — schématiques",
          f"for (s = [-1, 1]) color(\"#333\") translate([150, s * 225, -112]) rotate([90, 0, 0])"
          f" cylinder(r = 115, h = 50, center = true);  // roues Ø 230 (David 21/11)",
          "color(\"#555\") translate([-170, 0, -190]) sphere(35);"]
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
    # étages plexi coulissants à 320 et 430 : 5 pans, 318 de large, 5 mm
    contour = "[[-160+46,-159],[-160,-113],[-160,113],[-160+46,159],[62,159],[62,-159]]"
    o += ["// étages en PMMA 5 mm à 320 et 430, coulissants vers la porte (5 pans, 318 de large)",
          f"for (z = [320, 430]) if (z <= ZMAX) color(\"#aee6ff\", 0.45) translate([0,0,z-5]) linear_extrude(5)"
          f" polygon({contour});",
          "// rails PETG sur les pans latéraux (remplacent les tasseaux 300 et 430) ; tasseau à 30 gardé",
          "for (z = [320, 430], s = [-1, 1]) if (z <= ZMAX) color(\"#f39c12\") translate([-114, s*155-4, z-12]) cube([176, 8, 12]);",
          "for (s = [-1, 1]) if (ZMAX >= 30) color(\"#8d6e63\") translate([-114, s*150-10, 20]) cube([176, 20, 20]);"]
    # colonnes montantes
    for nom, (x, y), col in (("colonne puissance", L.P["COL_P"], "#d62728"),
                             ("colonne logique", L.P["COL_L"], "#1f77b4")):
        o.append(f"// {nom}")
        o.append(f"color(\"{col}\", 0.35) translate([{x}, {y}, -100]) cylinder(r = 10, h = min(680, ZMAX + 100));")
    # appareils
    o.append("// appareils (boîtes : dimensions mesurées ou ≈, voir TAILLES dans le générateur)")
    for nom, p in L.PTS.items():
        t = TAILLES.get(nom)
        if not t:
            continue
        col = COULEURS_BOITE[famille_boite(nom)]
        o.append(f"boite([{p[0]}, {p[1]}, {p[2]}], [{t[0]}, {t[1]}, {t[2]}], \"{col}\");")
        if nom in NOMS:
            o.append(f"etiquette([{p[0] + t[0]/2 + 2}, {p[1]}, {p[2] + t[2]/2 + 4}], \"{NOMS[nom]}\");")
    # tête, bras, cou : repères schématiques
    o += ["// hors torse : épaules (480), cou (720), arceau de tête (780) — repères",
          "if (ZMAX > 400) {",
          f"for (s = [-1, 1]) color(\"#444\") translate([0, s*{L.DEMI + 40}, 480]) rotate([90,0,0]) cylinder(r=25, h=40, center=true);",
          "color(\"#444\") translate([0, 0, 720]) cylinder(r = 30, h = 30, center = true);",
          "color(\"#999\", 0.4) translate([0, 0, 780]) rotate([0, 90, 0]) rotate_extrude(angle=180) translate([90,0]) circle(4);", "}"]
    # fils
    o.append("// fils du cahier, le long des trajets qui ont servi au calcul des longueurs")
    o.append("if (MONTRER_FILS) {")
    with L.CAHIER.open(encoding="utf-8", newline="") as f:
        for ligne in csv.DictReader(f, delimiter=";"):
            de, a = L.localiser(ligne["de"]), L.localiser(ligne["a"])
            if de is None or a is None or ligne["statut"] not in L.A_COUPER:
                continue
            pts = L.trace(L.point(de), L.point(a), ligne["chemin"])
            col = COULEURS_FIL.get(ligne["famille"], "#000")
            r = 3 if ligne["section_mm2"] in ("4", "6") else 1.6
            o.append(f"  // {ligne['repere']} : {ligne['de'][:40]} → {ligne['a'][:40]}")
            for p, q in zip(pts, pts[1:]):
                if p != q:
                    o.append(f"  fil([{p[0]:.0f},{p[1]:.0f},{p[2]:.0f}], [{q[0]:.0f},{q[1]:.0f},{q[2]:.0f}], {r}, \"{col}\");")
    o.append("}")
    return "\n".join(o) + "\n"


VUES = {
    # nom : (rotation caméra [rx, ry, rz] pour --camera tournante, options -D)
    "porte-ouverte": ("70,0,55", []),
    "arriere-sans-pans": ("70,0,235", ["MONTRER_TORSE=false", "ETIQ_ROT=[90,0,-90]"]),
    "cote-droit-sans-pans": ("90,0,0", ["MONTRER_TORSE=false", "ETIQ_ROT=[90,0,0]"]),
    "caisse-vue-de-dessus": ("0,0,0", ["MONTRER_TORSE=false", "ZMAX=15", "ETIQ_ROT=[0,0,0]"]),
}


# Paires qui se touchent VOLONTAIREMENT (pile de cartes, borniers d'une même boîte…)
CONTACTS_PREVUS = {frozenset(p) for p in (("securite", "puissance"), ("barre_24v", "fusibles_amont"))}


def chevauchements() -> list[str]:
    """Deux appareils ne peuvent pas occuper le même volume : le plan 3D a déjà caché ainsi un
    Pi dans une carte (21/11). Renvoie les paires en collision (boîtes englobantes)."""
    boites = {}
    for nom, p in L.PTS.items():
        t = TAILLES.get(nom)
        if t:
            boites[nom] = [(p[i] - t[i] / 2, p[i] + t[i] / 2) for i in range(3)]
    noms, conflits = sorted(boites), []
    for i, a in enumerate(noms):
        for b in noms[i + 1:]:
            if frozenset((a, b)) in CONTACTS_PREVUS:
                continue
            if all(boites[a][k][0] < boites[b][k][1] - 0.5 and boites[b][k][0] < boites[a][k][1] - 0.5
                   for k in range(3)):
                conflits.append(f"{a} ↔ {b}")
    return conflits


def main() -> int:
    conflits = chevauchements()
    if conflits:
        print("CHEVAUCHEMENTS dans le modèle :\n  " + "\n  ".join(conflits))
        return 1
    SORTIE.mkdir(exist_ok=True)
    fichier = SORTIE / "agencement.scad"
    fichier.write_text(scad(), encoding="utf-8")
    print(f"{fichier} écrit")
    if "--scad" in sys.argv[1:]:
        return 0
    for nom, (rot, defs) in VUES.items():
        # caméra « tournante » : translation 0, rotation, distance ; --viewall cadre le tout
        cadrage = (["--camera=0,0,-60,0,0,0,1300"] if "ZMAX=15" in defs
                   else [f"--camera=0,0,250,{rot},3000", "--viewall", "--autocenter"])
        cmd = ["openscad", "-o", str(SORTIE / f"agencement-{nom}.png"), *cadrage, "--imgsize=1400,1400", "--colorscheme=Tomorrow",
               "--projection=o"]
        for d in defs:
            cmd += ["-D", d]
        subprocess.run([*cmd, str(fichier)], check=True, capture_output=True)
        print(f"agencement-{nom}.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
