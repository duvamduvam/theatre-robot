# Spec T132 — Didier tombe du bord des dalles après « avancer 1 m »

Écrite le 17/12/2026 en lecture seule, sur l'arbre `~/tmp/didier/arbres/seance-synth` (0e5ca72e, à jour avec main).
Séance : `~/tmp/didier/seances-synth/s2-1712`, journaux `~/tmp/didier/sim/seances/2026-12-17_2231/`.

## 0. Résultat en clair

**Le ticket T132 se trompe de cause. Ce n'est pas l'impasse de T90.** Après « avancer 1 m », Didier est à
0,90 m de la porte des Nefs, en zone RALENTI, `pivot_possible: true` : il n'est pas dans la zone où T90 le
plante. Ce qui le plante, c'est le **bord des dalles** : entre le bord du sol (y = 6,00) et la façade
(y = 6,88), le monde `chantiers` a 0,88 m de vide, qu'aucun lidar 2D ne voit. « Avancer 1 m » amène
l'essieu à 0,20 m de ce bord. Au pivot suivant (retour à la route, 188 s), la roue droite passe dans le
vide et Didier reste pendu, penché de 31°. Tout le reste en découle.

Deux défauts à corriger, tous deux dans le régisseur (`didier_rehearsal`), aucun dans le corps sûr :

1. « avancer » n'applique pas la règle du **couloir du tracé** (`COULOIR_M` = 5,0 m), posée le 14/12 pour
   « aller voir » justement contre ce vide (S4-f, relecture B1).
2. Un **pivot d'alignement** d'un « aller voir » qui ne tourne pas n'est jamais déclaré calé : il attend
   les 60 s du délai. D'où « en plein geste » pendant une minute.

Le corps sûr n'a rien empêché pendant cette minute (zone LIBRE, pivot permis) : « empêché » aurait été
faux. Quand il a bloqué pour de bon (377,8 s), l'état l'a dit dans le même dixième de seconde.

## 1. Chaîne causale, preuves

Horloge : tous les journaux sont à l'heure murale ; t du déroulé = horodatage − 1797542101,9.
(La première ligne « CORPS SÛR » du déroulé, à 3,5 s, est un message latché reçu en retard par
l'enregistreur : le corps sûr s'est armé 12,9 s plus tôt, robot.log 1797542092.48.)

Géométrie (sources) :
- dalle du Mail : boîte 76,89 × **12** m centrée en y = 0, donc bord à **y = +6,00**
  (`packages/didier_sim/worlds/chantiers.sdf` l. 70-72 ; l. 26 : « sortir des dalles côté bâtiments =
  chute dans le vide (voulu) ») ;
- Nefs : modèle en (4 ; 2), porte centrée en (15 ; 6,94), épaisse de 0,12 : face à **y = 6,88**, de
  x = 12 à 18 (même fichier l. 353-369) ;
- Didier : roues motrices à x = +0,10, y = ±0,29 ; roue folle à x = −0,45 ; avant de caisse à +0,30
  (`packages/didier_description/urdf/dadou_robot.urdf.xacro` l. 58, 62, 253).

| t (s) | Fait | Preuve |
|---|---|---|
| 135,5 | « aller voir nefs » fini à (13,5 ; 4,7), cap 91°, « arrêté au bord du chemin, encore à 1,9 m » : le couloir a joué | déroulé l. 149-153 ; `rehearsal.log` l. 90-95 |
| 159,2 | « on peut s'approcher » → `avancer 1 m`, accepté sans condition de lieu, ordre `{"forward_m": 1.0}` | déroulé l. 187-193 |
| 162,7 | corps sûr : RALENTI, d_min 1,20 | robot.log 1797542264.54 |
| 170,3 | arrivé, 0,95 m parcourus, pose (13,5 ; 5,7), cap 93°. **d_min 0,90, zone RALENTI, `pivot_possible: true`**. Avant de caisse à y = 6,00 (le bord), essieu à 5,80 | robot.log 1797542269.9 (d_min 0,9, inchangé jusqu'à 188,5 s) ; déroulé l. 202, POSE 173,6 s |
| 188,1 | reprise spontanée (« go », `rejoin`) : la route vise le point du tracé le plus proche, droit derrière lui → pivot sur place par la gauche (`route.py`, `heading_slow_rad` 0,8 : au-delà, v = 0) | `rehearsal.log` l. 146-152 ; POSE 189,0 s cap 105° |
| ≈ 192,4 | d_min saute de 0,70 à 2,15 puis 1,1… 0,65… 1,7 puis **aucun point** (194,1 s). Un lidar à plat aurait vu la porte à 1,05 m (d_min 0,65) pendant tout le pivot | robot.log 1797542294.3 à 1797542296.05 |
| 194,0 | pose (13,6 ; 6,0), cap −155° : roue droite à y = 6,22, roue folle à y = 6,19, **au-delà du bord** | déroulé POSE 194,0 s ; calcul ci-dessous |
| 194,1 → 372,4 | corps sûr : ARME, **LIBRE, d_min nul, pivot possible**, aucun changement d'état pendant 178 s | robot.log : rien entre 1797542296.05 et 1797542474.3 |
| 217,7 → 231,2 | « go » : route `ok`, 13 s, la pose ne bouge pas | déroulé l. 265-281, POSE 220,5 et 230,5 s |
| 231,2 → 291,2 | « va voir la flaque » : accepté, pivot d'alignement (cible à 142° derrière), **0,04 m en 60 s, `timeout`** ; état « en plein geste » | `rehearsal.log` l. 179-195 |
| 372,2 | « va voir le banc » : les roues patinent (1,18 m « parcourus », pose déplacée de 0,2 m, cap −153° → −139°) | `rehearsal.log` l. 226, 243 ; POSE 376,5 et 381,5 s |
| 373,5 → 379,6 | d_min tombe de 8,2 m à 0,35 m en 6 s ; ARRET à 377,8 s, cercle de pivot occupé à 378,6 s | robot.log 1797542474.3 à 1797542480.5 |
| 377,8 | état du corps : `empeche / corps_sur_zone`, **dans le même dixième de seconde** que l'ARRET | déroulé l. 376-377 |
| 389,7 | `corps_sur_coince` (10 s après), puis 9 ordres refusés à juste titre | déroulé l. 383, 414-664 |
| fin | vérité terrain : (13,78 ; 6,21), **roulis 30,8°, tangage −10,3°**, cap −137,5° | `captures/dernier/didier__ground_truth__odom.json` (quaternion −0,015 ; 0,278 ; 0,886 ; −0,370) |

Calculs (rotation de la caisse autour de son centre, cap θ) :
- à (13,5 ; 5,7), cap 93° : roues à y = 5,78 et 5,82, sur la dalle. Un pivot fait tourner les roues à
  0,29 m de l'essieu : à cap 180°, la roue droite est à y = 5,99 (sa bande de 7,5 cm dépasse le bord) ;
  à cap −90°, la roue folle est à y = 6,15. **Depuis ce point, tout demi-tour sort du sol.**
- à (13,6 ; 6,1), cap −153° : roue droite à y = 6,31, roue folle à y = 6,30, roue gauche à 5,80.
- depuis y = 5,0 (limite du couloir) : la roue folle balaie au plus jusqu'à 5,65 + son rayon 0,10 :
  25 cm de dalle restent.

**Pourquoi le pivot T90-a est refusé à 378,6 s.** Parce que le lidar voit un point à 0,35-0,40 m de la
caisse, dans le cercle de pivot (0,70 m autour de l'essieu, `geometrie.rayon_cercle_pivot`). Ce n'est
pas le mur : Didier lui tourne le dos (cap −139°) et le mur est dans le demi-tour masqué
(`masques_deg: [90, 270]`). **Non prouvé** : ce que le lidar penché voit à 0,35 m (hypothèse : le chant
ou le dessus de la dalle). Les journaux n'ont pas le balayage brut.

**Non prouvé non plus** : l'instant exact de la chute. Seule la dernière pose complète est gardée
(l'outil n'écrit que x, y, cap). L'instant ≈ 192 s vient du saut de d_min, de la position des roues et
de l'immobilité qui suit.

**Pourquoi l'état ne dit pas « empêché » de 231 à 291 s.** `empeche` vient du corps sûr
(`didier_jeu/retenue.py`, `corps_etat.cause_zone`) ; or le corps sûr laissait tout passer : en sim,
`angulaire_aveugle_autorise: true` et `duree_max_mouvement_s: 0` (`machines/sim/robot/corps_sur.yaml`).
Le pivot était commandé (0,6 rad/s) et ne tournait pas. `goto.py` ne déclare calé qu'une avance
(`_stalled`, v > 0,1) ou un pivot chiffré (`_turn_stalled`, `TurnOrder` seulement, l. 574) ; en phase
ALIGN il écrit « pivots : aucune consigne linéaire, pas de calage » (l. 561) et sort l. 528 sans
contrôle. Rejoué en mémoire sur le code actuel, pose figée, cible derrière : `timeout` à 60,1 s.

## 2. Correction

### 2.1 Jugement de la piste du ticket

« Refuser ou raccourcir un geste dont l'arrivée tombe dans la zone sans pivot (T90) » : **à ne pas
faire**. La séance ne le justifie pas (pivot possible à l'arrivée), et le corps sûr tient déjà cet
invariant : il coupe l'avance à 0,60 m de la caisse, soit 0,80 m de l'essieu pour un obstacle en face,
au-delà des 0,75 m qui libèrent le cercle. Ajouter une marge au régisseur serait du « au cas où ».

La bonne couche est bien celle des gestes, et c'est le **régisseur** : lui seul a la pose, le tracé et
déjà la règle du couloir. Le jeu n'a ni l'un ni l'autre. **Rien ne change dans `didier_corps_sur`.**

### 2.2 Lot A — « avancer » reste dans le couloir

`decide_forward` reçoit la pose avec cap et le tracé, comme `decide_turn_to` et `arret_aller_voir`.
- Trajet = droite de `metres` m sur le cap courant (ce que fait `goto._forward`).
- Limite = `max(COULOIR_M, distance_au_trace(pose))`, pas `COULOIR_PAS_M` : la règle et la boucle de
  `arret_dans_le_couloir`, sorties dans une aide commune (une seule boucle, pas de copie).
- Trajet entier dans le couloir : inchangé.
- Sinon raccourci au dernier point du couloir : ordre `{"forward_m": permis}`, nom
  `forward_name(permis)` (route_driver nomme l'ordre d'après ce qu'il reçoit), réponse « accepted »
  avec `bord_du_chemin` = mètres non faits.
- Moins de `FORWARD_MIN_M` permis : refus `invalid` / `bord_du_chemin`, aucun ordre (même rang que
  « recul »).
- Cap inconnu (`cap_odometrie` → None) : refus `no_pose`.
- Sans tracé (moins de 2 points) : inchangé, comme `arret_dans_le_couloir`.

Fin de geste dite : « … est fini : tu t'es arrêté au bord du chemin après 0,3 m, il te manquait 0,7 m. »
(variante « avancer » de la phrase `reste_m` de `corps_etat._phrase_geste`). Refus dit : « tu es au bord
du chemin : tu ne vas pas plus loin par là ».

Sur la séance : à 159,2 s, depuis y = 4,7, « avancer 1 m » devient 0,3 m ; Didier s'arrête à y ≈ 5,0,
à 1,9 m de la porte, et le pivot de retour reste sur la dalle.

### 2.3 Lot B — un pivot de goto qui ne tourne pas est calé en 2 s

Dans `GotoManeuver.tick`, toute sortie « ok » passe le même contrôle : avance commandée
(v > `stall_lin_ms`) → `_stalled` (inchangé) ; sinon → `_turn_stalled`. Cela couvre ALIGN, DRIVE quand
l'erreur de cap annule v, l'entrée d'orbite et FACE de tous les ordres. Issue : `aborted` / `stalled`,
zéro franc. Aucun seuil nouveau.

Sur la séance : « va voir la flaque » aurait fini à 233,4 s (« abandonné : tu étais bloqué ») au lieu de
291,2 s. Vaut aussi pour un pivot que le corps sûr coupe (ARRET, cercle occupé).

## 3. Seuils, tests, mutations, suppressions, fichiers

### 3.1 Seuils (aucun nouveau)

| Seuil | Valeur | Source |
|---|---|---|
| `COULOIR_M` | 5,0 m | `didier_rehearsal/decisions_gestes.py` l. 233 |
| `COULOIR_PAS_M` | 0,05 m | idem l. 234 |
| `FORWARD_MIN_M` / `FORWARD_MAX_M` | 0,1 / 5,0 m | `didier_rehearsal/contracts.py` l. 176-177 |
| `forward_tol_m` | 0,05 m | `goto.GotoConfig` |
| `stall_ang_rads`, `stall_turn_rad`, `stall_window_ms` | 0,2 rad/s ; 0,05 rad ; 2000 ms | `goto.GotoConfig` l. 273-277 |
| `stall_lin_ms`, `stall_dist_m` | 0,1 m/s ; 0,05 m | idem l. 271-272 |
| `GOTO_TIMEOUT_S` | 60 s | `contracts.py` l. 153 |
| marge au bord des dalles | ≥ 0,8 m (centre) | `test_aller_voir_bord.py`, `marge_aux_dalles` |
| corps sûr (rappel, non touché) | arrêt 0,60 ; ralenti 1,20 ; cercle 0,70 ; libération 0,75 | `machines/sim/robot/corps_sur.yaml`, `zones.py`, `geometrie.py` |

La marge de 0,8 m suffit de 5 cm : essieu au pire à 0,70 m du bord, roue folle balayant 0,55 + 0,10.
`COULOIR_M` ne change pas.

### 3.2 Tests du lot A (tracé de `config/chantiers.yaml`, Mail sur y = 0 ; cap en radians)

Les y sont choisis hors des multiples de 0,05 pour qu'aucune comparaison ne tombe pile sur la limite.

| # | Pose (x ; y ; cap) | Demande | Attendu, gravé |
|---|---|---|---|
| A1 | (13,5 ; 4,68 ; π/2) | 1,0 m | accepté, ordre `{"forward_m": 0.3}`, nom « avancer 0.3 m », reste 0,7 |
| A2 | (13,5 ; 0,0 ; π/2) | 4,0 m | accepté, `forward_m` 4,0, pas de `bord_du_chemin` |
| A3 | (13,5 ; 4,98 ; π/2) | 1,0 m | refus `invalid` / `bord_du_chemin`, aucun ordre |
| A4 | (13,5 ; 5,65 ; π/2) | 1,0 m | refus `invalid` / `bord_du_chemin` (déjà dehors, il ne s'éloigne pas plus) |
| A5 | (13,5 ; 5,65 ; −π/2) | 1,0 m | accepté, `forward_m` 1,0 (il revient) |
| A6 | (13,5 ; 4,9 ; 0) | 3,0 m | accepté, `forward_m` 3,0 (le long du tracé) |
| A7 | (13,5 ; 3,0 ; π/4) | 5,0 m | accepté, `forward_m` 2,8, reste 2,2 |
| A8 | (13,5 ; 4,68 ; cap None) | 1,0 m | refus `no_pose` |
| A9 | A1 sans tracé | 1,0 m | accepté, `forward_m` 1,0 |
| A10 | nœud régisseur, odométrie de A1 | `avancer` 1 | `route_goto` = `{"forward_m": 0.3}` ; réponse `accepted`, `name` « avancer 0.3 m », `bord_du_chemin` 0,7 |
| A11 | balayage : départs tous les 2 m du tracé, décalés de 0 ; ±2,5 ; ±4,9 m, caps tous les 30°, 1 et 5 m | — | point d'arrivée à ≥ 0,8 m du bord des dalles (`marge_aux_dalles`) |
| A12 | `Geste(avancer 1 m, arrive, parcouru 0,3, reste 0,7)` | — | « Ton dernier geste (avancer de 1,0 m) est fini : tu t'es arrêté au bord du chemin après 0,3 m, il te manquait 0,7 m. » |
| A13 | réponse de refus `invalid` / `bord_du_chemin` | — | `reponse_corps.raison` = « tu es au bord du chemin : tu ne vas pas plus loin par là » |
| A14 | sélecteur : réponse `accepted` + `bord_du_chemin` 0,7 à un « avancer » de David | — | `corps/etat.geste.reste_m` = 0,7 |

Mutations qui doivent rougir :
- couloir ignoré dans `decide_forward` → A1, A3, A4, A7, A11 ;
- limite = `COULOIR_M` seul (départ oublié) → A5 ;
- limite = distance de départ seule → A1 ;
- plancher `FORWARD_MIN_M` oublié sur le reste (ordre de 0 m émis) → A3 ;
- cap ignoré (avance supposée le long de x) → A1, A7 ;
- nom de l'ordre = distance demandée → A1, A10 ;
- `bord_du_chemin` absent de la réponse → A10, A14 ;
- pose ou tracé non passés par `director_node._geste` → A10 ;
- phrase « il est encore à » gardée pour « avancer » → A12.

### 3.3 Tests du lot B (ticks toutes les 100 ms, fader 1,0, pose figée et fraîche)

| # | Cas | Attendu, gravé |
|---|---|---|
| B1 | `GotoOrder` (−10 ; 0), arrêt 1,5, pose (0 ; 0 ; 0) | ω = 0,15 ; 0,30 ; 0,45 ; 0,60 à 100-400 ms, phase `align`, « ok » jusqu'à 2100 ms ; **2200 ms : (0 ; 0 ; `aborted` ; `stalled`)** (rejoué en mémoire le 17/12 ; code actuel : `timeout` à 60 100 ms) |
| B2 | B1, mais la pose tourne de 0,06 rad par seconde | jamais `stalled` avant 10 s |
| B3 | B1 au fader 0,1 (ω plafonné à 0,15) | jamais `stalled` : le délai de 60 s couvre (règle existante du pivot chiffré) |
| B4 | `GotoOrder` arrivé au point d'arrêt, pivot final (FACE) figé | `stalled` 2000 ms après que ω dépasse 0,2 |
| B5 | `OrbitOrder`, pivot d'entrée figé | `stalled`, même règle |
| B6 | tests existants `test_calage_abandon_stalled` (2300 ms) et `test_pivot_calage_abandon_stalled` | inchangés, verts |

Mutations qui doivent rougir :
- contrôle retiré en ALIGN → B1 ;
- contrôle gardé pour `TurnOrder` seul en FACE → B4 ;
- contrôle retiré à l'entrée d'orbite → B5 ;
- `stall_ang_rads` abaissé à 0,1 → B3 ;
- référence de calage non reprise quand la pose tourne → B2.

### 3.4 Ce que la correction SUPPRIME

Lot A :
- « avancer » ne mène plus au-delà de 5,0 m du tracé : Didier ne s'approche plus des façades, à la voix,
  plus près que « aller voir » ne le fait déjà ;
- le paramètre `pose_known` de `decide_forward` (remplacé par `pose` et `trace`) ;
- la boucle propre à `arret_dans_le_couloir` (déplacée dans l'aide commune, comportement identique).

Lot B :
- l'attente de 60 s d'un « aller voir » ou d'un tour dont le pivot ne tourne pas ;
- la condition `isinstance(self.order, TurnOrder)` du calage en FACE et le commentaire « pivots : pas de
  calage » de `goto.py` ;
- **effet voulu, côté sûr** (corrigé par la relecture adverse, C3) : la panne jouée `arret_net`
  (relais `cmd_vel_follow` à zéro 6 s, `config/scenarios/chantiers.yaml` l. 26) pendant un pivot de
  goto (ALIGN compris) le fait finir `stalled` en 2 s au lieu de reprendre après 6 s, comme une ligne
  droite aujourd'hui. `pause_syndicale` (gel : la dernière consigne continue, la pose tourne) ne le
  déclenche pas, sauf pendant un ALIGN (relecture adverse de `000981a6`, 17/12) : un gel de 4 s y fait
  traverser le cap, passer en DRIVE puis finir `stalled` vers 2,9 s (côté sûr). Les épreuves de fumée qui comptent sur la reprise après `arret_net` sont à rejouer.

Corps sûr : rien.

### 3.5 Fichiers touchés

Lot A :
- `packages/didier_rehearsal/didier_rehearsal/decisions_gestes.py` (`decide_forward`, aide commune du couloir, champ de reste dans `GestureDecision`) ;
- `packages/didier_rehearsal/didier_rehearsal/director_node.py` (`_geste` : `_fresh_pose_cap`, `self._trace`, `bord_du_chemin` dans la réponse et le journal) ;
- `packages/theatre_contrats/theatre_contrats/chat_move.py` (texte du contrat), `reponse_corps.py` (`REFUS_PHRASES`), `corps_etat.py` (phrase de fin, raison de refus) ;
- `packages/didier_vision/didier_vision/ai/move_task.py` (`REFUSAL_REASONS`, clé `("invalid", "bord_du_chemin")`) ;
- tests : `didier_rehearsal/test/test_director_gestes.py`, `test_aller_voir_bord.py` (A11, à côté du balayage existant), `test_director_node*.py` ; tests de `theatre_contrats` (A12, A13) et de `didier_jeu` (A14) ;
- docs : `docs/spec-aller-voir.md` §7.3, `docs/interfaces.md`, `packages/didier_rehearsal/README.md`, `docs/tickets.md` (T132 reformulé).

Lot B :
- `packages/didier_rehearsal/didier_rehearsal/goto.py` (en-tête SÉCURITÉ compris) ;
- tests : `test_goto.py`, `test_goto_gestes.py`, `test_goto_tour.py` ;
- docs : `docs/spec-aller-voir.md` (calage), `docs/tickets.md`.

`theatre_contrats` et `didier_vision` sont déployés sur le Pi vision : le lot A se termine par un
déploiement hors robot.

## 4. Questions pour David

| # | Question | Réponse par défaut |
|---|---|---|
| Q1 | Un « avancer » qui sortirait du couloir : le raccourcir ou le refuser ? | Raccourcir (même choix que le 14/12 pour « aller voir ») ; refus seulement s'il reste moins de 0,1 m |
| Q2 | Un pivot d'« aller voir » bloqué 2 s abandonne le geste (« tu étais bloqué »), y compris si quelqu'un passe devant. Aujourd'hui il attend 60 s | Oui, 2 s : c'est déjà la règle en ligne droite et pour un pivot chiffré |
| Q3 | Reformuler T132 (« chute au bord des dalles après un avancer », plus « impasse T90 ») et ne rien ajouter à T90 ? | Oui |
| Q4 | Faut-il boucher le vide de 0,88 m entre les dalles et les façades du monde `chantiers` ? | Non : ce vide tient lieu des bordures qu'un lidar 2D ne voit pas ; le couloir est la règle |
| Q5 | « On peut s'approcher » ne rapprochera plus Didier d'un grand bâtiment au-delà de 5 m du tracé. Acceptable ? | Oui en sim ; à revoir quand le sol sera connu autrement que par le tracé |

## 5. Découpage en lots

| Lot | Contenu | Modèle | Sortie |
|---|---|---|---|
| A | `[sécurité]` « avancer » dans le couloir (§2.2, §3.2) | `implementeur`, `model: "opus"` | suites `didier_rehearsal`, `theatre_contrats`, `didier_jeu`, `didier_vision` vertes ; mutations du §3.2 rejouées à la main |
| B | `[sécurité]` calage des pivots de goto (§2.3, §3.3) | `implementeur`, `model: "opus"` | suite `didier_rehearsal` verte ; mutations du §3.3 |
| R | Relecture adverse des deux diffs, avant toute fusion | Fable (`relecteur`) | constats ; corrections par un nouvel `implementeur` briefé avec le diff |
| V | Sim : rejouer la scène (aller voir les Nefs, « on peut s'approcher », reprise, « va voir la flaque ») | Sonnet ou `explorateur` | y ≤ 5,05 après « avancer », roulis nul en fin de séance, la flaque atteinte par étapes ; fumée ciblée (épreuves de la route et des pannes jouées : `arret_net` pendant un pivot finit désormais `stalled` en 2 s, voulu) |

Un lot par lancement, A avant B (A retire la cause, B le symptôme). Verrou `~/tmp/didier/sim-occupee`
avant V. Pi vision redéployé hors robot après fusion de A.

À ranger ailleurs, pas dans ces lots : l'outil de séance synthétique n'écrit ni roulis ni hauteur dans
ses lignes POSE ; avec eux, la chute se lisait à 192 s (T133).

## 6. Relecture adverse du 17/12 (lots A et B) : corrections

Faites sur la branche `t132-b-pivot-cale`, par-dessus les deux lots :

- **C1** — le cap décidé n'était pas le cap exécuté : le régisseur jugeait le couloir au cap qu'il
  lisait, `goto` fixait le sien à la première pose, plus tard (Didier encore en pivot : « avancer 5 m »
  décidé à 3° depuis (13,5 ; 4,7), exécuté à 18°, finissait à y = 6,25, hors des dalles). L'ordre porte
  désormais le cap décidé, `{"forward_m": m, "heading_rad": cap}` (au 1e-4 rad, couloir jugé sur cette
  valeur) ; `goto` s'aligne dessus (ALIGN, pivot plafonné et calé) puis roule dessus. Sans
  `heading_rad` (ancien émetteur) : inchangé.
- **C2** — quatre mutants du lot B survivaient (DRIVE et ligne droite ramenés à `_stalled`, remises à
  zéro croisées des deux références de calage) : tests gravés dans `test_goto.py`.
- **A11** remis : la marge de test se mesure sur l'UNION des dalles (au coude, la mesure dalle par dalle
  la sous-estimait) ; pire arrivée 0,998 m du bord.
- **M2** — un reste qui s'arrondit à 0,0 m (« avancer 0,97 m » raccourci à 0,95) n'est plus dit.
- **M4** — l'absence de faux calage à la reprise après une retenue tient à `ang_slew` (0,15) ≤
  `stall_ang_rads` (0,2) : écrit près des constantes de `goto.py`, gravé par un test.
- **C3** — §3.4 corrigé (`arret_net`, pas `pause_syndicale`).
- Ouverts : T146 (calage inopérant au fader ≤ 0,33), T147 (refus d'un « avancer » parallèle au bord hors
  couloir sur le quai), T148 (zone morte moteur près de l'arrivée d'un pivot), dans `docs/tickets.md`.

## 7. T146 (28/12) : le calage se juge à la mesure de la consigne

Le trou : pivot à |ω| ≤ 0,2 rad/s (fader ≤ 0,33, ou écart de cap de 0,10 à 0,133 rad) et avance à
v ≤ 0,1 m/s (fader ≤ 0,2) n'étaient jamais jugés ; un Didier figé attendait le délai (60 à 392 s).

| Consigne | Calé si, en 2 s, il fait moins de |
|---|---|
| v > 0,1 m/s ; \|ω\| > 0,2 rad/s | 0,05 m ; 0,05 rad (inchangé) |
| 0,05 < v ≤ 0,1 ; 0,1 < \|ω\| ≤ 0,2 | 20 % de la consigne × 2 s, au plus 0,05 |
| v ≤ 0,05 et \|ω\| ≤ 0,1 | pas jugé : le délai couvre |

- **20 %** : le corps sûr en RALENTI laisse la moitié de la consigne ; il reste un facteur 2,5 pour une
  sim plus lente que l'horloge murale, sur laquelle le calage compte.
- **Planchers** : le pas de l'odométrie prévue est de 19,6 mm au sol (`etude-odometrie.md`), soit 0,034 rad
  avec la voie de 0,58 m. À 0,05 m/s, on attend 20 mm : plus bas, un seul pas de bruit cacherait le calage.
  Un pivot établi ne descend jamais sous 0,15 rad/s, donc tout pivot est jugé.
- **Départ** : une consigne lente n'ouvre la fenêtre qu'une fois la rampe finie. Les consignes déjà
  couvertes calent au même instant qu'avant.
- **Reprise** (constat M4 du §6) : une retenue (fader 0) ou un trou d'odométrie efface désormais aussi la
  référence du pivot ; l'absence de faux calage ne tient plus au couplage `ang_slew` ≤ `stall_ang_rads`.
- **Restent** : fader ≤ 0,1 en ligne droite, et les 10 derniers centimètres d'un « avancer » (v = 0,5 ×
  reste). En zone ARRET, un geste lent arrêté par le corps sûr finit `stalled` en 2 s, comme les autres.
  La zone morte moteur (T148) touche davantage de pivots : à regarder au protocole caméra.
