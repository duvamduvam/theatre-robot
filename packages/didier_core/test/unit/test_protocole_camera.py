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

from didier_core.actions.wheels import Wheels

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
ps() { echo "      1"; }                    # le conteneur a démarré il y a une seconde
timeout() { shift; "$@"; }
pkill() { MORTS="$MORTS twist_deadman"; }
geste() { echo "GESTE $1"; }
"""


def test_c0_douze_battements_en_3_s(journal):
    for battements, attendu in ((13, "1 0 0"), (12, "0 1 0"), (0, "0 1 0")):      # le premier ouvre les 3 s
        scenario = 'ros2() {{ for i in $(seq 1 {}); do echo "received_timestamp: $((i * 200000000))"; done; }}'.format(battements)
        assert bilan(etape("C0", "C1", journal, scenario)[0]) == attendu


@pytest.mark.parametrize("scenario", [
    'ps() { echo 86400; }',                                                       # démarré hier
    'ps() { :; }', 'ps() { echo 1; return 1; }',                                  # âge inconnu
    'ps() { echo 0; }; touch "$LOG.2026-12-30"',                                  # tourné, ou encore écrit, depuis
])
def test_c0_refuse_un_journal_qui_a_pu_perdre_des_noeuds(journal, scenario):
    lignes, code = etape("C0", "C1", journal, scenario)
    assert code == 1 and "PROTOCOLE REFUSÉ" in lignes[-1] and "restart robot.service" in lignes[-1]


def test_un_journal_tourne_avant_le_demarrage_ne_gene_pas(journal):
    (journal.parent / "robot.log.2026-12-30").touch()
    threading.Event().wait(2.1)
    assert jouer('ps() { echo 0; }; journal_entier && echo oui', journal) == "oui"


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
  1) pwm %s ;; 2) pwm %s ;; 3) pwm %s ;; 4) pwm %s ;; esac; [ $n = "$SANS_ARRET" ] || stop; }
"""
# Ce que la vraie chaîne donne, faders à fond à 100 % puis à 40 % (test_faders_au_pwm.py).
BONS = ("13579 13579", "13579 0", "0 13579", "8431 8431")


@pytest.mark.parametrize("passes, attendu", [
    (BONS, "4 0 0"),
    (BONS[:3] + ("8591 8591",), "4 0 0"),                                # 5000 + 40 % de 8579 + 160
    (BONS[:3] + ("8592 8431",), "3 1 0"),
    (BONS[:3] + ("8431 8592",), "3 1 0"),
    (BONS[:3] + ("13578 13578",), "3 1 0"),                              # 40 % sans effet : « moins qu'à 100 % » suffisait
    (BONS[:3] + ("8431 0",), "3 1 0"),
    (("13579 13579", "13579 5000", "0 13579", "8431 8431"), "3 1 0"),    # T31 : la roue du fader au centre reçoit du PWM
    (("13579 13579", "13579 0", "5000 13579", "8431 8431"), "3 1 0"),
])
def test_c1_compare_les_pwm_et_joue_un_seul_fader(journal, passes, attendu):
    assert bilan(etape("C1", "C2", journal, C1 % passes)[0]) == attendu


@pytest.mark.parametrize("passe", [1, 2, 3, 4])
def test_c1_exige_l_arret_au_lacher_a_chaque_passe(journal, passe):
    assert bilan(etape("C1", "C2", journal, "SANS_ARRET={}".format(passe) + C1 % BONS)[0]) == "3 1 0"


def test_le_pwm_minimal_du_script_est_celui_des_roues():
    assert int(re.search(r"^MIN_PWM=(\d+)", SCRIPT, re.M)[1]) == Wheels.MIN_PWM == 5000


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


@pytest.mark.parametrize("refuse, dit", [("true", "0 OK, 1 KO, 0 non"), ("false", "1 OK, 0 KO, 0 non")])
def test_c3a_s_arrete_si_le_verrou_n_est_pas_pose_ou_pas_leve(journal, refuse, dit):
    scenario = 'geste() {{ twist 0.25; }}\nros2() {{ [[ "$*" != *"data: {}"* ]]; }}'.format(refuse)
    lignes, code = etape("C3 on", "C3b", journal, scenario)
    assert code == 1 and dit in lignes[-1] and "verrou levé" not in "\n".join(lignes)


# La télécommande publie son état dès que la liaison revient (pendant le geste).
COUPURE_JOUEE = """
attendre_coupure() {{ pwm; instant; command sleep 0.05; {}; }}
geste() {{ echo etat >> "$TRACE"; }}
ros2() {{ [[ "$*" != *"data: true"* ]] || echo VERROU >&3; }}
exec 3>&1
"""
PERDUE = "command sleep 0.45; stop"                                  # le délai de 400 ms du deadman


@pytest.mark.parametrize("ensuite, c3b, c3c", [
    (PERDUE, "1 0 0", "1 0 0"),
    ("stop", "0 0 1", "1 0 0"),                                      # C3b : 50 ms, un zéro reçu et pas la liaison perdue
    ("command sleep 1.1; stop", "0 1 0", "0 0 1"),                   # en C3c, à qui revient la seconde ?
])
def test_c3b_et_c3c_comptent_depuis_la_coupure_annoncee(journal, ensuite, c3b, c3c):
    scenario = COUPURE_JOUEE.format(ensuite)
    for bornes, attendu in ((("C3b", "C3c"), c3b), (("C3c", "C4"), c3c)):
        lignes, _ = etape(*bornes, journal, scenario)
        assert bilan(lignes) == attendu and "VERROU" not in lignes, lignes


@pytest.mark.parametrize("bornes", [("C3b", "C3c"), ("C3c", "C4")])
@pytest.mark.parametrize("ensuite", ["pwm", PERDUE + "; command sleep 0.05; pwm", 'rm "$LOG"'])
def test_roues_pas_arretees_l_e_stop_est_pose_et_le_protocole_finit_avant_c4(journal, bornes, ensuite):
    lignes, code = etape(*bornes, journal, COUPURE_JOUEE.format(ensuite))
    texte = "\n".join(lignes)
    assert code == 1 and "VERROU" in lignes and "COUPER LA PUISSANCE" in texte and "e_stop posé" in texte
    assert "PROTOCOLE ARRÊTÉ (" + bornes[0] in lignes[-1] and "0 OK, 1 KO, 0 non" in lignes[-1]
    lignes, code = etape(*bornes, journal, COUPURE_JOUEE.format(ensuite) + "ros2() { [[ \"$*\" != *e_stop* ]]; }")
    assert code == 1 and "e_stop NON posé" in "\n".join(lignes)


def test_e_stop_de_secours_parti_tout_de_suite_mais_dit_pose_seulement_si_tous_l_ont(journal):
    """Huit abonnés depuis T177 : le premier trouvé peut être un servo, le mux (les roues) n'a alors rien reçu."""
    ros2 = 'ros2() { [[ "$*" == *"data: true"* ]] || return 0; echo "VERROU $*" >&3; [[ "$*" != *"-w 8 "* ]]; }'
    lignes, code = etape("C3b", "C3c", journal, COUPURE_JOUEE.format("pwm") + ros2)
    envois = [i for i, l in enumerate(lignes) if l.startswith("VERROU")]
    assert code == 1 and [("-w 1 " in lignes[i], "-w 8 " in lignes[i]) for i in envois] == [(True, False), (False, True)]
    alerte, = [i for i, l in enumerate(lignes) if "COUPER LA PUISSANCE" in l]
    assert alerte < envois[0] and "e_stop NON posé" in "\n".join(lignes) and "e_stop posé" not in "\n".join(lignes)


def test_c3b_liaison_jamais_revenue_non_conclu(journal):
    """Un message d'AVANT le retour (les 12 s) ne le prouve pas."""
    for scenario in ("geste() { :; }", 'geste() { :; }; sleep() { [ $1 != 12 ] || echo etat >> "$TRACE"; }'):
        lignes, _ = etape("C3b", "C3c", journal, COUPURE_JOUEE.format(PERDUE) + scenario)
        assert bilan(lignes) == "0 0 1" and "liaison pas revenue" in "\n".join(lignes)


def test_c3b_attend_12_s_avant_le_geste_et_5_s_apres(journal):
    scenario = COUPURE_JOUEE.format(PERDUE) + 'geste() { echo etat >> "$TRACE"; echo GESTE; }; sleep() { echo "SLEEP $1"; }'
    lignes, _ = etape("C3b", "C3c", journal, scenario)
    assert [x for x in lignes if x.startswith(("SLEEP", "GESTE"))] == ["SLEEP 12", "GESTE", "SLEEP 5"]


@pytest.mark.parametrize("connue, demandes, retenue", [("", 1, "10.0.0.7"), ("10.0.0.8", 0, "10.0.0.8")])
def test_c3b_demande_l_adresse_de_la_telecommande_si_elle_manque(journal, connue, demandes, retenue):
    scenario = COUPURE_JOUEE.format(PERDUE) + """IP_TELECOMMANDE={}
read() {{ [ "$2" = -p ] || {{ builtin read "$@"; return; }}; echo DEMANDE; IP_TELECOMMANDE=10.0.0.7; }}""".format(connue)
    lignes, _ = etape("C3b", "C3c", journal, scenario, 'echo "IP $IP_TELECOMMANDE"')
    assert (lignes.count("DEMANDE"), lignes[-1]) == (demandes, "IP " + retenue)


@pytest.mark.parametrize("bornes", [("C3b", "C3c"), ("C3c", "C4")])
def test_sans_coupure_annoncee_non_conclu(journal, bornes):
    assert bilan(etape(*bornes, journal, "attendre_coupure() { pwm; stop; }")[0]) == "0 0 1"


def test_c3b_voit_une_reprise_au_retour_du_reseau(journal):
    """La reprise arrive après l'arrêt, pendant que David regarde l'écran."""
    for scenario in ("geste() { command sleep 0.05; pwm; }", "sleep() { [ $1 != 5 ] || { command sleep 0.05; pwm; }; }"):
        lignes, code = etape("C3b", "C3c", journal, COUPURE_JOUEE.format(PERDUE) + scenario)
        assert code == 1 and "0 OK, 1 KO" in lignes[-1] and "arrêt « reprise »" in lignes[-1]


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
    tournent = pkill == "MORTS=twist_deadman" or pkill.endswith("pwm")
    assert ("COUPER LA PUISSANCE" in "\n".join(lignes)) is tournent


def test_minuit_passe_pendant_le_protocole_non_conclu(journal):
    lignes, code = etape("C4", None, journal, C4.format(MEURT) + 'ps() { echo 90000; }')
    assert "1 OK, 0 KO, 1 non" in lignes[-1] and code == 1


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
        reponse = {"id": "echo ${FAUX_ID-0}", "docker": "exit ${FAUX_DOCKER-0}",
                   "ip": 'case "$*" in route*) echo "$3 dev ${FAUX_DEV-eth7} src 10.0.0.2 uid 0" ;;\n'
                         '*down) cut -d" " -f6 /proc/$$/stat > "%s"; exit ${FAUX_DOWN-0} ;;\n'
                         '*up) [ "$(grep -c " up$" "%s")" -ge ${FAUX_UP-1} ] ;; esac' % (tmp_path / "session", trace)}
        (faux / nom).write_text('#!/bin/bash\n{}\n[ {} = id ] || echo "$(instant) {} $*" >> "{}"\n{}\n'.format(
            INSTANT, nom, nom, trace, reponse.get(nom, ":")))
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
    return subprocess.Popen(["bash", "-c", "PORT_COUPURE={}; ATTENTE_COUPURE_S={}; IP_TELECOMMANDE={}\n{}\nattendre_coupure {}".format(
        env["PORT_COUPURE"], env["ATTENTE_COUPURE_S"], env.get("IP_TELECOMMANDE", "127.0.0.1"), LECTURE, mot)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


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
    instant, dit = robot.communicate(timeout=10)
    instant = instant.strip()
    assert code == 0 and "par 127.0.0.1\n" in dit, texte
    dates, faits = appels(len(coupures))
    assert faits == coupures
    assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3}", instant)
    coupe = next(i for i, f in enumerate(faits) if " down" in f or " stop " in f)
    assert dates[coupe - 1] <= instant <= dates[coupe]        # après les 5 s, avant la coupure


@pytest.mark.parametrize("attendue", ["10.0.0.7", ""])
def test_une_autre_adresse_que_la_telecommande_ne_date_rien(telecommande, attendue):
    lancer, appels, env = telecommande
    robot = attendre_coupure("service", dict(env, IP_TELECOMMANDE=attendue))
    quand_il_ecoute(env)
    code, texte = lancer("service", "127.0.0.1")
    instant, dit = robot.communicate(timeout=10)
    assert code == 1 and "RIEN N'EST COUPÉ" in texte and instant == ""
    assert "127.0.0.1 : REFUSÉE (attendue de « {} »)".format(attendue) in dit
    assert appels()[1] == ["sleep 5"]


def couper(telecommande, quoi, **plus):
    """(code, texte) de couper-liaison.sh, le robot ayant répondu ok."""
    lancer, _, env = telecommande
    robot = attendre_coupure(quoi, env)
    quand_il_ecoute(env)
    fait = lancer(quoi, "127.0.0.1", **plus)
    robot.communicate(timeout=10)
    return fait


def test_une_coupure_ratee_n_est_pas_annoncee(telecommande):
    code, texte = couper(telecommande, "reseau", FAUX_DOWN="1")
    assert code == 1 and "ÉCHEC : eth7 pas coupée" in texte and "rétablie" not in texte
    threading.Event().wait(0.3)
    assert telecommande[1]()[1][-1] == "ip link set eth7 down"          # rien à rétablir
    code, texte = couper(telecommande, "service", FAUX_DOCKER="1")
    assert code == 1 and "ÉCHEC : dadou-telecommande-container pas arrêté" in texte and "relancer" not in texte


def test_le_reseau_est_retabli_detache_et_jusqu_au_succes(telecommande, tmp_path):
    code, texte = couper(telecommande, "reseau", FAUX_UP="3")
    assert code == 0 and "eth7 coupée, rétablie dans 10 s" in texte
    assert telecommande[1](9)[1][3:] == ["sleep 10", "ip link set eth7 up", "sleep 1", "ip link set eth7 up", "sleep 1",
                                         "ip link set eth7 up"]
    assert int((tmp_path / "session").read_text()) != os.getsid(0)      # la fin de la session SSH ne la tue pas


def test_sans_root_rien_n_est_coupe(telecommande):
    lancer, appels, _ = telecommande
    code, texte = lancer("reseau", "127.0.0.1", FAUX_ID="1000")
    assert code == 1 and "à lancer avec sudo" in texte and appels()[1] == []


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
