"""Tests de didier_vision/audio/playback.py — I/O PURE injectable, AUCUN vrai
`aplay` lancé : run_cmd est remplacé par un faux constructeur de process qui
se contente d'enregistrer l'appel (cf. FakeProcess/make_run_cmd).
"""
import os
import threading
import time
import wave

import pytest

from didier_vision.audio.playback import AudioPlayer, write_wav_tempfile


class FakeProcess:
    """Faux Popen : .wait() ne bloque jamais (pas de vrai sous-processus à
    attendre) — le thread lecteur d'AudioPlayer peut donc tourner à pleine
    vitesse dans les tests, sans dépendre d'aplay ni d'un vrai device audio."""

    def __init__(self, cmd):
        self.cmd = cmd

    def wait(self):
        return 0


def _make_run_cmd(calls: list, lock: threading.Lock):
    """run_cmd qui enregistre chaque commande lancée — thread-safe car
    AudioPlayer appelle run_cmd depuis SON thread lecteur, pas celui du test."""
    def run_cmd(cmd, stdout=None):
        with lock:
            calls.append(list(cmd))
        return FakeProcess(cmd)
    return run_cmd


def _wait_until(predicate, timeout=2.0):
    """Attend qu'une condition devienne vraie (le thread lecteur d'AudioPlayer
    tourne en tâche de fond — pas de moyen synchrone d'attendre UN play()
    précis sans exposer un hook de test dans la classe elle-même, cf.
    drain() qui reste le mécanisme de synchronisation normal côté prod)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return False


# --------------------------------------------------------------------------
# write_wav_tempfile() : wav valide, lisible, contenu fidèle.
# --------------------------------------------------------------------------

def test_write_wav_tempfile_produces_a_valid_readable_wav():
    pcm = bytes(range(256)) * 4
    sample_rate = 22050

    path = write_wav_tempfile(pcm, sample_rate)
    try:
        assert os.path.isfile(path)
        with wave.open(path, "rb") as wav_file:
            assert wav_file.getnchannels() == 1
            assert wav_file.getsampwidth() == 2
            assert wav_file.getframerate() == sample_rate
            assert wav_file.readframes(wav_file.getnframes()) == pcm
    finally:
        os.remove(path)


# --------------------------------------------------------------------------
# play() : passe par la file séquentielle (aplay invoqué avec le bon device).
# --------------------------------------------------------------------------

def test_play_enqueues_and_worker_calls_aplay_with_device():
    calls, lock = [], threading.Lock()
    player = AudioPlayer("mixette", run_cmd=_make_run_cmd(calls, lock))
    try:
        player.play(b"\x00\x01" * 10, 22050)
        player.drain()

        with lock:
            assert len(calls) == 1
            cmd = calls[0]
        assert cmd[0] == "aplay"
        assert "-D" in cmd and "mixette" in cmd
    finally:
        player.stop()


def test_play_removes_the_temp_wav_after_playback():
    calls, lock = [], threading.Lock()
    written_paths = []

    def run_cmd(cmd, stdout=None):
        with lock:
            calls.append(list(cmd))
            written_paths.append(cmd[-1])  # dernier argument = chemin du wav
        return FakeProcess(cmd)

    player = AudioPlayer("mixette", run_cmd=run_cmd)
    try:
        player.play(b"\x00\x01" * 10, 22050)
        player.drain()
    finally:
        player.stop()

    assert written_paths
    assert not os.path.exists(written_paths[0])  # nettoyage best-effort après lecture


def test_play_pipeline_n_plus_1_can_be_enqueued_while_n_plays():
    # Sémantique clé du proto validé : play() ne bloque JAMAIS, même si un
    # précédent play() n'a pas fini de jouer — les deux appels reviennent
    # immédiatement, le thread lecteur les enchaîne dans l'ORDRE d'arrivée.
    calls, lock = [], threading.Lock()
    player = AudioPlayer("mixette", run_cmd=_make_run_cmd(calls, lock))
    try:
        start = time.monotonic()
        player.play(b"N", 22050)
        player.play(b"N+1", 22050)
        elapsed = time.monotonic() - start
        assert elapsed < 0.5  # aucun blocage : les deux enqueue sont quasi instantanés

        player.drain()
        with lock:
            assert len(calls) == 2
    finally:
        player.stop()


# --------------------------------------------------------------------------
# play_async_raw() : fire-and-forget, HORS de la file séquentielle.
# --------------------------------------------------------------------------

def test_play_async_raw_calls_aplay_directly_without_queue():
    calls, lock = [], threading.Lock()
    player = AudioPlayer("mixette", run_cmd=_make_run_cmd(calls, lock))
    try:
        player.play_async_raw("/tmp/bips.wav")
        # Appel synchrone et direct : pas besoin de drain()/d'attente, le
        # run_cmd fake a déjà été invoqué au retour de play_async_raw().
        with lock:
            assert len(calls) == 1
            cmd = calls[0]
        assert cmd == ["aplay", "-q", "-D", "mixette", "/tmp/bips.wav"]
    finally:
        player.stop()


def test_couper_hors_file_arrete_les_bips_seulement():
    class Proc:
        coupes = 0

        def terminate(self):
            Proc.coupes += 1

    player = AudioPlayer("mixette", run_cmd=lambda _cmd: Proc())
    try:
        player.couper_hors_file()               # rien de lancé
        player.play_async_raw("/tmp/bips.wav")
        player.couper_hors_file()
        player.couper_hors_file()               # déjà coupé
        assert Proc.coupes == 1
    finally:
        player.stop()


def test_play_async_raw_does_not_block_on_queued_play():
    # Les bips (play_async_raw) doivent pouvoir jouer même si la file
    # séquentielle est occupée à jouer autre chose — ils ne passent pas par
    # elle, cf. docstring de module.
    calls, lock = [], threading.Lock()
    player = AudioPlayer("mixette", run_cmd=_make_run_cmd(calls, lock))
    try:
        player.play(b"N", 22050)  # occupe potentiellement le thread lecteur
        player.play_async_raw("/tmp/bips.wav")
        assert _wait_until(lambda: len(calls) >= 1)
    finally:
        player.stop()


# --------------------------------------------------------------------------
# drain() / stop() : synchronisation et arrêt propre du thread.
# --------------------------------------------------------------------------

def test_drain_blocks_until_queue_is_empty():
    calls, lock = [], threading.Lock()
    player = AudioPlayer("mixette", run_cmd=_make_run_cmd(calls, lock))
    try:
        player.play(b"a", 22050)
        player.play(b"b", 22050)
        player.play(b"c", 22050)
        player.drain()
        with lock:
            assert len(calls) == 3
    finally:
        player.stop()


def test_stop_terminates_the_worker_thread():
    player = AudioPlayer("mixette", run_cmd=_make_run_cmd([], threading.Lock()))
    player.stop()
    assert not player._thread.is_alive()


# --------------------------------------------------------------------------
# interrupt() : arrêt d'urgence vocal pendant une réplique (31/10) — coupe le
# son EN COURS, saute la file, le lecteur reste vivant.
# --------------------------------------------------------------------------

class BlockingProcess:
    """Faux aplay qui « joue » jusqu'à ce qu'on le coupe : wait() bloque tant
    que terminate() n'a pas été appelé (borné à 2 s pour ne jamais pendre la
    CI si le code testé oublie de couper)."""

    def __init__(self, cmd):
        self.cmd = cmd
        self.started = threading.Event()
        self.terminated = threading.Event()
        self.started.set()

    def wait(self):
        self.terminated.wait(timeout=2.0)
        return 0

    def terminate(self):
        self.terminated.set()


def test_interrupt_coupe_la_lecture_en_cours_et_saute_la_file():
    procs, lock = [], threading.Lock()

    def run_cmd(cmd, stdout=None):
        proc = BlockingProcess(cmd)
        with lock:
            procs.append(proc)
        return proc

    player = AudioPlayer("mixette", run_cmd=run_cmd)
    try:
        player.play(b"N", 22050)
        player.play(b"N+1", 22050)
        assert _wait_until(lambda: len(procs) == 1)   # N joue, N+1 attend

        started = time.monotonic()
        player.interrupt()
        player.drain()
        assert time.monotonic() - started < 1.0       # pas les 2 s du garde-fou
        with lock:
            assert len(procs) == 1                    # N+1 jamais lancé
            assert procs[0].terminated.is_set()

        # Le lecteur survit : un play() APRÈS l'interruption joue normalement.
        player.play(b"suite", 22050)
        assert _wait_until(lambda: len(procs) == 2)
        procs[1].terminate()
        player.drain()
    finally:
        player.stop()


def test_interrupt_sans_lecture_en_cours_ne_leve_pas():
    calls, lock = [], threading.Lock()
    player = AudioPlayer("mixette", run_cmd=_make_run_cmd(calls, lock))
    try:
        player.interrupt()
        player.interrupt()   # idempotent
        player.play(b"N", 22050)
        player.drain()
        with lock:
            assert len(calls) == 1
    finally:
        player.stop()


# --------------------------------------------------------------------------
# on_voix : la bouche suit le son joué (T198).
# --------------------------------------------------------------------------

def test_on_voix_suit_chaque_son_joue():
    journal = []
    lock = threading.Lock()
    player = AudioPlayer("mixette", run_cmd=_make_run_cmd(journal, lock), on_voix=journal.append)
    player.play(b"\0\0" * 22050 * 20, 22050)     # une réplique de 20 s
    player.play(b"\0\0" * 8000, 16000)            # 0,5 s
    player.drain()
    player.stop()
    assert [e if isinstance(e, int) else e[0] for e in journal] == [
        "aplay", 21000, 0, "aplay", 1500, 0]


def test_on_voix_en_panne_ne_coupe_pas_la_voix():
    calls = []

    def en_panne(_duree_ms):
        raise RuntimeError("plus de ROS")

    player = AudioPlayer("mixette", run_cmd=_make_run_cmd(calls, threading.Lock()), on_voix=en_panne)
    player.play(b"\0\0" * 100, 16000)
    player.play(b"\0\0" * 100, 16000)
    player.drain()
    player.stop()
    assert len(calls) == 2


def test_interruption_ferme_la_bouche_et_les_sons_sautes_ne_l_ouvrent_pas():
    durees, lance, coupe = [], threading.Event(), threading.Event()

    class Long(FakeProcess):
        def wait(self):
            coupe.wait(2)

        def terminate(self):
            coupe.set()

    def run_cmd(cmd):
        lance.set()
        return Long(cmd)

    player = AudioPlayer("mixette", run_cmd=run_cmd, on_voix=durees.append)
    player.play(b"\0\0" * 16000, 16000)
    player.play(b"\0\0" * 16000, 16000)
    assert lance.wait(2)
    player.interrupt()
    player.drain()
    player.stop()
    assert durees == [2000, 0]


# --------------------------------------------------------------------------
# Revue externe 6.7 et 6.8 : aplay sourd à SIGTERM, aplay qui ne se lance pas.
# --------------------------------------------------------------------------

class Sourd(FakeProcess):
    """aplay suspendu : seul SIGKILL le termine (borné à 5 s pour ne pas pendre la CI)."""

    def __init__(self, cmd):
        super().__init__(cmd)
        self.tue = threading.Event()

    def wait(self):
        self.tue.wait(5)

    def terminate(self):
        pass

    def kill(self):
        self.tue.set()


@pytest.mark.parametrize("geste", ["interrupt", "stop"])
def test_un_aplay_sourd_ne_retient_ni_l_interruption_ni_l_arret(monkeypatch, geste):
    monkeypatch.setattr("didier_vision.audio.playback.COUPURE_MAX_S", 0.05)
    procs = []
    player = AudioPlayer("mixette", run_cmd=lambda cmd: procs.append(Sourd(cmd)) or procs[-1])
    player.play(b"\0\0" * 100, 16000)
    player.play(b"\0\0" * 100, 16000)
    assert _wait_until(lambda: len(procs) == 1)
    debut = time.monotonic()
    getattr(player, geste)()
    player.drain()
    assert time.monotonic() - debut < 1.0
    assert len(procs) == 1                      # la phrase en file est sautée
    player.stop()
    assert not player._thread.is_alive()


def test_stop_rend_la_main_meme_si_aplay_survit_a_tout(monkeypatch):
    monkeypatch.setattr("didier_vision.audio.playback.COUPURE_MAX_S", 0.05)
    monkeypatch.setattr("didier_vision.audio.playback.ARRET_LECTEUR_S", 0.2)
    monkeypatch.setattr(Sourd, "kill", lambda self: None)
    procs = []
    player = AudioPlayer("mixette", run_cmd=lambda cmd: procs.append(Sourd(cmd)) or procs[-1])
    player.play(b"\0\0" * 100, 16000)
    assert _wait_until(lambda: len(procs) == 1)
    debut = time.monotonic()
    player.stop()
    assert time.monotonic() - debut < 1.0
    procs[0].tue.set()


def test_aplay_absent_une_erreur_au_journal_et_la_voix_revient(caplog):
    absent, joues = [True], []

    def run_cmd(cmd):
        if absent[0]:
            raise FileNotFoundError("aplay")
        joues.append(cmd[0])
        return FakeProcess(cmd)

    player = AudioPlayer("mixette", run_cmd=run_cmd)
    player.play_async_raw("/tmp/bips.wav")      # les bips non plus ne tuent pas le tour
    player.play(b"\0\0" * 100, 16000)
    player.play(b"\0\0" * 100, 16000)
    assert _wait_until(lambda: player._queue.unfinished_tasks == 0)     # drain() pendrait la CI
    assert [r.getMessage() for r in caplog.records if r.levelname == "ERROR"] == [
        "voix impossible à jouer, aplay ne se lance pas : aplay"]
    absent[0] = False
    player.play(b"\0\0" * 100, 16000)
    assert _wait_until(lambda: joues == ["aplay"])
    player.stop()


def _joueur_codes(codes):
    """Lecteur dont chaque aplay rend le code suivant de la liste."""
    class Fini(FakeProcess):
        def __init__(self, code):
            self.code = code

        def wait(self):
            return self.code
    suite = iter(codes)
    return AudioPlayer("carte_absente", run_cmd=lambda cmd: Fini(next(suite)))


def test_carte_son_absente_dite_une_fois_par_panne(caplog):
    player = _joueur_codes([1, 1, 0, 1])
    for _ in range(4):
        player.play(b"\x00\x00" * 10, 16000)
    assert _wait_until(lambda: player._queue.unfinished_tasks == 0)
    player.stop()
    erreurs = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
    assert len(erreurs) == 2 and all("carte_absente" in e for e in erreurs)


def test_voix_coupee_expres_n_est_pas_une_panne(caplog):
    lance, coupe = threading.Event(), threading.Event()

    class Coupable(FakeProcess):
        def __init__(self):
            lance.set()

        def terminate(self):
            coupe.set()

        def wait(self):
            coupe.wait(2)
            return 1
    player = AudioPlayer("carte", run_cmd=lambda cmd: Coupable())
    player.play(b"\x00\x00" * 10, 16000)
    assert lance.wait(2)
    player.interrupt()
    assert _wait_until(lambda: player._queue.unfinished_tasks == 0)
    player.stop()
    assert not caplog.records


# --------------------------------------------------------------------------
# vider_file() : STOP IMPRO, le son en cours finit, la suite ne sort pas.
# --------------------------------------------------------------------------

def test_vider_file_garde_le_son_en_cours_et_retire_les_suivants():
    chemins, durees, lance, finir = [], [], threading.Event(), threading.Event()

    coupes = []

    class Long(FakeProcess):
        def wait(self):
            finir.wait(10)

        def terminate(self):
            coupes.append(self.cmd)

    def run_cmd(cmd):
        chemins.append(cmd[-1])
        lance.set()
        return Long(cmd)

    player = AudioPlayer("mixette", run_cmd=run_cmd, on_voix=durees.append)
    player.play(b"\0\0" * 16000, 16000)
    assert lance.wait(10)
    player.play(b"\0\0" * 16000, 16000)
    player.play(b"\0\0" * 16000, 16000)
    en_file = [item[0] for item in player._queue.queue]
    assert player.vider_file() == 2 and player.vider_file() == 0
    assert [os.path.exists(c) for c in en_file] == [False, False]
    finir.set()
    player.drain()
    player.play(b"\0\0" * 16000, 16000)         # le lecteur vit toujours
    player.drain()
    player.stop()
    assert len(chemins) == 2 and durees == [2000, 0, 2000, 0] and coupes == []


def test_vider_file_laisse_stop_terminer_le_lecteur():
    finir, lance = threading.Event(), threading.Event()

    class Long(FakeProcess):
        def wait(self):
            lance.set()
            finir.wait(10)

    player = AudioPlayer("mixette", run_cmd=Long)
    player.play(b"\0\0", 16000)
    assert lance.wait(10)
    player._queue.put(None)                     # stop() attend son tour
    assert player.vider_file() == 0
    finir.set()
    player._thread.join(10)
    assert not player._thread.is_alive()
