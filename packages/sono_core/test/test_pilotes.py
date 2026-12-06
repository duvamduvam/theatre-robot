"""Geste G5 : pilotes de la sono (spec L3 §5) — sim : fin de lecture à la durée du manifeste
(horloge injectée) ; matériel : commande EXACTE lancée (faux exécutable en tête du PATH),
SIGTERM puis SIGKILL à 300 ms, PCF8574 absent -> `absent` sans exception."""
import os
import stat
import sys
import time

import pytest

from sono_core.pilotes import base, materiel, sim

REGLAGES = {"audio": {"audios_dir": "/a", "manifeste": "/m.json"},
            "relais": {"pcf8574_adresse": 32,
                       "cut_voice": {"canal": 0, "tenue_ms": 500, "actif": "haut"},
                       "rideau": {"canal": 3, "tenue_ms": 100, "actif": "bas"}}}


# --- sim ----------------------------------------------------------------------------------
class Horloge:
    def __init__(self):
        self.t = 0

    def __call__(self):
        return self.t


def test_fabrique_sim_composite():
    p = sim.fabrique((REGLAGES, {}))
    assert isinstance(p, base.Pilotes)
    assert (type(p.audio).__name__, type(p.relais).__name__) == ("AudioSim", "RelaisSim")
    assert p.audio.sante() == "ok" and p.relais.sante() == "ok"


def test_sim_fin_de_lecture_a_la_duree_du_manifeste():
    h = Horloge()
    # Bilan L3d : la fabrique reçoit la configuration (réglages, manifeste) et prépare les familles.
    p = sim.fabrique((REGLAGES, {"bugs-joues/begaiement.wav": 2160, "x.mp3": None}), h)
    assert p.audio.disponible("nimporte/quoi.wav") is True
    h.t = 1000
    p.audio.jouer("bugs-joues/begaiement.wav")
    h.t = 3159
    assert p.audio.en_cours() is True
    h.t = 3160
    assert p.audio.en_cours() is False


def test_sim_horloge_par_defaut_insensible_au_recul_de_l_heure_murale(monkeypatch):
    """T5 : la durée d'une lecture sim se mesure à l'horloge monotone ; reculer l'heure du PC ne la rallonge pas."""
    monotone = [100.0]
    murale = [1_700_000_000.0]
    monkeypatch.setattr(time, "monotonic", lambda: monotone[0])
    monkeypatch.setattr(time, "time", lambda: murale[0])
    p = sim.fabrique((REGLAGES, {"x.wav": 2000}))
    p.audio.jouer("x.wav")
    murale[0] -= 3600
    monotone[0] += 2.0
    assert p.audio.en_cours() is False


def test_sim_duree_inconnue_jusqu_a_l_arret():
    h = Horloge()
    p = sim.fabrique((REGLAGES, {"x.mp3": None}), h)
    p.audio.jouer("x.mp3")
    h.t = 10 ** 9
    assert p.audio.en_cours() is True
    p.audio.arreter()
    assert p.audio.en_cours() is False


def test_sim_relais_en_memoire():
    p = sim.fabrique((REGLAGES, {}))
    p.relais.ecrire(0, True)
    p.relais.ecrire(3, False)
    assert p.relais.canaux == {0: True, 3: False}


# --- matériel : audio ------------------------------------------------------------------------
FAUX = """#!{py}
import os, signal, sys, time
with open(os.environ["JOURNAL_SONO"], "a") as f:
    f.write(os.path.basename(sys.argv[0]) + " " + " ".join(sys.argv[1:]) + "\\n")
if os.environ.get("SOURD_A_SIGTERM"):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
time.sleep(float(os.environ.get("DUREE_SONO", "0")))
sys.exit(int(os.environ.get("CODE_SONO", "0")))
"""


@pytest.fixture
def faux_lecteurs(tmp_path, monkeypatch):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    for nom in ("mpg123", "aplay"):
        f = bin_ / nom
        f.write_text(FAUX.format(py=sys.executable), encoding="utf-8")
        f.chmod(f.stat().st_mode | stat.S_IEXEC)
    journal = tmp_path / "journal"
    monkeypatch.setenv("PATH", f"{bin_}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("JOURNAL_SONO", str(journal))
    cartes = tmp_path / "cartes"
    cartes.write_text(" 0 [Device         ]: USB-Audio - USB Audio Device\n", encoding="utf-8")
    audios = tmp_path / "audios"
    (audios / "bugs-joues").mkdir(parents=True)
    (audios / "bugs-joues" / "begaiement.wav").write_bytes(b"RIFF")
    (audios / "didier20").mkdir()
    (audios / "didier20" / "superbe-jack.mp3").write_bytes(b"ID3")
    a = materiel.AudioMateriel(cartes=str(cartes))
    a.preparer({"audio": {"audios_dir": str(audios), "manifeste": "/m.json"}, "relais": {}}, {})
    return a, journal, audios


def _attendre_fin(a, delai_s=5.0):
    fin = time.monotonic() + delai_s
    while a.en_cours() and time.monotonic() < fin:
        time.sleep(0.01)


def test_commande_exacte_wav_et_mp3(faux_lecteurs):
    a, journal, audios = faux_lecteurs
    a.jouer("bugs-joues/begaiement.wav")
    _attendre_fin(a)
    a.jouer("didier20/superbe-jack.mp3")
    _attendre_fin(a)
    assert journal.read_text(encoding="utf-8").splitlines() == [
        f"aplay -q {audios}/bugs-joues/begaiement.wav",
        f"mpg123 -q {audios}/didier20/superbe-jack.mp3"]
    assert a.sante() == "ok"


def test_disponible_lit_le_disque(faux_lecteurs):
    a, _, _ = faux_lecteurs
    assert a.disponible("bugs-joues/begaiement.wav") is True
    assert a.disponible("bugs-joues/absent.wav") is False


def test_fin_de_lecture_par_sortie_du_processus(faux_lecteurs, monkeypatch):
    a, _, _ = faux_lecteurs
    monkeypatch.setenv("DUREE_SONO", "0.3")
    a.jouer("bugs-joues/begaiement.wav")
    assert a.en_cours() is True
    _attendre_fin(a)
    assert a.en_cours() is False and a.sante() == "ok"


def test_sigterm_suffit(faux_lecteurs, monkeypatch):
    a, _, _ = faux_lecteurs
    monkeypatch.setenv("DUREE_SONO", "30")
    a.jouer("bugs-joues/begaiement.wav")
    time.sleep(0.2)                         # le faux lecteur a démarré
    t0 = time.monotonic()
    a.arreter()
    assert time.monotonic() - t0 < 0.25
    assert a.proc.returncode == -15 and a.en_cours() is False and a.sante() == "ok"


def test_sourd_a_sigterm_tue_par_sigkill_a_300_ms(faux_lecteurs, monkeypatch):
    a, _, _ = faux_lecteurs
    monkeypatch.setenv("DUREE_SONO", "30")
    monkeypatch.setenv("SOURD_A_SIGTERM", "1")
    a.jouer("bugs-joues/begaiement.wav")
    time.sleep(0.3)                         # le signal est ignoré avant qu'on l'envoie
    t0 = time.monotonic()
    a.arreter()
    duree = time.monotonic() - t0
    assert 0.3 <= duree < 0.6
    assert materiel.DELAI_SIGKILL_S == 0.3
    assert a.proc.returncode == -9 and a.sante() == "ok"


def test_lecture_sortie_en_erreur(faux_lecteurs, monkeypatch):
    a, _, _ = faux_lecteurs
    monkeypatch.setenv("CODE_SONO", "1")
    a.jouer("bugs-joues/begaiement.wav")
    _attendre_fin(a)
    assert a.sante() == "erreur"
    monkeypatch.setenv("CODE_SONO", "0")
    a.jouer("bugs-joues/begaiement.wav")    # la lecture suivante lève l'erreur
    assert a.sante() == "ok"


def test_lecteur_introuvable_erreur_sans_exception(faux_lecteurs, monkeypatch):
    a, _, _ = faux_lecteurs
    monkeypatch.setenv("PATH", "/nexiste/pas")
    a.jouer("bugs-joues/begaiement.wav")
    assert a.en_cours() is False and a.sante() == "erreur"
    a.jouer("x.ogg")                        # extension sans lecteur
    assert a.sante() == "erreur"
    a.arreter()


@pytest.mark.parametrize("contenu,present", [
    (" 0 [Device         ]: USB-Audio - USB Audio Device\n", True),
    ("--- no soundcards ---\n", False), ("", False), (None, False)])
def test_carte_son(tmp_path, contenu, present):
    f = tmp_path / "cartes"
    if contenu is not None:
        f.write_text(contenu, encoding="utf-8")
    assert materiel.carte_presente(str(f)) is present
    assert materiel.AudioMateriel(cartes=str(f)).sante() == ("ok" if present else "absent")


# --- matériel : relais -----------------------------------------------------------------------
class FauxPcf:
    def __init__(self, leve=False):
        self.ecrits, self.leve = [], leve

    def write_pin(self, broche, valeur):
        if self.leve:
            raise OSError("bus I2C")
        self.ecrits.append((broche, valeur))


def test_pcf8574_absent_sans_exception(monkeypatch):
    # Le vrai chemin d'import : sur le PC, `board` ou la lib Adafruit manquent.
    monkeypatch.setitem(sys.modules, "board", None)
    r = materiel.RelaisMateriel()
    r.preparer(REGLAGES, {})
    r.ecrire(0, True)
    assert r.sante() == "absent"


def test_pcf8574_sans_carte_a_l_adresse():
    def ouvrir(adresse):
        raise ValueError(f"No I2C device at address: {hex(adresse)}")
    r = materiel.RelaisMateriel(ouvrir)
    r.preparer(REGLAGES, {})
    assert r.sante() == "absent"


def test_pcf8574_adresse_et_polarite():
    ouverts, pcf = [], FauxPcf()
    r = materiel.RelaisMateriel(lambda adresse: ouverts.append(adresse) or pcf)
    r.preparer(REGLAGES, {})
    r.ecrire(0, True)
    r.ecrire(0, False)
    r.ecrire(3, True)       # rideau actif BAS
    r.ecrire(3, False)
    assert ouverts == [0x20]
    assert pcf.ecrits == [(0, True), (0, False), (3, False), (3, True)]
    assert r.sante() == "ok"


def test_pcf8574_ecriture_en_echec_erreur():
    r = materiel.RelaisMateriel(lambda adresse: FauxPcf(leve=True))
    r.preparer(REGLAGES, {})
    r.ecrire(0, True)
    assert r.sante() == "erreur"


def test_fabrique_materiel_s_importe_sur_le_pc():
    p = materiel.fabrique((REGLAGES, {}))
    assert (type(p.audio).__name__, type(p.relais).__name__) == ("AudioMateriel", "RelaisMateriel")
    # Bilan L3d : préparé par la fabrique avec la configuration reçue ; PCF8574 introuvable sur le PC.
    assert p.audio.audios_dir == "/a" and p.relais.actif_haut == {0: True, 3: False}
    assert p.relais.sante() == "absent"
