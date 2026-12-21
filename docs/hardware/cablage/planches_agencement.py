"""Planches de validation du plan d'agencement : un ensemble d'éléments par page, sous quatre
angles (demande de David, 21/12 : valider les ensembles un par un, FreeCAD n'est pas toujours
simple).

Usage : python3 planches_agencement.py [dossier]   (défaut : ~/tmp/didier/travaux/planches-agencement)
  → <dossier>/NN-*.png, index.html (à ouvrir dans le navigateur) et planches.pdf

Lit agencement.FCStd (régénéré d'abord par agencement_freecad.py --sans-ouvrir) : les planches
montrent exactement le plan que FreeCAD ouvre. Les images ne vont pas dans le dépôt (lourdes,
régénérables).
"""
import html
import json
import os
import subprocess
import sys
from pathlib import Path

import csv

import agencement_freecad as AF
import longueurs as L

ICI = Path(__file__).resolve().parent
C = AF.CALQUES

# (fichier, titre, calques montrés en couleur, ce qu'il faut regarder)
PLANCHES = [
    ("01-caisse-roues", "Caisse, roues et moteurs", [C[0], C[1]], "roues, moteurs, encombrement de la caisse"),
    ("02-pack-24v", "Pack et chaîne 24 V moteurs", [C[2]], "pack, fusible général, relais 40 A, SmartDrive, barres"),
    ("03-convertisseurs", "Convertisseurs", [C[3]], "SD-50 et SD-150 sur leur râtelier"),
    ("04-distribution", "Distribution (bas du torse)", [C[4]], "boîtes contrôle et audio, rail 12 V audio"),
    ("05-torse", "Torse : pans fixes, tablette", [C[5]], "octogone, pans, tablette"),
    ("06-porte", "Porte (tout ce qui est dessus)", [C[6]], "ampli, mixette, isolateur, HP, charnière"),
    ("07-etages-cartes", "Étages, rails et cartes", [C[7], C[8], C[14]], "étages 320/430, cartes et leurs connecteurs J"),
    ("08-pi-reseau", "Pi et réseau", [C[9]], "Pi 4, Pi 5, routeur"),
    ("09-audio-etage", "Audio de l'étage, klaxon", [C[10]], "VoiceTone, BLX4, klaxon et son relais"),
    ("10-securite-facade", "Sécurité et façade", [C[11]], "armement, coup-de-poing, dos, lidar"),
    ("11-tete-bras", "Tête et bras", [C[12]], "servos des bras, cou, arceau"),
    ("12-chemins", "Chemins de câbles", [C[13]], "colonnes, ceintures, lisses, passe-fils"),
    ("13-fils-puissance", "Fils puissance", [C[17], C[15]], "trajets rouges, bornes, repères"),
    ("14-fils-logique", "Fils logique", [C[18], C[15]], "trajets bleus, bornes, repères"),
    ("15-fils-audio", "Fils audio", [C[19], C[15]], "trajets violets, bornes, repères"),
    ("16-fils-masse", "Fils masse", [C[20], C[15]], "trajets noirs, étoile, repères"),
]
# planche de fils → famille du cahier : ses repères (calque 17, toutes familles mêlées) sont
# montrés, ceux des autres familles non
FAMILLE = {"13-fils-puissance": "puissance", "14-fils-logique": "logique", "15-fils-audio": "audio",
           "16-fils-masse": "masse"}
CONTEXTE = [C[0], C[5]]          # caisse et torse en fantôme sur toutes les planches
VUES = [("avant", "3/4 avant droit"), ("arriere", "3/4 arrière gauche"), ("dessus", "dessus, avant en haut"),
        ("droite", "côté droit, avant à droite")]


def page(sortie: Path) -> None:
    morceaux = ["<!doctype html><meta charset='utf-8'><title>Planches agencement Didier</title>",
                "<style>body{font-family:sans-serif;margin:20px}h2{margin-top:40px;border-top:2px solid #333;"
                "padding-top:10px}.g{display:grid;grid-template-columns:1fr 1fr;gap:8px}figure{margin:0}"
                "img{width:100%;border:1px solid #ccc}figcaption{font-size:13px;color:#555}"
                "nav a{margin-right:12px}</style>",
                "<h1>Plan d'agencement intérieur : planches de validation</h1><nav>"]
    morceaux += [f"<a href='#{f}'>{html.escape(t)}</a>" for f, t, _, _ in PLANCHES]
    morceaux.append("</nav><p>Caisse et torse en fantôme pour se repérer. x vers l'avant (porte), "
                    "y vers la gauche du robot.</p>")
    for f, titre, calques, regarder in PLANCHES:
        morceaux.append(f"<h2 id='{f}'>{html.escape(titre)}</h2><p>À regarder : {html.escape(regarder)}"
                        f"<br><small>calques : {html.escape(', '.join(calques))}</small></p><div class='g'>")
        for v, legende in VUES:
            morceaux.append(f"<figure><a href='{f}-{v}.png'><img src='{f}-{v}.png'></a>"
                            f"<figcaption>{legende}</figcaption></figure>")
        morceaux.append("</div>")
    (sortie / "index.html").write_text("\n".join(morceaux), encoding="utf-8")


def main() -> int:
    sortie = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "tmp/didier/travaux/planches-agencement"
    sortie.mkdir(parents=True, exist_ok=True)
    for vieux in sortie.glob("*.png"):
        vieux.unlink()
    r = subprocess.run([sys.executable, str(ICI / "agencement_freecad.py"), "--sans-ouvrir"])
    if r.returncode:
        return r.returncode
    reperes = {}
    with L.CAHIER.open(encoding="utf-8", newline="") as f:
        for ligne in csv.DictReader(f, delimiter=";"):
            reperes.setdefault(ligne["famille"], []).append(ligne["repere"])
    env = {k: v for k, v in os.environ.items() if k != "LD_LIBRARY_PATH"}
    env.update(QT_QPA_PLATFORM="offscreen", AGENCEMENT_FICHIER=str(AF.SORTIE / "agencement.FCStd"),
               PLANCHES_SORTIE=str(sortie), PLANCHES_CONTEXTE=json.dumps(CONTEXTE),
               PLANCHES_CALQUE_REPERES=C[16],
               PLANCHES=json.dumps([{"fichier": f, "calques": c, "reperes": reperes.get(FAMILLE.get(f), [])}
                                    for f, _, c, _ in PLANCHES]))
    r = subprocess.run([str(AF.FREECAD), str(ICI / "fc_planches.py")], env=env,
                       capture_output=True, text=True, timeout=900)
    attendues = [sortie / f"{f}-{v}.png" for f, _, _, _ in PLANCHES for v, _ in VUES]
    manquantes = [p.name for p in attendues if not p.exists()]
    if manquantes:
        print(r.stdout[-2000:], r.stderr[-2000:])
        print("images manquantes :", manquantes[:5])
        return 1
    page(sortie)
    # PDF : une page par planche, les quatre vues en 2 × 2, titre en tête
    pages = []
    for f, titre, _, _ in PLANCHES:
        p = sortie / f"{f}.page.png"
        subprocess.run(["magick", *[str(sortie / f"{f}-{v}.png") for v, _ in VUES], "-resize", "1000x750",
                        "-bordercolor", "#cccccc", "-border", "1", "-set", "geometry", "+6+6", "miff:-"],
                       check=True, stdout=open(p.with_suffix(".miff"), "wb"))
        subprocess.run(["montage", str(p.with_suffix(".miff")), "-tile", "2x2", "-geometry", "+6+6",
                        "-title", titre, "-pointsize", "36", str(p)], check=True)
        p.with_suffix(".miff").unlink()
        pages.append(str(p))
    subprocess.run(["magick", *pages, str(sortie / "planches.pdf")], check=True)
    for p in pages:
        Path(p).unlink()
    print(f"{len(attendues)} images, {sortie / 'index.html'}, {sortie / 'planches.pdf'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
