"""Un déploiement raté se voit (T306, revue externe du 31/12 : constats 8.3, 8.11 et 8.12).

Les VRAIS scripts sont joués avec de faux `colcon`, `ros2`, `sleep`, `sudo` et `docker` en tête du
PATH (aucun conteneur, aucun Pi) ; seuls les chemins /home/ros2_ws sont détournés vers tmp_path.

Mutations jouées (chacune rougit au moins un test) : sentinelle effacée ou launch lancé après un
`colcon build` raté, `pipefail` retiré de compose-up-pi.sh, `restart:` retiré d'un compose ARM.
"""
import pathlib
import subprocess

import pytest
import yaml

MONO = pathlib.Path(__file__).resolve().parents[4]
ENTREE = "scripts/launch-ros-in-docker.sh"
# machine -> (dossier, package de la sentinelle) ; le squelette est comparé à la sono par theatre_gabarit.
ENTREES = {
    "robot": (MONO / "machines/robot", "didier_core"),
    "vision": (MONO / "machines/vision", "didier_vision"),
    "sono": (MONO / "machines/sono", "sono_core"),
    "telecommande": (MONO / "machines/telecommande", "telecommande_core"),
}


def _faux(dossier, nom, corps):
    fichier = dossier / nom
    fichier.write_text(f"#!/bin/bash\n{corps}\n", encoding="utf-8")
    fichier.chmod(0o755)


def _jouer(tmp_path, script, *args, **env):
    env = {"PATH": f"{tmp_path}:/usr/bin:/bin", "LC_ALL": "C.UTF-8", "JOURNAL": str(tmp_path / "appels"), **env}
    # `source`, comme l'ENTRYPOINT des images.
    return subprocess.run(["bash", "-c", 'source "$0" "$@"', str(script), *args], capture_output=True,
                          text=True, env=env, timeout=30)


def _entree(tmp_path, machine, rc_colcon, sentinelle):
    """Un démarrage de conteneur ; (processus, sentinelle présente ?, appels aux faux)."""
    dossier, paquet = ENTREES[machine]
    ws = tmp_path / "ros2_ws"
    change = ws / "src" / paquet / "change"
    if not change.parent.exists():
        change.parent.mkdir(parents=True)
        if sentinelle:
            change.touch()
            (ws / "install").mkdir()
            (ws / "install/setup.bash").touch()     # un ancien install/ utilisable
    script = tmp_path / "entree.sh"
    script.write_text((dossier / ENTREE).read_text(encoding="utf-8").replace("/home/ros2_ws", str(ws)),
                      encoding="utf-8")
    # Comme le vrai colcon : install/setup.bash existe même après un échec.
    _faux(tmp_path, "colcon", f'echo colcon >> "$JOURNAL"; mkdir -p install; touch install/setup.bash; exit {rc_colcon}')
    _faux(tmp_path, "ros2", 'echo ros2 >> "$JOURNAL"')
    _faux(tmp_path, "sleep", 'echo "sleep $1" >> "$JOURNAL"')
    journal = tmp_path / "appels"
    journal.write_text("", encoding="utf-8")
    fait = _jouer(tmp_path, script, ROS_DISTRO="absente")
    return fait, change.exists(), journal.read_text(encoding="utf-8").splitlines()


@pytest.mark.parametrize("sentinelle", [True, False], ids=["sentinelle", "workspace_vierge"])
@pytest.mark.parametrize("machine", sorted(ENTREES))
def test_une_compilation_ratee_ne_lance_rien_et_sera_rejouee(tmp_path, machine, sentinelle):
    for _ in range(2):      # le redémarrage du conteneur recompile, il ne lance pas l'install/ raté
        fait, presente, appels = _entree(tmp_path, machine, 2, sentinelle)
        assert (fait.returncode, presente, appels) == (1, True, ["colcon", "sleep 10"]), fait.stderr
        assert "ERREUR : colcon build a échoué" in fait.stderr


@pytest.mark.parametrize("machine", sorted(ENTREES))
def test_une_compilation_reussie_efface_la_sentinelle_et_lance(tmp_path, machine):
    fait, presente, appels = _entree(tmp_path, machine, 0, True)
    assert (fait.returncode, presente, appels) == (0, False, ["colcon", "ros2"]), fait.stderr


@pytest.mark.parametrize("args, rc_build, rc_up, attendu, appels", [
    ((), 0, 0, 0, ["up"]),
    ((), 0, 17, 17, ["up"]),
    (("build",), 0, 0, 0, ["build", "up"]),
    (("build",), 3, 0, 3, ["build"]),
])
def test_compose_up_rend_le_code_de_docker(tmp_path, args, rc_build, rc_up, attendu, appels):
    texte = (MONO / "deploy/templates/scripts/compose-up-pi.sh").read_text(encoding="utf-8")
    assert "\nLOG_PATH=\n" in texte
    script = tmp_path / "compose-up-pi.sh"
    script.write_text(texte.replace("\nLOG_PATH=\n", f"\nLOG_PATH={tmp_path}\n"), encoding="utf-8")
    _faux(tmp_path, "sudo", 'exec "$@"')
    _faux(tmp_path, "xhost", "exit 1")      # hôte sans écran : ne doit rien arrêter
    _faux(tmp_path, "docker", f'echo "$4" >> "$JOURNAL"; [ "$4" = build ] && exit {rc_build}; exit {rc_up}')
    fait = _jouer(tmp_path, script, *args)
    assert fait.returncode == attendu, fait.stderr
    assert (tmp_path / "appels").read_text(encoding="utf-8").splitlines() == appels


@pytest.mark.parametrize("machine", ["robot", "vision", "sono", "telecommande"])
def test_chaque_conteneur_arm_est_relance_par_docker(machine):
    compose = MONO / "machines" / machine / "docker/arm/docker-compose-arm.yml"
    (service,) = yaml.safe_load(compose.read_text(encoding="utf-8"))["services"].values()
    assert service["restart"] == "unless-stopped"
