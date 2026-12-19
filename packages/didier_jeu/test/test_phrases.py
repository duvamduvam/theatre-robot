"""Les phrases du journal du jeu (T151) : une demande de geste se dit comme la bouche la lit
(corps_etat.geste_dit), jamais en `repr` de dict. Valeurs attendues gravées en littéral."""
from conftest import fabriquer  # noqa: F401  (met les chemins du mono-dépôt dans sys.path)

from didier_jeu import phrases


def test_demande_tourner_vers_dit_l_objet_pas_le_dict():
    assert phrases.demande({"cmd": "tourner_vers", "objet": "poster_bizarre", "id": "carte/poster",
                            "origine": "didier"}) == "te tourner vers « poster bizarre »"


def test_demande_tourner_dit_le_cote():
    assert phrases.demande({"cmd": "tourner", "angle_deg": -90.0}) == "tourner de 90° à droite"
    assert phrases.demande({"cmd": "tourner", "angle_deg": 180}) == "tourner de 180° à gauche"


def test_demande_garde_repartir_pour_go():
    assert phrases.demande("go") == "repartir"


def test_action_bouche_dit_la_demande_du_detail():
    assert phrases.action("bouche", None, {"demande": {"cmd": "tourner", "angle_deg": 90.0}}) == \
        "faire ce qu'il a dit (tourner de 90° à gauche)"
