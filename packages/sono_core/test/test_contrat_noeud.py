"""Geste G6 : contrat du nœud sono (spec L3 §5) — noms, types, QoS GRAVÉS ; liste des `if` du
nœud ; launch au namespace absolu. Le nœud et le launch importent rclpy / launch : on lit leur
SOURCE (AST), motif didier_corps_sur/test/test_contrat_node.py."""
import ast

from conftest import MONO, PKG
from sono_core import contrat

NOEUD = PKG / "sono_core" / "noeud.py"
LAUNCH = PKG / "launch" / "sono.launch.py"
GABARIT = MONO / "packages" / "theatre_gabarit" / "theatre_gabarit"


def _src(p):
    return p.read_text(encoding="utf-8")


def test_noms_graves():
    assert (contrat.NOM_APPAREIL, contrat.NOM_NOEUD) == ("sono", "sono")
    assert (contrat.AUDIO, contrat.RELAIS, contrat.ETAT, contrat.DIAGNOSTICS) == (
        "sono/audio", "sono/relais", "sono/etat", "diagnostics")
    assert contrat.TOPICS == ("sono/audio", "sono/relais", "sono/etat", "diagnostics")
    assert contrat.STOP == "stop"


def test_noms_venus_de_theatre_contrats():
    from theatre_contrats import topics
    assert (contrat.ETAT, contrat.AUDIO, contrat.RELAIS) == (
        topics.SONO_ETAT, topics.SONO_AUDIO, topics.SONO_RELAIS)


def test_types_graves():
    st = "theatre_interfaces/msg/StringTime"
    assert contrat.TYPES == {"sono/audio": st, "sono/relais": st, "sono/etat": st,
                             "diagnostics": "diagnostic_msgs/msg/DiagnosticArray"}


def test_qos_gravees_et_celles_du_gabarit():
    assert contrat.QOS == {"sono/audio": (True, 10, False), "sono/relais": (True, 10, False),
                           "sono/etat": (True, 1, True), "diagnostics": (True, 10, False)}
    noeud = _src(GABARIT / "noeud.py")
    # ordres : volatile(10) ; état : latched() ; diagnostics : fiable 10 (profondeur entière).
    assert "_sur_message, qos.volatile(10))" in noeud
    assert 'appareils.REGISTRE[self.appareil]["etat"], qos.latched())' in noeud
    assert "create_publisher(DiagnosticArray, DIAGNOSTICS, 10)" in noeud
    q = _src(MONO / "packages" / "theatre_contrats" / "theatre_contrats" / "qos.py")
    assert "QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)" in q
    assert "QoSProfile(depth=depth)" in q


def test_aucune_regle_dans_le_noeud():
    tests = [ast.unparse(n.test) for n in ast.walk(ast.parse(_src(NOEUD)))
             if isinstance(n, (ast.If, ast.IfExp))]
    assert tests == ["__name__ == '__main__'"]


def test_un_abonnement_par_ordre():
    appels = [ast.unparse(n) for n in ast.walk(ast.parse(_src(NOEUD)))
              if isinstance(n, ast.Call) and ast.unparse(n.func) == "app.abonner"]
    assert appels == ["app.abonner(contrat.AUDIO, regles.audio)",
                      "app.abonner(contrat.RELAIS, regles.relais)"]
    assert "use_sim_time" not in _src(NOEUD)


def test_launch_par_le_gabarit_namespace_absolu():
    appel = [ast.unparse(n) for n in ast.walk(ast.parse(_src(LAUNCH)))
             if isinstance(n, ast.Call) and ast.unparse(n.func) == "groupe_appareil"]
    assert appel == ["groupe_appareil('sono_core', 'sono_node', 'sono', config_defaut('sono', 'sono'))"]
    lancement = _src(GABARIT / "lancement.py")
    assert 'PushRosNamespace(["/", LaunchConfiguration("robot_name")])' in lancement
    assert 'DeclareLaunchArgument("pilote", default_value="materiel"' in lancement
    assert "use_sim_time" not in _src(LAUNCH)


def test_executable_et_config_par_defaut():
    setup = _src(PKG / "setup.py")
    assert "'sono_node = sono_core.noeud:main'" in setup
    from theatre_gabarit.lancement import config_defaut
    assert config_defaut("sono", "sono") == "/home/ros2_ws/src/sono/conf/sono.yaml"


def test_la_sono_importe_les_quatre_modules_du_gabarit():
    """Règle d'émergence (spec L3 décision 2) : rien dans la bibliothèque que la sono n'utilise."""
    sources = "\n".join(_src(p) for p in PKG.rglob("*.py") if "__pycache__" not in p.parts)
    for module in ("noeud", "pilotes", "lancement", "essais"):
        assert f"theatre_gabarit.{module} import" in sources or \
            f"from theatre_gabarit import {module}" in sources, module


def test_la_sono_garde_l_horloge_monotone_et_recoit_la_murale_a_part():
    """T5 : le gabarit donne une horloge MONOTONE à la logique ; la sono ne passe pas `horloge_ms`
    (donc pas de murale pour ses durées) et ne reçoit `murale_ms` que pour publier `debut_ms`."""
    arbre = ast.walk(ast.parse(NOEUD.read_text(encoding="utf-8")))
    appels = {ast.unparse(n.func): n for n in arbre if isinstance(n, ast.Call)}
    assert "horloge_ms" not in [k.arg for k in appels["NoeudAppareil"].keywords]
    assert ast.unparse(appels["logique.Sono"].args[-1]) == "murale_ms"
