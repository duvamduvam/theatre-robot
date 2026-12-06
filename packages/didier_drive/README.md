# didier_drive — la chaîne roues

Le seul chemin d'une consigne de mouvement vers le PWM des roues (depuis L5-1, D13) :

```
télécommande ─ cmd_vel_remote (100) ──────────────────────────────┐
séquences ─ wheels ─► wheels_bridge ─ cmd_vel_anim ─► corps_sur ─┤
suivi, route ─ cmd_vel_follow ──────────────────────► corps_sur ─┼─► twist_mux ─ cmd_vel_mux ─► twist_deadman ─ cmd_vel ─► wheels_node (didier_core) ─► PWM
page web ─ cmd_vel_web ─────────────────────────────► corps_sur ─┘
```

Tous les noms sont relatifs : le launch pousse le namespace `/<ROBOT_NAME>/`.

| Fichier | Rôle |
|---|---|
| `config/twist_mux.yaml` | entrées, priorités (100 / 50 / 20 / 10), délai 0,5 s, verrou `e_stop` (255) |
| `launch/drive.launch.py` | twist_mux, corps sûr (sans relance), twist_deadman, wheels_bridge ; `use_sim_time` passé à chacun |
| `didier_drive/twist_deadman_node.py` | le maillon de sécurité : republie `cmd_vel_mux` sur `cmd_vel` (un Twist NaN ou infini ne passe pas : un nul à sa place, sans réarmer, T78) ; 400 ms sans consigne → un Twist nul à chaque tic de 50 ms ; publie `roues/battement` (5 Hz, monotone) |
| `didier_drive/deadman.py` | `TwistDeadman` (pur), `choisir_horloge` et `refuser_sim_hors_43` |
| `didier_drive/wheels_bridge_node.py` | `wheels` des séquences (`anim` vrai, ou `"stop"`) → `cmd_vel_anim` |
| `didier_drive/diff_drive.py`, `wheels_payload.py` | cinématique différentielle, formes `wheels` des séquences (purs) |

## Horloges (T18, L5-1)

Tout ce qui mesure un délai du chemin d'arrêt compte sur l'horloge **monotone hors sim** : un recul
de l'heure système (NTP sur le Pi) ne suspend plus aucune garde.

- `twist_deadman` : péremption de 400 ms et tic de 50 ms sur `choisir_horloge(use_sim_time, …)` —
  la monotone hors sim, l'horloge du nœud (temps simulé) en sim, comme avant L5-1. Le choix est fait
  une fois, à la construction, sur le paramètre `use_sim_time` (déclaré par rclpy pour chaque nœud,
  passé par `drive.launch.py`). `use_sim_time` vrai hors de `ROS_DOMAIN_ID=43` est refusé au
  démarrage (`refuser_sim_hors_43`, T33, L5-1b) : le nœud sort en code 2 sans rien publier.
- `wheels_node` (paquet `didier_core`) : deadman local de 400 ms et minuteur de 100 ms toujours
  sur la monotone. Pas de cas sim : ces roues ne tournent qu'avec un PCA9685.
- le corps sûr : même règle que `twist_deadman` (voir son README).
- `twist_mux` (C++, hors dépôt) garde l'heure du nœud : un recul y laisse la dernière source
  « vivante » plus longtemps, ce qui masque les entrées plus basses sans rien publier de neuf ;
  `twist_deadman`, après lui, coupe quand même à 400 ms monotones (comportement déduit de la
  règle de péremption du mux, non mesuré).

## Tester

```bash
cd packages/didier_drive && ../../.venv/bin/python -m pytest -q -o addopts=
```

Sans ROS : les nœuds s'importent sous le rclpy factice partagé
(`tests/factices/rclpy_factice.py`, D36), qui mène à part l'horloge du nœud et la monotone. Chaque
comportement du deadman est joué dans les deux modes, et un recul de l'heure est simulé. Les
valeurs attendues sont écrites en dur.
