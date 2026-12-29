"""La vraie télécommande sur la sim (T219) : `machines/sim/telecommande-reelle.sh` et ce qu'en fait
`seance-chantiers.sh`, joués avec un FAUX `ssh` et un FAUX `docker` en tête du PATH — jamais le Pi, jamais
la sim. Les faux écrivent chaque appel dans une même trace : l'ORDRE se lit. Attendu écrit en dur.

La règle : jamais deux télécommandes ensemble. La simulée ne repart que si le retour en 42 est confirmé.
"""
import pathlib
import shutil
import signal
import subprocess
import sys

import pytest

from conftest import MONO

SIM = MONO / "machines" / "sim"
# Le domaine demandé se lit dans la commande distante ; un code par domaine, 0 par défaut. Refuse (99) un
# accès sans borne de temps, sans le verrou qui fait passer le retour après l'aller, ou sans relecture.
SSH = """#!/bin/bash
[[ "$*" =~ env\\ ROS_DOMAIN_ID=([0-9]+)\\ docker\\ compose ]] && d=${BASH_REMATCH[1]}
[[ "$*" == *"grep -qx ROS_DOMAIN_ID=$d" ]] || { echo "ssh sans relecture" >>"$TRACE"; exit 99; }
[[ "$(tr '\\0' ' ' </proc/$PPID/cmdline)" == "timeout --foreground 60 ssh "* && "$*" == *" ConnectTimeout=5 "* ]] ||
    { echo "ssh sans borne" >>"$TRACE"; exit 99; }
[[ "$*" == *"sudo -n flock /run/telecommande-domaine.lock env "* ]] || { echo "ssh sans verrou" >>"$TRACE"; exit 99; }
echo "ssh $d" >>"$TRACE"
# SIGNAL : reçu par le script (père du `timeout`) pendant cette attente, comme un Ctrl-C ou un `kill`.
[ -z "${SIGNAL:-}" ] || { kill -s "$SIGNAL" "$(ps -o ppid= -p $PPID)"; exit 255; }
# DISTANT : la commande du Pi est JOUÉE (faux `sudo`), ses fichiers dans $HOME ; « coupee » : plus personne au
# bout de la liaison.
distant="${!#}"
case "${DISTANT:-}" in
joue) bash -c "${distant//\\/tmp\\//$HOME/}"; exit ;;
coupee) bash -c "${distant//\\/tmp\\//$HOME/}" 2>&1 | true; exit 255 ;;
esac
[ "$d" = 43 ] && exit "${SSH_43:-0}"
exit "${SSH_42:-0}"
"""
# Le `sudo` du Pi : le `up` écrit deux lignes, puis note qu'il est allé au bout (code $UP) ; `inspect` dit 43.
SUDO = """#!/bin/bash
case "$*" in
"-n flock "*) sleep 0.3; echo "Container Recreate"; echo "port occupé" >&2; echo "up fini" >>"$TRACE"; exit "${UP:-0}" ;;
"-n docker inspect "*) echo ROS_DOMAIN_ID=43 ;;
esac
"""
# Le `ros2` du conteneur : la simulée répond d'abord, puis la vraie.
ROS2 = """#!/bin/bash
echo "ros2" >>"$TRACE"
[ "$(grep -c ros2 "$TRACE")" = 1 ] && echo '{"pilote": "sim"}' || echo '{"pilote": "materiel"}'
"""
# La simulée : le fichier $FAUX_ETAT vaut « marche », « arret » ou n'existe pas.
DOCKER = """#!/bin/bash
etat=$(cat "$FAUX_ETAT" 2>/dev/null)
# BOUCLE : la commande du conteneur est JOUÉE (faux `ros2`), ses deux `source` lisent un fichier vide.
if [ -n "${BOUCLE:-}" ] && [[ "$*" == "exec didier-sim-monde timeout 90 bash -c "* ]]; then
    dedans="${!#}"
    for chemin in '/opt/ros/$ROS_DISTRO/setup.sh' /home/ros2_ws/install/setup.bash; do
        [[ "$dedans" == *"source $chemin"* ]] || exit 99
        dedans="${dedans/"source $chemin"/source /dev/null}"
    done
    exec timeout 20 bash -c "$dedans"
fi
case "$*" in
info) ;;
"ps -q --filter name=^didier-sim-monde$") [ -n "${SANS_SIM:-}" ] || echo m ;;
"ps -q --filter name=^didier-sim-telecommande$") [ "$etat" = marche ] && echo t ;;
"ps -aq --filter name=^didier-sim-telecommande$") [ -n "$etat" ] && echo t ;;
"stop didier-sim-telecommande") echo "simulée arrêtée" >>"$TRACE"; echo arret >"$FAUX_ETAT" ;;
"start didier-sim-telecommande") echo "simulée relancée" >>"$TRACE"; echo marche >"$FAUX_ETAT" ;;
"exec didier-sim-monde timeout 90 bash -c NS=/didier"*"\$NS/telecommande/etat"*"grep -q materiel"*) echo "noeud ?" >>"$TRACE"; exit "${NOEUD:-0}" ;;
compose*" up "*) tout="$*"; echo "up${tout##* up}" >>"$TRACE" ;;
compose*" down") echo "down" >>"$TRACE" ;;
exec*"ros2 node list"*) echo /didier/x ;;
esac
exit 0
"""


@pytest.fixture
def banc(tmp_path):
    """(jouer, dossier) : `jouer(script, *args, **env)` rend (code, sortie, trace de cet appel)."""
    faux = tmp_path / "faux"
    faux.mkdir()
    for nom, texte in (("ssh", SSH), ("docker", DOCKER), ("sudo", SUDO), ("ros2", ROS2)):
        (faux / nom).write_text(texte, encoding="utf-8")
        (faux / nom).chmod(0o755)
    trace, simulee, journaux = tmp_path / "trace", tmp_path / "simulee", tmp_path / "journaux"
    simulee.write_text("marche\n")
    base = {"PATH": f"{faux}:{pathlib.Path(sys.executable).parent}:/usr/bin:/bin", "HOME": str(tmp_path), "TRACE": str(trace), "FAUX_ETAT": str(simulee),
            "DIDIER_SIM_JOURNAUX": str(journaux), "TELECOMMANDE_PI": "faux@nulle.part.invalid",
            "DOCKER_HOST": "unix:///nulle/part", "PYTHONDONTWRITEBYTECODE": "1"}
    for nom in ("ssh", "docker", "sudo", "ros2"):
        assert shutil.which(nom, path=base["PATH"]) == str(faux / nom)

    def jouer(script, *args, **env):
        trace.write_text("")
        fini = subprocess.run([str(SIM / script), *args], env={**base, **env}, stdin=subprocess.DEVNULL,
                              preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL),
                              capture_output=True, text=True, timeout=60)
        return fini.returncode, fini.stdout + fini.stderr, trace.read_text().splitlines()
    return jouer, tmp_path


def _temoin(dossier):
    return (dossier / "journaux" / "telecommande-reelle").exists()


def _simulee(dossier):
    return (dossier / "simulee").read_text().strip()


def _poser(dossier, simulee="arret"):
    (dossier / "journaux").mkdir(exist_ok=True)
    (dossier / "journaux" / "telecommande-reelle").touch()
    (dossier / "simulee").write_text(simulee + "\n")


# ---------------------------------------------------------------- telecommande-reelle.sh
def test_la_simulee_s_arrete_avant_que_la_vraie_arrive_et_un_noeud_repond(banc):
    jouer, d = banc
    code, sortie, trace = jouer("telecommande-reelle.sh")
    assert code == 0 and trace == ["simulée arrêtée", "ssh 43", "noeud ?"]
    assert "La vraie télécommande pilote la sim" in sortie and _temoin(d) and _simulee(d) == "arret"


@pytest.mark.parametrize("panne, trace_attendue", [
    ({"SSH_43": "255"}, ["simulée arrêtée", "ssh 43", "ssh 42", "simulée relancée"]),
    ({"NOEUD": "124"}, ["simulée arrêtée", "ssh 43", "noeud ?", "ssh 42", "simulée relancée"])])
def test_echec_retour_en_42_confirme_la_simulee_repart(banc, panne, trace_attendue):
    jouer, d = banc
    code, sortie, trace = jouer("telecommande-reelle.sh", **panne)
    assert code == 1 and trace == trace_attendue
    assert "pilote la sim" not in sortie and not _temoin(d) and _simulee(d) == "marche"


def test_echec_a_mi_chemin_42_non_confirme_la_simulee_reste_arretee(banc):
    """Le `up` en 43 a pu réussir avant la coupure : relancer la simulée en ferait deux."""
    jouer, d = banc
    code, sortie, trace = jouer("telecommande-reelle.sh", SSH_43="255", SSH_42="255")
    assert code == 1 and trace == ["simulée arrêtée", "ssh 43", "ssh 42"]
    assert "reste ARRÊTÉE" in sortie and _temoin(d) and _simulee(d) == "arret"


def test_sans_sim_rien_n_est_touche(banc):
    jouer, d = banc
    code, sortie, trace = jouer("telecommande-reelle.sh", SANS_SIM="1")
    assert (code, trace) == (1, []) and "La sim ne tourne pas." in sortie and not _temoin(d)


def test_la_boucle_attend_la_vraie_telecommande(banc):
    """La simulée répond d'abord : on redemande, jusqu'à lire le pilote `materiel`."""
    code, sortie, trace = banc[0]("telecommande-reelle.sh", BOUCLE="1")
    assert (code, trace) == (0, ["simulée arrêtée", "ssh 43", "ros2", "ros2"])
    assert "La vraie télécommande pilote la sim" in sortie


def test_chaque_attente_est_annoncee(banc):
    _, sortie, _ = banc[0]("telecommande-reelle.sh")
    assert sortie.splitlines()[:2] == ["Je demande au Pi le domaine 43 : jusqu'à 60 s…",
                                       "J'attends la vraie télécommande dans la sim : jusqu'à 90 s…"]


@pytest.mark.parametrize("args, nom, numero, trace_attendue", [
    ([], "INT", 2, ["simulée arrêtée", "ssh 43"]), ([], "TERM", 15, ["simulée arrêtée", "ssh 43"]),
    (["--fin"], "INT", 2, ["ssh 42"]), (["--rendre"], "TERM", 15, ["ssh 42"])])
def test_interrompu_le_dit_et_s_arrete_la(banc, args, nom, numero, trace_attendue):
    """Ni retour, ni relance de la simulée : le témoin reste, et le message dit quoi lancer."""
    jouer, d = banc
    if args:
        _poser(d)
    code, sortie, trace = jouer("telecommande-reelle.sh", *args, SIGNAL=nom)
    assert code == -numero and trace == trace_attendue and _temoin(d) and _simulee(d) == "arret"
    assert "le Pi est peut-être en 43" in sortie and sortie.endswith("telecommande-reelle.sh --fin\n")


def test_le_up_du_pi_finit_meme_liaison_coupee(banc):
    """Sa sortie est dans un fichier du Pi : écrite dans la liaison coupée, SIGPIPE le tuerait en route."""
    jouer, d = banc
    code, _, trace = jouer("telecommande-reelle.sh", DISTANT="coupee")
    assert code == 1 and trace == ["simulée arrêtée", "ssh 43", "up fini", "ssh 42", "up fini"] and _temoin(d)


def test_la_sortie_du_pi_n_est_montree_qu_en_cas_d_echec(banc):
    """Le code du `up` décide : en échec, le domaine relu (déjà 43) ne le cache pas."""
    jouer, _ = banc
    code, sortie, _ = jouer("telecommande-reelle.sh", DISTANT="joue")
    assert code == 0 and "port occupé" not in sortie
    code, sortie, trace = jouer("telecommande-reelle.sh", DISTANT="joue", UP="1")
    assert code == 1 and "Container Recreate\nport occupé\n" in sortie and "noeud ?" not in trace


def test_fin_rend_le_pi_puis_relance_la_simulee(banc):
    jouer, d = banc
    _poser(d)
    code, sortie, trace = jouer("telecommande-reelle.sh", "--fin")
    assert sortie.splitlines()[1] == "La télécommande revient en domaine 42 (son écran redémarre)."
    assert code == 0 and trace == ["ssh 42", "simulée relancée"] and not _temoin(d)


def test_fin_pi_eteint_le_dit_et_ne_relance_que_sur_demande(banc):
    jouer, d = banc
    _poser(d)
    code, sortie, trace = jouer("telecommande-reelle.sh", "--fin", SSH_42="255")
    assert code == 1 and trace == ["ssh 42"] and _temoin(d) and _simulee(d) == "arret"
    assert "NON CONFIRMÉ" in sortie and "--fin --simulee" in sortie
    code, sortie, trace = jouer("telecommande-reelle.sh", "--fin", "--simulee", SSH_42="255")
    assert code == 0 and trace == ["ssh 42", "simulée relancée"] and not _temoin(d)
    assert "le Pi doit être ÉTEINT" in sortie


def test_rendre_ne_touche_pas_a_la_simulee(banc):
    jouer, d = banc
    _poser(d)
    code, _, trace = jouer("telecommande-reelle.sh", "--rendre")
    assert (code, trace) == (0, ["ssh 42"]) and not _temoin(d) and _simulee(d) == "arret"


def test_option_inconnue_l_aide_et_rien_d_autre(banc):
    code, sortie, trace = banc[0]("telecommande-reelle.sh", "--simulee")
    assert (code, trace) == (2, []) and "--fin --simulee" in sortie


# ---------------------------------------------------------------- seance-chantiers.sh
def test_seance_sans_temoin_aucun_acces_au_pi(banc):
    jouer, _ = banc
    assert jouer("seance-chantiers.sh", "--stop")[::2] == (0, ["down"])
    assert jouer("seance-chantiers.sh", "--muet")[::2] == (0, ["up -d"])


def test_seance_avec_temoin_rend_d_abord_le_pi(banc):
    jouer, d = banc
    _poser(d)
    assert jouer("seance-chantiers.sh", "--stop")[::2] == (0, ["ssh 42", "down"]) and not _temoin(d)
    _poser(d)
    assert jouer("seance-chantiers.sh", "--muet")[::2] == (0, ["ssh 42", "up -d"]) and not _temoin(d)


def test_seance_pi_eteint_stop_va_au_bout_et_le_lancement_se_passe_de_la_simulee(banc):
    jouer, d = banc
    _poser(d)
    code, sortie, trace = jouer("seance-chantiers.sh", "--stop", SSH_42="255")
    assert (code, trace) == (0, ["ssh 42", "down"]) and "NON CONFIRMÉ" in sortie and _temoin(d)
    code, sortie, trace = jouer("seance-chantiers.sh", "--muet", SSH_42="255")
    assert (code, trace) == (0, ["ssh 42", "up -d --scale telecommande=0"]) and _temoin(d)
    assert "SANS télécommande simulée" in sortie
