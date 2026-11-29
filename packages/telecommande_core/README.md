# telecommande_core — README-contrat

Généré par `tools/nouvel_appareil.py telecommande` (gabarit : `packages/theatre_gabarit/README.md`),
écrit au lot L4a-1 (29/11, spec [`docs/spec-L4-telecommande.md`](../../docs/spec-L4-telecommande.md)).
Les 8 titres ci-dessous sont vérifiés par `theatre_gabarit.essais.verifier_appareil`.

## Rôle

La télécommande du spectacle, sans roues en L4a : le **fil** de répliques (choix, position, envoyer,
couper), les **ordres** au jeu, **STOP** et **GO**, et un **écran « Régie »** (480 × 320, dessiné
avec Pillow, la maquette `docs/etudes/ux-telecommande/maquette-regie.html`). Elle n'invente rien :
elle affiche ce que le robot dit (`corps/etat`, `rehearsal/state`, `scene/objets`, `catalogue`).

## Machine

Le Pi `c` (écran LCD 3,5" tactile) à terme ; en L4a, seulement en tests et, au lot L4a-2, en sim
(service `telecommande` du compose, pilotes `sim`, le PNG courant de l'écran). Nœud
`/didier/telecommande`, exécutable `telecommande_node`. Packages : `theatre_contrats`,
`theatre_interfaces`, `theatre_gabarit`, `telecommande_core`. `machines/telecommande/machine.yml`
reste celui de l'ANCIENNE télécommande (le Pi `c` la garde jusqu'au premier roulage au sol de la neuve) ;
la machine neuve (`docker/`, `scripts/`, `telecommande.yaml`) est écrite depuis L4a-2 pour la sim, déclarée au déploiement par le lot L4d.

## Topics

Relatifs, sous `/<ROBOT_NAME>/`. L'appareil n'a AUCUN ordre (registre : `ordres: {}`) : il écrit chez
le robot. Le nœud crée lui-même ses éditeurs et abonnements (`ros.py`) ; le gabarit ne sait
que l'état et le diagnostic.

| Topic | Type | Sens | QoS | Constante de `theatre_contrats` |
|---|---|---|---|---|
| `telecommande/etat` | `StringTime` | sortie | latché | `topics.TELECOMMANDE_ETAT` — enveloppe commune : deux témoins, `liaison` et `manche` |
| `telecommande/sim/toucher` | `StringTime` | entrée (sim) | `volatile(10)` | `topics.TELECOMMANDE_SIM_TOUCHER` — `{"x", "y"}` en pixels ; refusé hors domaine 43 |
| `diagnostics` | `DiagnosticArray` | sortie, 1 Hz | fiable, 10 | — statut `telecommande` |
| `audio`, `animation` | `StringTime` | sortie | `volatile(10)` | `topics.AUDIO`, `ANIMATION` — « Envoyer » (avec `time` = la durée en ms) et « Coupe » |
| `designate` | `StringTime` | sortie | `volatile(10)` | `topics.DESIGNATE` — le topic EXISTANT de la vision (`person_tracker_node`) : `"on"` (C'EST MOI) ou `"off"` (REGARD LIBRE), touches du gant |
| `jeu/console` | `StringTime` | sortie | `volatile(10)` | `topics.JEU_CONSOLE` — les ordres, STOP, GO et `presence` (2 Hz), mêmes payloads que la page scène |
| `rehearsal/cmd` | `StringTime` | sortie | `volatile(10)` | `topics.REHEARSAL_CMD` — `"start"` (GO d'une séance en attente) |
| `superviseur/battement` | `Empty` | sortie, 5 Hz | best effort, 1 | `topics.SUPERVISEUR_BATTEMENT` |
| `corps/etat`, `rehearsal/state`, `scene/objets`, `catalogue`, `jeu/intention` | `StringTime` | entrées | latché | `CORPS_ETAT`, `REHEARSAL_STATE`, `SCENE_OBJETS`, `CATALOGUE` (clé `playlists`), `JEU_INTENTION` |

Écrits aux lots suivants, déjà au contrat : `cmd_vel_remote` (L4b), `ticket` (L4c).

## Comportement

Logique pure `telecommande_core/logique.py` (`Telecommande`), horloge en argument, tic à 20 Hz ;
UNE porte d'entrée `action(nom, origine, arg, t_ms)` (`ecran` ou `gant`), un toucher étant traduit par
la table des zones de l'écran affiché (`ecran.py`, qui dessine sans aucune règle).

1. **Liaison.** `ok` : `corps/etat` reçu depuis moins de 3 s ; `perdue` : il l'a été, il ne l'est plus
   (voile rouge, rien ne part, sauf STOP) ; `absente` : jamais reçu — le vrai robot aujourd'hui, sans
   `didier_jeu` : « pas de jeu sur ce robot » (précisé le 29/11 : ce n'est PAS « liaison perdue » ; le
   fil reste disponible, les ordres et GO sont refusés, Ordres est grisé).
2. **Séance lancée** = `rehearsal/state` à `en_cours`. **Verrou** = la cause de `corps/etat` (STOP
   console, mot d'arrêt, route off), affichée « console · HH:MM ».
3. **Envoyer** : `audio` et `animation` de la réplique, avec `duration` en champ `time` ; la position
   avance ; fin de fil refusée. **Coupe** : `audio` `"stop"` et `animation` `false`.
4. **Ordres** : `{"cmd": …, "presence": true}` (+ `cible` : l'`id` d'un objet de `scene/objets` pour « Va
   là », la cible de `jeu/intention` pour « Ignore »). Refusés, dans cet ordre : liaison perdue, pas de
   jeu, séance pas lancée, STOP actif.
5. **STOP** (écran ou gant) : `animation` `false`, puis `jeu/console` `{"cmd": "stop"}` — celui de la page
   scène ; toujours possible. **GO** : `rehearsal/cmd` `"start"` si la séance est `attente`, puis
   `jeu/console` `{"cmd": "go", "presence": true}`.
6. **Battement** : `superviseur/battement` 5 Hz et `jeu/console` `{"presence": true}` 2 Hz, émis APRÈS le
   rendu dans le même fil : un écran qui bloque ou lève = plus de battement.
7. **Gant** (L4a-2, décidé le 29/11) : **C'EST MOI** publie `designate` `"on"` (le suivi se verrouille sur la
   personne centrée), **REGARD LIBRE** `designate` `"off"` ; refusés sans liaison (« rien ne part »), mais
   pas sans jeu (le suivi n'en dépend pas) ; le bandeau les dit.
8. **Réplique en cours** : l'écran Jeu la montre sur **2 lignes** (retour à la ligne au mot) ; au-delà, « … »
   en fin de 2e ligne (un mot plus large qu'une ligne est coupé de même).
9. **Refus** : dits à l'écran (bandeau 2,5 s) et dans l'enveloppe (`refus`, remis à `null` par la
   première action acceptée).
10. **Pas encore** : le manche et les roues (« armer » refusé : L4b), le BUG (L4c), la luminosité du
   visage (réglée à l'écran, non publiée : aucun contrat), l'impro (STOP IMPRO sans effet), « Éteindre »
   (L4d).

Réglages (`config/telecommande.yaml`, bornes dures, refus = sortie code 2) : `ecran.png` (le PNG courant,
écrit par le pilote sim), `rendu_ms` (100 à 1000, défaut 200).

## Pilotes

Quatre familles (`pilotes/base.py`) : `ecran`, `toucher`, `gant`, `manche`. **`sim`** (domaine 43
seulement) : l'écran écrit le PNG courant (atomique) ; le toucher vient du topic `telecommande/sim/toucher` ;
le gant est muet ; le manche n'a que sa santé (rien à lire en L4a). **`materiel`** : les quatre
familles `absent` (le nœud reste vivant, diagnostics en ERROR) — framebuffer, evdev et séries sont le
lot L4d. Polices : Ubuntu Sans et Ubuntu Sans Mono, EMBARQUÉES (`telecommande_core/polices/`, Ubuntu
Font Licence) ; Pillow est épinglé (`Pillow==13.0.0`) parce que les images de référence sont comparées
au pixel près.

## Simuler

Depuis L4a-2 (29/11) : le service `telecommande` du compose de sim (`machines/sim/`, il REMPLACE l'ancien
`controller_node`) ; le PNG courant de l'écran est `$DIDIER_SIM_JOURNAUX/log-telecommande/ecran.png`
(défaut `~/tmp/didier/sim/`), à rouvrir dans un navigateur ; on touche par le topic de sim, par exemple GO
au pied de l'écran :
`ros2 topic pub --once /didier/telecommande/sim/toucher theatre_interfaces/msg/StringTime '{msg: "{\"x\": 418, \"y\": 290}"}'`
(les zones : `ecran.zones`, gravées par `test/test_ecran.py`). L'épreuve de fumée `telecommande`
(`machines/sim/validate-telecommande.sh`, TC1-TC10) fait de même. Sans ROS : `python3 test/vues.py`
regénère les neuf images de référence (à relire à l'œil).

## Tester

```bash
cd packages/telecommande_core && ../../.venv/bin/python -m pytest -q -o addopts=
```

Gravé : chaque règle de `logique.py` (valeurs en dur, horloge injectée), les formes exactes des
messages comparées à celles de la page scène et du corps sûr, les neuf écrans au pixel près et la table
des zones touchables (testée contre ces images), `ros.py` avec un faux rclpy, les pilotes, les réglages,
et la liste EXACTE des gestes du gabarit qui restent (L4d).

## Déployer

Pas encore : le déploiement est le lot L4d (`machines/telecommande/` devient l'entrée du gabarit, Pi `c`,
écran, boîtier). L'ancienne télécommande (`legacy/dadou_control_ros/`) reste installée jusqu'au premier
roulage au sol de la neuve.
