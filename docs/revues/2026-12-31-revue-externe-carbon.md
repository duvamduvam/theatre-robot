# Revue externe du code par Gemini 4 Carbon : 31/12/2026 (partielle)

Même commit (`f77afdf4`), même consigne et même découpage que la [revue Astra](2026-12-31-revue-externe-astra.md),
sans que Carbon connaisse les constats d'Astra. **Seul le lot 1 (roues et corps sûr) a abouti** : le service est
ensuite tombé en panne. Les sept autres lots restent à passer.

Vérifié : **R** reproduit sur le PC, **L** relu dans le code, **—** non contrôlé. Aucun essai sim, Pi ou robot.
Lecture entière prouvée : les quatre repères du lot sont exacts.

## Lot 1 : 13 constats

| N° | Gravité | Constat | Où | Astra | Vérifié |
|---|---|---|---|---|---|
| C1.1a | critique | Balayage tout NaN = espace libre | `didier_corps_sur/balayage.py:98` | 1.2 | R |
| C1.1b | critique | **Obstacle à moins de 5 cm du lidar (ou codé `-inf`) = espace libre** | `balayage.py:116,123` | non vu | R |
| C1.2 | critique | `[NaN, NaN]` changé en avance pleine ; de même `[true, true]` ; forme dict non bornée | `didier_drive/wheels_payload.py:42,47` | 1.1 (NaN seul) | R |
| C1.3 | critique | Pivot permis en zone ARRET alors que flancs et arrière ne sont pas vus ; arrière de la caisse à 0,67 m de l’essieu pour un `rayon_balayage` de 0,65 | `didier_corps_sur/filtre.py:81` | non vu | L ; fermé sur le robot (`angulaire_aveugle_autorise: false`), ouvert en sim |
| C1.4 | majeur | Le deadman s'arrête sans publier zéro | `twist_deadman_node.py:113` | 1.6 | atténué : `Wheels.check_stop` coupe à 400 ms |
| C1.5 | majeur | Réglages acceptés en réel : `portee_min_m` 0,80, `portee_max_m` 0,20, `age_max_reception_s` 30, `pause_s` 0, `w_max` 50 | `didier_corps_sur/reglages.py:142,145,184,204` | 1.8 (durée seule) | R |
| C1.6 | majeur | Avance publiée avant son zéro après un long pivot | `didier_corps_sur/moteur.py:185` | 1.7 | R |
| C1.7 | majeur | Deadman jamais expiré si `/clock` recule ; validation des pistes en temps réel sur une sim ralentie | `didier_drive/deadman.py:59`, `robot_app.launch.py:297` | non vu | R (deadman, sim seulement) ; — (validation) |
| C1.8 | majeur | Arrêt d'urgence déjà actif ou source morte ignorés | `contrat.py:61`, `twist_mux.yaml:50` | 1.5 | connu (T84) |
| C1.9 | majeur | **Un message roues mal typé (`[null, 0]`) tue le pont roues, sans relance** | `wheels_bridge_node.py:74` | non vu | R (TypeError) ; L (pas de relance) |
| C1.10 | majeur | **Un seul balayage daté du futur verrouille le corps sûr jusqu'au redémarrage** (ou jusqu'à cette date) | `moteur.py:158` | non vu | R |
| C1.11 | majeur | L'outil des masques peut écrire un YAML refusé au lancement, ou perdre un masque de 360° | `tools/mesurer_masques.py:131,179,181,263` | non vu | R (distance 0,0) ; L (le reste) |
| C1.12 | mineur | Composantes NaN non lues remises à zéro ; `couverture_poses.py` pose son verrou de sim au mauvais endroit | `corps_sur_node.py:140`, `tools/couverture_poses.py:39` | non vu | — ; L (verrou) |
| C1.13 | majeur | Pas d'authentification DDS sur `cmd_vel_remote` et `cmd_vel` | `twist_mux.yaml:18` | non vu | — (dépend du réseau du robot) |

## Comparaison avec Astra, lot 1 seulement

- **Trouvés par les deux** : NaN sur les roues, lidar tout NaN, deadman sans zéro final, avance avant son zéro,
  durée non bornée, arrêt d'urgence non retenu.
- **Carbon seul** : obstacle collé au lidar, balayage daté du futur, message mal typé, bornes de portée du lidar, pivot
  aveugle, recul d'horloge du deadman, outil des masques.
- **Astra seul** : incrément de balayage nul (1.3), consigne ancienne redatée (1.4), battement tardif (1.9),
  dépendance `rosidl` mal nommée (1.10).
- **Faux constats** parmi ceux contrôlés : aucun, ni chez l'un ni chez l'autre.
- **Coût du lot** : 0,31 M de crédits pour Carbon, 1,4 M pour Astra.
