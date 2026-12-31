"""Mesures de l'épreuve corps_sur (machines/sim/corps_sur_mesures.py, T305), sans ROS : ce qui n'est pas
mesuré rend `nan`, qu'aucun seuil des verdicts CS n'accepte. Valeurs gravées."""
import ast
import math
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest

SIM = Path(__file__).resolve().parents[4] / "machines" / "sim"
sys.path.insert(0, str(SIM))

import corps_sur_mesures as m  # noqa: E402

NAN = float("nan")
DEPART = (10.0, 1.0, 2.0, 0.0)
# 20 Hz de t = 10 à 11,2 : il avance de 1 cm par position.
ODOM = [(10.0 + i * 0.05, 1.0 + i * 0.01, 2.0, 0.0) for i in range(25)]
DISTANCES = [(10.0 + i * 0.05, 0.80 - i * 0.01) for i in range(25)]
CMD = [(10.0 + i * 0.05, 0.0, 0.0) for i in range(101)]


def sans(serie, de, a):
    return [e for e in serie if not de < e[0] < a]


def test_mesures_completes():
    assert m.deplacement(ODOM, DEPART, 10.0, 11.2) == pytest.approx(0.24)
    assert m.dmin(DISTANCES, 10.0, 11.2) == pytest.approx(0.56)
    assert m.cmd_mesure(CMD, 10.0, 15.0) is True


@pytest.mark.parametrize("odom", [
    [], ODOM[:1], ODOM[:12],                        # jamais reçue, une seule, arrêtée en route
    ODOM[12:], sans(ODOM, 10.41, 10.79),            # commencée trop tard, trou de 0,40 s dedans
    ODOM[:5] + [(10.25, NAN, 2.0, 0.0)] + ODOM[6:],
])
def test_deplacement_non_mesure(odom):
    """Constat 8.8 : l'odométrie perdue valait « déplacement nul », accepté par `<= 0.15` (CS2b)."""
    valeur = m.deplacement(odom, DEPART, 10.0, 11.2)
    assert math.isnan(valeur) and not valeur <= 0.15


def test_deplacement_sans_position_de_depart():
    assert math.isnan(m.deplacement(ODOM, None, 10.0, 11.2))


@pytest.mark.parametrize("distances", [
    [], DISTANCES[:12], DISTANCES[12:], sans(DISTANCES, 10.41, 10.79), DISTANCES[:5] + [(10.25, NAN)] + DISTANCES[6:],
])
def test_dmin_non_mesuree(distances):
    """Constat 8.8 : aucune paire position-obstacle valait « distance infinie », acceptée par `>= 0.30` (CS2c)."""
    valeur = m.dmin(distances, 10.0, 11.2)
    assert math.isnan(valeur) and not valeur >= 0.30


def test_trou_admis_a_la_borne():
    assert m.couvre([10.0, 10.25, 10.5], 10.0, 10.75, 0.25) is True
    assert m.couvre([10.0, 10.25, 10.5], 10.0, 10.76, 0.25) is False
    assert m.couvre([], 10.0, 10.1, 0.25) is False


def test_consignes_non_mesurees():
    assert m.cmd_mesure([], 10.0, 15.0) is False
    assert m.cmd_mesure(CMD[:50], 10.0, 15.0) is False                 # muet les 2,5 dernières secondes
    assert m.cmd_mesure(sans(CMD, 11.0, 12.1), 10.0, 15.0) is False
    assert m.cmd_mesure(CMD[:3] + [(10.15, NAN, 0.0)] + CMD[4:], 10.0, 15.0) is False
    assert m.cmd_mesure(sans(CMD, 11.0, 11.5), 10.0, 15.0) is True     # la tenue d'une consigne (0,5 s)


def _pilote():
    """(arbre, méthodes de mesure du Pilote) du Python embarqué dans validate-corps-sur.sh, sans ROS."""
    script = (SIM / "validate-corps-sur.sh").read_text(encoding="utf-8")
    arbre = ast.parse(script.split("<<'EOF'\n", 1)[1].split("\nEOF\n")[0])
    fonctions = [f for f in ast.walk(arbre) if isinstance(f, ast.FunctionDef) and f.name in ("pres", "dmin_vraie", "deplacement")]
    espace = {"math": math, "mesures": m}
    exec(compile(ast.Module(fonctions, []), "validate-corps-sur", "exec"), espace)
    return arbre, espace


def test_le_pilote_ne_rend_plus_ni_zero_ni_infini_sans_mesure():
    _, espace = _pilote()
    perdu = SimpleNamespace(odom=ODOM[:3], distances_vraies=lambda *a: [])     # l'odométrie a cessé après 10,1 s
    assert math.isnan(espace["deplacement"](perdu, 11.0, 12.2))
    assert math.isnan(espace["dmin_vraie"](perdu, 11.0, 12.2, [], 0.15))
    sain = SimpleNamespace(odom=ODOM, distances_vraies=lambda *a: DISTANCES)
    assert espace["deplacement"](sain, 10.0, 11.2) == pytest.approx(0.24)
    assert espace["dmin_vraie"](sain, 10.0, 11.2, [], 0.15) == pytest.approx(0.56)


def test_les_epreuves_passent_par_ces_mesures():
    """CS2b ; CS2c et CS13 ; CS5, CS8b et CS9a (« aucune consigne non nulle ») ; CS14 et CS15 dans corps_sur_pivot."""
    def appels(arbre):
        return Counter(a.attr for a in ast.walk(arbre) if isinstance(a, ast.Attribute)
                       and isinstance(a.value, ast.Name) and a.value.id == "mesures")
    assert appels(_pilote()[0]) == {"deplacement": 1, "dmin": 2, "cmd_mesure": 3}
    assert appels(ast.parse((SIM / "corps_sur_pivot.py").read_text(encoding="utf-8"))) == {"dmin": 1, "cmd_mesure": 1}


def _verdict(nom):
    """La condition du verdict `nom` de validate-corps-sur.sh, telle quelle : espace -> valeur."""
    condition, = [a.args[0] for a in ast.walk(_pilote()[0]) if isinstance(a, ast.Call)
                  and getattr(a.func, "id", None) == "verdict" and isinstance(a.args[1], ast.JoinedStr)
                  and a.args[1].values[0].value.startswith(nom)]
    code = compile(ast.Expression(condition), nom, "eval")
    return lambda **espace: bool(eval(code, dict(espace, mesures=m, math=math)))


def _cmd(duree):
    return [(10.0 + i * 0.05, 0.0, 0.0) for i in range(round(duree / 0.05) + 1)]


@pytest.mark.parametrize("deplacements, bon", [((0.1, 0.15), True), ((0.1, 0.16), False), ((0.1, NAN), False), ((NAN, 0.1), False)])
def test_cs2b_refuse_un_deplacement_non_mesure(deplacements, bon):
    assert _verdict("CS2b")(tous=[{"deplacement": d} for d in deplacements]) is bon


@pytest.mark.parametrize("recul_vu, motif, duree, bon", [
    ([], "recul_aveugle", 31.5, True), ([], "recul_aveugle", 30.0, False), ([], "recul_aveugle", 1.0, False),
    ([-0.4], "recul_aveugle", 31.5, False), ([], None, 31.5, False),
])
def test_cs5_mesure_moon_walk_en_entier(recul_vu, motif, duree, bon):
    assert _verdict("CS5")(recul_vu=recul_vu, motif=motif, n=SimpleNamespace(cmd=_cmd(duree)), debut=10.0) is bon


@pytest.mark.parametrize("non_nuls, etat, duree, bon", [
    ([], "VERROU", 3.0, True), ([0.3], "VERROU", 3.0, False), ([], "ARME", 3.0, False), ([], "VERROU", 1.5, False),
])
def test_cs8b_exige_les_trois_preuves(non_nuls, etat, duree, bon):
    n = SimpleNamespace(cmd=_cmd(duree), etat=lambda: {"etat": etat})
    assert _verdict("CS8b")(non_nuls=non_nuls, n=n, t_cont=10.0) is bon


def test_aucun_nom_importe_n_est_reaffecte_dans_le_script():
    """CS6 faisait `mesures = {}` dans l'espace du module importé : CS8b plantait ensuite. Vaut pour tout nom
    importé, fonction ou classe du Python embarqué ; corps_sur_pivot les reçoit par `globals()`."""
    arbre = _pilote()[0]
    figes = {(a.asname or a.name).split(".")[0] for i in ast.walk(arbre)
             if isinstance(i, (ast.Import, ast.ImportFrom)) for a in i.names}
    figes |= {n.name for n in arbre.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    assert {"mesures", "math", "pres"} <= figes
    reaffectes = [(n.id, n.lineno) for n in ast.walk(arbre)
                  if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)) and n.id in figes]
    assert reaffectes == []


@pytest.mark.parametrize("cmd, vus", [
    ([(t, v, w) for t, v, w in CMD if t <= 13.1], 51), ([(11.0, 0.0, 0.0)], 0), ([], 0), (sans(CMD, 11.0, 12.1), 0),
])
def test_cs14_pivot_devant_vide_si_la_consigne_n_est_pas_mesuree(cmd, vus):
    """La vraie fonction de CS14a/b/c, sur un pilote factice : un seul zéro valait « nul pendant 2,5 s »."""
    arbre = ast.parse((SIM / "corps_sur_pivot.py").read_text(encoding="utf-8"))
    fonction = next(f for f in ast.walk(arbre) if isinstance(f, ast.FunctionDef) and f.name == "pivot_devant")
    rien = lambda *a: None  # noqa: E731
    n = SimpleNamespace(obstacle_loin=rien, placer_didier=rien, attendre=rien, poser_obstacle=rien, dormir=rien,
                        source=rien, silence=rien, t=lambda: 10.0, cmd=cmd)
    espace = {"n": n, "mesures": m, "CAISSE": SimpleNamespace(x_avant=0.3), "R_OBSTACLE": 0.15}
    exec(compile(ast.Module([fonction], []), "corps_sur_pivot", "exec"), espace)
    assert len(espace["pivot_devant"](0.40)) == vus
