"""Lot L3a (28/11) — `verifier_appareil` (spec L3 décision 6) et le squelette généré.

Un appareil COMPLET factice (« sono », le seul nom du registre) est posé dans un dossier
temporaire ; chaque cas casse UNE chose et grave le geste rendu. Puis le squelette est généré
par tools/nouvel_appareil.py (appareil jetable « essai ») : ses tests sont ROUGES, et la liste
des gestes est gravée en entier.
"""
import os
import pathlib
import subprocess
import sys

import pytest

from conftest import MONO, PKG
from theatre_gabarit.essais import (LISTES_A_ETENDRE, PUBLIES_HORS_PREFIXE, Enregistreur, _contrat,
                                     verifier_appareil)

# Les comptes gravés des listes ({services}, {apres_socle} de LISTES_A_ETENDRE) sont lus
# dans le compose et le plan : ceux de l'appareil complet factice ont donc les tailles du dépôt au
# 29/11 — 5 services, 17 épreuves dont 13 à script (image, demarrage, rtf, parle n'en ont pas ; F2 : + pannes ;
# L4a-2 : + telecommande).
IDS_PLAN = ("image", "demarrage", "rtf", "namespace", "catalogue", "parle", "edition", "machines", "sono", "audio",
            "corps_sur", "pannes", "chantiers", "a1", "telecommande", "objets", "conversation")
PLAN_COMPLET = "".join(f'[[epreuve]]\nid = "{i}"\n' + (f'script = "validate-{i}.sh"\n' if i not in (
    "image", "demarrage", "rtf", "parle") else "") + "\n" for i in IDS_PLAN)
README_COMPLET = "".join(f"## {t}\n\ntexte\n\n" for t in (
    "Rôle", "Machine", "Topics", "Comportement", "Pilotes", "Simuler", "Tester", "Déployer"))
FICHIERS_COMPLETS = {
    "packages/sono_core/README.md": README_COMPLET,
    "packages/sono_core/sono_core/contrat.py": 'TOPICS = ("sono/etat", "sono/audio")\n',
    "packages/sono_core/sono_core/noeud.py": "from theatre_gabarit.noeud import NoeudAppareil\n\n\n"
                                             "def main():\n    pass\n\n\nif __name__ == '__main__':\n    main()\n",
    # Cause 10 (bilan L3d) : les 4 modules de theatre_gabarit importés quelque part dans le package.
    "packages/sono_core/sono_core/pilotes/sim.py": "from theatre_gabarit.pilotes import OK\n",
    "packages/sono_core/launch/sono.launch.py": "from theatre_gabarit.lancement import groupe_appareil\n",
    "packages/sono_core/test/test_gabarit.py": "from theatre_gabarit.essais import verifier_appareil\n",
    "machines/sono/machine.yml": "packages: [a]\nlaunch_cmd: x\nnoeuds_attendus: [/didier/sono]\nsentinelle_build: s\n",
    "machines/sono/docker/arm/docker-compose-arm.yml": "services:\n  dadou-sono:\n    stop_signal: SIGINT\n",
    "machines/sono/docker/Dockerfile": 'FROM x\nENTRYPOINT ["/bin/bash", "-c", '
                                       '"source /home/ros2_ws/src/sono/conf/scripts/launch-ros-in-docker.sh"]\n',
    "machines/sono/scripts/launch-ros-in-docker.sh": "#!/bin/bash\nsource /opt/ros/x/setup.sh\n"
                                                    "exec ros2 launch sono_core sono.launch.py \"$@\"\n# fin\n",
    ".github/workflows/tests.yml": "jobs:\n  unit:\n    strategy:\n      matrix:\n        include:\n"
                                   "          - suite: sono_core\n            dir: packages/sono_core\n",
    "machines/sim/docker-compose.yml": "services:\n  monde:\n    image: m\n    volumes:\n"
                                       "      - ./validate-sono.sh:/home/ros2_ws/validate-sono.sh:ro\n"
                                       "  robot:\n  vision:\n  telecommande:\n"
                                       "  sono:\n    image: s\n    stop_signal: SIGINT\n",
    "machines/sim/fumee/plan.toml": PLAN_COMPLET,
    # Cause 11 : les listes gravées du dépôt, en liens vers les VRAIS fichiers (la sono y est).
    **{f: MONO / f for f in sorted({e[1] for e in LISTES_A_ETENDRE})},
}


def _poser(racine, fichiers):
    """Texte -> fichier écrit ; chemin -> lien vers ce fichier du dépôt (lu seulement)."""
    for chemin, texte in fichiers.items():
        f = racine / chemin
        f.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(texte, pathlib.Path):
            if not f.exists():          # déjà là par un package en lien (theatre_contrats)
                os.symlink(texte, f)
        elif texte is not None:
            f.write_text(texte, encoding="utf-8")


def _hors_listes(gestes):
    return [g for g in gestes if " liste gravée : " not in g]


def _verifier(tmp_path, **changes):
    fichiers = dict(FICHIERS_COMPLETS, **{k.replace("__", "/"): v for k, v in changes.items()})
    _poser(tmp_path, {k: v for k, v in fichiers.items() if v is not None})
    return verifier_appareil(tmp_path / "packages" / "sono_core")


def test_appareil_complet_aucun_geste(tmp_path):
    assert _verifier(tmp_path) == []


CAS = {
    # 1. un titre manque
    "titre": ({"packages/sono_core/README.md": README_COMPLET.replace("## Pilotes", "## Pilote")},
              ["G7 README-contrat : titres « ## » attendus dans l'ordre Rôle · Machine · Topics · "
               "Comportement · Pilotes · Simuler · Tester · Déployer (Pilotes)"]),
    # 2. un trou du squelette subsiste
    "trou": ({"machines/sono/README.md": "APPAREIL : une ligne\n"},
             ["trou APPAREIL à remplir : machines/sono/README.md"]),
    # 3. un topic absolu, un topic absent de theatre_contrats.topics
    "topic": ({"packages/sono_core/sono_core/contrat.py": 'TOPICS = ("/sono/etat", "sono/klaxon")\n'},
              ["G2 contrat : topic '/sono/etat' absolu ou absent de theatre_contrats.topics",
               "G2 contrat : topic 'sono/klaxon' absolu ou absent de theatre_contrats.topics"]),
    # 3 bis. un topic du contrat hors du préfixe sono/ (diagnostics admis)
    "prefixe": ({"packages/sono_core/sono_core/contrat.py":
                 'TOPICS = ("sono/etat", "diagnostics", "cmd_vel_web_sur", "corps_sur/etat")\n'},
                ["G2 contrat : topic 'cmd_vel_web_sur' hors du préfixe « sono/ »",
                 "G2 contrat : topic 'corps_sur/etat' hors du préfixe « sono/ »"]),
    # 3 ter (D28). une publication hors du préfixe sono/, non listée ; une absolue ; sono/audio admis
    "publies": ({"packages/sono_core/sono_core/contrat.py":
                 'TOPICS = ("sono/etat",)\nPUBLIES = ("sono/audio", "cmd_vel_remote", "/animation")\n'},
                ["G2 contrat : publication 'cmd_vel_remote' hors du préfixe « sono/ » et absente de "
                 "PUBLIES_HORS_PREFIXE (theatre_gabarit/essais.py, D28)",
                 "G2 contrat : publication '/animation' absolue ou absente de theatre_contrats.topics"]),
    # 5. machine.yml sans deux clés
    "machine": ({"machines/sono/machine.yml": "packages: [a]\nlaunch_cmd: x\n"},
                ["G8 machine : machine.yml sans noeuds_attendus, sentinelle_build"]),
    # 6. pas dans la matrice de la CI
    "ci": ({".github/workflows/tests.yml": "jobs:\n  unit:\n    strategy:\n      matrix:\n        include:\n"
                                          "          - suite: autre\n            dir: packages/autre\n"},
           ["G8 CI : ligne « suite: sono_core » absente de .github/workflows/tests.yml"]),
    # 7. pas de service dans le compose de la sim
    "compose": ({"machines/sim/docker-compose.yml": "services:\n  monde:\n    volumes:\n"
                                                    "      - ./validate-sono.sh:/home/ros2_ws/validate-sono.sh:ro\n"
                                                    "  robot:\n  vision:\n  telecommande:\n  autre:\n"},
                ["G9 sim : service « sono » absent de machines/sim/docker-compose.yml"]),
    # 8. aucune épreuve
    "plan": ({"machines/sim/fumee/plan.toml": PLAN_COMPLET.replace('"sono"', '"autre"')},
             ["G10 fumée : aucune épreuve id = « sono » dans machines/sim/fumee/plan.toml"]),
    # 9. une règle dans le nœud
    "noeud": ({"packages/sono_core/sono_core/noeud.py":
               "from theatre_gabarit.noeud import N\n\n\n"
               "def main(x):\n    return 1 if x > 2 else 0\n\n\nif __name__ == '__main__':\n    main(0)\n"},
              ["G6 nœud : règle dans noeud.py (`if x > 2`) — elle va dans logique.py"]),
    # --- bilan L3d (28/11) -----------------------------------------------------------------------
    # 5 bis. compose ARM sans stop_signal, ou absent
    "arm_signal": ({"machines/sono/docker/arm/docker-compose-arm.yml": "services:\n  dadou-sono:\n    image: x\n"},
                   ["G8 machine : docker/arm/docker-compose-arm.yml sans « stop_signal: SIGINT » "
                    "(ros2 launch en PID 1 ignore SIGTERM)"]),
    "arm_absent": ({"machines/sono/docker/arm/docker-compose-arm.yml": None},
                   ["G8 machine : docker/arm/docker-compose-arm.yml absent ou sans service"]),
    # 5 ter (T3, L4d-1a) : un `pid:` dans le compose ARM ; un script d'entrée qui ne finit pas par
    # `exec ros2 launch` (sans exec, lancé avant une autre commande, ou absent).
    "arm_pid": ({"machines/sono/docker/arm/docker-compose-arm.yml":
                 "services:\n  dadou-sono:\n    stop_signal: SIGINT\n    pid: host\n"},
                ["G8 machine : docker/arm/docker-compose-arm.yml avec « pid: » (le launch doit être le PID 1 "
                 "du conteneur : sa mort emporte tout, T3)"]),
    "entree_sans_exec": ({"machines/sono/scripts/launch-ros-in-docker.sh":
                          "#!/bin/bash\nros2 launch sono_core sono.launch.py \"$@\"\n"},
                         ["G8 machine : la dernière commande de scripts/launch-ros-in-docker.sh n'est pas "
                          "« exec ros2 launch » (le launch doit être le PID 1 du conteneur, T3)"]),
    "entree_pas_en_dernier": ({"machines/sono/scripts/launch-ros-in-docker.sh":
                               "#!/bin/bash\nexec ros2 launch sono_core sono.launch.py &\nwait\n"},
                              ["G8 machine : la dernière commande de scripts/launch-ros-in-docker.sh n'est pas "
                               "« exec ros2 launch » (le launch doit être le PID 1 du conteneur, T3)"]),
    "entree_absente": ({"machines/sono/scripts/launch-ros-in-docker.sh": None},
                       ["G8 machine : la dernière commande de scripts/launch-ros-in-docker.sh n'est pas "
                        "« exec ros2 launch » (le launch doit être le PID 1 du conteneur, T3)"]),
    # 5 quater (T19, L4d-1b) : les trous relevés par la relecture adverse de L4d-1a, un cas chacun.
    **{f"entree_{nom}": ({"machines/sono/scripts/launch-ros-in-docker.sh": f"#!/bin/bash\n{fin}\n"},
                         ["G8 machine : la dernière commande de scripts/launch-ros-in-docker.sh n'est pas "
                          "« exec ros2 launch » (le launch doit être le PID 1 du conteneur, T3)"])
       for nom, fin in (("tube", "exec ros2 launch sono_core sono.launch.py | tee /tmp/log"),
                        ("fond", "exec ros2 launch sono_core sono.launch.py &"),
                        ("ou_sleep", "exec ros2 launch sono_core sono.launch.py || sleep infinity"))},
    "entree_exit_avant": ({"machines/sono/scripts/launch-ros-in-docker.sh":
                           "#!/bin/bash\nexit 0\nexec ros2 launch sono_core sono.launch.py\n"},
                          ["G8 machine : un « exit » précède « exec ros2 launch » dans "
                           "scripts/launch-ros-in-docker.sh (le launch pourrait ne jamais partir, T19)"]),
    **{f"arm_{cle}": ({"machines/sono/docker/arm/docker-compose-arm.yml":
                       f"services:\n  dadou-sono:\n    stop_signal: SIGINT\n    {cle}: {valeur}\n"},
                      [f"G8 machine : docker/arm/docker-compose-arm.yml avec « {cle}: » (le launch doit être le "
                       "PID 1 du conteneur : sa mort emporte tout, T3)"])
       for cle, valeur in (("command", "sleep infinity"), ("entrypoint", "/bin/sh"),
                           ("extends", "{file: autre.yml, service: x}"))},
    "dockerfile_entrypoint": ({"machines/sono/docker/Dockerfile":
                               'ENTRYPOINT ["/bin/bash", "-c", "source /home/ros2_ws/src/sono/conf/scripts/'
                               'launch-ros-in-docker.sh; sleep infinity"]\n'},
                              ["G8 machine : l'ENTRYPOINT de docker/Dockerfile n'est pas ['/bin/bash', '-c', "
                               "'source /home/ros2_ws/src/sono/conf/scripts/launch-ros-in-docker.sh'] "
                               "(le launch doit être le PID 1 du conteneur, T19)"]),
    # 7 bis. service de sim sans stop_signal
    "sim_signal": ({"machines/sim/docker-compose.yml": "services:\n  monde:\n    volumes:\n"
                    "      - ./validate-sono.sh:/home/ros2_ws/validate-sono.sh:ro\n  robot:\n  vision:\n"
                    "  telecommande:\n  sono:\n    stop_signal: SIGTERM\n"},
                   ["G9 sim : service « sono » sans « stop_signal: SIGINT » (ros2 launch en PID 1 ignore SIGTERM)"]),
    # 8 bis. le script de l'épreuve n'est pas monté dans monde
    "montage": ({"machines/sim/docker-compose.yml": "services:\n  monde:\n    volumes:\n"
                 "      - ./validate-sono.sh:/home/ros2_ws/validate-sono.sh\n  robot:\n  vision:\n  telecommande:\n"
                 "  sono:\n    stop_signal: SIGINT\n"},
                ["G10 fumée : « ./validate-sono.sh:/home/ros2_ws/validate-sono.sh:ro » absent des volumes de monde "
                 "(machines/sim/docker-compose.yml)"]),
    # 10. un module de la bibliothèque jamais importé
    "modules": ({"packages/sono_core/launch/sono.launch.py": "import theatre_gabarit\n"},
                ["G6 gabarit : theatre_gabarit.lancement jamais importé par le package (règle d'émergence : "
                 "chaque appareil utilise les 4 modules)"]),
    # 11. l'appareil absent d'une liste gravée ; la liste elle-même introuvable
    "liste": ({"packages/didier_core/test/unit/test_ci_workflow.py":
               "def test_les_huit_suites_documentees_sont_dans_la_ci():\n    assert {'didier_core'}\n"},
              ['G8 liste gravée : « "sono_core" » à ajouter à test_les_huit_suites_documentees_sont_dans_la_ci '
               "de packages/didier_core/test/unit/test_ci_workflow.py"]),
    "liste_introuvable": ({"packages/didier_core/test/unit/test_ci_workflow.py": "def test_autre():\n    pass\n"},
                          ["G8 liste gravée : test_les_huit_suites_documentees_sont_dans_la_ci introuvable dans "
                           "packages/didier_core/test/unit/test_ci_workflow.py (LISTES_A_ETENDRE de "
                           "theatre_gabarit/essais.py à revoir)"]),
}


@pytest.mark.parametrize("cas", sorted(CAS))
def test_chaque_cause_rougit(tmp_path, cas):
    changes, attendu = CAS[cas]
    _poser(tmp_path, dict(FICHIERS_COMPLETS, **changes))
    assert verifier_appareil(tmp_path / "packages" / "sono_core") == attendu


def test_cause_4_hors_registre(tmp_path):
    """Même appareil complet, nommé « essai » : seul le registre manque."""
    fichiers = {k.replace("sono_core", "essai_core").replace("machines/sono/", "machines/essai/"): v
                for k, v in FICHIERS_COMPLETS.items()}
    fichiers[".github/workflows/tests.yml"] = fichiers[".github/workflows/tests.yml"].replace("sono", "essai")
    fichiers["machines/essai/docker/Dockerfile"] = fichiers["machines/essai/docker/Dockerfile"].replace("sono", "essai")
    fichiers["machines/sim/docker-compose.yml"] = ("services:\n  monde:\n    volumes:\n"
                                                   "      - ./v.sh:/home/ros2_ws/v.sh:ro\n"
                                                   "  essai:\n    stop_signal: SIGINT\n")
    fichiers["machines/sim/fumee/plan.toml"] = '[[epreuve]]\nid = "essai"\nscript = "v.sh"\n'
    fichiers["packages/essai_core/essai_core/contrat.py"] = 'TOPICS = ("diagnostics",)\n'
    _poser(tmp_path, fichiers)
    assert _hors_listes(verifier_appareil(tmp_path / "packages" / "essai_core")) == [
        "G2 contrat : « essai » absent de theatre_contrats.appareils.REGISTRE"]


def test_nom_reserve_est_un_geste(tmp_path):
    """Relecture adverse du 28/11 : un appareil « corps_sur » publierait chez le corps sûr."""
    fichiers = {k.replace("sono_core", "corps_sur_core").replace("machines/sono/", "machines/corps_sur/"): v
                for k, v in FICHIERS_COMPLETS.items()}
    fichiers["packages/corps_sur_core/corps_sur_core/contrat.py"] = 'TOPICS = ("corps_sur/etat",)\n'
    _poser(tmp_path, fichiers)
    assert _hors_listes(verifier_appareil(tmp_path / "packages" / "corps_sur_core"))[:2] == [
        "G1 nom : « corps_sur » est réservé (espace de topics existant ou préfixe de mouvement)",
        "G2 contrat : « corps_sur » absent de theatre_contrats.appareils.REGISTRE"]


def test_publies_hors_prefixe_graves():
    """D28 : les écritures hors préfixe permises, nom exact par appareil (la raison est à côté)."""
    assert {a: sorted(p) for a, p in PUBLIES_HORS_PREFIXE.items()} == {"telecommande": [
        "animation", "audio", "cmd_vel_remote", "designate", "jeu/console", "rehearsal/cmd", "robot_lights",
        "ticket"]}
    assert all(r.strip() for p in PUBLIES_HORS_PREFIXE.values() for r in p.values())


def test_exception_telecommande_admise_ailleurs_refusee(tmp_path):
    """Le Twist vers cmd_vel_remote : permis à la télécommande, refusé au même contrat sous un autre nom."""
    contrat = tmp_path / "contrat.py"
    contrat.write_text('TOPICS = ("diagnostics",)\nPUBLIES = ("cmd_vel_remote", "telecommande/etat")\n',
                       encoding="utf-8")
    assert _contrat(contrat, "telecommande") == []
    assert _contrat(contrat, "sono") == [
        "G2 contrat : publication 'cmd_vel_remote' hors du préfixe « sono/ » et absente de "
        "PUBLIES_HORS_PREFIXE (theatre_gabarit/essais.py, D28)",
        "G2 contrat : publication 'telecommande/etat' hors du préfixe « sono/ » et absente de "
        "PUBLIES_HORS_PREFIXE (theatre_gabarit/essais.py, D28)"]


@pytest.mark.parametrize("nom", ["sono", "telecommande"])
def test_contrats_reels_du_depot_passent(nom):
    assert _contrat(MONO / "packages" / f"{nom}_core" / f"{nom}_core" / "contrat.py", nom) == []


def test_fichiers_absents_sont_des_gestes(tmp_path):
    (tmp_path / "packages" / "sono_core").mkdir(parents=True)
    assert verifier_appareil(tmp_path / "packages" / "sono_core")[:1] == ["G7 README-contrat : README.md absent"]
    assert "G6 nœud : noeud.py absent" in verifier_appareil(tmp_path / "packages" / "sono_core")


def test_enregistreur():
    e = Enregistreur(sante="absent")
    assert e.jouer("a.wav") is None and e.sante() == "absent"
    assert e.journal == [("jouer", ("a.wav",)), ("sante", ())]


# --- le squelette généré (appareil jetable « essai ») ---------------------------------------------
OUTIL = pathlib.Path(PKG) / "tools" / "nouvel_appareil.py"
T = "packages/didier_core/test/unit/"
W = "packages/didier_web/test/"          # L5-4a : les tests du pont web ont quitté le cœur

GESTES_ESSAI = [
    'trou APPAREIL à remplir : packages/essai_core/README.md',
    'trou APPAREIL à remplir : packages/essai_core/config/essai.yaml',
    'trou APPAREIL à remplir : packages/essai_core/essai_core/contrat.py',
    'trou APPAREIL à remplir : packages/essai_core/essai_core/logique.py',
    'trou APPAREIL à remplir : packages/essai_core/essai_core/noeud.py',
    'trou APPAREIL à remplir : packages/essai_core/essai_core/pilotes/base.py',
    'trou APPAREIL à remplir : packages/essai_core/essai_core/pilotes/materiel.py',
    'trou APPAREIL à remplir : packages/essai_core/essai_core/pilotes/sim.py',
    'trou APPAREIL à remplir : packages/essai_core/essai_core/reglages.py',
    'trou APPAREIL à remplir : packages/essai_core/package.xml',
    'trou APPAREIL à remplir : packages/essai_core/setup.py',
    'trou APPAREIL à remplir : machines/essai/README.md',
    'trou APPAREIL à remplir : machines/essai/docker/arm/docker-compose-arm.yml',
    'trou APPAREIL à remplir : machines/essai/essai.yaml',
    'trou APPAREIL à remplir : machines/essai/machine.yml',
    'trou APPAREIL à remplir : machines/essai/packages-docker.txt',
    'trou APPAREIL à remplir : machines/essai/requirements.txt',
    'trou APPAREIL à remplir : machines/essai/rpi/asound.conf',
    'trou APPAREIL à remplir : machines/essai/rpi/project_bash',
    "G2 contrat : topic 'essai/etat' absolu ou absent de theatre_contrats.topics",
    'G2 contrat : « essai » absent de theatre_contrats.appareils.REGISTRE',
    'G8 CI : ligne « suite: essai_core » absente de .github/workflows/tests.yml',
    'G9 sim : service « essai » absent de machines/sim/docker-compose.yml',
    'G10 fumée : aucune épreuve id = « essai » dans machines/sim/fumee/plan.toml',
    'G2 liste gravée : « "essai/etat" » à ajouter à TOPICS_APPAREILS de packages/theatre_contrats/test/test_inventaire.py',
    'G2 liste gravée : « "essai/etat" » à ajouter à test_registre_grave de packages/theatre_contrats/test/test_appareils.py',
    'G2 liste gravée : « "essai/ » à ajouter à test_whitelist_est_l_union_spectacle_technique de ' + W + 'test_web_protocol.py',
    'G2 liste gravée : « ("essai/ » à ajouter à test_stop_all_commands_liste_et_ordre_exacts de ' + W + 'test_web_protocol.py',
    'G2 liste gravée : « "essai » à ajouter à test_listes_derivees_du_registre de packages/theatre_contrats/test/test_appareils.py',
    'G2 liste gravée : « "essai » à ajouter à test_topics_lecture_jamais_publiables de ' + W + 'test_web_protocol.py',
    'G2 liste gravée : « "essai » à ajouter à test_stop_all_commands_repetition_route_console_seance_avant_animation de ' + W + 'test_web_protocol.py',
    'G2 liste gravée : « "essai » à ajouter à WHITELIST_BASE_GRAVEE de ' + W + 'test_web_protocol.py',
    'G2 liste gravée : « "essai » à ajouter à STOP_REPETITION de ' + W + 'test_web_protocol.py',
    'G2 liste gravée : « "essai » à ajouter à test_stop_appareils_seulement_types_connus_et_whitelistes de ' + W + 'test_web_protocol.py',
    'G2 liste gravée : « "essai » à ajouter à test_ordres_hors_stop_complement_du_stop de ' + W + 'test_web_protocol.py',
    'G2 liste gravée : « "essai » à ajouter à test_pont_stop_all_arrete_la_sono_en_dernier_apres_les_roues de ' + W + 'test_web_protocol.py',
    'G2 liste gravée : « "essai » à ajouter à test_ligne_sim_gravee de ' + W + 'test_panneau_appareils.py',
    'G2 liste gravée : « "essai » à ajouter à test_ligne_materiel_sante_refus_version de ' + W + 'test_panneau_appareils.py',
    'G2 liste gravée : « "essai » à ajouter à test_fraicheur_a_cinq_secondes de ' + W + 'test_panneau_appareils.py',
    'G2 liste gravée : « "essai » à ajouter à test_jamais_vue_et_illisible de ' + W + 'test_panneau_appareils.py',
    'G2 liste gravée : « "essai » à ajouter à test_etat_hostile_ou_d_un_autre_appareil_illisible_sans_exception de ' + W + 'test_panneau_appareils.py',
    'G6 liste gravée : « "packages/essai_core/launch/essai.launch.py" » à ajouter à test_les_neuf_launch_sont_inventories de ' + T + 'test_namespace_contract.py',
    'G8 liste gravée : « "essai": » à ajouter à CONTEXTES_DOCKERFILE de ' + T + 'test_arborescence.py',
    'G8 liste gravée : « "essai": » à ajouter à COPIES_EN_PLUS de ' + T + 'test_arborescence.py',
    'G8 liste gravée : « "essai/docker/arm/docker-compose-arm.yml" » à ajouter à COMPOSES_DOCKERFILE de ' + T + 'test_arborescence.py',
    'G8 liste gravée : « : "essai" » à ajouter à HOTES_MACHINES de ' + T + 'test_arborescence.py',
    'G8 liste gravée : « "essai_core" » à ajouter à test_les_huit_suites_documentees_sont_dans_la_ci de ' + T + 'test_ci_workflow.py',
    'G9 liste gravée : « "didier-sim-essai" » à ajouter à SERVICES de ' + T + 'test_compose_sim.py',
    'G9 liste gravée : « "essai" » à ajouter à test_espace_de_processus_partage_avec_monde_en_sim_seulement de ' + T + 'test_compose_sim.py',
    'G9 liste gravée : « "/log-essai" » à ajouter à test_journaux_partages_par_monde_et_robot_et_colcon_par_service de ' + T + 'test_compose_sim.py',
    'G9 liste gravée : « "didier-sim-essai" » à ajouter à test_conteneurs_deduits_du_compose_dans_l_ordre_du_fichier de ' + T + 'test_fumee_programme.py',
    'G9 liste gravée : « "essai" » à ajouter à test_services_et_machines_a_noeuds_attendus_deduits de ' + T + 'test_fumee_programme.py',
    'G9 liste gravée : « "machines/essai/docker" » à ajouter à test_chemins_images_graves de ' + T + 'test_fumee_programme.py',
    'G9 liste gravée : « essai » à ajouter à test_image_absente_hors_ligne_invalide_sans_aucun_build de ' + T + 'test_fumee_programme.py',
    'G9 liste gravée : « "log-essai" » à ajouter à test_journaux_et_recolte_deduits_du_compose de ' + T + 'test_fumee_programme.py',
    'G9 liste gravée : « "machines/essai/docker" » à ajouter à test_images_deduites_du_compose de ' + T + 'test_fumee_programme.py',
    'G9 liste gravée : « "log-essai" » à ajouter à test_fumee_complete_de_bout_en_bout_ecrit_la_page_et_rend_le_verrou de ' + T + 'test_fumee_programme.py',
    'G9 liste gravée : « "didier-sim-essai" » à ajouter à test_les_conteneurs_de_la_sim_ne_sont_jamais_pousses_ailleurs de ' + T + 'test_coeurs_reserves.py',
    'G9 liste gravée : « "didier-sim-essai" » à ajouter à test_sim_repetable_en_ligne_de_commande de ' + T + 'test_coeurs_reserves.py',
    'G9 liste gravée : « didier-sim-essai » à ajouter à test_les_conteneurs_de_la_fumee_sont_ceux_du_compose de ' + T + 'test_fumee.py',
    'G10 liste gravée : « "essai" » à ajouter à IDS de ' + T + 'test_fumee_programme.py',
    'G10 liste gravée : « "essai": » à ajouter à test_valeurs_attendues_du_plan_gravees de ' + T + 'test_fumee_programme.py',
    'G10 liste gravée : « ("essai", "validate-essai.sh" » à ajouter à test_valeurs_attendues_du_plan_gravees de ' + T + 'test_fumee_programme.py',
    'G10 liste gravée : « essai, » à ajouter à test_choisir_refuse_un_id_inconnu_avec_la_liste_des_valides de ' + T + 'test_fumee_programme.py',
    'G10 liste gravée : « "validate-essai.sh" » à ajouter à test_le_plan_actuel_donne_les_demarrages_de_sim_graves de ' + T + 'test_fumee_programme.py',
    'G10 liste gravée : « "essai" » à ajouter à test_ordre_canonique_des_epreuves de ' + T + 'test_fumee.py',
    'G10 liste gravée : « ("essai", "non_lance") » à ajouter à test_completer_marque_non_lancees_les_suivantes de ' + T + 'test_fumee.py',
    'G10 liste gravée : « {"id": "essai" » à ajouter à test_page_verte_porte_sha_rtf_et_verifications de ' + T + 'test_fumee.py',
    'G10 liste gravée : « "essai": "non_lance" » à ajouter à test_ligne_historique_format_grave de ' + T + 'test_fumee.py',
    'G10 liste gravée : « "validate-essai.sh" » à ajouter à test_les_compteurs_gravees_sont_ceux_des_scripts_de_verification de ' + T + 'test_fumee.py',
    'G10 liste gravée : « "validate-essai.sh" » à ajouter à EPREUVES de ' + T + 'test_compose_sim.py',
    'G10 liste gravée : « "validate-essai.sh" » à ajouter à SIM_A_PLAT de ' + T + 'test_arborescence.py',
    'G10 liste gravée : « ("essai", "validate-essai.sh » à ajouter à EPREUVES de machines/sim/fumee_page.py',
]


@pytest.fixture
def racine_essai(tmp_path):
    """Une racine jetable : les deux packages communs en liens, et les fichiers PARTAGÉS du dépôt
    en liens lus seulement — listes gravées (LISTES_A_ETENDRE), CI, compose et plan de la sim : un G1
    réel les trouve tels quels, sans l'appareil."""
    (tmp_path / "packages").mkdir()
    for p in ("theatre_contrats", "theatre_gabarit"):
        os.symlink(MONO / "packages" / p, tmp_path / "packages" / p)
    partages = {e[1] for e in LISTES_A_ETENDRE} | {".github/workflows/tests.yml", "machines/sim/docker-compose.yml",
                                                   "machines/sim/fumee/plan.toml"}
    _poser(tmp_path, {f: MONO / f for f in sorted(partages)})
    sortie = subprocess.run([sys.executable, str(OUTIL), "essai", "--racine", str(tmp_path)],
                            capture_output=True, text=True, timeout=60)
    assert sortie.returncode == 0, sortie.stderr
    return tmp_path


def test_generateur_n_ecrit_que_les_trois_dossiers_de_l_appareil(racine_essai):
    ecrits = sorted(str(p.relative_to(racine_essai)) for p in racine_essai.rglob("*")
                    if p.is_file() and not p.is_symlink() and "theatre_" not in str(p.relative_to(racine_essai)))
    assert {e.split("/")[0] + "/" + e.split("/")[1] for e in ecrits} == {"packages/essai_core", "machines/essai",
                                                                         "machines/sim"}
    assert len(ecrits) == 33
    assert not any("appareil_gabarit" in (racine_essai / e).read_text(encoding="utf-8") for e in ecrits)


def test_generateur_refuse_d_ecraser(racine_essai):
    sortie = subprocess.run([sys.executable, str(OUTIL), "essai", "--racine", str(racine_essai)],
                            capture_output=True, text=True, timeout=60)
    assert sortie.returncode == 2
    assert "existe déjà : packages/essai_core, machines/essai, machines/sim/essai" in sortie.stderr
    reserve = subprocess.run([sys.executable, str(OUTIL), "corps_sur", "--racine", str(racine_essai)],
                             capture_output=True, text=True, timeout=60)
    assert "nom réservé : 'corps_sur'" in reserve.stderr
    assert not (racine_essai / "packages" / "corps_sur_core").exists()
    for nom in ("Essai", "x", "essai_core", "1a", "corps_sur", "jeu", "cmd_vel_x", "route2", "wheels",
                "chat_move", "rehearsal"):
        assert subprocess.run([sys.executable, str(OUTIL), nom, "--racine", str(racine_essai)],
                              capture_output=True, timeout=60).returncode == 2


def test_squelette_genere_les_gestes_graves(racine_essai):
    assert verifier_appareil(racine_essai / "packages" / "essai_core") == GESTES_ESSAI


def test_squelette_genere_tests_rouges_pour_les_bonnes_raisons(racine_essai):
    """Les tests de l'appareil jetable : 5 rouges, chacun avec le geste à faire."""
    sortie = subprocess.run([sys.executable, "-m", "pytest", "-q", "-o", "addopts=", "-p", "no:cacheprovider",
                             "-rf"], cwd=racine_essai / "packages" / "essai_core",
                            capture_output=True, text=True, timeout=120)
    echecs = sorted(l.split(" - ")[0] for l in sortie.stdout.splitlines() if l.startswith("FAILED"))
    assert echecs == ["FAILED test/test_contrat_noeud.py::test_a_ecrire", "FAILED test/test_gabarit.py::test_gabarit",
                      "FAILED test/test_logique.py::test_a_ecrire", "FAILED test/test_pilotes.py::test_a_ecrire",
                      "FAILED test/test_reglages.py::test_a_ecrire"]
    for g in ("G3 à faire", "G4 à faire", "G5 à faire", "G6 à faire", "G10 fumée : aucune épreuve"):
        assert g in sortie.stdout


def test_squelette_genere_s_importe_et_ses_fabriques_recoivent_la_config(racine_essai):
    """Bilan L3d (G4, G5 de L3b) : fabrique(config) -> Familles préparées ; nœud sans try ni if."""
    code = ("import sys; sys.path[:0] = ['packages/essai_core', 'packages/theatre_gabarit', 'packages/theatre_contrats']\n"
            "from essai_core.pilotes import sim, materiel\n"
            "from essai_core import logique\n"
            "from theatre_gabarit.pilotes import Familles\n"
            "p, m = sim.fabrique({'k': 1}), materiel.fabrique({'k': 1})\n"
            "assert isinstance(p, Familles) and isinstance(m, Familles)\n"
            "print(p.organe.sante(), m.organe.sante(), logique.Logique(p, {'k': 1}).etat(0))\n")
    sortie = subprocess.run([sys.executable, "-c", code], cwd=racine_essai, capture_output=True, text=True, timeout=60)
    assert sortie.returncode == 0, sortie.stderr
    assert sortie.stdout == "ok absent ([], None)\n"
    noeud = (racine_essai / "packages/essai_core/essai_core/noeud.py").read_text(encoding="utf-8")
    assert ('{"sim": sim.fabrique, "materiel": materiel.fabrique}, reglages.charger)' in noeud
            and "logique.Logique(app.pilote, app.config)" in noeud and "try:" not in noeud)


# --- lot L4a (29/11) : un appareil inscrit au registre SANS ordre (la télécommande) ----------------
CIBLES_D_ORDRES = ("test_whitelist_est_l_union_spectacle_technique",
                   "test_stop_all_commands_liste_et_ordre_exacts",
                   "test_stop_all_commands_repetition_route_console_seance_avant_animation",
                   "WHITELIST_BASE_GRAVEE", "STOP_REPETITION",
                   "test_stop_appareils_seulement_types_connus_et_whitelistes",
                   "test_ordres_hors_stop_complement_du_stop",
                   "test_pont_stop_all_arrete_la_sono_en_dernier_apres_les_roues")


def _listes_dues(tmp_path, ordres):
    from theatre_contrats import appareils
    appareils.REGISTRE["zzz"] = {"etat": "zzz/etat", "ordres": ordres}
    try:
        _poser(tmp_path, {f: MONO / f for f in sorted({e[1] for e in LISTES_A_ETENDRE})})
        (tmp_path / "packages" / "zzz_core").mkdir(parents=True)
        return [g for g in verifier_appareil(tmp_path / "packages" / "zzz_core") if " liste gravée : " in g]
    finally:
        del appareils.REGISTRE["zzz"]


def test_un_appareil_sans_ordre_ne_doit_rien_aux_listes_d_ordres(tmp_path):
    dues = _listes_dues(tmp_path, {})
    assert any("test_topics_lecture_jamais_publiables" in g for g in dues)   # l'état, lui, est dû
    for cible in CIBLES_D_ORDRES:
        assert not any(cible in g for g in dues), cible


def test_un_appareil_avec_un_ordre_doit_les_listes_d_ordres(tmp_path):
    dues = _listes_dues(tmp_path, {"audio": "zzz/audio"})
    for cible in CIBLES_D_ORDRES:
        assert any(cible in g for g in dues), cible


def test_un_fichier_binaire_dans_le_package_ne_fait_pas_lever_la_verification(tmp_path):
    """L4a : la télécommande embarque des polices et des images de référence (octets non UTF-8)."""
    _poser(tmp_path, {k: v for k, v in FICHIERS_COMPLETS.items() if v is not None})
    police = tmp_path / "packages" / "sono_core" / "sono_core" / "polices" / "UbuntuSans.ttf"
    police.parent.mkdir(parents=True)
    police.write_bytes(b"\x00\x01\x00\x00\xa2\x85#\xc1" + b"APPAREIL")      # non UTF-8, mot-clé compris
    assert verifier_appareil(tmp_path / "packages" / "sono_core") == []
