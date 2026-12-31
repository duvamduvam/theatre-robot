"""Nœud `wheels_bridge` (didier_drive.wheels_bridge_node) sous le rclpy FACTICE partagé
(tests/factices/rclpy_factice.py, D36), et l'écrivain unique de `cmd_vel_remote` — lot L4d-1a, D24
(spec L4 décision 29) ; chez didier_drive depuis L5-1 (D5).

L'entrée 100 du mux contourne le corps sûr : elle n'a qu'un écrivain, la télécommande neuve. Le pont
ne garde que la branche des animations (`anim` vrai -> cmd_vel_anim, comme avant) ; un `wheels` hors
animation est ignoré et dit au journal, une fois par seconde au plus. Valeurs écrites EN DUR.
"""
import ast
import json
import logging
import pathlib
import types

import pytest
import yaml

import rclpy_factice
from theatre_contrats import bugs_joues

PACKAGES = pathlib.Path(__file__).resolve().parents[2]


@pytest.fixture
def pont(monkeypatch):
    banc = rclpy_factice.installer(monkeypatch)
    m = banc.importer("didier_drive.wheels_bridge_node")
    horloge = {"t": 100.0}
    monkeypatch.setattr(m, "time", types.SimpleNamespace(monotonic=lambda: horloge["t"]))
    n = m.WheelsBridgeNode()
    n.horloge = horloge
    return n


def _wheels(valeur, anim):
    return types.SimpleNamespace(msg=json.dumps(valeur), time=0, anim=anim)


def test_un_seul_editeur_cmd_vel_anim_et_aucun_cmd_vel_remote(pont):
    assert set(pont.publishers) == {"cmd_vel_anim"}
    assert set(pont.abonnements) == {"wheels"}
    assert pont.abonnements["wheels"].type is rclpy_factice.StringTime
    assert not hasattr(pont, "speed_factor")


def test_anim_vrai_sort_sur_cmd_vel_anim_comme_avant(pont):
    recevoir = pont.abonnements["wheels"].rappel
    recevoir(_wheels([0.5, 0.5], True))
    recevoir(_wheels([-0.5, 0.5], True))
    recevoir(_wheels("stop", True))
    sortis = [(t.linear.x, t.angular.z) for t in pont.publishers["cmd_vel_anim"].messages]
    # DiffDrive(0,58 m, 1,0 m/s) : (0,5 ; 0,5) = 0,5 m/s tout droit ; (-0,5 ; 0,5) = 1/0,58 rad/s.
    assert sortis == [(0.5, 0.0), (0.0, pytest.approx(1.0 / 0.58)), (0.0, 0.0)]


def test_un_bug_joue_a_la_cinematique_du_pont(pont):
    """theatre_contrats.bugs_joues borne l'angle d'un bug avec SA copie des deux constantes ; à la consigne la
    plus forte qu'il admet, le pont sort 1,0 rad/s, le plafond d'un pivot au corps sûr de la sim."""
    assert (pont.diff_drive.wheel_separation, pont.diff_drive.max_wheel_speed) == (0.58, 1.0)
    assert (bugs_joues.VOIE_M, bugs_joues.VITESSE_ROUE_MS, bugs_joues.ROUES_MAX) == (0.58, 1.0, 0.29)
    pont.abonnements["wheels"].rappel(_wheels([-0.29, 0.29], True))
    sorti = pont.publishers["cmd_vel_anim"].messages[0]
    assert (sorti.linear.x, sorti.angular.z) == (0.0, pytest.approx(1.0))
    sim = yaml.safe_load((PACKAGES.parent / "machines/sim/robot/corps_sur.yaml").read_text(encoding="utf-8"))
    assert sim["couverture"]["w_max_aveugle"] == 1.0


@pytest.mark.parametrize("texte", ["pas du json", "[" * 100000, "1" * 5000], ids=["illisible", "imbrique", "entier_geant"])
def test_un_texte_illisible_ne_tue_pas_le_pont(pont, texte):
    message = _wheels("stop", True)
    message.msg = texte
    pont.abonnements["wheels"].rappel(message)
    assert pont.publishers["cmd_vel_anim"].messages == []


def test_le_reglage_de_vitesse_n_a_plus_d_effet(pont):
    """`speed_factor` est parti avec la branche (fait 4) : les animations sortent à pleine échelle."""
    recevoir = pont.abonnements["wheels"].rappel
    recevoir(_wheels({"speed": 50}, False))
    recevoir(_wheels({"speed": 50}, True))
    recevoir(_wheels([0.5, 0.5], True))
    assert [t.linear.x for t in pont.publishers["cmd_vel_anim"].messages] == [0.5]


@pytest.mark.parametrize("valeur", ["forward", [0.4, 0.4], {"left": 50, "right": 50}])
def test_anim_faux_rien_ne_sort(pont, valeur):
    pont.abonnements["wheels"].rappel(_wheels(valeur, False))
    assert pont.publishers["cmd_vel_anim"].messages == []


def test_le_stop_d_une_sequence_coupe_tout_de_suite_sur_cmd_vel_anim(pont, caplog):
    """B1 (décision de David du 30/11) : animations_node.send_msgs publie `json.dumps("stop")` avec
    `anim` faux à chaque fin de séquence : un Twist nul immédiat sur cmd_vel_anim, jamais rien sur
    cmd_vel_remote, et pas l'avertissement « ignoré »."""
    recevoir = pont.abonnements["wheels"].rappel
    with caplog.at_level(logging.WARNING):
        recevoir(types.SimpleNamespace(msg=json.dumps([0.8, 0.8]), time=3000, anim=True))
        recevoir(types.SimpleNamespace(msg='"stop"', time=0, anim=False))
    sortis = [(t.linear.x, t.angular.z) for t in pont.publishers["cmd_vel_anim"].messages]
    assert sortis == [(0.8, 0.0), (0.0, 0.0)]
    assert "cmd_vel_remote" not in pont.publishers and caplog.records == []


def test_anim_faux_dit_au_journal_une_fois_par_seconde_au_plus(pont, caplog):
    recevoir = pont.abonnements["wheels"].rappel
    with caplog.at_level(logging.WARNING):
        for t in (100.0, 100.5, 100.999):
            pont.horloge["t"] = t
            recevoir(_wheels("forward", False))
        assert len(caplog.records) == 1
        pont.horloge["t"] = 101.0
        recevoir(_wheels("forward", False))
        assert len(caplog.records) == 2
    assert "ignoré" in caplog.records[0].getMessage()


# ---------------------------------------------------------------- un seul écrivain dans packages/
def _editeurs_cmd_vel_remote():
    """Les fichiers .py de packages/ (hors tests) qui créent un éditeur sur cmd_vel_remote : par son
    nom en littéral, ou par la constante du contrat (CMD_VEL_REMOTE)."""
    trouves = set()
    for p in PACKAGES.rglob("*.py"):
        if "test" in p.parts or "__pycache__" in p.parts:
            continue
        arbre = ast.parse(p.read_text(encoding="utf-8"))
        noms = {n.targets[0].id for n in ast.walk(arbre) if isinstance(n, ast.Assign)
                and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant)
                and n.value.value == "cmd_vel_remote"}
        for appel in ast.walk(arbre):
            if isinstance(appel, ast.Call) and ast.unparse(appel.func).endswith("create_publisher"):
                texte = ast.unparse(appel)
                if "cmd_vel_remote" in texte or "CMD_VEL_REMOTE" in texte or any(n in texte for n in noms):
                    trouves.add(p.relative_to(PACKAGES).parts[0])
    return trouves


def test_un_seul_editeur_de_cmd_vel_remote_dans_packages():
    assert _editeurs_cmd_vel_remote() == {"telecommande_core"}


def test_un_payload_casse_coupe_ou_se_tait_mais_ne_tue_jamais_le_pont(pont):
    """T310 : `[null, 0]` levait dans le rappel, le nœud sortait et personne ne le relance."""
    recevoir = pont.abonnements["wheels"].rappel
    for brut in ("[null, 0]", "[NaN, NaN]", '{"left": "x", "right": 1}'):
        recevoir(types.SimpleNamespace(msg=brut, time=0, anim=True))
    for brut in ("[" * 100_000, "{", "", "null", "[]", "[1, 2, 3]", "3"):
        recevoir(types.SimpleNamespace(msg=brut, time=0, anim=True))
    assert [(t.linear.x, t.angular.z) for t in pont.publishers["cmd_vel_anim"].messages] == [(0.0, 0.0)] * 3
