# sono_core — README-contrat

Généré par `tools/nouvel_appareil.py sono` (gabarit : `packages/theatre_gabarit/README.md`),
écrit au lot L3b (28/11, spec [`docs/spec-L3-gabarit-sono.md`](../../docs/spec-L3-gabarit-sono.md)
décisions 12-17). Les 8 titres ci-dessous sont vérifiés par
`theatre_gabarit.essais.verifier_appareil`.

## Rôle

La sono du spectacle : elle joue UN audio à la fois sur la façade et pilote des relais en
impulsion bornée (`cut_voice` : couper la voix de Didier), sur ses propres ordres.

## Machine

Le Pi `s` (groupe Ansible `sono`, [`machines/sono/`](../../machines/sono/)) ; en sim, le 5e
service `sono` de [`machines/sim/docker-compose.yml`](../../machines/sim/docker-compose.yml).
Nœud `/didier/sono`, exécutable `sono_node`. Première machine du parc sans `dadou_utils_ros` :
packages `theatre_contrats`, `theatre_interfaces`, `theatre_gabarit`, `sono_core`.

## Topics

Relatifs, sous `/<ROBOT_NAME>/`, préfixés par `sono/`. La sono a ses PROPRES ordres : elle ne
s'abonne ni à `audio` ni à `relay` du robot (spec L3, question 1, défaut appliqué).

| Topic | Type | Sens | QoS | Constante de `theatre_contrats` |
|---|---|---|---|---|
| `sono/audio` | `StringTime` | entrée | `volatile(10)` | `topics.SONO_AUDIO` — chemin relatif du manifeste, ou `"stop"` (même forme que `audio` du robot) |
| `sono/relais` | `StringTime` | entrée | `volatile(10)` | `topics.SONO_RELAIS` — nom d'un relais de `sono.yaml`, ou `"stop"` |
| `sono/etat` | `StringTime` | sortie | latché | `topics.SONO_ETAT` — enveloppe commune (`theatre_contrats.appareils`) |
| `diagnostics` | `DiagnosticArray` | sortie, 1 Hz | fiable, 10 | — statut `sono` : OK / WARN (ordre refusé depuis < 10 s) / ERROR (organe `absent` ou `erreur`) |

État : organes `audio` (`valeur` = le chemin joué, `debut_ms`, `duree_ms` du manifeste, `null`
si inconnue) puis un organe `relais` par relais de `sono.yaml`, dans l'ordre du fichier.

## Comportement

Logique pure `sono_core/logique.py` (`Sono`), horloge en argument, tic à 20 Hz :

1. **Audio, une piste à la fois.** Un chemin accepté arrête la lecture en cours puis joue ; le
   même chemin rejoué repart du début. `"stop"` arrête. Fin de fichier → repos.
2. Chemin absolu ou contenant `..` → refus `chemin_invalide` ; absent du manifeste →
   `audio_inconnu` ; au manifeste mais absent du disque (pilote matériel) → `audio_absent` et
   organe `erreur` jusqu'au prochain ordre accepté (audio ou relais). Un refus ne coupe pas la
   lecture en cours.
3. **Relais = impulsion bornée.** Un nom connu met le relais actif pendant `tenue_ms` (100 à
   10 000), puis repos ; rejoué pendant la tenue, la fin recule d'une tenue. `"stop"` remet tous
   les relais au repos. Nom inconnu → `relais_inconnu`, rien ne bouge.
4. Démarrage, arrêt (SIGTERM) et exception : audio arrêté, tous les relais au repos, AVANT de
   publier ou de sortir (`theatre_gabarit.noeud`). Conteneur : `stop_signal: SIGINT` dans les deux
   compose — `ros2 launch` en PID 1 ignore SIGTERM (mesuré le 28/11 : `docker stop` = SIGKILL à
   10 s, sans repos ; avec SIGINT : repos et sortie 0 en 0,5 s). Un second signal pendant le repos est
   ignoré (gabarit, 29/11). Horloge de la logique : MONOTONE (celle du gabarit) — tenues et durées ne
   bougent pas si l'heure du PC recule (T5). L'heure murale n'entre que pour le `debut_ms` publié, comparé par la
   page scène à celle du navigateur : `maintenant murale − âge de la lecture`.
5. Payload qui n'est pas une chaîne → refus `ordre_illisible`.

`refus` = le dernier ordre refusé (`detail` = l'ordre, 512 caractères au plus), remis à `null`
par le premier ordre accepté. Réglages ou manifeste illisibles : sortie code 2. Hors L3 :
volume, fondu, son de fond, listes de lecture, piste « sono » des séquences, télécommande (L4).

Données : la sono lit le **manifeste déployé** (`audios-prives.json`, vérité dans `data/json/`)
— chemins valides et durées — et les fichiers des medias privés copiés par Ansible. Elle ne lit
pas `catalogue` (elle joue robot éteint). Fait du 29/11 : 219 des 238 entrées (des mp3) ont
`duree_s: null` : `duree_ms` vaut alors `null`.

## Pilotes

Un pilote composite (`pilotes/base.py`, `Pilotes`) : `audio` + `relais`, préparés par le nœud une
fois réglages et manifeste lus.

| | `sim` (domaine 43 seulement) | `materiel` (défaut du launch) |
|---|---|---|
| audio | muet ; « joue » pendant la durée du manifeste (horloge injectée) ; durée inconnue → jusqu'à `"stop"` ou un autre ordre | un sous-processus par lecture sur la sortie ALSA par défaut (`machines/sono/rpi/asound.conf`, alias par NOM de carte) : `mpg123 -q` (.mp3), `aplay -q` (.wav) ; fin = sortie du processus ; arrêt = SIGTERM puis SIGKILL à 300 ms ; pas de carte (`/proc/asound/cards`) → `absent` ; lecteur introuvable ou sortie en erreur → `erreur` |
| relais | dictionnaire en mémoire, adresse et canal ignorés | PCF8574 (`adafruit-circuitpython-pcf8574`, import à l'appel) à `pcf8574_adresse` (0x20), canal et polarité (`actif: haut`/`bas`) de `sono.yaml` ; carte absente → `absent`, nœud vivant ; écriture en échec → `erreur` |

Câblage (`machines/sono/sono.yaml`, lu aussi par la sim) : `cut_voice` sur la broche 0, tenue
500 ms, actif haut (repos = voix passante).

**Essai borné de `ros-jazzy-sound-play`** (décision 17, 28/11, conteneur jetable de
`didier-sim/robot:local`, ~6 min) : **non retenu**.

| # | Critère | Mesure |
|---|---|---|
| 1 | mp3 ET wav par chemin, sur une sortie ALSA nommée | **faux sur le banc** : `alsasink` (GStreamer, `device:=sono`) reste bloqué sur une sortie nommée `file`→`null` comme `plug`→`null` (15 s de délai dépassé, rien écrit), là où `aplay -D sono` écrit les 3 s attendues |
| 2 | arrêt < 300 ms | non mesuré (critère 1 bloquant) ; d'après le source, annulation vue à 100 Hz |
| 3 | fin connue du client (résultat d'action) | vrai d'après le source (`goal_handle.succeed()` à la fin) ; non mesuré |
| 4 | pas de serveur de son | vrai : ni PulseAudio ni PipeWire installés (seule `libpulse0`, déjà là) |
| 5 | image + < 150 Mo | vrai : +72,7 Mo (50 paquets, dont festival et les greffons GStreamer) |

## Simuler

```bash
cd machines/sim && docker compose up -d            # ou ./seance-chantiers.sh
```

Le service `sono` passe `pilote:=sim` (`machines/sim/sono/entree.sh`) et lit `machines/sono/sono.yaml`
et le manifeste du dépôt ; aucun audio monté, aucun son sur le PC. Page scène, tuile
« Appareils » : la sono « simulé », l'audio joué (« ♪ chemin — 1,2 / 2,2 s »), `cut_voice`
allumé pendant l'impulsion, le dernier refus. Épreuve de fumée : `validate-sono.sh` (SO1-SO12).

## Tester

```bash
cd packages/sono_core && ../../.venv/bin/python -m pytest -q -o addopts=
```

Gravé : `sono.yaml` chargé = dictionnaire ; bornes (`tenue_ms` 99 / 10 001, canal, adresse) ; les
5 règles, tenue 499 / 500 ms, prolongation, `..`, absolu, suite d'actions en littéral ; pilote
sim (fin à la durée) ; pilote matériel (commande exacte par faux exécutable, SIGTERM puis SIGKILL
à 300 ms, PCF8574 absent → `absent`, polarité) ; contrat du nœud (noms, types, QoS, aucun `if`,
launch au namespace absolu) ; `test_gabarit.py` (gestes du gabarit faits).

## Déployer

```bash
cd deploy && ansible-playbook -i hosts install-pios-lite.yml -e target_group=sono   # une fois
ansible-playbook -i hosts deploy-pios.yml -e target_group=sono
./ecart-pi.sh sono --graver && ./ecart-pi.sh sono                                    # vert = 0
```

Contrôle : `/didier/sono` dans `noeuds_attendus`, page scène du PC : la sono « matériel », son
sha égal à celui du dépôt. Lot L3c : l'adresse de `s` n'est pas encore dans `deploy/hosts`.
