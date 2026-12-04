#!/usr/bin/env python3
"""Plan FreeCAD de l'agencement intérieur, par CALQUES (demande de David, 21/11 : « consulter les
différentes parties tranquillement en activant les calques utiles au fur et à mesure »).

Deux temps, pour que FreeCAD ne lise jamais le dépôt lui-même :
1. ce script (Python normal) décrit la scène en JSON — mêmes points que `longueurs.py`, mêmes
   tailles que `agencement_3d.py` : une seule source ;
2. il lance FreeCAD (sans fenêtre) sur `fc_construire.py`, qui construit le document, range
   chaque objet dans son groupe-calque, pose couleurs et transparences, et enregistre
   `agencement-3d/agencement.FCStd`.

Dans FreeCAD : arbre à gauche, sélectionner un groupe puis ESPACE pour l'afficher / le masquer.
Les fils sont rangés par famille, un objet par repère du cahier (« P05 … 70 cm »).

Usage : python3 agencement_freecad.py              → construit puis (re)lance FreeCAD dessus
        python3 agencement_freecad.py --sans-ouvrir
"""
from __future__ import annotations

import csv
import json
import math
import os
import subprocess
import tempfile
import sys
from pathlib import Path

import agencement_3d as A
import longueurs as L

ICI = Path(__file__).parent
SORTIE = ICI.parent / "agencement-3d"
FREECAD = Path(os.environ.get("FREECAD_APPRUN", Path.home() / "Softs/freecad/freecad-1.1.4/AppRun"))

# Calque de chaque appareil (l'ordre des calques = l'ordre dans l'arbre de FreeCAD)
CALQUES = [
    "01 Caisse", "02 Roues et moteurs de roue", "03 Pack et chaine 24 V moteurs",
    "04 Convertisseurs", "05 Distribution (bas du torse)", "06 Torse (pans fixes, tablette)",
    "07 PORTE (tout ce qui est dessus)", "08 Etages et rails", "09 Cartes",
    "10 Pi et reseau", "11 Audio de l'etage", "12 Securite et facade", "13 Tete et bras",
    "14 Chemins de cables (goulottes)",
    "20 Fils puissance", "21 Fils logique", "22 Fils audio", "23 Fils masse",
]
CALQUE_APPAREIL = {
    "moteur_g": 1, "moteur_d": 1,
    "pack": 2, "fusible_general": 2, "relais": 2, "barre_moteurs": 2, "smartdrive_g": 2, "smartdrive_d": 2,
    "conv_5v_ctrl": 3, "conv_5v_vision": 3, "conv_12v": 3, "conv_150": 3,
    "boite_distribution": 4, "dist_audio": 4, "barre_caisse": 2, "chargeur": 2, "pont_chargeur": 2, "prise_230": 2,
    "ampli": 6, "mixette": 6, "isolateur": 6, "hp": 6, "servo_bras_g": 12, "servo_bras_d": 12,
    "puissance": 8, "securite": 8, "moteurs": 8, "audio": 8, "odometrie": 8,
    "pi4": 9, "pi5": 9, "routeur": 9,
    "voicetone": 10, "blx4": 10, "klaxon": 10,
    "armement": 11, "coup_de_poing": 11, "dos": 11, "lidar": 11,
}
NOMS_LONGS = {
    "moteur_g": "Moteur de roue gauche MY1016Z2", "moteur_d": "Moteur de roue droite MY1016Z2",
    "pack": "Pack 18650 + BMS", "fusible_general": "Fusible general 40 A", "relais": "Relais 40 A",
    "barre_moteurs": "Barre 24 V moteurs", "smartdrive_g": "SmartDrive40 gauche",
    "smartdrive_d": "SmartDrive40 droit", "conv_5v_ctrl": "SD-50B-5 n2 (controle)",
    "conv_5v_vision": "SD-50B-5 n1 (vision)", "conv_12v": "SD-50B-12", "conv_150": "SD-150B-12 (audio)",
    "boite_distribution": "Boite de distribution 126 x 133 x 30 (rails, fusibles, etoile de masse)",
    "dist_audio": "Rail 12 V audio + barre - audio", "barre_caisse": "Barre 24 V permanente (caisse)",
    "pont_chargeur": "Pont du chargeur (au-dessus du pack)", "hp": "Gros HP central (taille approchee)",
    "servo_bras_g": "Servo du bras gauche ASME (H1, a confirmer par David)",
    "servo_bras_d": "Servo du bras droit ASME (H1, a confirmer par David)", "ampli": "Ampli Focal 4.320",
    "mixette": "Mixette t.mix", "isolateur": "Isolateur de masse audio",
    "puissance": "Carte Puissance", "securite": "Carte Securite", "moteurs": "Carte Moteurs",
    "audio": "Carte Audio", "odometrie": "Carte Odometrie", "pi4": "Pi 4", "pi5": "Pi 5",
    "routeur": "Routeur RUT955", "chargeur": "Chargeur Victron Blue Smart 24/5 (230 V)", "prise_230": "Prise 230 V + interrupteur (arriere de la caisse)", "voicetone": "VoiceTone C1", "blx4": "Recepteur Shure BLX4",
    "klaxon": "Klaxon", "armement": "Bouton d'armement", "coup_de_poing": "Coup-de-poing",
    "dos": "Dos : 2 boutons + LED", "lidar": "Lidar 2D",
}
CALQUE_FIL = {"puissance": 14, "logique": 15, "audio": 16, "masse": 17}


def boite(calque, nom, centre, taille, couleur, alpha=0.0):
    x, y, z = centre
    dx, dy, dz = taille
    return {"calque": CALQUES[calque], "nom": nom, "type": "boite",
            "origine": [x - dx / 2, y - dy / 2, z - dz / 2], "taille": [dx, dy, dz],
            "couleur": couleur, "transparence": alpha}


def scene() -> list[dict]:
    o: list[dict] = []
    # 01 caisse : fond + 4 parois (tôle), ouverte sur le torse
    tole = "#b03a2e"
    o.append(boite(0, "Caisse fond", (0, 0, -148.5), (400, 400, 3), tole, 60))
    for s in (-1, 1):
        o.append(boite(0, f"Caisse paroi {'gauche' if s > 0 else 'droite'}", (0, s * 198.5, -75), (400, 3, 150), tole, 70))
        o.append(boite(0, f"Caisse paroi {'avant' if s > 0 else 'arriere'}", (s * 198.5, 0, -75), (3, 394, 150), tole, 70))
    # 02 roues Ø 230 (David 21/11) à l'avant, roue folle à l'arrière — schématiques
    for s, cote in ((1, "gauche"), (-1, "droite")):
        o.append({"calque": CALQUES[1], "nom": f"Roue {cote} (230)", "type": "cylindre",
                  "base": [150, s * 200, -112], "axe": [0, s, 0], "rayon": 115, "hauteur": 50,
                  "couleur": "#333333", "transparence": 0})
    o.append({"calque": CALQUES[1], "nom": "Roue folle (schematique)", "type": "sphere",
              "centre": [-170, 0, -190], "rayon": 35, "couleur": "#555555", "transparence": 0})
    # appareils
    for nom, p in L.PTS.items():
        t = A.TAILLES.get(nom)
        if not t or nom not in CALQUE_APPAREIL:
            continue
        o.append(boite(CALQUE_APPAREIL[nom], NOMS_LONGS.get(nom, nom), p, t,
                       A.COULEURS_BOITE[A.famille_boite(nom)]))
        o[-1]["etiquette"] = NOMS_LONGS.get(nom, nom)      # nom écrit dans la vue (David 03/12)
    # 06 torse : 5 pans fixes + tablette + tasseaux à 30 ; 07 : 3 pans de porte
    larg = 2 * 178 * math.tan(math.radians(22.5))
    for a in (90, 135, 180, 225, 270, -45, 0, 45):
        porte = a in (-45, 0, 45)
        o.append({"calque": CALQUES[6 if porte else 5], "nom": f"{'Pan de porte' if porte else 'Pan'} {a} deg",
                  "type": "boite_tournee", "origine": [160, -larg / 2, 0], "taille": [18, larg, 560],
                  "angle_z": a, "couleur": "#5dade2" if porte else "#d4a373", "transparence": 75})
    r_tab = 178 / math.cos(math.radians(22.5))
    o.append({"calque": CALQUES[5], "nom": "Tablette (560)", "type": "prisme_regulier", "centre": [0, 0, 560],
              "rayon": r_tab, "cotes": 8, "rotation": 22.5, "hauteur": 18, "couleur": "#d4a373", "transparence": 40})
    for s in (-1, 1):
        o.append(boite(5, f"Tasseau 30 {'gauche' if s > 0 else 'droit'}", (-26, s * 150, 30), (176, 20, 20), "#8d6e63"))
    # 08 étages PMMA 5 mm à 320 et 430 (318 de large, reculés de 30 le long des pans diagonaux
    # arrière, étude §12.1) + rails PETG sur les pans latéraux
    contour = [list(c) for c in L.ETAGE_CONTOUR]
    for z in (320, 430):
        o.append({"calque": CALQUES[7], "nom": f"Etage {z} (PMMA 5 mm)", "type": "prisme", "points": contour,
                  "z": z - 5, "hauteur": 5, "couleur": "#aee6ff", "transparence": 55,
                  "etiquette": f"Etage {z}", "etiquette_pos": [-150, 0, z + 5]})
        for s in (-1, 1):
            o.append(boite(7, f"Rail {z} {'gauche' if s > 0 else 'droit'} (PETG)", (sum(A.RAIL_X) / 2, s * 155, z - 6),
                           (A.RAIL_X[1] - A.RAIL_X[0], 8, 12), "#f39c12"))
    # 13 tête et bras (repères ; les servos des bras sont des appareils, plus haut)
    for s, cote in ((1, "gauche"), (-1, "droite")):
        o.append({"calque": CALQUES[12], "nom": f"Epaule {cote} (480)", "type": "cylindre",
                  "base": [0, s * (L.DEMI + 38), 480], "axe": [0, s, 0], "rayon": 25, "hauteur": 40,
                  "couleur": "#444444", "transparence": 0})
    o.append({"calque": CALQUES[12], "nom": "Cou, moteur du tambour (720)", "type": "cylindre",
              "base": [0, 0, 705], "axe": [0, 0, 1], "rayon": 30, "hauteur": 30, "couleur": "#444444", "transparence": 0})
    o.append(boite(12, "Arceau de tete, ReSpeaker (780)", (0, 0, 780), (20, 180, 8), "#999999", 30))
    # 14 chemins de câbles nommés (étude §12.3) : goulottes en tube de 25, gaines et attaches fines
    for code, ch in L.CHEMINS.items():
        p0 = ch["points"][0]
        o.append({"calque": CALQUES[13], "nom": f"{code}{' (goulotte 25)' if ch.get('goulotte') else ''}",
                  "type": "fil", "points": [list(p) for p in ch["points"]],
                  "rayon": 12.5 if ch.get("goulotte") else 3, "couleur": A.COULEUR_CHEMIN(code),
                  "transparence": 60, "etiquette": code, "etiquette_pos": [p0[0], p0[1], p0[2] + 30]})
    # fils du cahier
    with L.CAHIER.open(encoding="utf-8", newline="") as f:
        for ligne in csv.DictReader(f, delimiter=";"):
            de, a = L.localiser(ligne["de"]), L.localiser(ligne["a"])
            if de is None or a is None or ligne["statut"] not in L.A_COUPER:
                continue
            pts = L.trace(de, a, ligne["chemin"])
            o.append({"calque": CALQUES[CALQUE_FIL.get(ligne["famille"], 15)],
                      "nom": f"{ligne['repere']} {ligne['de'][:28]} -> {ligne['a'][:28]} ({ligne['longueur_cm']} cm)",
                      "type": "fil", "points": [list(p) for p in pts],
                      "rayon": 3 if ligne["section_mm2"] in ("4", "6") else 1.6,
                      "couleur": A.COULEURS_FIL.get(ligne["famille"], "#000000"), "transparence": 0})
    return o


def main() -> int:
    SORTIE.mkdir(exist_ok=True)
    scene_json = Path(tempfile.gettempdir()) / "agencement-scene.json"   # intermédiaire, hors dépôt
    scene_json.write_text(json.dumps({"calques": CALQUES, "objets": scene()}, ensure_ascii=False, indent=1),
                          encoding="utf-8")
    cible = SORTIE / "agencement.FCStd"
    env = {k: v for k, v in os.environ.items() if k != "LD_LIBRARY_PATH"}
    env.update(AGENCEMENT_SCENE=str(scene_json), AGENCEMENT_SORTIE=str(cible), QT_QPA_PLATFORM="offscreen")
    # FreeCAD AVEC son interface (hors écran) : sans elle, couleurs et transparences ne
    # s'enregistrent pas dans le .FCStd
    r = subprocess.run([str(FREECAD), str(ICI / "fc_construire.py")], env=env,
                       capture_output=True, text=True, timeout=300)
    if not cible.exists():
        print(r.stdout[-2000:], r.stderr[-2000:])
        return 1
    print(f"{cible} écrit ({cible.stat().st_size // 1024} Ko)")
    if "--sans-ouvrir" not in sys.argv[1:]:
        rouvrir(cible)
    return 0


def rouvrir(cible: Path) -> None:
    """Consigne de David (21/11) : FreeCAD redémarré à chaque mise à jour. Ferme la fenêtre qui
    montre ce fichier (repérée dans /proc par son exécutable ET le nom du fichier : jamais un
    autre FreeCAD ni le shell qui lance ceci), puis rouvre."""
    import signal
    import time
    for d in Path("/proc").iterdir():
        if not d.name.isdigit() or int(d.name) == os.getpid():
            continue
        try:
            args = (d / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        if args and args[0].endswith(b"/freecad") and any(
                a.endswith((b"agencement.FCStd", b"fc_ouvrir.py")) for a in args):
            os.kill(int(d.name), signal.SIGTERM)
    time.sleep(2)
    env = {k: v for k, v in os.environ.items() if k not in ("LD_LIBRARY_PATH", "QT_QPA_PLATFORM")}
    env["AGENCEMENT_FICHIER"] = str(cible)
    # fc_ouvrir.py : vue isométrique + « tout voir » → on tourne autour du milieu du robot
    subprocess.Popen([str(FREECAD), "freecad", str(ICI / "fc_ouvrir.py")], env=env, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    print("FreeCAD rouvert sur le plan à jour")


if __name__ == "__main__":
    sys.exit(main())
