"""Contrat du partenaire de scène en sim (lot T101) : valeurs GRAVÉES, jamais recalculées."""
import pytest

from theatre_contrats import partenaire, topics


def test_topics_et_constantes_graves():
    assert (topics.SCENE_PARTENAIRE, topics.SIM_PARTENAIRE_CMD) == ("scene/partenaire", "sim/partenaire_cmd")
    assert (partenaire.ID, partenaire.ALIAS, partenaire.DESC) == ("partenaire", ("moi",), "ton partenaire")
    assert (partenaire.DEMI_TAILLE_M, partenaire.FRAICHEUR_S) == (0.25, 2.0)


def test_position_aller_retour():
    texte = partenaire.encoder_position(3.14159, -2.0, 1234)
    assert texte == '{"x": 3.142, "y": -2.0, "repere": "monde", "t_ms": 1234}'
    assert partenaire.lire_position(texte) == (3.142, -2.0)


@pytest.mark.parametrize("texte", [
    "pas du json",
    "[1, 2]",
    '{"x": 1, "y": 2}',                                   # repère absent
    '{"x": 1, "y": 2, "repere": "robot"}',                # repère relatif : jamais une cible
    '{"x": "1", "y": 2, "repere": "monde"}',              # chaîne
    '{"x": true, "y": 2, "repere": "monde"}',             # booléen
    '{"x": NaN, "y": 2, "repere": "monde"}',              # non fini
    '{"x": 1e999, "y": 2, "repere": "monde"}',            # infini
    '{"y": 2, "repere": "monde"}',                        # x manquant
])
def test_positions_refusees(texte):
    with pytest.raises(ValueError):
        partenaire.lire_position(texte)


def test_commande_aller_retour():
    assert partenaire.encoder_commande(-1, 1) == '{"dx": -1, "dy": 1}'
    assert partenaire.lire_commande('{"dx": -1, "dy": 1}') == (-1, 1)
    assert partenaire.lire_commande('{"dx": 0, "dy": 0}') == (0, 0)


@pytest.mark.parametrize("texte", [
    "pas du json",
    '{"dx": 2, "dy": 0}',          # pas une direction : une vitesse
    '{"dx": 0.5, "dy": 0}',
    '{"dx": 1.0, "dy": 0}',        # flottant : la page envoie des entiers
    '{"dx": true, "dy": 0}',
    '{"dx": 1}',                   # dy manquant
    '{"dx": "1", "dy": 0}',
])
def test_commandes_refusees(texte):
    with pytest.raises(ValueError):
        partenaire.lire_commande(texte)
