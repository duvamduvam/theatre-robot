"""Geste G3 : les réglages — le YAML de la machine chargé = dictionnaire gravé ; bornes refusées.
Le plafond de vitesse (L4b) : 0,25 m/s et 1,0 rad/s dans la conf de la machine, jamais au-delà des
maxima du robot (0,5 m/s, 1,0 rad/s : `max_linear` / `max_angular` du pont web, spec L4 décision 17)."""
import pytest

from conftest import MONO, PKG
from telecommande_core import reglages
from telecommande_core.reglages import ReglagesError


MANCHE = {"modele": "boitier", "lineaire_max": 0.25, "angulaire_max": 1.0}


def test_defauts_surs_du_package_graves():
    assert reglages.charger(PKG / "config" / "telecommande.yaml") == {"ecran": {"png": ""}, "rendu_ms": 200,
                                                                      "manche": MANCHE}


def test_fichier_de_la_machine_grave():
    """Le câblage de la sim (lu tel quel par le conteneur) : le PNG sort par le dossier des journaux."""
    assert reglages.charger(MONO / "machines" / "telecommande" / "telecommande.yaml") == {
        "ecran": {"png": "/home/ros2_ws/log/ecran.png"}, "rendu_ms": 200, "manche": MANCHE}


def test_fichier_vide_ou_none_donne_les_defauts():
    assert reglages.valider(None) == {"ecran": {"png": ""}, "rendu_ms": 200, "manche": MANCHE}
    assert reglages.valider({}) == {"ecran": {"png": ""}, "rendu_ms": 200, "manche": MANCHE}


def test_faders_et_plafonds_aux_bornes_admis():
    assert reglages.valider({"manche": {"modele": "faders", "lineaire_max": 0.5, "angulaire_max": 1}})["manche"] == {
        "modele": "faders", "lineaire_max": 0.5, "angulaire_max": 1.0}
    assert reglages.valider({"manche": {"lineaire_max": 0.01}})["manche"] == {
        "modele": "boitier", "lineaire_max": 0.01, "angulaire_max": 1.0}


# rendu_ms s'arrête à 500 (L4b) : un rendu vieux de plus de 1 s désarme le manche, la période laisse la marge.
@pytest.mark.parametrize("rendu", [100, 500])
def test_rendu_aux_bornes_admis(rendu):
    assert reglages.valider({"rendu_ms": rendu})["rendu_ms"] == rendu


@pytest.mark.parametrize("brut", [
    {"rendu_ms": 99}, {"rendu_ms": 501}, {"rendu_ms": 200.0}, {"rendu_ms": True}, {"rendu_ms": "200"},
    {"manche": {"lineaire_max": 0.51}}, {"manche": {"angulaire_max": 1.01}}, {"manche": {"lineaire_max": 0}},
    {"manche": {"lineaire_max": -0.1}}, {"manche": {"lineaire_max": float("nan")}},
    {"manche": {"lineaire_max": float("inf")}}, {"manche": {"lineaire_max": True}},
    {"manche": {"lineaire_max": "0.25"}}, {"manche": {"modele": "gant"}}, {"manche": {"vitesse": 1}},
    {"manche": "boitier"},
    {"ecran": {"png": 3}}, {"ecran": {"png": "x", "fb": "/dev/fb1"}}, {"ecran": "x"},
    {"inconnue": 1}, ["liste"], "texte",
])
def test_refus_lisible(brut):
    with pytest.raises(ReglagesError):
        reglages.valider(brut)


def test_fichier_absent_ou_yaml_casse(tmp_path):
    with pytest.raises(ReglagesError, match="illisibles"):
        reglages.charger(tmp_path / "absent.yaml")
    casse = tmp_path / "casse.yaml"
    casse.write_text("a: [1, 2\n")
    with pytest.raises(ReglagesError, match="illisibles"):
        reglages.charger(casse)


def test_le_refus_est_une_valueerror_donc_sortie_code_2():
    assert issubclass(ReglagesError, ValueError)
