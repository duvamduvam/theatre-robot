"""Tests hôte de didier_jeu (sans ROS ni colcon build).

Chemins : le package lui-même, theatre_contrats (contrat commun), dadou_utils_ros (lib partagée),
packages/didier_core (sources relues par test_contrat_node.py) et didier_rehearsal (garde-fou
check_domain du jeu ; VoiceMove du régisseur pour test_ordres_propositions.py).
Lancer : .venv/bin/python -m pytest packages/didier_jeu/test -q
"""
import copy
import os
import sys

import pytest
import yaml

ICI = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(ICI)
MONO = os.path.dirname(os.path.dirname(PKG))
# Données du robot (json/sequences) : data/ du mono-dépôt depuis L1e-4b.
DONNEES = os.path.join(MONO, "data")
for chemin in (PKG, os.path.join(MONO, "packages", "theatre_contrats"),
               os.path.join(MONO, "packages", "dadou_utils_ros"),
               os.path.join(MONO, "packages", "didier_core"),
               os.path.join(MONO, "packages", "didier_rehearsal")):
    if chemin not in sys.path:
        sys.path.insert(0, chemin)

REGLAGES_YAML = os.path.join(PKG, "config", "reglages.yaml")
DEPLACEMENTS_YAML = os.path.join(PKG, "config", "deplacements.yaml")
SEQUENCES = os.path.join(DONNEES, "json", "sequences")


def donnees_reglages():
    with open(REGLAGES_YAML, encoding="utf-8") as f:
        return yaml.safe_load(f)


# Semence du tirage des reprises (lot S1) dans les tests : avec reprise [10, 40] s, les
# durées tirées sont 17,1 s puis 26,3 s puis 21,1 s (random.Random(3), au dixième) — GRAVÉES
# dans les tests qui en dépendent.
GRAINE = 3


def fabriquer(surcharges=None, pools=None, graine=GRAINE, impro=True):
    """Sélecteur sur les VRAIS réglages et le VRAI vocabulaire, avec des
    surcharges pointées {"hysteresis.marge": 0.0} (tests de mutation), des
    pools de séquences factices déterministes et une graine fixe. `impro` : allumée par David, sa page
    ouverte sans fin (I1a : sinon aucune initiative) ; False = tel qu'il démarre, vrai délai de 3 s."""
    from didier_jeu.reglages import Reglages
    from didier_jeu.repertoire import Sequence, charger_deplacements
    from didier_jeu.selecteur import Selecteur
    data = copy.deepcopy(donnees_reglages())
    for chemin, valeur in (surcharges or {}).items():
        node = data
        cles = chemin.split(".")
        for cle in cles[:-1]:
            node = node[cle]
        node[cles[-1]] = valeur
    if pools is None:
        pools = {
            "accueil": [Sequence("bonjour-a", ("bonjour",), 4.0, "a.json", False, True)],
            "spontanee": [Sequence("spont-a", ("random",), 4.0, "s1.json", False, True),
                          Sequence("spont-b", ("random",), 4.0, "s2.json", False, True)],
        }
    if impro:
        data["superviseur"]["impro_silence_max_s"] = float("inf")
    sel = Selecteur(Reglages(data), pools, charger_deplacements(DEPLACEMENTS_YAML), graine=graine)
    if impro:
        sel.sur_impro("on", 0.0)
        sel.vider_sorties()
    return sel


@pytest.fixture
def sel():
    return fabriquer()
