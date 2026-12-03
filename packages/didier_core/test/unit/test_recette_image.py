"""Une image dont la recette a changé est reconstruite, et l'écart se voit (T45, spec L4 décision 67).

Le rôle `conteneur` (générique : robot, vision, sono, télécommande) calcule sur le Pi l'empreinte de
la recette (Dockerfile + les deux listes de la conf ; la fumée, elle, hache tout docker/ : différence
écrite dans le rôle), la compare à l'ÉTIQUETTE `didier.recette` de l'image du compose (relecture
adverse de c-2 : un pull ou un build à la main ne laissent plus ecart-pi.sh vert), construit si
l'image manque OU si l'étiquette diffère, en posant l'empreinte en étiquette, puis vérifie
l'étiquette de l'image en service. Gravés ici : la liste des fichiers, l'ordre des tâches, les
conditions, l'étiquette des quatre compose ARM, le --check qui rapporte l'écart. La commande
d'empreinte est JOUÉE telle qu'écrite (bash, sha256sum), valeur gravée en littéral.

Mutations jouées (chacune rougit au moins un test) :
  - build seulement si l'image manque (condition de recette retirée) -> test_le_build_suit_l_image_absente_ou_l_etiquette
  - empreinte non passée au build -> test_le_build_suit_l_image_absente_ou_l_etiquette
  - un compose ARM sans l'étiquette -> test_les_quatre_compose_arm_posent_l_etiquette
  - contrôle de l'étiquette après le build qui n'échoue jamais -> test_l_etiquette_est_verifiee_apres_le_build
  - écart non rapporté en --check -> test_l_ecart_se_voit_en_check
  - requirements.txt retiré de la recette -> test_la_recette_est_celle_de_la_fumee
  - pipefail retiré (fichier absent = empreinte d'une sortie vide) -> test_un_fichier_de_recette_absent_fait_echouer
"""
import ast
import pathlib
import subprocess

import yaml

MONO = pathlib.Path(__file__).resolve().parents[4]
ROLE = MONO / "deploy/roles/conteneur"


def _taches():
    return yaml.safe_load((ROLE / "tasks/main.yml").read_text(encoding="utf-8"))


def _tache(nom):
    (t,) = [t for t in _taches() if t["name"] == nom]
    return t


def _defauts():
    return yaml.safe_load((ROLE / "defaults/main.yml").read_text(encoding="utf-8"))


def _empreinte(conf):
    """Joue la commande de la tâche, variables remplacées comme Ansible le ferait."""
    t = _tache("Compute the image recipe fingerprint")["ansible.builtin.shell"]
    cmd = t["cmd"].replace("{{ conteneur_recette | join(' ') }}", " ".join(_defauts()["conteneur_recette"]))
    assert "{{" not in cmd
    return subprocess.run([t["executable"], "-c", cmd], cwd=conf, capture_output=True, text=True)


def _conf(tmp_path, dockerfile="FROM ros:jazzy-ros-base\n"):
    (tmp_path / "docker").mkdir(parents=True)
    (tmp_path / "docker/Dockerfile").write_text(dockerfile, encoding="utf-8")
    (tmp_path / "packages-docker.txt").write_text("python3-serial\n", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("", encoding="utf-8")
    return tmp_path


def test_la_recette_est_celle_de_la_fumee():
    """Les deux listes de la fumée ; pas le compose ARM (différence voulue, écrite dans le rôle)."""
    assert _defauts()["conteneur_recette"] == ["docker/Dockerfile", "packages-docker.txt", "requirements.txt"]
    assert _defauts()["conteneur_conf"] == "{{ ansible_env.HOME }}/{{ ros2_ws }}/src/{{ project_ros_dir }}/conf"
    # Les deux listes sont celles que la fumée lit dans le contexte `conf` (images.py), lues dans son
    # arbre syntaxique (le module de la fumée s'importe avec tout son banc).
    arbre = ast.parse((MONO / "machines/sim/fumee/images.py").read_text(encoding="utf-8"))
    (listes,) = [ast.literal_eval(n.value) for n in arbre.body if isinstance(n, ast.Assign)
                 and [getattr(c, "id", None) for c in n.targets] == ["LISTES_CONF"]]
    assert listes == ("packages-docker.txt", "requirements.txt")


def test_l_empreinte_est_jouee_et_gravee(tmp_path):
    sortie = _empreinte(_conf(tmp_path))
    assert sortie.returncode == 0
    assert sortie.stdout.strip() == "2efdbb7e90ffe0fc5802cb19bd13f86bea32637d75cd32673b60dc67e8903db8"


def test_l_empreinte_change_avec_le_dockerfile(tmp_path):
    a = _empreinte(_conf(tmp_path / "a")).stdout
    b = _empreinte(_conf(tmp_path / "b", "FROM ros:jazzy-ros-base\nRUN true\n")).stdout
    assert a != b


def test_un_fichier_de_recette_absent_fait_echouer(tmp_path):
    conf = _conf(tmp_path)
    (conf / "requirements.txt").unlink()
    assert _empreinte(conf).returncode != 0


ETIQUETTE = ("""docker image inspect -f '{% raw %}{{ index .Config.Labels "didier.recette" }}{% endraw %}' """
             """"$(docker compose -f "{{ conteneur_compose }}" config --images | head -1)\"""")
CONDITION = "image_presente.rc != 0 or (recette_de_l_image.stdout | trim) != recette_courante.stdout"


def test_le_build_suit_l_image_absente_ou_l_etiquette():
    build = _tache("Build the compose image (missing, or its recipe changed)")
    assert build["ansible.builtin.command"]["cmd"] == 'docker compose -f "{{ conteneur_compose }}" build'
    assert build["environment"] == {"DIDIER_RECETTE": "{{ recette_courante.stdout }}"}
    assert build["when"] == [CONDITION, "not ansible_check_mode"]
    lu = _tache("Read the recipe label of the compose image")
    assert lu["ansible.builtin.shell"] == ETIQUETTE
    assert (lu["register"], lu["check_mode"], lu["failed_when"]) == ("recette_de_l_image", False, False)
    assert _tache("Compute the image recipe fingerprint")["register"] == "recette_courante"


def test_les_quatre_compose_arm_posent_l_etiquette():
    for machine in ("robot", "vision", "sono", "telecommande"):
        compose = yaml.safe_load((MONO / f"machines/{machine}/docker/arm/docker-compose-arm.yml").read_text(
            encoding="utf-8"))
        (service,) = compose["services"].values()
        assert service["build"]["labels"] == {"didier.recette": "${DIDIER_RECETTE:-}"}, machine


def test_l_etiquette_est_verifiee_apres_le_build():
    noms = [t["name"] for t in _taches()]
    ordre = ["Look for the compose image on the Pi", "Compute the image recipe fingerprint",
             "Read the recipe label of the compose image", "Report an image missing or built from another recipe",
             "Build the compose image (missing, or its recipe changed)", "Check the recipe label of the image in service",
             "Read the image id the compose will run"]
    assert [noms.index(n) for n in ordre] == sorted(noms.index(n) for n in ordre)
    controle = _tache("Check the recipe label of the image in service")
    assert controle["ansible.builtin.shell"] == ETIQUETTE
    assert controle["failed_when"] == "(recette_en_service.stdout | trim) != recette_courante.stdout"
    assert controle["when"] == "not ansible_check_mode"


def test_l_ecart_se_voit_en_check():
    """En --check rien n'est construit, mais l'écart se rapporte « changed » (ecart-pi.sh rouge)."""
    for nom in ("Compute the image recipe fingerprint", "Read the recipe label of the compose image"):
        assert _tache(nom)["check_mode"] is False
    rapport = _tache("Report an image missing or built from another recipe")
    assert rapport["when"] == "ansible_check_mode" and rapport["changed_when"] == CONDITION


def test_plus_de_fichier_temoin_a_cote_de_l_image():
    assert ".recette-de-l-image" not in (ROLE / "tasks/main.yml").read_text(encoding="utf-8")
