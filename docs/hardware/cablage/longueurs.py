#!/usr/bin/env python3
"""Longueurs de coupe du cahier de câblage, CALCULÉES sur le modèle (David, 21/11 : pas de
gabarit carton, pas de mesure au ruban des 67 fils).

Méthode
-------
Chaque extrémité du cahier est un point (x, y, z) en mm dans le repère du robot :
  origine = centre du torse, au niveau du HAUT DU CADRE MÉTALLIQUE (la référence de toutes
  les cotes de David) ; x vers l'avant (la porte audio, côté roues motrices), y vers la
  gauche du robot, z vers le haut. La caisse est en dessous (z de −150 à 0).
Un fil suit les parois, pas la diagonale : longueur = distance de Manhattan entre ses points
de passage (colonne puissance, colonne logique ou charnière selon la colonne `chemin`).
Longueur de coupe = chemin × 1,20 + 10 cm (boucle de service, dénudage, erreurs de mon
modèle), arrondie aux 5 cm SUPÉRIEURS. Couper à cette longueur puis raccourcir sur place :
un fil trop long se replie, un fil trop court se jette.

Cotes MESURÉES (étude §7 bis) : largeur entre pans 320 ; étages 320 et 430 ; tablette 560 ;
caisse 400 × 400 × 150 ouverte sur le torse ; épaules 480, cou 720, arceau 780, ampli 200,
mixette 440, armement 510, coup-de-poing 520 ; roues motrices à l'avant.
HYPOTHÈSES (marquées H ci-dessous) : torse centré sur la caisse, colonnes au milieu des pans
diagonaux arrière (puissance à droite, logique à gauche, charnière à l'avant gauche), position
des appareils dans la caisse et la boîte de distribution. Une erreur d'hypothèse de 10 cm reste
couverte par la marge sur un fil de plus de 50 cm.

Usage : python3 longueurs.py           → affiche le tableau
        python3 longueurs.py --ecrire  → remplit la colonne longueur_cm des fils sans longueur
"""
from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

CAHIER = Path(__file__).with_name("cahier-cablage.csv")
MARGE_RELATIVE = 1.20
MARGE_CM = 10
PAS_CM = 5
# seuls les fils à fabriquer reçoivent une longueur ; les câbles existants (antennes, HP…) restent
A_COUPER = {"a_cabler", "a_commander"}

# --- Points du modèle (mm) -------------------------------------------------------------
DEMI = 160                       # demi-largeur intérieure du torse (320 mesurés)
COIN = DEMI - 46                 # milieu d'un pan diagonal (PROF_DIAG 91,9 / 2)
Z_ETAGE_MILIEU = 320 + 20        # dessus des cartes posées sur l'étage 320
Z_ETAGE_HAUT = 430 + 20
Z_PI = 430 - 40                  # Pi sous l'étage haut (support à traîneaux)
Z_BOITE = 80                     # H : boîte de distribution du bas du torse (barres, fusibles amont)
Z_CAISSE = -90                   # H : appareils debout dans la caisse
Z_FOND = -130                    # H : fond de caisse (pack, roues)

P = {
    # colonnes et passages
    "COL_P": (-COIN, -COIN),     # colonne puissance, coin arrière droit
    "COL_L": (-COIN, +COIN),     # colonne logique, coin arrière gauche
    "CHARN": (+COIN, +COIN),     # charnière de la porte, avant gauche
}
PTS: dict[str, tuple[float, float, float]] = {
    # caisse (H : pack au centre, chaîne 24 V à l'arrière droit, SmartDrive à l'avant)
    "pack": (-40, 0, Z_FOND),
    "fusible_general": (-120, -120, Z_CAISSE),
    "relais": (-120, -150, Z_CAISSE),
    "barre_moteurs": (-80, -150, Z_CAISSE),
    "smartdrive_g": (110, 110, Z_CAISSE),
    "smartdrive_d": (110, -110, Z_CAISSE),
    "roue_g": (150, 190, Z_FOND),
    "roue_d": (150, -190, Z_FOND),
    "lidar": (200, 0, -75),
    "conv_5v_ctrl": (-150, -60, Z_CAISSE),
    "conv_5v_vision": (-150, -20, Z_CAISSE),
    "conv_12v": (-150, 20, Z_CAISSE),
    "conv_150": (-150, 100, Z_CAISSE),     # SD-150B-12, coin opposé aux SmartDrive (étude)
    # bas du torse : boîte de distribution, routeur
    "barre_24v": (-100, -100, Z_BOITE),
    "etoile": (-100, -60, Z_BOITE),
    "fusibles_amont": (-100, -80, Z_BOITE),
    "routeur": (-60, 100, 60),
    # étages
    "puissance": (-40, -50, Z_ETAGE_HAUT),
    "securite": (-40, 50, Z_ETAGE_HAUT),
    "pi4": (-40, 50, Z_PI),
    "pi5": (-40, -50, Z_PI),
    "moteurs": (-50, 50, Z_ETAGE_MILIEU),
    "audio": (-50, -50, Z_ETAGE_MILIEU),
    "odometrie": (-80, 0, Z_BOITE + 60),
    "voicetone": (40, -60, Z_ETAGE_MILIEU),
    "blx4": (40, 40, Z_ETAGE_MILIEU),
    # porte audio (intérieur de la porte)
    "ampli": (150, 0, 200),
    "mixette": (150, 0, 440),
    "isolateur": (150, 0, 320),
    "hp": (150, 0, 300),
    # hors torse (cotes de David depuis le haut du cadre)
    "epaule_g": (0, DEMI + 20, 480),
    "epaule_d": (0, -DEMI - 20, 480),
    "cou": (0, 0, 720),
    "tete_led": (60, 0, 740),
    "yeux": (60, 0, 760),
    "arceau": (0, 0, 780),
    "webcam": (DEMI, 0, 545),             # H : buste, devant la bouche, sous la tablette
    "camera_csi": (40, 0, 575),           # H : plaque sous la tête
    "armement": (-100, -DEMI, 510),       # haut du pan droit, entre l'arrière et le bras
    "coup_de_poing": (0, DEMI, 520),      # H : flanc gauche (côté non précisé)
    "klaxon": (0, DEMI, 300),             # David 21/11 : 300 au-dessus de la caisse, même pan que le coup-de-poing
    "dos": (-DEMI, 0, 500),               # H : pan arrière, en haut
}


def point(nom: str) -> tuple[float, float, float]:
    return PTS[nom]


# Extrémités du cahier → point du modèle. None = appareil sans place connue : pas de longueur.
EXTREMITES = [
    ("Pack", "pack"), ("Fusible général", "fusible_general"),
    ("Relais 40 A", "relais"), ("Bobine du relais", "relais"),
    ("Barre 24 V moteurs", "barre_moteurs"), ("Barre 24 V permanente", "barre_24v"),
    ("SmartDrive40 gauche", "smartdrive_g"), ("SmartDrive40 droit", "smartdrive_d"),
    ("SmartDrive40 ×2", "smartdrive_g"),
    ("ASME bras gauche", "epaule_g"), ("ASME bras droit", "epaule_d"), ("ASME cou", "cou"),
    ("SD-50B-5 n°2", "conv_5v_ctrl"), ("SD-50B-5 n°1", "conv_5v_vision"),
    ("SD-50B-12", "conv_12v"), ("SD-150B-12", "conv_150"),
    ("Routeur", "routeur"), ("Antennes 4G", "routeur"),
    ("Fusible amont", "fusibles_amont"), ("Barre de masse", "etoile"),
    ("Carte Puissance", "puissance"), ("Carte Sécurité", "securite"),
    ("Carte Moteurs", "moteurs"), ("Carte Audio", "audio"), ("Carte Odométrie", "odometrie"),
    ("Pi 5", "pi5"), ("Pi 4", "pi4"),
    ("Ruban LED", "tete_led"), ("Servo œil", "yeux"),
    ("Ampli Focal", "ampli"), ("Haut-parleurs", "hp"), ("Isolateur", "isolateur"),
    ("Mixette", "mixette"), ("VoiceTone", "voicetone"), ("TC Helicon VoiceTone", "voicetone"),
    ("Récepteur Shure", "blx4"), ("Récepteur BLX4", "blx4"), ("Antenne BLX4", "blx4"),
    ("Capteur inductif roue gauche", "roue_g"), ("Capteur inductif roue droite", "roue_d"),
    ("Webcam", "webcam"), ("ReSpeaker", "arceau"), ("Caméra OV5647", "camera_csi"),
    ("Lidar", "lidar"), ("Bouton coup-de-poing", "coup_de_poing"),
    ("Bouton d'armement", "armement"), ("Dos", "dos"),
    ("Chargeur Victron", None), ("Klaxon", "klaxon"), ("—", None),
]


def localiser(texte: str) -> str | None:
    for motif, nom in EXTREMITES:
        if texte.startswith(motif):
            return nom
    raise KeyError(f"extrémité inconnue du modèle : {texte!r}")


def manhattan(a, b) -> float:
    return sum(abs(p - q) for p, q in zip(a, b))


def chemin_mm(a: tuple, b: tuple, chemin: str) -> float:
    """Distance le long des parois, en passant par la colonne ou la charnière du chemin."""
    passage = None
    if "colonne puissance" in chemin:
        passage = P["COL_P"]
    elif "colonne logique" in chemin:
        passage = P["COL_L"]
    elif "charnière" in chemin:
        passage = P["CHARN"]
    if passage is None:
        return manhattan(a, b)
    # horizontal jusqu'à la colonne à la hauteur de A, vertical dans la colonne, puis vers B
    pa = (*passage, a[2])
    pb = (*passage, b[2])
    return manhattan(a, pa) + abs(a[2] - b[2]) + manhattan(pb, b)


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
        de, a = localiser(ligne["de"]), localiser(ligne["a"])
        if de is None or a is None:
            sans.append(ligne["repere"])
            continue
        mm = chemin_mm(point(de), point(a), ligne["chemin"])
        cm = longueur_coupe_cm(mm)
        deja = ligne["longueur_cm"].strip()
        if ligne["statut"] not in A_COUPER:
            continue
        print(f"{ligne['repere']:4} {mm/10:6.0f} cm de chemin → coupe {cm:4d} cm"
              f"{'   (déjà ' + deja + ' cm, gardé)' if deja else ''}   {ligne['de'][:30]} → {ligne['a'][:30]}")
        if not deja and ligne["statut"] in A_COUPER:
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
