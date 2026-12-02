"""Un redémarrage dû ne passe plus inaperçu (L4d-1c c-0, D41, spec L4 décision 60).

config-hote (config.txt, cmdline.txt) et usb-audio (liste noire de vc4) posent
/var/run/reboot-required ; deploy-pios.yml rejoue l'annonce en dernière ligne ; ecart-pi.sh est
rouge tant que le témoin existe (volet e). Le volet (e) est JOUÉ tel qu'écrit dans ecart-pi.sh, avec
un faux `ansible` en tête du PATH (aucun Pi, aucun ssh) ; sorties gravées en littéral.

Mutations jouées (chacune rougit au moins un test) :
  - volet (e) vert quand le témoin existe -> test_le_volet_e_est_rouge_tant_que_le_temoin_existe
  - réponse illisible prise pour « aucun » -> test_le_volet_e_est_rouge_si_le_pi_ne_repond_pas
  - annonce finale sans condition sur le témoin -> test_deploy_pios_annonce_le_redemarrage_en_derniere_ligne
  - usb-audio sans témoin -> test_la_liste_noire_de_vc4_pose_le_meme_temoin
"""
import pathlib
import subprocess

import yaml

MONO = pathlib.Path(__file__).resolve().parents[4]
DEPLOY = MONO / "deploy"
TEMOIN = "/var/run/reboot-required"


def _volet_e(tmp_path, reponse, rc=0):
    """Joue le bloc (e) d'ecart-pi.sh ; le faux `ansible` rend `reponse` comme le module shell."""
    lignes = (DEPLOY / "ecart-pi.sh").read_text(encoding="utf-8").splitlines()
    debut = next(i for i, l in enumerate(lignes) if l.startswith("# --- (e)"))
    fin = next(i for i, l in enumerate(lignes) if l.startswith("# --- (a)"))
    faux = tmp_path / "ansible"
    faux.write_text(f"#!/bin/bash\nprintf 'c | CHANGED | rc={rc} >>\\n%s\\n' {reponse!r}\n", encoding="utf-8")
    faux.chmod(0o755)
    script = "GROUPE=control\nEXTRA=()\nECART=0\n" + "\n".join(lignes[debut:fin]) + '\necho "ECART=$ECART"\n'
    sortie = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True,
                            env={"PATH": f"{tmp_path}:/usr/bin:/bin", "LC_ALL": "C.UTF-8"}).stdout
    return sortie.splitlines()


def test_le_volet_e_est_rouge_tant_que_le_temoin_existe(tmp_path):
    assert _volet_e(tmp_path, "posé : config.txt ou cmdline.txt modifié par deploy-pios.yml (config-hote)") == [
        "ROUGE (e) redémarrage dû sur control (posé : config.txt ou cmdline.txt modifié par deploy-pios.yml "
        "(config-hote)) : le Pi tourne sur l'ancien réglage — ssh pi@<hôte> sudo reboot",
        "ECART=1"]


def test_le_volet_e_est_vert_sans_temoin(tmp_path):
    assert _volet_e(tmp_path, "aucun") == ["vert  (e) aucun redémarrage dû", "ECART=0"]


def test_le_volet_e_est_rouge_si_le_pi_ne_repond_pas(tmp_path):
    rouge = ["ROUGE (e) témoin de redémarrage illisible sur control", "ECART=1"]
    assert _volet_e(tmp_path, "aucun", rc=1) == rouge
    assert _volet_e(tmp_path, "") == rouge


def test_le_volet_e_lit_le_temoin_que_posent_les_roles():
    texte = (DEPLOY / "ecart-pi.sh").read_text(encoding="utf-8")
    assert f"if [ -e {TEMOIN} ]" in texte
    taches = yaml.safe_load((DEPLOY / "roles/config-hote/tasks/main.yml").read_text(encoding="utf-8"))
    (pose,) = [t for t in taches if t["name"] == "Mark the reboot as required after a config.txt or cmdline.txt change"]
    assert pose["ansible.builtin.copy"]["dest"] == TEMOIN


def test_deploy_pios_annonce_le_redemarrage_en_derniere_ligne():
    (jeu,) = yaml.safe_load((DEPLOY / "deploy-pios.yml").read_text(encoding="utf-8"))
    assert jeu["roles"][-1] == {"role": "conteneur"}
    lit, annonce = jeu["post_tasks"]
    assert lit["ansible.builtin.stat"] == {"path": TEMOIN}
    assert lit["register"] == "redemarrage_du"
    assert annonce["name"] == "Announce the reboot still due (last line of the deployment)"
    assert annonce["when"] == "redemarrage_du.stat.exists"
    assert annonce["ansible.builtin.debug"]["msg"].startswith("REDÉMARRAGE NÉCESSAIRE sur {{ inventory_hostname }}")


def test_la_liste_noire_de_vc4_pose_le_meme_temoin():
    taches = yaml.safe_load((DEPLOY / "roles/usb-audio/tasks/main.yml").read_text(encoding="utf-8"))
    noms = [t["name"] for t in taches]
    liste_noire = taches[noms.index("Write alsa-blacklist.conf")]
    pose = taches[noms.index("Mark the reboot as required after an alsa-blacklist.conf change")]
    assert liste_noire["register"] == "liste_noire_ecrite"
    assert pose["ansible.builtin.copy"]["dest"] == TEMOIN
    assert pose["when"] == "liste_noire_ecrite.changed"
    assert pose["become"] is True
