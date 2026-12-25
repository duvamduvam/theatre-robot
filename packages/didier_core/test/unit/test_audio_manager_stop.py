"""AudioManager : un STOP reçu UNE fois éteint le son en moins d'une seconde, sans bloquer le nœud, et le
volume revient toujours (lot B2a, 25/12).

Avant : `stopping` retombait dès le premier pas du fondu (volume encore au défaut), donc un STOP seul ne
faisait rien ; un second fondait 1,35 s puis dormait 1 s dans le nœud. Et le lecteur jouait quand même
jusqu'au bout (SoundObject).

Vrais AudioManager et SoundObject ; `mpg123` et `amixer` sont des faux trouvés par le PATH : aucun son,
le volume du PC n'est jamais touché."""
import os
import sys
import time
import types

import pytest

from didier_core.robot_static import (AUDIO_DEVICE_ID, AUDIOS_DIRECTORY, DEFAULT_VOLUME_LEVEL, JSON_AUDIOS,
                                      JSON_AUDIOS_DATAS)
from theatre_contrats.organs import AUDIO

LECTEUR = '#!/bin/sh\nfor f; do :; done\necho "$$ $f" >> "$BANC/lecteurs"\nexec sleep 30\n'
# 20 ms par réglage : deux amixer lancés ensemble pourraient finir dans le désordre.
MELANGEUR = '#!/bin/sh\nsleep 0.02\necho "$*" >> "$BANC/volumes"\n'
TICK_S = 0.05


class Banc:
    def __init__(self, dossier, manager):
        self.dossier, self.manager = dossier, manager

    def lignes(self, nom):
        chemin = self.dossier / nom
        return chemin.read_text().splitlines() if chemin.exists() else []

    def volumes(self):
        return [int(v.split()[-1].rstrip("%")) for v in self.lignes("volumes")]

    def tourner(self, duree_s, jusqu_a=lambda: False):
        """Le minuteur du nœud (50 ms) ; -> secondes écoulées. Aucun tick ne doit bloquer."""
        debut = time.monotonic()
        while time.monotonic() - debut < duree_s and not jusqu_a():
            t = time.monotonic()
            self.manager.process()
            assert time.monotonic() - t < 0.2
            time.sleep(TICK_S)
        return time.monotonic() - debut

    def melangeur_au_repos(self):
        """Attend la fin de l'amixer en cours, si lente que soit la machine (CI du 25/12)."""
        self.tourner(5.0, lambda: self.manager.amixer is None)
        assert self.manager.amixer is None

    def jouer(self, nom):
        deja = len(self.lignes("lecteurs"))
        self.manager.update({AUDIO: nom})
        self.tourner(3.0, lambda: len(self.lignes("lecteurs")) > deja)
        pid, chemin = self.lignes("lecteurs")[-1].split(" ", 1)
        assert chemin.endswith(nom) and vivant(pid)
        return pid

    def stop(self):
        t = time.monotonic()
        self.manager.update({AUDIO: "stop"})
        assert time.monotonic() - t < 0.2


def vivant(pid):
    return os.path.exists(f"/proc/{pid}")


@pytest.fixture
def banc(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "simpleaudio", types.ModuleType("simpleaudio"))
    monkeypatch.setitem(sys.modules, "playsound", types.SimpleNamespace(playsound=None))
    monkeypatch.setitem(sys.modules, "pydub", types.SimpleNamespace(AudioSegment=None, playback=None))
    for nom in ("dadou_utils_ros.audios.sound_object", "didier_core.actions.audio_manager"):
        monkeypatch.delitem(sys.modules, nom, raising=False)
    from didier_core.actions.audio_manager import AudioManager
    binaires = tmp_path / "bin"
    binaires.mkdir()
    for nom, texte in (("mpg123", LECTEUR), ("amixer", MELANGEUR)):
        (binaires / nom).write_text(texte)
        (binaires / nom).chmod(0o755)
    monkeypatch.setenv("PATH", f"{binaires}:{os.environ['PATH']}")
    monkeypatch.setenv("BANC", str(tmp_path))
    audios = tmp_path / "audios"
    audios.mkdir()
    for nom in ("a.mp3", "b.mp3", "fond.mp3"):
        (audios / nom).write_bytes(b"")
    donnees = {"a.mp3": {"duration": 30}, "b.mp3": {"duration": 30}, "fond.mp3": {"duration": 30, "background": True}}
    config = {JSON_AUDIOS: "audios.json", JSON_AUDIOS_DATAS: "datas", AUDIOS_DIRECTORY: f"{audios}/",
              AUDIO_DEVICE_ID: 6, DEFAULT_VOLUME_LEVEL: 50}
    json_manager = types.SimpleNamespace(open_json=lambda nom, *a: donnees if nom == "datas" else {})
    b = Banc(tmp_path, AudioManager(config, json_manager))
    yield b
    for ligne in b.lignes("lecteurs"):
        try:
            os.kill(int(ligne.split()[0]), 9)
        except ProcessLookupError:
            pass
    for nom in ("dadou_utils_ros.audios.sound_object", "didier_core.actions.audio_manager"):
        sys.modules.pop(nom, None)


def test_un_seul_stop_eteint_en_moins_d_une_seconde_et_rend_le_volume(banc):
    pid = banc.jouer("a.mp3")
    banc.stop()
    assert banc.tourner(3.0, lambda: not vivant(pid)) < 1.0
    banc.tourner(0.3)
    volumes = banc.volumes()
    assert min(volumes) < 40 and volumes[-1] == 50        # il a fondu, puis le volume est revenu
    assert banc.lignes("volumes")[0] == "cset numid=6 50%"


def test_un_second_stop_ne_retarde_pas_le_premier(banc):
    pid = banc.jouer("a.mp3")
    banc.stop()
    banc.tourner(0.3)
    banc.stop()
    assert banc.tourner(3.0, lambda: not vivant(pid)) < 0.4


@pytest.mark.parametrize("suivant", ["b.mp3", "a.mp3"])
def test_un_son_lance_pendant_le_fondu_joue_au_volume_normal(banc, suivant):
    ancien = banc.jouer("a.mp3")
    banc.stop()
    banc.tourner(0.2)
    assert min(banc.volumes()) < 50
    nouveau = banc.jouer(suivant)
    banc.tourner(1.0)
    assert not vivant(ancien) and vivant(nouveau)          # le STOP d'avant ne le coupe pas
    assert banc.volumes()[-1] == 50


def test_un_son_remplace_s_arrete(banc):
    ancien = banc.jouer("a.mp3")
    nouveau = banc.jouer("b.mp3")
    banc.tourner(1.0, lambda: not vivant(ancien))
    assert not vivant(ancien) and vivant(nouveau)


def test_un_son_de_fond_survit_au_suivant_mais_pas_au_stop(banc):
    fond = banc.jouer("fond.mp3")
    dessus = banc.jouer("a.mp3")
    banc.tourner(0.2)
    assert vivant(fond) and vivant(dessus)
    banc.stop()
    assert banc.tourner(3.0, lambda: not vivant(fond) and not vivant(dessus)) < 1.0


def test_stop_sans_son_ne_touche_pas_au_volume(banc):
    banc.tourner(0.2)
    banc.stop()
    banc.tourner(0.6)
    assert banc.volumes() == [50]


def test_ni_lecteur_ni_melangeur_aucune_exception(banc, monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    banc.manager.update({AUDIO: "a.mp3"})
    banc.stop()
    banc.tourner(0.6)


def test_un_seul_amixer_a_la_fois(banc):
    """Plus lent que le tick (50 ms) : sans attente, ceux du fondu se chevaucheraient."""
    banc.melangeur_au_repos()                              # celui du démarrage lit encore l'ancien script
    (banc.dossier / "bin" / "amixer").write_text(
        '#!/bin/sh\necho debut >> "$BANC/journal"\nsleep 0.12\necho fin >> "$BANC/journal"\n')
    banc.jouer("a.mp3")
    banc.stop()
    banc.tourner(1.2)
    banc.melangeur_au_repos()
    journal = banc.lignes("journal")
    assert len(journal) >= 6 and journal == ["debut", "fin"] * (len(journal) // 2)


def test_volume_refuse_par_amixer_le_prochain_son_reessaie(banc):
    amixer = banc.dossier / "bin" / "amixer"
    banc.melangeur_au_repos()                              # celui du démarrage a fini
    amixer.write_text(MELANGEUR + "exit 1\n")
    banc.jouer("a.mp3")
    banc.stop()
    banc.tourner(1.0)
    refuses = len(banc.volumes())
    banc.tourner(0.5)
    assert len(banc.volumes()) == refuses and banc.volumes()[-1] == 50      # pas d'essai à chaque tick
    amixer.write_text(MELANGEUR)
    banc.jouer("b.mp3")
    banc.tourner(0.3)
    assert banc.volumes()[refuses:] == [50]


def test_l_anti_rebond_du_contrat_des_bugs_est_celui_du_lecteur(banc):
    """theatre_contrats.bugs_joues refuse un son répété trop tôt : même délai qu'ici."""
    from theatre_contrats import bugs_joues
    assert sys.modules["didier_core.actions.audio_manager"].AudioManager.new_play_timeout == 2000
    assert bugs_joues.ANTI_REBOND_S == 2.0
