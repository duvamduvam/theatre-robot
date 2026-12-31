"""Forme des fils du catalogue (theatre_contrats.fils, lot L4c, D27). Valeurs attendues gravées en dur."""
import pytest

from theatre_contrats import fils

BON = {"label": "lacrimosa", "audio": "didier20/lacrimosa.mp3", "duration": 9000}


def test_un_fil_valide_passe_tel_quel():
    f = [{"nom": "didier20_bis", "repliques": [BON, {"label": "oeil", "animation": "eye-left"}]}]
    assert fils.decoder(f) == (f, 0)


@pytest.mark.parametrize("r", [
    {"audio": "a.mp3"},                                   # sans label : levait dans le rendu (KeyError)
    "pas un objet",                                       # TypeError
    {"label": 42, "audio": "a.mp3"},                      # AttributeError dans ecran.py
    {"label": "x"},                                       # ni audio ni animation
    {"label": "x", "audio": ""},
    {"label": "x", "animation": None},
    {"label": "x", "audio": "a.mp3", "duration": "5000"},  # le champ time du StringTime : un entier
    {"label": "x", "audio": "a.mp3", "duration": -1},
    {"label": "x", "audio": "a.mp3", "duration": 86_400_001},     # plus d'un jour
    {"label": "x", "audio": "a.mp3", "duration": True},
    {"label": "x", "audio": "a.mp3", "duration": 1.5},
])
def test_une_replique_mal_formee_est_ecartee_et_comptee(r):
    assert fils.replique_valide(r) is False
    assert fils.decoder([{"nom": "f", "repliques": [BON, r]}]) == ([{"nom": "f", "repliques": [BON]}], 1)


@pytest.mark.parametrize("brut, attendu", [
    (None, ([], 1)), ({"nom": "f"}, ([], 1)), ([], ([], 0)),
    (["x", {"nom": 3, "repliques": [BON]}, {"nom": "f", "repliques": "x"}], ([], 3)),
    ([{"nom": "vide", "repliques": []}], ([], 1)),
    ([{"nom": "tout_faux", "repliques": [{"audio": "a"}, 7]}], ([], 3)),
])
def test_fils_mal_formes(brut, attendu):
    assert fils.decoder(brut) == attendu


def test_les_cles_en_trop_sont_ignorees_et_le_fil_reconstruit():
    assert fils.decoder([{"nom": "f", "autre": 1, "repliques": [dict(BON, x=1)]}]) == (
        [{"nom": "f", "repliques": [dict(BON, x=1)]}], 0)
    assert fils.replique_valide({"label": "", "animation": "a"}) is True     # l'écrivain prend toute clé JSON
