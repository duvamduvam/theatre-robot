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
| `legacy/` | **Archive (soldé le 05/12, L5)** : les quatre anciens dépôts ont été importés avec leur historique au lot L0 ; il ne reste que des README d'archive. Les règles de sécurité roues sont dans le `CLAUDE.md` de la racine |

## Migration vers le mono-dépôt : TERMINÉE le 06/12 (#147)

Commencée le 02/11 (L0), finie à la fusion de la pile L5 (#119 → #146, PR #147) : les quatre
anciens dépôts sont importés avec leur historique, le code vit dans `packages/`, Ansible dans
`deploy/`, les données du robot dans `data/`, la conf des machines dans `machines/`, la doc dans
`docs/` ; `legacy/` ne garde que des README d'archive.

| Lot | Contenu | Fini le |
|---|---|---|
| L0 | sauvegardes, squelette, import des historiques | 02/11 |
| L1 | contrats, données, paquets `didier_*`, Ansible depuis `deploy/` | 14/11 |
| L2a-b | sim multi-conteneurs (un conteneur par machine) | 16/11 |
| L3 | gabarit d'appareil + sono | 29/11 |
| L4a-c, L4d-1a-b | télécommande neuve (logiciel) | 02/12 |
| L5 | ménage : contrat unique, nœuds minces, tests dans leurs paquets, gros fichiers découpés | 06/12 |

Les nouveautés se construisent désormais sur cette base : télécommande matérielle (L4d-1c,
L4d-2), page de contrôle (L2c-L2e), Pi de la sono — voir [`docs/chantiers.md`](docs/chantiers.md).
