"""Geste G5 : les pilotes — sim : comportement en mémoire ; matériel : absent, jamais d'exception."""
import os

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
