"""Lecture des preuves du protocole caméra (machines/robot/scripts/validate-cmdvel-protocol.sh, T305).

Le script n'est JAMAIS lancé ici : il attend de vraies roues. Ses fonctions de lecture, entre ses deux
repères, sont extraites et jouées par bash sur un journal écrit à la main ; ses étapes (C1 à C4) le sont une à
une, telles quelles, avec des FONCTIONS bash à la place de ros2, pkill, pgrep, sleep et des gestes de David
(une fonction passe devant le PATH : rien ne sort du test). Le dialogue de coupure est joué pour de bon, sur
127.0.0.1, avec le vrai couper-liaison.sh et de faux ip, docker, systemctl. Délais gravés."""
import os
import re
import socket
import subprocess
import threading
from pathlib import Path

import pytest

MACHINES = Path(__file__).resolve().parents[4] / "machines"
SCRIPT = (MACHINES / "robot" / "scripts" / "validate-cmdvel-protocol.sh").read_text(encoding="utf-8")
COUPER = MACHINES / "telecommande" / "scripts" / "couper-liaison.sh"
LECTURE = re.search(r"^# --- lecture des preuves .*?^# --- fin de la lecture des preuves ---$", SCRIPT, re.M | re.S)[0]
INSTANT = re.search(r"^instant\(\) .*$", LECTURE, re.M)[0]
COUPURE = "2026-12-31 10:00:00,000"


def ligne(instant, quoi):
    texte = {"pwm": "cmd left 25 duty cycle 1 direction 0 // cmd right 25 duty cycle 1 direction 0",
             "stop": "wheels stopped"}[quoi]
    return "2026-12-31 {} wheels_node Wheels f |115: INFO {}\n".format(instant, texte)


def jouer(commande, journal):
    assert "ros2" not in LECTURE and "pkill" not in LECTURE
    r = subprocess.run(["bash", "-c", 'LOG="$1"\n' + LECTURE + "\n" + commande, "essai", str(journal)],
                       capture_output=True, text=True, timeout=20)
    return r.stdout.strip()


@pytest.fixture
def journal(tmp_path):
    chemin = tmp_path / "robot.log"
    chemin.write_text("démarrage\n", encoding="utf-8")
    return chemin


def delai(journal, evenements, coupure=COUPURE):
    repere = jouer("repere", journal)
    with open(journal, "a", encoding="utf-8") as f:
        f.writelines(ligne(*e) for e in evenements)
    return jouer('delai_coupure "{}" "{}"'.format(repere, coupure), journal)


ROULE = [("09:59:59,950", "pwm")]


@pytest.mark.parametrize("evenements, attendu", [
    (ROULE + [("10:00:00,410", "stop")], "410"),
    # Constat 8.5 : PWM encore posés 4,9 s après la coupure, arrêt à 5 s ; l'ancien calcul disait 100.
    (ROULE + [("10:00:04,900", "pwm"), ("10:00:05,000", "stop")], "5000"),
    (ROULE + [("10:00:00,410", "stop"), ("10:00:00,600", "pwm"), ("10:00:00,700", "stop")], "reprise"),
    (ROULE + [("10:00:00,300", "pwm")], "jamais"),
    ([("09:59:58,000", "pwm"), ("09:59:59,000", "stop")], "immobile"),
    ([("10:00:00,100", "pwm"), ("10:00:00,500", "stop")], "immobile"),
    ([], "immobile"),
])
def test_delai_depuis_la_coupure(journal, evenements, attendu):
    assert delai(journal, evenements) == attendu


def test_sans_instant_de_coupure_rien_n_est_conclu(journal):
    assert delai(journal, ROULE + [("10:00:00,410", "stop")], coupure="") == "sans_instant"


def test_journal_illisible_tourne_ou_raccourci(journal, tmp_path):
    """Avant : « 0 PWM », donc C2 et C3a verts sans journal."""
    repere = jouer("repere", journal)
    absent = tmp_path / "absent.log"
    assert jouer("repere", absent) == "illisible"
    assert jouer('preuves "illisible"', absent) == "-1 -1 illisible -1"
    assert jouer('preuves "illisible"', journal) == "-1 -1 illisible -1"
    assert jouer('delai_coupure "{}" "{}"'.format(repere, COUPURE), absent) == "illisible"
    journal.rename(tmp_path / "robot.log.2026-12-30")
    journal.write_text("neuf\nneuf\n", encoding="utf-8")
    assert jouer('preuves "{}"'.format(repere), journal) == "-1 -1 illisible -1"
    repere = jouer("repere", journal)
    with open(journal, "w", encoding="utf-8") as f:       # même fichier, vidé
        f.write("une\n")
    assert jouer('preuves "{}"'.format(repere), journal) == "-1 -1 illisible -1"


def test_preuves_d_un_journal_lisible(journal):
    repere = jouer("repere", journal)
    assert jouer('preuves "{}"'.format(repere), journal) == "0 0 rien -1"
    with open(journal, "a", encoding="utf-8") as f:
        f.writelines([ligne("10:00:00,000", "pwm"), ligne("10:00:00,100", "pwm"), ligne("10:00:00,510", "stop")])
    assert jouer('preuves "{}"'.format(repere), journal) == "2 1 stop 410"


def test_instant_au_format_du_journal(journal):
    assert jouer('EPOCHREALTIME=1798725794.073456; unset EPOCHREALTIME; EPOCHREALTIME=1798725794.073456; TZ=UTC instant', journal) \
        == "2026-12-31 14:03:14,073"


@pytest.mark.parametrize("delai_lu, une_seconde_ou_plus, attendu", [
    ("0", "0", "1"), ("999", "0", "1"), ("1000", "0", "0"), ("1000", "nc", "nc"), ("999", "nc", "1"),
    ("jamais", "nc", "0"), ("reprise", "nc", "0"), ("illisible", "nc", "0"), ("", "nc", "0"), ("-1", "nc", "0"),
    ("immobile", "0", "nc"), ("sans_instant", "0", "nc"),
])
def test_juger_delai(journal, delai_lu, une_seconde_ou_plus, attendu):
    assert jouer('juger_delai "{}" {}'.format(delai_lu, une_seconde_ou_plus), journal) == attendu


# ================================================================ les étapes, jouées telles quelles
FAUX = r"""
NS=/essai; ok=0; ko=0; nc=0
MORTS=""                                   # noms que pgrep ne trouve plus
pwm() { echo "$(instant) wheels_node Wheels f |115: INFO cmd left 25 duty cycle ${1:-9000} direction 0 // cmd right 25 duty cycle ${2:-9000} direction 0" >> "$LOG"; }
stop() { echo "$(instant) wheels_node Wheels f |115: INFO wheels stopped" >> "$LOG"; }
twist() { echo "$1,0.0,0.0,0.0,0.0,0.0" >> "$TRACE"; }
ros2() { :; }
hostname() { echo 127.0.0.1; }
sleep() { :; }
kill() { :; }
pgrep() { [[ " $MORTS " != *" ${!#} "* ]]; }
pkill() { MORTS="$MORTS twist_deadman"; }
geste() { echo "GESTE $1"; }
"""


def etape(debut, fin, journal, scenario, puis='echo "BILAN $ok $ko $nc"'):
    """Le texte du script de `echo "=== debut` à `echo "=== fin` (None : jusqu'au bout, code de sortie
    compris), joué après les fausses commandes et `scenario`. -> (lignes, code de sortie)"""
    corps = SCRIPT[SCRIPT.index('echo "=== ' + debut):]
    corps = corps[:corps.index('\necho "=== ' + fin)] + "\n" + puis if fin else corps
    lecture = SCRIPT[SCRIPT.index("ecouter_remote() {"):SCRIPT.index('echo "=== C0')]
    r = subprocess.run(["bash", "-c", "\n".join(['LOG="$1"', LECTURE, lecture, FAUX, scenario, corps]), "essai", str(journal)],
                       capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
    return r.stdout.splitlines(), r.returncode


def bilan(lignes):
    return lignes[-1].removeprefix("BILAN ")


C1 = """
n=0
geste() { n=$((n + 1)); case $n in
  1) pwm %s ;; 2) pwm %s ;; 3) pwm %s ;; 4) pwm %s ;; esac; stop; }
"""


@pytest.mark.parametrize("passes, attendu", [
    (("20000 21000", "9000 0", "0 9000", "12000 12500"), "4 0 0"),
    (("20000 21000", "9000 0", "0 9000", "20000 21000"), "3 1 0"),       # 40 % sans effet : l'ancien « PWM posés » suffisait
    (("20000 21000", "9000 0", "0 9000", "12000 21000"), "3 1 0"),       # une seule roue réduite
    (("20000 21000", "9000 0", "0 9000", "20000 12500"), "3 1 0"),
    (("20000 21000", "9000 0", "0 9000", "12000 0"), "3 1 0"),
    (("20000 21000", "9000 5000", "0 9000", "12000 12500"), "3 1 0"),    # T31 : la roue du fader au centre reçoit du PWM
    (("20000 21000", "9000 0", "5000 9000", "12000 12500"), "3 1 0"),
])
def test_c1_compare_les_pwm_et_joue_un_seul_fader(journal, passes, attendu):
    assert bilan(etape("C1", "C2", journal, C1 % passes)[0]) == attendu


@pytest.mark.parametrize("pendant, morts, attendu", [
    ("twist 0.0", "", "1 0 0"),
    (":", "", "0 0 1"),                            # télécommande muette : 0 PWM ne prouve rien
    ("twist 0.0", "wheels_node", "0 0 1"),
    ("twist 0.0; pwm", "", "0 1 0"),
    ("rm \"$LOG\"", "", "0 1 0"),                  # journal perdu : KO
])
def test_c2_exige_des_consignes_recues_pendant_l_attente(journal, pendant, morts, attendu):
    """La consigne d'AVANT le repère (pendant le geste) ne compte pas."""
    lignes, _ = etape("C2", "C3 on", journal, 'geste() {{ twist 0.0; }}\nMORTS="{}"\nsleep() {{ {}; }}'.format(morts, pendant))
    assert bilan(lignes) == attendu


@pytest.mark.parametrize("pendant, morts, attendu", [
    ("twist 0.0; twist 0.25", "", "1 0 0"),
    ("twist 0.0", "", None),                       # faders pas poussés, ou pas armé
    (":", "", None),
    ("twist 0.25", "wheels_node", None),
])
def test_c3a_sous_e_stop_n_est_prouve_que_si_un_mouvement_etait_demande(journal, pendant, morts, attendu):
    scenario = 'geste() {{ {}; }}\nMORTS="{}"\nros2() {{ [[ "$*" != *"data: false"* ]] || echo LEVÉ >&2; }}'.format(pendant, morts)
    lignes, code = etape("C3 on", "C3b", journal, scenario)
    texte = "\n".join(lignes)
    if attendu:
        assert bilan(lignes) == attendu and "verrou levé" in texte
    else:
        assert code == 1 and "NON CONCLU C3a" in texte and "l'e_stop n'est PAS prouvé" in texte
        assert "e_stop NON levé" in texte and "verrou levé" not in texte
        assert "0 OK, 0 KO, 1 non" in lignes[-1]


COUPURE_JOUEE = """
attendre_coupure() {{ pwm; instant; command sleep 0.05; {}; }}
"""


@pytest.mark.parametrize("ensuite, c3b, c3c", [
    ("stop", "1 0 0", "1 0 0"),
    ("command sleep 1.1; stop", "0 1 0", "0 0 1"),                   # en C3c, à qui revient la seconde ?
    ("pwm", "0 1 0", "0 1 0"),                                       # jamais arrêté
    ("stop; command sleep 0.05; pwm", "0 1 0", "0 1 0"),             # reprise
])
def test_c3b_et_c3c_comptent_depuis_la_coupure_annoncee(journal, ensuite, c3b, c3c):
    scenario = COUPURE_JOUEE.format(ensuite)
    for bornes, attendu in ((("C3b", "C3c"), c3b), (("C3c", "C4"), c3c)):
        lignes, _ = etape(*bornes, journal, scenario)
        assert bilan(lignes) == attendu, lignes


@pytest.mark.parametrize("bornes", [("C3b", "C3c"), ("C3c", "C4")])
def test_sans_coupure_annoncee_non_conclu(journal, bornes):
    assert bilan(etape(*bornes, journal, "attendre_coupure() { pwm; stop; }")[0]) == "0 0 1"


def test_c3b_voit_une_reprise_au_retour_du_reseau(journal):
    """La reprise arrive après l'arrêt, pendant que David regarde l'écran."""
    scenario = COUPURE_JOUEE.format("stop") + "geste() { command sleep 0.05; pwm; }"
    assert bilan(etape("C3b", "C3c", journal, scenario)[0]) == "0 1 0"


C4 = """
geste() {{ pwm; }}
pkill() {{ {}; }}
"""
MEURT = 'MORTS=twist_deadman; command sleep 0.45; stop'


@pytest.mark.parametrize("pkill, ok_ko_nc, code", [
    (MEURT, "1 OK, 0 KO, 0 non", 0),
    ("command sleep 0.45; stop", "0 OK, 0 KO, 1 non", 1),                               # il vit encore
    ("MORTS=twist_deadman; command sleep 0.05; stop", "0 OK, 0 KO, 1 non", 1),          # un zéro reçu, pas le garde
    (MEURT + "; command sleep 0.05; pwm", "0 OK, 1 KO, 0 non", 1),                      # reprise
    ("MORTS=twist_deadman", "0 OK, 1 KO, 0 non", 1),                                    # jamais arrêté
    ("MORTS=twist_deadman; command sleep 1.1; stop", "0 OK, 1 KO, 0 non", 1),           # trop tard
    (MEURT + "; false", "0 OK, 0 KO, 1 non", 1),                                        # pkill échoue : pas de coupure
])
def test_c4_et_le_code_de_sortie(journal, pkill, ok_ko_nc, code):
    """Le faux pkill arrête les roues AVANT de rendre la main : un instant pris après lui viendrait après
    l'arrêt (« immobile »). Un non-conclu donne un code de sortie non nul, comme un KO."""
    lignes, sortie = etape("C4", None, journal, C4.format(pkill))
    assert ok_ko_nc in lignes[-1] and sortie == code, lignes


@pytest.mark.parametrize("avant, code", [("1 1", 0), ("0 1", 1), ("nc 1", 1), ("nc nc", 1)])
def test_un_non_conclu_anterieur_garde_le_protocole_en_erreur(journal, avant, code):
    scenario = C4.format(MEURT) + "".join('verdict {} "avant"\n'.format(v) for v in avant.split())
    assert etape("C4", None, journal, scenario)[1] == code


# ================================================================ le dialogue de coupure, pour de bon
@pytest.fixture
def telecommande(tmp_path):
    """(lancer, trace) : le vrai couper-liaison.sh, avec de faux ip, docker, systemctl, sleep et id seuls à
    pouvoir couper quoi que ce soit ; chacun écrit son appel, daté, dans `trace`."""
    faux, trace = tmp_path / "faux", tmp_path / "trace"
    faux.mkdir()
    trace.touch()
    for nom in ("ip", "docker", "systemctl", "sleep", "id"):
        reponse = {"id": "echo 0", "ip": 'case "$1" in route) echo "$3 dev ${FAUX_DEV-eth7} src 10.0.0.2 uid 0" ;; esac'}
        (faux / nom).write_text('#!/bin/bash\n{}\n[ {} = id ] || echo "$(instant) {} $*" >> "{}"\n'.format(
            reponse.get(nom, ":") + "\n" + INSTANT, nom, nom, trace))
        (faux / nom).chmod(0o755)
    with socket.create_server(("127.0.0.1", 0)) as s:
        port = str(s.getsockname()[1])
    env = dict(os.environ, PATH="{}:{}".format(faux, os.environ["PATH"]), PORT_COUPURE=port, ATTENTE_COUPURE_S="4")

    def lancer(*args, **plus):
        r = subprocess.run(["bash", str(COUPER), *args], env=dict(env, **plus), capture_output=True, text=True, timeout=20)
        return r.returncode, r.stdout + r.stderr

    def appels(attendus=0):
        for _ in range(100):              # la coupure du réseau est détachée
            lignes = [ligne_.split(" ", 2) for ligne_ in trace.read_text().splitlines()]
            if len(lignes) >= attendus:
                break
            threading.Event().wait(0.05)
        return [" ".join(x[:2]) for x in lignes], [x[2] for x in lignes]
    return lancer, appels, env


def attendre_coupure(mot, env):
    # Les faux du PATH ne touchent pas ce côté : attendre_coupure n'appelle que python3.
    return subprocess.Popen(["bash", "-c", "PORT_COUPURE={}; ATTENTE_COUPURE_S={}\n{}\nattendre_coupure {}".format(
        env["PORT_COUPURE"], env["ATTENTE_COUPURE_S"], LECTURE, mot)], stdout=subprocess.PIPE, text=True)


def quand_il_ecoute(env):
    """Attend l'écoute sans s'y connecter : le port est dans /proc/net/tcp*, état 0A."""
    motif = re.compile(r":{:04X} \S+ 0A ".format(int(env["PORT_COUPURE"])))
    for _ in range(100):
        if motif.search(Path("/proc/net/tcp").read_text()):
            return
        threading.Event().wait(0.05)
    raise AssertionError("personne n'écoute")


@pytest.mark.parametrize("quoi, coupures", [
    ("reseau", ["ip route get 127.0.0.1", "sleep 5", "ip link set eth7 down", "sleep 10", "ip link set eth7 up"]),
    ("service", ["sleep 5", "docker stop dadou-telecommande-container"]),
])
def test_le_robot_date_puis_la_telecommande_coupe(telecommande, quoi, coupures):
    lancer, appels, env = telecommande
    robot = attendre_coupure(quoi, env)
    quand_il_ecoute(env)
    code, texte = lancer(quoi, "127.0.0.1")
    instant = robot.communicate(timeout=10)[0].strip()
    assert code == 0, texte
    dates, faits = appels(len(coupures))
    assert faits == coupures
    assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3}", instant)
    coupe = next(i for i, f in enumerate(faits) if " down" in f or " stop " in f)
    assert dates[coupe - 1] <= instant <= dates[coupe]        # après les 5 s, avant la coupure


def test_sans_ok_rien_n_est_coupe(telecommande):
    """Personne n'écoute ; le robot attend une autre étape ; il répond autre chose ; interface introuvable."""
    lancer, appels, env = telecommande
    code, texte = lancer("service", "127.0.0.1")
    assert code == 1 and "RIEN N'EST COUPÉ" in texte
    robot = attendre_coupure("reseau", env)
    quand_il_ecoute(env)
    code, texte = lancer("service", "127.0.0.1")
    assert code == 1 and "RIEN N'EST COUPÉ" in texte
    assert robot.communicate(timeout=10)[0] == ""            # et le robot n'a rien daté : NON CONCLU
    with socket.create_server(("127.0.0.1", int(env["PORT_COUPURE"]))) as s:
        def repondre():
            lien, _ = s.accept()
            with lien:
                lien.recv(64)
                lien.sendall(b"non\n")
        fil = threading.Thread(target=repondre)
        fil.start()
        code, texte = lancer("reseau", "127.0.0.1")
        fil.join(5)
    assert code == 1 and "pas de « ok »" in texte
    for dev in ("lo", ""):
        code, texte = lancer("reseau", "127.0.0.1", FAUX_DEV=dev)
        assert code == 1 and "aucune interface" in texte
    assert lancer("tout", "127.0.0.1")[0] == lancer("reseau")[0] == 1
    threading.Event().wait(0.3)
    assert [f for f in appels()[1] if not f.startswith(("ip route get", "sleep 5"))] == []


def test_les_deux_scripts_parlent_du_meme_port_et_du_vrai_conteneur():
    port = r"^PORT_COUPURE=\$\{PORT_COUPURE:-(\d+)\}"
    couper = COUPER.read_text(encoding="utf-8")
    assert re.search(port, SCRIPT, re.M)[1] == re.search(port, couper, re.M)[1]
    compose = (MACHINES / "telecommande/docker/arm/docker-compose-arm.yml").read_text(encoding="utf-8")
    assert "container_name: " + re.search(r"^CONTENEUR=(\S+)", couper, re.M)[1] in compose
    assert os.access(COUPER, os.X_OK)


def test_vivant_ne_compte_ni_un_fige_ni_un_mort(journal, tmp_path):
    nom = "essai-vivant-{}".format(os.getpid())
    chemin = tmp_path / nom
    chemin.write_text("import time\nprint(1, flush=True)\ntime.sleep(30)\n")
    p = subprocess.Popen(["python3", str(chemin)], stdout=subprocess.PIPE)
    p.stdout.readline()
    # Le nom est coupé en deux : le bash du test ne doit pas se trouver lui-même.
    question = 'vivant "{}""{}" && echo oui || echo non'.format(nom[:8], nom[8:])
    try:
        assert jouer(question, journal) == "oui"
        p.send_signal(19)
        os.waitid(os.P_PID, p.pid, os.WSTOPPED)
        assert jouer(question, journal) == "non"
    finally:
        p.kill()
        os.waitid(os.P_PID, p.pid, os.WEXITED | os.WNOWAIT)
    assert jouer(question, journal) == "non"                 # zombie : pas encore récolté
    p.wait()


@pytest.mark.parametrize("csv, attendu", [
    ("", "0 0"), ("0.0,0.0,0.0,0.0,0.0,0.0\n", "1 0"), ("A message was lost!!!\n0.0,0.0,0.0,0.0,0.0,-0.4\n-0.2,0.0,0.0,0.0,0.0,0.0\n", "2 2"),
])
def test_recus(journal, tmp_path, csv, attendu):
    (tmp_path / "trace").write_text(csv)
    assert jouer('recus "{}" 0'.format(tmp_path / "trace"), journal) == attendu
