# didier_jeu — le sélecteur de jeu de Didier (lot A1, SIM-ONLY)

Ce package répond à « pourquoi et quand Didier agit » : un **arbre py_trees**
décide de ce qui est permis, et un **score** choisit l'action. Les offres, les
pistes de personnes et les pulsions alimentent ce choix ; chaque décision est
journalisée avec son `pourquoi`. Spec :
`docs/spec-A1-selecteur-de-jeu.md` (décisions §8 du 02/11), **révisée par
`docs/spec-S1-ordres-propositions.md`** (lot S1, 25/11 : ordres et propositions,
verrou de David seul, une seule reprise), **puis par `docs/spec-S2-le-corps-raconte.md`**
(lot S2a, 27/11 : le sélecteur écrit `corps/etat` et répond à toute demande de David) ; le pourquoi se trouve dans
`docs/etude-autonomie-improvisation.md` §4.1-4.2 et `docs/etudes/etude-assainissement.md` §4.

**SIM-ONLY** : `jeu_node` refuse de démarrer hors `ROS_DOMAIN_ID=43`. Il utilise
le garde-fou `check_domain` de `didier_rehearsal`, importé tel quel ; son message
d'erreur dit donc « didier_rehearsal refuse de démarrer », ce qui est connu. Le
refus a lieu **avant** `rclpy.init`. **Aucun Twist** : les roues ne bougent que
par des demandes au régisseur (`jeu/chat_move`), qui les arbitre, puis par
`route_driver`.

## Le contrat

| Topic | Sens | Format |
|---|---|---|
| `jeu/console` | page scène → sélecteur | StringTime JSON `{"cmd": "va_la"\|"joue_avec"\|"ignore"\|"reviens"\|"plus_lent"\|"stop"\|"go", "cible"?, "presence": true}` ; la page envoie `{"presence": true}` à 2 Hz (battement) |
| `jeu/intention` | sélecteur → page | **latché**, republié toutes les 0,5 s : `{"action", "cible", "pourquoi", "t_ms", "fin_prevue_ms", "reste_ms", "verrou", "jauges", "proposition"?}` ; `"action": "rien"` au repos, jamais vide |
| `jeu/impro` | page scène → sélecteur | **volatile**, `"on"` \| `"off"` : l'unique interrupteur des initiatives (§ STOP IMPRO) |
| `jeu/impro_state` | sélecteur → page, réflexion, bouche | **latché** : `{"impro": "on"\|"off", "cause", "t_ms"}` (`theatre_contrats.impro`) ; « off » dès le démarrage, mode dégradé compris ; redit toutes les 2 s, un « on » de plus de 3 s vaut « off » pour la réflexion et la bouche |
| `jeu/chat_move` | sélecteur → régisseur | même contrat que `rehearsal/chat_move` (lot S1) : marche `{"cmd": "stop"\|"go", "origine": "david"\|"didier"}`, geste avec son `origine` ; les reprises et lubies du sélecteur sont `didier`, ce qui vient de David garde `david` ; ses `go` et ses gestes portent `dit_a`, l'heure où il les a dits (T207). Le régisseur y est abonné par défaut, sans remap (L5-3) |
| `rehearsal/chat_move_reply` | sélecteur → chat_node (et régisseur → tous) | `{"demande", "effect", "reason", "source": "jeu"}` : depuis le lot S2a, une réponse à **TOUTE** demande d'origine `david` de la bouche — go, stop, pause, gestes : `accepted` (relayée ; un geste : transmis, réponse partie AVANT lui, donc avant le verdict du régisseur) ou `dropped` + code (`arrete` avec `"verrou"`: `console`\|`route`\|`voix`, `sans_superviseur`, `pas_ici`, `hors_atteinte`, `corps_sur`) ; un stop n'est jamais refusé et sa réponse part APRÈS lui. Aussi : `pas_retenu` (proposition de geste d'origine `didier`, seule demande `didier` qui a une réponse), `degrade` (mode dégradé, gestes seulement), `no_reply` (régisseur muet 3 s). Le sélecteur écoute aussi les réponses `source: "director"` : `accepted` accuse l'étape, un refus finit l'engagement tout de suite (15/11) |
| `corps/etat` | sélecteur → page scène (S2b : bouche, réflexion) | **latché**, profondeur 1 : l'état du corps (`theatre_contrats.corps_etat`, spec-S2 §2) — `marche`, UNE `cause`, `qui_relance`, `repart_dans_s`, `geste`, `ici`, `jeu` (facultatif : le bug joué ou le geste composé en cours, ou fini / coupé / refusé depuis moins de 20 s), `phrase` (≤ 300 car.). Republié à chaque changement et au plus tard toutes les 2 s (`Selecteur.rafraichir_corps`, appelé par le node avant chaque vidage) ; rien en mode dégradé |
| `jeu/journal` | sélecteur → page (+ fichier) | une ligne JSONL (format boîte noire `theatre_contrats.journal`) par message |
| `jeu/repertoire` | sélecteur → réflexion | **latché**, une fois au démarrage : la palette du geste composé, `{"visage": {nom: ce qu'on voit}, "lumieres", "son"}` ; contrat `theatre_contrats.impro` |
| `jeu/proposition` | réflexion → sélecteur | **volatile** : « s_arreter » (T111), « jouer » un geste composé (§ Geste composé) ou « aller_voir » (§ Trajet proposé) ; contrat `theatre_contrats.impro` |
| `animation` | sélecteur → animations_node | nom de séquence (JSON chaîne) ; `{"geste_libre": …}` : geste composé ; `false` : sa séquence coupée, ou celle d'un autre (danse, spectacle) sur un « stop » dit par David |
| `audio` | sélecteur → audio_node | « stop » seulement, derrière le « stop » que David DIT (jamais celui de la console, qui envoie le sien) : un son déborde parfois de sa séquence déjà finie (T175) |
| `look` | sélecteur → gaze_follower | `{"angle_deg", "hold_ms"}` (« regarder », spec-aller-voir §7.1) |
| entrées | | `vision/person_box`, `rehearsal/poi_event`, `rehearsal/chat_move` (la bouche, lue par `theatre_contrats.chat_move.lire_chat_move` : anciennes formes = `david`), `chat_transcript` (rôle `david` = parole entendue), `chat_state` (latché, lot I1b), `route` (l'ordre de David : seul « off » compte, il coupe un bug, T195), `route_state`, `route_state_cause`, `route_goto_result`, `rehearsal/chat_move_reply`, `animation_state`, `scene/objets` (le tableau des objets, latché, lot O1 — remplace `rehearsal/objects` et la pose vérité terrain), `rehearsal/state` (latché : séance et arrêt vocal), `corps_sur/etat` (latché, lot S2a), `e_stop` (arrêt d'urgence, pour STOP IMPRO) |

Les noms `jeu/*`, `rehearsal/chat_move`, `rehearsal/chat_move_reply` et `rehearsal/poi_event` sont
définis dans `theatre_contrats.topics`, la forme de `chat_move` dans `theatre_contrats.chat_move` et
le journal JSONL dans `theatre_contrats.journal` (L5-2b). Restent importés de
`didier_rehearsal.contracts` : `route_state`, `route_state_cause`, `route_goto_result` et le
garde-fou `check_domain` (L5-2b ; la garde du domaine attend D12).

## STOP IMPRO (`impro.py`, 28/12)

Un seul interrupteur coupe toute initiative de Didier : expressions de l'ennui, accueils, bugs, lubies, approches de
lui-même, propositions du scénariste (`s_arreter` compris, code `impro_coupee`). Il remplace « Bugs tout seuls ».

- **Éteinte** au démarrage ; sur « off », toujours accepté ; et d'elle-même sur arrêt d'urgence (`e_stop`), corps sûr
  verrouillé (`corps_sur`), ou page muette depuis 3 s (`sans_superviseur` ; `superviseur.impro_silence_max_s`, quel que
  soit `superviseur.mode`). Un « on » est refusé, et journalisé, tant qu'une de ces causes dure. Elle ne se rallume
  jamais seule.
- **Éteindre coupe** tout de suite l'expression, le bug ou le geste composé qu'il a lancé, et annule une lubie pas encore
  arrêtée. Un « off » reçu, même déjà éteinte, coupe aussi un geste composé venu d'ailleurs. Restent
  les ordres de David (« joue avec » compris), les gestes de la bouche, stop et go, le regard vers une personne, et la
  séquence que David a lancée.
- **Les roues : un seul stop**, d'origine `didier`, celui du pivot de sa lubie, ou du trajet proposé par le scénariste (il roule,
  ou vient d'être demandé) ; jamais sur un ordre de David. Ni go, ni verrou. La route continue ; une étape d'approche née de sa curiosité ou la halte d'un bug, déjà confiée au
  régisseur, va à son terme, sans suite. S'il s'était arrêté de lui-même, il
  reste arrêté, sans reprise : la page dit « impro coupée — dis go ». Après « regarde » ou un geste demandé par
  David, il repart seul comme avant.

## Bugs joués (lots I0, 22/11, I1b réduit et B2, 25/12, B5b, 26/12)

Étude : `docs/etudes/etude-bugs-theatraux.md` (contrat §7, révision du 26/12 : §11). Un bug joué est
une séquence de `data/json/sequences/bugs-joues/` (type `bug-joue`), jugée par
`theatre_contrats.bugs_joues` :

- **les trois canaux** : un mouvement (cou ou bras, une piste qui reste au repos ne compte pas), un
  son, une lumière (visage ou rubans) ;
- des roues : pivots purs (gauche = −droite), consigne ≤ 0,29, jamais à plus d'un tour du cap de départ
  (les arrêts ne remettent rien à zéro), rien pendant la première seconde, images à 100 ms au moins l'une de
  l'autre, zéro 200 ms au moins avant la fin ;
- la durée est celle du fichier : le champ `time` du message `animation` est ignoré pour un bug
  (`AnimationManager`), il étirerait ses pivots ;
- pas de `relay`, ≤ 30 s, sons ≤ 4 s d'affilée (durées lues au manifeste) ;
- cou à 30° de chaque côté (0,33 à 0,66), mode aléatoire compris ; dernière image du cou au
  centre, des bras sur `stop` ; jamais un bras seul levé (à moins de 30° de l'horizontale) plus de 500 ms ;
- `desc`, repos du visage et des lumières rétabli ;
- parole (B5d) : `direction` (consigne de jeu, 300 caractères au plus) et `direction_ms` (quand la voix commence),
  les deux ou aucun ; 4 s au moins avant la fin, aucun son de plus de 0,5 s dans les 3 s qui suivent ;
- `apres_protocole_camera` (true / false) : tant qu'elle n'est pas `false`, le bug **n'est pas joué
  sur le vrai robot** (`AnimationManager`, domaine autre que 43, quel que soit le déclencheur). Une
  fois `false`, il faut EN PLUS que David ait marqué cette version « garder » ;
- au moment de jouer, `AnimationManager` rejuge type, durée et roues (`bugs_joues.verifier_deroule`) : hors
  contrat, le bug n'est pas joué (T196).

- `repertoire.candidates()` les EXCLUT (dossier et type) : jamais joués comme une expression ordinaire.
- `repertoire.bugs_joues(sequences_dir)` rend l'inventaire (acceptés, refusés avec raisons) ;
  `jeu_node` le journalise au démarrage (`bugs_joues`, `bugs_refuses` de la ligne `demarrage`).
  Il donne les acceptés au sélecteur, et relit l'inventaire quand une séquence change en scène et qu'un fichier de
  `bugs-joues/` a été ajouté ou modifié (T196) ; tous les noms du dossier sont surveillés, refusés compris.
- **Joués par l'ennui** (I1b ; règles pures dans `bug.py`, chiffres sous `bug` de `reglages.yaml`) : dû et
  permis, un bug prend la place de l'expression spontanée. Il est **annoncé 2 s** sur `jeu/intention`
  (« BUG JOUÉ dans 2 s : … »), puis joué (ligne `bug_joue` du journal).
  - *STOP IMPRO* (§ plus bas) : éteinte, ni annonce ni bug lancé par le sélecteur, le sien est coupé ; les
    boutons de la page jouent toujours.
  - *En route* (B5b) : l'annonce finie, il demande au régisseur une **halte** (`{"cmd": "halte", "origine":
    "didier"}` : la route est quittée, comme pour le pivot d'une lubie, et les roues du bug passent), attend d'être
    immobile (3 s au plus), puis joue. Refusée ou sans suite : pas de bug, il continue sa route. Il repart par la
    reprise armée à cet arrêt, jamais avant la fin du bug. Pas plus d'un arrêt de Didier par 120 s, comme pour une lubie. Jamais
    pendant un geste ou une manœuvre (`goto`).
  - *Permis* : impro allumée, séance en cours, superviseur présent s'il est exigé, en route (ci-dessus)
    ou route quittée (`off`, `arrived`) **et** robot immobile d'après la vitesse mesurée (`ground_truth/odom` : 0,03 m/s et
    0,05 rad/s au plus, mesure de moins de 1 s ; sinon on ne sait pas, donc non), ni verrou de David ni corps sûr verrouillé, 10 s après un stop de David ou la levée du
    corps sûr, 4 s après une parole entendue, rien d'engagé, aucune séquence, `chat_state` ni `thinking`
    ni `speaking` (jamais reçu : ne bloque pas). Une condition qui tombe pendant l'annonce l'annule ;
    « ignore » aussi.
  - *Fréquence* : 180 s entre deux, 3 par 15 min, bugs lancés à la main compris ; le plus ancien
    d'abord, jamais deux fois de suite le même.
  - *Coupé* (`animation` = `false`, une fois) par tout stop, l'arrêt d'urgence, un ordre de David même
    refusé, une parole entendue, le départ, une avance ou un recul mesuré (0,08 m/s dans l'axe ; tourner est
    attendu, le bug pivote) ou la fin de séance. Le stop ou l'ordre part toujours sans
    attendre le bug. Si une autre séquence est en scène et que la sienne n'a jamais paru, aucun `false`
    (il tairait l'autre) ; si la sienne paraît enfin dans les 2 s, elle est coupée. 
  - *Lancé à la main* (page) pendant que la route roule : le sélecteur demande la même halte dès
    `animation_state` ; refusée ou sans suite en 3 s, le bug est coupé. Pendant un geste de David : un « stop »
    (geste suspendu, repris après), le bug joue avec ses roues, une fois arrêté. La route repart en plein bug (curseur, Route ON) :
    le bug est coupé, elle n'est pas retenue. Tout stop, ordre de David (Route OFF
    et curseur de vitesse compris) ou verrou du corps sûr le coupe, même reçu dans la seconde qui précède son départ ; de même une
    avance ou un recul mesuré (0,08 m/s), sauf pendant ce freinage (3 s au plus). Ni l'impro coupée, ni une
    parole, ni la fin de séance. Sans odométrie (vrai robot), l'avance n'est pas vue.
  - *Après un « stop » de David* (console ou voix), aucun bug avant son go, celui de la page compris : coupé tout
    de suite, sans halte. Si son verrou est tombé avant ce go (Route OFF, « stop » dit, Route ON), le `pourquoi` de
    `jeu/intention` le dit sur la page : « bugs retenus : dire GO — … » (T192). Une Route OFF seule coupe le bug en cours, pas le suivant ; elle est lue sur
    l'ordre `route` lui-même en plus de sa cause, que `route_driver` mort ne publie pas (T195).
  - *Curseur de vitesse* : le régisseur, seul à distinguer le geste de David de ses propres vitesses, le dit
    (`{"cmd": "curseur", "origine": "david"}` sur `rehearsal/chat_move_reply`, avec sa `valeur`) ; vers 0 ou ailleurs, il coupe, et le journal
    le dit (« David a bougé le curseur de vitesse »). **À 0**, aucun
    bug, quel que soit l'état de la route : il n'en choisit pas, celui de la page est coupé dès qu'il est vu. Jamais dit
    (ni par un geste, ni par l'état du régisseur) : ne bloque pas.
  - *Sélecteur relancé* (T194) : il a tout oublié, `rehearsal/state` (latché) le lui redit. Au premier état lu, un
    `arret_vocal` vrai vaut un « stop » de David (l'auteur n'y est pas écrit) : aucun bug avant son go ;
    `curseur_a_zero` vrai bloque jusqu'à ce qu'il relève le curseur. Les états suivants ne comptent pas : un arrêt
    posé par Didier lui-même interdirait ses bugs. Exception (T207) : `arret_david`, l'arrêt posé par David, compte à
    chaque état ; tant que le dernier lu le dit, aucun bug, et celui en scène est coupé. Il tombe avec l'état.
  - *Halte en retard* (abandonnée après 3 s, exécutée ensuite) : la reprise désarmée est rendue, sauf verrou de
    David ou route déjà « on » (il roule) ; sinon Didier resterait planté par sa propre halte.
  - *Il le dit* (B5d) : la consigne du bug, le sien ou celui de la page, part sur `chat_prompt` (champ `bug`) 2 s
    (`avance_parole_s`) avant `direction_ms`, comptés depuis `animation_state` ; une fois ; pas s'il est coupé, fini,
    ou si on a parlé à Didier depuis son début. La bouche invente la phrase et ne la commence que pendant ce bug. Bouche
    coupée, en panne ou lente, ou réflexion éteinte : il joue sans paroles. Pendant `court_circuit`, la voix elle-même
    grésille et saute (`didier_vision/audio/effects.py`, `VOIX_DE_BUG`).
  - *Avis de David* (B2 bis, page scène) : un bug marqué « à refaire » est sauté ; « pas encore vu » et
    « garder » se jouent. Relu au registre `json/validations-sim.json` à chaque choix (sans redémarrer),
    pour la version du fichier sur le disque. Plus aucun jouable : aucun bug. Registre illisible : aucun
    bug seul, ligne `refus` au journal. Un lancement à la main reste permis pour tous.
  - *Reprise automatique* : déjà armée, un bug n'est choisi que s'il finit avant elle ; elle attend la fin
    de tout bug en scène.
  - *Posé sur sa route* (T238) : sous un arrêt posé, une route « on » publie un zéro continu sur `cmd_vel_follow`
    (`route_driver`, « held »), au-dessus des séquences au mux : un bug y jouerait sans ses roues, et la halte y est
    refusée (`arret_pose`). Il n'en choisit donc aucun, et celui de la page est coupé dès qu'il est vu ; le journal du
    jeu le dit sur la page (« sa route retient ses roues : dire GO (impro allumée, il peut repartir seul) »). Rien ne lève l'arrêt.
    Un geste arrêté par un « stop » n'est pas ce cas : la route est alors quittée (étude §11.3).
  - Seules sorties vers le régisseur : cette halte, ou ce « stop ». Ni la bouche ni la page ne peuvent demander une
    halte ; son `arrived` n'est l'arrivée d'aucun geste (`sur_goto_result`). Tests : `test/test_bug.py` ; repos du visage et des lumières après
    une coupure : `didier_core`, `test/unit/test_bugs_joues_coupes.py`.
- Sept bugs : `tic`, `coupure`, `court_circuit`, `begaiement`, `mise_a_jour`, `faux_redemarrage`,
  `tete_figee`, tous marqués `apres_protocole_camera`. Jeu manuel : groupe « Bugs
  joués » de la page scène. Les positions des bras sont réglées pour la sim (repos = bras pendant,
  valeur basse = levé vers l'avant) : à reprendre au protocole caméra.
- **Sons** (`bugs-joues/*.wav`) : synthèse, dans les AUDIOS PRIVÉS (jamais dans le dépôt). Phrases
  dites par Didier : « Hein ? », « Mise à jour, trois sur quarante-sept. », « Je suis là. »
  (bégaiement). Les refaire (dans un dossier vide, puis recopier ce qui change) :

  ```bash
  mkdir -p /tmp/sons-bugs
  docker run --rm --user $(id -u):$(id -g) -v $PWD/packages/didier_jeu/tools:/outil:ro \
    -v /tmp/sons-bugs:/sortie --entrypoint python3 \
    didier-sim/vision:local -I /outil/sons_bugs_joues.py /sortie \
    --voix /home/ros2_ws/src/vision/medias/voices/didier.onnx
  PYTHONPATH=packages/theatre_contrats python3 -m theatre_contrats.donnees manifeste-audios data
  ```

  La voix (Piper `fr_FR-siwis-medium`) est dans l'image de la vision ; les bruits sont en stdlib.
  Mêmes octets à chaque fabrication, sauf `begaiement.wav` (bruit de Piper). `bips-mise-a-jour.wav`
  et `demarrage.wav` (I0) restent au manifeste, plus cités par aucun bug. En sim, aucun son n'est
  audible (`audio_node` sans carte son) : les écouter directement.
- **Danses** (`danse_reality`, `danse_staying_alive`) : même dossier et mêmes garanties, type `danse` en plus.
  `tools/danses.py` écrit les séquences et découpe les chansons ; une danse se corrige dans l'outil, jamais
  dans le JSON. Étude : `docs/etudes/etude-choregraphies-musicales.md`.
- Tests : `test/test_repertoire.py` (exclusion, inventaire réel, séquence piégée refusée) ;
  garanties gravées une par une dans `packages/theatre_contrats/test/test_bugs_joues.py`.

## Geste composé (lot L2b, 30/12)

Spec : `docs/spec-I3-scenariste.md`, R2 ter. Le scénariste propose `{"n", "quoi": "jouer", "geste", …}` sur
`jeu/proposition` ; le sélecteur le compose dans ses bornes (`theatre_contrats.geste_libre`) et le publie sur
`animation` dans le même passage, ou le refuse. Ni file, ni annonce, sauf s'il doit d'abord s'arrêter (L4b). Règles pures dans `geste.py`, qui appelle celles
de `bug.py` ; tests dans `test/test_geste.py`.

- **Refus**, le premier qui s'applique : `impro_coupee`, `inconnu` (sans `n`, illisible, ou données du robot
  illisibles), `corps`, `ordre_david` (engagé, en attente ou suspendu, « joue avec » compris), `calme` (10 s),
  `parole` (4 s), `en_route` (et 2 s au plus après un « go », tant que `route_state` n'a pas changé), `occupe` (regard demandé compris), `mouvement` (un pivot sans immobilité mesurée),
  `trop_tot` (8 s depuis la fin de son geste précédent, coupé compris).
- **En roulant** (lot L4a, spec R3 ter), ou sur sa route sous un arrêt que Didier a posé : il joue sans toucher à la
  route, qui peut repartir, manœuvrer ou s'arrêter sous lui. S'il ne peut pas s'arrêter pour lui (ci-dessous), `tourne` est retiré avant la composition (la description
  est alors tue) ; rien d'autre à jouer : `en_route`. `goto`, route inconnue, halte d'un bug en cours : `en_route`. Sous
  un arrêt de David, quelle qu'en soit la source : `corps`.
- **Il s'arrête pour pivoter** (lot L4b, spec R3 quater) : il roule et la halte est permise (vitesse mesurée, aucun « go »
  depuis 2 s, 120 s depuis son dernier arrêt de lui-même, au tempo, ni dit loin de sa route, et aucune reprise armée : il serait déjà arrêté, la halte
  serait refusée et la reprise perdue). État `annonce`, halte des bugs joués, immobilité mesurée, puis le geste entier part,
  et la reprise le ramène à sa route. D'ici là rien n'est publié sur `animation`. Il **tombe** (`refuse`, l'écart de 8 s ne
  repart pas) pour tout ce qui le couperait, reçu depuis la proposition, si Didier parle ou réfléchit, si une séquence de la
  page paraît, même un instant, ou si Didier regarde ailleurs (`occupe`), si la halte est refusée, sans suite, ou pas immobile en 3 s, si la route repart (`mouvement`). Son
  mouvement d'ennui, lui, continue jusqu'au départ. STOP IMPRO le laisse arrêté : c'est David qui dit go.
- **Coupé** par tout ce qui coupe un bug qu'il a choisi (la route seulement s'il pivote), et par STOP IMPRO, sans attendre le tick. Pas encore vu en
  scène : le `false` part, et il est recoupé s'il paraît dans les 2 s (plus tard, il est
  surveillé comme venu d'ailleurs). Jamais vu en 2 s (`animations_node` l'a
  refusé) : `sans_suite`. Jamais paru, il n'est pas raconté dans la phrase de `corps/etat`.
- **Réponse** : `corps/etat.jeu`, genre `geste`, avec `n` et `raison`. Un refus ne remplace jamais un jeu en cours.
- **Pivot empêché** (lot L3, T253) : allé à son terme, mais tourné, d'après la mesure, de moins de la moitié de ce
  que demandait le formulaire (corps sûr, curseur) : `coupe`, raison `empeche`. Un compte rendu : rien n'est coupé de plus.
- **Fini seulement s'il a quitté la scène**, sa durée comptée depuis son apparition : encore vu à son échéance (sa durée et 2 s de marge), ou remplacé avant
  son terme par un geste de la page sous le même nom : `coupe`, raison `interrompu`.
- **Description honnête** : si la composition a retiré tout `tourne`, tout bras, toute tête ou tout son demandé, ou ramené la
  rotation sous la moitié de la demande, il joue, mais se dit « un geste inventé » ; la description tue va au journal.
- **Palette** (lot L3) : les seuls visages, lumières et sons que le scénariste connaisse, avec ce qu'on en voit ;
  `data/json/palette-geste.json`, écrit à la main, publié tel quel au démarrage. Illisible : aucun geste n'est offert.
- **Venu d'ailleurs** (page, sélecteur relancé) : `geste-libre` est surveillé comme un bug lancé à la main, mode
  dégradé et dossier de données illisible compris : en route, la halte est demandée dès qu'il est vu, sans attendre
  l'immobilité mesurée (le mode dégradé, lui, le coupe). STOP IMPRO le coupe, à la différence d'un bug de la page :
  le sélecteur relancé pendant son geste ne le reconnaît plus. En mode dégradé, un « off » de `jeu/impro` le coupe aussi,
  jamais un bug (T256).

## Trajet proposé (lot L4c, 30/12)

Spec : `docs/spec-I3-scenariste.md`, R3 quinquies. Le scénariste propose `{"n", "quoi": "aller_voir", "cible", …}` : le nom
exact d'un objet du tableau, ou `personne`. Il nomme, le régisseur calcule le trajet et garde toutes ses bornes. Les portes
sont dans `trajet.py` ; l'exécution est celle des déplacements de son initiative (`aller_voir`, `approcher`, origine `didier`),
la demande `jeu/chat_move` portant le `n` reçu. Tests dans `test/test_trajet.py`.

- **Refus**, au journal seul, le premier qui s'applique : `impro_coupee`, `inconnu` (sans `n` ou sans cible), ceux de `Bugs.interdits`
  (`corps`, `calme`, `parole`), `ordre_david`, `parole` (il parle ou réfléchit), `en_route`, `occupe`, `trop_tot` (il n'a pas repris sa route
  depuis le trajet d'avant ; fatigue ; 120 s depuis son dernier arrêt tant que la route est « on »), `cible` (absente, hors de portée, déjà là, ignorée), `corps` (le corps sûr
  refuserait cette demande).
- **`en_route`** : il ne part que de sa route, ou d'un arrêt dont il repartirait seul. Arrêté sans reprise à lui (stop de David, STOP
  IMPRO, geste de David), en manœuvre, à peine relancé, ou dit loin de sa route : non.
- **Compté au départ** (fatigue, dernier arrêt), rendu si le régisseur refuse ou se tait 3 s (il s'arrête alors).
- **Arrivé ou abandonné** : la reprise existante le ramène à sa route, avant tout autre trajet proposé. Une parole entendue ne le coupe pas.
- **Arrêté sans reprise** par STOP IMPRO, ou par un « ignore » de sa cible : un stop `didier`, puis il attend un go. « Regarde » l'arrête
  aussi, et il repart après, comme en route. Ces deux derniers valent pour tout déplacement de son initiative.
- **Réponse** : `corps/etat.geste`, dont la demande porte `n`.
- La reprise de la route attend sa fin ; il ne compte pas dans la fréquence des bugs.

## Rien ne roule sans suivi (30/12)

`manoeuvre.Ordres` retient chaque déplacement parti au régisseur jusqu'à son refus ou son issue. Le dernier parti n'est plus
l'engagement en cours, ou reste sans réponse : un stop `didier`, puis sa reprise si rien ne l'interdit. Tout stop part de
`Selecteur.envoyer_stop`. Règles : `docs/spec-S1-ordres-propositions.md`, 7 quinquies ; tests : `test/test_boucle_trajet.py`.

## Ce qui décide (dans l'ordre de l'arbre)

1. **Arrêt vocal** : un `stop`, quelle que soit son origine, est **relayé dès
   sa réception, sans passer par le score** — un arrêt n'est jamais refusé.
   **Origine `david`** (mot d'arrêt, console, STOP CONTENUS de la page) : il pose
   le **verrou de David**, seul verrou qui existe (lot S1 ; supprimé : le verrou à
   deux sources console/bouche), à **trois genres** (R3, 25-26/11) : `console`
   (STOP de la console), levé par un GO de la console **seulement** ; `route`
   (Route OFF par David : l'ordre `route` ou `route_state_cause = cmd`, le premier lu), levé quand la route revient à
   `on` et que le dernier ordre lu n'est pas `off` (ou par un GO console), jamais par un go vocal ; `voix` (mot d'arrêt), levé
   aussi par un `go` de David en tour humain. Un ordre de David suspendu par un stop
   de Didier n'est rejoué que s'il vise un objet (`aller_voir`, `tour_de` ; jamais
   `avancer`/`tourner`), a moins de 60 s, passe les contrôles d'un ordre neuf, et
   qu'aucun nouvel ordre de David n'est venu entre-temps. Un ordre console identique
   reçu dans la seconde est ignoré ; « reviens » pendant une manœuvre l'annule d'abord
   (`stop`) et ne relance qu'une fois l'annulation vue. **Origine `didier`** (le `marche: stop` du LLM, en tour
   humain ou en continuation) : il arrête, **sans verrou**, et la reprise s'arme ;
   pendant un geste de David, l'ordre est **suspendu** puis ré-émis à la reprise
   (R4). Un `go` d'origine `didier` est ignoré et journalisé. Il n'y a jamais de
   `go` automatique après un stop de David.
2. **Superviseur absent** (mode `exigeant` seulement ; le défaut en A1 est `suppose`) :
   aucun déplacement. Disparu **pendant** un déplacement, quelle qu'en soit l'origine (pivot de lubie compris) :
   un seul « stop » de David. Son retour ne relance rien, seul le go de David.
3. **Ordres de la console** (hors de l'arbre depuis R6, 26/11 : ils partent au
   prochain tick, avant toute initiative, sans score ni écart de 2 s ; plus de
   branche `ordre_macro` ni d'expiration « pas faisable en 10 s ») :
   `va_la` vise un objet du tableau `scene/objets` (→ `aller_voir` avec son `id`)
   ou une piste (→ `tourner` vers elle, puis `avancer` 1 m). `joue_avec` vise la
   piste regardée, approches répétées permises. `ignore` coupe les offres de
   la cible pendant 30 s et annule une lubie en attente ou une reprise.
   `reviens` envoie `go`. `plus_lent` = **moins souvent** (décision de David du
   02/11) : toutes les périodes réfractaires sont multipliées par 2 pendant 60 s.
   Ce n'est pas une vitesse de roues : le sélecteur n'en a aucune.
   **Garde de distance** de toute approche : jamais si la hauteur de boîte de
   la piste atteint `approche.hauteur_max` (0,55, soit environ 2,7 m). Tourné vers elle, il
   revérifie avant d'avancer : même piste, encore vue, assez loin, ni verrou ni superviseur perdu.
4. **Action engagée** : elle se finit. Seule une offre de valeur ≥ 0,9 peut
   l'interrompre — il n'y en a plus depuis le lot S1 — et **jamais** un ordre
   de David engagé.
5. **Choisir** : le score de chaque candidat (immobilité comprise), puis
   l'hystérésis (+15 % pendant 300 ms), et jamais deux changements à moins de 2 s.
   **Hors séance** (`rehearsal/state` ≠ `en_cours`, ou jamais reçu — R2) : aucune
   initiative de mouvement (ni lubie, ni approche de son initiative ; « joue avec »
   reste permis), ni reprise après un geste de David.

**Lubie** : un `poi_event enter` fait naître une offre `objet`. Didier réclame
l'arrêt (par l'intention) **et** l'amorce (`look` vers l'objet, angle calculé
depuis l'odométrie vérité terrain, donc SIM-ONLY ; à défaut de pose, il s'en
tient à l'intention). Il ne demande `stop` que si la console n'a dit ni `ignore`
ni `va_la` dans les 3 s. Il propose ensuite « repartir ? » et repart de lui-même
par **la reprise** (ci-dessous).

**Une seule reprise** (lot S1, 25/11 ; remplace les trois minuteries 90 s / 10 s /
6 s) : après un arrêt décidé par Didier — lubie, `stop` d'origine `didier`, pause
« regarde ça », fin (réussie ou non) d'un geste de la bouche ou de son propre
déplacement — il envoie `go` (origine `didier`) après **D s de silence**, D tiré au
moment de l'arrêt dans `[reprise.min_s, reprise.max_s]` = **[10, 40] s** par le
générateur semé du sélecteur (paramètre `graine` de `jeu_node`, journalisée au
démarrage ; ligne `reprise_armee` : « il repartira après 23,4 s de silence »). Toute
parole entendue (`chat_transcript`, rôle `david`) remet le silence à zéro sans
retirer le tirage (02/11). Elle attend qu'aucun déplacement ne roule ; un stop de
David, une Route OFF, un `ignore` ou un `go` de David l'annulent ; après une halte (bug ou geste), la route
rallumée aussi. Curseur de vitesse à 0 : elle attend qu'il remonte. L'humeur qui
choisira D viendra avec le régisseur LLM (S4). Tests :
`test/test_ordres_propositions.py`.

**Un arrêt de Didier par 2 min** couvre tout arrêt de route qu'il cause : lubie,
approche de sa propre initiative. Un ordre de David n'en est jamais un, et
**une demande de geste de la bouche non plus** (décision de David du 15/11 :
elle vient toujours d'un humain, donc une tâche peut enchaîner ses gestes).

**Un ordre de David n'est refusé que pour trois raisons** (lot S1, étude
assainissement règle 1) : verrou de David (`arrete`), sécurité (dite par le
régisseur et le corps sûr ; `sans_superviseur` ici) et impossible (`pas_ici`,
`hors_atteinte` ; objet inconnu : le régisseur). Un geste de la bouche d'origine
`david` (tour humain ou continuation de SA tâche) part **à la réception**, sans
score ni hystérésis (journal `ordre`) ; un ordre de la console part au prochain tick,
de même (R6). Ni fatigue ni réfractaire ne les arrêtent. Fatigue et réfractaires bornent les
seules initiatives de Didier. Les refus « qui donnent du jeu » (étude §8.1,
réponse 2) ne sont PAS là : ils viendront avec le régisseur LLM (S4).

**« Regarde ça »** (lot « texte raccord », séance du 18/11 21:35) : la bouche envoie la pause
(`{"cmd": "pause", "origine": "david"}`) sur `rehearsal/chat_move`. Didier en marche : `stop`
relayé tout de suite, d'origine `didier` (c'est lui qui le relancera), **sans verrou**, puis la reprise (journal
`pause_regard` puis `reprise`). Déjà arrêté (verrou, reprise armée) ou pas en route : rien ne
bouge, jamais de `go` qu'il n'aurait pas eu sans elle. Dans les trois cas, le sélecteur publie
lui-même un `look` devant (angle 0, `durees_s.regarder`) dans le même tick (fumée du 28/11 : le
regard ne venait que de la bouche, au gré du LLM). Mode dégradé : un `stop`. Tests :
`test/test_pause_regard.py`.

**Le regard demandé** (lot S4-b, 09/12, étude S4 §6) : le sélecteur en est le SEUL auteur, la
bouche ne publie plus `look`. La pause porte `objet` ou `cote` (gauche, droite, devant ;
`personne` = la piste vue) ; règles pures dans `regard.py`. Il répond toujours : `accepted`, ou
`dropped` + `sequence` (une séquence qu'il n'a pas lancée tient la tête) / `personne_absente`.
Sa propre séquence d'ennui est coupée, et le `look` attend sa fin (au plus
`regard.attente_sequence_s`) ; la parole (« parle ») laisse passer le regard (T94). Un objet
au-delà de `regard.course_cou_deg` (36,4°) fait pivoter le corps : `tourner_vers` d'origine
`david`, mêmes refus d'emblée qu'un geste de David (T90-a), réponse `accepted` qui porte le
geste (T95). Tests : `test/test_regard_s4b.py`.

**Objets** (lot O1, 18/11 ; remplace les « distances » du 15/11) : le sélecteur LIT le
tableau des objets `scene/objets` (écrit par `didier_perception`) ; il n'a plus ni pose ni
carte. Un `aller_voir` ou `tour_de` de la bouche dont l'objet (désigné par son `id`) n'est
pas `atteignable` est refusé tout de suite : réponse `dropped` / `pas_ici` (ni en vue ni à
portée) ou `hors_atteinte` (en vue mais trop loin), avec `distance_m` et `cote`. `va_la`
résout le nom dans le tableau et l'ordre porte l'`id` ; la console n'est pas soumise à
`atteignable` (la régie garde ses 40 m). Le regard d'une lubie vise l'azimut du tableau.
Le tableau est PÉRIMÉ après `theatre_contrats.objets.PEREMPTION_S` (3 s) sans republication
(`Selecteur.tableau(now)`, revue O1 du 19/11) : ni regard ni « va là » sur une donnée figée ;
l'oubli et le retour sont journalisés (type `tableau`).

**Approche par étapes** (S4-d suite, 10/12, T115 ; étude S4 §9 « Décision du 09/12 au soir ») : un
`aller_voir` de David vers un objet `par_etapes` (connu, position sûre, au-delà de 10 m) n'est plus
refusé. Réponse `accepted` + `par_etapes`, puis des `aller_voir` marqués `etape` (rang 1, 2…) au
régisseur, qui les arrête à au plus 10 m plus près de l'objet et dit `derniere`. À chaque arrivée
d'une étape qui n'est pas la dernière, le tableau est relu. Gardes dans l'ordre, règles pures dans
`approche.py` : verrou de David, superviseur, corps sûr, objet encore ciblable, 5 étapes, 300 s,
1 m de progrès. Sinon le geste est abandonné, avec le chemin cumulé. Tout ce qui annule un geste
coupe la suite. Un stop de Didier ne la suspend jamais (pas de R4). `tour_de` d'un objet lointain
reste refusé. Tests : `test/test_approche_par_etapes.py`.

**Réponse à la bouche** (15/11, séance « fais le tour de l'éléphant ») : toute
demande de GESTE de la bouche a une issue que le chat apprend. Transmise, le
sélecteur répond `accepted` (lot S2a) et le régisseur rend son verdict. Non transmise (offre morte au bout de ses 3 s), une
ligne `refus` dit pourquoi et `rehearsal/chat_move_reply` porte `dropped` + le
code. Sinon Didier affirmait un geste qui n'avait pas eu lieu. Un déplacement
**refusé** par le régisseur, ou resté sans réponse, n'a pas eu lieu : ses
périodes réfractaires et sa fatigue sont **rendues**. Une nouvelle demande de la
bouche interrompt celle en cours, même sur le même objet (le plus récent ordre de
David gagne). Seule l'issue de l'ordre accepté (`name` de la réponse du régisseur)
finit l'étape ; les autres sont journalisées `issue_ignoree`.

**L'état du corps** (lot S2a, 27/11, spec-S2 §2) : le sélecteur est le SEUL écrivain de
`corps/etat`. Il rassemble les faits (`route_state`, `corps_sur/etat`, `rehearsal/state` et son
arrêt vocal, genre du verrou, cause de la reprise armée, dernier geste, tableau des objets) ; la
règle — priorité corps sûr > verrou de David > geste en cours > reprise > hors séance > en
route — et la phrase sont dans `theatre_contrats.corps_etat` (pur, textes gravés). Une source
jamais reçue ou illisible : état INCONNU (« Tu ne sais pas où en est ton corps. »). Chaque
changement de `marche` ou de `cause` est une ligne `corps_etat` du journal, dont le `pourquoi`
est la phrase. Corps sûr VERROUILLÉ (ou en démarrage) : un go ou un geste de David est refusé
`corps_sur`, ni relayé ni transmis (un go relayé lèverait l'arrêt de David pour un départ
surprise au réarmement) ; pas en zone ARRET (un pivot pour se dégager doit rester possible).
Hors séance, un ordre de David part toujours (S1, R1/R5) : le sélecteur ne répond jamais
`hors_seance`. Tests : `test/test_corps_etat_jeu.py`.

**Metteur en scène** : plus de mots-clés depuis le lot S1 (`sur_situation`,
l'indication de `mission_state` et `metteur_en_scene.*` supprimés — « fragiles,
sans identifiant ni retour », étude improvisation) ; `jeu/proposition` les
remplace (I3, § Geste composé).

Chaque offre née, personne ou objet, reçoit en ≤ 1 s une ligne de décision :
un choix, ou un « il continue … : » qui dit pourquoi il ne réagit pas.

**Répertoire** : les séquences qui ont une clé `types`, **sauf** celles de `bugs/`
et **sauf toute séquence à piste `wheels`** (A1 n'a pas de corps sûr). Les types
`bonjour` donnent un « accueil » (réponse à une personne) ; `random` et `little
move` donnent une expression spontanée (servie par l'ennui). Depuis le 29/11 (audios de
`random/` retirés, avec leurs 8 séquences), aucune séquence `bonjour` n'est jouable : le pool
« accueil » est absent et le sélecteur ne propose plus d'accueil (regarder et approcher
restent). Les déplacements sont dans `config/deplacements.yaml` ; `reculer` en est
absent, car le régisseur refuse tout `avancer` négatif. Deux séquences du même nom dont
l'une est jouable sont refusées au chargement ; des homonymes sans emploi sont seulement
listés. Une séquence jouable qui porte le nom d'une séquence écartée (`bugs/`, roues, sans `types`)
est refusée, avec un avertissement : `animations_node` pourrait jouer l'autre.

**Journal** : les phrases sont écrites pour David (`phrases.py`), par exemple
« il s'ennuie (0,40) → une expression spontanée « little-neck » ». Pulsions et offres
sont photographiées à l'instant du choix. Une ligne sans `pourquoi` n'est jamais
perdue : elle part avec « (absent — bug) » et un compteur.

**Mode dégradé** (`relais.RelaisSeul`) : si le répertoire, les réglages ou le
vocabulaire sont illisibles, `jeu_node` démarre quand même. Il relaie alors
`stop`/`go` (bouche et console) sans aucune initiative et écrit `degrade` au
journal, avec les mêmes règles d'origine : verrou de David seul, `go` de Didier
ignoré, `stop` de Didier relayé sans verrou **ni reprise** (sens sûr : il reste
arrêté jusqu'à un `go` de David). Tout `stop` relayé y coupe aussi la séquence en cours
(`animation` = `false`, après lui), une Route OFF de David aussi : un bug de la page tourne sur ses roues. Après un
« stop » de David et avant son go (ou relancé sous un arrêt posé), ou curseur de vitesse à 0, un bug vu en scène y est
coupé (T194), reconnu au nom de son fichier dans `bugs-joues/` ; un geste composé (`geste-libre`) aussi. Le chemin d'arrêt vocal ne dépend jamais d'un JSON.

Tous les chiffres sont dans `config/reglages.yaml` (« réglage de départ, se
règle au journal »), et **gravés** dans `test/test_reglages.py`.

## Lancer (conteneur sim)

```bash
ros2 launch didier_jeu jeu.launch.py route:=chantiers scenario:=jeu-a1
```

`launch/jeu.launch.py` (lot L5-3, 05/12) inclut la répétition
(`didier_rehearsal/launch/rehearsal.launch.py` : cheminement, relais, régisseur) et
démarre `jeu_node` (respawn) : c'est le **seul** point d'entrée. Le régisseur écoute
toujours `jeu/chat_move` et, de la bouche, le seul `stop` de David (T190 : il arrête même
`jeu_node` mort) ; lancer `rehearsal.launch.py` seul perdrait le `go` et les gestes (`test_aucun_appelant_ne_lance_le_regisseur_sans_le_selecteur`).

Namespace (lot L1b) : `jeu_node` vit sous `/<ROBOT_NAME>/` (défaut `/didier/`),
posé par le launch — ses topics sont `/didier/jeu/intention`, `/didier/jeu/console`…
À la CLI, toujours préfixer (`ros2 topic echo /didier/jeu/journal`).

Le journal est écrit dans `/home/ros2_ws/log/jeu/<horodatage>_<pid>_jeu.jsonl`.
Vérification rejouable : `validate-jeu-a1.sh` (voir `docs/operations.md`).

## Tester

```bash
.venv/bin/python -m pytest packages/didier_jeu/test -q
```

Chaque règle chiffrée est testée avec une valeur écrite en dur, et accompagnée
d'un test de **mutation** : la même scène, rejouée avec le réglage cassé, doit
violer la règle. Les mutations du code faites le 02/11 rougissent toutes (voir
le message du commit).
