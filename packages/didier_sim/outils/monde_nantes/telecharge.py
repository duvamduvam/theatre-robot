#!/usr/bin/env python3
"""Télécharge les sources ouvertes du monde « nantes » (environ 130 Mo), hors du dépôt.

    python3 telecharge.py ~/tmp/didier/travaux/nantes-src

IGN (Géoplateforme, Licence Ouverte Etalab 2.0), OpenStreetMap (ODbL), ambientCG (CC0).
"""
import io
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

X0, Y0, X1, Y1, S = 353600, 6687500, 355100, 6688700, 300
WMS = ("https://data.geopf.fr/wms-r/wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS={}&STYLES=&CRS=EPSG:2154"
       "&BBOX={},{},{},{}&WIDTH={}&HEIGHT={}&FORMAT={}")
WFS = ("https://data.geopf.fr/wfs/ows?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&TYPENAMES=BDTOPO_V3:{}"
       f"&OUTPUTFORMAT=application/json&SRSNAME=EPSG:2154&COUNT=3000&BBOX={X0},{Y0},{X1},{Y1},EPSG:2154")
OSM = "https://api.openstreetmap.org/api/0.6/map?bbox=-1.5770,47.1975,-1.5600,47.2085"
TEXTURES = ("Concrete034", "PavingStones128", "Gravel023", "Rust004", "Planks021")


def lit(url):
    req = urllib.request.Request(url, headers={"User-Agent": "curl/8.5", "Accept": "*/*"})
    return urllib.request.urlopen(req, timeout=90).read()


def main():
    d = Path(sys.argv[1]).expanduser()
    d.mkdir(parents=True, exist_ok=True)
    ni, nj = (X1 - X0) // S, (Y1 - Y0) // S
    taches = {"osm.xml": OSM}
    for i in range(ni):
        for j in range(nj):
            b = (X0 + i * S, Y0 + j * S, X0 + i * S + S, Y0 + j * S + S)
            taches[f"t_{i}_{j}.jpg"] = WMS.format("ORTHOIMAGERY.ORTHOPHOTOS", *b, 1500, 1500, "image/jpeg")
            taches[f"mnh_{i}_{j}.bil"] = WMS.format("IGNF_LIDAR-HD_MNH_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93", *b, 600, 600,
                                                    "image/x-bil;bits=32")
    for t in ("surface_hydrographique", "batiment"):
        taches[t + ".json"] = WFS.format(t)
    for n in TEXTURES:
        taches[n + ".zip"] = f"https://ambientcg.com/get?file={n}_1K-JPG.zip"

    def une(kv):
        f = d / kv[0]
        if not f.exists():
            f.write_bytes(lit(kv[1]))
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(une, taches.items()))
    for n in TEXTURES:
        zipfile.ZipFile(io.BytesIO((d / f"{n}.zip").read_bytes())).extractall(d / "tex" / n)
    sol, mnh = Image.new("RGB", (ni * 1500, nj * 1500)), np.zeros((nj * 600, ni * 600), "f4")
    for i in range(ni):
        for j in range(nj):
            k = nj - 1 - j
            sol.paste(Image.open(d / f"t_{i}_{j}.jpg"), (i * 1500, k * 1500))
            mnh[k * 600:(k + 1) * 600, i * 600:(i + 1) * 600] = np.fromfile(d / f"mnh_{i}_{j}.bil", "<f4").reshape(600, 600)
    sol.save(d / "sol.png", compress_level=1)
    np.save(d / "mnh.npy", mnh)
    print(f"{len(taches)} fichiers dans {d}")


if __name__ == "__main__":
    main()
