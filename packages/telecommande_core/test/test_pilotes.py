"""Geste G5 : les pilotes — sim : comportement en mémoire ; matériel : sans chemin, absent, jamais
d'exception ; aucun pilote matériel n'obéit à une entrée d'essai (D42). Le détail de l'écran et du
toucher matériels : test_pilotes_materiel.py."""
import ast
import os
import sys
import time

import pytest
from PIL import Image

import faux_materiel
from conftest import MONO
from telecommande_core import ecran, reglages
from telecommande_core.pilotes import ecran_fb, materiel, sim
from theatre_gabarit import pilotes as gabarit
from vues import vues

CONFIG = reglages.valider({})            # chemins vides : toutes les familles matérielles absentes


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


BIBLIOTHEQUES_MATERIELLES = {"numpy", "evdev", "serial", "fcntl"}


def _imports_au_chargement(noeud):
    """Les modules importés quand le fichier est CHARGÉ : tout sauf le corps des fonctions."""
    for enfant in ast.iter_child_nodes(noeud):
        if isinstance(enfant, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        if isinstance(enfant, ast.Import):
            yield from (alias.name.split(".")[0] for alias in enfant.names)
        elif isinstance(enfant, ast.ImportFrom) and enfant.module:
            yield enfant.module.split(".")[0]
        yield from _imports_au_chargement(enfant)


@pytest.mark.parametrize("fichier", sorted(f.name for f in (MONO / "packages" / "telecommande_core" /
                                                            "telecommande_core" / "pilotes").glob("*.py")))
def test_aucun_pilote_n_importe_une_bibliotheque_materielle_au_chargement(fichier):
    """Décision 44 : numpy, evdev, pyserial importés À L'APPEL ; le paquet s'importe sans eux (PC, CI)."""
    arbre = ast.parse((PILOTES / fichier).read_text(encoding="utf-8"))
    assert set(_imports_au_chargement(arbre)) & BIBLIOTHEQUES_MATERIELLES == set()


def test_les_pilotes_materiels_importent_leur_bibliotheque_a_l_appel():
    """Le parcours voit bien les imports dans les fonctions : il ne passe pas à côté par construction."""
    dans_les_fonctions = set()
    for fichier in ("ecran_fb.py", "toucher_evdev.py", "serie.py"):
        for f in ast.walk(ast.parse((PILOTES / fichier).read_text(encoding="utf-8"))):
            if isinstance(f, ast.FunctionDef):
                dans_les_fonctions |= {a.name for i in ast.walk(f) if isinstance(i, ast.Import) for a in i.names}
    assert {"numpy", "evdev", "serial"} <= dans_les_fonctions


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
    """`AbsentMateriel` (materiel.py) est parti en c-4 avec la dernière famille sans pilote (spec L4 §13.8)."""
    trouvees = {(fichier, methode) for fichier, _, methode, _ in _methodes_d_essai()}
    assert {("ecran_fb.py", "figer"), ("toucher_evdev.py", "injecter"), ("serie.py", "injecter")} <= trouvees


@pytest.mark.parametrize("fichier, classe, methode, corps", _methodes_d_essai(),
                         ids=lambda v: v if isinstance(v, str) else "")
def test_injecter_et_figer_d_un_pilote_materiel_n_ont_aucun_corps(fichier, classe, methode, corps):
    """(a) Lu dans l'arbre syntaxique : docstring seule (ou `pass`, `...` des protocoles de base.py)."""
    inertes = [i for i in corps if isinstance(i, ast.Pass)
               or (isinstance(i, ast.Expr) and isinstance(i.value, ast.Constant))]
    assert inertes == corps, f"{fichier} {classe}.{methode} fait quelque chose"


@pytest.fixture
def materiel_branche(tmp_path, monkeypatch):
    """Le pilote construit par `materiel.fabrique`, ses périphériques FACTICES branchés, et ce que
    chacun a émis. Chaque sous-lot c-1 à c-4 branche ici le périphérique factice de sa famille
    (chemin dans la config, ce qu'il émet), et les deux tests qui suivent le jugent sans autre
    changement. c-1 : l'écran (un framebuffer 720 × 480 factice) et le toucher (un appui sur la
    croix haut-gauche, (20, 20) à l'écran) ; c-2 : le manche (un port série, une trame : fader gauche
    à fond, droit au centre mesuré) ; c-4 : le gant (un port série, la touche 2 = `stop` enfoncée)."""
    fb, sysfs = faux_materiel.framebuffer(tmp_path)
    monkeypatch.setattr(ecran_fb, "SYSFS", sysfs)
    toucher = faux_materiel.Toucher()
    monkeypatch.setitem(sys.modules, "evdev", faux_materiel.evdev({"/faux/toucher": toucher}))
    port, gant = faux_materiel.Port(), faux_materiel.Port()
    monkeypatch.setitem(sys.modules, "serial", faux_materiel.serial({"/faux/manche": port, "/faux/gant": gant}))
    config = reglages.valider({"ecran": {"fb": str(fb)},
                               "toucher": {"peripherique": "/faux/toucher",
                                           "coins": {k: list(v) for k, v in faux_materiel.COINS.items()}},
                               "manche": {"modele": "faders", "port": "/faux/manche", "centre": [-169, -146],
                                          "zone_morte": 150},
                               "gant": {"port": "/faux/gant", "touches": {"suivant": 0, "stop": 2, "stop_impro": 5,
                                                                          "c_est_moi": 9, "regard_libre": 11}}})
    pilotes = materiel.fabrique(config)
    for serie in (pilotes.manche, pilotes.gant):
        serie.lecteur._fil.join(2)                        # l'ouverture du port se fait dans son fil…
        assert serie.lire() == []                         # … et le tic suivant l'adopte (rien d'émis encore)
    toucher.emettre(faux_materiel.APPUI_HAUT_GAUCHE)
    port.emettre(b"R;3;1000;-146;00;95\n")
    gant.emettre(b"G;0;000;3a\nG;1;004;44\n")            # relâchée, puis la touche 2 (stop) enfoncée
    assert [f.sante() for f in (pilotes.ecran, pilotes.toucher, pilotes.manche, pilotes.gant)] == ["ok"] * 4
    return pilotes, {"toucher": [(20, 20)], "gant": ["stop"], "manche": [(1.0, 0.0)]}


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
