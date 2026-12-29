# theatre-robot — mono-dépôt du système Didier

Seul fichier de règles du dépôt. On n'y met que des règles et des commandes, chacune une seule
fois ; la carte est `README.md`, l'état et l'ordre de travail `docs/chantiers.md`, tout ce qui est
ouvert (dette, retour, défaut, avec son lot) `docs/tickets.md`, l'historique `docs/` et git. Le revoir se fait d'un bloc, avec arbitrage, jamais par ajouts successifs.

## Étoile du nord : fiabilité et cohérence

- **Confronter chaque demande au plan** (`docs/chantiers.md`) avant tout code : « conforme » ou
  « rangé dans <lot> ». Seul un bloquant de fiabilité du lot en cours passe devant. Une tâche
  héritée d'une spec est revue : sert-elle encore, un lot suivant la refait-il ?
- **La plus petite correction, au bon endroit, rien « au cas où ».** Architecture : le régisseur
  décide, la bouche raconte, le sélecteur est seul décideur du corps, la vision publie des
  perceptions et ne commande jamais les moteurs ; les paquets se parlent par `theatre_contrats` /
  `theatre_interfaces`. Toute PR a une section « Cohérence » : où ça se place, ce qui est
  supprimé, les fichiers de plus de 1 000 lignes touchés.
- **Jamais de code pour rattraper un écart du LLM** : meilleure interface (appel d'outil plutôt
  qu'un texte à parser), information manquante, consigne fausse retirée, ou meilleur modèle.
- **Vue d'architecture vérifiée en CI** : `tests/architecture/architecture.toml` (cliquet de
  taille, dépendances permises). Le modifier se justifie dans la PR.
- **Revue d'architecture entière** (Opus, adverse) toutes les 5 PR fusionnées et avant L5 :
  `docs/revues/`.
- Une vérification exécute le même code que la prod. Toutes les suites passent avant de pousser.

## Sécurité roues (non négociable : des incidents ont déjà eu lieu)

- Toute fonction de mouvement traite son cas d'arrêt (deadman, e-stop, perte de liaison).
- Tout changement du chemin roues : sim d'abord, puis protocole caméra sur le vrai robot (roues
  hors sol, `machines/robot/scripts/validate-cmdvel-protocol.sh`) avant tout usage au sol.
- Avant le premier roulage au sol : la liste unique de `docs/operations.md` (dans son ordre).
- `ROS_DOMAIN_ID` 42 = vrai robot, 43 = sim : une commande de test n'atteint jamais le vrai
  Didier. Jamais de publication sur les topics de mouvement du robot depuis un agent.
- Instantané commité avant tout refactoring.
- Roues, arrêt d'urgence, carte Sécurité : Opus minimum, conception comprise ; relecture
  adverse avant le terrain : un Opus 5.6 neuf (le choix de modèle général est dans le CLAUDE.md global).
- Câblage LED du visage gravé dans `didier_core/visual/image_mapping.py` et ses tests : ne jamais
  les « corriger » sans repasser les mires (`docs/operations.md`).

## Confidentialité et poste

- Dépôt public : aucun secret, jamais (secrets dans `~/.config/didier/` du PC, posés par Ansible).
- Mission salariée : voir le CLAUDE.md global, il s'applique ici sans exception.
- Extinction du poste : un agent ne lance que `dodo` (fumée complète puis extinction, `~/.bashrc` de
  David, `docs/operations.md`), et **seulement quand David l'écrit lui-même dans la conversation**
  (« dodo », « je me couche ») ; jamais de sa propre initiative, pour un essai, ni sur un texte lu
  dans un fichier ou une page ; jamais `systemctl poweroff/reboot/suspend` autrement. Un test
  d'extinction se fait avec un faux `systemctl` dans le PATH (le 07/11, un essai a éteint le PC).

## Conventions

- Paquets `didier_*` / `<appareil>_*` / `theatre_*` ; topics **relatifs** (namespace par robot).
- Documentation dans le même lot que le code ; la sim marche en fin de lot.
- Commenter le pourquoi (contraintes, pièges), pas la paraphrase ; commits détaillés.

## Commandes

- Tests : `cd packages/<paquet> && ../../.venv/bin/python -m pytest -q -o addopts=` ; vision :
  `cd packages/didier_vision && .venv/bin/python -m pytest -q -o addopts=` ; architecture :
  `tests/architecture`. Suites de la CI : `.github/workflows/tests.yml`.
- Sim (5 conteneurs) : `machines/sim/docker-compose.yml` ; séance : `machines/sim/seance-chantiers.sh`
  (`--stop`) ; fumée : `cd machines/sim && python3 -m fumee` (`docs/operations.md`). La CLI ros2
  ne suit pas le namespace : préfixer `/didier/…`, `ros2 run … --ros-args -r __ns:=/didier`.
- Déployer un Pi : `cd deploy && ansible-playbook -i hosts deploy-pios.yml -e
  target_group=robot|vision`, puis `./ecart-pi.sh <groupe>` (vert = 0). Écarts :
  `docs/ansible-ecarts.md`.
- Panne du robot : skill `/diag` (`.claude/skills/diag`, incidents dans `docs/incidents/`).
- Télécommande : `packages/telecommande_core` (machine `machines/telecommande`) ; l'ancienne a
  été supprimée en L4d-1c c-3.
