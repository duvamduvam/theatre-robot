"""Séance sim synthétique (machines/sim/seance-synthetique.py, 17/12) : lecteur de scénario,
conditions `quand`, mise en forme du déroulé à partir d'une capture factice, lecture de la
température. Tout ce qui se teste SANS Docker ni ROS. Valeurs attendues GRAVÉES."""
import importlib.util
import json
import math
import pathlib
import re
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
    ({"dire": "a", "quand": {"vitesse": 3}}, "pas 1 : « quand » = distance_max_m, en_marche et/ou sans_panne_conversation, rien d'autre"),
    ({"dire": "a", "quand": {"en_marche": False}}, "pas 1 : « en_marche » vaut true"),
    ({"dire": "a", "quand": {"distance_max_m": {"objet": "lune", "m": 3}}}, "pas 1 : objet inconnu « lune » (carte chantiers)"),
    ({"dire": "a", "delai_max_s": 5}, "pas 1 : « delai_max_s » sert à « attendre » ou à « quand »"),
])
def test_scenario_refuse(pas, message):
    with pytest.raises(ValueError) as e:
        ss.lire_scenario(scenario(pas), POIS)
    if message:
        assert str(e.value) == message


def test_scenario_regie_defaut_et_valeur():
    """T139 : « scenario_regie » facultatif, défaut « chantiers » ; s3 joue sans pannes motrices."""
    assert ss.scenario_regie(ss.lire_scenario(scenario({"attendre_s": 1}))) == "chantiers"
    brut = json.loads(scenario({"attendre_s": 1}))
    brut["scenario_regie"] = "chantiers-conversation"
    assert ss.scenario_regie(ss.lire_scenario(json.dumps(brut))) == "chantiers-conversation"
    brut["scenario_regie"] = ""
    with pytest.raises(ValueError):
        ss.lire_scenario(json.dumps(brut))
    s3 = ss.lire_scenario((RACINE / "machines/sim/seances/s3-conversation.json").read_text(encoding="utf-8"), ss.charger_pois())
    assert ss.scenario_regie(s3) == "chantiers-conversation"
    s1 = ss.lire_scenario((RACINE / "machines/sim/seances/s1-deambulation.json").read_text(encoding="utf-8"), ss.charger_pois())
    assert ss.scenario_regie(s1) == "chantiers"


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
    assert ok((10.0, 1.4, 0), "on", None)            # vitesse jamais reçue : en marche, comme le corps (T154)
    assert not ok((10.0, 1.4, 0), None, None)        # route inconnue
    assert not ok(None, "on", "1.0")                 # pose inconnue
    assert ss.condition_ok({"en_marche": True}, None, POIS, "on", "0.5")


def test_en_marche_comme_le_corps():
    assert ss.en_marche("on", None)
    assert ss.en_marche("on", "0.5")
    assert not ss.en_marche("on", "0.0")
    assert not ss.en_marche("off", None)
    assert not ss.en_marche("on", "abc")


REFUS = {"demande": {"cmd": "aller_voir", "objet": "table_basse"}, "effect": "dropped", "reason": "corps_sur_zone"}


def test_refus_goto():
    assert ss.refus_goto(REFUS)
    assert not ss.refus_goto({**REFUS, "effect": "done"})
    assert not ss.refus_goto({**REFUS, "demande": {"cmd": "pause"}})
    assert not ss.refus_goto(None)


def test_attente_du_goto_sort_sur_un_refus_sans_avertissement(tmp_path):
    sc = {"nom": "t", "monde": "chantiers",
          "pas": [{"attendre": "route_goto_result", "delai_max_s": 5}]}
    s = ss.Seance(sc, POIS, tmp_path)
    s.t0 = time.time()
    s.sonder = lambda: s.noter({"stamp": time.time() + 1, "topic": "/didier/rehearsal/chat_move_reply",
                                "payload": {"msg": json.dumps(REFUS)}})
    s.jouer()
    s.deroule.close()
    texte = (tmp_path / "deroule.md").read_text(encoding="utf-8")
    assert "⚠️" not in texte
    assert texte.count("refusé") == 1


def _fmt_avec(*lignes):
    f = ss.Formateur()
    for l in lignes:
        f.texte(l)
    return f


def test_sans_panne_conversation():
    q = {"sans_panne_conversation": True}
    chat = _panne("fault_start", "f1", "chat", {"op": "deaf", "params": {}}, 100.0)
    assert ss.condition_ok(q, None, POIS, "on", "1", panne_chat=_fmt_avec(chat).panne_chat_en_cours()) is False
    pause = _fmt_avec(_panne("fault_start", "f2", "pause", {}, 100.0))
    assert ss.condition_ok(q, None, POIS, "on", "1", panne_chat=pause.panne_chat_en_cours()) is True
    fini = _fmt_avec(chat, _panne("fault_stop", "f1", "chat", {"op": "deaf", "params": {}}, 130.0))
    assert ss.condition_ok(q, None, POIS, "on", "1", panne_chat=fini.panne_chat_en_cours()) is True
    # sans la clé, une panne chat ne bloque rien
    assert ss.condition_ok({"en_marche": True}, None, POIS, "on", "1", panne_chat=True)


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
    assert (round(pose[3], 1), round(pose[4], 1), pose[5]) == (0.0, 0.0, 0)
    assert ss.ligne_pose(pose, POIS) == ("POSE   x=10.0 y=1.4 z=0.00 cap=90° roulis=0.0° tangage=0.0° ; "
                                         "le plus proche : table_basse à 7.8 m (centre)")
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


def test_la_surcouche_muet_monte_les_trois_faux_et_rien_d_autre():
    import yaml
    c = yaml.safe_load((SIM / "docker-compose.muet.yml").read_text(encoding="utf-8"))
    assert c == {"services": {
        "vision": {"volumes": ["./tete/arecord:/usr/local/bin/arecord:ro",
                               "./tete/aplay:/usr/local/bin/aplay:ro"]},
        "robot": {"volumes": ["./robot/mpg123-muet:/usr/local/bin/mpg123:ro"]}}}


def test_seance_muette_aucun_son_de_sequence_le_muet_remplace_le_lecteur_du_banc():
    """Promesse faite à David (bureau partagé) : compose fusionne les volumes par CIBLE, la
    dernière surcouche gagne ; chaque lecteur posé par le banc dans le robot doit être recouvert."""
    import yaml
    def volumes(nom):
        return yaml.safe_load((SIM / nom).read_text(encoding="utf-8"))["services"]["robot"]["volumes"]
    fusion = {v.split(":")[1]: v.split(":")[0]
              for v in volumes("docker-compose.banc.yml") + volumes("docker-compose.muet.yml")}
    assert fusion["/usr/local/bin/mpg123"] == "./robot/mpg123-muet"
    assert [c for c in fusion if c.startswith("/usr/local/bin/")] == ["/usr/local/bin/mpg123"]


def _faux_ffplay(tmp_path):
    (tmp_path / "ffplay").write_text(
        '#!/bin/sh\nprintf "%s\\n" "$SDL_AUDIODRIVER" "${PULSE_SINK-}" "$@" > "$TRACE"\n')
    (tmp_path / "ffplay").chmod(0o755)
    return {"PATH": f"{tmp_path}:/usr/bin:/bin", "TRACE": str(tmp_path / "trace")}


def test_le_muet_du_robot_ne_lance_aucun_lecteur(tmp_path):
    env = _faux_ffplay(tmp_path)
    p = subprocess.run([str(SIM / "robot/mpg123-muet"), "-o", "alsa:hw:0,0", "-q", "x.wav"],
                       env=env, capture_output=True, timeout=10)
    assert (p.returncode, p.stdout, p.stderr) == (0, b"", b"") and not (tmp_path / "trace").exists()


@pytest.mark.parametrize("device, attendu", [
    ("@DEFAULT_SINK@", ""),
    ("bluez_output.40_9C.1", "bluez_output.40_9C.1")])
def test_le_lecteur_du_banc_joue_sur_la_sortie_de_la_voix(tmp_path, device, attendu):
    env = _faux_ffplay(tmp_path)
    conf = (SIM / "banc-vision/asound-pc.conf").read_text(encoding="utf-8")
    copie = tmp_path / "asound.conf"
    copie.write_text(re.sub(r'(pcm\.mixette \{[^}]*?device ")[^"]*', rf"\g<1>{device}", conf))
    lecteur = tmp_path / "mpg123"
    lecteur.write_text((SIM / "robot/mpg123").read_text(encoding="utf-8").replace("/etc/asound.conf", str(copie)))
    subprocess.run(["sh", str(lecteur), "-o", "alsa:hw:0,0", "-q", "/x/begaiement.wav"],
                   env=env, check=True, timeout=10)
    assert (tmp_path / "trace").read_text().splitlines() == [
        "pulse", attendu, "-nodisp", "-autoexit", "-loglevel", "error", "/x/begaiement.wav"]


def test_seance_chantiers_muet_pose_la_surcouche_et_saute_l_audio():
    sh = (SIM / "seance-chantiers.sh").read_text(encoding="utf-8")
    assert all(morceau in sh for morceau in ('"${1:-}" = "--muet"', "COMPOSE+=(-f docker-compose.muet.yml)"))
    assert sh.count('if [ "$MUET" = false ]; then') == 1      # choix audio et veille dans ce bloc
    assert sh.index('if [ "$MUET" = false ]') < sh.index("audio_banc.py choisir") < sh.index("audio_veille.py")
    assert sh.index("audio_veille.py") < sh.index("\nfi\n", sh.index("audio_veille.py")) < sh.index('"${COMPOSE[@]}" up -d')


def test_seance_avec_david_sans_panne_technique_par_defaut():
    """T163 (David, 25/12) : sans --scenario, la séance joue jeu-a1 (vide) ; les tests nomment chantiers."""
    sh = (SIM / "seance-chantiers.sh").read_text(encoding="utf-8")
    assert [li for li in sh.splitlines() if li.startswith("SCENARIO=")] == ["SCENARIO=jeu-a1"]
    assert ss.scenario_regie({"nom": "n"}) == "chantiers"


def test_seance_avec_david_dans_nantes_par_defaut():
    """David, 28/12 ; la séance synthétique garde le décor des épreuves, et le dit."""
    sh = (SIM / "seance-chantiers.sh").read_text(encoding="utf-8")
    assert [li for li in sh.splitlines() if li.startswith("MONDE=")] == ["MONDE=nantes"]
    assert (SIM / "seance-synthetique.py").read_text(encoding="utf-8").count('"--monde", "chantiers"]') == 1


def test_l_outil_est_muet_par_defaut_et_le_dit_en_tete(tmp_path):
    src = (SIM / "seance-synthetique.py").read_text(encoding="utf-8")
    assert all(morceau in src for morceau in ('*(() if a.son else ("--muet",))', "muet=not a.son"))
    (tmp_path / "x").mkdir()
    for muet, attendu in ((True, "**Séance muette**"), (False, "**Séance avec son**")):
        s = ss.Seance({"nom": "n"}, POIS, tmp_path / "x", muet=muet)
        s.deroule.close()
        lignes = (tmp_path / "x/deroule.md").read_text(encoding="utf-8").splitlines()
        assert lignes[1].startswith(attendu)


# --- Lot 2 (T129, T133, T138) ------------------------------------------------------------------

def _quat(roulis=0.0, tangage=0.0):
    """Quaternion (dict) d'un roulis et d'un tangage en degrés, cap nul."""
    r, t = math.radians(roulis) / 2, math.radians(tangage) / 2
    return {"x": math.sin(r) * math.cos(t), "y": math.cos(r) * math.sin(t),
            "z": -math.sin(r) * math.sin(t), "w": math.cos(r) * math.cos(t)}


def test_pose_porte_roulis_tangage_et_z():
    odom = {"pose": {"pose": {"position": {"x": 1.0, "y": 2.0, "z": 0.35}, "orientation": _quat(12.0, -7.0)}}}
    pose = ss.pose_de(odom)
    assert (round(pose[3], 1), round(pose[4], 1), pose[5]) == (12.0, -7.0, 0.35)
    assert ss.ligne_pose(pose, POIS).startswith("POSE   x=1.0 y=2.0 z=0.35 cap=0° roulis=12.0° tangage=-7.0° ;")


def test_constantes_coince_gravees():
    assert (ss.COINCE_S, ss.PENCHE_DEG, ss.PENCHE_S) == (60.0, 20.0, 5.0)


def test_coince_tenu_60_s():
    d = ss.Detecteur()
    assert d.verifier(0.0, None, "corps_sur_coince") is None
    assert d.verifier(59.9, None, "corps_sur_coince") is None            # juste sous le seuil
    assert d.verifier(60.0, None, "corps_sur_coince") == "corps sûr corps_sur_coince depuis 60 s"


def test_coince_interrompu_repart_de_zero():
    d = ss.Detecteur()
    d.verifier(0.0, None, "corps_sur_coince")
    assert d.verifier(50.0, None, "aucune") is None
    assert d.verifier(55.0, None, "corps_sur_coince") is None
    assert d.verifier(114.9, None, "corps_sur_coince") is None
    assert d.verifier(115.0, None, "corps_sur_coince") is not None


def test_penche_tenu_5_s_roulis_ou_tangage():
    for pose_penchee in ((0, 0, 0, 20.1, 0, 0), (0, 0, 0, 0, -20.1, 0)):
        d = ss.Detecteur()
        assert d.verifier(10.0, pose_penchee, "aucune") is None
        assert d.verifier(14.9, pose_penchee, "aucune") is None          # juste sous le seuil
        assert d.verifier(15.0, pose_penchee, "aucune").startswith("basculé :")


def test_penche_a_20_degres_pile_n_est_pas_penche():
    d = ss.Detecteur()
    pose = (0, 0, 0, 20.0, -20.0, 0)
    assert d.verifier(0.0, pose, "aucune") is None
    assert d.verifier(100.0, pose, "aucune") is None


def test_penche_interrompu_repart_de_zero():
    d = ss.Detecteur()
    d.verifier(0.0, (0, 0, 0, 25.0, 0, 0), "aucune")
    assert d.verifier(4.0, (0, 0, 0, 3.0, 0, 0), "aucune") is None
    assert d.verifier(6.0, (0, 0, 0, 25.0, 0, 0), "aucune") is None
    assert d.verifier(10.9, (0, 0, 0, 25.0, 0, 0), "aucune") is None
    assert d.verifier(11.0, (0, 0, 0, 25.0, 0, 0), "aucune") is not None


def test_la_seance_s_arrete_coincee_avec_le_message_du_ticket(tmp_path):
    s = ss.Seance({"nom": "t", "monde": "chantiers", "pas": []}, POIS, tmp_path)
    s.t0 = time.time() - 125.0
    s.derniere_chaleur = time.time() + 1e9
    s.noter(ligne("corps/etat", json.dumps({"marche": "arrete", "cause": "corps_sur_coince", "phrase": "x"})))
    s.detecteur.coince_depuis = time.time() - 61.0
    s.cap = tmp_path
    (tmp_path / "journal.jsonl").write_text("")
    with pytest.raises(ss.Coince) as e:
        s.sonder()
    assert str(e.value) == "COINCÉ à 125 s (corps sûr corps_sur_coince depuis 61 s)"
    assert isinstance(e.value, ss.Refus)          # même chemin que l'arrêt à 85 °C


def _faux_chrono(monkeypatch, instants):
    it = iter(instants)
    monkeypatch.setattr(ss.time, "time", lambda: next(it))


class FauxEmetteur:
    def __init__(self, reponse):
        self.reponse, self.envois = reponse, []

    def envoyer(self, topic, msg):
        self.envois.append((topic, msg))
        return self.reponse


def test_david_est_date_a_l_arrivee_et_garde_l_heure_d_envoi(tmp_path, monkeypatch):
    s = ss.Seance({"nom": "t", "monde": "chantiers", "pas": []}, POIS, tmp_path)
    s.t0, s.etat["chat_state"] = 100.0, "listening"
    s.emetteur = FauxEmetteur({"ok": True, "qui": ["/didier/chat"]})
    _faux_chrono(monkeypatch, [103.0, 105.5])        # envoi, puis accusé
    s.dire("salut")
    s.deroule.close()
    assert s.emetteur.envois == [("chat_text", '"salut"')]
    assert (tmp_path / "deroule.md").read_text(encoding="utf-8").splitlines()[-1] == \
        "-     5.5 s  DAVID : « salut » (envoyé à 3.0 s)"
    assert s.delais == [2.5]


def test_ordre_non_acquitte_le_dit(tmp_path, monkeypatch):
    s = ss.Seance({"nom": "t", "monde": "chantiers", "pas": []}, POIS, tmp_path)
    s.t0, s.etat["chat_state"] = 100.0, "listening"
    s.emetteur = FauxEmetteur({"erreur": "destinataire absent"})
    _faux_chrono(monkeypatch, [103.0, 104.0, 104.0])
    s.dire("salut")
    s.deroule.close()
    assert (tmp_path / "deroule.md").read_text(encoding="utf-8").splitlines()[-2:] == [
        "-     4.0 s  ⚠️ publication sur chat_text en échec : destinataire absent",
        "-     4.0 s  DAVID : « salut » (envoyé à 3.0 s, NON acquitté)"]
    assert s.delais == []


def test_resume_des_delais(tmp_path):
    s = ss.Seance({"nom": "t", "monde": "chantiers", "pas": []}, POIS, tmp_path)
    assert s.resume_delais() == "Délai envoi->accusé : aucun ordre acquitté."
    s.delais = [0.4, 0.2, 3.0]
    assert s.resume_delais() == "Délai envoi->accusé : médian 0.40 s, max 3.00 s (3 ordres acquittés)."


def _panne(type_, id_, type_panne, params, stamp):
    return ligne("rehearsal/journal", json.dumps({"type": type_, "payload": {
        "id": id_, "type": type_panne, "params": params}, "t_ms": 1}), stamp)


def _entendu(texte, stamp):
    return ligne("chat_transcript", json.dumps({"role": "david", "text": texte}), stamp)


def test_lignes_panne_debut_et_fin_avec_duree():
    f = ss.Formateur()
    assert f.texte(_panne("fault_start", "fader_mort", "speed", {"value": 0.0}, 100.0)) == \
        "PANNE début : fader_mort (speed)"
    assert f.texte(_panne("fault_stop", "fader_mort", "speed", {"value": 0.0}, 108.04)) == \
        "PANNE fin : fader_mort (speed), durée 8.0 s"
    assert f.texte(_panne("fault_start", "contresens", "chat", {"op": "garble", "params": {}}, 200.0)) == \
        "PANNE début : contresens (chat/garble)"
    assert f.texte(ligne("rehearsal/journal", json.dumps({"type": "scenario_end", "payload": {}}))) is None


def test_entendu_garble_marque_pendant_la_panne_seulement():
    f = ss.Formateur()
    assert f.texte(_entendu("bonjour", 90.0)) == "ENTENDU (david) : « bonjour »"
    f.texte(_panne("fault_start", "contresens", "chat", {"op": "garble", "params": {}}, 100.0))
    assert f.texte(_entendu("Merci d'avoir regardé cette vidéo !", 110.0)) == \
        "ENTENDU (david) : « Merci d'avoir regardé cette vidéo ! » (injecté : garble)"
    f.texte(_panne("fault_stop", "contresens", "chat", {"op": "garble", "params": {}}, 130.0))
    assert f.texte(_entendu("bonjour", 140.0)) == "ENTENDU (david) : « bonjour »"


def test_une_panne_non_chat_n_injecte_rien():
    f = ss.Formateur()
    f.texte(_panne("fault_start", "sourd", "chat", {"op": "deaf", "params": {}}, 100.0))
    f.texte(_panne("fault_start", "fader_mort", "speed", {"value": 0.0}, 100.0))
    assert f.texte(_entendu("salut", 105.0)) == "ENTENDU (david) : « salut »"


def test_entendu_phantom_marque_une_fois_meme_apres_la_fin_ponctuelle():
    f = ss.Formateur()
    params = {"op": "phantom", "params": {"text": "Il parle d'Astérix ?"}}
    f.texte(_panne("fault_start", "parle_au_bus", "chat", params, 100.0))
    f.texte(_panne("fault_stop", "parle_au_bus", "chat", params, 100.0))
    assert f.texte(_entendu("Il parle d'Astérix ?", 101.0)) == \
        "ENTENDU (david) : « Il parle d'Astérix ? » (injecté : phantom)"
    assert f.texte(_entendu("Il parle d'Astérix ?", 150.0)) == "ENTENDU (david) : « Il parle d'Astérix ? »"


# --- STOP IMPRO (28/12) : éteinte au démarrage, l'outil l'allume comme David --------------------

def _impro(valeur, cause):
    return ligne("jeu/impro_state", json.dumps({"impro": valeur, "cause": cause, "t_ms": 1}))


def _seance_impro(tmp_path, etats):
    s = ss.Seance({"nom": "t", "monde": "chantiers", "pas": []}, POIS, tmp_path)
    s.t0, s.emetteur = 100.0, FauxEmetteur({"ok": True, "qui": ["/didier/jeu_node"]})
    for e in etats:
        s.noter(e)
    return s


def test_l_impro_est_allumee_par_un_on_confirme(tmp_path):
    s = _seance_impro(tmp_path, [_impro("on", "cmd")])
    s.allumer_impro()
    s.deroule.close()
    assert s.emetteur.envois == [("jeu/impro", '"on"')]
    assert "⚠️" not in (tmp_path / "deroule.md").read_text(encoding="utf-8")


def test_l_impro_refusee_se_lit_dans_le_deroule(tmp_path, monkeypatch):
    s = _seance_impro(tmp_path, [_impro("off", "corps_sur")])
    monkeypatch.setattr(s, "attendre_jusqua", lambda cond, delai: cond())
    s.allumer_impro()
    s.deroule.close()
    assert s.emetteur.envois == [("jeu/impro", '"on"')] * 3
    assert "⚠️ impro pas allumée après 3 « on »" in (tmp_path / "deroule.md").read_text(encoding="utf-8")


def test_le_deroule_dit_l_impro_a_chaque_changement():
    f = ss.Formateur()
    assert [f.texte(l) for l in (_impro("off", "demarrage"), _impro("on", "cmd"), _impro("on", "cmd"),
                                 _impro("off", "sans_superviseur"))] == [
        "IMPRO : off (demarrage)", "IMPRO : on (cmd)", None, "IMPRO : off (sans_superviseur)"]
    assert "jeu/impro_state" in ss.JOURNAL and "jeu/impro_state" in ss.LATCHES


def test_l_impro_s_allume_avant_le_premier_pas(tmp_path, monkeypatch):
    fichier = tmp_path / "s.json"
    fichier.write_text(json.dumps({"nom": "t", "monde": "chantiers", "pas": [{"attendre_s": 0}]}), encoding="utf-8")
    fait = []
    for nom in ("prendre_verrou", "rendre_verrou", "sim_deja_la", "attendre_processus", "attendre_tete",
                "demarrer_enregistreur", "arreter_enregistreur"):
        monkeypatch.setattr(ss, nom, lambda *a: None)
    monkeypatch.setattr(ss.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, "", ""))
    monkeypatch.setattr(ss.Seance, "allumer_impro", lambda self: fait.append("impro"))
    monkeypatch.setattr(ss.Seance, "jouer", lambda self: fait.append("pas"))
    monkeypatch.setattr(ss.Seance, "dormir", lambda self, s: None)
    assert ss.main([str(fichier), "--sortie", str(tmp_path / "sortie")]) == 0
    assert fait == ["impro", "pas"]
