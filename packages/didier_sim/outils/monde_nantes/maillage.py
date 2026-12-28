"""Petits outils de maillage du monde « nantes » : formes de base, UV en mètres, écriture GLB.

Les sommets sont en mètres, z vers le haut, et ÉCRITS TELS QUELS : la norme glTF veut y vers le
haut, mais Gazebo ne convertit pas (vu le 27/12 : tout le site couché). Dans Blender, tourner de 90°.
"""
import io
import json
import struct

import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.geometry.polygon import orient


class Maille:
    """Accumulateur de triangles d'UNE matière."""

    def __init__(self):
        self.p, self.n, self.t, self.i, self.k = [], [], [], [], 0

    def ajoute(self, p, n, t, i):
        p = np.asarray(p, "f4").reshape(-1, 3)
        self.p.append(p)
        self.n.append(np.asarray(n, "f4").reshape(-1, 3))
        self.t.append(np.asarray(t, "f4").reshape(-1, 2))
        self.i.append(np.asarray(i, "u4").ravel() + self.k)
        self.k += len(p)

    def quad(self, a, b, c, d, uv=None, deux=False):
        """Face a, b, c, d (sens direct vu de dehors). UV en mètres par défaut."""
        a, b, c, d = (np.asarray(v, float) for v in (a, b, c, d))
        n = np.cross(b - a, d - a)
        n = n / (np.linalg.norm(n) or 1)
        if uv is None:
            l, h = np.linalg.norm(b - a), np.linalg.norm(d - a)
            uv = [(0, 0), (l, 0), (l, h), (0, h)]
        self.ajoute([a, b, c, d], [n] * 4, uv, [0, 1, 2, 0, 2, 3])
        if deux:
            self.ajoute([a, d, c, b], [-n] * 4, [uv[0], uv[3], uv[2], uv[1]], [0, 1, 2, 0, 2, 3])

    def boite(self, centre, taille, axes=None):
        """Boîte orientée ; axes = 3 vecteurs unitaires (lignes)."""
        axes = np.eye(3) if axes is None else np.asarray(axes, float)
        c, (x, y, z) = np.asarray(centre, float), (axes[k] * taille[k] / 2 for k in range(3))
        for u, v, w in ((x, y, z), (y, z, x), (z, x, y)):
            for s in (1, -1):
                o = c + s * w
                self.quad(o - u * s - v, o + u * s - v, o + u * s + v, o - u * s + v)

    def poutre(self, a, b, l, h=None):
        """Barre de section l × h entre deux points."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = b - a
        long = np.linalg.norm(d)
        if long < 1e-6:
            return
        d /= long
        s = np.cross(d, (0, 0, 1) if abs(d[2]) < .95 else (1, 0, 0))
        s /= np.linalg.norm(s)
        self.boite((a + b) / 2, (long, l, h or l), (d, s, np.cross(d, s)))

    def tube(self, axe, rayons, cotes=16, bouts=True, aplat=None, ref=None):
        """Peau autour d'une ligne de points ; rayon par point ; aplat = (rx, ry) par point."""
        axe = np.asarray(axe, float)
        m = len(axe)
        r = np.broadcast_to(np.asarray(rayons, float), (m,))
        ap = np.ones((m, 2)) if aplat is None else np.asarray(aplat, float)
        tan = np.gradient(axe, axis=0)
        if m > 3 and np.allclose(axe[0], axe[-1]):   # courbe fermée : même tangente aux deux bouts
            tan[0] = tan[-1] = axe[1] - axe[-2]
        tan /= np.linalg.norm(tan, axis=1)[:, None]
        if ref is not None:                       # courbe plane : sa normale évite tout vrillage
            ref = np.asarray(ref, float)
        else:
            ref = np.array((0, 0, 1.)) if abs(tan[:, 2]).mean() < .8 else np.array((1., 0, 0))
        ang = np.linspace(0, 2 * np.pi, cotes + 1)
        P, T, v = [], [], 0
        for k in range(m):
            u = np.cross(ref, tan[k])
            u /= np.linalg.norm(u) or 1
            w = np.cross(tan[k], u)
            v += np.linalg.norm(axe[k] - axe[k - 1]) if k else 0
            P.append(axe[k] + r[k] * (np.outer(np.cos(ang), u) * ap[k, 0] + np.outer(np.sin(ang), w) * ap[k, 1]))
            T.append(np.stack([ang * max(r.max(), .05), np.full(cotes + 1, v)], 1))
        P = np.array(P)
        du = np.gradient(P, axis=1)
        du[:, 0] = du[:, -1] = P[:, 1] - P[:, -2]
        N = np.cross(du, np.gradient(P, axis=0))
        N /= np.maximum(np.linalg.norm(N, axis=2), 1e-9)[..., None]
        s = cotes + 1
        I = [(k * s + j, k * s + j + 1, (k + 1) * s + j + 1, k * s + j, (k + 1) * s + j + 1, (k + 1) * s + j)
             for k in range(m - 1) for j in range(cotes)]
        self.ajoute(P, N, np.array(T), I)
        if bouts:
            for k, sg in ((0, -1), (m - 1, 1)):
                pts = np.vstack([axe[k], P[k]])
                f = [(0, j + 1, j + 2) if sg > 0 else (0, j + 2, j + 1) for j in range(cotes)]
                self.ajoute(pts, [tan[k] * sg] * len(pts), (pts - axe[k])[:, :2], f)

    def tour(self, profil, centre=(0, 0, 0), cotes=48):
        """Solide de révolution, profil [(rayon, z)] du bas vers le haut."""
        ang = np.linspace(0, 2 * np.pi, cotes + 1)
        for (r0, z0), (r1, z1) in zip(profil, profil[1:]):
            L = np.hypot(r1 - r0, z1 - z0) or 1
            nr, nz = (z1 - z0) / L, -(r1 - r0) / L
            c, s = np.cos(ang), np.sin(ang)
            P = np.concatenate([np.stack([r * c, r * s, np.full_like(c, z)], 1) for r, z in ((r0, z0), (r1, z1))])
            N = np.tile(np.stack([c * nr, s * nr, np.full_like(c, nz)], 1), (2, 1))
            T = np.concatenate([np.stack([ang * max(r0, r1), np.full_like(c, v)], 1) for v in (0, L)])
            m = cotes + 1
            I = [(j, j + 1, m + j + 1, j, m + j + 1, m + j) for j in range(cotes)]
            self.ajoute(P + np.asarray(centre), N, T, I)

    def colle(self, autre, axes=None, t=(0, 0, 0), k=1.0):
        """Ajoute une autre maille, réduite de k, tournée (axes = images de x, y, z en colonnes) puis déplacée."""
        A = np.eye(3) if axes is None else np.asarray(axes, float)
        p, n, uv, i = autre.tableaux()
        self.ajoute(k * p @ A.T + np.asarray(t), n @ A.T, uv * k, i)

    def cylindre(self, a, b, r, cotes=20, r2=None):
        self.tube([a, b], [r, r if r2 is None else r2], cotes)

    def boule(self, c, r, echelle=(1, 1, 1), cotes=24):
        """Ellipsoïde."""
        a = np.linspace(-np.pi / 2, np.pi / 2, cotes // 2 + 1)
        w = np.linspace(0, 2 * np.pi, cotes + 1)
        e = np.asarray(echelle, float)
        S = np.stack([np.outer(np.cos(a), np.cos(w)), np.outer(np.cos(a), np.sin(w)), np.outer(np.sin(a), np.ones_like(w))], -1)
        N = S / e
        N /= np.linalg.norm(N, axis=2)[..., None]
        T = np.stack(np.broadcast_arrays(w[None] * r, (a * r)[:, None]), -1)
        self.grille(S * e * r + np.asarray(c), N, T)

    def grille(self, P, N, T):
        """Nappe de points (m, k, 3), k = tour complet dans le sens direct, m = vers le haut."""
        m, s = P.shape[:2]
        I = [(k * s + j, k * s + j + 1, (k + 1) * s + j + 1, k * s + j, (k + 1) * s + j + 1, (k + 1) * s + j)
             for k in range(m - 1) for j in range(s - 1)]
        self.ajoute(P, N, T, I)

    def plaque(self, forme, ep, o, u, v):
        """Planche découpée : polygone shapely (trous compris) dans le plan (u, v), face avant en o, épaisseur vers l'arrière."""
        o, u, v = (np.asarray(k, float) for k in (o, u, v))
        n = np.cross(u, v)
        for g in getattr(forme, "geoms", [forme]):
            g = orient(g)
            tri = np.array([orient(t).exterior.coords[:3] for t in constrained_delaunay_triangles(g).geoms]).reshape(-1, 2)
            i = np.arange(len(tri)).reshape(-1, 3)
            face = o + tri[:, :1] * u + tri[:, 1:] * v
            self.ajoute(face, [n] * len(tri), tri, i)
            self.ajoute(face - ep * n, [-n] * len(tri), tri, i[:, ::-1])
            for anneau in (g.exterior, *g.interiors):
                c = np.asarray(anneau.coords)
                for a, b in zip(c, c[1:]):
                    A, B = (o + k[0] * u + k[1] * v for k in (a, b))
                    self.quad(A - ep * n, B - ep * n, B, A)

    def tableaux(self):
        return (np.concatenate(self.p), np.concatenate(self.n), np.concatenate(self.t), np.concatenate(self.i))


def ecrit_glb(chemin, maille, echelle_uv=1.0):
    p, n, t, i = maille.tableaux()
    p, n = p.astype("<f4"), n.astype("<f4")
    t = (t * echelle_uv).astype("<f4")
    t[:, 1] = 1 - t[:, 1]
    blocs = [p.tobytes(), n.tobytes(), t.tobytes(), i.astype("<u4").tobytes()]
    vues, o = [], 0
    for k, b in enumerate(blocs):
        vues.append({"buffer": 0, "byteOffset": o, "byteLength": len(b), "target": 34963 if k == 3 else 34962})
        o += len(b)
    acc = [{"bufferView": 0, "componentType": 5126, "count": len(p), "type": "VEC3",
            "min": p.min(0).tolist(), "max": p.max(0).tolist()},
           {"bufferView": 1, "componentType": 5126, "count": len(n), "type": "VEC3"},
           {"bufferView": 2, "componentType": 5126, "count": len(t), "type": "VEC2"},
           {"bufferView": 3, "componentType": 5125, "count": len(i), "type": "SCALAR"}]
    j = json.dumps({"asset": {"version": "2.0", "generator": "didier monde_nantes"}, "scene": 0,
                    "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
                    "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2},
                                                "indices": 3}]}],
                    "buffers": [{"byteLength": o}], "bufferViews": vues, "accessors": acc}).encode()
    j += b" " * (-len(j) % 4)
    with open(chemin, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + o) + struct.pack("<I4s", len(j), b"JSON") + j
                + struct.pack("<I4s", o, b"BIN\0") + b"".join(blocs))
    return len(i) // 3


class Piece(dict):
    """Une pièce à plusieurs matières : piece["bois"] -> Maille, créée à la demande."""

    def __missing__(self, nom):
        self[nom] = Maille()
        return self[nom]

    def colle(self, autre, axes=None, t=(0, 0, 0), k=1.0):
        for nom, m in autre.items():
            self[nom].colle(m, axes, t, k)


def ecrit_piece(chemin, piece, matieres):
    """GLB autonome, matières et images comprises. matieres : nom -> {couleur, image, relief, metal, rugosite, emission}."""
    j = {"asset": {"version": "2.0", "generator": "didier monde_nantes"}, "scene": 0, "scenes": [{"nodes": [0]}],
         "nodes": [{"mesh": 0}], "meshes": [{"primitives": []}], "materials": [], "accessors": [], "bufferViews": []}
    blocs, o = [], 0

    def vue(b, **k):
        nonlocal o
        b += b"\0" * (-len(b) % 4)
        j["bufferViews"].append({"buffer": 0, "byteOffset": o, "byteLength": len(b), **k})
        blocs.append(b)
        o += len(b)
        return len(j["bufferViews"]) - 1

    def texture(im, fmt):
        f = io.BytesIO()
        im.save(f, fmt, **({"quality": 86} if fmt == "JPEG" else {}))
        j.setdefault("images", []).append({"bufferView": vue(f.getvalue()), "mimeType": f"image/{fmt.lower()}"})
        j.setdefault("textures", []).append({"source": len(j["images"]) - 1})
        return {"index": len(j["textures"]) - 1}

    n_tri = 0
    for nom, maille in piece.items():
        m = matieres[nom]
        p, n, t, i = maille.tableaux()
        t = t * m.get("uv", 1.0)
        t[:, 1] = 1 - t[:, 1]
        acc = len(j["accessors"])
        for a, typ, sup in ((p, "VEC3", {"min": p.min(0).tolist(), "max": p.max(0).tolist()}), (n, "VEC3", {}), (t, "VEC2", {})):
            j["accessors"].append({"bufferView": vue(a.astype("<f4").tobytes(), target=34962), "componentType": 5126,
                                   "count": len(a), "type": typ, **sup})
        j["accessors"].append({"bufferView": vue(i.astype("<u4").tobytes(), target=34963), "componentType": 5125, "count": len(i), "type": "SCALAR"})
        c = [round(float(k), 4) for k in m.get("couleur", (1, 1, 1))]
        pbr = {"baseColorFactor": [*c, 1], "metallicFactor": m.get("metal", 0.0), "roughnessFactor": m.get("rugosite", .7)}
        mat = {"name": nom, "pbrMetallicRoughness": pbr}
        if "image" in m:
            pbr["baseColorTexture"] = texture(m["image"], "JPEG")
        if "relief" in m:
            mat["normalTexture"] = texture(m["relief"], "PNG")
        if "emission" in m:
            mat["emissiveFactor"] = list(m["emission"])
        j["materials"].append(mat)
        j["meshes"][0]["primitives"].append({"attributes": {"POSITION": acc, "NORMAL": acc + 1, "TEXCOORD_0": acc + 2},
                                             "indices": acc + 3, "material": len(j["materials"]) - 1})
        n_tri += len(i) // 3
    j["buffers"] = [{"byteLength": o}]
    t = json.dumps(j).encode()
    t += b" " * (-len(t) % 4)
    with open(chemin, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(t) + o) + struct.pack("<I4s", len(t), b"JSON") + t
                + struct.pack("<I4s", o, b"BIN\0") + b"".join(blocs))
    return n_tri
