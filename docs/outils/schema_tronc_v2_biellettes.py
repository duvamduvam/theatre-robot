#!/usr/bin/env python3
"""Tronc de Didier v2, solution C de docs/etude-tronc.md §11 : colonne FIXE + cardan +
2 moteurs réversibles FIXÉS À LA COLONNE, chacun poussant le dessous du corps par une
manivelle et une biellette à rotules (montage « cheville d'humanoïde » / siège 2 axes).

Imprime la cinématique, le dimensionnement et la limite d'accélération imposée par le
basculement de la base ; génère docs/pictures/tronc-v2-biellettes.svg.
Les cotes du concept viennent de schema_tronc_v2.py (une seule copie).

Usage : python3 docs/outils/schema_tronc_v2_biellettes.py
"""
import math
from pathlib import Path

from schema_tronc_v2 import CARDAN_Z, COUL, CORPS_H, CORPS_R, RAYON_SOMMETS, TUBE_EXT_D, Svg, pts

SORTIE = Path(__file__).resolve().parent.parent / "pictures" / "tronc-v2-biellettes.svg"
G = 9.81

# --- Géométrie proposée (mm), à recaler sur la CAO ---------------------------------
R_PLATEAU = 150.0      # rotule haute : distance à l'axe du cardan
D_PLATEAU = 10.0       # rotule haute : sous le plan du cardan
R_MANIVELLE = 60.0     # entraxe arbre moteur → rotule basse (50 : mécanisme ouvert à la butée)
L_BIELLETTE = 130.0    # entraxe des deux rotules
ANGLE_MAX = 15.0       # course utile ; butées caoutchouc à ±17°
ANGLE_BUTEE = 17.0
# moteur : la manivelle est horizontale au neutre, la biellette verticale
X_MOTEUR = R_PLATEAU - R_MANIVELLE
Z_MOTEUR = CARDAN_Z - D_PLATEAU - L_BIELLETTE

# --- Hypothèses de masse (AUCUNE n'est pesée : à refaire au bilan de masse) ----------
MASSE_ROBOT = 50.0             # kg, robot entier (README du concept)
ARETE_BASCULEMENT = 0.185      # m, distance du centre à l'arête du triangle (r = 370)
CAS = ((10.0, 0.30), (15.0, 0.35), (20.0, 0.35))   # (masse du corps kg, hauteur du CdG m)
PART_APPUI = 0.5               # on n'autorise à décharger la roue opposée que de moitié

# --- Moteurs candidats : (nominal, crête) N·m et vitesse à vide rad/s en 48 V --------
# Lus le 25/12/2026 sur le tableau du revendeur OpenELAB (pas la fiche constructeur).
MOTEURS = {"RobStride 02": (7, 17, 410), "RobStride 06": (11, 36, 480), "RobStride 03": (21, 60, 195)}


def rotule_haute(theta):
    """Position de la rotule haute quand le corps penche de theta (rad) vers l'avant."""
    x0, z0 = R_PLATEAU, -D_PLATEAU
    return (x0 * math.cos(theta) + z0 * math.sin(theta),
            CARDAN_Z - x0 * math.sin(theta) + z0 * math.cos(theta))


def angle_manivelle(theta):
    """Angle de la manivelle (rad, 0 = horizontale) qui donne l'inclinaison theta.
    Intersection du cercle de la manivelle et du cercle de la biellette (solution basse)."""
    bx, bz = rotule_haute(theta)
    dx, dz = bx - X_MOTEUR, bz - Z_MOTEUR
    d = math.hypot(dx, dz)
    if d > R_MANIVELLE + L_BIELLETTE or d < abs(L_BIELLETTE - R_MANIVELLE):
        raise ValueError(f"mécanisme ouvert à {math.degrees(theta):.1f}°")
    a = math.acos((R_MANIVELLE ** 2 + d ** 2 - L_BIELLETTE ** 2) / (2 * R_MANIVELLE * d))
    return math.atan2(dz, dx) - a


def rapport(theta, pas=1e-5):
    """Réduction locale d(angle manivelle) / d(inclinaison)."""
    return abs(angle_manivelle(theta + pas) - angle_manivelle(theta - pas)) / (2 * pas)


def dimensionnement(masse, h):
    th = math.radians(ANGLE_MAX)
    r, haut = CORPS_R / 1000, CORPS_H / 1000
    i_cdg = masse * (3 * r ** 2 + haut ** 2) / 12          # cylindre plein
    i_pivot = i_cdg + masse * h ** 2
    statique = masse * G * h * math.sin(th)
    # Basculement : accélérer le corps de alpha demande à la base un moment, compté autour de
    # l'arête d'appui, de (I_cdg + m·h·(z_cardan + h))·alpha. Le poids du robot, corps penché,
    # ne rappelle que M·g·(arête − décalage du centre de gravité).
    z_c = CARDAN_Z / 1000
    decalage = masse * h * math.sin(th) / MASSE_ROBOT
    rappel = MASSE_ROBOT * G * (ARETE_BASCULEMENT - decalage)
    par_rad_s2 = i_cdg + masse * h * (z_c + h)
    alpha_bascule = rappel / par_rad_s2
    alpha = PART_APPUI * alpha_bascule
    return {"i_pivot": i_pivot, "statique": statique, "alpha_bascule": alpha_bascule,
            "alpha": alpha, "pointe": i_pivot * alpha + statique,
            "t_10deg": 2 * math.sqrt(math.radians(10) / alpha),
            "v_10deg": math.degrees(math.sqrt(math.radians(10) * alpha))}


def dessin():
    svg = Svg(1100, 720)
    k, ox, oy = 1.6, 400.0, 1396.0

    def P(x, z):
        return (ox + x * k, oy - z * k)

    svg.add('<rect width="100%" height="100%" fill="#fff"/>')
    svg.add('<text x="30" y="40" font-size="22" font-weight="bold">Didier v2 — tronc à '
            'biellettes (solution C, étude §11)</text>')
    svg.add('<text x="30" y="64" font-size="13" fill="#555">Vue de côté, avant à droite. '
            'Un moteur par axe, fixé à la colonne ; le second, identique, est à 90° derrière le plan.</text>')
    # colonne fixe
    x0, y0 = P(-TUBE_EXT_D / 2, CARDAN_Z - 20)
    svg.add(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{TUBE_EXT_D * k:.1f}" height="{220 * k:.1f}" '
            f'fill="{COUL["colonne"] if "colonne" in COUL else "#8a8f98"}" stroke="#555"/>')
    # corps : neutre plein, penché en fantôme
    for theta, style in ((0.0, 'fill="#efe9d8" stroke="#9a937f"'),
                         (math.radians(ANGLE_MAX), 'fill="none" stroke="#c0392b" stroke-dasharray="6 4"')):
        c, s = math.cos(theta), math.sin(theta)
        coins = [(-CORPS_R, 8), (CORPS_R, 8), (CORPS_R, 80), (-CORPS_R, 80)]
        poly = [P(x * c + z * s, CARDAN_Z - x * s + z * c) for x, z in coins]
        svg.add(f'<polygon points="{pts(poly)}" {style}/>')
        # manivelle et biellette
        phi = angle_manivelle(theta)
        m = P(X_MOTEUR, Z_MOTEUR)
        b = P(X_MOTEUR + R_MANIVELLE * math.cos(phi), Z_MOTEUR + R_MANIVELLE * math.sin(phi))
        h = P(*rotule_haute(theta))
        coul = "#c0392b" if theta else "#222"
        ep = 2 if theta else 5
        svg.add(f'<polyline points="{pts([m, b, h])}" fill="none" stroke="{coul}" stroke-width="{ep}"/>')
        for q in (b, h):
            svg.add(f'<circle cx="{q[0]:.1f}" cy="{q[1]:.1f}" r="6" fill="#fff" stroke="{coul}" stroke-width="2"/>')
    m = P(X_MOTEUR, Z_MOTEUR)
    svg.add(f'<circle cx="{m[0]:.1f}" cy="{m[1]:.1f}" r="{40 * k:.1f}" fill="#2d5d8a" opacity="0.85"/>')
    c = P(0, CARDAN_Z)
    svg.add(f'<circle cx="{c[0]:.1f}" cy="{c[1]:.1f}" r="12" fill="#444"/>')
    # butées et ressort de centrage (figurés)
    for sx in (-1, 1):
        bx, by = P(sx * 185, CARDAN_Z - 34)
        svg.add(f'<rect x="{bx - 10:.1f}" y="{by:.1f}" width="20" height="{30 * k:.1f}" fill="#111"/>')
    legendes = [(c, -90, 140, "cardan : porte tout le poids"),
                (P(X_MOTEUR, Z_MOTEUR - 30), 150, 70, "moteur réversible, fixé à la colonne"),
                (P(X_MOTEUR + R_MANIVELLE, Z_MOTEUR), 60, 10, f"manivelle {R_MANIVELLE:.0f} mm"),
                (P(R_PLATEAU, CARDAN_Z - 70), 40, 0, f"biellette {L_BIELLETTE:.0f} mm, 2 rotules"),
                (P(185, CARDAN_Z - 34), 30, 40, f"butée caoutchouc ±{ANGLE_BUTEE:.0f}°"),
                (P(-CORPS_R + 60, CARDAN_Z + 8), -30, 60, "dessous du corps")]
    for (x, y), dx, dy, t in legendes:
        svg.add(f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x + dx:.1f}" y2="{y + dy:.1f}" stroke="#888"/>')
        anc = "end" if dx < 0 else "start"
        svg.add(f'<text x="{x + dx + (-4 if dx < 0 else 4):.1f}" y="{y + dy + 4:.1f}" font-size="13" '
                f'text-anchor="{anc}">{t}</text>')
    svg.add(f'<text x="30" y="702" font-size="13" fill="#c0392b">En rouge : corps penché de '
            f'{ANGLE_MAX:.0f}° vers l\'avant ; la manivelle a tourné de '
            f'{abs(math.degrees(angle_manivelle(math.radians(ANGLE_MAX)))):.0f}°.</text>')
    SORTIE.write_text(svg.rendu(), encoding="utf-8")


def main():
    print("Cinématique (inclinaison → angle de manivelle, réduction locale)")
    for a in (-ANGLE_BUTEE, -ANGLE_MAX, -10, -5, 0, 5, 10, ANGLE_MAX, ANGLE_BUTEE):
        th = math.radians(a)
        print(f"  {a:+5.0f}°  manivelle {math.degrees(angle_manivelle(th)):+6.1f}°  réduction {rapport(th):.2f}")
    red = min(rapport(math.radians(a)) for a in range(-15, 16))
    print(f"Réduction minimale sur ±{ANGLE_MAX:.0f}° : {red:.2f}\n")
    for masse, h in CAS:
        d = dimensionnement(masse, h)
        print(f"Corps {masse:.0f} kg, CdG à {h * 100:.0f} cm : statique à 15° {d['statique']:.1f} N·m ; "
              f"inertie {d['i_pivot']:.2f} kg·m² ;\n  la base bascule à {d['alpha_bascule']:.1f} rad/s², "
              f"on borne à {d['alpha']:.1f} → pointe à l'axe {d['pointe']:.1f} N·m ; "
              f"un geste de 10° prend {d['t_10deg']:.2f} s (pointe {d['v_10deg']:.0f} °/s)")
        for nom, (nominal, crete, tr_min) in MOTEURS.items():
            ok_stat = nominal * red >= d["statique"]
            ok_pointe = crete * red >= d["pointe"]
            vit = tr_min * 6 / max(rapport(0), red)
            print(f"    {nom:13s} à l'axe : {nominal * red:5.1f} nominal / {crete * red:5.1f} crête N·m, "
                  f"{vit:4.0f} °/s à vide → tient la pose sans ressort : {'oui' if ok_stat else 'NON'} ; "
                  f"pointe : {'oui' if ok_pointe else 'NON'}")
    dessin()
    print(f"\n{SORTIE}")


if __name__ == "__main__":
    main()
