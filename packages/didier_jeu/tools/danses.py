#!/usr/bin/env python3
"""Fabrique les danses de Didier (etude-choregraphies-musicales.md, lots C1 et C2) : une partition écrite en TEMPS
de la chanson devient une séquence ordinaire de bugs-joues/, et l'extrait de la chanson un wav privé.

    python3 danses.py sequences data/json/sequences/bugs-joues
    python3 danses.py extraits <dossier des chansons> <audios privés>/danses      # ffmpeg

Puis le manifeste (docs/operations.md § « Audios privés »). Rejoué, l'outil refait les mêmes fichiers : une danse
se corrige ICI, jamais dans le JSON.

GRILLE : les instants des temps, relevés dans le fichier du spectacle (librosa 1.1, 27/12). Un chanteur ne tient pas un
tempo de machine : Reality a sa liste ; Stayin' Alive, une boucle (6 ms d'écart), a un temps fixe.
ANTICIPER : un geste part assez tôt pour ARRIVER sur le temps (etude-danse.md §3.4). RETARD_SON_S : le son sort en retard sur son image (lot C0).
"""
import argparse
import json
import os
import subprocess

RETARD_SON_S = 0.12          # image audio → son entendu : médiane de 10 lancements en sim (0,108 à 0,194), à refaire sur le robot
ROUE = 0.29                  # bugs_joues.ROUES_MAX : 57,3°/s
DEG_PAR_S = 57.296
REDITE_S = 0.2               # deadman des roues : 0,4 s
MARGE_S = 0.05               # le wav commence un peu avant son premier temps
G, D = 0.66, 0.33            # cou à gauche, à droite (30°, bornes du contrat)
REPOS = "stop"


class Partition:
    """Une danse en cours d'écriture. `t(n)` : l'instant du temps n (0 = premier de l'extrait, fraction permise)."""

    def __init__(self, temps, duree_s):
        self.temps, self.duree_s = temps, duree_s
        self.pistes = {p: [] for p in ("audios", "faces", "robot_lights", "wheels", "neck", "left_arm", "right_arm",
                                       "left_eye", "right_eye")}

    def t(self, n):
        i = min(int(n), len(self.temps) - 2)
        return MARGE_S + RETARD_SON_S + self.temps[i] + (n - i) * (self.temps[i + 1] - self.temps[i])

    def poser(self, piste, n, valeur, avance_s=0.0):
        self.pistes[piste].append((max(0.0, self.t(n) - avance_s), valeur))

    def tete(self, n, valeur):
        self.poser("neck", n, valeur, 0.15)

    def yeux(self, n, valeur):
        self.poser("left_eye", n, valeur)
        self.poser("right_eye", n, valeur)

    def bras(self, n, gauche=None, droit=None):
        for piste, valeur in (("left_arm", gauche), ("right_arm", droit)):
            if valeur is not None:
                self.poser(piste, n, valeur, 0.25)

    def lumiere(self, n, corps, visage=None):
        self.poser("robot_lights", n, corps)
        if visage:
            self.poser("faces", n, visage)

    def pivot(self, n, degres):
        """Pivot sur place lancé au temps n ; degrés positifs : vers sa gauche."""
        debut, duree = self.t(n), abs(degres) / DEG_PAR_S
        paire = [-ROUE, ROUE] if degres > 0 else [ROUE, -ROUE]
        instants = [debut + i * REDITE_S for i in range(int(duree / REDITE_S) + 1)]
        if len(instants) > 1 and debut + duree - instants[-1] < 0.1:
            instants.pop()      # deux images à moins de 100 ms : refusé par le contrat
        self.pistes["wheels"] += [(i, paire) for i in instants] + [(debut + duree, [0, 0])]

    def sequence(self, nom, desc, chanson):
        self.pistes["audios"] = [(0.0, chanson)]
        entete = {"keys": "", "duration": round(self.duree_s * 1000), "types": ["bug-joue", "danse"],
                  "apres_protocole_camera": True, "desc": desc}
        return nom, {**entete, **{p: [[round(t / self.duree_s, 6), v] for t, v in sorted(images, key=lambda i: i[0])]
                                  for p, images in self.pistes.items()}}


# Reality, de 26,80 s à 65,67 s : 48 temps. La musique s'ouvre au temps 16.
REALITY_DEBUT_S = 26.80
REALITY_TEMPS = [t - REALITY_DEBUT_S for t in (
    26.80, 27.72, 28.54, 29.35, 30.19, 31.00, 31.83, 32.69, 33.48, 34.32, 35.16, 35.97, 36.85, 37.66, 38.48, 39.31,
    40.10, 40.98, 41.80, 42.59, 43.40, 44.19, 45.00, 45.79, 46.60, 47.42, 48.23, 48.99, 49.81, 50.62, 51.43, 52.20,
    52.92, 53.75, 54.59, 55.36, 56.08, 56.96, 57.75, 58.54, 59.33, 60.14, 60.93, 61.74, 62.46, 63.32, 64.11, 64.90,
    65.67)]


def reality():
    """Didier amoureux : il se balance, enlace le vide, fait tourner sa ou son partenaire, puis voit qu'on le regarde."""
    p = Partition(REALITY_TEMPS, 41.0)
    p.lumiere(0, "amour", "love")
    p.yeux(0, 0.5)
    p.bras(2, 0.35, 0.35)
    p.bras(4, 0.28, 0.28)
    p.bras(8, 0.22, 0.22)                       # l'étreinte, jusqu'au temps 40
    p.pivot(2, 15)                              # le balancement : 15° de chaque côté du public
    p.tete(2, G)
    for n, cote in ((4, -1), (6, 1), (8, -1), (10, 1), (12, -1)):
        p.pivot(n, 30 * cote)
        p.tete(n, G if cote > 0 else D)
    p.pivot(14, 15)
    p.tete(14, 0.5)
    p.lumiere(16, "ange", "grand amour")
    p.tete(16, 0.6)                             # posée sur l'épaule, elle ne bouge plus
    for pas in range(8):                        # un tour en huit pas, un temps sur deux
        p.pivot(16 + 2 * pas, 45)
    p.lumiere(32, "amour", "bisou")             # il ne bouge plus : seul l'autre existe
    p.tete(32, 0.5)
    p.bras(34, 0.18, 0.18)
    p.yeux(36, 0.7)
    p.lumiere(40, "surprise", "hein")           # il se rend compte qu'on le regarde
    p.bras(40, REPOS, REPOS)
    p.tete(40, D)
    p.pivot(41, -35)                            # il s'écarte, gêné
    p.yeux(42, 0.2)
    p.tete(43, G)
    p.lumiere(44, "default", "love")
    p.pivot(45, 35)
    p.tete(46, 0.5)
    p.yeux(46, 0.5)
    p.lumiere(48, "default", "default")
    return p.sequence("danse_reality", "il danse un slow avec quelqu'un qui n'existe pas, puis il a honte",
                      "danses/reality.wav")


# Stayin' Alive : 72 temps (18 mesures), le premier à 1,49 s. Les temps 56 à 59 sont muets (COUPURE).
ALIVE_DEBUT_S, ALIVE_TEMPS_S = 1.49, 0.5808
ALIVE_COUPURE, ALIVE_REPRISE, ALIVE_FIN = 56, 60, 72


def staying_alive():
    """Le frimeur : il roule des épaules, prend la pose, tourne, tombe raide avec la musique, et revient à la vie."""
    p = Partition([n * ALIVE_TEMPS_S for n in range(ALIVE_FIN + 1)], 43.5)

    def chaloupe(debut, fin, amplitude):
        """Un déhanchement tous les deux temps, la tête à l'opposé : autant à gauche qu'à droite, il finit de face."""
        pas = list(range(debut, fin, 2))
        for i, n in enumerate(pas):
            bout = i in (0, len(pas) - 1)
            cote = 1 if i % 2 == 0 else -1
            p.pivot(n, cote * amplitude * (1 if bout else 2))
            p.tete(n, D if cote > 0 else G)

    p.lumiere(0, "parle", "malice")
    chaloupe(2, 16, 10)
    for n in range(4, 16, 2):                   # il balance les bras comme sur un trottoir
        p.bras(n, *((0.35, 0.65) if n % 4 == 0 else (0.65, 0.35)))
    p.bras(16, 0.5, 0.5)
    p.lumiere(16, "joie", "etoiles")
    for n in range(16, 24):                     # à l'arrêt, il vérifie qui l'admire : un regard par temps
        p.tete(n, (G, G, D, D)[n % 4])
        p.yeux(n, 0.8 if n % 4 < 2 else 0.2)
    p.tete(24, 0.5)
    p.yeux(24, 0.5)
    p.lumiere(24, "fete", "chante")             # le chant : un quart de tour par mesure, bras en pistons
    for mesure in range(4):
        n = 24 + 4 * mesure
        p.pivot(n, 90)
        p.tete(n, G)
        p.tete(n + 3, 0.5)
    for n in range(24, 40):
        p.bras(n, *((0.25, 0.45) if n % 2 == 0 else (0.45, 0.25)))
    p.lumiere(40, "scan", "malice")             # LA pose, une mesure : bras écartés à mi-hauteur, rien ne bouge
    p.bras(40, 0.25, 0.75)
    p.tete(40, D)
    p.lumiere(44, "color cycle", "chante")      # il en rajoute : un tour complet dans l'autre sens
    p.pivot(44, -360)
    p.tete(44, D)
    for n in range(44, 55):
        p.bras(n, *((0.25, 0.25) if n % 2 == 0 else (0.45, 0.45)))
    p.lumiere(ALIVE_COUPURE, "dodo", "ko")      # la musique meurt, lui aussi
    p.bras(ALIVE_COUPURE, REPOS, REPOS)
    p.tete(ALIVE_COUPURE, G)
    p.yeux(ALIVE_COUPURE, 0.2)
    p.lumiere(ALIVE_REPRISE, "fete", "joie")    # il est resté en vie
    p.yeux(ALIVE_REPRISE, 0.5)
    chaloupe(ALIVE_REPRISE, 70, 15)
    for n in range(ALIVE_REPRISE, 70):
        p.bras(n, *((0.25, 0.25) if n % 2 == 0 else (0.45, 0.45)))
    p.tete(70, 0.5)
    p.bras(70, 0.25, 0.75)
    p.lumiere(70, "joie", "etoiles")
    p.bras(72, REPOS, REPOS)
    p.lumiere(72, "default", "default")
    return p.sequence("danse_staying_alive", "il frime sur la musique, tombe raide avec elle, et revient à la vie",
                      "danses/staying-alive.wav")


def ecrire(dossier):
    for nom, sequence in (reality(), staying_alive()):
        lignes = ["    {}: {}".format(json.dumps(k), json.dumps(v, ensure_ascii=False)) for k, v in sequence.items()]
        with open(os.path.join(dossier, nom + ".json"), "w", encoding="utf-8") as f:
            f.write("{\n" + ",\n".join(lignes) + "\n}\n")


def extraire(source, dossier):
    os.makedirs(dossier, exist_ok=True)
    fin = REALITY_TEMPS[-1] + 1.5
    alive = ALIVE_DEBUT_S - MARGE_S
    coupure, reprise = (MARGE_S + n * ALIVE_TEMPS_S for n in (ALIVE_COUPURE, ALIVE_REPRISE))
    total = MARGE_S + ALIVE_FIN * ALIVE_TEMPS_S + 0.5
    niveau = "loudnorm=I=-16:TP=-2,aresample=44100"
    for entree, sortie, depart, duree, filtre in (
            ("reality.mp3", "reality.wav", REALITY_DEBUT_S - MARGE_S, fin,
             "{},afade=t=in:d=0.05,afade=t=out:st={:.3f}:d=1.8".format(niveau, fin - 1.8)),
            ("staying-alive.mp3", "staying-alive.wav", alive, total,
             "{},volume=0:enable='between(t,{:.3f},{:.3f})',afade=t=out:st={:.3f}:d=0.4".format(
                 niveau, coupure, reprise - 0.02, total - 0.4))):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "{:.3f}".format(depart), "-t", "{:.3f}".format(duree),
                        "-i", os.path.join(source, entree), "-af", filtre, "-ac", "1", "-c:a", "pcm_s16le",
                        "-map_metadata", "-1", "-fflags", "+bitexact", os.path.join(dossier, sortie)], check=True)


if __name__ == "__main__":
    analyse = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analyse.add_argument("quoi", choices=("sequences", "extraits"))
    analyse.add_argument("dossiers", nargs="+")
    args = analyse.parse_args()
    ecrire(*args.dossiers) if args.quoi == "sequences" else extraire(*args.dossiers)
