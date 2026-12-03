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
        python3 longueurs.py --ecrire  → (ré)écrit longueur_cm de tous les fils à couper, sauf MESUREES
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
# longueurs relevées sur un objet réel : jamais écrasées par le calcul
MESUREES = {"L02"}   # nappe de la pile, 5 cm

# --- Points du modèle (mm) -------------------------------------------------------------
DEMI = 160                       # demi-largeur intérieure du torse (320 mesurés)
COIN = DEMI - 46                 # milieu d'un pan diagonal (PROF_DIAG 91,9 / 2)
Z_ETAGE_MILIEU = 320 + 20        # dessus des cartes posées sur l'étage 320
Z_ETAGE_HAUT = 430 + 20
Z_PI = 430 - 5 - 4 - 10           # Pi suspendus sous l'étage haut (plaque 5 + support 4 + demi-Pi)
Z_BOITE = 80                     # H : boîte de distribution du bas du torse (barres, fusibles amont)
Z_CAISSE = -100                  # H : centre des SD-50 debout (99 de haut) posés au fond
Z_FOND = -112                    # centre du pack (75 de haut) posé au fond (−150)

P = {
    # colonnes et passages
    "COL_P": (-COIN, -COIN),     # colonne puissance, coin arrière droit
    "COL_L": (-COIN, +COIN),     # colonne logique, coin arrière gauche
    "CHARN": (+COIN, +COIN),     # charnière de la porte, avant gauche
}
PTS: dict[str, tuple[float, float, float]] = {
    # caisse — principe de David (21/11) : ce qu'on entretient est DEVANT, face à la porte ;
    # le pack, qu'on ne touche jamais, au FOND. Trois bandes d'avant en arrière :
    #   avant  (x  85…195) : moteurs de roue MY1016Z2 (fiche : 133 + arbre 18, Ø ≈ 100,
    #                        version SANS pattes, ≈ 110 de haut), SmartDrive et Odométrie entre eux ;
    #   milieu (x −80…20)  : convertisseurs debout en rangée, fusible général, relais 40 A,
    #                        barre moteurs — atteints d'en haut par la porte ouverte ;
    #   fond   (x −195…−95): le pack couché en travers (280 × 100 × 75).
    "moteur_g": (140, 120, -85),
    "moteur_d": (140, -120, -85),
    "smartdrive_g": (140, 20, -100),     # debout entre les moteurs, câbles moteur courts
    "smartdrive_d": (140, -20, -100),
    "odometrie": (185, 0, -30),          # contre la paroi avant, entre les roues (David 21/11)
    "roue_g": (150, 190, -112),
    "roue_d": (150, -190, -112),
    "lidar": (233, 0, -75),              # DEHORS, fixé sur la face avant de la caisse (paroi à 200)
    "conv_150": (-30, 165, -95),         # SD-150B-12 à acheter, sur la tranche ; place à décider avec David
    "conv_12v": (-30, 110, -70.5),        # SD-50 debout sur un bout : 159 de haut posé au fond
    "conv_5v_vision": (-30, 65, -70.5),
    "conv_5v_ctrl": (-30, 20, -70.5),
    "fusible_general": (-30, -40, Z_CAISSE),
    "relais": (-30, -90, Z_CAISSE),
    "barre_moteurs": (-30, -150, Z_CAISSE),
    "barre_caisse": (-30, -120, Z_CAISSE),  # barre 24 V permanente de la CAISSE : alimente les convertisseurs (fils courts)
    "pack": (-145, 0, Z_FOND),
    # bas du torse : boîte de distribution, routeur
    # boîte de distribution (remplace le bornier gris) : DEVANT, face à la porte, à hauteur
    # de main porte ouverte (décision du 08/11)
    # → contre le pan DROIT, côté porte : le centre reste libre pour descendre la main dans
    # la caisse (convertisseurs, fusible, relais).
    "barre_24v": (20, -130, Z_BOITE),
    "fusibles_amont": (20, -130, Z_BOITE + 60),
    "etoile": (-60, -135, Z_BOITE),
    "dist_audio": (40, 135, Z_BOITE + 120),   # rail 12 V AUDIO : contre le pan GAUCHE, près de la charnière, du côté
                                              # de la SD-150 et de la porte (câble de l'ampli court ; avant il traversait le torse, vu par David 04/12)
    "routeur": (-60, 100, 60),
    # chargeur Victron Blue Smart IP65 24/5 (190 × 95 × 47, fiche Victron) : contre le pan arrière,
    # en bas du torse (la caisse est pleine) — PROPOSITION du 22/11, à valider par David
    "chargeur": (-136, 0, 110),
    "prise_230": (-215, 0, -75),          # prise 230 V + interrupteur à l'ARRIÈRE de la caisse, dehors (David 22/11)
    # étages — implantation de plans/elec/etages/etage.scad (repère scad : y depuis le pan arrière,
    # converti ici en x = y_scad − 160 ; x_scad lu comme notre y, H sur le sens gauche/droite)
    "securite": (-65, -50, Z_ETAGE_HAUT),            # pile : Sécurité dessous…
    "puissance": (-65, -50, Z_ETAGE_HAUT + 25),      # …Puissance dessus (nappe L02 de 5 cm)
    # Pi 4 et Pi 5 CÔTE À CÔTE en largeur, VISIBLES DE DEVANT porte ouverte (David 21/11),
    # suspendus sous l'étage haut, prises USB/Ethernet vers la porte
    "pi4": (15, 35, Z_PI),
    "pi5": (15, -35, Z_PI),
    "moteurs": (-65, -51, Z_ETAGE_MILIEU),           # à l'aplomb de la pile (décision 05/11)
    "audio": (-65, 53, Z_ETAGE_MILIEU),
    "voicetone": (20, -40, 320 - 5 - 25),           # SOUS l'étage 320, côté porte (David 21/11)
    "blx4": (-DEMI - 18 - 30, 0, 450),               # DEHORS, sur le dos : à l'intérieur la réception
                                                     # était mauvaise (David 21/11) ; hauteur H
    # porte audio (intérieur de la porte)
    # plaqués DEBOUT contre l'intérieur du pan avant de la porte : la largeur (70 / 100) sur la
    # largeur du pan (145), la longueur (180 / 140) à la verticale (David 21/11)
    "ampli": (140, 0, 200),
    "mixette": (140, 0, 440),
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
    "klaxon": (-DEMI - 18 - 30, 0, 300),  # sur le pan ARRIÈRE (David 03/12), 300 au-dessus de la caisse ;
                                          # dehors supposé (le son sort, et dedans il heurterait l'étage 320) — à confirmer
    "dos": (-DEMI, 0, 500),               # H : pan arrière, en haut
}


def point(nom: str) -> tuple[float, float, float]:
    return PTS[nom]


# Extrémités du cahier → point du modèle. None = appareil sans place connue : pas de longueur.
EXTREMITES = [
    ("Pack", "pack"), ("Fusible général", "fusible_general"),
    ("Relais 40 A", "relais"), ("Bobine du relais", "relais"),
    ("Barre 24 V moteurs", "barre_moteurs"), ("Barre 24 V permanente (caisse)", "barre_caisse"), ("Barre 24 V permanente", "barre_24v"),
    ("Distribution : rail 24 V", "barre_24v"), ("Distribution : rail 12 V audio", "dist_audio"),
    ("Distribution : rail 12 V contrôle", "fusibles_amont"), ("Distribution : rail 5 V vision", "fusibles_amont"),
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
    ("Moteur de roue gauche", "moteur_g"), ("Moteur de roue droite", "moteur_d"),
    ("Capteur inductif roue gauche", "roue_g"), ("Capteur inductif roue droite", "roue_d"),
    ("Webcam", "webcam"), ("ReSpeaker", "arceau"), ("Caméra OV5647", "camera_csi"),
    ("Lidar", "lidar"), ("Bouton coup-de-poing", "coup_de_poing"),
    ("Bouton d'armement", "armement"), ("Dos", "dos"),
    ("Chargeur Victron", "chargeur"), ("Prise 230 V", "prise_230"), ("Klaxon", "klaxon"), ("—", None),
]


def localiser(texte: str) -> str | None:
    for motif, nom in EXTREMITES:
        if texte.startswith(motif):
            return nom
    raise KeyError(f"extrémité inconnue du modèle : {texte!r}")


def manhattan(a, b) -> float:
    return sum(abs(p - q) for p, q in zip(a, b))


def trace(a: tuple, b: tuple, chemin: str) -> list[tuple]:
    """Trajet du fil le long des parois : horizontal à la hauteur de A jusqu'à la colonne (ou la
    charnière) du chemin, vertical dedans, puis horizontal jusqu'à B. Sans passage : x, puis y,
    puis z. Sert au calcul des longueurs ET au dessin 3D (agencement_3d.py)."""
    passage = None
    if "colonne puissance" in chemin:
        passage = P["COL_P"]
    elif "colonne logique" in chemin:
        passage = P["COL_L"]
    elif "charnière" in chemin:
        passage = P["CHARN"]
    if passage is None:
        return [a, (b[0], a[1], a[2]), (b[0], b[1], a[2]), b]
    return [a, (passage[0], a[1], a[2]), (*passage, a[2]), (*passage, b[2]),
            (b[0], passage[1], b[2]), b]


def chemin_mm(a: tuple, b: tuple, chemin: str) -> float:
    pts = trace(a, b, chemin)
    return sum(manhattan(p, q) for p, q in zip(pts, pts[1:]))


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
