#!/usr/bin/env python3
"""Ce que l'eau et les métaux reflètent : le site photographié depuis la Loire, en carte cubique.

    python3 reflets.py <dossier de travail>      (après gen.py ; image Docker didier-sim/monde:local)

Écrit models/nantes/textures/reflets.dds. À refaire si le ciel, le soleil ou les rives changent.
"""
import io
import struct
import sys
from math import pi
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from photos import PKG, photographie

POINT = (-640, -350, 1.0)                        # au milieu du fleuve, devant les Anneaux
VUES = {"e": (0, 0), "n": (pi / 2, 0), "o": (pi, 0), "s": (-pi / 2, 0), "h": (0, -pi / 2), "b": (0, pi / 2)}
N = 512
TEINTE = (.80, .81, .78)                         # un fleuve limoneux rend un ciel un peu plus sombre que le vrai


def axes(lacet, tangage):
    """Avant, gauche et haut d'une caméra Gazebo."""
    cl, sl, ct, st = np.cos(lacet), np.sin(lacet), np.cos(tangage), np.sin(tangage)
    return np.array(((cl * ct, sl * ct, -st), (-sl, cl, 0), (cl * st, sl * st, ct)))


def couleur(images, d):
    """Couleur vue dans chaque direction d (h, l, 3) du monde."""
    noms = list(VUES)
    A = np.stack([axes(*VUES[n]) for n in noms])
    quelle = np.argmax(d @ A[:, 0].T, -1)
    s = np.zeros((*d.shape[:2], 3))
    for k, n in enumerate(noms):
        m = quelle == k
        av, ga, ha = (d[m] @ A[k].T).T
        c = images[n].shape[0] / 2
        for q in range(3):
            s[m, q] = nd.map_coordinates(images[n][..., q], [c - .5 - ha / av * c, c - .5 - ga / av * c], order=1, mode="nearest")
    return s


def faces(images, n=N):
    """Les six faces dans l'ordre DDS. Gazebo lit la carte avec z à l'envers (mesuré le 27/12, une couleur par face)."""
    t, s = np.meshgrid((np.arange(n) + .5) / n * 2 - 1, (np.arange(n) + .5) / n * 2 - 1, indexing="ij")
    u = np.ones_like(s)
    for d in ((u, -t, -s), (-u, -t, s), (s, u, t), (s, -u, -t), (s, -t, u), (-s, -t, -u)):
        d = np.stack((d[0], d[1], -d[2]), -1)
        yield Image.fromarray((couleur(images, d) * TEINTE).clip(0, 255).astype("u1"))


def ecrit_dds(chemin, six):
    """Carte cubique DXT1 avec ses réductions : le moteur y prend le flou des surfaces rugueuses."""
    n = six[0].size[0]
    niveaux = int(np.log2(n)) - 1

    def dxt1(im):
        f = io.BytesIO()
        im.save(f, "DDS", pixel_format="DXT1")
        return f.getvalue()[128:]
    corps = b"".join(dxt1(f.resize((n >> i, n >> i), Image.LANCZOS)) for f in six for i in range(niveaux))
    tete = struct.pack("<4s7I44x", b"DDS ", 124, 0xA1007, n, n, n * n // 2, 0, niveaux)
    tete += struct.pack("<2I4s5I", 32, 4, b"DXT1", 0, 0, 0, 0, 0) + struct.pack("<5I", 0x401008, 0xFE00, 0, 0, 0)
    Path(chemin).write_bytes(tete + corps)


if __name__ == "__main__":
    travail = Path(sys.argv[1]).expanduser().resolve()
    travail.mkdir(parents=True, exist_ok=True)
    photographie(travail, (PKG / "worlds/nantes.sdf").read_text(encoding="utf8"),
                 {n: (*POINT, *v) for n, v in VUES.items()}, (1024, 1024), pi / 2)
    ecrit_dds(PKG / "models/nantes/textures/reflets.dds",
              list(faces({n: np.asarray(Image.open(travail / f"{n}.png").convert("RGB"), float) for n in VUES})))
