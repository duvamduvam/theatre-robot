"""SoundObject lance le VRAI lecteur et l'arrête vraiment (lot B2a, 25/12).

Avant : `os.system("mpg123 …")` dans un multiprocessing.Process ; stop() tuait le Process, pas mpg123,
qui jouait jusqu'au bout. Ici `mpg123` est un faux, trouvé par le PATH comme dans la sim : il note son
pid et ses arguments, puis dort. Aucun son n'est émis."""
import os
import sys
import time
import types

import pytest

FAUX_LECTEUR = """#!/bin/sh
echo $$ > "$JOURNAL.pid"
for a; do echo "$a"; done > "$JOURNAL.args"
readlink /proc/$$/fd/0 > "$JOURNAL.stdin"
exec sleep ${DUREE:-30}
"""


def attendre(condition, delai=3.0):
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        if condition():
            return True
        time.sleep(0.01)
    return False


def vivant(pid):
    """Un zombie (fini, jamais attendu) compte comme présent : /proc le garde."""
    return os.path.exists(f"/proc/{pid}")


@pytest.fixture
def module(monkeypatch):
    # Bibliothèques son du Pi, absentes de l'hôte ; la lecture n'en utilise aucune.
    monkeypatch.setitem(sys.modules, "simpleaudio", types.ModuleType("simpleaudio"))
    monkeypatch.setitem(sys.modules, "playsound", types.SimpleNamespace(playsound=None))
    monkeypatch.setitem(sys.modules, "pydub", types.SimpleNamespace(AudioSegment=None, playback=None))
    monkeypatch.delitem(sys.modules, "dadou_utils_ros.audios.sound_object", raising=False)
    from dadou_utils_ros.audios import sound_object
    yield sound_object
    sys.modules.pop("dadou_utils_ros.audios.sound_object", None)


@pytest.fixture
def lecteur(tmp_path, monkeypatch):
    faux = tmp_path / "bin" / "mpg123"
    faux.parent.mkdir()
    faux.write_text(FAUX_LECTEUR)
    faux.chmod(0o755)
    journal = tmp_path / "journal"
    monkeypatch.setenv("JOURNAL", str(journal))
    monkeypatch.setenv("PATH", f"{faux.parent}:{os.environ['PATH']}")

    def lire(suffixe):
        chemin = tmp_path / f"journal.{suffixe}"
        assert attendre(lambda: chemin.exists() and chemin.read_text().endswith("\n"))
        return chemin.read_text().splitlines()
    return lire


def test_le_stop_tue_le_lecteur_sans_zombie(module, lecteur):
    son = module.SoundObject("/audios/a.mp3", duration=30)
    son.play()
    pid = int(lecteur("pid")[0])
    assert vivant(pid) and son.en_cours()
    debut = time.monotonic()
    son.stop()
    assert time.monotonic() - debut < 0.1              # le nœud n'attend rien
    assert attendre(lambda: not vivant(pid), 1.0)
    assert son.en_cours() is False
    son.stop()                                          # déjà arrêté : rien


def test_memes_options_fichier_en_dernier_sans_shell(module, lecteur):
    """Le nom vient des données : un espace ou un « ; » reste UN argument."""
    module.SoundObject("/audios/ouha-mais le chili; touch x.mp3", duration=30).play()
    pid = int(lecteur("pid")[0])
    assert lecteur("args") == ["-o", "alsa:hw:0,0", "-q", "/audios/ouha-mais le chili; touch x.mp3"]
    assert lecteur("stdin") == ["/dev/null"]
    os.kill(pid, 9)


def test_fini_de_lui_meme_ni_zombie_ni_exception(module, lecteur, monkeypatch):
    monkeypatch.setenv("DUREE", "0")
    son = module.SoundObject("/audios/a.mp3", duration=30)
    son.play()
    pid = int(lecteur("pid")[0])
    assert attendre(lambda: not vivant(pid))
    assert son.en_cours() is False
    son.stop()


def test_lecteur_absent_une_erreur_au_journal(module, monkeypatch, tmp_path, caplog):
    monkeypatch.setenv("PATH", str(tmp_path))
    son = module.SoundObject("/audios/a.mp3", duration=30)
    son.play()
    assert son.en_cours() is False
    son.stop()
    assert any("mpg123" in r.getMessage() for r in caplog.records if r.levelname == "ERROR")
