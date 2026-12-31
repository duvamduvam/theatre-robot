# didier_rehearsal — salle de répétition simulée (SIM-ONLY)

Package **autonome** (aucun import `robot.*` ni `dadou_utils_ros`) qui n'existe
que dans le conteneur de simulation. Il n'est **jamais** lancé par
`didier_bringup` : un test (`robot/tests/unit/test_rehearsal_contract.py`)
refuse toute référence à ce package dans le code embarqué.

Étude : [`docs/etude-repetition-simulee.md`](../../docs/etude-repetition-simulee.md)
(§11 architecture et tests, §12 variante retenue).

## Lot R1 — Didier chemine seul

| Fichier | Rôle |
|---|---|
| `didier_rehearsal/contracts.py` | topics, plafonds durs (= ceux du suivi), hystérésis POI |
| `didier_rehearsal/route.py` | logique PURE : validation d'itinéraire, suiveur de waypoints, veilleur de POI |
| `didier_rehearsal/route_driver_node.py` | node fin : `/odom` → Twist sur `cmd_vel_follow` (mux prio 20), événements `rehearsal/poi_event` |
| `config/rue.yaml` | le trajet vers le Hangar à Bananes + les points d'intérêt |
| `launch/rehearsal.launch.py` | lance `route_driver` (OFF par défaut), le relais et le régisseur ; jamais seul : inclus par `didier_jeu/launch/jeu.launch.py` (L5-3) |

## Lot R2 — le régisseur de pannes (canal technique)

| Fichier | Rôle |
|---|---|
| `didier_rehearsal/scenario.py` | logique PURE : validation d'un scénario YAML (refus explicite), expansion des `t: random` avec la graine → timeline déterministe |
| `didier_rehearsal/director.py` | ordonnanceur PUR : start/stop/skip/end, exclusion par cible, re-bornage des durées, abort ; vitesse vue du régisseur, voix (`VoiceMove`), manœuvre ordonnée (`GotoPolicy`) |
| `didier_rehearsal/decisions_gestes.py` | **L5-7b** (D11) : sorti de `director.py` tel quel — arbitrage PUR des gestes (aller voir, tourner, avancer, tour, se tourner vers), vocabulaire des objets, réponse au geste ; ré-exporté par `director.py` |
| `didier_rehearsal/relance_route.py` | **L5-7b** (D11) : sorti de `director.py` tel quel — relance PURE de la route après un kill (`ReenablePolicy`) ; ré-exportée par `director.py` |
| `didier_rehearsal/fault_relay.py` | relais PUR : pass / drop / delay / freeze / zero, échéance, **chien de garde** (sans battement du régisseur > 1 s → passant) |
| `didier_rehearsal/process_faults.py` | pause (SIGSTOP/SIGCONT) et kill (SIGTERM) de la **liste blanche** (`contracts.PAUSABLE/KILLABLE`) — jamais la chaîne de sécurité |
| `didier_rehearsal/director_node.py` | node fin : exécute la timeline, bat à 5 Hz, journalise (JSONL, `theatre_contrats.journal`) dans `/home/ros2_ws/log/rehearsal/` |
| `didier_rehearsal/fault_relay_node.py` | node fin générique : un point de relais de `contracts.RELAYS` |
| `config/scenarios/demo.yaml` | chaque type de panne une fois, instants fixes — le scénario de V-R2 |

Types de pannes : `relay` (sur `cmd_vel_follow` : freeze = continue sur sa
dernière consigne, zero = arrêt net, drop = à-coups, delay = réagit en retard),
`pause` (visage figé, servos muets, route coupée → deadman), `kill` de
`route_driver` (respawn par le launch après 5 s, puis `route on` = le
reboot-prétexte), `speed` (batterie faible), `instruction` (canal joué,
publié sur `chat_instruction` depuis le lot R3 — ex-`rehearsal/instruction`).

Régisseur en retard (31/12) : la fin de séance passe avant tout démarrage, une panne dont la fenêtre est
passée est sautée (`fault_skip`), une panne entamée ne dure que ce qu'il en reste ; une ponctuelle
(durée 0) part encore. Gardien d'une pause impossible à créer : les processus arrêtés reprennent aussitôt.

Commandes : `rehearsal/cmd` = `start` | `stop` | `abort`. Le journal de la
séance est la **source de vérité du débrief** (ce qui a été tiré, quand) — à
lire **après**, jamais pendant (étude §4.3).

**Vérification V-R2** : `docker exec didier-sim-monde bash /home/ros2_ws/validate-rehearsal-faults.sh`
(start, chien de garde en gelant le régisseur pendant un `zero`, STOP de David puis
reboot → respawn → **aucun** `route on` et Didier immobile, GO de David → `route on` et
Didier repart, couverture du scénario au journal).

## Lot R3 — « chantiers » : 20 bugs (étude §13)

**L5-3b (05/12, T55, décidé le 05/12)** : les 30 lubies écrites au scénario sont supprimées
avec leur code — type `lubie`, déclencheur POI (`t: poi`, tirage `p`, `undrawn`), paramètre
`jeu` qui les sautait, fermeture au fader ou à la voix, saut de la lubie de l'objet visé. Le
sélecteur de jeu (`didier_jeu`) est le seul à produire des écarts ; un écart précis imposé à un
endroit précis lui serait donné, pas au régisseur. Un scénario qui en porte encore est refusé.

| Nouveauté | Contrat |
|---|---|
| type `chat` | `{op: delay\|garble\|deaf\|mute\|phantom, params}`, cible `chat`, max 60 s (`phantom` ponctuel) : JSON `{"op", "params", "until_ms"}` sur `rehearsal/chat_fault`, `{"op": "pass"}` à la fin (sauf `phantom` : ponctuel, cible propre `chat:phantom`, rien à lever). Durée 0 refusée hors phantom (0 = plafond 60 s côté chat_node). Pas de chien de garde : chat_node borne aussi à 60 s |
| `instruction` | bornée (max 120 s) : `""` publié à la fin si durée > 0 ; à 0, ponctuelle comme en R2 |
| `route_file` (régisseur) | le MÊME itinéraire que `route_driver` : ses POI font le vocabulaire d'« aller voir » et les tours |

Les messages EXACTS (instruction, chat) sortent de `director.messages()`,
pur et gravé par test — mêmes chaînes que les tests du dépôt vision.

**Vitesse rendue, reset** (revue adversariale du 14/10, tests `test_director_node.py`) :
- Le régisseur reconnaît l'écho de ses propres publications `route_speed` ; une consigne EXTERNE (fader, page) qui s'écarte de plus de 0,05 de la vitesse retenue lève un arrêt vocal (ré-émissions du boîtier et jitter ≤ 0,05 : rien).
- Fin d'un `speed` : la vitesse rendue est la dernière consigne externe, sinon `speed:=` du launch, sinon `restore` du scénario (dernier recours).
- `stop`/`abort` avant `start` ne fait rien ; `start` après la fin **rejoue** la séance (même timeline, `scenario_reset` au journal).
- POI franchis : journalisés `poi_enter` / `poi_exit` en séance (V-R3 les compte), `poi_enter_ignored` (`before_start`/`ended`) hors séance ; ils ne déclenchent plus rien (L5-3b).

`config/chantiers.yaml` : 30 POI dans l'ordre réel de la marche (Nefs → Titan
grise), chacun avec `lubie` et `fermeture` : textes de David gardés tels quels, **plus lus en
machine** depuis L5-3b (matériau possible du sélecteur). ⚠️ Positions **provisoires**
(polyligne droite) : le lot monde (`chantiers.sdf`) les recale.
`config/nantes.yaml` : les mêmes objets sur le parcours réel, GÉNÉRÉ ([monde `nantes`](../didier_sim/outils/monde_nantes/README.md)).
`config/scenarios/chantiers.yaml` : les 20 bugs du §13.5 en `t: random`.

```bash
ros2 launch didier_jeu jeu.launch.py route:=chantiers scenario:=chantiers
```


## Lot A1 — le sélecteur de jeu décide (02/11)

```bash
ros2 launch didier_jeu jeu.launch.py route:=chantiers scenario:=jeu-a1
```

Le régisseur écoute **toujours** **`jeu/chat_move`** (publié par le sélecteur
`packages/didier_jeu`) : un seul décideur du corps (lot S1 : la bouche transmet les
ordres de David, son `stop` est toujours relayé). De `rehearsal/chat_move`, il ne lit en
direct que le **`stop` de David** (T190, 27/12, `director.stop_direct`), pour que la route
s'arrête même si `jeu_node` est mort ; tout le reste y est ignoré, stop de Didier compris. Même chose pour le STOP des
pages et de la télécommande, lu sur `jeu/console` (T279, 30/12). **Régisseur mort ou figé** (T274) : le pilote de route
n'entend plus son battement (`rehearsal/heartbeat`) et coupe ce qui roule en 1 s ; cause `muet`, qui vaut un « stop » de David.
Reçu deux fois (direct puis relayé), c'est le même arrêt redit (deux lignes `voice_move`) ; lu
en retard, arrivé plus de 1 s avant un `go` de David déjà traité, il est `ignored`
(`go_plus_recent`), sauf si ce `go` avait été **dit** avant lui ou moins de 1 s après (T207 : `dit_a`, posé par le
sélecteur). À l'inverse, un `go` ou un geste de David dit avant son dernier `stop` lu en direct, ou en même temps,
est ignoré (`stop_plus_recent`, geste : `arret_de_david`) ; sans `dit_a`, il passe. Les heures sont celles du robot (arrivée), et ce jugement s'arrête quand ce même `stop` revient relayé. Un bug en scène n'est coupé qu'à la relance de `jeu_node`. Depuis
L5-3 (05/12), plus de mode sans sélecteur (l'argument `jeu` est supprimé) et le
régisseur ne lance plus `jeu_node` : c'est `didier_jeu/launch/jeu.launch.py` qui inclut
`rehearsal.launch.py` et démarre `jeu_node` (respawn) — jamais de régisseur sans relais
du `stop` (si le répertoire est illisible, le sélecteur ne fait que relayer stop/go), et
plus de cycle `didier_jeu` ↔ `didier_rehearsal`. Ce sont les DÉFAUTS du nœud, sans remap
ni paramètre dans le launch : abonné à `jeu/chat_move` ; depuis L5-3b, plus de lubie au
scénario ni de paramètre `jeu`, le sélecteur est seul à en produire. `scenario:=jeu-a1` :
scénario VIDE (0 bug), qu'il faut quand même **starter** (hors séance, le
sélecteur ne prend aucune initiative et le régisseur refuse ses gestes, lot S1 R2). `rehearsal/objects` porte depuis A1 `x`, `y`
de chaque objet (le sélecteur oriente le regard d'une lubie).

## Lot I1 — mouvement à la voix (étude §13.11, 22/10)

Didier peut demander à repartir ou à s'arrêter : depuis le lot S4-a (08/12), par les outils
`repartir` / `s_arreter` de la bouche (`didier_vision.ai.outils` ; avant : la clé `"marche"`
de son JSON de fin), publiés par `chat_node` (dépôt vision, seulement si
`CHAT_MOUVEMENT` est posé — banc de répétition) sur **`rehearsal/chat_move`**.
Contrat depuis le lot S1 (25/11, `docs/spec-S1-ordres-propositions.md`) :
`{"cmd": "go"|"stop"|"pause", "origine": "david"|"didier"}` — `david` pour un mot
d'arrêt et ce que David demande, `didier` pour le `s_arreter` décidé par le
LLM (et les reprises et lubies du sélecteur) ; les anciennes formes
(`json.dumps("go"|"stop")`, objet sans `origine`) sont lues `david`
(`theatre_contrats.chat_move.lire_chat_move`). Le régisseur décide (`director.VoiceMove`, pur) et
agit par `route` / `route_speed`. Tout ordre est journalisé
`voice_move` avec son `origine` (`effect` : `resume` | `relaunch` |
`hold` | `ignored` + `reason`).

- **Origine (lot S1, règle R1 du 25/11)** : un `stop` n'est **jamais** ignoré, séance
  ou non, quelle que soit son origine (seule exception : le stop direct périmé, T190). L'arrêt vocal retient l'origine de qui l'a posé
  (David l'emporte) : un `go` `didier` ne lève qu'un arrêt `didier` (sinon
  `arret_de_david`), un `go` `david` lève tout. Hors séance, seuls les **gestes**
  `didier` sont refusés (réponse `hors_seance` ; sous un arrêt de David, `arret_de_david`).
  Origine inconnue : `stop` lu `david`, `go` ignoré (`origine_inconnue`). Supprimé :
  toute condition de séance sur la marche.

- **go** : lève l'arrêt vocal (vitesse d'avant, plafonnée), sinon
  relance une route OFF **par reboot** — `route_state` latché `off` ET
  `route_state_cause` latchée `boot` (salve de 3 `on`, confirmée par
  `route_state`). **Jamais** après une extinction par commande (cause `cmd`,
  ou `off`/`false`/`0` vu sur `route`) : `route_off_par_david` ; cause jamais
  reçue : `cause_inconnue`. Anti-rebond 2 s.
- **stop** : `route_speed 0` **toujours** republié (même
  hors séance), arrêt vocal **toujours** posé sans jamais écraser une vitesse déjà
  retenue ; pas d'anti-rebond.
- **Règle générale** (défaut trouvé en sim le 22/10) : tant qu'un arrêt vocal
  est posé, le régisseur ne publie **jamais** de vitesse non nulle, sauf par
  « go » ou levée au fader — une panne
  `speed` ne publie rien (`"suppressed_by": "voice_hold"` au journal).
- **Verrou chez le pilote** (31/12) : l'arrêt vocal part aussi, latché, sur `route_arret` (JSON `true` |
  `false`). Tant qu'il est posé, `route_driver` garde la vitesse 0, même si le boîtier redit sa position sur
  `route_speed` ; un geste du fader ou un « go » le fait lever par le régisseur.
- Vitesse en vigueur : celle d'une panne `speed` active, jamais au-dessus du fader ; sinon le fader.
  Le fader lève l'arrêt vocal sans rien publier. Abort / fin de séance le
  **gardent** (lot S1, M2 : avant, ils le levaient en silence et le `go` de David
  qui suivait ne rendait plus rien) et annulent une salve de relance.
- **Relance sous arrêt** (relecture adverse du 28/11 : STOP de David, reboot, Didier
  repartait à la vitesse du launch de route_driver, sans GO) : la vitesse tenue
  (`director.vitesse_tenue`) vaut 0 sous tout arrêt vocal, quelle que soit son origine ;
  sous une panne `speed`, le min de sa valeur et du fader. Tant
  qu'elle est nulle, ni la relance après kill ni la salve vocale n'envoient `on` ; la
  relance reste armée sans expirer (`route_reenable_held`) et part à la levée de l'arrêt.
  Une manœuvre acceptée, la fin de séance ou un `on` venu d'ailleurs l'annulent
  (`route_reenable_cancelled`). À la renaissance de route_driver (cause `boot`) et à
  chaque état reçu jusqu'au premier `on` ou `goto`, la vitesse tenue est republiée si
  elle diffère de celle du launch (`route_speed_retablie`).
- **Corps indisponible** (suite du 28/11) : entre le kill de route_driver par une panne et
  sa renaissance (cause `boot`), tout geste (aller voir, tourner, avancer, tour, se tourner
  vers) est refusé `corps_indisponible`, journalisé et répondu au chat ; la relance après
  kill et l'arrêt vocal restent tels quels (accepté, l'ordre partait dans le vide et
  annulait la relance).

`route_driver` publie aussi `route_speed_state` (latché : sa vitesse, la position du curseur, l'arrêt tenu), qu'un régisseur
relancé seul lit une fois à sa naissance pour retrouver le curseur et l'arrêt de David (T280).

`route_driver` publie `route_state_cause` (latché, JSON `"boot"` | `"cmd"` | `"muet"`) :
`boot` au démarrage, `cmd` à chaque extinction par commande, tout format, `muet` quand il coupe faute de régisseur (T274).
`route_driver` naît toujours éteint, relancé après un crash compris (l'argument `enabled` du launch est
supprimé : il était rejoué à chaque renaissance). Lue par le régisseur, la cause `cmd` annule comme un
`off` les relances en attente, et aucun `on` ne part ensuite tant que la route n'a pas été rallumée.

Tests : `test_director.py` (logique pure) et `test_director_node.py` (node), section I1.

## Lot M1 — « aller voir » (spec `docs/spec-aller-voir.md`, 31/10)

« Va voir les anneaux » : Didier roule jusqu'à ~1,5 m de l'objet — plus loin d'un gros objet,
voir **Ordre** (demi-tour s'il l'a dépassé), pivote face à lui, s'arrête. SIM-ONLY (vérité terrain).

- **Vocabulaire** : au démarrage, le régisseur publie LATCHÉ
  `rehearsal/objects` = `[{"name", "desc"}]` (ordre de l'itinéraire). Champs
  YAML par POI : `desc` (≤ 6 mots, ce qu'on voit ; absent = le nom) et `alias`
  (mots de David). Un nom/alias normalisé (minuscules, sans accents ni
  article de tête) ne désigne qu'UN POI : refus au chargement sinon.
- **Tableau des objets (lot O1, 18/11)** : `rehearsal/objects` porte aussi `alias` et, pour
  un POI qui a un tour, `cx`, `cy` (centre de collision) et `emprise` (orbite − 1 m, majorant de
  l'emprise au sol ; revue O1 du 19/11, à la place du rayon d'orbite) ; son lecteur est
  `didier_perception/objets_node`, qui publie `scene/objets`. La régie s'y abonne : un geste
  vers un objet le désigne par son **`id`** (`carte/<poi>`), résolu une fois par la bouche ou
  le sélecteur ; elle vise la position du TABLEAU (le centre de l'objet) et ne résout plus
  aucun nom. Sans `id` connu, ou tableau muet depuis 3 s (`theatre_contrats.objets.PEREMPTION_S`,
  la péremption commune aux lecteurs) : `unknown` ; objet sans position en repère monde : `no_position`.
  Ses refus propres restent (route coupée par David, pose, 40 m).
- **Emprise des objets (lot S4-f, 14/12, T118)** : chaque POI de `config/chantiers.yaml` porte
  `emprise: {cx, cy, demi_x, demi_y, cap}`, le rectangle orienté qui contient les collisions de son
  modèle SDF que la caisse peut toucher (tranche 0,02-1,0 m, + 2 cm ; il les CONTIENT, au plus 0,2 m
  d'excès, `test_chantiers_world.py`) — sauf la Loire,
  sans emprise (bord de quai = vide invisible au lidar, décision de David attendue). L'ancre et `radius`
  ne servent plus qu'au déclenchement. `rehearsal/objects` le porte (`emprise_rect`) : le tableau
  donne toutes les distances au **bord** (`theatre_contrats.emprise.bord`, la fonction unique), au cm,
  `emprise_m` 0, et la direction vers le point de ce bord le plus proche (« se tourner vers » aussi). Séance du 14/12 : à 3,43 m de l'ancre des Nefs, Didier était à 6,6 m de la façade,
  « aller voir » s'arrêtait après 0,24 m et il disait « tout contre le hangar ».
- **Demande** : `rehearsal/chat_move` porte aussi `{"cmd": "aller_voir",
  "objet": …, "id": …}`. Arbitrage journalisé `aller_voir` (avec l'`id`) : `accepted` | `unknown` |
  `no_position` | `route_off_by_david` | `no_pose` (pose vérité terrain > 600 ms) |
  `too_far` (> 40 m). Demande marquée `deja_la` (S4-f, relecture adverse C2 : « déjà là » est décidé par
  le SÉLECTEUR seul, bord à 2,0 m au plus) : acceptée, exécutée en ARRIVÉE à 0 m
  (`decisions_gestes.ordre_deja_la` : route_goto à la distance actuelle, pivot face au bord si « pivot »,
  droit devant sinon). Accepté en séance comme hors séance ; l'arrêt vocal
  est levé à la vitesse du « go » (jamais au-dessus du fader ni d'une
  batterie), une fois l'ordre parti ; s'il ne part pas, l'arrêt reste.
- **Ordre** : `route_goto` (`{"name","x","y","standoff"}` ou `"cancel"`). **Standoff**
  (`director.standoff_pour`) = `max(1,5 ; emprise + 0,5 + 0,5 ; emprise + garde + 0,5)` du CENTRE
  de l'objet — pour un objet à emprise rectangle (S4-f), du point de son **bord** le plus proche,
  emprise 0 : `max(1,5 ; garde + 0,5)` = 1,5 m en sim (`decide_goto` rend l'objet ramené à ce point) ;
  **couloir** (S4-f B1) : le point d'arrêt reste à `COULOIR_M` = 5,0 m du tracé, sinon Didier s'arrête au
  dernier point du couloir et la réponse porte `bord_du_chemin` (`arret_aller_voir`) ;
  emprise (`emprise_m` du tableau), rayon balayé de Didier (`GOTO_DIDIER_RAYON_M`,
  roulette arrière, revue O1), **garde du corps sûr** (A0-4, 22/11 : `caisse.x_avant` +
  `zones.marge_arret_m`, lus au démarrage dans le fichier du corps sûr de la machine,
  paramètre `corps_sur_config` du régisseur, 0,30 + 0,60 = 0,90 en sim), marge (`GOTO_MARGE_M` :
  tolérance d'arrivée 0,3 + 0,2 de jeu). Taille inconnue : emprise présumée
  `GOTO_EMPRISE_INCONNUE_M` = 1,5 m, soit 2,9 m ; borné à 40 m. Objets de `chantiers` : 1,5 m de leur
  bord (avant S4-f : banc 2,5 m, table basse 2,1 m du centre).
  Garé plus près (1,7 m, CONV D5 du 21/11), Didier était dans sa propre bande ARRET et ne
  repartait plus. Configuration absente ou refusée : le régisseur ne démarre pas.
  `route_driver` reste la SEULE sortie Twist (`cmd_vel_follow`, prio 20) :
  il suspend le suivi et joue `didier_rehearsal/goto.py` (ALIGN -> DRIVE ->
  FACE -> ARRIVED, pivots ≤ 0,6 rad/s, v ≤ fader × la croisière du suivi
  (0,4 m/s), abandon au délai max(60 s, distance au point d'arrêt / 0,1 m/s)
  depuis l'ordre (T157, 22/12 : 100 s pour une étape de 10 m), à 1,5 × la
  distance initiale ou au CALAGE
  (consigne > 0,1 m/s sans 5 cm de déplacement en 2 s), zéro si odométrie
  périmée, pose non finie ou fader à 0). Standoff accepté : 0,8 à 40 m. Le
  même objet redemandé pendant la manœuvre : rien (le délai ne repart pas).
  `route_state` : `on` / `off` / `goto` / `arrived`.
- **Fader à 0** (manœuvre ET suivi d'itinéraire) : zéro franc, aucun pivot,
  publié à chaque tick (le créneau 20 du mux reste tenu).
- **Arrêt** : « stop » vocal et abort publient `cancel` ; `cancel`,
  `route off`, `route on` -> zéro franc immédiat. Ceinture : route_driver
  refuse aussi un ordre tant que la route est OFF par David.
- **Reprise** (arrivé : permise même si une Route ON lue en retard nous a retiré la manœuvre, T262 ; jamais contre un `off` de David, même connu par sa seule cause) : « go », Route ON ou geste du fader devant l'objet -> la route
  rejoint D'ABORD le point du chemin le plus proche (projection sur le segment courant,
  `RouteFollower.rejoin_point`, décision du 22/11), puis repart vers le waypoint le plus proche
  DEVANT (le long du chemin).
- Journal : `goto_arrived`, `goto_cancelled` (`by`), `goto_abort` (d'après
  l'état latché), `goto_result` (détail publié par route_driver sur
  `route_goto_result` : `timeout`, `max_travel`, `stalled`, `cancelled`…),
  `goto_rejoin`.
- **Réponse au geste** (15/11) : CHAQUE geste arbitré (aller_voir, tourner,
  avancer, tour_de ; jamais go/stop) publie sur `rehearsal/chat_move_reply`
  `{"demande": <le dict reçu>, "effect": <celui du journal>, "reason":
  <sous-raison d'invalid | null>, "name": <nom de l'ordre si accepté, celui
  que route_goto_result renverra | null>, "source": "director"}` (VOLATILE),
  publiée AVANT l'ordre sur route_goto. Le chat
  en fait une fin de geste ÉCHOUÉE dite en personnage (sinon Didier affirmait
  un tour refusé) ; le sélecteur de jeu y clôt son engagement.

Tests : `test_goto.py`, `test_route_objects.py`, `test_director_goto.py`
(purs), `test_route_driver_goto.py`, `test_director_node_goto.py` (nodes,
rclpy simulé). Passe de mutation listée en tête de chaque fichier.

## Halte avant un bug joué (B5b, étude bugs §11.3, 26/12)

`{"cmd": "halte", "origine": "didier"}` sur `jeu/chat_move`, du sélecteur seul. Le régisseur l'accepte si la
route est « on », sans arrêt tenu (arrêt posé, curseur à 0, panne `speed` à 0), sans `off` de David ni manœuvre déjà ordonnée (`decisions_gestes.refus_halte`),
en séance ou non ; sinon il répond `halte_refusee` + raison (`corps_indisponible` si route_driver est mort).
Acceptée, elle suit le chemin de tout geste : `route_goto` `{"halt": true}` -> route_driver coupe le suivi, envoie
UN zéro, dit `goto` puis `arrived` au tick suivant, **sans attendre de pose**, et se tait : les roues d'une séquence
passent alors le mux, ce qu'un « stop » interdit (zéro continu, « held », inchangé). Le « go » d'après rejoint la
route comme après toute manœuvre ; un geste du curseur aussi (le sélecteur coupe alors le bug).
Journal : `halte`, puis `goto_arrived` / `goto_result` au nom « halte ». Tests : `test_halte.py`.

**Curseur** : tout geste de David sur `route_speed` (plus de 0,05 depuis son dernier geste, une mise à 0, ou une sortie de 0 d'un cran, 0,05) est dit au
sélecteur sur `rehearsal/chat_move_reply`, `{"cmd": "curseur", "origine": "david"}` et `valeur` ; il coupe alors un bug, et à 0 n'en laisse jouer aucun.
`rehearsal/state` (latché) porte aussi ce fait, `curseur_a_zero` (vitesse du launch comprise, jamais une panne) : un sélecteur relancé l'y retrouve (T194).
Limite : régisseur relancé pendant que le curseur est à 0, il repart de la vitesse du launch ; remonté tout près d'elle, ou pendant qu'il est mort,
le curseur n'est pas dit, et le sélecteur le croit encore à 0 (ni bug ni reprise, sens sûr) jusqu'au geste suivant de plus de 0,05.
`arret_david` y dit que l'arrêt vocal est celui de David (ou d'un auteur inconnu), pas de Didier : aucun bug joué tant qu'il est vrai (T207).

**Route OFF croisée** : un `off` de David vu dans la demi-seconde qui suit un « route on » du régisseur a pu être lu
avant lui par route_driver. Le régisseur redit `off`, une fois (journal `route_off_redit`) ; l'off redit compte comme
celui de David. Tests : `test_off_croise.py`.

## Lot M2 — gestes chiffrés (spec `docs/spec-aller-voir.md` §7, 31/10)

Décision de David : des gestes GÉNÉRAUX CHIFFRÉS (composables plus tard par
un planificateur), angle **+ = gauche** (ROS). Même canal que M1.

- **Intentions** (`rehearsal/chat_move`) : `{"cmd": "tourner", "angle_deg": a}`
  (0 < |a| ≤ 180, compat `"sens"` gauche/droite/demi_tour = +90/−90/+180) ;
  `{"cmd": "avancer", "metres": m}` (0,1 ≤ m ≤ 5, négatif refusé : pas de recul).
  Journal `tourner` / `avancer` (`accepted`, `invalid` + `reason`
  illisible|hors_bornes|recul|bord_du_chemin, `route_off_by_david`, `no_pose`).
  « avancer » reste dans le **couloir** du tracé (T132, `parcours_dans_le_couloir`, aide commune avec
  « aller voir ») : raccourci à son dernier point, réponse avec `bord_du_chemin` = mètres non faits ;
  moins de 0,1 m permis -> refus `bord_du_chemin` ; cap refusé -> `no_pose`.
- **Acceptation** : exactement celle d'« aller voir » (arrêt vocal levé,
  salve annulée, `stop`/abort -> `cancel`, reprise au « go »).
- **Ordres** `route_goto` : `{"turn_rad"}` (pivot seul, rotation intégrée,
  15 s, translation ≤ 1 m, calage en rotation) et `{"forward_m", "heading_rad"}` (DRIVE à
  cap tenu — celui de l'ordre, ALIGN d'abord si la pose s'en écarte, T132 C1 ; sans
  `heading_rad`, celui de la première pose —, arrivée à la projection, sans FACE, 10 s + 4 s/m, ≤ 1,5 × m
  parcourus, calage 2 s). Pivots (y compris ceux d'« aller voir ») : |ω| ≤
  0,6 × fader, plancher 0,15 ; un pivot figé (|ω| > 0,2, moins de 0,05 rad en
  2 s) finit `stalled` dans toutes les phases (T132 lot B, 17/12). Consigne plus lente
  (fader bas, petit écart de cap), pivot ou avance : calé sous 20 % de la consigne en 2 s,
  jusqu'à 0,1 rad/s et 0,05 m/s ; à 0,05 m/s et moins (fader ≤ 0,1), seul le délai couvre
  (T146, 28/12, `docs/spec-t132.md` §7). Un geste redemandé = nouvel ordre (pas de cumul). Noms d'état
  communs aux deux nodes : `pivot +90°`, `avancer 2 m` (`goto.turn_name` /
  `forward_name`).
- « Regarder » (tête) n'est PAS ici : topic `look`, consommé par
  `gaze_follower_node` (prod, `robot/nodes`).

Tests : `test_goto_gestes.py`, `test_director_gestes.py`,
`test_route_driver_gestes.py` ; regarder : `robot/tests/unit/test_gaze_look.py`.

## Lot M3 — « faire le tour de X » (spec `docs/spec-aller-voir.md` §8, 01/11)

Un tour en UN geste (David : pivot + 1 m + relance à chaque réplique, « super
laborieux »). Même canal que M1/M2.

- **Géométrie** : `config/chantiers_tours.yaml`, GÉNÉRÉ — ne pas éditer.
  Regénérer après toute retouche du monde ou de l'itinéraire (le test
  `test_tours.py` rougit sinon) :
  `python3 tools/compute_tours.py ../didier_sim/worlds/chantiers.sdf config/chantiers.yaml > config/chantiers_tours.yaml`.
  Centre = milieu des collisions de l'objet (pas l'ancre du POI), rayon = rayon
  objet + 1 m arrondi au 0,1 supérieur (1,5 à 6 m) ; pas de tour si un autre
  objet frôle l'anneau — bordure de quai et façades comprises (seul le sol
  `esplanade` est ignoré, `GROUND_MODELS`). Fichier frère absent (itinéraire `rue`) = aucun tour.
- **Intention** : `{"cmd": "tour_de", "objet": "<texte>", "sens": "gauche"|"droite"}`
  (absent = gauche = trigo, l'objet à gauche de Didier). Journal `tour_de`
  (`accepted`, `unknown`, `no_tour`, `invalid` + `reason` sens,
  `route_off_by_david`, `no_pose`, `too_far` jugé au CENTRE du tour), même
  réponse au geste que M1. `rehearsal/objects` porte `"tour": true|false`
  (15/11) : le chat dit au LLM de quels objets il peut faire le tour.
  Acceptation : celle d'« aller voir ».
- **Ordre** `route_goto` : `{"name": "tour de <poi>", "orbit_x", "orbit_y",
  "orbit_r", "orbit_dir": 1|-1}` -> approche du point du cercle le plus proche
  (ALIGN/DRIVE), ORBIT (croisière 0,35 m/s, correction radiale, angle balayé
  intégré), FACE vers le centre. Abandons : `off_track` (|d − r| > 1 m),
  délais (16/11) : approche max(60 s, |pose − E| / 0,1) depuis l'ordre, puis
  orbite 60 s + 2πr / 0,1 depuis l'ENTRÉE sur le cercle ; distance ≤ 1,5 ×
  (approche + 2πr), calage, fader 0, cancel. Le même tour (même sens)
  redemandé est ignoré.

Tests : `test_goto_tour.py`, `test_tours.py`, `test_director_tour.py`,
`test_route_driver_tour.py`.

## Regarder une séance en direct

- **Vue 3D** : la sim tourne en headless ; on y branche une fenêtre à chaud,
  sans rien redémarrer : `docker exec -d didier-sim-monde bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && gz sim -g'`.
  Clic droit sur Didier → « Follow ». ⚠️ Ne pas fermer la fenêtre pendant une séance.
- **Caméra de Didier + régie** : http://localhost:8765 (pont web du conteneur robot, toujours lancé) ; **visage LED** : http://localhost:8766 (`FACE=true`).
- **Après la séance** : `machines/robot/scripts/rehearsal/capture_seance.py` (images caméra aux
  instants choisis + trajectoire, à lancer DANS le conteneur) puis `carte_seance.py`
  (rue vue de dessus + vitesse aux roues, pannes du journal en couleur). Exemple :
  `docs/pictures/repetition-simulee/2026-10-08_carte-seance-demo.png`.

**Règles de séance**
- La télécommande (prio 100) écrase toujours la route ; le deadman 400 ms reste derrière.
- Le suivi de personne (`follow`) doit être **OFF** pendant la route : même créneau du mux.
- `route` : `on` / `off` / `restart` (StringTime). `route_speed` : nombre 0..1 (le fader).
- **La télécommande** pilote la séance : c'est la neuve (`packages/telecommande_core`, service
  `telecommande` du compose de sim) ; l'ancienne, et son profil `SLIDERS_PROFILE=repetition`
  (fader 1 = `route_speed`, fader 2 = le cou), est supprimée depuis L4d-1c c-3 (spec L4 décision 66).

**Dans la sim multi-conteneurs** (`machines/sim/`, domaine 43 ; la chaîne roues tourne dans le
conteneur robot, la répétition se lance dans `monde`) :
```bash
# 1. la sim avec la rue (HEADLESS=true recommandé) :
WORLD=rue FACE=true docker compose up -d
# 2. la route (journal dans /tmp/rehearsal.log) :
docker exec -d didier-sim-monde bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && ros2 launch didier_jeu jeu.launch.py > /tmp/rehearsal.log 2>&1'
# 3. partir :
docker exec didier-sim-monde bash -c 'source /opt/ros/$ROS_DISTRO/setup.sh && source /home/ros2_ws/install/setup.bash && ros2 topic pub -1 /didier/route theatre_interfaces/msg/StringTime "{msg: \"on\"}"'
```

**V-R1 supprimé (T6, 05/12)** : ses deux vérifications absentes du plan de fumée sont dans l'épreuve
`telecommande` — `cmd_vel` nul ≤ 700 ms après `route off` (TC23), la télécommande qui écrase la route ON
(TC24) ; départ, POI et arrivée sont vérifiés par V-R3 (`validate-rehearsal-chantiers.sh`).

**Tests** : depuis L5-4b (D5) la suite est chez le paquet, `packages/didier_rehearsal/test/` :
`cd packages/didier_rehearsal && ../../.venv/bin/python -m pytest -q -o addopts=` (22 fichiers, 640 tests ; `test_route_follower.py`,
`test_goto*.py`, `test_director*.py`, `test_route_driver_*.py`, `test_scenario.py`, `test_tours.py`…). Restent dans le cœur
(`packages/didier_core/test/unit/`), parce qu'ils lisent plusieurs paquets : `test_rehearsal_contract.py` (plafonds
identiques au suivi de personne, anti-fuite hors du code embarqué), `test_chantiers_world.py` (monde de `didier_sim` contre
l'itinéraire), `test_route_reprise.py` (monde, réglages du corps sûr), `test_equivalence_decodeurs.py`, `test_namespace_contract.py`.
(valeurs gravées ; chaque lot inclut une passe de mutation, cf. étude §11.4).
