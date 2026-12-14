"""Verdicts de machines/sim/validate-objets.sh (lot O1) rejoués HORS sim sur des captures
fabriquées — revue O1 du 19/11 : l'épreuve E1d acceptait un CONTACT (arrêt à 1,2-1,8 m du centre
du banc, dont l'emprise vaut 1,1 m et Didier balaie 0,5 m). On exécute le bloc python de verdicts
TEL QU'IL EST dans le script (extrait du heredoc), sur une pose d'arrêt donnée.

Lot S4-f (14/12, T118) : l'arrêt se mesure au BORD de l'emprise rectangle du banc (chantiers.yaml :
x de 35,28 à 37,12, y de 2,155 à 2,665), plus au centre (36,2 ; 2,496) avec un rayon d'emprise de 1,1 m.
Les poses sont posées depuis le coin (35,28 ; 2,155) vers le sud-ouest : leur distance au bord est
celle au coin. Mêmes trois familles qu'avant, valeurs déplacées de 1,1 m (l'ancien rayon d'emprise).

Mutations (doivent rougir) :
  - E1d revenu à « 0,1 <= d <= 0,7 »          -> test_e1d_contact_echoue (0,45 m passerait)
  - tolérance élargie à ± 0,6 sans jeu minimal -> test_e1d_contact_echoue (le jeu ≥ 0,2 m est la vraie
    garde contre le contact)
  - STANDOFF_BANC à 1,0 (sans la garde du corps sûr, A0-4) -> test_e1d_arret_dans_la_bande_arret_
    du_corps_sur_echoue
  - distance prise au centre (ancien BANC) au lieu du bord -> test_e1d_arret_a_distance_de_jeu_reussit
"""
import json
import math
import pathlib
import re
import subprocess
import sys

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parents[4] / "machines" / "sim" / "validate-objets.sh"
BANC_COIN = (35.28, 2.155)     # coin du rectangle du banc, point du bord le plus proche au sud-ouest


def _bloc_verdicts() -> str:
    """Le SECOND heredoc python du script : celui qui relit les captures et rend les verdicts."""
    blocs = re.findall(r"<<'EOF'\n(.*?)\nEOF\n", SCRIPT.read_text(encoding="utf-8"), re.S)
    assert len(blocs) == 2, "validate-objets.sh : deux heredocs python attendus (pilote, verdicts)"
    return blocs[1]


def _verdict_e1d(tmp_path, distance_m):
    """Didier arrêté à `distance_m` du bord du banc, face au coin -> ligne E1d rendue."""
    cap = tmp_path / "cap"
    cap.mkdir()
    angle = math.radians(200.0)               # arrivée depuis le sud-ouest, comme en sim
    x, y = BANC_COIN[0] + distance_m * math.cos(angle), BANC_COIN[1] + distance_m * math.sin(angle)
    cap_deg = math.degrees(math.atan2(BANC_COIN[1] - y, BANC_COIN[0] - x))
    (cap / "pilote.json").write_text(json.dumps({"e1": 100.0, "e1_fin": 130.0, "e1_pose": [x, y, cap_deg],
                                                 "e1_tableau": {}, "gestes": []}), encoding="utf-8")
    (cap / "journal.jsonl").write_text("", encoding="utf-8")
    regie = tmp_path / "regie.jsonl"
    regie.write_text("", encoding="utf-8")
    script = tmp_path / "verdicts.py"
    script.write_text(_bloc_verdicts(), encoding="utf-8")
    out = subprocess.run([sys.executable, "-I", str(script), str(cap), "/didier", str(regie)],
                         capture_output=True, text=True, timeout=30)
    lignes = [l for l in out.stdout.splitlines() if "E1d" in l]
    assert len(lignes) == 1, out.stdout + out.stderr
    return lignes[0]


@pytest.mark.parametrize("distance_m", [0.1, 0.4, 0.5, 0.69])
def test_e1d_contact_echoue(tmp_path, distance_m):
    # 0,5 m du bord = Didier 0,5 : contact ; en dessous de 0,7 m, moins de 0,2 m de jeu.
    ligne = _verdict_e1d(tmp_path, distance_m)
    assert ligne.lstrip().startswith("❌"), ligne
    if distance_m <= 0.5:
        assert "CONTACT" in ligne


@pytest.mark.parametrize("distance_m", [0.71, 1.0, 1.19])
def test_e1d_arret_dans_la_bande_arret_du_corps_sur_echoue(tmp_path, distance_m):
    # A0-4 (22/11) : standoff 1,5 depuis le bord = max(1,5 ; garde du corps sûr 0,90 + 0,5). Un arrêt à
    # 1,0 m met l'avant de la caisse à 1,0 − 0,30 = 0,70 m du banc, à la limite de la bande ARRET
    # (0,60) avec la tolérance d'arrivée : c'est ce qui a garé Didier en ARRET (CONV D5, 21/11).
    assert _verdict_e1d(tmp_path, distance_m).lstrip().startswith("❌")


@pytest.mark.parametrize("distance_m", [1.21, 1.5, 1.79])
def test_e1d_arret_a_distance_de_jeu_reussit(tmp_path, distance_m):
    ligne = _verdict_e1d(tmp_path, distance_m)
    assert ligne.lstrip().startswith("✅"), ligne
