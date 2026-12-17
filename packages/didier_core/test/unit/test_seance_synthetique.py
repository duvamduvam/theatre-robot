"""Séance sim synthétique (machines/sim/seance-synthetique.py, 17/12) : lecteur de scénario,
conditions `quand`, mise en forme du déroulé à partir d'une capture factice, lecture de la
température. Tout ce qui se teste SANS Docker ni ROS. Valeurs attendues GRAVÉES."""
import importlib.util
import json
import pathlib
import signal
import subprocess
import sys
import time
import wave

import pytest

RACINE = pathlib.Path(__file__).resolve().parents[4]
_spec = importlib.util.spec_from_file_location("seance_synth", RACINE / "machines/sim/seance-synthetique.py")
ss = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ss)

POIS = {"table_basse": (17.8, 1.4), "banc": (36.2, 1.4)}


def scenario(*pas):
    return json.dumps({"nom": "t", "monde": "chantiers", "pas": list(pas)})


def test_scenario_valide():
    s = ss.lire_scenario(scenario(
        {"dire": "go"}, {"bouton": "route_on"}, {"attendre_s": 20},
        {"attendre": "route_goto_result", "delai_max_s": 90},
        {"dire": "va voir la table basse", "quand": {"distance_max_m": {"objet": "table_basse", "m": 9}, "en_marche": True},
         "delai_max_s": 120}), POIS)
    assert s["nom"] == "t" and len(s["pas"]) == 5


@pytest.mark.parametrize("pas, message", [
    ({"dire": ""}, "pas 1 : « dire » veut un texte non vide"),
    ({"dire": "a", "attendre_s": 1}, "pas 1 : exactement une action parmi dire, bouton, attendre_s, attendre"),
    ({"bouton": "feu"}, "pas 1 : « bouton » vaut go | stop | route_on"),
    ({"attendre_s": -1}, "pas 1 : « attendre_s » veut un nombre >= 0"),
    ({"attendre": "route_goto_result"}, "pas 1 : « attendre » veut un « delai_max_s »"),
    ({"attendre": "rien", "delai_max_s": 5}, None),
    ({"dire": "a", "vite": 1}, "pas 1 : clé(s) inconnue(s) ['vite']"),
    ({"attendre_s": 1, "quand": {"en_marche": True}}, "pas 1 : « quand » ne va qu'avec dire ou bouton"),
    ({"dire": "a", "quand": {"vitesse": 3}}, "pas 1 : « quand » = distance_max_m et/ou en_marche, rien d'autre"),
    ({"dire": "a", "quand": {"en_marche": False}}, "pas 1 : « en_marche » vaut true"),
    ({"dire": "a", "quand": {"distance_max_m": {"objet": "lune", "m": 3}}}, "pas 1 : objet inconnu « lune » (carte chantiers)"),
    ({"dire": "a", "delai_max_s": 5}, "pas 1 : « delai_max_s » sert à « attendre » ou à « quand »"),
])
def test_scenario_refuse(pas, message):
    with pytest.raises(ValueError) as e:
        ss.lire_scenario(scenario(pas), POIS)
    if message:
        assert str(e.value) == message


def test_scenario_enveloppe():
    for texte, message in [("{", "JSON illisible"), (json.dumps({"nom": "x", "monde": "stage", "pas": [{}]}), "seul le monde"),
                           (json.dumps({"nom": "x", "monde": "chantiers", "pas": []}), "liste non vide")]:
        with pytest.raises(ValueError) as e:
            ss.lire_scenario(texte)
        assert message in str(e.value)


def test_les_scenarios_livres_sont_valides():
    pois = ss.charger_pois()
    assert pois["banc"] == (36.2, 1.4)
    for f in sorted((RACINE / "machines/sim/seances").glob("*.json")):
        ss.lire_scenario(f.read_text(encoding="utf-8"), pois)


def test_conditions_quand():
    q = {"distance_max_m": {"objet": "table_basse", "m": 9}, "en_marche": True}
    ok = lambda pose, st, v: ss.condition_ok(q, pose, POIS, st, v)
    assert ok((10.0, 1.4, 0), "on", "1.0")
    assert not ok((8.0, 1.4, 0), "on", "1.0")        # 9,8 m : trop loin
    assert not ok((10.0, 1.4, 0), "on", "0.0")       # à l'arrêt (hold)
    assert not ok((10.0, 1.4, 0), "off", "1.0")
    assert not ok((10.0, 1.4, 0), "on", None)        # vitesse jamais publiée
    assert not ok(None, "on", "1.0")                 # pose inconnue
    assert ss.condition_ok({"en_marche": True}, None, POIS, "on", "0.5")


def ligne(topic, msg, stamp=100.0):
    return {"stamp": stamp, "topic": "/didier/" + topic, "payload": {"msg": msg, "time": 0, "anim": False}}


def test_deroule_a_partir_d_une_capture_factice():
    f = ss.Formateur()
    sortie = [f.texte(l) for l in [
        ligne("chat_transcript", json.dumps({"role": "didier", "text": "Bonjour !", "t_ms": 1})),
        ligne("jeu/chat_move", json.dumps({"cmd": "aller_voir", "objet": "banc", "origine": "david"})),
        ligne("rehearsal/chat_move", "{}"),
        ligne("rehearsal/chat_move_reply", json.dumps({"etat": "accepte"})),
        ligne("route_state", "goto"), ligne("route_state", "goto"), ligne("route_state", "on"),
        ligne("route_goto_result", json.dumps({"name": "banc", "result": "reached", "reason": "ok", "travelled": 4.6})),
        ligne("jeu/journal", json.dumps({"type": "decision", "payload": {"pourquoi": "il y va"}})),
        ligne("jeu/journal", json.dumps({"type": "corps_etat", "payload": {"pourquoi": "doublon"}})),
        ligne("corps/etat", json.dumps({"marche": "arrete", "cause": "aucune", "phrase": "Tu es arrêté."})),
        ligne("corps/etat", json.dumps({"marche": "arrete", "cause": "aucune", "phrase": "Tu es arrêté."})),
        ligne("corps_sur/etat", json.dumps({"etat": "ARRET", "cause": "obstacle", "zone": "ARRET", "d_min_m": 0.6})),
        ligne("route_speed", "1.0"),
    ]]
    assert sortie == [
        "DIDIER : « Bonjour ! »",
        'GESTE demandé par la bouche : {"cmd": "aller_voir", "objet": "banc", "origine": "david"}',
        None,
        'RÉPONSE du corps : {"etat": "accepte"}',
        "ROUTE : goto", None, "ROUTE : on",
        "ROUTE GOTO fini : banc reached (ok), parcouru 4.6 m",
        "JEU [decision] : il y va",
        None,
        "CORPS : arrete / aucune — Tu es arrêté.", None,
        "CORPS SÛR : ARRET zone=ARRET cause=obstacle d_min=0.6 m",
        None,
    ]


def test_pose_et_distance():
    odom = {"pose": {"pose": {"position": {"x": 10.0, "y": 1.4, "z": 0},
                              "orientation": {"x": 0, "y": 0, "z": 0.7071068, "w": 0.7071068}}}}
    pose = ss.pose_de(odom)
    assert (pose[0], pose[1], round(pose[2])) == (10.0, 1.4, 90)
    assert ss.ligne_pose(pose, POIS) == "POSE   x=10.0 y=1.4 cap=90° ; le plus proche : table_basse à 7.8 m (centre)"
    assert ss.pose_de({}) is None


def test_ecriture_du_deroule(tmp_path):
    s = ss.Seance({"nom": "t", "monde": "chantiers", "pas": []}, POIS, tmp_path)
    s.t0 = 100.0
    s.ecrire("DAVID : « salut »", stamp=112.34)
    s.noter(ligne("chat_state", "listening", 113.0))
    s.noter(ligne("chat_transcript", json.dumps({"role": "didier", "text": "Salut !"}), 115.5))
    s.deroule.close()
    lignes = (tmp_path / "deroule.md").read_text(encoding="utf-8").splitlines()
    assert lignes[0] == "# Déroulé — t"
    assert lignes[-2:] == ["-    12.3 s  DAVID : « salut »", "-    15.5 s  DIDIER : « Salut ! »"]
    assert s.etat["chat_state"] == "listening"


def test_temperature():
    texte = ("coretemp-isa-0000\nPackage id 0:  +62.0°C  (high = +100.0°C, crit = +100.0°C)\n"
             "Core 0:        +71.5°C  (high = +100.0°C, crit = +100.0°C)\nfan1:        1200 RPM\n")
    assert ss.temperature_max(texte) == 71.5
    assert ss.temperature_max("rien") is None


# --- Séance MUETTE (17/12) -------------------------------------------------------------------
SIM = RACINE / "machines/sim"


def _wav(chemin, secondes):
    with wave.open(str(chemin), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(bytes(int(8000 * secondes) * 2))
    return chemin


def test_faux_aplay_dure_exactement_le_son(tmp_path):
    f = _wav(tmp_path / "un.wav", 1.0)
    t = time.monotonic()
    p = subprocess.run([sys.executable, str(SIM / "tete/aplay"), "-q", "-D", "mixette", str(f)],
                       capture_output=True, timeout=10)
    duree = time.monotonic() - t
    assert p.returncode == 0 and p.stdout == b"" and p.stderr == b""   # n'émet rien
    assert 0.95 <= duree <= 1.3, duree


def test_faux_aplay_sigterm_sort_tout_de_suite(tmp_path):
    f = _wav(tmp_path / "trois.wav", 3.0)
    p = subprocess.Popen([sys.executable, str(SIM / "tete/aplay"), str(f)])
    time.sleep(0.5)                                  # l'interpréteur est parti, le sommeil a commencé
    t = time.monotonic()
    p.send_signal(signal.SIGTERM)
    assert p.wait(timeout=5) == 0
    assert time.monotonic() - t < 0.3


def test_faux_aplay_fichier_illisible_code_1(tmp_path):
    f = tmp_path / "pas.wav"
    f.write_bytes(b"pas du wav")
    p = subprocess.run([sys.executable, str(SIM / "tete/aplay"), str(f)], capture_output=True, timeout=10)
    assert p.returncode == 1 and p.stderr.startswith(b"aplay: ") and p.stdout == b""
    absent = subprocess.run([sys.executable, str(SIM / "tete/aplay"), str(tmp_path / "rien.wav")],
                            capture_output=True, timeout=10)
    assert absent.returncode == 1


def test_la_surcouche_muet_monte_les_deux_faux_et_rien_d_autre():
    import yaml
    c = yaml.safe_load((SIM / "docker-compose.muet.yml").read_text(encoding="utf-8"))
    assert c == {"services": {"vision": {"volumes": [
        "./tete/arecord:/usr/local/bin/arecord:ro", "./tete/aplay:/usr/local/bin/aplay:ro"]}}}


def test_seance_chantiers_muet_pose_la_surcouche_et_saute_l_audio():
    sh = (SIM / "seance-chantiers.sh").read_text(encoding="utf-8")
    assert all(morceau in sh for morceau in ('"${1:-}" = "--muet"', "COMPOSE+=(-f docker-compose.muet.yml)"))
    assert sh.count('if [ "$MUET" = false ]; then') == 1      # choix audio et veille dans ce bloc
    assert sh.index('if [ "$MUET" = false ]') < sh.index("audio_banc.py choisir") < sh.index("audio_veille.py")
    assert sh.index("audio_veille.py") < sh.index("\nfi\n", sh.index("audio_veille.py")) < sh.index('"${COMPOSE[@]}" up -d')


def test_l_outil_est_muet_par_defaut_et_le_dit_en_tete(tmp_path):
    src = (SIM / "seance-synthetique.py").read_text(encoding="utf-8")
    assert all(morceau in src for morceau in ('*(() if a.son else ("--muet",))', "muet=not a.son"))
    (tmp_path / "x").mkdir()
    for muet, attendu in ((True, "**Séance muette**"), (False, "**Séance avec son**")):
        s = ss.Seance({"nom": "n"}, POIS, tmp_path / "x", muet=muet)
        s.deroule.close()
        lignes = (tmp_path / "x/deroule.md").read_text(encoding="utf-8").splitlines()
        assert lignes[1].startswith(attendu)
