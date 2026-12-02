"""Une image dont la recette a changé est reconstruite, et l'écart se voit (T45, spec L4 décision 67).

Le rôle `conteneur` (générique : robot, vision, sono, télécommande) calcule sur le Pi l'empreinte de
la recette (Dockerfile + les deux listes de la conf, même définition que la fumée), la compare à
~/ros2_ws/.recette-de-l-image, construit si l'image manque OU si l'empreinte diffère, puis écrit
l'empreinte. Gravés ici : la liste des fichiers, l'ordre des tâches, la condition du build, l'écriture
après le build, le --check qui rapporte l'écart. La commande d'empreinte est JOUÉE telle qu'écrite
(bash, sha256sum), valeur gravée en littéral.

Mutations jouées (chacune rougit au moins un test) :
  - build seulement si l'image manque (condition de recette retirée) -> test_le_build_suit_l_image_absente_ou_la_recette
  - empreinte écrite avant le build -> test_l_empreinte_est_ecrite_apres_le_build
  - écriture de l'empreinte sautée en --check -> test_l_ecart_se_voit_en_check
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


def test_le_build_suit_l_image_absente_ou_la_recette():
    build = _tache("Build the compose image (missing, or its recipe changed)")
    assert build["ansible.builtin.command"]["cmd"] == 'docker compose -f "{{ conteneur_compose }}" build'
    assert build["when"] == [
        "image_presente.rc != 0 or (recette_de_l_image.content | default('') | b64decode | trim) "
        "!= recette_courante.stdout",
        "not ansible_check_mode"]
    lu = _tache("Read the recipe fingerprint of the current image")
    assert lu["ansible.builtin.slurp"]["src"] == "{{ ansible_env.HOME }}/{{ ros2_ws }}/.recette-de-l-image"
    assert lu["register"] == "recette_de_l_image"
    assert _tache("Compute the image recipe fingerprint")["register"] == "recette_courante"


def test_l_empreinte_est_ecrite_apres_le_build():
    noms = [t["name"] for t in _taches()]
    ordre = ["Look for the compose image on the Pi", "Compute the image recipe fingerprint",
             "Read the recipe fingerprint of the current image",
             "Build the compose image (missing, or its recipe changed)",
             "Record the recipe fingerprint of the image", "Read the image id the compose will run"]
    assert [noms.index(n) for n in ordre] == sorted(noms.index(n) for n in ordre)
    ecrit = _tache("Record the recipe fingerprint of the image")
    assert ecrit["ansible.builtin.copy"]["dest"] == "{{ ansible_env.HOME }}/{{ ros2_ws }}/.recette-de-l-image"
    assert ecrit["ansible.builtin.copy"]["content"] == "{{ recette_courante.stdout }}\n"


def test_l_ecart_se_voit_en_check():
    """En --check, la lecture est jouée (check_mode: false) et la copie se rapporte « changed »
    sans écrire : aucune condition ne doit la sauter, sinon ecart-pi.sh resterait vert."""
    for nom in ("Compute the image recipe fingerprint", "Read the recipe fingerprint of the current image"):
        assert _tache(nom)["check_mode"] is False
    ecrit = _tache("Record the recipe fingerprint of the image")
    assert "when" not in ecrit and "check_mode" not in ecrit
