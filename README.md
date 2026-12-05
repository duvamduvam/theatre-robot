# theatre-robot — le système Didier en un seul dépôt

Mono-dépôt du robot de théâtre Didier et de ses appareils (télécommande, vision, sono,
lumières, gants) — décidé le 2026-11-01 (`docs/etude-architecture-globale.md`).

## Lire la carte en deux dossiers

| Dossier | Ce qu'on y trouve |
|---|---|
| `packages/` | **QUOI** : un package ROS 2 par fonction, à plat. Noms : `didier_*` (le robot), `telecommande_*` / `sono_*` / `lights_*` (les appareils), `theatre_*` (le commun : contrats, sim, gabarit) |
| `machines/<machine>/` | **OÙ** : ce qui tourne sur chaque machine — **en place depuis L1e-4c (11/11)** : `machine.yml` (packages déployés, launch, nœuds attendus, secrets, fichiers système ; lu par Ansible) + la conf copiée dans `src/<robot\|vision>/conf/` du Pi (compose ARM, scripts, systemd) ; **un Dockerfile par machine**, `machines/<machine>/docker/Dockerfile`, le même pour le Pi et le PC (L2a). `machines/sim/` = la sim du PC : un conteneur par machine (mêmes Dockerfiles que les Pi) + le `monde` Gazebo (L2b), épreuves et fumée. Convention : [`machines/README.md`](machines/README.md) |
| `data/` | le contenu du robot : `json/` (séquences, expressions, lumières, relais), `medias/` (audios, visuels du visage), `db/` — **en place depuis L1e-4b (08/11)**, copié par Ansible dans `src/robot/` du Pi ; vérité unique servie par le robot (catalogue), éditée à travers lui à L1d |
| `deploy/` | Ansible (toutes les machines) — **en place depuis L1e-4a (08/11)** : `cd deploy && ansible-playbook -i hosts deploy-pios.yml -e target_group=robot\|vision`, puis `./ecart-pi.sh <groupe>` |
| `docs/` | documentation **vivante** (architecture, opérations, contrats, chantiers, incidents, matériel) ; `docs/etudes/` = les études, avec leur statut en tête |
| `atelier/` | essais, firmwares des microcontrôleurs, scripts d'atelier — jamais déployé |
| `legacy/` | **TRANSITOIRE (lot L0)** : les quatre anciens dépôts importés avec tout leur historique. Depuis L4d-1c c-3 (spec L4 décision 66, ancienne télécommande supprimée) il ne reste que des bandeaux d'archive (les règles de sécurité roues sont dans le `CLAUDE.md` de la racine) ; il disparaît au lot L5 |

## État de la migration (mis à jour à chaque lot)

| Lot | Statut |
|---|---|
| L0 sauvegardes + squelette | **FAIT le 02/11** : 6 dépôts sauvegardés et poussés, secrets purgés, squelette posé et **validé sur pièce par David**, 4 historiques importés (1 628 commits), **V-R3 rejoué depuis `legacy/` : 21 OK / 0 KO**, tests du cœur verts, Ansible pointe sur `legacy/` |
| L1 contrats + données | **FAIT le 14/11** (hors protocole caméra) — contrats, un nom par robot, catalogue publié, packages `didier_*`, `deploy/` `data/` `machines/` `docs/`, et L1d : séquences, lumières et expressions s'éditent à travers le robot, chaque retouche passe par la sim (édition éteinte sur le robot jusqu'à décision). ⛔ Protocole caméra dû avant tout usage au sol. Détail : [tableau de bord](docs/chantiers.md), [spec L1](docs/spec-L1-contrats-donnees.md) |
| L2 sim multi-conteneurs | **spec fermée écrite le 13/11** ; L2a (un Dockerfile par machine) fusionnée le 14/11 ; L2b (sim = 4 conteneurs, le vrai bringup du robot) prête sur la branche `l2` le 16/11 (2 fumées vertes de suite) — [`docs/spec-L2-sim-multi-conteneurs.md`](docs/spec-L2-sim-multi-conteneurs.md) (5 sous-étapes L2a à L2e) |
| L3 gabarit + sono | **FAIT le 29/11** (L3a à L3d, PR #66, #69, #75) : gabarit d'appareil (`theatre_gabarit`, `tools/nouvel_appareil.py`), la sono en sim avec son épreuve, tuile « Appareils » de la page scène ; reste le déploiement du Pi de la sono — [`docs/spec-L3-gabarit-sono.md`](docs/spec-L3-gabarit-sono.md) |
| L4 télécommande neuve | **spec fermée le 29/11** ; L4a-1 (paquet, logique, rendu), L4a-2 (service de sim, épreuve de fumée) et L4b (chemin roues : conduite armée depuis l'écran, plafond dans la conf) fusionnés (#85, #88, #90) ; L4c (paire STOP / GO allumée de la page scène, BUG par le topic `ticket`, luminosité du visage, plus de signal de présence) fusionné (#95) ; L4d coupé le 30/11 : L4d-1a fusionné (#99) après relecture adverse (logiciel en sim : signal de vie du robot `roues/battement` publié par le deadman, « liaison perdue » qui désarme sans réarmement seul, un seul écrivain sur l'entrée de la télécommande — l'ancienne ne conduit plus —, machines des gants supprimées) ; L4d-1b fusionné pour la machine, le déploiement et l'essai d'écran (#106) ; restent **L4d-1c** (les pilotes matériels : écran, toucher, faders, gant — spec écrite le 02/12, §13) et L4d-2 (le boîtier) — [`docs/spec-L4-telecommande.md`](docs/spec-L4-telecommande.md) |
| L5 ménage | **en cours** (plan : [revue 3 §7](docs/revues/2026-12-01-revue-3.md)) : L5-0 et L5-1 (chaîne roues) fusionnés, L5-1b fusionné (#108), L5-2a, L5-2b et L5-6 écrits sur leurs branches ; reste L5-3 à L5-5 et L5-7 — état au jour le jour : [`docs/chantiers.md`](docs/chantiers.md) |

Pendant la transition, le code vit dans `packages/`, Ansible dans `deploy/`, les données du
robot dans `data/` et la conf des machines dans `machines/` ; la doc dans `docs/` (L1e-4e). Les dossiers cibles encore vides contiennent des
README qui disent ce qui doit y arriver et d'où.
