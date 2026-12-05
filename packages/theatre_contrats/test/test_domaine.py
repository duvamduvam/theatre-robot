"""Lecture du domaine ROS (theatre_contrats.domaine, D12, L5-2b). Valeurs gravées.
Mutations (05/12) : faire accepter 42 dans est_sim -> test_est_sim_seulement_43 ; remplacer le
fullmatch ASCII par int(texte) -> test_illisible_jamais_43 (« 4_3 », « +43 », « ٤٣ »)."""
import pytest

from theatre_contrats.domaine import DOMAINE_ROBOT, DOMAINE_SIM, est_sim, lire_domaine


def test_constantes():
    assert DOMAINE_SIM == 43
    assert DOMAINE_ROBOT == 42


@pytest.mark.parametrize("valeur, attendu", [
    ("43", 43), (43, 43), (" 43 ", 43), ("\t43\n", 43), ("043", 43), ("42", 42), (42, 42), (0, 0)])
def test_lisible(valeur, attendu):
    assert lire_domaine(valeur) == attendu


@pytest.mark.parametrize("valeur", [
    None, "", "  ", "abc", "4_3", "+43", "43.0", "4 3", "43x", "٤٣", "４３",
    True, False, -1, 43.0])
def test_illisible_jamais_43(valeur):
    assert lire_domaine(valeur) is None
    assert est_sim(valeur) is False


@pytest.mark.parametrize("valeur, attendu", [
    ("43", True), (43, True), (" 43 ", True), ("043", True),
    ("42", False), (42, False), ("44", False), ("0", False), (None, False)])
def test_est_sim_seulement_43(valeur, attendu):
    assert est_sim(valeur) is attendu
