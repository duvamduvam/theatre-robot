# Spec S1 — ordres et propositions (25/11/2026, révisée les 25-26/11 : règles R1 à R6)

> **Révision après la relecture adverse (25/11) et la fumée du 26/11** — elle fait foi là où
> le texte d'origine diverge ; détail au §7. R1 : le régisseur n'ignore jamais un `stop`. R2 :
> hors séance, le sélecteur ne prend aucune initiative. R3 : le verrou de David a deux genres
> (console, voix). R4 : un `stop` `didier` suspend l'ordre de David, repris après le silence.
> R5 : tests de la chaîne sélecteur → régisseur. R6 : un ordre de David part au tick, devant
> toute initiative, sans score.

Lot S1 de l'étude d'assainissement (`docs/etudes/etude-assainissement.md` §4 règles 1-2, §5,
§6, réponses de David §8.1, rôles §8 bis). Sim seule (domaine 43). Corrige les problèmes 3, 4,
10, 11 et 13 de la séance du 24/11 (`docs/seances/2026-11-24-seance-sim-a05.md`).

## 0. En une phrase

Chaque demande de marche porte son **origine** : `david` (un ordre) ou `didier` (une
proposition). Seul David pose et lève le verrou ; ce que Didier arrête, il le relance seul
après un silence de 10 à 40 s ; la bouche ne décide plus aucun mouvement en tour spontané.

## 1. Origine d'une demande (contrat `rehearsal/chat_move` et `jeu/chat_move`)

Payload JSON, nouvelle forme pour la marche : `{"cmd": "stop"|"go"|"pause", "origine":
"david"|"didier"}`. Les gestes (`aller_voir`, `tourner`, `avancer`, `tour_de`) gagnent le même
champ `origine`. Les anciennes formes (chaîne `"stop"`, `"go"`, `"pause"`, dict sans
`origine`) restent ACCEPTÉES par les consommateurs, lues comme `origine: "david"` (sens sûr
pour un stop : il verrouille). Constantes gravées dans `didier_rehearsal/contracts.py`
(`CHAT_MOVE_ORIGINES = ("david", "didier")`), documentées à côté de `CHAT_MOVE_TOPIC`.

Qui émet quoi (la bouche, `didier_vision.ai.conversation`) :

| Cas | Émis | Origine |
|---|---|---|
| mot d'arrêt reconnu par le STT (`emergency.py`), écoute normale ou garde | `stop` | `david` |
| tour humain, clé `marche: go`, ou un geste (`avancer`, `aller_voir`…) | `go` / geste | `david` (la bouche transmet ce que David a demandé) |
| tour humain, clé `marche: stop` (le LLM interprète) | `stop` | `didier` (réponse 1 du §8.1 : pas de verrou, il repart seul) |
| tour humain, clé `marche: pause` (« regarde ça ») | `pause` | `david` |
| **tour spontané** | **rien** : toute clé de marche ou de geste est ignorée et journalisée (« tour spontané : la bouche ne décide aucun mouvement », §8 bis) | — |
| continuation de tâche (`_serve_continuation`, lot M4) | gestes ; `stop` ; `go` **non émis** (R3) | gestes : `david` (la tâche vient de David) ; `stop` : `didier` (le LLM décide) ; pas de `go` : la reprise du sélecteur relance après le geste |

Supprimé : le `stop` permis en tour spontané. Le metteur en scène ne passe plus jamais par un
mouvement ; les initiatives restent celles du sélecteur (lubies) jusqu'à S4.

## 2. Le sélecteur (`didier_jeu`)

**Verrou de David seul.** `relais.Verrou` perd ses deux sources : un booléen (ou un objet
équivalent) posé par un `stop` d'origine `david` (bouche ou console), levé par un `go`
d'origine `david` (console ou tour humain) — *à deux genres depuis R3 (§7) : console ou
voix*. Un `stop` d'origine `didier` ne verrouille jamais.
Un `go` d'origine `didier` n'existe pas en S1 (la bouche n'en émet plus) ; s'il arrive, il est
ignoré et journalisé.

**Un ordre n'est refusé que pour trois raisons**, renvoyées sur `chat_move_reply` comme
aujourd'hui : `arrete` (verrou de David posé, pour un geste autre que `go`), sécurité (corps
sûr : déjà dit par le régisseur/route_driver), impossible (`pas_ici`, `hors_atteinte`,
`inconnu` : objet absent ou trop loin). `fatigue`, `trop_tot`, `pas_retenu`, `ignore` ne
s'appliquent PLUS à une demande d'origine `david` : elle part tout de suite (elle reste une
« ordre en cours » pour le score, qui ne l'interrompt pas). Les codes restent dans le contrat
s'ils servent encore aux propositions. Les refus « qui donnent du jeu » (§8.1, réponse 2 :
dits, jamais sur un stop, la deuxième demande passe) ne sont PAS dans S1 : ils reviennent avec
le régisseur LLM (S4), seul à pouvoir les dire. À noter dans le code et dans la PR.

**Une seule reprise.** Les trois minuteries (`reprise.apres_geste_s` 10 s, `reprise.
apres_regard_s` 6 s, `reprise.delai_s` 90 s) deviennent une règle : après un arrêt décidé par
Didier (lubie, `stop` d'origine `didier`, fin de pause-regard, fin de geste), il repart seul
après `D` secondes de SILENCE, `D` tiré au moment de l'arrêt dans `[reprise.min_s,
reprise.max_s]` = `[10, 40]` (réglages ; tirage par le générateur aléatoire déjà semé du
sélecteur, journalisé : « il repartira après 23 s de silence »). Une parole de quelqu'un remet
le compte de silence à zéro (règle du 02/11 gardée), sans retirer le tirage. Arrêt posé par
David : jamais de reprise seule (règle du 31/10). Route OFF / fader : inchangé (traité comme
David). Supprimer les réglages devenus morts, et le code des trois chemins de reprise au profit
d'un seul.

**Mots-clés du metteur en scène supprimés** : `Selecteur.sur_situation`, le chemin
`sur_mission` → `indication`, le réglage `metteur_en_scene.mots_cles` et leurs abonnements dans
`jeu_node` s'ils ne servent qu'à ça (étude improvisation : « fragile, sans identifiant ni
retour »).

**Mode dégradé (`RelaisSeul`)** : mêmes règles d'origine (verrou de David seul ; stop `didier`
relayé sans verrou ni reprise : sens sûr, il reste arrêté jusqu'à un go de David).

`jeu/chat_move` (sélecteur → régisseur) porte l'origine de la demande d'où vient l'ordre ; les
reprises et lubies du sélecteur sont `didier`.

## 3. Le régisseur (`didier_rehearsal/director.py`, `VoiceMove`)

**Origine et séance (remplacé par R1, §7)** : le régisseur n'ignore JAMAIS un `stop`, séance
ou non, quelle que soit l'origine ; il retient l'origine de l'arrêt vocal en cours : un `go`
`didier` ne lève qu'un arrêt `didier`, un `go` `david` lève tout. Hors séance, il refuse
seulement les GESTES d'origine `didier` (réponse `hors_seance`) — c'est le sélecteur qui, hors
séance, ne lance aucune initiative (R2). La fin de séance et l'abort GARDENT l'arrêt vocal (le
`go` de David qui suit rend la vitesse retenue). (Le « dire avec humeur » est le lot S2,
`seance_non_lancee`.)

**Lubies du scénario coupées quand le jeu tourne** : avec `jeu:=true`, les pannes de type
`lubie` du scénario ne partent pas (`fault_skip`, raison `jeu`), un seul mécanisme de lubies
reste : celui du sélecteur. `jeu:=false` : inchangé (la fumée `validate-rehearsal-chantiers.sh`
tourne en `jeu:=false` et doit rester verte, à vérifier).
*Amendé par L5-3 (05/12)* : `jeu:=false` n'existe plus, le sélecteur tourne toujours ; les lubies
du scénario sont donc toujours sautées, et V-R3 (qui les vérifiait) est à reprendre
(`docs/tickets.md`, T55).
*Amendé par L5-3b (05/12, T55, décidé le 05/12)* : les lubies écrites du scénario sont
**supprimées** avec leur code (type `lubie`, déclencheur `t: poi`, paramètre `jeu`, saut
`fault_skip` raison `jeu`) ; le sélecteur est le seul à produire des écarts. Le point 8 des
vérifications ci-dessous n'a plus d'objet. Pour l'instant : un écart précis imposé à un endroit
précis (mise en scène) serait donné au sélecteur, pas au régisseur.

## 4. Ce qui ne bouge pas

Corps sûr, route_driver, mux, bornes ; le chemin d'arrêt d'urgence de la bouche (mot d'arrêt →
`stop` AVANT le LLM, interruption de la voix) garde sa priorité et son ordre ; un `stop` reste
toujours relayé et appliqué quel que soit le verrou, la séance ou l'origine (un arrêt n'est
jamais refusé, R1 : plus d'exception). Aucun topic de mouvement publié sur le vrai robot (domaine 42) : tout cela reste derrière
`CHAT_MOUVEMENT` et le régisseur, sim seule.

## 5. Tests exigés (valeurs gravées, pas recalculées)

1. « Un ordre de David n'est jamais annulé par la bouche » : verrou posé par `stop` `david`
   → un `stop`/`go` `didier` ne le lève pas ; un `stop` `didier` pendant un geste `david`
   ARRÊTE le corps, sans verrou, et SUSPEND l'ordre : à la reprise (D s de silence), le geste
   de David est ré-émis (origine `david`) — R4 ; un `stop` `david` entre-temps annule tout.
2. « Ce que Didier arrête, il le relance » : `stop` `didier` → aucune reprise avant `D` s de
   silence, `go` émis à `D` (graine fixée → `D` gravé) ; une parole remet le silence à zéro.
3. `stop` `david` → aucune reprise, jamais, jusqu'au `go` `david`.
4. Ordre `david` jamais refusé pour fatigue/trop_tot/pas_retenu (pulsions poussées au maximum).
5. Tour spontané : aucune émission sur `on_move`, quelles que soient les clés.
6. Mot d'arrêt : `stop` `david` émis avant tout appel LLM (test existant, origine ajoutée).
7. Régisseur hors séance : `didier` ignoré (stop et go), `david` appliqué (stop et go).
8. `jeu:=true` : lubies du scénario en `fault_skip` raison `jeu`. *(Sans objet depuis L5-3b :
   lubies du scénario supprimées.)*
9. Anciennes formes (chaîne `"stop"`) lues comme `david`.

Épreuves sim à réécrire si elles testent l'ancien comportement : `validate-jeu-a1.sh`,
`validate-conversation.sh` (A1 et CONV), au moins sur les cas ci-dessus. `bash -n`.

## 6. Ce que ça supprime

Relais « sans arbitrage » de la bouche ; verrou à deux sources ; `stop` en tour spontané ; refus
muets opposés à un ordre ; trois minuteries de reprise ; lubies en double ; mots-clés du metteur
en scène ; asymétrie `hors_seance`. Documentation à mettre à jour dans le même lot :
`docs/spec-A1-selecteur-de-jeu.md` (renvoi vers cette spec là où elle est dépassée),
`docs/chantiers.md`, README des packages touchés, étude §6 (S1 : fait).

## 7. Révision des 25-26/11 (relecture adverse Fable, fumée du 26/11) — FAIT FOI

| Règle | Contenu | Où, et test qui la couvre |
|---|---|---|
| **R1** (B1, B3, M2) | Le régisseur n'ignore jamais un `stop`. Il retient l'origine de l'arrêt vocal : un `go` `didier` ne lève qu'un arrêt `didier` (`arret_de_david` sinon), un `go` `david` lève tout. Hors séance, seuls les GESTES `didier` sont refusés (`hors_seance` ; sous un arrêt de David aussi : `arret_de_david`). Fin de séance et abort GARDENT l'arrêt vocal. | `director.VoiceMove` (`hold_origine`, `geste_refuse`, `fin_de_seance`) ; `test_director.py::test_s1_7_*`, `test_s1_m2_*`, `test_director_node.py::test_s1_m2_stop_en_seance_fin_de_seance_go_de_david_il_repart`, `test_s1_geste_de_didier_refuse_hors_seance_celui_de_david_passe` |
| **R2** | Hors séance (ou état inconnu), le sélecteur ne prend aucune initiative : ni lubie, ni approche de son initiative (« joue avec » reste permis), ni reprise d'un arrêt qu'il n'a pas posé (la fin d'un geste de David). Il lit `rehearsal/state` (latché). La reprise d'un arrêt qu'il a posé (pause, stop `didier` relayé) reste permise. | `Selecteur.sur_seance`, `jeu_node` ; `test_ordres_propositions.py::test_r2_*` |
| **R3** (B2) | Verrou de David à deux genres — trois depuis la seconde relecture (ci-dessous) : `console` (STOP console), levé seulement par un GO console ; `voix` (mot d'arrêt), levé par un `go` `david` de tour humain ou un GO console. Continuation de tâche : `stop` en `didier`, `go` non émis. (Le prompt de continuation n'invitait à aucun `go` : rien à retirer.) | `Selecteur.verrou`, `RelaisSeul`, `conversation._notify_move` ; `test_go_de_la_bouche_ne_leve_pas_un_stop_de_david`, `test_r3_*`, `test_continuation_avec_*` |
| **R4** (M1) | Un `stop` `didier` pendant un geste de David (aller_voir, tour_de, avancer, tourner) arrête le corps et SUSPEND l'ordre : à la reprise, le geste est ré-émis (`david`), journal « ordre de David suspendu, repris après D s ». Un `stop` `david` entre-temps annule tout. | `Selecteur.relayer_stop`, `_reprise_due` ; `test_1_r4_*` |
| **R5** (M3) | Tests qui enchaînent le sélecteur et le vrai `VoiceMove`, séance on et off : pause-regard (il repart), geste de David hors séance (il part), stop `didier` (appliqué, puis il repart), STOP console puis go de la bouche (le verrou reste), mot d'arrêt puis go de tour humain (il repart) ; garde superviseur de la reprise ; R4 ; R2. | `test_ordres_propositions.py::test_r5_*`, `test_2_r5_la_reprise_attend_le_superviseur` |
| **R6** (fumée du 26/11, A1 T4) | Un ordre de la console (et un ordre `david` de la bouche) passe avant toute initiative (expression, lubie, approche, regard), sans score ni écart minimal entre décisions : il part au prochain tick et interrompt l'initiative en cours. Branche `ordre_macro` de l'arbre, `console.ordre_ttl_s` et gains d'ordres supprimés. | `Selecteur._ordre_console`, `_executer_ordre` ; `test_r6_*` |

Mineurs : une `pause` d'origine inconnue est un `stop` (lu `david`) ; `lire_chat_move` normalise
casse et espaces (`" STOP"` est un stop) ; `pause` émise par le sélecteur en `stop` `didier`
(c'est lui qui la relance, sinon son `go` ne lèverait pas l'arrêt au régisseur) ; codes morts
`fatigue` / `trop_tot` / `ignore` retirés de `move_task`, `gains.bouche` retiré.

### 7 bis. Seconde relecture adverse (26/11, sur e0d29ad5) — FAIT FOI

| Point | Règle | Test |
|---|---|---|
| **Bloquant** (Route OFF puis ON) | route_driver publie la cause `cmd` à chaque `off` et rien au `on` : le verrou « console » posé par R3 restait après OFF/ON (Didier roulait, refusait tout). **Troisième genre `route`** : posé par la Route OFF, levé quand `route_state` revient à `on` APRÈS avoir été vu `off` (l'ancien `on` latché ne lève rien), ou par un GO console ; jamais par un go vocal. Un STOP console posé avant garde son verrou. Les épreuves A1 et CONV ne sont pas « réparées » par un GO. | `test_bloquant_*`, `test_r3_route_off_de_david_verrou_de_la_route_le_go_vocal_ne_le_leve_pas` |
| **Majeur 1** (R4 rejouait un ordre périmé) | Tout NOUVEL ordre de David (console, n'importe lequel, ou geste de la bouche) efface l'ordre suspendu ; `_armer_reprise` qui sort sur R2 efface aussi la reprise précédente et son ordre ; âge maximal `reprise.ordre_suspendu_max_s` = 60 s depuis la suspension (au-delà : « ordre de David abandonné : trop ancien », simple go) ; la ré-émission repasse par `_hors_atteinte` et les contrôles d'un ordre neuf (refus = simple go) ; les gestes RELATIFS (`avancer`, `tourner`) ne sont jamais rejoués (« geste relatif non repris »), seuls `aller_voir` et `tour_de`. | `test_m1_*` |
| **Majeur 2** (M1 pour la console) | Tout engagement d'origine `david` est suspendu (console comprise : son étape en cours) ; un second stop `didier` pendant la suspension garde l'ordre (la reprise est re-tirée, l'ordre et son âge restent). | `test_m2_un_ordre_console_est_suspendu_et_un_second_stop_le_garde` |
| Mineur 1 | Tests ajoutés pour les mutations restées vertes : garde R3 de `RelaisSeul` (test d'origine de la revue A1 rétabli), reprise qui attend la fin d'un déplacement, `self.ordre = None` dans `relayer_stop`, désarmement R2 à la fin de séance, `_ordre_console` avant `_reprise_due`. | `test_relais_seul_go_de_la_bouche_ne_leve_pas_un_stop_de_david`, `test_mineur_*` |
| Mineur 2 (rafale R6) | Un ordre console de déplacement IDENTIQUE (même commande, même cible) reçu moins de `console.rebond_s` = 1 s après le précédent est ignoré (journal `console`, `doublon`) : un double-clic ne nourrit pas la fatigue. | `test_mineur_r6_rafale_*` |
| Mineur 3 (« reviens » pendant un geste) | Le régisseur n'annule une manœuvre que sur un `stop` (il publie `cancel` sur `route_goto`) et ne relance la route sur un `go` qu'une fois l'état sorti de `goto`. « reviens » pendant une manœuvre : le sélecteur envoie `stop` (origine `david`), puis le `go` de David quand `route_state` quitte `goto` (au plus 5 s). Le sélecteur ne publie toujours que des demandes. | `test_mineur_reviens_*` |
| Mineur 4 (respawn de `jeu_node`) | **Limite connue, sens sûr, pas de code** : un `jeu_node` relancé (respawn) perd son verrou, sa reprise et son ordre suspendu ; il relit les topics latchés (`route_state`, `route_state_cause`, `rehearsal/state`). Une cause `cmd` latchée d'une Route OFF ancienne, déjà suivie d'un ON, repose un verrou `route` qui ne tombera qu'à la prochaine Route ON (T261) ou au GO console ; hors séance il ne fait rien de lui-même ; le régisseur garde l'arrêt vocal (M2). Au pire Didier reste arrêté, jamais il ne repart seul. |

### 7 ter. Troisième relecture adverse (26/11, sur a400aa15) — FAIT FOI

**Règle simple de l'ordre suspendu** (remplace le détail du 7 bis, majeur 1) : il est EFFACÉ par
toute action de David, acceptée OU refusée — `chat_move` d'origine `david` (même refusé `pas_ici`,
`arrete`, `sans_superviseur` : effacé avant tout refus), ordre de la console (même refusé ou
doublon), Route ON (retour de `route_state` à `on`) ou Route OFF (cause `cmd`), STOP/GO console,
fin de séance (la reprise devient alors un simple go si elle était permise). Son âge se compte
depuis l'ordre D'ORIGINE, jamais remis à zéro par une ré-émission ou une nouvelle suspension ;
60 s au plus. Gestes relatifs jamais rejoués, ré-émission contrôlée comme un ordre neuf
(inchangé).

**Écart assumé (à valider)** : la relecture demandait d'effacer sur `route_state` on/off. Le
`off` qui suit l'annulation d'une manœuvre par le stop de Didier (`goto` puis `off`) n'est pas une
action de David, et l'effacer rendrait R4 inopérant (aucun ordre ne serait jamais rejoué). La
Route OFF de David est donc lue par sa cause `cmd` (que route_driver publie à chaque `off` par
commande, avant l'état) ; le retour à `on` efface toujours.

| Point | Règle | Test |
|---|---|---|
| M1 | `sur_chat_move_bouche` efface l'ordre suspendu dès qu'une demande d'origine `david` arrive, avant tout refus. | `test_3r_toute_action_de_david_efface_l_ordre_suspendu_meme_refusee[evenement0]` |
| M2 | Retour de la route à `on` et Route OFF (cause `cmd`) effacent ; le `off` d'une annulation, non. | `test_3r_toute_action…[evenement2]`, `test_3r_le_off_d_une_annulation_n_efface_pas_l_ordre_suspendu` |
| m1 | « reviens » pendant un geste demandé envoie toujours le `stop` (puis le `go`), même si la route n'est pas encore `goto`. | `test_3r_m1_reviens_annule_un_geste_meme_avant_goto` |
| m2 | Le `stop` du « reviens » reste `david`. Si son `go` ne part pas (stop de Didier, regard, Route OFF, autre ordre), Didier ne reste jamais sous cet arrêt : la reprise armée part alors en `david` ; sans reprise, un `go` `david` part dès que plus rien ne l'empêche (aucun déplacement, ni verrou ni superviseur absent). Tout `go` ou `stop` de David efface cette dette. | `test_3r_m2_*` |
| m3 | `sur_route_cause` ne remplace jamais un verrou plus fort : seul un verrou absent devient `route`. | `test_3r_m3_la_route_ne_remplace_pas_un_verrou_plus_fort` |
| m4 | Le rebond ne mémorise que les ordres acceptés. | `test_3r_m4_un_ordre_refuse_n_arme_pas_le_rebond` |
| m5 | Âge depuis l'ordre d'origine. | `test_3r_l_age_compte_depuis_l_ordre_d_origine` |

### 7 quater. Le verrou `route` suit l'ordre lui-même (T261, 30/12) — FAIT FOI

`route`, `route_state` et `route_state_cause` sont trois topics : leur ordre d'arrivée n'est pas garanti. OFF, ON, OFF
rapprochés laissaient Didier sans verrou, et un geste pivotait sous la Route OFF.

- **Posé** par le premier lu : la cause `cmd`, ou l'ordre `route` « off ». Mêmes effets (reprise désarmée, lubie annulée,
  bug et geste coupés), jamais au-dessus d'un verrou déjà posé. Pilote de route mort : l'ordre suffit.
- **Levé** quand `route_state` vaut « on » après un état « off » ou un ordre « on » lus depuis la pose, et **jamais** si le
  dernier ordre lu est « off ». L'ordre « on » seul ne lève rien tant que la route ne roule pas. Le GO console lève toujours.
- **Un « go » DIT ne lève jamais une Route OFF** (R3, relecture du 30/12), même quand le verrou posé est celui d'un « stop »
  dit avant elle : refusé, `arrete` / verrou `route`, tant que le dernier ordre lu est « off ». Le verrou `voix` reste. Route
  remise, c'est lui qui tient encore Didier (route « on », vitesse à 0) : un « go » dit, ou le GO console, le lève.
  **Même chose si le « stop » est dit sous la Route OFF** (T276, 31/12) : son verrou `voix` remplace celui de la route, que la
  Route ON aurait levé alors que le régisseur tient encore l'arrêt.
- **Qui publie « off »** : David (page scène, STOP de la régie), et le régisseur qui redit le sien (`_redire_off`). Personne
  d'autre : `test_un_off_sur_route_ne_vient_jamais_de_didier`.
- **Limite, sens sûr** : une cause lue après le « on » qui la suit et son état repose un verrou, Didier roule en refusant
  tout. La Route ON suivante ou le GO console le lève.
- **Mode dégradé** : aucun verrou de route, inchangé ; il lit aussi l'ordre « on », et la cause ne lui dit plus l'état de la route.

Tests : `test_verrou_route.py`, tous les ordres d'arrivée ; `test_boucle_route.py`, sélecteur, régisseur et pilote en boucle fermée.

### 7 quinquies. Rien ne roule sans suivi (seconde relecture de L4c, 30/12) — FAIT FOI

**Aucun déplacement ne roule sans que le sélecteur le suive.** Il retient chaque ordre parti au régisseur jusqu'à son refus ou
son issue (`manoeuvre.Ordres`). Un « stop » suit les ordres sur le même topic : il les couvre tous, même lus après lui.

- **Le dernier ordre parti n'est plus l'engagement en cours** (abandonné, ou remplacé par un ordre refusé) : « stop » `didier`
  au tick suivant (0,1 s). Un ordre de David suivi a remplacé celui d'avant, ou le remplacera : jamais de « stop ».
- **Demande sans réponse** (3 s) : « stop » aussi, le régisseur la lira peut-être encore. Avant, il était dit immobile. Arrêtée
  et toujours sans réponse 10 s après son départ (`PERDU_S`), elle est oubliée : elle prenait la réponse du même ordre redit plus
  tard. Redit avant : T273.
- **Ensuite** : sa reprise, si le déplacement arrêté était de son initiative ou de la bouche. Impro éteinte ou verrou de David : il
  reste là, jusqu'au go.
- **« Va là » de la console** : arrivé, refusé ou ignoré, David relance. Resté **sans réponse**, il a une reprise, parce que ce
  « stop » arrête alors sa route, ou le go donné par David entre-temps. Jamais en plein autre « va là » (un « va là » n'est pas un
  go), ni impro éteinte, ni sous un verrou, ni s'il attendait déjà un go, ni loin de sa route (objet par étapes).
- **Pilote de route mort en plein trajet** (T160, T275) : ce trajet, et l'ordre accepté pendant qu'il était mort, sont abandonnés.
  Aucune reprise : David relance.
- **L'issue de l'ordre remplacé ne clôt jamais le neuf.** Elle va au plus ancien ordre accepté de ce nom, et ferme aussi tous ceux
  d'avant : le pilote n'a qu'une manœuvre à la fois. Lue avant l'accord du sien, elle l'attend, et n'est appliquée que si
  l'accord porte son nom (31/12). Même objet redemandé pendant qu'il y
  va, une ou plusieurs fois : le pilote continue, une issue pour tous.
- **Manœuvre qu'aucun ordre n'explique** depuis plus de 1 s (`INCONNU_S` ; sélecteur relancé pendant un trajet, T270) : un seul
  « stop » `didier`, sans reprise, le go de David relance. Il coupe peut-être un ordre de David : sens sûr. Tous les `route_goto`
  viennent de demandes du sélecteur ; une halte, sans ordre retenu, ne dure qu'un tick du pilote.
- **Superviseur exigé, disparu pendant un déplacement** (31/12), pivot de lubie et « reviens » en attente compris : un « stop » de
  David, un seul (`_superviseur_perdu`). Le retour de la page ne relance rien.
- **« Ignore » pendant le pivot de sa lubie** (31/12) : « stop » `didier`, sans reprise. Ce pivot survit à son engagement, le suivi ne
  l'arrêtait pas.
- **« Attend un go »** (T264, `_attend_un_go`) : route « on », tenu par un « stop » sans reprise. Ni « regarde », ni
  `s_arreter`, ni lubie, ni trajet proposé, ni « va là » sans réponse n'arment alors une reprise. Un « stop » compte dès qu'il part.
- **Halte lue trop tard** : jugée quand l'état de la route arrive. « arrived » rend la reprise ; « on » qui dure, rien.
- **« Stop » compris par la bouche** : même garde (T268).
- **Limites** : T273, T276 à T278 (`docs/tickets.md`).

Tests : `test_boucle_trajet.py`, en boucle fermée, avec une suite au hasard.
| Fin de séance | Efface l'ordre suspendu. | `test_3r_toute_action…[evenement3]` |
