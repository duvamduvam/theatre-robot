"""Geste G3 : les réglages — le YAML de la machine chargé = dictionnaire gravé ; bornes refusées."""
import pytest

from conftest import MONO, PKG
from telecommande_core import reglages
from telecommande_core.reglages import ReglagesError


def test_defauts_surs_du_package_graves():
    assert reglages.charger(PKG / "config" / "telecommande.yaml") == {"ecran": {"png": ""}, "rendu_ms": 200}


def test_fichier_de_la_machine_grave():
    """Le câblage de la sim (lu tel quel par le conteneur) : le PNG sort par le dossier des journaux."""
    assert reglages.charger(MONO / "machines" / "telecommande" / "telecommande.yaml") == {
        "ecran": {"png": "/home/ros2_ws/log/ecran.png"}, "rendu_ms": 200}


def test_fichier_vide_ou_none_donne_les_defauts():
    assert reglages.valider(None) == {"ecran": {"png": ""}, "rendu_ms": 200}
    assert reglages.valider({}) == {"ecran": {"png": ""}, "rendu_ms": 200}


@pytest.mark.parametrize("rendu", [100, 1000])
def test_rendu_aux_bornes_admis(rendu):
    assert reglages.valider({"rendu_ms": rendu})["rendu_ms"] == rendu


@pytest.mark.parametrize("brut", [
    {"rendu_ms": 99}, {"rendu_ms": 1001}, {"rendu_ms": 200.0}, {"rendu_ms": True}, {"rendu_ms": "200"},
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
