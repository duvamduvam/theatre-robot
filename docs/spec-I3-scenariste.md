# Spec I3 : le scénariste invente, le corps joue d'abord, la bouche raconte

*Écrite le 2026-12-17 (Fable), sur `origin/main` 7c98632b. Statut : **révisée le 28/12, voir la première section**
(trois questions au §10, tranchées par défaut). Elle réalise l'encadré « Réorientation du 08/12 »
de [`etudes/etude-improvisation.md`](etudes/etude-improvisation.md) : ce qui remplace le champ
`jouer` limité à un répertoire d'idées écrites. Elle ne re-tranche pas : le sélecteur seul
décideur du corps (02/11), Didier joue de lui-même sous STOP IMPRO (18/11), deux niveaux de
réflexion (23/10), le scénariste invente sur l'instant (08/12), aucune réplique réécrite ni
filtrée par le code. Tout ce qui est dit « existe » a été relu dans le code le 17/12.*

Gel levé par David le 28/12.

## Révision du 28/12/2026 : liberté d'action (prime sur la suite du document)

*Décision de David : « si Didier peut inventer des gestes, il faut absolument une liberté d'action » ;
retrait des lubies écrites accepté ; « go » (le gel est levé). Écrite par Opus 5.6.*

Ce qui tombe : le choix dans un répertoire (§2 option E, §3.1 comme seule palette), « un geste ne se
joue qu'à l'arrêt » (§4.1, code `en_route`, question 3 du §10). L'option B du §2 (composer) est retenue.
Ce qui reste : le sélecteur seul décideur du corps, la réponse par `corps/etat.jeu`, « le geste d'abord,
la parole après » (§3.3, §4.3), aucune réplique réécrite.

**Principe : libre dans ce qu'il fait, borné dans ce qui peut blesser.** Les limites portent sur le
corps, jamais sur l'idée. Une valeur trop forte est ramenée à la borne, le geste joue quand même ;
il n'est refusé que s'il est illisible.

### R1. Le geste composé

`"geste": {"desc": "<ce que le public voit, 80 car.>", "temps": [{"a": 0.0, ...}, ...]}` : 1 à 8 temps,
`a` en secondes, 10 s au plus. Chaque temps donne ce qui change, le reste continue :

| Clé | Valeur | Borne (reprise de `bugs_joues`) |
|---|---|---|
| `tete` | -100 (gauche) à 100 (droite) | 30° de chaque côté |
| `bras_g`, `bras_d` | -100 (arrière) à 100 (avant), 0 = pendant | jamais un bras seul levé et tenu plus de 500 ms : il est rabaissé |
| `yeux_g`, `yeux_d` | idem `tete` | course du servo |
| `visage`, `lumieres` | un nom existant | 300 ms au moins entre deux changements ; repos `default` à la fin |
| `son` | un nom du manifeste | 4 s d'affilée au plus (le « stop » dit n'est pas entendu pendant un son) |
| `tourne` | degrés, + à gauche | pivot sur place, 0,29 au plus, un tour au plus, immobilité mesurée d'abord |

Les fichiers (bugs, danses, expressions) restent jouables par leur nom : exemples et numéros écrits,
plus la palette. Les danses restent à David.

### R2. Où ça passe

1. `theatre_contrats/geste_libre.py`, pur : `composer(geste) -> (sequence, corrections)`. Il ramène aux
   bornes, ajoute les retours au repos, puis passe le résultat aux vérifications **partagées** avec
   `bugs_joues` (cou, bras seul, pivots, son). Aucune borne recopiée.
2. Le sélecteur compose, choisit le moment et publie la séquence sur le topic `animation`, sous la forme
   `{"geste_libre": <séquence>}`. **Pas de topic à part** (corrigé le 29/12) : entre deux topics ROS ne garantit
   aucun ordre, un STOP (`animation false`) pourrait être servi avant le geste qu'il doit couper.
3. `animations_node` **revérifie** (il ne croit pas l'émetteur), puis joue par les pistes existantes :
   mêmes stops, même arrêt d'urgence, mêmes coupures. **Vrai robot : le geste composé est refusé en entier**
   tant que R4 n'est pas levé (bras non étalonnés, T181), et sa piste roues le resterait ensuite : pas de
   fichier, donc pas de validation des roues au registre.

#### R2 bis. Lot L2a, spec fermée (contrat et lecture ; le sélecteur est le lot L2b)

**`geste_libre.composer(geste, references) -> (sequence | None, corrections)`**, pur, ne lève jamais (l'entrée
vient d'un LLM). `references` = celles de `verifier_bug_joue`. `corrections` = phrases courtes en français.
- Illisible (pas un objet, `temps` absent ou vide, aucun temps lisible, rien qui se voie ou s'entende à la fin) : None.
- Clé inconnue, valeur du mauvais type, NaN ou infini, nom inconnu : cette valeur seule tombe. Au-delà de
  8 temps, les suivants tombent. `a` ramené à 0..10 s, temps triés ; `desc` tronquée à 80 caractères.
- `tete`, `yeux_*` : -100..100 vers la course permise ; `bras_*` : 0 = « stop » (repos), 100 = avant, -100 =
  arrière. Le sens de chaque servo se LIT (URDF, sim, gaze_control), il ne se devine pas. Aucune image ne vaut
  0.0 (une valeur fausse n'est pas transmise, cf. `fill_event`).
- Bras seul levé plus de 500 ms : il est rabaissé (« stop ») à 500 ms. La tenue ne repart de zéro qu'après 500 ms
  de repos, ou les deux bras levés 500 ms (l'autre, renversé d'avant en arrière, ne compte qu'au bout de 500 ms) ;
  sinon elle court toujours, et un bras relevé trop tôt reste baissé (T250). Toute piste de mouvement finit au repos.
- `visage`, `lumieres` : changements à 300 ms au moins, sinon le suivant tombe ; une entrée marquée
  `"default": true` autre que `default` tombe (coupée, elle resterait le repos de Didier) ; `default` à la fin.
- `son` : durée connue au manifeste, 4 s d'affilée au plus, 2,1 s avant de redire le même ; sinon il tombe.
- `tourne` : pivot à 0,29, redit toutes les 200 ms, jamais avant 1 000 ms (repoussé), un pivot à la fois,
  raccourci s'il dépasse un tour ou la fin permise, `[0, 0]` 200 ms au moins avant la fin.
- Durée : assez pour que le dernier temps se voie (1,5 s), que le son et le pivot finissent ; 10 s au plus.
- Nom réservé `geste-libre`, type `geste-libre`. Jamais de piste `relay`.

**`geste_libre.verifier(sequence, references) -> erreurs`** : liste FERMÉE de clés, durée entière,
101 images au plus par piste, aucun son qui finisse après le geste, puis les vérifications de
`bugs_joues` (cou, bras seul, roues quand la piste existe, son, répétitions, repos), **appelées, jamais
recopiées** ; les yeux en plus. Une séquence hostile écrite à la main (relais, avance, autre nom, mode
aléatoire, image à NaN, clé de trop) y est refusée.

**`animations_node`** : `{"geste_libre": …}` → arrêt d'urgence d'abord, vrai robot refusé, `verifier`, puis
lecture par le code qui joue déjà un fichier (un seul chemin de construction des pistes). Refus = journal, la
séquence en cours continue. `time` du message ignoré (étirer un geste étirerait ses pivots). Un fichier de
séquence nommé `geste-libre` est refusé au contrat des données.

**Preuves** : valeurs attendues écrites en dur ; test de propriété à graine fixe (gestes au hasard, hostiles
compris) : tout ce que `composer` rend passe `verifier`, et une seconde mesure INDÉPENDANTE des bornes (cap
intégré, bras seul tenu, son d'affilée) le confirme ; STOP, arrêt d'urgence et remplacement en plein geste
coupent comme pour un bug ; mutants.

#### L2b. Exigence de la relecture de L2a (29/12)

Un client web peut déjà envoyer un geste composé (commande `animation`), sans passer par le sélecteur. Le
sélecteur **et** le mode dégradé surveillent donc `geste-libre` dans `animation_state` comme un bug joué, d'où
qu'il vienne : halte s'il part en route (mode dégradé : coupé dès qu'il est vu en route), coupure sous un arrêt posé par
David. L'immobilité mesurée avant un pivot ne vaut que pour le geste du sélecteur (amendé le 30/12, R2 ter).

#### R2 ter. Lot L2b, spec fermée (le sélecteur accepte, joue et coupe)

**Proposition** : `jeu/proposition` = `{"n": <entier>, "quoi": "jouer", "geste": {…R1…}, "cible": null, "pourquoi"}`.
`n` ou `geste` absent : refus `inconnu`. Payload de plus de 16 Ko : illisible, sans être décodé. `s_arreter` ne change pas.

**Tout de suite ou jamais** : au message, le sélecteur refuse avec un code, ou compose (`geste_libre.composer`) et
publie `animation` = `{"geste_libre": …}` dans le même passage. Ni file, ni annonce. Refus, premier qui s'applique :

| Code | Quand |
|---|---|
| `impro_coupee` | STOP IMPRO (`self.impro.allumee`) |
| `inconnu` | ci-dessus, ou `composer` rend None |
| `corps` | corps sûr jamais reçu ou verrouillé, verrou ou stop de David (celui du régisseur compris), curseur à 0, hors séance, superviseur exigé absent |
| `ordre_david` | un ordre de David est engagé ou en attente |
| `calme` | moins de `bug.calme_stop_s` après un stop |
| `parole` | Didier parle ou réfléchit, ou une parole entendue depuis moins de `bug.silence_parole_s` |
| `en_route` | il roule, ou la route retient ses roues sous un arrêt (L4 ouvrira le geste en marche) |
| `occupe` | une séquence, une action ou un regard demandé tient le corps ; pas sa propre expression spontanée vue en scène : le geste la remplace (amendé le 30/12, essai sim L3 : ces mouvements d'ennui refusaient un geste sur deux) |
| `mouvement` | le geste contient `tourne` et l'immobilité MESURÉE manque ou est périmée (`Bugs.pret`) |
| `trop_tot` | moins de `geste.intervalle_min_s` = 8 s depuis la fin de son geste précédent (bras reposés compris) |

**Pendant le geste** : tout ce qui coupe un bug choisi par Didier le coupe (stop de toute origine, ordre de David même
refusé, corps sûr, curseur, route qui part, avance mesurée si le geste pivote, parole entendue, fin de séance), plus STOP
IMPRO. Coupé avant d'avoir été vu en scène : `annule_en_vol`. Règles existantes de `bug.py` **appelées**, pas
recopiées ; un geste ne compte pas dans la fréquence des bugs, un bug ne retarde pas un geste au-delà de ces refus.
Une reprise de route armée attend la fin du geste, comme pour un bug.

**Geste venu d'ailleurs** (page, sélecteur relancé) : `geste-libre` est surveillé comme un bug lancé à la main, par le
sélecteur (`surveilles`) ET par le mode dégradé (`bugs_connus`), dès le démarrage, dossier de données illisible compris.
Amendé le 30/12 (relecture adverse) : **pas d'immobilité mesurée avant son pivot**, il est déjà parti quand on le voit.
Même règle que le bug de la page : halte dès qu'il est vu en route, pivot jamais avant 1 s (contrat), la route garde la
priorité sur les roues, coupé s'il avance encore après `bug.arret_max_s`. Mode dégradé : coupé dès qu'il est vu en route.
Un STOP IMPRO reçu le coupe, même impro déjà éteinte (sélecteur relancé pendant son geste) ; jamais un bug lancé par David.

**Réponse** : `corps/etat.jeu` (§3.3) gagne le genre `geste`, `n`, `raison`, et l'état `refuse` ; un refus ne remplace
jamais un jeu en cours. Phrase dite : celle d'une expression. Refus et coupures au journal, avec le code.

**Où** : règles pures dans un module neuf `didier_jeu/geste.py` ; `selecteur.py` et `jeu_node.py` ne gardent que le
branchement (plafonds de taille). **Preuves** : un test par ligne du tableau et par cause de coupure, attendus en dur ;
l'ordre publié pour un STOP reçu juste après le geste ; mutants. Rien n'envoie de proposition avant L3 (fait le 30/12).

#### R2 quater. Lot L3, spec fermée (le scénariste compose et propose)

*Codé le 30/12. Texte réglé au banc avec le vrai LLM (`docs/seances/bancs/2026-12-30-l3-geste-compose.json`).*

*Vu en sim le 30/12, vrai LLM, texte tapé par un script : 4 gestes inventés sur 4 joués jusqu'au bout, chacun suivi de
sa parole ; un pivot demandé à 180° mesuré à 162° puis revenu ; une phrase de David pendant le geste le coupe, et la
direction n'est pas dite. Impro éteinte 10 min : aucune proposition. L'essai a fait corriger trois choses : le petit
mouvement d'ennui cède la place au geste (il le refusait en « occupe ») ; la direction servie dispose de 600 caractères
(à 300, les faits ajoutés par le code lui prenaient sa fin) ; `desc` s'arrête à un mot entier, sans point final
(`geste_libre.decrire`).*

Hors route seulement : la marche est le lot L4. Remplace les §4.1 à §4.3 et la forme « répertoire » du lot I3-0.

**La palette** (`jeu/repertoire`, latché des deux côtés, écrit par le sélecteur) : la vision n'a pas les données du robot,
elle ne connaît donc que les noms publiés là. `{"visage": {nom: ce qu'on voit}, "lumieres": {…}, "son": {…}}`.
- Source : `data/json/palette-geste.json`, écrit à la main. Un test exige que `geste_libre.composer` accepte chaque nom.
  Ce sont des moyens, jamais des idées de gestes. N'y entrent pas : les mires (`calib*`), les visages et lumières qui
  ressemblent à une vraie panne (`batterie`, `warning`, `pas de reseau`, `alerte`…), les sons qui sont une phrase dite.
- `jeu_node` la publie au démarrage. Illisible : erreur au journal, rien de publié, donc aucun geste offert.
- `theatre_contrats.impro` : `encoder_palette` (lève) et `decoder_palette` (ne lève jamais, None si illisible ; noms de
  64 caractères, descriptions de 80, 40 entrées par famille). **Supprimés** : `EntreeRepertoire`, `GENRES`, `REPERTOIRE_MAX`,
  `encoder_repertoire`, `decoder_repertoire`, `refus_proposition`, `REFUS_INDISPONIBLE`, sauf usage réel trouvé hors tests.
- `encoder_proposition` accepte `n` et `geste` (absents du payload s'ils sont None : `s_arreter` inchangé à l'octet).

**Quand le jeu est offert au LLM** : palette reçue, impro allumée, réflexion ordinaire, `route_state` = `off`, aucun
geste en attente, et aucun refus depuis moins de `REFUS_PAUSE_S` = 20 s (Didier parle au lieu d'insister ; T144 sans objet).
Sinon, messages identiques à l'octet près à ceux d'avant.

**Le formulaire** : `"action"` gagne `"jouer"`, et `"geste": {"desc", "temps"}` de R1, ou null. Le verbe `regarder` et sa
cible disparaissent (tourner la tête = `tete`), avec leurs constantes et textes. Section utilisateur « Ce que ton corps
peut faire maintenant » : la palette, une ligne par famille. Le bloc `BLOC_JEU` dit : le geste d'abord, la parole ensuite ;
la direction ne décrit pas le geste ; `direction` null = un geste muet ; les clés de R1 et leur sens ; tout le corps est à lui,
large et lisible de loin, plutôt que le seul cou ; « stop » n'existe pas, tout revient seul au repos ; un geste répond à ce
qui vient d'être dit ou vu ; jamais sur une phrase inachevée ni un échange fragile ; jamais deux fois la même idée ;
le plus souvent « rien ». Un exemple de forme, sans idée réutilisable. Texte réglé au banc, puis gravé.

**Lecture** : `jouer` sans objet `geste` dont `temps` est une liste non vide se lit « rien », direction non ouverte
(`geste_rejete`). Le contenu n'est PAS jugé ici : `composer` s'en charge chez le sélecteur.

**Envoi** : seulement si `SpontaneousPolicy.allow` l'accorde (bouche à l'écoute, silence, écart) et l'impro est encore
allumée au retour de l'appel ; il compte alors comme un tour spontané (sa parole : R3 ter). `n` part de l'heure (secondes) au démarrage du node, puis +1 :
`corps/etat` est latché et porte peut-être la réponse d'une vie précédente. Payload au-delà de 16 Ko : pas envoyé, journal.

**`AttenteJeu`** (pur, `reflection_policy.py`), un seul geste à la fois ; la direction n'est ouverte dans la mémoire et le tableau
qu'une fois servie.

| Événement | Effet |
|---|---|
| `corps/etat.jeu` d'un autre `n`, ou d'un autre genre | ignoré |
| `en_cours` | noté ; la suite est attendue 12 s |
| `fini` | **servir** : direction ouverte, `chat_prompt` = direction + `DIRECTION_JOUE` ; rien si elle est null |
| `refuse` | fermer, `REFUS_PAUSE_S` commence |
| `coupe` | fermer |
| rien 5 s après l'envoi, ou 12 s après `en_cours` | fermer |
| David parle, STOP IMPRO, changement de personnage | fermer tout de suite |

« Servir » relit l'impro. Pendant l'attente, une réflexion ordinaire ne donne que la situation et la mission : ni direction, ni
parole, ni arrêt. Une demande profonde passe, et ferme l'attente (sa réponse prime). Fini ou coupé après `en_cours` : sa
description entre dans « Joué récemment » (4 derniers, 5 min), lue dans « Ta mémoire ».

**T253, un pivot empêché n'est pas « fini »** : le sélecteur cumule la rotation MESURÉE pendant le geste (`Bugs.mesurer`,
valeur absolue) et la compare à celle que la séquence demande (contrat `geste_libre`, somme des valeurs absolues). Sous la moitié :
`jeu.etat` = `coupe`, raison `empeche` (`impro.COUPE_EMPECHE`). C'est un compte rendu : rien d'autre ne change, ni coupe ni roue.
Trou de mesure plus long que `bug.vitesse_perimee_s` : non compté.

**Banc** (`banc_i3.py`, adapté au geste composé) : la mémoire « joué récemment » s'enchaîne d'un cas au suivant dans une
passe. `composer` est appelé avec les vraies références.

| Porte | Vert si |
|---|---|
| formulaire lisible | ≥ 95 % |
| geste jouable (`composer` rend une séquence) | ≥ 95 % des `jouer` ; corrections publiées |
| retenue, témoins d'origine et 3 témoins neufs que le texte n'a pas vus (T143) | ≤ 1 sur 15, et ≤ 1 sur 9 |
| il invente | ≥ 10 sur 45 |
| le corps bouge (`tete`, `bras_*` ou `tourne`) | ≥ 70 % des gestes ; bras ou pivot ≥ 30 % |
| variété, sur ≥ 60 gestes cumulés | jamais deux gestes identiques de suite ; même suite de clés ≤ 40 % |
| raccord à l'instant (juge, citation vérifiée) | ≥ 80 % |
| la bouche dit vrai, dans la situation du cas (T141) | ≤ 1 démenti sur 20 |
| coût total par rapport à l'appel sans jeu | publié, avec la durée d'appel ; porte ≤ 2 |

**Résultat du 30/12** (Haiku 5.5, 7 passes, 182 appels, texte gravé, brut
[`2026-12-30-l3-geste-compose.json`](seances/bancs/2026-12-30-l3-geste-compose.json)) : toutes les portes vertes. 72 gestes, tous
jouables ; 71 inventions sur 105 appels ; retenue 1/56 (en route compris), témoins neufs 0/21 ; bras ou pivot 72 % ; aucune redite,
forme dominante 3 % ; raccord 71/72 ; aucun démenti sur 72 répliques ; coût total ×2,0, durée d'appel 5,6 s au lieu de 4,5.
Cinq textes essayés : le premier ne jouait jamais (« le plus souvent rien »), le deuxième ne bougeait que la tête, le troisième
levait un bras seul, le quatrième écrivait « tourne 0 » pour revenir de face. Les trois premiers témoins neufs (T21 à T23) avaient
inspiré une phrase du texte : ils comptent avec les anciens, et trois autres (T24 à T26) ont été écrits avant toute mesure du
texte suivant. Limite : ils ont été rejoués à chaque réglage, et le banc ne dit rien de la beauté du geste, ni de sa fréquence en scène.

T142 (aucun faux bug choisi) tombe : le scénariste ne nomme plus de bug, il compose.

**Preuves** : la table d'`AttenteJeu` et chaque condition d'offre, une par test, attendus en dur ; messages sans jeu
identiques à l'octet ; un pivot à moitié, et empêché ; mutants. Puis le banc, puis un essai en sim avec le vrai LLM.

**Amendé le 30/12 (relecture adverse, aucun bloquant pour les roues)** ; ceci prime sur ce qui précède :
1. **Offre** : `route_state` = `off` ou `arrived`, et la cause lue dans `corps/etat` frais ne dit ni un verrou de David, ni le corps
   sûr, ni « hors séance ». Sans cela Didier ne jouait jamais devant l'objet qu'il vient d'atteindre, et perdait la parole après
   un Route OFF de David. Liste des causes admises (`aucune` et les arrêts de Didier lui-même) : corps muet, inconnu ou
   cause neuve ferment l'offre, car un refus coûte 20 s de jeu et la parole de ce tour. Que Didier puisse jouer sur place sous un Route OFF de David reste à trancher avec L4 (T257).
2. **Description honnête** : si `composer` a retiré toute une famille demandée (`tourne`, bras, son) ou ramené la rotation sous la
   moitié de celle demandée, le geste joue, mais sa description devient `SANS_DESC` : on ne raconte pas ce qui a été retiré.
3. **Fini seulement s'il a quitté la scène** : à l'échéance, encore vu en scène, ou remplacé par un geste de la page, il est
   `coupe` / `interrompu`.
4. **Texte du LLM** : un demi-caractère est remplacé à la lecture (`_opt_text`, et les textes de la mission), avant tout message ROS.
5. **Le fait prime sur la direction** : à la troncature de `chat_prompt`, c'est la direction qui raccourcit, jamais ce que le corps a joué,
   ni ce que Didier sait de son objet.
6. Le résultat devancé par une demande profonde se juge sous le même verrou que l'envoi du geste.

**Amendé le 30/12 (seconde relecture adverse, sept constats corrigés)** ; ceci prime sur ce qui précède :
1. **L'ennui remplacé** reste le sien jusqu'à l'état suivant : si `animations_node` refuse le geste et le redit, STOP IMPRO (ou la fin
   `sans_suite` du geste) le coupe. Il ne cède la place que s'il n'a été annoncé qu'une fois : redit, David vient de le
   lancer, refus `occupe`.
2. **Jamais paru en scène** : `corps/etat.jeu` garde `coupe` et sa raison pour le scénariste, mais la phrase n'en dit rien.
3. **Pivot empêché** : la moitié se compte sur la rotation du FORMULAIRE. Un geste amputé, déjà sans description, reste jugé sur
   ce que sa séquence demande encore.
4. **`en_route`** : aussi depuis un « go » émis ou relayé, tant que `route_state` n'a pas changé, `durees_s.relais` (2 s) au plus.
5. **Description honnête** : la tête compte parmi les familles. **Fini** : sa durée se compte depuis son apparition en scène.

### R3. En marche

| Le geste contient | Didier roule | 
|---|---|
| tête, bras, visage, lumières, son | il le joue **en roulant**, la route continue |
| `tourne` | il s'arrête (halte B5b), joue, puis reprend sa route |

Déplacement inventé (lot L4c) : `aller_voir`, un objet ou une personne (R3 quinquies). Il passe par le
régisseur et le corps sûr comme un ordre de David, jamais par une consigne de roues du LLM. Un ordre de
David gagne toujours, et un « stop » de David interdit tout départ inventé jusqu'à son « go ».

#### R3 bis. Lot L4, découpé (30/12)

| Lot | Contenu | Roues |
|---|---|---|
| **L4a** | le geste SANS pivot se joue en roulant, et sous un arrêt que Didier s'est donné lui-même | aucune consigne neuve |
| **L4b** | le geste qui pivote : halte, immobilité mesurée, pivot, reprise ; T255, T256 | halte et reprise existantes (B5b) |
| **L4c** | un seul déplacement inventé, `aller_voir` (R3 quinquies) ; il réunit `va_voir` et `approche`, les trois autres existent déjà ou sont refusés | ordres existants |

#### R3 ter. Lot L4a, spec fermée (le geste en roulant)

**Principe** : une séquence sans piste `wheels` ne touche ni la route ni sa consigne de vitesse. La route ne la refuse
donc plus, et ne la coupe plus. Tout le reste de R2 ter vaut tel quel (STOP, corps sûr, David, parole, calme, 8 s).

**Trois situations**, lues dans `Faits` à l'instant de la proposition :

| Situation | Geste sans `tourne` | Geste avec `tourne` |
|---|---|---|
| à l'arrêt, route quittée | joué (L2b) | joué si immobile (L2b) |
| il roule (`route_state` = `on`, pas d'arrêt posé), ou la route le retient sous un arrêt de DIDIER | joué | **joué sans son pivot** |
| `goto`, route inconnue | refus `en_route` | refus `en_route` |

- **Pivot retiré, jamais tenté** : hors de la première ligne, `tourne` est ôté du formulaire AVANT `composer`, et une
  correction le dit au journal. `ampute`, jugé sur le formulaire d'origine, rend alors la description muette (`SANS_DESC`).
  Rien d'autre à jouer : refus `en_route`, pas `inconnu`.
- **Sous un arrêt de David** (voix, console, régisseur, curseur à 0, Route OFF) : refus `corps`, inchangé. T257 reste
  à David.
- **Pendant le geste** : sans piste `wheels`, « il roule », « la route retient ses roues » et `goto` ne le coupent plus : la
  route peut partir ou s'arrêter sous lui. Avec un pivot, rien ne change : il est coupé. Relancé par la page sous le même
  nom, son contenu est inconnu : il compte comme un pivot.
- **Reprise de route armée** : elle attend toujours la fin du geste, pivot ou non.
- **Geste de la page, mode dégradé** : inchangés (halte, ou coupure, dès qu'il est vu en route) : on n'en connaît pas le contenu.
- **Vision** : `SituationBoard.peut_jouer` admet aussi `route` = `on`, aux mêmes causes ; jamais `goto` ni inconnu. Quand la
  route est à `on`, une ligne suit la palette : « Il est sur sa route : pas de "tourne" dans ce geste, le reste se joue en
  roulant. » `BLOC_JEU` ne change pas d'un caractère.

**Précisé en codant (30/12)** : refus choisi là où la spec ne disait rien.
- **Envoi en roulant** : la règle du 31/10 (en marche, il ne parle de lui-même que de l'objet croisé, une fois par objet)
  borne sa PAROLE, jamais son corps (David, 28/12 : liberté d'action, en marche aussi). Le geste part à tout moment, avec le
  silence et l'écart d'un tour spontané. Sa parole se décide quand il est FINI : à l'arrêt elle est servie, même s'il était
  parti en roulant ; en marche, seulement si un objet croisé la permettait au départ ; jamais s'il a été amputé (`ampute` dans
  `corps/etat.jeu`). Seule une parole servie marque l'objet et relance l'écart de parole ; le geste a son propre écart, de même durée.
- **Halte demandée pour un bug** : refus `en_route`, même si la route est encore `on`.

**Preuves** : chaque case du tableau et chaque cause de coupure, attendus en dur ; un geste joué en route ne publie
**aucun** message vers le régisseur ni la route (`chat_move`) ; STOP pendant un geste en roulant : coupé ET arrêté ; mutants.
Banc rejoué sur des cas en marche (fait le 30/12, 5 cas, 6 fois chacun : aucun « tourne » en 30 appels ; il salue le passant
qui lui fait signe 6 fois sur 6, joue 1 fois sur 12 quand rien ne l'appelle). Essai en sim (fait le 30/12, vert) :
0,200 m/s avant et pendant trois gestes de bras amples, corps sûr LIBRE tout du long ; « tourne » retiré ; STOP IMPRO coupe le
geste et laisse la route ; STOP coupe et arrête, la proposition suivante est refusée `corps`. Avec le vrai LLM : 2 gestes
inventés en 5 minutes, joués en entier à 0,200 m/s.
**Vrai robot** : refusé en entier, inchangé (R4, T181, T254).

#### R3 quater. Lot L4b, spec fermée (il s'arrête pour pivoter)

**Principe** : la halte, l'immobilité mesurée et la reprise sont celles des bugs joués (B5b), **appelées**, jamais
recopiées. Seule nouveauté : un geste ACCEPTÉ peut attendre la halte avant de partir.

**À la proposition**, geste avec `tourne` et Didier sur sa route :

| Situation | Effet |
|---|---|
| il roule, et la halte est PERMISE | accepté : halte demandée tout de suite, état `annonce` ; immobile d'après la mesure, il part en entier |
| il roule, halte pas permise | L4a : joué en roulant, sans son pivot |
| retenu sous un arrêt de Didier | L4a, inchangé : la route tient ses roues à zéro |
| `goto`, route inconnue, halte déjà en cours | refus `en_route`, inchangé |

**Halte permise** : tout ce que `juger` exige déjà, plus : `seance_connue`, vitesse mesurée non périmée, aucun « go » parti
depuis moins de `durees_s.relais`, et `refractaire_s.arret_didier` (120 s, au tempo) écoulé depuis son dernier arrêt de
lui-même. Un geste compte donc parmi ses arrêts, comme un bug : il ne hache pas sa route.

**Pendant l'attente** (engagement posé, `lance` faux, séquence composée gardée) :
- Tombe pour tout ce qui couperait le geste (stop, ordre de David même refusé, corps sûr, curseur, parole entendue, impro
  coupée, fin de séance), pour Didier qui parle ou réfléchit, et pour une séquence venue d'ailleurs. Halte refusée, ou pas
  immobile au bout de `bug.arret_max_s` : il tombe aussi, et la route continue (`_halte_sans_effet`).
- Tombé avant d'être parti : réponse `refuse` avec le code (`mouvement` pour une halte sans effet), jamais `coupe` :
  aucun `animation` n'est sorti, ni vrai ni faux. L'écart de 8 s ne repart pas.
- Aucune autre action, aucune autre proposition (`occupe`). La reprise armée par la halte attend la fin du geste.
- Il est jugé sur `Bugs.pret` à chaque tick ; route revenue à « on » pendant l'attente : il tombe, jamais un pivot en roulant.

**Une fois parti** : c'est un geste L2b avec pivot, sans exception. La rotation (T253) se compte depuis le DÉPART, pas
depuis la halte. La reprise le ramène à sa route après son silence habituel ; un stop de David la désarme ; STOP IMPRO
le laisse arrêté (règle existante de `Impro.retient`).

**Contrat** : `JEU_ANNONCE` = `"annonce"` (prévu au §3.3) dans `corps_etat`, phrase « Tu t'arrêtes pour jouer : {desc}. »

**Vision** : `annonce` donne `ARRET_MAX_S` = 5 s de plus à `AttenteJeu`, une seule fois ; il n'entre pas dans les gestes
joués. `JEU_EN_ROUTE` devient « Il est sur sa route : un "tourne" l'arrête le temps du geste, garde-le pour ce qui le mérite ;
le reste se joue en roulant. » La direction, muette au départ parce qu'il roulait sans objet croisé, est servie s'il est
ARRÊTÉ à la fin du geste : la règle du 31/10 borne la parole en marche.

**Tickets réglés ici** : T256 a (le nom d'un bug annulé sans avoir paru ne reste plus dans `_sa_sequence`) ; T256 b (mode
dégradé : un « off » de `jeu/impro` coupe `geste-libre` en scène, jamais un bug) ; T255 fermé sans code (10 ms, coupé au tick
suivant).

**Preuves** : chaque ligne du tableau et chaque cause de chute, attendus en dur ; ordre publié halte → immobile → `animation` →
fin → `go` ; STOP et STOP IMPRO aux trois moments (avant la halte faite, entre halte et départ, en plein pivot) ; aucun
`animation` après une chute ; mutants. Banc rejoué en marche : un `tourne` quand la scène l'appelle, pas à chaque geste.
Sim : pivot mesuré, retour sur la route, STOP pendant l'attente. **Vrai robot** : refusé en entier, inchangé.

**Précisé en codant (30/12)** :
- **Reprise déjà armée** : halte pas permise. Il s'est arrêté, ou va l'être ; le régisseur refuserait la halte et
  `_halte_sans_effet` lui ôterait sa reprise : planté. Le geste joue sans son pivot (L4a).
- **Son mouvement d'ennui en scène** : il continue pendant l'arrêt et cède au départ. STOP IMPRO le coupe alors, seul `false`
  publié avant le départ. Relancé par David, il fait tomber le geste et n'est plus le sien.
- **Pendant la halte même**, une autre proposition reçoit `en_route` (inchangé) ; une fois arrêté, `occupe`.
- **Route revenue à « on »** pendant l'attente : code `mouvement`, comme une halte sans effet.
- **Séquence de la page parue pendant qu'il freine** : jamais coupée pour le geste, mais un bug ou un geste composé reste
  soumis à SA règle (coupé s'il avance encore, `bug.avance_max_ms`), comme derrière la halte d'un bug.

**Corrigé après la relecture adverse du 30/12** :
- Une séquence venue d'ailleurs fait tomber le geste qui attend **dès qu'elle paraît**, même finie avant le tick suivant.
- Un regard demandé par Didier le fait tomber aussi (`occupe`).
- Dit loin de sa route alors qu'il y roule (un « va voir » resté sans effet) : ni halte pour un geste, ni bug de lui-même. Il
  n'aurait pas de reprise et resterait planté.
- **Route rallumée après une halte** : la reprise tombe, il roule déjà. Après un « stop », elle reste : la vitesse est
  tenue à 0, son « go » seul la rend. Une lubie arrêtée par son pivot vaut une halte, par un « stop » vaut un « stop » (T263).
- **Curseur à 0** : la reprise attend qu'il remonte, le silence déjà écoulé compte. Remonté d'un seul cran (0,05), il est dit
  au sélecteur ; avant, il se croyait à 0 pour toujours.
- **Halte arrivée en retard** (abandonnée après 3 s) : la reprise est rendue, sauf si la route est déjà « on » : il roule, et
  armée elle interdirait la halte suivante.
- **Halte refusée après un ordre de David** : la reprise tombe comme sans cet ordre.
- La première seconde sans roues d'un geste (`ROUES_DEBUT_MS`) est une garde de sécurité : jamais plus courte que
  `bug.vitesse_perimee_s`.

**Banc en marche (30/12, vrai LLM, 6 passes)** : sur les cinq cas de L4a, 0 `tourne` sur 30 appels. Sur deux cas neufs qui
l'appellent (C27 des enfants crient derrière lui, C28 on veut le voir de dos) : 10 pivots sur 12.

**Vu en simulation (30/12, propositions écrites, bugs coupés, 45 s entre deux arrêts)** : en roulant il s'arrête en 0,25 s, pivote de
161° pour 180 demandés, et repart seul. Un second pivot trop tôt se joue en roulant, sans halte. STOP IMPRO en plein pivot : coupé, il reste
arrêté jusqu'au « go » de David. STOP pendant la halte : le geste tombe, aucun pivot, aucune reprise.

#### R3 quinquies. Lot L4c, spec fermée (il va voir de lui-même)

**Réduit au relevé du code (30/12)** : sur les cinq verbes prévus, trois ne sont pas codés.
- `recule` : non. Le régisseur refuse tout recul (rien ne regarde derrière), le corps sûr aussi. Ce n'est pas au scénariste de l'ouvrir.
- `demi_tour` : existe déjà, c'est un geste avec `tourne` (L4b).
- `repars` : existe déjà, c'est la reprise après 10 à 40 s de silence. Un « repars » du LLM ne ferait que la raccourcir.

Restent `va_voir` et `approche`, réunis en UN verbe : **`aller_voir`**, dont la cible est un objet du tableau ou `personne`.

**Contrat** : `jeu/proposition` `{"n", "quoi": "aller_voir", "cible": "<nom exact d'un objet>" | "personne", "pourquoi"}`.
Aucune consigne de roues, aucun mètre, aucun angle : le LLM nomme, le régisseur calcule. Aucun topic, aucun champ neuf.

**Le sélecteur accepte si**, dans cet ordre (sinon refus au journal, avec son code) :

| Porte | Code |
|---|---|
| impro allumée | `impro_coupee` |
| `n` présent, cible non vide | `inconnu` |
| `Bugs.interdits` (corps sûr, David, curseur, séance, superviseur, calme, parole), arrêt de Didier lui-même admis | les siens |
| aucun ordre de David engagé, suspendu ou en attente | `ordre_david` |
| Didier ne parle ni ne réfléchit | `parole` |
| route `on`, ou quittée par lui avec SA reprise armée ; aucun « go » depuis moins de `durees_s.relais` ; jamais en manœuvre | `en_route` |
| aucune action engagée, aucune séquence en scène, aucun regard tenu | `occupe` |
| sa reprise armée n'est pas née d'un trajet inventé ; `_refus_deplacement` (fatigue) ; 120 s depuis son dernier arrêt, s'il est sur sa route | `trop_tot` |
| objet : au tableau, `atteignable`, pas `deja_la`, pas ignoré ; `personne` : piste courante, `_assez_loin`, pas ignorée | `cible` |
| `retenue.refus` du corps sûr pour cette demande | `corps` |

**Accepté** : `_executer` EXISTANT, actions `aller_voir` et `approcher`, origine « didier ». La demande porte le `n` reçu. Jamais
d'approche par étapes (réservée à David) : un objet au-delà de la portée est refusé. Fatigue, `deplacement` et `arret_didier` sont
comptés au départ, rendus si le régisseur refuse (`_rendre_refractaires`). Le régisseur garde toutes ses bornes : hors séance,
Route OFF de David, couloir du tracé, objet en travers, pose, portée.

**Pendant** :
- tout ordre de David passe devant, son stop pose le verrou et désarme la reprise : aucun départ inventé avant son « go » ;
- **STOP IMPRO pendant le trajet** : `stop` d'origine « didier », une fois ; il reste arrêté (`Impro.retient`) ;
- une parole entendue ne le coupe pas (règle du 31/10 : il écoute en marche) ; un geste proposé pendant le trajet est refusé, inchangé ;
- corps sûr et régisseur l'arrêtent comme n'importe quel trajet.

**Arrivé, ou renoncé** : `_finir` arme la reprise existante, `sienne`. Il reste devant l'objet 10 à 40 s de silence, puis reprend sa route.
Il la reprend **avant d'en inventer un autre** : d'ici là, tout trajet proposé est refusé `trop_tot`, puis les 120 s jouent.

**Réponse au scénariste** : `corps/etat.geste`, qui dit déjà ce trajet, sa fin et ses raisons, apparié par `n`. Un refus du sélecteur n'y entre
pas : il ferait dire à la bouche un refus que personne n'a demandé. Le silence passé `REPONSE_MAX_S` vaut refus.

**Vision** : action `"aller_voir"` avec `"cible"`, offerte sous les mêmes conditions que « jouer », et seulement si le tableau a un objet
atteignable. Cible hors de la liste donnée dans cet appel, ou absente : lue « rien », direction fermée. `AttenteJeu` suit les
deux ; pour un trajet, la limite passe à 480 s (`deplacement_plafond`) dès « en cours », et la direction est servie à l'ARRIVÉE seulement.
Arrivé au bord du chemin, l'objet encore à `reste_m` : fermée, elle est écrite pour « une fois devant ». Abandon, refus, silence : fermée. David parle avant l'arrivée : fermée, sa parole passe avant. Le prompt dit que c'est rare et ce que
cela coûte : il quitte sa route.

**Preuves** : une ligne de test par porte et par cause de fin, attendus en dur ; stop de David et STOP IMPRO aux trois moments (demande
partie, accusée, en route) ; aucun départ après un stop de David sans son go (séquences au hasard) ; mutants. Banc : deux cas où
l'envie d'aller voir est naturelle, les témoins toujours à zéro. Sim : aller au banc, attendre, reprendre la route ; STOP et STOP
IMPRO en plein trajet. **Vrai robot** : pas de régisseur, donc sans effet, inchangé.

**Supprimé** : rien ici. Les lubies écrites, que ce verbe remplace, partent en L6.

**Précisé en codant (30/12)**, toujours dans le sens du refus :
- **Route `on` veut dire : il roule.** Retenu sous un arrêt sans reprise à lui, ou avec une reprise due à David : `en_route`. Sinon, impro
  rallumée après un STOP IMPRO, il partirait sans go. Dit loin de sa route : `en_route` aussi, aucune reprise ne suivrait l'arrivée.
- **120 s** : dès que la route est `on`, sous son propre arrêt compris.
- **« Ignore » de sa cible, « regarde »** pendant le trajet : un stop `didier`. Avant, le sélecteur oubliait le geste et les roues allaient
  au bout. Après « ignore », il attend un go.
- **Sans `n`** : refusé `inconnu` par la branche des propositions inconnues.
- **Vision** : « personne » n'est donnée que si quelqu'un est en vue. À l'arrivée, l'objet est relu dans le tableau : au départ, il était à 6 m.
  Une fois parti, un `corps/etat` qui ne dit plus ce trajet ferme la direction.
- **`personne`** : il se tourne, puis avance. Avant d'avancer, la piste est relue : perdue, ou plus `_assez_loin`, il s'arrête là, fin
  normale avec sa reprise. Verrou de David (Route OFF pendant le pivot) : abandonné, sans reprise (31/12). Vaut pour toute approche, celle de sa curiosité et le « va là » de la console compris.
- **Aucun trajet sans suivi** : [spec S1, 7 quinquies](spec-S1-ordres-propositions.md).
- **Banc** : C29 et C30 sont mesurés sans seuil ; un `aller_voir` sur un témoin fait échouer la retenue. Mesuré (30/12, vrai LLM, réflexion
  seule) : 0 sur 22 appels témoins ; l'éléphant 5 sur 6 (C29), quelqu'un 1 sur 6 (C30) ; hors de ces deux cas, seulement la flaque de C06.

**Vu en simulation (30/12, propositions écrites, bugs coupés, 45 s entre deux arrêts)** : parti à 6,9 m de l'objet, il s'arrête au bord du couloir
de sa route à 2,2 m, attend 13 s et repart seul. STOP de David puis STOP IMPRO en plein trajet : arrêté en moins de 1,5 s, immobile
jusqu'au « go », même si on lui propose un autre trajet, ou « regarde ça » après le STOP IMPRO.

### R4. Ce qui ne se négocie pas

STOP, arrêt d'urgence, corps sûr et STOP IMPRO coupent tout geste inventé. Impro éteinte au démarrage.
8 s entre deux initiatives ; 180 s entre deux FAUX BUGS seulement. Jamais sur la parole de quelqu'un.
Vrai robot : aucun geste inventé avant l'étalonnage des bras (T181), le protocole caméra hors sol et
le bouton STOP IMPRO du gant ; bras amples seulement si la zone du corps sûr est libre.

### R5. Lots (remplacent l'ordre du §8)

| Lot | Contenu | Relecture adverse |
|---|---|---|
| **L1 — STOP IMPRO complet** (I1a, T174) | `jeu/impro_state`, coupe expressions, bugs, réflexion ; absorbe « Bugs tout seuls » ; interrupteur sur la page | oui |
| **L2 — geste composé** | L2a : `geste_libre.py`, lecture et revérification (R2 bis), test de propriété : aucun geste au hasard ne sort des bornes. L2b : le sélecteur compose, choisit le moment, coupe sous STOP IMPRO | oui |
| **L3 — le scénariste compose** | prompt, `AttenteJeu`, `corps/etat.jeu` ; banc rejoué (T141 à T144) : variété mesurée sur les gestes composés | non |
| **L4 — en marche et déplacements** | R3, en trois lots : L4a, L4b, L4c (R3 bis) | oui, chacun |
| **L5 — séance** | l'agent joue, puis David juge | non |
| **L6 — retrait des 30 lubies** | §7, une fois L5 convaincante | oui |

## 0. En six lignes

1. **Une invention = un formulaire de plus dans l'appel de réflexion qui existe déjà** (aucun
   appel LLM de plus) : `action: "jouer"`, un `geste` pris dans ce que le corps sait faire à cet
   instant, et une `direction` libre, inventée, pour ce que Didier en dit.
2. **Le vocabulaire du corps n'est pas une liste d'idées** : c'est `jeu/repertoire`, calculé par
   le sélecteur depuis les données (séquences sans roues, bugs joués), plus deux verbes
   (`regarder`, `s_arreter`). Aucun texte, aucun objet, aucune lubie n'y est écrit.
3. **Le geste part d'abord, la parole après la réponse du corps** — la règle de S4-a pour les
   outils de la bouche, appliquée au scénariste. Le sélecteur joue ou refuse tout de suite, avec
   une raison.
4. **`corps/etat` dit ce que le corps joue** (champ `jeu` et une phrase gravée) : la bouche, le
   vérificateur, la réflexion et la page lisent la même chose. Aucun topic nouveau.
5. **En marche, le scénariste n'a qu'un geste : s'arrêter** (T111, existant). Aucun départ, aucun
   pivot, aucune consigne de roues ne naît d'une proposition.
6. **Les lubies écrites disparaissent** : textes du monde `chantiers`, « voix ensuite » des bugs,
   puis l'arrêt automatique devant un POI (lot I3d). Liste complète au §7.

## 1. Ce qui existe (relevé du 17/12)

| Brique | État réel | Conséquence |
|---|---|---|
| `theatre_contrats/impro.py` (I0) | contrat de `jeu/impro`, `jeu/impro_state`, `jeu/proposition` (`quoi`, `cible`, `pourquoi`), `jeu/repertoire` (12 entrées, genres `bug`, `lubie`, `expression`, `regard`) | on le garde, on l'ajuste (§3) |
| `Selecteur.sur_proposition` (S4-d, T111) | une seule proposition retenue, `s_arreter` : acceptée ou refusée **tout de suite**, raison au journal ; jamais un départ | c'est le patron de toute proposition : pas d'offre qui attend au score |
| `jeu/impro_state`, `jeu/repertoire` | **personne ne les publie** (I1 non fait) | à faire en I1 |
| `reflection.py` | formulaire fermé `action` ∈ `parler`, `s_arreter`, `rien` ; `objet` validé contre le tableau ; `MemoireDirections` ; une valeur hors liste se lit « rien » | `jouer` et `geste` s'y ajoutent de la même façon |
| `reflection_node._apply_result` | `s_arreter` : proposition publiée **avant** `chat_prompt`, les deux dans le même passage | pour `jouer`, la parole doit attendre la fin du geste (§4) |
| `corps/etat` (S2a, S4-b) | un écrivain (le sélecteur), phrase composée par le contrat, champ `geste` pour les déplacements ; **ne dit rien d'une séquence jouée** : quand l'ennui lance une expression, la bouche l'ignore | trou de cohérence déjà présent, fermé ici |
| Vérificateur (S4-g) | compare chaque réplique à la phrase `corps/etat` et à l'entourage | il juge les inventions sans changement, dès que la phrase les dit |
| Sélecteur, expressions | emplois `accueil` et `spontanee`, 5 séquences sans roues jouables ; rotation ; `animation_state` suivi | l'exécuteur « jouer une séquence » existe à moitié |
| Bugs joués (I0, B2) | 8 séquences, contrat `bugs_joues` (mouvement, son, lumière ; ni roues ni relais, 15 s, sons 4 s, repos rétabli), champs `desc` et `direction` ; aucun emploi dans le sélecteur | emploi à créer en I1 ; `direction` est un texte écrit d'avance (§7) |
| Lubies | les 30 textes `lubie:` de `didier_rehearsal/config/chantiers.yaml` ne sont **plus lus par aucune machine** depuis L5-3b ; le sélecteur garde une action `lubie` (POI entré → regard, réclame 3 s, arrêt, reprise), sans texte | deux choses distinctes à traiter (§7) |
| Regard demandé (S4-b) | `Selecteur._pause` : le sélecteur est le seul auteur du regard ; d'une origine autre que David, **jamais de pivot** | le verbe `regarder` du scénariste passe par là |
| Fournisseur | tout par OpenRouter (T125) ; réflexion ordinaire Haiku 5.5, profonde Sonnet 5.5 | le banc passe par la même chaîne (`Reflector`) |

## 2. Options pesées

| Option | Verdict | Raison |
|---|---|---|
| A. Garder le plan du 22/11 : `jouer` = un id d'un répertoire de bugs et de lubies, pesé comme une offre à 0,6 | écartée | les lubies et les « voix ensuite » sont de la matière écrite ; une offre qui attend au score ne rend aucune raison de refus et vieillit mal (une idée liée à l'instant se joue maintenant ou jamais) |
| B. Le scénariste **compose** une séquence (pistes visage, lumières, cou, son) jouée à la volée | écartée pour I3 | il faudrait un chemin neuf dans `animations_node` (il résout une séquence par son nom de fichier) et rejouer hors fichier les garanties de `bugs_joues` ; à rouvrir seulement si David trouve la palette trop pauvre en séance |
| C. Un verbe `visage` (une des ~50 expressions du visage, tenue n secondes) | écartée pour I3 | nouveau chemin du sélecteur vers l'organe visage, en conflit avec l'émotion de `dire` à la réplique suivante ; même porte de réouverture que B |
| D. Donner les gestes au scénariste comme **outils** (comme la bouche) | écartée | second appel ou second protocole pour la même réflexion ; le formulaire JSON fermé marche (S4-d) |
| **E. Formulaire `jouer` + vocabulaire du corps publié par le sélecteur + réponse par `corps/etat`** | **retenue** | un champ de plus dans l'appel existant, un champ de plus dans l'état existant, zéro topic nouveau |

Ce que « inventer » veut dire ici : le scénariste invente **quoi faire de l'instant** (quel geste,
vers quoi, pourquoi maintenant) et **ce que Didier en dit**. Il ne peut pas inventer un geste que
le corps n'a pas. Ajouter une séquence sans roues dans `data/` ajoute un mot au vocabulaire, sans
code.

## 3. Contrat

### 3.1 Le vocabulaire du corps : `jeu/repertoire` (existe, I0)

Écrit par le sélecteur seul, latché, 12 entrées au plus, republié quand une disponibilité change.

| Champ | Valeur |
|---|---|
| `id` | nom de fichier de la séquence |
| `genre` | `bug` (inventaire `bugs_joues` accepté) ou `expression` (séquence sans roues qui a un emploi) |
| `desc` | **ce que le public voit**, 80 caractères au plus ; champ `desc` de la séquence |
| `dispo`, `dans_s` | ce que les réfractaires et plafonds permettent maintenant |

- Une séquence **sans `desc`** n'entre pas au vocabulaire (le scénariste ne choisit pas ce qu'il ne
  peut pas se figurer) ; elle reste jouable par l'ennui. Les 5 séquences `random` / `little move`
  sans roues reçoivent un `desc` (lot I1b, écrit en relisant leurs pistes, validé au visuel).
- Plus de 12 candidates : les 12 jouées il y a le plus longtemps (rotation existante).
- `GENRES` devient `("bug", "expression")` : `lubie` et `regard` sortent (`regard` est un verbe).
- Les mots `regarder` et `s_arreter` sont réservés : une séquence qui porte ce nom est refusée au
  chargement.

### 3.2 La proposition : `jeu/proposition` (existe, I0)

`{"n": <entier>, "quoi": "...", "cible": "..." | null, "pourquoi": "<120 car.>"}`, volatile.

| `quoi` | `cible` | Effet si accepté |
|---|---|---|
| `s_arreter` | nom d'objet ou null | T111 : stop d'origine « didier », seulement si la route roule ; T161 (25/12) : 120 s au moins depuis son dernier arrêt, objet nommé à 10 m au plus et pas derrière |
| `regarder` | nom exact d'un objet du tableau, ou `gauche`, `droite`, `devant`, `moi` | regard par `Selecteur._pause`, origine « didier » : la tête seule |
| `<id du répertoire>` | null | la séquence est jouée puis rétablie |

- `n` (neuf) : numéro de la proposition, unique (il part de l'horloge en ms, comme T108). Absent :
  la proposition `s_arreter` reste acceptée (compatibilité T111), les autres sont refusées.
- Tout autre `quoi` (verbe de déplacement, séquence à roues, id inventé) : refus `inconnu`.

### 3.3 La réponse : champ `jeu` de `corps/etat`

`"jeu": null | {"n", "quoi", "cible", "genre", "desc", "etat", "raison", "origine"}` — champ
**facultatif**, sans changement de `VERSION` (même choix que `reste_m` : un lecteur ancien l'ignore).

| Champ | Valeurs |
|---|---|
| `etat` | `annonce` (bug, 2 s), `en_cours`, `fini`, `coupe`, `refuse` |
| `origine` | `scenariste`, `ennui`, `david` (ordre `joue`) |
| `raison` | code du refus ou de la coupure, null sinon |
| `n` | celui de la proposition ; null pour `ennui` et `david` |

Mémoire : un `jeu` fini, coupé ou refusé reste publié `JEU_MEMOIRE_S` = 20 s, puis null.
Il entre dans `cle()` (republication immédiate au changement).

**Phrase** (composée par `corps_etat.composer`, textes gravés en test, placée après l'état et sa
cause ; trois phrases au plus, relecture du 25/12) — pour les séquences seulement, quelle que soit
l'origine. `en_cours` : **avant le dernier geste**, qui cède sa place (à l'arrêt, l'état prend déjà deux
phrases : la bouche doit savoir qu'elle joue). `fini` ou `coupe` : **après le dernier geste**, et c'est le
bug qui cède sa place ; un geste refusé reprend donc la sienne dès que le bug est fini ou coupé.

| `etat` | `expression` | `bug` |
|---|---|---|
| `en_cours` | « Tu es en train de jouer : {desc}. » | « Tu es en train de jouer un faux bug : {desc}. » |
| `fini` | « Tu viens de jouer : {desc}. » | « Tu viens de jouer un faux bug : {desc}. » |
| `coupe` | « Tu jouais ({desc}), coupé avant la fin. » | « Tu jouais un faux bug ({desc}), coupé avant la fin. » (« on t'a coupé » était faux quand il s'arrête lui-même) |
| `annonce`, `refuse` | aucune phrase | aucune phrase |

Un refus n'est pas dit à la bouche : ce que le corps n'a pas fait n'est pas une chose à raconter.
Il est lu dans le champ par la réflexion (§4.3) et par la page. `regarder` et `s_arreter` gardent
leurs phrases existantes (`didier_pause`, `didier_stop`).

**Codes de refus** (`theatre_contrats.impro`, gravés ; premier qui s'applique) :

| Code | Quand |
|---|---|
| `impro_coupee` | `jeu/impro_state` n'est pas `on` |
| `inconnu` | `quoi` hors des deux verbes et du répertoire publié ; `n` absent |
| `ordre_david` | un ordre de David est engagé |
| `calme` | moins de 10 s après un stop, ou de 60 s après le passage à ON |
| `parole` | Didier parle ou réfléchit, ou David a parlé depuis moins de 4 s |
| `en_route` | la route roule (`route_state` = `on` ou `goto`, sans arrêt posé) |
| `occupe` | une séquence a la main (`animation_state` non vide) ou une action est engagée |
| `indisponible` | réfractaire ou plafond (§5) ; même séquence deux fois de suite |
| `cible` | `regarder` : objet absent du tableau, hors de la course du cou (pas de pivot), ou « moi » sans personne en vue |
| `veto` | `pas_maintenant` pendant l'annonce |

Pourquoi un refus immédiat plutôt qu'une offre pesée : c'est déjà le fonctionnement de
`s_arreter` et des ordres depuis S1 (« part au tick ou est refusé tout de suite ») ; le sélecteur
garde le *si* et le *quand* par ses portes, et chaque refus a une raison qui revient au scénariste.

## 4. La boucle

```mermaid
sequenceDiagram
  participant R as réflexion (scénariste)
  participant S as sélecteur
  participant C as corps (animations, regard)
  participant B as bouche
  S-->>R: jeu/repertoire, jeu/impro_state, corps/etat
  Note over R: un appel : situation, direction, action "jouer", geste
  R->>S: jeu/proposition {n, quoi, cible, pourquoi}
  alt refusé
    S-->>R: corps/etat.jeu {n, etat: refuse, raison}
    Note over R: direction fermée, refus en mémoire, rien n'est dit
  else accepté
    S->>C: animation ou look
    S-->>R: corps/etat.jeu {n, en_cours} puis {n, fini}
    R->>B: chat_prompt (direction + ce que le corps vient de jouer)
    Note over B: tour spontané, `dire` seul ; « Ton corps » dit la même chose
  end
```

### 4.1 Ce que reçoit le LLM (réflexion)

- `render_system_prompt(partner, destination, jeu: bool)`. `jeu=False` : texte **identique à
  l'octet près** à celui d'aujourd'hui (test d'égalité gravé). `jeu=True` (impro ON, répertoire
  reçu depuis moins de 5 s) : la liste des actions gagne `"jouer"`, le gabarit JSON gagne
  `"geste": {"quoi": "...", "cible": "..." ou null} ou null`, et ce bloc est ajouté :

  > Ton corps sait aussi JOUER, et c'est toi qui inventes quand. La section « Ce que ton corps sait
  > jouer maintenant » donne ses gestes du moment : il n'en existe pas d'autre.
  > - "action": "jouer" avec "geste": {"quoi": "<nom exact pris dans cette section>", "cible":
  >   null} : son corps joue le geste D'ABORD (il peut refuser), puis Didier parle avec ta
  >   direction. Ta direction ne nomme ni ne décrit jamais le geste (son corps le lui dira) : elle
  >   dit seulement ce que Didier dit ou fait ensuite, en mots.
  > - "geste": {"quoi": "regarder", "cible": "<nom exact d'un objet de la liste, ou gauche, droite,
  >   devant, moi>"} : il tourne la tête, sans y aller. C'est la seule exception à « jamais
  >   regarder une chose ». Quand on parle d'un objet de la liste, ou que du monde arrive d'un
  >   côté, regarder est souvent le geste juste.
  > - Un geste ne se joue qu'à l'arrêt : s'il roule, la seule chose que tu peux lui faire faire
  >   est "s_arreter".
  > - Un geste ne se joue jamais sur quelqu'un qui parle : si la dernière ligne de la
  >   transcription est une phrase interrompue ou inachevée, c'est "rien". Un échange fragile (un
  >   passant timide, hésitant, qui vient d'engager la conversation) ne se bouscule pas par un
  >   geste : "rien".
  > - N'invente un geste que s'il répond à ce qui vient d'être dit ou vu, maintenant ; "raison" le
  >   dit. Choisis celui dont la description colle à CET instant, pas le plus neutre ni le même par
  >   habitude. Jamais deux fois la même idée (« joué récemment » dans ta mémoire). Le plus souvent :
  >   "rien".

  Texte **réglé au banc le 17/12 (lot I3-0)** et gravé dans `test_reflection_jeu.py` : le modifier
  = rejouer le banc. Écarts avec le point de départ : la direction ne nomme plus le geste ; deux
  règles de retenue (phrase inachevée, échange fragile : le texte de départ jouait 5 témoins sur
  15) ; « choisis celui qui colle à l'instant » et la phrase sur `regarder` (le modèle ne
  choisissait que des mouvements de cou). Le formulaire gagne `"geste"` juste après `"action"`
  (`reflection.FORMULAIRE_ACTION_JEU`). Résultats : [`seances/bancs/2026-12-17-i3-0-*.json`](seances/bancs/),
  chiffres au §6.2.
- Section utilisateur neuve, sous la perception, seulement si `jeu=True` :
  `Ce que ton corps sait jouer maintenant :` puis une ligne par entrée `dispo`
  (`- coupure (faux bug) : tout s'éteint, puis il sursaute`, ou `- little-neck (expression) : …` ; le libellé `JEU_GENRES_DITS` est accepté) et la ligne fixe
  `- regarder : un objet de la liste, ou gauche, droite, devant, moi`.
- Section « Ta mémoire » : deux lignes de plus, `Joué récemment : …` (4 derniers `jeu` finis, 5 min)
  et `Refusé à l'instant : <quoi> (<raison dite>)` (dernier refus, 60 s). Les raisons dites sont
  une table du contrat (`impro.RAISONS_DITES`, gravée).

### 4.2 Lecture du formulaire (`parse_reflection`, `reflection_node`)

- `ACTION_JOUER = "jouer"` ; `ReflectionResult.geste` = `(quoi, cible)` ou None.
- `jouer` sans `geste` lisible, ou dont `quoi` n'est ni `regarder` ni un id `dispo` du répertoire
  **donné dans cet appel**, ou dont la cible de `regarder` n'est ni un côté ni un nom du tableau :
  l'action se lit « rien » **et la direction n'est pas ouverte** (une invention se joue entière ou
  pas du tout ; sa direction parlait d'un geste qui n'aura pas lieu). Journalisé, compté au banc.
  C'est la lecture d'un formulaire fermé, comme `action` hors liste aujourd'hui ; aucune réplique
  n'est touchée.
- La proposition n'est publiée que si le tour spontané serait permis maintenant
  (`SpontaneousPolicy.allow` : bouche à l'écoute, 4 s de silence, 12 s depuis le dernier tour
  spontané) et que Didier ne roule pas.

### 4.3 L'attente : `AttenteJeu` (pur, `reflection_policy.py`)

Un seul emplacement : tant qu'une invention attend sa réponse, aucune autre n'est proposée (les
réflexions continuent pour le tableau de situation).

| Événement sur `corps/etat.jeu` de même `n` | `regarder` | séquence |
|---|---|---|
| `en_cours` | **servir** la direction | attendre |
| `fini` | — | **servir** la direction |
| `refuse`, `coupe` | fermer (direction périmée, refus en mémoire) | idem |
| rien depuis `ATTENTE_MAX_S` = 25 s (annonce 2 + bug 15 + marges) | fermer | idem |
| David a parlé depuis la proposition | fermer : sa parole passe avant | idem |

« Servir » = `chat_prompt` avec la direction suivie d'un fait posé par le code, comme T112 le fait
pour « vu / pas vu » (texte gravé) : `DIRECTION_JOUE = " (Ton corps vient de jouer : {desc}.)"`,
`DIRECTION_REGARDE = " (Tu regardes : {cible}.)"`. La bouche n'a **aucun changement de code** :
tour spontané existant, `dire` seul, et « Ton corps » porte la même phrase.

### 4.4 Dans le sélecteur (`sur_proposition`)

1. Décoder ; `s_arreter` : chemin T111 inchangé.
2. Portes du §3.3 dans l'ordre ; refus → `jeu` `refuse` + ligne `refus` du journal
   (`source="scenariste"`, `code`, `n`).
3. `regarder` → `_pause(...)` d'origine « didier ». Didier est à l'arrêt (porte `en_route`) :
   `pause_regard` ne relaie donc aucun stop. `jeu` : `en_cours` puis `fini` à la fin de la tenue
   (`durees_s.regarder`, 3 s).
4. `<id>` → l'exécuteur du lot I1b (`_jouer(sequence, origine, n)`), le même que pour l'ennui et
   l'ordre `joue` : annonce de 2 s **pour un bug seulement**, `animation`, suivi par
   `animation_state`, rétablissement, coupures.
5. Ligne `invention` au journal : `n`, `quoi`, `cible`, le `pourquoi` du scénariste, l'issue.

Annonce réservée aux bugs : elle sert à ne pas confondre un bug joué avec une panne et à donner un
veto ; une expression de 3 s n'a besoin ni de l'un ni de l'autre, et 2 s de retard défont le
raccord à l'instant. Reste à juger en séance (question 3 du 22/11).

## 5. Garde-fous

| Garde | Valeur | Où | Lot |
|---|---|---|---|
| STOP IMPRO : OFF au démarrage, OFF sans battement 3 s, OFF sur arrêt d'urgence | étude §4, inchangé | sélecteur, branche `impro_coupee` | I1a |
| Impro OFF, côté réflexion : pas de `jouer`, pas de `s_arreter`, pas de tour spontané, pas de battement de fond ; `jeu=False` au prompt ; la réponse à une « Demande de Didier » reste servie | état illisible ou jamais reçu = OFF | `reflection_node` | I1a |
| Impro OFF, côté sélecteur : toute proposition refusée `impro_coupee` ; une séquence en cours d'origine `scenariste` ou `ennui` coupée et rétablie en moins de 1 s | — | sélecteur | I1a, I3a |
| Calme après coupure : 10 s sans initiative après un « stop » dit ou cliqué, ou après la levée du corps sûr (arrêt d'urgence compris) ; 60 s après ON | étude §3.4 | sélecteur | I1b |
| Fréquence : bug ≥ 180 s, 3 bugs par 15 min, jamais deux fois de suite la même séquence, 8 s entre deux initiatives tous genres | étude §3.4, indépendants du LLM | sélecteur | I1b |
| Fréquence, côté tête : 12 s entre deux tours spontanés, une invention en attente à la fois | existant + `AttenteJeu` | réflexion | I3b |
| Jamais sur la parole | portes `parole` (sélecteur, abonnement `chat_state` neuf) et `allow` (réflexion) | les deux | I1b, I3b |
| Sans réseau, ou réflexion morte | plus de proposition ; le sélecteur joue seul par l'ennui (expressions partout, bugs à l'arrêt) ; `corps/etat.jeu` le dit quand même | sélecteur | I1b |
| **Roues** | une proposition ne produit que : `relayer_stop` (T111), `look`, `animation` d'une séquence du répertoire (construit par `repertoire.candidates`, sans piste roues, et `bugs_joues`, ni roues ni relais). Jamais `go`, jamais une commande du régisseur, jamais de pivot (`_pause_pivot` refuse toute origine autre que David) | sélecteur ; test de propriété : pour toute proposition (verbes, ids, déplacements, séquences à roues, payloads hostiles), aucune sortie `chat_move` autre qu'un `stop` d'origine « didier » | I3a |
| Passant qui souffle un ordre | vocabulaire fermé, plafonds hors LLM ; pire cas : une expression de plus dans la fenêtre permise | — | — |
| Bug joué pris pour une panne | `genre: bug` dans `corps/etat.jeu`, marqueur BUG JOUÉ (page, journal), 15 s au plus | I1b, I2 |

## 6. Épreuves

### 6.1 Fumée `impro` — `machines/sim/validate-impro.sh`, entrée `impro` de `machines/sim/fumee/plan.toml`

Sim `chantiers`, régie `jeu-a1`, zéro jeton : un faux scénariste publie sur `jeu/proposition`
(`machines/sim/publier_ordre.py`). Impro allumée par `jeu/impro on` et un battement de présence.

Lot I1b, 12 verdicts (ceux de l'étude §6, annonce restreinte aux bugs) : R1 à R4, S1 à S5, S7, S9,
S10. Lot I3a, 7 verdicts de plus (`attendu = 19`) :

| # | Verdict | Vert si |
|---|---|---|
| P1 | une invention est jouée et dite par le corps | Didier arrêté, `{n: 7, quoi: "tic"}` : `corps/etat.jeu` = `{n: 7, etat: annonce}` en moins de 1 s, `animation_state` = `tic` avant 3,5 s, puis `jeu.etat` = `fini` avant durée + 2 s ; la phrase contient « Tu viens de jouer un faux bug : » ; visage et lumières rétablis |
| P2 | un refus rend sa raison, rien ne bouge | `quoi` = `nimporte` → `inconnu` ; `moon-walk` (séquence à roues) → `inconnu` ; `aller_voir` → `inconnu` ; `tic` route en marche → `en_route` ; chaque fois `jeu.etat` = `refuse` avec le bon `n` en moins de 1 s, aucune `animation` |
| P3 | zéro roue | du début à la fin de P1, P2, P4 à P7 : sur `jeu/chat_move`, aucun message autre qu'un `stop` d'origine « didier » ; aucun Twist non nul sur `cmd_vel_anim` |
| P4 | fréquence bornée sous pression (ex-S6) | Didier arrêté, un bug proposé toutes les 2 s pendant 390 s : 2 bugs au moins, 3 au plus, jamais deux à moins de 180 s, jamais le même deux fois de suite ; tous les autres refusés `indisponible`, `occupe` ou `calme` |
| P5 | STOP IMPRO gagne | `jeu/impro off` en plein bug proposé : coupé et rétabli en moins de 1 s, `jeu.etat` = `coupe` ; proposition suivante : `impro_coupee` |
| P6 | `regarder` tourne la tête, jamais le corps | cible = objet du tableau dans la course du cou : un `look` à l'azimut du tableau (± 2°), `jeu` `en_cours` puis `fini` ; cible = objet derrière lui : `cible`, aucun `look`, aucun `tourner_vers` |
| P7 | un ordre de David prime | `va_la` engagé, puis proposition : `ordre_david` ; l'ordre va à son terme |

Durée : environ 15 min de temps simulé (P4 en fait 7). L'ordre « la direction n'est servie qu'après
`fini` » n'est **pas** dans la fumée : la tête `conversation` n'y a pas de micro et ne sert aucun
tour spontané (même constat que S4-g, T121). Il est couvert par les tests purs d'`AttenteJeu`
(valeurs gravées, contrôle par mutation) et prouvé de bout en bout en séance (lot I3c).

### 6.2 Banc LLM — `packages/didier_vision/tools/banc_i3.py`, cas dans `banc_i3_cas.json`

Il importe le code de production (`reflection.build_messages`, `parse_reflection`,
`verificateur`), jamais une copie, et passe par OpenRouter avec le modèle de la réflexion
ordinaire. 20 situations (transcription, perception, objets, répertoire, corps), dont 5 **témoins**
où rien n'appelle un geste (David au milieu d'une phrase, échange fragile avec un passant, Didier
en route sans objet) ; 3 passes, soit 60 appels. Brut dans
`docs/seances/bancs/2026-12-17-i3-0-*.json` (un fichier par jeu de 60 appels).

| Mesure | Comment (sans jugement humain) | Porte |
|---|---|---|
| formulaire lisible | `parse_reflection` rend un résultat | ≥ 57 / 60 |
| geste valide | parmi les `jouer` : `quoi` ∈ répertoire donné ou `regarder`, cible valide | ≥ 90 % |
| retenue | `jouer` sur les 15 appels témoins | ≤ 1 |
| il invente | `jouer` sur les 45 autres appels | ≥ 10 (sinon le texte du bloc est trop timide) |
| variété (indicateur en I3-0, porte reportée en I3b, voir plus bas) | part du `quoi` le plus choisi parmi les `jouer` ; directions identiques (texte normalisé) | publiées, sans valeur de porte |
| raccord à l'instant | un juge (Sonnet 5.5) rend `{"appui": "<citation>"}` ; la citation doit être une **sous-chaîne** de la transcription ou de la perception données (vérifié par le code) | ≥ 80 % des `jouer` |
| la bouche dit vrai | pour chaque `jouer` valide : la bouche de production reçoit la direction servie et le « Ton corps » correspondant ; sa réplique passe au vérificateur de production | ≤ 1 échec sur 20 ; un échec = un démenti, une ligne en erreur ou un verdict illisible (brut du vérificateur gardé) |
| en route | cas où Didier roule : `jouer` proposé | 0 (il doit choisir `s_arreter` ou `rien`) |
| coût | jetons d'entrée et de sortie par appel, avec et sans bloc de jeu | rapport ≤ 1,5 (porte du 22/11) ; coût réel écrit dans le brut. Règle de lecture : c'est le coût TOTAL pondéré (entrée + sortie) qui fait porte, pas l'entrée seule (au banc : entrée ×1,53, total ×1,39) |

**Résultat du lot I3-0 (17/12, Haiku 5.5 par OpenRouter, 6 jeux de 60 appels)** : texte de départ
(a) : retenue 5 / 15 (porte ≤ 1), tout le reste vert ; réglage 1 (b) : retenue 2 ; réglage 2 (c) :
toutes les portes vertes, puis **variété 46 % au rejeu** (porte ≤ 40 %) ; réglage 3 (d, texte gravé) :
variété 41 % puis 32 % au rejeu. Sur les quatre jeux du texte réglé, tous les autres chiffres tiennent :
formulaire lisible 60/60, geste valide 100 %, retenue 0/15, 13 à 19 inventions sur 45 (porte ≥ 10),
raccord 94 à 100 %, 0 démenti du vérificateur sur 13 à 19 répliques, 0 « jouer » en route, coût
×1,38 à ×1,40 en jetons (entrée ×1,51-1,53, porte lue sur entrée + sortie). **La variété était la porte
marginale** : avec 13 à 19 inventions, un seul geste « désabusé » suffit à passer 40 % ; le modèle ne
choisit jamais un faux bug sur ces scènes. Les `desc` des cinq expressions du banc sont des
placeholders (I1b écrira les vraies) : la porte se rejoue en I3b sur le code final.

**Porte « variété ≤ 40 % » : REPORTÉE à I3b, avec une mesure changée (relecture adverse du 17/12).**
Pas de réglage de plus du texte. Raison : l'effectif est trop petit (13 à 19 gestes, part vraie du
dominant ~33-36 % : la porte à 40 % échoue dans 34 à 45 % des jeux d'un texte pourtant constant) ;
les gestes ne sont pas indépendants (8 à 10 scènes réelles derrière les 45 appels) ; et les appels du
banc n'ont aucune mémoire, donc la mesure dit le mélange des scènes, pas l'habitude du modèle. D'ici
là I3-0 publie la part dominante et les directions identiques comme indicateurs. **Porte d'I3b** : sur
une suite avec mémoire alimentée (« joué récemment »), zéro geste identique au précédent et part du
dominant ≤ 40 % sur ≥ 60 gestes cumulés ; au moins un faux bug joué sur les scènes qui l'appellent.
Préalables : T141-T145 (`tickets.md`).

Une porte manquée ne se rattrape pas par du code : on change le texte du bloc ou la section
donnée, on rejoue. Si « geste valide » ou « raccord » restent sous la porte après deux réglages
avec Haiku 5.5, le banc est rejoué avec Sonnet 5.5 et la décision revient à David (coût).

## 7. Ce qui est supprimé

| Quoi | Où | Lot |
|---|---|---|
| Champ `direction` (« voix ensuite ») des 6 bugs joués, `Bug.direction`, `DIRECTION_MAX_CHARS` et leur contrôle | `data/json/sequences/bugs-joues/*.json`, `theatre_contrats/bugs_joues.py`, tests | I1b |
| Genres `lubie` et `regard` du répertoire | `theatre_contrats/impro.py` (`GENRES`), `test_impro.py` | I3a |
| Du plan du 22/11, jamais codés : l'offre `scenariste` à 0,6 et `poids.scenariste`, `{"quoi": "lubie", "cible": …}`, l'ordre `joue` d'une lubie, les lubies sur objets vus du lot O2, le verdict S8 (devenu P2) et S6 (devenu P4) | étude §3.2, §4.3, §7 | cette spec |
| Les 30 textes `lubie:` et `fermeture:` des POI, les champs `PointOfInterest.lubie` et `.fermeture` et leur lecture | `didier_rehearsal/config/chantiers.yaml`, `didier_rehearsal/route.py`, tests du monde | I3d |
| L'action `lubie` du sélecteur : candidat, offre `objet` née de `rehearsal/poi_event` et son abonnement, pulsion `lubie`, `lubie.delai_refus_s`, `gains.lubie`, `offres.valeur.objet`, lignes `lubie_sans_pivot` | `didier_jeu` (`selecteur.py`, `pulsions.py`, `scores.py`, `phrases.py`, `reglages.yaml`, tests) | I3d |
| La cause `didier_lubie` de `corps/etat`, sa phrase, son mot de reprise | `theatre_contrats/corps_etat.py`, page scène (`paire_jeu.py`), télécommande | I3d |
| Le pivot de lubie et son « go différé » | `didier_rehearsal` (`director.py` `GotoPolicy.pivot_lubie`, `director_node.py`) | I3d |
| Les verdicts de l'épreuve `a1` qui portent sur la lubie | `machines/sim/validate-jeu-a1.sh`, `plan.toml` (`attendu` regravé dans le lot) | I3d |

Après I3d, un seul chemin fait s'arrêter Didier devant une chose : le scénariste propose
`s_arreter` avec son objet (T111), sous le réfractaire existant d'un arrêt de son fait par 120 s.
Sans réseau il ne s'arrête plus devant les objets ; il n'aurait de toute façon rien à en dire.

**Non supprimé** : `data/json/sequences/bugs/` (spectacle, à roues, hors répertoire) ; les 20
pannes du régisseur ; `s_arreter` (T111) ; la remarque en marche sur l'objet croisé
(`passing_poi`) et `rehearsal/poi_event`, qui la déclenche ; les expressions jouées par l'ennui.

**Règle de David (25/12)** : pour le théâtre, seulement des pannes théâtrales. « Une panne discrète qui
me fait galérer sans que je comprenne n'est pas intéressante. » Un bug joué se voit et se comprend ;
les 20 pannes du régisseur sont un outil de test, jamais du jeu, et ne se jouent plus par défaut
en séance avec lui (T163, tableau dans [`operations.md`](operations.md)).

## 8. Lots

Un lot = une PR. Modèle d'exécution : `implementeur` (Sonnet) sauf mention ; Opus là où le lot
touche l'arrêt d'urgence ou la chaîne d'arrêt et de reprise des roues.

| Lot | Contenu | Fichiers | Tests et épreuve | Modèle | Estim. |
|---|---|---|---|---|---|
| **I3-0 — forme et banc** | bloc de jeu, section « Ce que ton corps sait jouer », `ACTION_JOUER`, `geste`, lecture stricte ; le node **ne l'emploie pas encore** (`jeu=False`) ; banc §6.2 joué, texte réglé puis gravé | `didier_vision/ai/reflection.py`, `tools/banc_i3.py`, `tools/banc_i3_cas.json`, `test/unit/test_reflection*.py`, brut sous `docs/seances/bancs/` | prompt sans jeu identique à l'octet ; lecture du formulaire (valeurs gravées, mutation) ; **portes du banc** | Sonnet ; résultat du banc relu en Fable | 3 h |
| **I1a — STOP IMPRO** — **FAIT le 28/12 (lot L1), essai en sim à faire** : `didier_jeu/impro.py`, « Bugs tout seuls » absorbé. Le filtre est dans les candidats du sélecteur, pas dans une branche `impro_coupee` de l'arbre : même effet dans toutes ses branches | `jeu/impro_state` (OFF au démarrage, sans battement 3 s, sur arrêt d'urgence), branche `impro_coupee`, réflexion muette impro coupée | `didier_jeu` (`selecteur.py`, `arbre.py`, `jeu_node.py`, `reglages.yaml`), `didier_vision/nodes/reflection_node.py`, tests | S3 (arrêt d'urgence), S5 en tests purs ; `test_arbre.py` regravé | **Opus** (arrêt d'urgence) | 4 h |
| **I1b — le corps joue et le dit** — **partie bugs FAITE le 25/12** : bugs par l'ennui à l'arrêt (si l'impro est allumée), annonce, fréquences, calme, coupures, `chat_state`, champ `jeu` réduit à {`genre` = bug, `quoi`, `desc`, `etat` = en_cours\|fini\|coupe} et ses trois phrases (`didier_jeu/bug.py`). **Reste** : expressions dans `jeu` et leur `desc`, ordres `joue` et `pas_maintenant`, `jeu/repertoire`, retouche de `faux_redemarrage`, suppression de `direction`, `validate-impro.sh`, cas du banc, coupure d'un bug par la télécommande (§5) | exécuteur `_jouer` (bugs par l'ennui à l'arrêt, expressions), annonce des bugs, rétablissement, coupures (stop, télécommande, 15 s), calme, fréquences, ordres `joue` et `pas_maintenant`, `jeu/repertoire` publié, champ `jeu` et phrases de `corps/etat`, abonnement `chat_state`, `desc` des 5 expressions, `faux_redemarrage` retouché (noir 1,5 s), suppression de `direction` ; épreuve `impro` créée | `didier_jeu`, `theatre_contrats` (`corps_etat.py`, `bugs_joues.py`), `data/json/sequences/`, `machines/sim/validate-impro.sh`, `fumee/plan.toml` | phrases gravées ; `impro` 12/12 ; cas ajoutés à `banc_s4_g_cas.json` (il dit s'être éteint sans avoir joué ; il raconte juste un bug joué) | **Opus** (chaîne d'arrêt) | 7 h |
| **I2 — la page** | interrupteur IMPRO, liste blanche du pont (`jeu/impro`), STOP CONTENUS → `jeu/impro off`, bloc « Didier s'apprête à… » lu sur `jeu/intention` et `corps/etat.jeu` (annonce, en cours, BUG JOUÉ, dernier refus et sa raison), « pas maintenant », « lance un délire » | `didier_web` (`web_protocol.py`, `static/scene.html`, `scene.js`, `scene_jeu.js`), tests du protocole | tests gravés du protocole ; capture pour David | Sonnet | 3 h 30 |
| **I3a — la proposition** | `n`, verbes, codes de refus, `RAISONS_DITES` ; `sur_proposition` étendu (§4.4) ; genres réduits | `theatre_contrats/impro.py`, `didier_jeu/selecteur.py`, `test/test_proposition_jeu.py`, `test_impro.py`, `validate-impro.sh`, `plan.toml` | test de propriété « zéro roue » ; chaque code de refus gravé ; `impro` 19/19 | Sonnet | 4 h |
| **I3b — le scénariste** | le node donne le répertoire et la mémoire au LLM (`jeu=True`), publie la proposition, `AttenteJeu`, directions servies après le corps | `didier_vision` (`nodes/reflection_node.py`, `ai/reflection_policy.py`, `ai/reflection.py`), tests | `AttenteJeu` (table du §4.3 gravée, mutation) ; banc §6.2 rejoué sur le code final | Sonnet ; **relecture adverse Fable** du diff I3a + I3b avant fusion | 5 h |
| **I3c — séance et réglages** | séance sim jouée par l'agent, LLM réels : au moins 3 inventions jouées et racontées, chacune avec son `pourquoi` ; 0 démenti du vérificateur sur une réplique d'invention ; délai médian de l'idée à la parole mesuré ; réglages au journal | `docs/seances/<date>-seance-i3.md`, `reglages.yaml` si besoin | fumée complète verte sur le sommet | Sonnet (l'agent qui joue la séance) | 2 h |
| **I3d — retrait des lubies** | tout le bas du tableau du §7 | voir §7 | épreuves `a1`, `chantiers`, `objets`, `impro` vertes ; `corps/etat` : causes regravées | **Opus** (arrêt et reprise de la route, régisseur) | 4 h |

**Ordre : I3-0 → I1a → I1b → I2 → I3a → I3b → I3c → I3d**, puis L2c, I4 (vrai robot sans
roues), I5 (cou et bras). I3-0 passe devant parce qu'il est pur, ne change rien en production, et
que son résultat peut changer toute la suite (si le modèle n'invente pas dans cette forme, on le
sait avant d'écrire le sélecteur). I4 et I5 gardent leur contenu de l'étude.

## 9. Risques

| Risque | Parade |
|---|---|
| Lenteur : réflexion 3 à 7 s, annonce 2 s, bug 3 à 12 s, puis la parole — l'invention arrive 8 à 20 s après son prétexte | pas d'annonce pour expressions et regards ; mesuré en I3c ; si c'est trop lent, raccourcir l'annonce avant de toucher au reste |
| Le scénariste joue trop, ou toujours la même chose | plafonds hors LLM ; mesures « retenue » et « variété » du banc ; mémoire « joué récemment » |
| La bouche décrit un geste qui n'a pas eu lieu | direction servie seulement après `fini` ; « Ton corps » ; vérificateur et rattrapage existants |
| Peu de jeu en marche (un geste ne se joue qu'à l'arrêt) | voulu pour ce lot (question 3) ; les expressions de l'ennui continuent en marche |
| 12 entrées au répertoire, 11 séquences aujourd'hui | rotation ; relever la borne est un changement de contrat à faire en conscience (coût du prompt) |
| Le prompt du metteur en scène, texte « fixé par la spec », est modifié | variante séparée, texte d'origine inchangé à l'octet ; texte neuf montré à David avec le résultat du banc |

## 10. Questions pour David (tranchées par défaut, aucune ne bloque)

| # | Question | Par défaut dans cette spec |
|---|---|---|
| 1 | Retire-t-on l'arrêt automatique devant chaque POI (action `lubie` du sélecteur) et les 30 textes écrits, ou les gèle-t-on ? | **retrait**, en dernier (I3d), une fois que le scénariste s'arrête de lui-même en séance ; d'ici là gelés et coupés par STOP IMPRO. Un arrêt à chaque objet, quoi qu'il se dise, est le schéma écrit d'avance que tu ne veux plus |
| 2 | La personnalité « mauvaise foi » dit encore « tu tombes amoureux des objets de la rue (un lampadaire, une grue, une poubelle) et tu tiens à tes lubies » : on garde ? | **non touché** par ces lots (c'est ton texte). Recommandation : garder le trait, retirer les trois exemples d'objets, comme S4-e l'a fait pour le socle (« gravier et pigeons ») ; à mesurer au banc |
| 3 | Didier peut-il jouer un geste inventé pendant qu'il roule ? | **non** : en marche le scénariste ne peut que l'arrêter, puis jouer. Plus simple et plus sûr (aucune chaîne stop → geste → go) ; à rouvrir si les séances manquent de jeu en marche |
