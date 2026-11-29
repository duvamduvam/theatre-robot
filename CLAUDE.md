# theatre-robot — mono-dépôt du système Didier

Règles et commandes seulement. La carte du dépôt est `README.md`, l'état des chantiers et l'ordre
de travail sont dans `docs/chantiers.md`, l'historique dans `docs/` et git. Ne rien y dupliquer.

## Étoile du nord : fiabilité et cohérence

- **Confronter chaque demande au plan** (`docs/chantiers.md`) avant tout code : « conforme » ou
  « rangé dans <lot> ». Seul un bloquant de fiabilité du lot en cours passe devant. Une tâche
  héritée d'une spec est revue : sert-elle encore, un lot suivant la refait-il ?
- **La plus petite correction, au bon endroit, rien « au cas où ».** Architecture : le régisseur
  décide, la bouche raconte, le sélecteur est seul décideur du corps ; les paquets se parlent par
  `theatre_contrats` / `theatre_interfaces`. Toute PR a une section « Cohérence » : où ça se place,
  ce qui est supprimé, les fichiers de plus de 1 000 lignes touchés.
- **Jamais de code pour rattraper un écart du LLM** : meilleure interface (appel d'outil plutôt
  qu'un texte à parser), information manquante, consigne fausse retirée, ou meilleur modèle.
- **Vue d'architecture vérifiée en CI** : `tests/architecture/architecture.toml` (cliquet de
  taille, dépendances permises). Le modifier se justifie dans la PR.
- **Revue d'architecture entière** (Fable, adverse) toutes les 5 PR fusionnées et avant L5 :
  `docs/revues/`.

## Sécurité et confidentialité

- Roues : règles de `legacy/dadou_robot_ros/CLAUDE.md`, sans exception. Roues, arrêt d'urgence,
  carte Sécurité : Opus minimum ; leur conception ou leur relecture avant le terrain : Fable.
- Dépôt public : aucun secret, jamais (secrets dans `~/.config/didier/` du PC, posés par Ansible).
- Mission salariée : rien de l'employeur, du client, du poste ou du réseau de travail (CLAUDE.md
  global).
- Jamais d'extinction du poste depuis un agent (ni `fumee.sh --et-dodo`, ni `systemctl
  poweroff/reboot/suspend`) ; un test d'extinction se fait avec un faux `systemctl` dans le PATH.

## Conventions

- Paquets `didier_*` / `<appareil>_*` / `theatre_*` ; topics **relatifs** (namespace par robot).
- Documentation dans le même lot que le code. La sim marche en fin de lot.

## Commandes

- Tests : `cd packages/<paquet> && ../../.venv/bin/python -m pytest -q -o addopts=` ; vision :
  `cd packages/didier_vision && .venv/bin/python -m pytest -q -o addopts=`. Suites de la CI :
  `.github/workflows/tests.yml`.
- Sim (5 conteneurs) : `machines/sim/docker-compose.yml` ; séance : `machines/sim/seance-chantiers.sh`
  (`--stop`) ; fumée : `cd machines/sim && python3 -m fumee` (voir `docs/operations.md`).
- Déployer un Pi : `cd deploy && ansible-playbook -i hosts deploy-pios.yml -e
  target_group=robot|vision`, puis `./ecart-pi.sh <groupe>` (vert = 0). Paquets copiés par liste
  explicite (`machines/<machine>/machine.yml`). Écarts : `docs/ansible-ecarts.md`.
- Panne du robot : skill `/diag` (`.claude/skills/diag`, incidents dans `docs/incidents/`).
- Télécommande : encore sous `legacy/dadou_control_ros/` jusqu'au lot L4.
