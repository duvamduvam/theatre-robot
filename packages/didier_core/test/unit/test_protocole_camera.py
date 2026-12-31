"""Lecture des preuves du protocole caméra (machines/robot/scripts/validate-cmdvel-protocol.sh, T305).

Le script n'est JAMAIS lancé ici : il attend de vraies roues. Seules ses fonctions de lecture, entre ses deux
repères, sont extraites et jouées par bash sur un journal écrit à la main. Délais gravés."""
import re
import subprocess
from pathlib import Path

import pytest

SCRIPT = (Path(__file__).resolve().parents[4] / "machines" / "robot" / "scripts"
          / "validate-cmdvel-protocol.sh").read_text(encoding="utf-8")
LECTURE = re.search(r"^# --- lecture des preuves .*?^# --- fin de la lecture des preuves ---$", SCRIPT, re.M | re.S)[0]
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


@pytest.mark.parametrize("valeur, vrai", [("0", True), ("999", True), ("1000", False), ("-1", False), ("", False),
                                          ("jamais", False), ("reprise", False), ("sans_instant", False)])
def test_sous_1s(journal, valeur, vrai):
    assert (jouer('sous_1s "{}" && echo oui'.format(valeur), journal) == "oui") is vrai


def test_les_coupures_du_protocole():
    """C4 date son propre signal, juste avant de l'envoyer ; C3b et C3c, coupées à la main sur un autre
    appareil, ne rendent jamais « réussi » ; un non-conclu rend le code de sortie non nul."""
    c4 = SCRIPT.split('echo "=== C4')[1]
    assert c4.index("r=$(repere)") < c4.index("geste ") < c4.index("coupure=$(date") < c4.index("pkill -f twist_deadman")
    assert c4.count('verdict "$(sous_1s "$delai" && echo 1 || echo 0)"') == 1 and "$ecart" not in c4
    c3 = SCRIPT.split("(b) Armer")[1].split('echo "=== C4')[0]
    assert c3.count("&& echo nc || echo 0)") == 2 and "echo 1" not in c3
    assert SCRIPT.rstrip().splitlines()[-1].startswith('[ "$ko" = 0 ] && [ "$nc" = 0 ]')
