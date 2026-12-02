"""Geste G5 : les pilotes — sim : comportement en mémoire ; matériel : absent, jamais d'exception."""
import ast
import os
import time

import pytest
from PIL import Image

from conftest import MONO
from telecommande_core import ecran
from telecommande_core.pilotes import materiel, sim
from theatre_gabarit import pilotes as gabarit
from vues import vues

CONFIG = {"ecran": {"png": ""}, "rendu_ms": 200,
          "manche": {"modele": "boitier", "lineaire_max": 0.25, "angulaire_max": 1.0}}


def test_sim_toucher_file_puis_vide():
    p = sim.fabrique(CONFIG)
    assert p.toucher.lire() == []
    p.toucher.injecter(1, 2)
    p.toucher.injecter(3, 4)
    assert p.toucher.lire() == [(1, 2), (3, 4)]
    assert p.toucher.lire() == []


def test_sim_gant_muet_manche_ok_et_sante():
    p = sim.fabrique(CONFIG)
    assert p.gant.lire() == [] and p.gant.lire() == []
    assert [f.sante() for f in (p.ecran, p.toucher, p.gant, p.manche)] == ["ok"] * 4


def test_sim_ecran_ecrit_le_png_courant_et_atomiquement(tmp_path):
    png = tmp_path / "sous" / "ecran.png"
    p = sim.fabrique({"ecran": {"png": str(png)}, "rendu_ms": 200})
    vue = vues()["ordres"]
    p.ecran.afficher(vue)
    assert Image.open(png).convert("RGB").tobytes() == ecran.rendre(vue).tobytes()
    assert os.listdir(png.parent) == ["ecran.png"]                         # pas de .tmp qui traîne
    p.ecran.afficher(vues()["jeu"])                                         # le fichier est REMPLACÉ
    assert Image.open(png).convert("RGB").tobytes() == ecran.rendre(vues()["jeu"]).tobytes()


def test_sim_ecran_sans_chemin_ne_garde_que_l_image_en_memoire(tmp_path):
    p = sim.fabrique(CONFIG)
    p.ecran.afficher(vues()["jeu"])
    assert p.ecran.derniere.size == (480, 320) and list(tmp_path.iterdir()) == []


def test_materiel_est_absent_sans_exception():
    p = materiel.fabrique(CONFIG)
    assert [f.sante() for f in (p.ecran, p.toucher, p.gant, p.manche)] == ["absent"] * 4
    p.ecran.afficher({"cle": "n'importe quoi"})          # rien à dessiner : jamais d'exception
    p.toucher.injecter(1, 2)                              # un toucher d'essai ne vaut que pour la sim
    assert p.toucher.lire() == [] and p.gant.lire() == []


def test_choisir_refuse_la_sim_hors_domaine_43():
    fabriques = {"sim": sim.fabrique, "materiel": materiel.fabrique}
    assert gabarit.choisir("sim", fabriques, "43", CONFIG).toucher.lire() == []
    with pytest.raises(gabarit.PiloteRefuse):
        gabarit.choisir("sim", fabriques, "42", CONFIG)
    assert gabarit.choisir("materiel", fabriques, "42", CONFIG).manche.sante() == "absent"


def test_le_module_materiel_n_importe_aucune_bibliotheque_materielle():
    source = (MONO / "packages" / "telecommande_core" / "telecommande_core" / "pilotes" / "materiel.py").read_text()
    assert "import evdev" not in source and "import serial" not in source and "import fcntl" not in source


def test_sim_manche_file_puis_vide():
    p = sim.fabrique(CONFIG)
    assert p.manche.lire() == []
    p.manche.injecter(0.0, 1.0)
    p.manche.injecter(-0.5, 0.25)
    assert p.manche.lire() == [(0.0, 1.0), (-0.5, 0.25)]
    assert p.manche.lire() == []


def test_sim_ecran_fige_bloque_le_prochain_rendu_seulement(monkeypatch):
    jeu, dodos = vues()["jeu"], []
    monkeypatch.setattr(sim.time, "sleep", dodos.append)
    p = sim.fabrique(CONFIG)
    p.ecran.figer(1500)
    p.ecran.afficher(jeu)
    p.ecran.afficher(jeu)
    assert dodos == [1.5, 0.0]


def test_materiel_manche_muet_et_ecran_jamais_fige():
    p = materiel.fabrique(CONFIG)
    p.manche.injecter(0.0, 1.0)                          # une position d'essai ne vaut que pour la sim
    p.ecran.figer(1500)
    assert p.manche.lire() == [] and p.manche.sante() == "absent"


# --- L4d-1c c-0 (spec L4 décision 49, D42) : aucun pilote matériel n'obéit à une entrée d'essai -------
# Seconde barrière derrière `abonner_sim` (L5-1b) : en domaine 42, un toucher ou une position venus du
# réseau n'atteignent la logique par AUCUN pilote matériel. Les classes sont TROUVÉES en parcourant
# pilotes/ (hors sim.py) : un pilote écrit en c-1 à c-4 entre dans le test sans qu'on y pense.
PILOTES = MONO / "packages" / "telecommande_core" / "telecommande_core" / "pilotes"


def _methodes_d_essai():
    """(fichier, classe, méthode, corps) de chaque `injecter` et `figer` écrits dans pilotes/, hors sim.py."""
    trouvees = []
    for fichier in sorted(PILOTES.glob("*.py")):
        if fichier.name == "sim.py":
            continue
        for classe in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))):
            if isinstance(classe, ast.ClassDef):
                trouvees += [(fichier.name, classe.name, f.name, f.body) for f in classe.body
                             if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
                             and f.name in ("injecter", "figer")]
    return trouvees


def test_le_parcours_des_pilotes_trouve_les_methodes_d_essai_du_materiel():
    trouvees = {(fichier, methode) for fichier, _, methode, _ in _methodes_d_essai()}
    assert {("materiel.py", "injecter"), ("materiel.py", "figer")} <= trouvees


@pytest.mark.parametrize("fichier, classe, methode, corps", _methodes_d_essai(),
                         ids=lambda v: v if isinstance(v, str) else "")
def test_injecter_et_figer_d_un_pilote_materiel_n_ont_aucun_corps(fichier, classe, methode, corps):
    """(a) Lu dans l'arbre syntaxique : docstring seule (ou `pass`, `...` des protocoles de base.py)."""
    inertes = [i for i in corps if isinstance(i, ast.Pass)
               or (isinstance(i, ast.Expr) and isinstance(i.value, ast.Constant))]
    assert inertes == corps, f"{fichier} {classe}.{methode} fait quelque chose"


@pytest.fixture
def materiel_branche():
    """Le pilote construit par `materiel.fabrique`, ses périphériques FACTICES branchés, et ce que
    chacun a émis. c-0 : les quatre familles sont `absent`, rien n'est branché ni émis ; chaque
    sous-lot c-1 à c-4 branche ici le périphérique factice de sa famille (chemin dans la config,
    ce qu'il émet), et les deux tests qui suivent le jugent sans autre changement."""
    return materiel.fabrique(CONFIG), {"toucher": [], "gant": [], "manche": []}


@pytest.mark.parametrize("famille", ["toucher", "gant", "manche"])
def test_un_pilote_materiel_ne_rend_que_ce_que_son_peripherique_a_emis(materiel_branche, famille):
    """(b) `injecter(…)` puis `lire()` : rien de l'essai n'arrive à la logique."""
    pilotes, emis = materiel_branche
    pilote = getattr(pilotes, famille)
    for essai in ((418, 290), (0.0, 1.0), (1.0, 1.0)):    # GO au pied de l'écran, manche poussé
        if hasattr(pilote, "injecter"):                     # le gant n'en a pas dans son protocole
            pilote.injecter(*essai)
    assert pilote.lire() == emis[famille]
    assert pilote.lire() == []


def test_figer_ne_retarde_pas_l_ecran_materiel(materiel_branche):
    """(b) `figer(5000)` (l'épreuve « rendu bloqué » de la sim) ne retarde aucun `afficher` : 0,5 s
    laisse dix fois le temps d'un rendu du Pi (26 images/s) et reste sous la règle « écran figé » (1 s)."""
    pilotes, _ = materiel_branche
    pilotes.ecran.figer(5000)
    for vue in (vues()["jeu"], vues()["ordres"]):
        debut = time.monotonic()
        pilotes.ecran.afficher(vue)
        assert time.monotonic() - debut < 0.5
