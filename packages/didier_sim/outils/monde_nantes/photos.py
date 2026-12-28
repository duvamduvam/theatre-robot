#!/usr/bin/env python3
"""Photographie le monde « nantes » sans robot, pour juger le rendu.

    python3 photos.py <dossier de sortie> [vue ...]     (image Docker didier-sim/monde:local)
"""
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

PKG = Path(__file__).resolve().parents[2]
VUES = {  # x, y, z, lacet, tangage (rad, monde)
    "nefs": (30, -28, 1.7, -1.35, -.12), "elephant": (-12, -13, 1.7, -2.55, -.2), "carrousel": (-165, -45, 1.7, 2.35, -.2),
    "mail": (-150, -122, 1.7, -2.92, -.06), "grue": (-318, -148, 1.7, 2.45, -.4), "quai": (-487, -205, 1.7, -2.1, -.02),
    "anneaux": (-566, -350, 1.7, -2.3, -.03), "hangar": (-650, -500, 1.7, -1.75, -.02), "titan": (-727, -655, 1.7, -1.4, -.24),
    "terrasse": (-294, -156.5, 1.5, -2.95, .05), "poubelles": (-84.5, -107.5, 1.5, -2.75, .1), "partenaire": (.6, -1.4, 1.5, -2.72, .1),
    "ciel": (-150, -330, 120, 1.9, .42),
}


def photographie(sortie, sdf, vues, taille=(1280, 720), champ=1.25, avant=""):
    """Rend chaque vue (nom -> x, y, z, lacet, tangage) du monde `sdf` (texte) dans un conteneur jetable."""
    noms, brut = list(vues), sortie / "brut"
    shutil.rmtree(brut, ignore_errors=True)
    brut.mkdir(parents=True)
    cams = ""
    for n, (x, y, z, lacet, tan) in vues.items():
        cams += (f'<model name="cam_{n}"><static>true</static><pose>{x} {y} {z} 0 {tan} {lacet}</pose><link name="l">'
                 f'<sensor name="{n}" type="camera"><always_on>1</always_on><update_rate>2</update_rate><topic>{n}</topic><camera>'
                 f"<horizontal_fov>{champ}</horizontal_fov><image><width>{taille[0]}</width><height>{taille[1]}</height></image>"
                 "<clip><near>0.1</near><far>1500</far></clip>"
                 f"<save enabled='true'><path>/sortie/brut/{n}</path></save></camera></sensor></link></model>\n")
    (sortie / "photos.sdf").write_text(sdf.replace("</world>", cams + "</world>"), encoding="utf8")
    gid = os.stat("/dev/dri/renderD128").st_gid
    subprocess.run(["docker", "run", "--rm", "--name", "nantes-photos", "--network", "none", "--device", "/dev/dri", "--group-add", str(gid),
                    "-e", "GZ_SIM_RESOURCE_PATH=/models:/sortie", "-e", "GZ_IP=127.0.0.1", "-v", f"{PKG}/models:/models:ro",
                    "-v", f"{sortie}:/sortie", "--entrypoint", "bash", "didier-sim/monde:local", "-c",
                    # gz ne rend une caméra que si quelqu'un l'écoute : un abonné par vue, sortie jetée.
                    f"source /opt/ros/jazzy/setup.bash; {avant} gz sim -s -r --headless-rendering -v 2 /sortie/photos.sdf > /sortie/gz.log 2>&1 & "
                    f"source /opt/ros/jazzy/setup.bash; sleep 5; for n in {' '.join(noms)}; do gz topic -e -t $n > /dev/null & done; "
                    f"for i in $(seq 60); do sleep 1; k=0; for n in {' '.join(noms)}; do "
                    "[ $(ls /sortie/brut/$n 2>/dev/null | wc -l) -ge 3 ] && k=$((k+1)); done; "
                    f"[ $k -ge {len(noms)} ] && break; done; gz topic -e -n 1 -t /stats | grep real_time_factor; chmod -R a+rwX /sortie"], check=False)
    for n in noms:
        f = sorted((brut / n).glob("*.png"), key=lambda p: int(re.findall(r"(\d+)\.png", p.name)[0])) if (brut / n).exists() else []
        if f:
            shutil.copy(f[-2:][0], sortie / f"{n}.png")      # la dernière peut être coupée par l'arrêt
        print(n, len(f))


def main():
    sortie = Path(sys.argv[1]).expanduser().resolve()
    photographie(sortie, (PKG / "worlds/nantes.sdf").read_text(encoding="utf8"), {n: VUES[n] for n in sys.argv[2:] or VUES})


if __name__ == "__main__":
    t = time.time()
    main()
    print(f"{time.time() - t:.0f} s")
