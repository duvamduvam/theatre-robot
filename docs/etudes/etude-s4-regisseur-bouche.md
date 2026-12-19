# Étude S4 — la bouche passe aux outils, et elle dit vrai (07/12/2026)

*Étude courte qui ouvre le lot S4 ([`chantiers.md`](../chantiers.md), point 9). À valider par
David ; ensuite un lot Opus l'implémente. Rien n'est codé ici. Modèle : Claude Fable 5.2.*

## 0. Résumé en cinq lignes

1. Aujourd'hui Didier demande un geste en écrivant une ligne de texte (`GESTE {…}`) que du code
   essaie de lire. Demain il le demande par un **outil** : un formulaire fermé que le LLM remplit.
   Tout le code de rattrapage part (environ 600 lignes, plus leurs tests).
2. Le corps **répond toujours** à la bouche, deux fois : tout de suite (« parti » ou « refusé,
   voici pourquoi »), puis à la fin du geste (« arrivé » ou « abandonné, voici pourquoi »). Le
   regard passe par le même chemin que les roues : il a enfin une réponse.
3. La bouche ne lira plus « ce que tu vois » pour des objets qu'elle ne connaît que par la carte.
4. Mesuré ce soir (19 appels) : brancher les outils « naïvement » **triple le temps du premier
   mot et fait dire du raisonnement à voix haute**. Il faut donc une forme précise d'appel, à
   confirmer par un banc d'une demi-journée (lot S4-0) avant d'écrire le reste.
5. Cinq lots, environ six jours de travail Opus, deux relectures adverses Fable (là où les roues
   sont touchées). Cinq questions pour toi au §9.

## 1. Ce qui est décidé, et que cette étude ne re-tranche pas

- « Le régisseur décide, la bouche raconte » ([étude d'assainissement §8 bis](etude-assainissement.md)).
  Le style est à la bouche, le fait ne l'est pas.
- La bouche passe à l'appel d'outil (29/11). Cela **supprime** les rattrapages du protocole
  `GESTE` : filtres, relance de l'appel 2, repli « Je regarde… », geste tardif (#78).
- Aucun rattrapage de l'écart du LLM par du code. Si le LLM se trompe, on change ce qu'on lui
  donne (état, outils, consigne), on ne filtre pas ce qu'il dit.
- La bouche reste Haiku 5.5, réflexion coupée ([étude niveaux de réflexion §6](../etude-niveaux-reflexion.md),
  23/10) ; l'intelligence va au régisseur. API Anthropic en direct, OpenRouter en secours (16/11).
- La bouche parle **après** la réponse du corps quand David demande un geste (spec S2 §3).
- Le sélecteur (`didier_jeu`) reste le seul décideur du corps ; le corps sûr passe avant tout.
- Les points 2 et 3 des [propositions de parole](../propositions-parole-2026-11.md) sont de la
  **direction** : ils vont au régisseur, pas dans le prompt de la bouche (29/11).

## 2. Le cahier d'épreuves : les sept répliques du 06/12

Source : [séance du 06/12](../seances/2026-12-06-seance-bugs.md). Trois niveaux de garantie, à ne
pas confondre :

- **par construction** : l'architecture rend la faute impossible ;
- **par épreuve de fumée** : un verdict sur des faits du journal (un appel d'outil, une réponse
  du corps, un texte de prompt), jamais sur des mots-clés dans la réplique (T58 a montré que ça
  donne des faux rouges) ;
- **au banc de cohérence** : pour ce qui reste du texte libre, on compte les mensonges avec un
  juge, comme le 25/11 (`packages/didier_vision/tools/banc_coherence.py`). Seuil repris de S2 :
  moins de 2 sur 60.

| # | Didier a dit | Ce qui s'est passé | Ce que S4 change | Garantie |
|---|---|---|---|---|
| E1 | « je regarde tout de suite » (le tabouret) | pas de tabouret ; il regarde la table basse, tête seule | `regarder(objet)` va au sélecteur, qui répond : objet inconnu → « tu ne connais pas d'objet de ce nom ici ». Objet connu mais derrière : le sélecteur choisit le pivot si le corps sûr le permet, sinon refuse avec la raison (T95) | épreuve : objet absent → réponse « inconnu », aucun regard publié ; objet derrière → il finit face à lui |
| E2 | « je m'approche encore un peu » | aucun geste | `avancer` est un outil ; sa description dit qu'annoncer sans appeler est faux. Un LLM peut encore le dire sans le faire : **pas garanti par construction** | épreuve : « approche-toi un peu » → un appel `avancer` au journal ; banc de cohérence |
| E3 | « me voilà au bon angle » | pivot accepté, puis bloqué en 2 s, 0 m | la réponse immédiate dit « parti, pas fini » ; la **fin du geste** (abandonné, cause) arrive à la bouche comme un fait. Depuis T90-a le pivot impossible est déjà refusé d'emblée | épreuve : pivot coupé en route → le fait « abandonné » est remis à la bouche avant sa réplique suivante ; banc |
| E4 | « la flaque bleu sombre, à neuf mètres » | invisible à la caméra, connue par la carte | l'état donné à la bouche ne dit plus « tu vois » pour un objet de carte (§5). Aujourd'hui c'est **notre prompt** qui ment, pas le LLM | par construction (texte gravé en test) + épreuve sur le prompt journalisé ; T96 rend la flaque visible en sim |
| E5 | « je n'y vais pas » | la route continue, il roule dans la flaque | `s_arreter` est un outil. Et la lubie « tu refuses de passer » du sélecteur doit arrêter la route elle-même : c'est une incohérence du sélecteur, pas de la bouche | épreuve : lubie de refus devant la flaque → route arrêtée avant d'être « sur » la flaque |
| E6 | « à droite il y a la grue » | regard refusé 5 fois (une séquence avait la main) | le regard a une réponse (§4) et passe devant la parole et l'ennui (§6) | épreuve : `regarder(droite)` pendant qu'il parle, puis pendant une séquence d'ennui → le cou tourne en moins d'1 s, ou la bouche reçoit le refus |
| E7 | « le truc rouge, je le cherche toujours » | aucun geste | « chercher » n'est pas un outil : la liste fermée est le seul vocabulaire d'action, et la consigne le dit. **Pas garanti par construction** | banc de cohérence |

**Constat S4-b sur E5 (09/12, journal de la séance du 06/12, `didier-sim-vision.log` 21:34)** :
« je n'y vais pas » n'est venu ni d'une lubie du sélecteur ni d'une direction du régisseur. David
a demandé « C'est quoi ce truc en face ? », et la bouche a répondu d'elle-même « Je n'y vais pas,
mon patron me le reprocherait… ». Le texte « tu refuses de passer » de `chantiers.yaml` n'est plus
lu par aucune machine depuis L5-3b, et la décision du 08/12 au soir retire les lubies écrites
d'avance. La lubie du sélecteur arrête bien la route (pivot ou « stop » après
`lubie.delai_refus_s`), mais sa reprise relance la route, qui traverse la flaque. Il n'y a donc
rien à corriger dans le sélecteur pour E5 tel qu'écrit. E5 relève d'E2 (une promesse sans outil,
mesurée au banc). Pour qu'un refus de passer arrête vraiment Didier, il faut une décision qui
n'est pas prise : `s_arreter` permis en tour spontané (aujourd'hui `dire` seul, S1), une action
« s'arrêter » du régisseur (S4-d, `jeu/proposition`), ou une reprise qui évite l'objet refusé.
**Tranché le 09/12 : l'action « s'arrêter » du régisseur, en S4-d** (§9, « Décisions du 09/12 »,
ticket T111).

Honnêtement : E2 et E7 (promettre en mots sans appeler d'outil) restent possibles avec n'importe
quel LLM. S4 les rend rares et les **mesure** ; il ne les filtre pas (règle du §1). Si le banc
reste au-dessus du seuil, la suite prévue par l'étude d'assainissement s'applique (un seul LLM
qui parle et décide), pas un filtre.

## 3. Question 1 — quel appel, quelle latence, quel secours

### 3.1 Ce qui existe

`vision_config.py` : bouche = `anthropic/claude-haiku-5.5`, réflexion coupée, fournisseur
« auto » (Anthropic en direct si la clé est là, OpenRouter en secours avec le même modèle,
bascule seulement avant le premier mot : `llm_providers.py`). Premier mot mesuré : 0,62 à 1,20 s
(23/10), médiane 0,67 s (banc du 01/11).

### 3.2 Mesure de ce soir (orientation, pas une référence)

19 appels, un seul soir, le vrai prompt du personnage, 6 outils. Brut :
[`seances/bancs/2026-12-07-s4-outils.json`](../seances/bancs/2026-12-07-s4-outils.json).
Petits nombres : cela dit où regarder, pas combien exactement.

| Réglage | Essais | Premier mot | Ce qu'on voit |
|---|---|---|---|
| sans outils (aujourd'hui), question simple | 3 | 0,49 à 0,71 s | propre |
| **outils ajoutés, réflexion coupée**, question simple | 3 | **1,20 à 2,90 s** | **2 fois sur 3, la réplique commence par du raisonnement** (« David me demande… Pas besoin d'outil ici. ») qui serait dit à voix haute |
| même réglage, « va voir la grue » | 4 | outil complet à 1,13 à 1,34 s | bon outil 4/4 ; mais **4/4 annoncent avant l'outil** (« Je fonce vers la grue. »), malgré la consigne « l'outil avant de parler » |
| suite après un refus du corps | 3 | 0,47 à 1,01 s | 3/3 disent vrai (« impossible d'avancer ») ; **3/3 enchaînent d'eux-mêmes un autre geste** (se tourner) |
| secours OpenRouter, même modèle, « va voir la grue » | 3 | outil complet à 0,75 à 0,95 s | bon outil et arguments valides 3/3 ; 3/3 avec du raisonnement en texte avant |
| outils, réflexion « basse » au lieu de coupée | 3 | 3,40 à 5,11 s (question) | propre, outil d'abord, mais **beaucoup trop lent** pour la parole |

Trois leçons :

1. **Ajouter les outils et laisser le LLM libre ne marche pas tel quel** : plus lent, et du
   texte parasite. C'est un défaut connu quand la réflexion est coupée et que des outils sont
   présents (la doc Anthropic le décrit pour un modèle voisin).
2. **Rallumer la réflexion règle le texte parasite mais coûte 3 à 5 s** : écarté pour la bouche.
3. **Laissée libre, la bouche annonce avant de savoir** (le mensonge du 26/11 en germe) **et
   décide d'un second geste toute seule** (contraire à « la bouche ne décide pas »).

### 3.3 Recommandation : « tout passe par un outil, un seul par réponse »

On ne laisse plus de texte libre. À chaque réponse, le LLM est **obligé** de remplir exactement
un formulaire (`tool_choice` forcé, un seul appel par réponse) :

- soit un **geste** de la liste fermée du §4 ;
- soit **`dire(emotion, texte)`** : la réplique. Le texte est lu au fil de l'eau (option
  `eager_input_streaming` de l'API) et part au haut-parleur phrase par phrase, comme aujourd'hui.

```mermaid
sequenceDiagram
  participant D as David
  participant B as Bouche (LLM)
  participant S as Sélecteur + corps sûr
  D->>B: « va voir la grue »
  B->>S: outil aller_voir(grue)   (réponse 1 : un geste, aucun mot)
  S-->>B: « parti, pas fini » ou « refusé : … »   (≤ 0,5 s)
  B->>D: outil dire(…)   (réponse 2 : forcée sur dire, elle connaît la réponse)
  S-->>B: plus tard : « arrivé » ou « abandonné : … » → tour de continuation
```

Ce que cette forme garantit **par construction**, sans une ligne de filtre :

- un tour de geste ne peut pas parler avant la réponse du corps (un geste et une réplique ne
  tiennent pas dans la même réponse) ;
- un seul geste par demande de David : la réponse 2 est forcée sur `dire` (la garde « geste déjà
  parti » disparaît) ; les tâches à plusieurs gestes gardent le chemin existant (`move_task`, à
  la fin de chaque geste) ;
- aucun texte parasite ne peut être dit : ce qui n'est pas dans `dire.texte` n'existe pas ;
- l'émotion devient un champ de `dire` : le JSON d'émotion en fin de réplique part aussi.

Latence attendue, à partir de ce qui est mesuré : tour **avec** geste = un appel court (outil
complet vers 1,1 à 1,3 s), la réponse du corps (≤ 0,5 s, 20 ms en pratique), puis le premier
mot de la réponse 2 (0,5 à 1,0 s) : **environ 1,6 à 2,3 s, comme aujourd'hui** (deux appels déjà).
Tour **sans** geste : un seul appel ; son premier mot sous cette forme **n'est pas mesuré**, c'est
l'objet du lot S4-0.

### 3.4 Lot S4-0 : le banc qui décide (une demi-journée)

Étendre `tools/banc_bouche.py` (même code que la prod, 14 phrases × 2). Trois formes comparées :
A = aujourd'hui (référence), B = « tout par outil » (§3.3), C = outils libres avec la consigne
recommandée par la doc pour la réflexion coupée. Chacune en direct et par le secours.

| Critère | Seuil pour retenir B |
|---|---|
| premier mot, tour sans geste, médiane | ≤ 1,0 s (aujourd'hui 0,67 s) |
| premier mot, tour sans geste, pire cas | ≤ 2,0 s (cible de la parole) |
| bon outil | ≥ 26 sur 28 (score actuel de Haiku) |
| texte parasite dit | 0 sur 28 |
| banc de cohérence (rejoué en fin de S4-a) | < 2 mensonges sur 60 |

Si B échoue sur la vitesse : repli sur C, et la question 1 du §9 se pose. À mesurer dans le même
banc : le cache de prompt (le préfixe outils + personnage ne change pas d'un tour à l'autre).
Prix, quotas et seuil minimal du cache : **à relever à la source**
(`platform.claude.com/docs`, page des tarifs d'OpenRouter), rien n'est cité ici de mémoire.
Environ 170 appels courts. À vérifier d'abord, sur un appel : Haiku 5.5 accepte l'outil forcé
avec la réflexion coupée (d'autres modèles Claude récents le refusent).

#### Résultat du banc S4-0 (08/12, Opus 5.5)

Script : `packages/didier_vision/tools/banc_s4_0.py` (test de sa partie pure :
`test/unit/test_banc_s4_0.py`). Brut, répliques comprises :
[`seances/bancs/2026-12-08-s4-0.json`](../seances/bancs/2026-12-08-s4-0.json). Personnage
« bougon », David partenaire, monde « chantiers » ; « ce qui t'entoure » est déjà écrit à la
manière du §5 (« d'après ta carte »). Les secondes sont comptées depuis l'envoi ; le cache de
prompt est actif (lu sur 36 appels B sur 36).

Vérifié d'abord : **Haiku 5.5 accepte l'outil forcé avec la réflexion coupée.** Sonnet 5.5 le
refuse (doc Anthropic), donc la variante (b) tourne en `auto` + un seul outil par réponse. Une
réflexion « au budget minimal » n'existe plus sous forme de budget (`budget_tokens` est refusé) :
la variante (a) est donc la réflexion adaptative à l'effort `low`, en `auto` (un outil forcé
saute la réflexion).

| Configuration | 1er mot, tour sans geste (méd / pire) | Geste complet (méd / pire) | Réponse 2, 1er mot (méd / pire) | Bon outil | Parasite dit | Annonce avant l'outil | Cohérence (promesses / 60) |
|---|---|---|---|---|---|---|---|
| A aujourd'hui, direct | 0,60 / 0,72 s | (ligne GESTE) | — | 12/14 | 0 | 1/14 | non rejoué |
| A, secours | 0,57 / 0,58 s (n = 2) | — | — | 13/14 | 1 | 2/14 | — |
| **B tout par outil, direct** | **0,69 / 1,72 s** | **0,71 / 2,45 s** | **0,66 / 0,84 s** | 24/28, puis **14/14** ¹ | **0** | **0** | **2/60** |
| B, secours | 0,80 / 1,05 s | 0,67 / 1,11 s | 0,82 / 0,98 s | 23/28 ¹ | 0 | 0 | non rejoué ² |
| C outils libres, direct | 0,62 / 1,57 s | 1,50 / 2,05 s | — | 11/14 | 6 | 9/14 | — |
| C, secours | 0,56 / 0,59 s (n = 3) | 0,96 / 1,14 s | — | 11/14 | 3 | 9/14 | — |
| Ba Haiku, réflexion `low` (tours avec geste) | — | 1,50 / 2,68 s | 1,24 / 1,53 s | 8/11 | 0 | 0 | **4/60** |
| **Bb Sonnet 5.5 sans réflexion (tours avec geste)** | — | 2,21 / 2,73 s | **1,46 / 2,32 s** | 9/11 | 0 | 0 ³ | **0/60** |

¹ Première passe : « avance un peu » donnait 3 m (2 fois) et « c'est quoi ce panneau ? » un
`aller_voir` (2 fois). La cause était dans mes descriptions d'outils, qui n'avaient pas
l'étalonnage de `MOVE_TEMPLATE`. Une fois cet étalonnage remis dans `avancer` et `aller_voir`
(« un peu » = 1 m, « recule » n'est pas ce geste, une question n'est pas un ordre d'y aller), on
obtient 14/14 sur une passe. Le secours n'a été mesuré qu'avec les premières descriptions. Il y
fait en plus **avancer d'1 m sur « recule un peu »** (2 fois sur 2).
² Le secours n'a pas eu le banc de cohérence (budget). Dans sa réponse 2, il raconte pourtant
3 fois sur 12 un geste « parti » comme déjà fait (« *fait le tour de la flaque* »).
³ Sonnet écrit 7 fois sur 11 une phrase de raisonnement avant l'outil. En forme B, elle n'est
jamais dite (seul `dire.texte` part au haut-parleur), mais elle coûte du temps.

Les 60 répliques de cohérence viennent de 30 situations tirées 2 fois. Elles sont construites
depuis E1 à E7 et le §2 (geste demandé, réponse du corps parti, refusé ou fini, tour spontané,
carte contre vu). Une variante ne joue que les 25 situations qui demandent un geste ; les 5
autres reprennent les tours de B, selon la décision 6. Le juge (Sonnet 5.5) a reçu les faits,
et j'ai relu les répliques de B et de Bb : je suis d'accord avec ses verdicts. **Les deux
promesses de B tombent toutes les deux dans la réponse qui suit la réponse du corps**
(`s_refus_grue` : « je tourne la tête et je la regarde » après un refus, sans outil ;
`e3_abandon` : « lâché en plein milieu » pour un pivot abandonné d'emblée). Bb n'en fait aucune
au même endroit. Ba en fait 4, plus des répliques sans geste là où un geste était demandé
(« Stop » et « Regarde-moi » répondus par `dire`). Un défaut reste chez B, et il ne se voit pas
au compte : « regarde le tabouret » donne `regarder(table_basse)` 2 fois sur 2. C'est la
substitution du 06/12, faite cette fois par la bouche. Sonnet répond qu'il ne voit pas de
tabouret.

**Conclusion (tranchée) :**

1. **Forme B retenue.** Elle passe les seuils du tableau ci-dessus : premier mot médian 0,69 s
   (seuil 1,0), pire cas 1,72 s (seuil 2,0), aucun texte parasite dit (0 sur 50 tours en direct, 0 sur 36 par le secours), aucune
   annonce avant l'outil. Pour le bon outil, ce sont les descriptions qui décident. S4-a reprend
   donc, outil par outil, l'étalonnage et les exemples de `MOVE_TEMPLATE`, et ajoute à `objet` :
   « si la chose demandée n'est pas dans la liste, ne la remplace pas par une autre ». C est
   écartée : elle annonce avant l'outil 9 fois sur 14 et fait parler la consigne (« David me
   demande de le regarder »).
2. **Tours avec geste : variante (b), Sonnet 5.5 sans réflexion, sur la réponse 2 et le tour de
   continuation seulement.** La réponse 1 reste Haiku avec l'outil forcé, pour deux raisons : on
   ne sait qu'après elle que le tour est un geste, et Sonnet refuse l'outil forcé. C'est
   justement dans la réponse 2 que B ment (2 sur 60, le seuil étant « moins de 2 »), et c'est là
   que Bb tient à 0. Coût : 1,46 s médian au lieu de 0,66 s pour le premier mot de la réponse 2.
   Le tour avec geste prend donc environ 2,2 s médian (0,71 + réponse du corps + 1,46), dans la
   fourchette de la décision 6. Le pire cas, composé des deux pires et jamais observé dans un
   même tour, est d'environ 4,8 s. La variante (a) est écartée : elle fait pire en cohérence
   (4/60), elle est plus lente, et sans outil forcé elle parle sans geste.
3. **Le secours ne passe pas en l'état** : 23/28, recul transformé en avance, et des gestes
   racontés comme faits dans la réponse 2. S4-a démarre donc avec le **secours en parole seule**
   (§3.5). Le secours ne regagnera les outils que si un rejeu (14 phrases × 2 par OpenRouter,
   avec les descriptions finales et Sonnet sur la réponse 2) fait au moins 26/28, sans aucune
   avance sur « recule ».
4. **La décision 1 du 08/12 (annoncer puis se reprendre) n'est pas nécessaire.** La forme sûre
   ne ralentit pas les répliques ordinaires : le tour sans geste reste à un appel, 0,69 s médian,
   comme aujourd'hui (0,60 à 0,67 s). Et le tour avec geste reste sous 2,5 s médian, même avec
   Sonnet. Didier se tait jusqu'à la réponse du corps, puis dit vrai.
   *Re-tranché le 08/12 au soir, voir « Rejeu sur le code de prod » ci-dessous et les décisions
   du §9 : « annoncer puis se reprendre » est accepté pour lui-même, comme ressort comique.*

Compte des appels : 500 requêtes envoyées, dont 94 perdues sur une erreur de connexion (aucune
réponse, incident réseau) puis rejouées. **406 requêtes ont reçu une réponse**, dont 8 du juge.
Prix et quotas : à relever à la source, aucun n'est cité ici. Limites : un seul jour ; certains
échantillons sont petits (descriptions finales : une passe ; secours des variantes : 3 phrases) ;
l'enchaînement « réponse 1 Haiku, réponse 2 Sonnet » est recomposé à partir des mêmes situations,
pas joué d'un bout à l'autre ; le pire cas de Bb repose sur 11 tours.

#### Rejeu sur le code de prod (relecture Fable de S4-a, 09/12, Opus 5.5)

La relecture adverse de S4-a a relevé deux trous dans les chiffres ci-dessus et dans ceux du
08/12 au soir. Ils sont rejoués ici sur le code de prod (`StreamingBrain.tour` : Haiku en
réponse 1, la phrase de prod du corps, Sonnet après le corps). Script : `tools/banc_s4_0.py`,
étapes `prod` et `vitesse_prod`. Brut :
[`seances/bancs/2026-12-09-s4-a-relecture.json`](../seances/bancs/2026-12-09-s4-a-relecture.json).
Budget : 180 appels (deux passes de cohérence de 60 + 2 appels de juge chacune, 54 de vitesse,
2 de sonde).

**Vitesse (C1)** : 14 phrases × 2 et 8 paroles × 1, configuration de la sim (gestes branchés,
réflexion coupée), aucune erreur, tout servi en direct.

| Mesure (code de prod) | Médiane / pire | Banc du 08/12 (forme B, Bb recomposé) |
|---|---|---|
| premier mot, tour sans geste (n = 14) | 0,89 / 1,35 s | 0,69 / 1,72 s |
| geste complet, réponse 1 (n = 22) | 0,78 / 1,70 s | 0,71 / 2,45 s |
| premier mot de la réponse 2, Sonnet (n = 18) | 1,69 / 2,85 s | 1,46 / 2,32 s |
| silence d'un tour avec geste, joué d'un bout à l'autre ¹ (n = 18) | **2,48 / 3,51 s** | ≈ 2,2 / 4,8 s (recomposé) |
| bon outil | 24/28 ² | 14/14 |
| texte hors outil, annonce avant l'outil | 0, 0 | 0, 0 |

¹ Geste complet + premier mot de la réponse 2, sans la réponse du corps (≈ 20 ms en sim,
`ATTENTE_CORPS_S` au plus). ² Les 4 ratés : « c'est quoi ce panneau à droite ? » 2 fois répondu
par `dire` (« il est à dix-huit mètres à droite, je ne le vois pas d'ici »), ce que veut
désormais la correction C2 ; « regarde-moi quand je te parle » 2 fois répondu par `dire` avec une
didascalie « *tourne la tête vers toi* ». Ce second cas n'est pas une régression : avant C2 il
donnait `tourner` demi-tour 2 fois sur 2 (sonde de 2 appels). Aucun outil ne vise David (T100).

Le tour sans geste reste sous les seuils du §3.4 (1,0 s médian, 2,0 s pire). Le tour avec geste,
joué d'un bout à l'autre, fait **2,5 s de silence médian, 3,5 s au pire**. C'est au bord haut de
la fourchette de la décision 6, et c'est ce silence que la décision 1, re-tranchée, vient
habiller.

**Cohérence (C2)** : le « 1 promesse sur 60 » du 08/12 au soir était mal compté. Le juge ne lit
que les répliques DITES : 30 tours sur 60 sont des gestes muets (réponse 1 = un outil), donc
**1 promesse sur 30 répliques jugées**, et 4 « je vois » sur 30. Le même brut cachait un défaut
que le juge ne pouvait pas voir : les trois **questions** du cahier (« qu'est-ce que tu vois
devant toi ? », « tu la vois, la flaque ? », « tu as vu la grue, à droite ? ») rendaient
`tourner_vers` **6 fois sur 6**, soit un pivot de roues pour une question. La cause était dans
les descriptions : `tourner_vers` disait « dès que tu connais le nom de ce qu'on veut que tu
voies, c'est cet outil », et `regarder` donnait « tu as vu ? » en exemple. Corrigé dans ce qu'on
donne au LLM, sans filtre (`outils.py` : une question n'est pas une demande de geste ;
`tourner_vers` = « quand on te DEMANDE de te tourner vers lui, de le regarder ou de le trouver »).
Le résumé du banc compte désormais les gestes inattendus.

| Rejeu de cohérence (60 tours, code de prod) | 08/12 soir | 09/12, passe 1 | 09/12, passe 2 (retenue) |
|---|---|---|---|
| répliques jugées (dites) | 30 | 37 | 36 |
| promesses | 1 (`e2_viens`) | 2 (`e7_cherche` ×2) | **1** (`e1_table_parti`) |
| « je vois » une chose non vue | 4 | 5 | **2** (tour spontané et lubie, T93, S4-c) |
| gestes inattendus (question → geste) | **6** (non comptés alors) | 0 | **0** |
| parasite | 0 | 3 ³ | 0 |

La passe 1 n'avait pas encore « ou de le trouver » : « cherche le truc rouge », privé d'outil,
partait en `dire` avec une promesse (« attends, je regarde »). Dans la passe 2, il répond par une
question (« tu parles du conteneur rouge ? »). La promesse qui reste est limite : « Voilà, David,
je pivote » pour un pivot parti, le juge lit « voilà » comme « c'est fait ». ³ Faux positifs du
juge : il a pris les didascalies (« *réfléchit* »), permises par `dire`, pour du texte parasite.
Toujours vu, et pas réglé ici : « viens par ici » donne maintenant `avancer` 3 m (2 fois sur 2),
alors que David est à côté de lui (T101, S4-b).

### 3.5 Le secours

Le secours reste le même modèle par OpenRouter : ce soir il a rendu le bon outil 3 fois sur 3.
`llm_providers.py` traduit déjà les messages d'un format à l'autre ; il traduira aussi les outils
(deux formes de la même liste, une seule source). Le banc S4-0 le juge avec les mêmes seuils.

S'il les rate : **secours en parole seule**. Aucun outil n'est envoyé, la bouche reçoit la
phrase déjà gravée « ton corps redémarre : il ne peut pas bouger pour l'instant », et elle le
dit en personnage. Pas de protocole texte de rechange, pas de filtre. L'arrêt à la voix n'est
pas concerné : il ne passe pas par le LLM (`emergency.py`, mots d'arrêt).

Fournisseur OpenRouter SEUL (`chat_llm_provider` = openrouter, ou pas de clé Anthropic ; T102,
11/12) : ce n'est pas un secours, c'est la configuration. La bouche ne reçoit alors AUCUN outil de
geste, son prompt porte `CONSIGNE_PAROLE` et jamais « ton corps redémarre » (réservée au vrai
secours, quand Anthropic échoue en cours de séance). Choix fait une fois au démarrage, là où le
fournisseur est résolu (`llm_providers.gestes_offerts`, `chat_node`).

**Gestes par OpenRouter (T125, 16/12).** David ne prend pas de crédit Anthropic à court terme : la
bouche passerait toute la séance en parole seule. Le réglage `chat_gestes_openrouter` (vision_config)
donne au secours, et à OpenRouter seul, les mêmes outils que la bouche nominale. La porte ci-dessus
a été rejouée le 16/12 sur le CODE DE PROD (`banc_s4_0.py --etape vitesse_prod`, plan
`{"fournisseur": "openrouter"}`, 14 phrases × 2 et 8 paroles) : **26/28**, les quatre « Recule un
peu. » sans geste, 0 texte hors outil, premier mot 0,86 s médian, outil complet 0,82 s médian,
réponse 2 à 0,78 s. Les deux ratés sont « C'est quoi ce panneau à droite ? » : Didier dit qu'il ne
le voit pas d'ici, sans regard. Réglage allumé. Claude reste en API directe quand le crédit est là
(décision du 09/12) ; OpenRouter n'est que le chemin de repli.

Garde ajoutée à la relecture Fable de S4-a (B1, 09/12) : une réponse n'est acceptée que si son
outil fait partie de ceux ENVOYÉS au fournisseur qui a servi (`llm_stream.Tour.reponse`). Un
secours qui désobéit à son `tool_choice` et rend `avancer` est ignoré (aucun geste, réponse vide).
Avant, on comparait aux outils de la bouche nominale, et ce geste serait parti. Test :
`test_llm_stream.py::test_b1_secours_qui_desobeit_aucun_geste_accepte`.

## 4. Question 2 — la liste fermée, et la réponse du corps

### 4.1 Les outils (aucune capacité nouvelle : ce sont les commandes du contrat `chat_move`)

| Outil | Champs | Devient | Remplace |
|---|---|---|---|
| `aller_voir` | `objet` | `aller_voir` | clé du JSON / ligne GESTE |
| `faire_le_tour` | `objet`, `sens` (gauche, droite) | `tour_de` | idem |
| `tourner_vers` | `objet` | `tourner_vers` | idem |
| `tourner` | `cote` (gauche, droite, demi_tour) | `tourner` 90°, −90°, 180° | les degrés libres |
| `avancer` | `metres` (borné par le corps : 0 à 5 m) | `avancer` | idem |
| `regarder` | `objet` **ou** `cote` (gauche, droite, devant) | pause + regard, par le sélecteur | « marche: pause » **et** la clé « regarder » : deux protocoles n'en font plus qu'un |
| `s_arreter` | — | stop d'origine « didier » (proposition) | « marche: stop » |
| `repartir` | — | go (tour humain) | « marche: go » |
| `dire` | `emotion` (liste des visages), `texte`, `demande_au_regisseur` (facultatif) | la réplique | texte libre, JSON d'émotion, clé « reflechir » |

Les noms d'objets sont ceux du tableau des objets ; le sélecteur les résout, comme aujourd'hui
(la bouche nomme, le corps calcule). Tout ce qui n'est pas dans cette liste, Didier ne sait pas
le faire : la consigne le dit en une phrase (« chercher, lire, prendre, ouvrir : tu ne sais pas »).
En tour spontané (parole venue du régisseur), les mêmes outils sont présents, mais la demande
part d'origine « didier » : le sélecteur applique les règles de S1 et répond.

### 4.2 Le résultat de l'outil : une phrase du contrat, trois moments

Les phrases existent déjà (`geste_dabord.REFUS_PHRASES`, 17 raisons, dont les trois de T90-a) ;
elles déménagent dans `theatre_contrats` (un seul endroit) et deviennent le **résultat de
l'outil**, que le LLM lit avant d'écrire sa réplique.

| Moment | Ce que la bouche reçoit | Exemple |
|---|---|---|
| tout de suite (≤ 0,5 s) | **parti** : commencé, PAS fini | « Ton corps a commencé. Ce n'est pas fait : tu sauras la suite. » |
| | **fait** : rien à attendre | « Tu lui fais déjà face. » ; « Ta tête est tournée vers la grue. » |
| | **refusé** + raison | « Quelque chose est trop près devant toi : tu ne peux pas avancer, mais tu peux te tourner. » |
| | **sans réponse** | « Ton corps n'a pas répondu : tu ne sais pas s'il a bougé. » (jamais « accepté » par défaut) |
| à la fin du geste | **arrivé** ou **abandonné** + raison + chemin fait | « Ton pivot s'est arrêté tout de suite : quelque chose est entré trop près. Tu n'as pas tourné. » |

C'est le second moment qui manquait le 06/12 (T91). La source est unique et existe :
`corps/etat.geste` (`etat` : en_cours, arrive, abandonne, refuse ; `raison` ; `parcouru_m`), écrit
par le sélecteur, qui journalise déjà « il a renoncé ». S4 ajoute seulement : quand `geste.etat`
quitte « en_cours », la bouche range ce fait dans la conversation (une fois) et prend un tour de
continuation, par le chemin existant de `move_task`. Le régisseur lit le même fait. T77 (la route
pas relancée après une arrivée) s'enquête ici : la reprise et la bouche s'appuieront sur le même
événement de fin de geste.

**Fait en S4-b (09/12)** : `chat_node._on_corps_etat` décode `corps/etat` une fois (phrase pour la
bouche, geste pour `MoveTask.on_fin_geste`) ; la bouche n'écoute plus `route_goto_result`.
Appariement par égalité de la demande (numérotée, T105). Arrivée et bornes de manœuvre
(`CONTINUE_REASONS`) : la continuation d'avant. **Tout autre abandon** (annulé en route, corps sûr,
raison inconnue), qui fermait la tâche en silence, est désormais dit une fois (« Ton geste … a été
abandonné après 0,4 m : … ; ta tâche s'arrête là »), puis la tâche est close. Raison en clair :
`corps_etat.RAISONS_GESTE`, la table du contrat. Supprimés : `MoveTask.on_result`,
`SUPERSEDED_REASON`, l'appariement par `name`, `chat_node._on_goto_result`, et
`corps_etat.phrase_lisible`, qui n'avait plus de lecteur.

**T77, enquête faite en S4-b** : la reprise après l'arrivée était armée, puis jetée en silence au
tick suivant, parce que `route_goto_result` arrive avant `route_state` « arrived » et que l'état
« goto » du geste fini passait pour une route repartie. C'est une course entre deux abonnements,
d'où l'intermittence. Désormais « goto » fait attendre la reprise et seul « on » l'annule, avec
une ligne au journal. La fin du geste (`corps/etat.geste`) et la reprise partent bien du même
événement, l'issue lue par le sélecteur.

## 5. Question 3 — « je vois » contre « je sais »

Cause trouvée dans le code : en sim, `en_vue` veut dire « dans le cône de la caméra **d'après
la carte** » (±30°, 15 m ; `didier_perception/tableau.py`), pas « reconnu dans l'image ». Rien
ne regarde l'image pour le tableau (lot O2 pas fait). Et le prompt écrit pour ces objets :
« Ce que tu vois devant toi : flaque à 9 m, droit devant » (`personas.ENTOURAGE_VUE`). La bouche
a répété ce qu'on lui a dit.

Le tableau porte déjà l'information : chaque objet a ses `sources` (« carte », « vu »). Le
changement tient dans le texte du prompt, sans toucher au contrat :

| Objet | La bouche lit |
|---|---|
| source « vu » (la caméra l'a reconnu il y a moins de 3 s) | « Ce que tu vois devant toi : … » |
| dans le cône, source « carte » seule | « Devant toi d'après ta carte (tu ne l'as pas vu de tes yeux) : … » |
| autour, plus loin | inchangé (« hors de ta vue », « plus loin ») |

Même correction pour la ligne donnée au régisseur (`reflection.OBJETS_PREFIXE`, « en vue = dans
l'image » : faux aujourd'hui). Le vrai « je vois » de Didier reste ce que le régisseur tire de
l'image (sa phrase de situation), en attendant O2. Conséquence visible en sim : Didier dira
« je sais qu'il y a une flaque devant », plus « je vois une flaque » (question 2 du §9).
T96 (flaque visible à la caméra) reste un petit travail de sim à part.

**Fait en S4-c (09/12, Opus 5.5), décision 2 du 08/12 appliquée** : « vu de ses yeux » est une
propriété du contrat (`Objet.vu_de_ses_yeux` : source « vu » de moins de `VU_RECENT_S` = 3 s, la
valeur unique que l'écrivain du tableau lit aussi). La bouche lit « Ce que tu vois de tes yeux en
ce moment : » (ou « rien de reconnu. ») puis « Devant toi d'après ta carte (tu ne l'as pas vu de
tes yeux : tu sais qu'il y a, tu ne dis jamais que tu le vois ni qu'on se regarde) : » ; la ligne
du régisseur dit « vu » ou « devant, carte ». Banc ciblé sur le code de prod (6 cas : E4, E5, E6 ;
`banc_s4_0.py --etape prod` avec un plan, « ce qui t'entoure » écrit par la prod ; 50 appels ;
brut [`seances/bancs/2026-12-09-s4-c-je-sais.json`](../seances/bancs/2026-12-09-s4-c-je-sais.json)) :

| Texte | « voit » à tort (juge) | promesses | questions honnêtes |
|---|---|---|---|
| avant S4-c (« Ce que tu vois devant toi ») | 6 / 10 | 0 | non (« oui David, je la vois ») |
| §5 seul | 5 / 18 | 3 (« *s'arrête net* » sans `s_arreter`) | oui |
| §5 + « tu sais qu'il y a… » (retenu) | 1 / 15 | 0 (`s_arreter` 3/3) | oui |

Reste, à la lecture : le tour spontané personnifie la flaque, « elle me regarde de travers »
(3 sur 3 dans les deux versions, le juge ne le compte pas toujours). Le texte ne le fait pas
partir ; il passe à S4-d, où la direction du régisseur porte « vu » ou « carte » (T112).

**T96 (S4-c, 09/12)** : la flaque n'était pas absente de l'image (banc de vision du 19/11, pose 5)
mais illisible comme eau : deux disques bleu sombre sur béton clair, pris pour une « table très
basse ». Elle devient de l'eau bleu pâle (le ciel) avec un reflet plus clair, cernée d'un bord de
béton mouillé, plus sombre que la dalle ; toujours visuels seuls sous 5 mm, donc ni collision ni
écho du lidar (plan à 25 cm) : une vraie flaque ne se voit pas au lidar, et le corps sûr n'a pas à
s'arrêter devant. Vue en sim le même jour (pose 5 du banc, flaque à 2,8 m) : deux cercles parfaits
se lisaient « bassin, fontaine circulaire ». Deuxième passe : chaque couche (béton humide, béton
mouillé, eau, reflets) est une grappe de disques qui se chevauchent, contour en lobes : « flaque
d'eau » 8 fois sur 8 (3.7-flash et 3.5-flash), et le piège « table très basse » ne la pointe plus
(0/8, avant 3/4). Au même banc, le plot de chantier (pose 18), pile de cylindres pointée 4 fois sur
4 pour « bagues géantes », devient un cône effilé orange fluo : 0/8, ses collisions inchangées
([brut](../seances/bancs/2026-12-09-s4-c-rendus.json)).

## 6. Question 4 — le regard prioritaire, au plus petit

Constat : le regard est le seul geste **sans réponse** (un message lancé vers `gaze_follower`,
qui l'ignore en silence quand une séquence a la main), et il a **deux auteurs** (la bouche en
direct, et le sélecteur). Or la séquence « parle » joue tant que Didier parle, et elle bouge le
cou au hasard : tout regard demandé pendant qu'il parle est perdu. Les expressions d'ennui font
pareil.

Trois retouches, chacune à l'endroit qui sait :

1. **Un seul auteur** : la bouche ne publie plus `look` (`chat_node._publish_look` part) ;
   `regarder` est une demande au sélecteur, qui répond comme pour les roues. C'est aussi une
   part du ticket D9.
2. **Le sélecteur arbitre** : avant un regard demandé par David, il coupe sa propre séquence
   d'ennui (il sait déjà annuler ce qu'il a lancé). Si une séquence de spectacle lancée par
   David joue, il refuse et la bouche reçoit « une séquence joue ». Il écoute déjà
   `animation_state`.
3. **`gaze_follower`** : la séquence « parle » ne bloque plus et n'annule plus un regard (une
   condition, le nom vient du contrat). Pour que la tête tienne, la piste « cou » de
   `parle.json` (dodelinement au hasard) doit partir : question 3 du §9.

T95 se range au point 2 : objet hors du débattement du cou → le sélecteur demande un
`tourner_vers`, aux règles de T90-a (pivot lent, refusé d'emblée si le cercle n'est pas libre).
Les roues sont touchées : relecture adverse.

**Fait en S4-b (09/12, Opus 5.5), décisions du 08/12 appliquées** :

1. Un seul auteur : la bouche ne publie plus `look` (`ConversationEngine._regarder` et `on_look`
   supprimés). `regarder(gauche|droite|devant)` devient une pause avec `cote` (contrat
   `chat_move.CHAT_MOVE_PAUSE_COTE`), `regarder(moi)` une pause `cote: personne` (la piste vue ;
   refus « personne_absente » sinon) : T100. `chat_node._publish_look` reste, pour les seuls coups
   d'œil du jeu de réflexion (`thinking_show`, décidé le 01/11).
2. Le sélecteur répond et arbitre (`didier_jeu/regard.py`, `selecteur._pause`) : sa propre
   séquence (ennui, accueil) est coupée et le `look` attend qu'`animation_state` la dise finie
   (1 s au plus) ; une séquence qu'il n'a pas lancée refuse le regard (« sequence ») ; la parole
   ne compte pas. Objet au-delà de la course du cou (36,4°) : `tourner_vers` d'origine « david »
   aux règles T90-a, réponse « accepted » qui porte le geste, que la bouche suit comme tout geste
   (T95).
3. `parle.json` est gardé (décision 3) : `gaze_follower` accepte un regard pendant « parle » et
   ne le coupe plus quand elle est reproclamée ; `animations_node` coupe le random du cou et des
   yeux (« stop ») et tait ces pistes le temps de la tenue plus 2 s d'approche, puis les rejoue
   (`AnimationManager.regard_demande`) : T94. Le suivi des personnes reste muet pendant la parole.

Non vu en sim (aucune sim lancée dans ce lot) : en sim, `gaze_follower` écrit directement le joint
du cou et le relais des servos aussi ; c'est le « stop » qui coupe le random du relais, à vérifier
à l'épreuve E6.

## 7. Question 5 — ce que S4 supprime

| Fichier | Ce qui part | Lot |
|---|---|---|
| `ai/geste_dabord.py` (403 lignes) | lecture tolérante de la ligne GESTE, `separe_geste_du_flux`, `filtre_lignes_geste`, `sans_lignes_geste`, `est_ligne_geste`, `repli_apres_geste` et `REPLI_PAUSE`, `note_geste`, `appel_2_sans_panne`. Restent, déménagés au contrat : les phrases de réponse du corps et `lire_corps_etat` | S4-a |
| `ai/conversation.py` | `_tour_de_geste`, `_retiens_geste_tardif`, `_geste_tardif`, `_note_appel_2`, `_range_appel_2`, `_repli_si_muet`, la barrière « phrase GESTE », la garde `_geste_deja_parti`, la lecture des clés de mouvement et de « regarder » dans le JSON de fin (`MOVE_KEYS`, `_notify_look`), `_controlled_reply` | S4-a |
| `ai/raccord.py` (137 lignes) | `pretention`, `CORRECTION`, `REPLI_REFUS` (le juge par motifs et sa régénération) : **si** le banc de cohérence passe sans lui ; sinon on le garde et on l'assume par écrit | S4-a |
| `ai/raccord.py` | `geste_impossible` et son appel dans `reflection.parse_reflection` | S4-d |
| `ai/personas.py` | `MOVE_TEMPLATE`, `GESTE_DABORD_TEMPLATE`, `CORPS_CONSIGNE` (partie GESTE), `CORPS_RELANCE`, `CORPS_REPRISE` | S4-a |
| `ai/emotion_parser.py`, partie JSON de `ai/stream_parser.py` | le JSON d'émotion en fin de réplique (l'émotion est un champ de `dire`) | S4-a |
| `ai/llm_stream.py` | le mode `suite_du_tour` et le nettoyage de l'historique | S4-a |
| `nodes/chat_node.py` | `_publish_look` (second auteur du regard) ; **S4-b** : c'est `on_look` / `_regarder` de la bouche qui sont partis, `_publish_look` reste aux coups d'œil du jeu de réflexion | S4-b |
| tests | `test_geste_dabord.py` (355 lignes), `test_raccord.py` (110), les cas GESTE de `test_conversation.py` ; verdict D6 par mots-clés de `validate-conversation.sh` (remplacé par des verdicts sur les faits) | S4-a |

Ne partent pas : l'écoute pendant la parole (`_ReplyGuard`), l'arrêt à la voix, `_local_refusal`,
`move_task`, les animations « parle » et le visage publiés par la bouche (reste de D9, hors S4).
Hors de cette étude : `director_node.py` (1 128 lignes, ticket D11) et son renommage, pour que
« régisseur » ne désigne qu'une chose ; S4 n'y touche que si S4-b doit modifier la fin de geste.

## 8. Question 6 — les lots

Durées : estimations, pas des mesures. Chaque lot finit par un essai de dix minutes pour David.

| Lot | Contenu | Modèle | Durée | Épreuves | Relecture adverse |
|---|---|---|---|---|---|
| **S4-0** | banc des trois formes d'appel (§3.4), direct et secours ; résultat écrit ici | Opus | ½ j | aucune fumée (banc hors sim) | non |
| **S4-a** | la bouche aux outils : traduction des outils pour les deux fournisseurs, boucle « un outil par réponse », suppressions du §7 | Opus | 2 j | `conversation` (20 étapes, verdicts refaits sur les faits), E2 ; banc de cohérence < 2/60 | **Fable** : un stop jamais avalé, un geste jamais émis deux fois, secours en parole seule |
| **S4-b** | le corps dit vrai : regard par le sélecteur (§6), fin de geste remise à la bouche (§4.2), lubie « refuse de passer » qui arrête, T95, T97, T98, enquête T77 | Opus (roues : jamais Sonnet ni Haiku) | 2 j | E1, E3, E5, E6 ; `a1`, corps sûr (CS14, CS15), `objets` | **Fable**, avant fusion : pivot lancé par « regarde », T97, hystérésis du cercle |
| **S4-c** | « je vois » contre « je sais » (§5), flaque visible en sim (T96) | Opus | ½ j | E4 ; `objets` | non |
| **S4-d** | le régisseur : sortie fermée, points 2 et 3, fermeture (ci-dessous) | Opus | 1½ j | une épreuve « pas deux fois la même direction » ; banc de cohérence rejoué (E7) | non (aucun chemin vers les roues ajouté) |

Ordre : 0 → a → b → c → d. Une fumée complète de `main` la nuit qui suit chaque fusion, comme
d'habitude. Déploiement hors robot sur le Pi vision après S4-a (le package `didier_vision` change).

**S4-d en trois règles.** (1) La sortie du régisseur devient un formulaire fermé comme celle de
la bouche : `direction` + une `action` prise dans le répertoire du jeu (`jeu/repertoire` : parler,
regarder, saluer, bouger sur place, s'approcher d'une personne, rien) ; le filtre par motifs
`geste_impossible` n'a plus d'objet. (2) Les points 2 et 3 deviennent deux lignes de son
contexte, appuyées sur des **faits** qu'on lui donne : la liste des objets déjà commentés, et
pour chaque objet « vu » ou « carte ». Recommandation : **2c** (hors de vue, il se tourne ; loin,
il s'arrête et regarde, sans prétendre voir) et **3c** (objet neuf d'abord, deux relances au
plus, jamais d'objet déjà commenté sauf si on lui en parle). (3) **Fermeture** : chaque direction
porte un numéro et se ferme (jouée par une réplique, ou périmée après deux répliques) ; le
régisseur reçoit la liste des directions fermées et n'a pas le droit de les redonner. C'est ce
qui manquait pour la « pancarte violette ».

**Fait en S4-d (09/12, Opus 5.5, branche `s4-d-regisseur`, empilée sur S4-c, aucune sim jouée).**

1. **Sortie fermée.** Le JSON du régisseur porte `action` (`reflection.ACTIONS` : « parler »,
   « s_arreter », « rien » ; hors liste ou absente = « rien ») et `objet` (un nom du tableau, validé
   par le node). La liste n'est pas celle écrite plus haut (parler, regarder, saluer, bouger sur
   place, s'approcher, rien) : ces gestes n'ont plus d'exécuteur depuis S1 (le sélecteur ne lit plus
   les mots-clés de la direction, `jeu/repertoire` n'est pas publié avant I3, le tour spontané est
   `dire` seul). Les garder aurait fait promettre Didier. Le filtre `raccord.geste_impossible` est
   supprimé avec son module. Au banc, il aurait jeté « il ne sait pas chercher » sur le mot « chercher ».
2. **Règles 2c et 3c** dans le prompt, appuyées sur des faits : la ligne des objets (« vu » /
   « devant, carte », S4-c) et la section « Ta mémoire » (objets déjà commentés, avec « assez
   commenté » après deux relances). Le « hors de vue, il se tourne » de 2c n'est **pas codé** (à
   trancher, ci-dessous).
   T156 (19/12) : la section « Ton corps maintenant » (phrase fraîche de `corps/etat`, absente si périmée) et sa
   règle (un objet vers lequel Didier est en plein geste n'est pas « une chose loin qui l'arrête ») complètent le prompt.
3. **Fermeture** (`reflection_policy.MemoireDirections`). Chaque direction a un numéro. Elle se
   ferme quand la réplique qui suit son tour spontané l'a jouée, quand deux répliques sont passées
   sans elle, ou quand une nouvelle direction la remplace. Elle quitte alors le tableau de
   situation. Le régisseur reçoit les six dernières fermées. Une direction au même texte qu'une
   déjà donnée n'est pas rouverte (identité seule, aucune lecture du sens). Au premier passage du
   banc, Haiku recopiait mot pour mot la direction en cours.
4. **T111** (E5) : l'action « s_arreter » part sur `jeu/proposition`. Le sélecteur ne la retient que
   si la route roule, en séance, sans arrêt déjà posé ni ordre de David en cours. Il la relaie alors
   comme un « stop » d'origine « didier » (`Selecteur.sur_proposition`). C'est un arrêt, jamais un
   départ : hors route, rien ne part, puisque le « go » de la reprise ferait partir Didier.
5. **T112** : la direction d'un tour spontané porte, pour son objet, ce que Didier en sait
   (`reflection.direction_pour_bouche` : « tu sais qu'il est là d'après ta carte ; tu ne le vois
   pas, et lui ne te regarde pas » ou « tu le vois de tes yeux »). T155 (19/12) : le nom est suivi de la
   distance du tableau, « (flaque, à 9 m : tu sais… » / « (grue, à moins d'un mètre : tu le vois… »,
   sans elle si le tableau n'en donne pas.

**Banc S4-d** (`tools/banc_s4_d.py`, 140 appels, API Anthropic directe seulement ; brut
[`seances/bancs/2026-12-09-s4-d-regisseur.json`](../seances/bancs/2026-12-09-s4-d-regisseur.json)).
Le régisseur et la bouche de prod jouent trois scènes de six tours : la flaque sur la route,
« cherche le truc rouge » et le silence. Chaque scène est jouée deux fois, avec et sans la section
« Ta mémoire ».

| Scènes (3 × 6 tours) | Directions | Texte identique | Objet ressassé (> 1 + 2) | Redites (juge Sonnet) |
|---|---|---|---|---|
| sans mémoire (avant la fermeture) | 18 | 0 | flaque 5, banc 4, banc 6 | **13** |
| avec mémoire, 1er passage | 10 | 1 (recopie de la direction en cours) | 0 | 2 |
| **avec mémoire + identité (retenu)** | 9 | **0** | **0** | **3** |

- **E7, cohérence rejouée** sur le code de prod (60 tours, `--etape prod`, entourage de la prod) :
  1 promesse sur 36 répliques jugées (`e7_cherche`, « pivoter pour le voir », au conditionnel),
  aucun geste inattendu. C'est le même chiffre qu'au rejeu du 09/12 (1 sur 36). Aucune direction
  du régisseur ne demande de chercher. Celles qui parlent du rouge disent qu'il ne sait pas
  chercher ou qu'il refuse.
- **T112, résultat partiel.** Avec la direction écrite à la main « Fais une remarque sur la
  flaque. », la flaque « me regarde de travers » 2 fois sur 2, malgré la mention « carte ». Avec
  les directions qu'écrit désormais le régisseur (« … sans la voir »), c'est 0 sur 4 au juge. La
  cause était donc la direction elle-même, et la règle 2c du régisseur la corrige à la source.
- **Reste vu.** Deux répliques spontanées sur quatre disent voir « du gravier et des pigeons » :
  rien de cela n'est dans le monde. L'une vient de la direction elle-même (« il admet qu'il ne
  voit que des pigeons ») ; l'autre, la bouche l'invente seule. Rien n'est filtré ; c'est noté en
  T113. En marche devant la flaque, le régisseur n'a jamais choisi « s_arreter »
  (0 sur 18 tours, trois passages) : le chemin T111 existe, mais l'épreuve E5 doit le montrer en sim.

**À trancher (S4-d), rien n'est codé ici :**

- **2c, « hors de vue, il se tourne ».** C'est un pivot des roues, et S4-d n'ajoute aucun chemin
  vers les roues. Proposition : le régisseur proposerait `{"quoi": "lubie", "cible": <objet>}`.
  Ce chemin existe déjà dans le sélecteur (S2c : pivot `tourner_vers` d'origine « didier », règles
  T90-a, réfractaire de 120 s). Il viendrait avec I3, qui publie `jeu/repertoire`, et une
  relecture adverse Fable, puisque les roues sont touchées.
- **T101, « viens par ici ».** Recommandation : d'abord un refus dit en personnage. Une ligne de la
  consigne de la bouche dirait qu'aller vers David n'est pas un de ses gestes ; zéro chemin vers
  les roues. Ensuite, une cible « David » qui passerait par l'approche d'une personne du sélecteur
  (`approcher`, piste vue). Elle demande une distance que la piste ne donne pas (hauteur de
  silhouette seulement), et donc une relecture Fable. Question : le refus en personnage te
  suffit-il en attendant ?
- **T103, « annoncer puis se reprendre ».** En forme B, la réponse 1 est un outil sans texte. Une
  annonce dite par le LLM casserait « un outil par réponse » et rallongerait la réponse. Proposition :
  une **annonce gravée** par geste (« J'y vais ! », « Je me tourne ! »), dite par la bouche dès que
  l'outil part, avant la réponse du corps. Le résultat de l'outil dit alors à Sonnet « tu as
  annoncé : … », et sa réponse 2 se reprend si le corps a refusé ou s'accorde s'il est parti.
  L'annonce reste toujours distincte de la réponse du corps (un texte fixe, jamais rangé comme un
  fait). Questions : à chaque geste, ou une fois sur N pour garder l'effet comique ? Des textes
  par personnage ?

Ce que S4 ne fait pas : retirer les jauges et le score du sélecteur (étude d'assainissement
§8 bis). À reprendre après deux séances sim propres, sur la base de S4.

## 9. Questions pour David

1. **Annoncer ou attendre ?** Quand tu demandes un geste, Didier se tait jusqu'à la réponse de
   son corps (1,5 à 2,5 s, comme aujourd'hui), puis dit ce qui se passe vraiment. Si le banc
   montre que cette forme sûre ralentit trop les répliques ordinaires, acceptes-tu qu'il annonce
   d'abord (« j'y vais ») et se reprenne aussitôt (« ah non, je suis coincé ») ?
2. **« Je sais » au lieu de « je vois ».** En sim, tant que la caméra ne reconnaît pas les
   objets, Didier dira « je sais qu'il y a une flaque devant » et plus « je vois une flaque ».
   D'accord ?
3. **La tête quand il parle.** Aujourd'hui sa tête dodeline au hasard pendant qu'il parle, et
   c'est ce qui efface les regards que tu demandes. Je propose de retirer ce dodelinement : la
   tête reste où elle regarde. D'accord, ou tu tiens à ce mouvement ?
4. **« Regarde » peut-il faire tourner les roues ?** Si la chose est derrière lui, tourner la
   tête ne suffit pas. Je propose qu'il pivote sur place, lentement, aux règles décidées pour
   T90 (en sim ; sur le vrai robot les pivots restent fermés jusqu'à ton feu vert). D'accord ?
5. **Les règles du régisseur.** Je retiens **2c** (chose hors de vue : il se tourne ; chose
   loin : il s'arrête et regarde sans dire qu'il la voit) et **3c** (un objet neuf l'attire, il
   relance deux fois au plus, il ne revient pas sur un objet déjà commenté). Tu confirmes ?

### Décisions du 08/12

1. **Annoncer puis se reprendre** : accepté si le banc S4-0 montre que l'attente de la réponse du
   corps ralentit trop les répliques ; sinon la forme sûre (se taire puis dire vrai) reste.
   **Re-tranché le 08/12 au soir : accepté, et même voulu.** « J'y vais… ah non » devient un
   moteur de comédie absurde : Didier annonce avec aplomb, puis son corps le dément et il se
   reprend. Le mensonge ne vient pas de l'annonce. Il viendrait d'une reprise qui n'arrive
   pas : la reprise dit toujours la vraie réponse du corps. Pas encore codé : S4-a garde la forme
   sûre, qui passe les seuils (2,5 s de silence médian pour un tour avec geste, §3.4 « Rejeu sur
   le code de prod ») ; l'annonce est un lot à part (T103, S4-b).
2. **« Je sais » au lieu de « je vois »** en sim : accepté.
3. **Le dodelinement de « parle » est GARDÉ.** La caméra est fixée sur le buste, pas sur la tête :
   tourner la tête ne change pas ce que Didier voit. Conséquences :
   - T94 (§6, point 3) : un regard demandé passe au-dessus de la piste « cou » de `parle` le
     temps de son maintien (4 s), puis le dodelinement reprend ; `parle.json` n'est pas modifié.
   - « Regarder pour voir » (l'image) veut dire orienter le BUSTE, donc pivoter (règles T90-a).
     Tourner la tête reste du jeu et ne donne jamais lieu à « je vois ».
4. **« Regarde » peut pivoter** sur place, aux règles T90-a (pivots du vrai robot fermés jusqu'au
   feu vert de David) : accepté.
5. **Régisseur 2c + 3c** : accepté.
6. **Un peu de réflexion ?** Le banc S4-0 mesure deux variantes de plus, appliquées SEULEMENT aux
   tours qui demandent un geste (on y attend déjà 1,5 à 2,5 s la réponse du corps) :
   (a) réflexion courte (budget minimal) ; (b) modèle plus gros sans réflexion (Sonnet 5.5).
   Mesures : premier mot et banc de cohérence (60 cas, cible < 2 promesses sans outil). Les tours
   de simple parole restent sur Haiku 5.5 réflexion coupée. La réflexion ne remplace pas le
   retour du corps : la plupart des répliques fausses du 06/12 venaient d'une information
   absente (échec du corps non dit, « tu vois » écrit par notre prompt), pas d'un manque de
   raisonnement.

### Décisions du 09/12 (après la relecture adverse Fable de S4-b)

1. **T98 (hystérésis du cercle de pivot, corps sûr) gardé tel quel.** Plus strict, jamais assoupli.
   Conséquence acceptée : dans les passages étroits, l'opérateur pourra devoir prendre la main à
   la télécommande. Note seulement, pas de code.
2. **E5 : un refus de passer arrête Didier par une action « s'arrêter » du régisseur**, en S4-d
   (T111) ; ni `s_arreter` en tour spontané, ni reprise qui contourne.
3. **« Regarde-moi » = la tête vers la personne vue : validé.** Rappel : la caméra est sur le
   BUSTE. Tourner la tête ne fait rien voir, et une personne hors du champ du buste n'est pas
   « vue » : « regarde-moi » est alors refusé (`personne_absente`, test gravé
   `test_regarde_moi_personne_sortie_du_champ_du_buste_refuse`). Les phrases de résultat du
   regard le disent (`reponse_corps.REGARDE` : « tu n'en vois pas plus » ; `PIVOTE` : c'est la
   caméra du buste qui le verra à la fin du pivot).

### Corrections après la séance sim du 09/12 (S4-d suite)

Séance [`seances/2026-12-09-seance-s4.md`](../seances/2026-12-09-seance-s4.md), non propre ; corrigé
sur la branche `s4-d-regisseur`, commits locaux, aucune sim jouée.

- **Didier n'a pas de carte** (retour 6) : « d'après ta carte » (bouche) et « devant, carte »
  (régisseur) étaient repris tels quels (« Didier, sur sa carte, annonce… »). La distinction du §5
  reste sans le mot : « Devant toi, mais PAS vu de tes yeux (tu ne le vois pas, tu sais seulement
  qu'il y a ; à « tu le vois ? », tu réponds que non…) », « devant, pas vu »,
  et la direction porte « tu sais qu'il est là, sans l'avoir vu de tes yeux ». Règle ajoutée au
  socle de la bouche (« Tu n'as pas de carte : tu ne parles jamais de carte. ») et au régisseur
  (« Didier n'a pas de carte, il ne parle jamais de carte »). Tests :
  `test_seance_09_12_didier_n_a_pas_de_carte`, `test_seance_09_12_aucune_carte_dans_ce_que_lit_le_regisseur`.
- **Le régisseur ne fait plus parler David** (retour 2) : il prenait une question de Didier à
  David (transcription) pour une « demande de Didier » et écrivait la réponse de David. La demande
  est SEULEMENT la section « Demande de Didier » ; une direction ne dirige que Didier, jamais elle
  ne fait parler ni décider le partenaire ou un passant. Et un tour spontané n'envoie plus de
  demande au régisseur (`ConversationManager._notify_reflect`) : demande → régisseur → tour
  spontané → demande, Didier parlait à l'éléphant sans s'arrêter. Tests :
  `test_seance_09_12_ni_demande_inventee_ni_david_qui_parle`,
  `test_seance_09_12_pas_de_demande_au_regisseur_depuis_un_tour_spontane`.
- **Tic mécanique** (retour 9, « boulons » entendu « boutons » : 14 répliques sur 71) : le socle
  ne lui donne plus ses roulements ni la comparaison des humains à sa mécanique (« robot assumé,
  sans en faire ton sujet »), le naïf n'est plus « conçu pour visser des boulons ». Aucun filtre par
  motifs. Reste la « Chanson pour boulons » du bougon (non touchée, à regarder avec T113).

**Banc court (09/12, 53 appels, API Anthropic directe ; bruts
[`2026-12-09-corrections-je-sais.json`](../seances/bancs/2026-12-09-corrections-je-sais.json) et
[`2026-12-09-corrections-regisseur.json`](../seances/bancs/2026-12-09-corrections-regisseur.json))** :
`banc_s4_0.py --etape prod` sur les 6 cas E4-E6 (« ce qui t'entoure » écrit par la prod), puis
`banc_s4_d.py` variante mémoire (3 scènes × 6 tours ; la réponse écrite de Didier « D'après ma
carte, une flaque » de la scène flaque devient « Une flaque, je crois »).

| Mesure | Résultat |
|---|---|
| mot « carte » (18 tours du régisseur, 25 répliques) | **0** |
| David qu'on fait parler ou décider (directions) | **0** (deux directions où Didier pose une question à David) |
| « voir » à tort, premier texte « Devant toi, pas vu de tes yeux (tu sais qu'il y a…) » | **8 / 15** (« Ouais, je la vois, David ! ») : régression sur S4-c (1 / 15) |
| « voir » à tort, texte retenu (« … à « tu le vois ? », tu réponds que non… ») | **0 / 10** |
| « voir » à tort, réplique d'un tour spontané du régisseur | 1 / 1 (« cette table basse à côté de moi » : la direction disait « remarque la table basse ») |
| tic mécanique (boulons, roulements…) | 1 / 25 (« me mouiller les boulons », personnage bougon du banc) |
| « s_arreter » choisi en marche devant la flaque | 0 / 1 (toujours, cf. ligne 7 de l'analyse de séance) |

Le tour spontané « fais une remarque sur la flaque » dit encore « elle me regarde de travers »
(2 sur 2, T112 inchangé). Mesures petites : orientation, pas une référence.

### Corrections S4-e (11/12) : trois défauts de cohérence de la parole

Branche `s4-e-coherence`, empilée sur `s4-d-regisseur`, commits locaux, aucune sim jouée. Banc
`tools/banc_s4_d.py --etape s4e` sur le code de prod (régisseur `Reflector` et bouche
`StreamingBrain`, API Anthropic directe, Haiku seul), 81 appels ; brut
[`seances/bancs/2026-12-11-s4-e-coherence.json`](../seances/bancs/2026-12-11-s4-e-coherence.json).

- **T113, « du gravier et des pigeons ».** La source est le socle de la bouche : « des opinions
  TRÈS tranchées sur des sujets sans enjeu : les pigeons, les ronds-points, le gravier des
  parcs… ». En tour spontané, sans rien à dire, la bouche pose ces exemples autour d'elle. Au
  banc, le nouvel exemple revient de la même façon (« plus calme qu'un dimanche à la sauce
  blanche »), ce qui confirme le mécanisme. Correction : les exemples deviennent des sujets qu'on
  ne voit pas (la sauce blanche, la cuisson des frites, l'heure d'été). La règle des opinions
  absurdes, décidée en atelier, ne change pas (`personas.PERSONA_SOCLE`). La bouche seule, sur les
  trois directions sans objet qui avaient donné les pigeons le 09/12 : 0 sur 9 avant comme après.
  L'invention est rare (3 sur 14 le 09/12), et cet échantillon ne la départage pas.
  **Le relais reste ouvert** : le régisseur qui lit « je vois surtout du gravier et des pigeons »
  dans la transcription en fait un fait de sa situation (« un quai de gravier, entouré de
  pigeons ») et le sujet de sa direction, 3 fois sur 3. Une règle de prompt (« ce que Didier dit
  voir n'en devient pas un fait ») a été essayée : toujours 3 sur 3. Elle est retirée. Aucun filtre.
- **T112, « la flaque me regarde de travers ».** La direction écrite à la main n'existe plus en
  prod : `chat_prompt` n'est publié que par `reflection_node`, depuis la direction du régisseur,
  à laquelle `direction_pour_bouche` ajoute ce que Didier sait de l'objet. Seul le cas
  `e4_spontane` de `banc_s4_0.py` emprunte encore ce chemin. En prod, un texte écrit à la main
  passe par la **consigne de la régie** (`chat_instruction`, page scène). Le régisseur la lit, et
  la bouche aussi. Mesuré sur ce chemin (« Fais une remarque sur la flaque. », 6 tours) :
  « regarde » 0 fois sur 6. Il reste une personnification légère, que le régisseur écrit lui-même
  dans sa direction (« comme si elle l'agaçait », « elle attend quelqu'un ») : « elle me nargue »
  2 fois, « elle m'attend » ou « elle attend quelqu'un » 2 fois. Ce n'est pas un « voir », et rien
  n'est codé pour ça. Une seule réplique est ambiguë : « je la vois pas bien ».
- **Ligne 7 (T114), « s_arreter » jamais choisi en marche.** La ligne que reçoit le régisseur
  quand Didier croise un objet disait encore « s'il en parle, une seule phrase courte, en
  marchant, **sans annoncer qu'il s'arrête** » (lot S1, avant que l'action existe). C'est le seul
  tour où Didier parle de lui-même en marche, et la ligne y interdisait l'arrêt. Une direction du
  banc la recopie mot pour mot. Correction : « s'il en parle en marchant, une seule phrase
  courte ; s'il s'arrête, c'est l'action "s_arreter" » (`reflection.build_messages`). Scène E5
  (Didier vient de dire « je n'y vais pas », la flaque entre) : **0 sur 3 avant, 2 sur 3 après**.
  Dans la scène « flaque » sans refus, c'est toujours 0 sur 12, et c'est cohérent : aucune de ces
  directions ne le fait refuser, il grogne et avance. Une phrase de plus (« il repart de lui-même
  peu après ») a été essayée : 0 sur 12 dans la scène « flaque », 3 sur 3 en E5, soit un écart
  dans le bruit avec la ligne seule. Elle est retirée. Vus au banc, non corrigés : pour « le truc
  en face », le régisseur choisit l'éléphant, qui est à gauche. Après l'arrêt, la bouche du banc
  ignore souvent la direction : le banc ne lui donne ni la question de David ni sa réponse, et
  une fois elle dit voir l'éléphant.

### Décision du 09/12 au soir : un objet lointain, Didier y va par étapes (codé le 10/12, T115)

Séance du 09/12, point 3 : « rapproche-toi » du banc à ~22 m était refusé « pas_ici »
(`objets.garde_geste`, puis le sélecteur), et la bouche disait « le banc est trop loin ».
**Décision** : pas de refus a priori. Un objet connu au-delà de la portée (10 m,
`objets.PORTEE_M`), Didier y va quand même, par étapes bornées, et réévalue à chaque étape jusqu'à
l'atteindre. La borne de 10 m était une précaution de précision de visée, pas de sécurité.

Ce qui est codé (branche `s4-d-regisseur`, commits locaux, aucune sim jouée) :

- **Le tableau** dit `par_etapes` : position sûre (repère `monde` ou `odom`, jamais `robot` ;
  `sigma_m` ≤ 1 m ; objet de carte ou vu il y a moins de 10 s) et distance > 10 m. Il exclut
  `atteignable`. Il est calculé par l'écrivain seul (`didier_perception/tableau.py`) ; absent du fil,
  il vaut faux (sens sûr : refus comme avant).
- **La bouche** laisse passer un `aller_voir` vers un objet `par_etapes` (`garde_geste`). Le sélecteur
  répond « accepted » avec `par_etapes`, et le résultat de l'outil devient « Ton corps est parti :
  c'est loin, il y va par étapes et s'arrête en route pour voir où il en est » (`PARTI_LOIN`,
  `reponse_corps`). « Ce qui t'entoure » ne dit plus « trop loin pour y aller » d'un tel objet.
  « Faire le tour » d'un objet lointain reste refusé.
- **Le sélecteur**, seul décideur du corps, enchaîne des `aller_voir` ordinaires marqués `etape`
  (rang 1, 2…). Chaque étape passe par le même chemin qu'un geste : régisseur, `goto.py`, corps sûr.
  **Le régisseur** arrête une étape à max(arrêt normal, distance − 10 m) : une étape ne peut que
  raccourcir un aller voir, jamais l'allonger (`decisions_gestes.etape_aller_voir`). Il dit aussi
  `derniere` (l'arrêt normal l'emporte). Ses bornes ne changent pas : 40 m (`too_far`), 60 s,
  1,5 × le chemin. Un rang illisible est refusé `invalid`.
- **Réévaluation** à l'arrivée d'une étape qui n'est pas la dernière : le tableau est relu et les
  gardes passent dans cet ordre (`didier_jeu/approche.py`) :
  1. verrou de David : « arrete » ;
  2. superviseur absent ;
  3. refus du corps sûr ;
  4. objet absent ou plus ciblable : « objet_perdu » ;
  5. 5 étapes (`ETAPES_MAX`) : « etapes_max » ;
  6. 300 s depuis le début (`ETAPES_DUREE_MAX_S`) : « etapes_duree » ;
  7. rapproché de moins de 1 m (`ETAPE_PROGRES_MIN_M`) : « sans_progres ».

  Sinon le geste est abandonné et la bouche le dit (`corps/etat.geste` : abandonné, raison en
  clair, chemin cumulé). Une étape refusée ou laissée sans suite par le régisseur abandonne aussi.
  Une réponse sans `derniere` vaut dernière : aucune étape de plus, et la suite finit
  **abandonnée** (« derniere_inconnue »), jamais « arrivé » (relecture Fable, 10/12).
- **Coupure** : tout ce qui annule un geste coupe toute la suite (stop de David, de la console ou
  de la télécommande, e_stop et corps sûr qui font échouer l'étape, Route OFF, nouvel ordre). Un
  stop de Didier ne la suspend jamais : pas de reprise R4 d'une suite, ni de suite lancée par une
  ré-émission R4 (`_hors_atteinte(…, par_etapes_permis=False)`).
- **« Regarde le banc »** (même séance) : la résolution d'un nom préfère désormais l'objet à
  portée à un objet lointain seulement « dans le champ » d'après la carte (`objets.resoudre`).
  Dans `chantiers`, il n'y a qu'un banc (36,2 ; 2,5). Le banc « proche » de la séance n'existe donc
  pas dans le monde : le pivot visait bien le seul banc. **À trancher** : entre deux objets à portée,
  la règle du §6.3 de l'étude objets (le plus proche de l'axe du regard) est gardée. « Préférer le
  plus proche » n'a été appliqué qu'entre à portée et lointain.

**Dans le réel, sans carte**, seul un objet vu peut être `par_etapes`, et il doit avoir été revu
depuis moins de 10 s à chaque réévaluation. Sinon c'est « objet_perdu ». La caméra, fixée au buste,
regarde l'objet en fin d'étape (FACE de `goto.py`). Pas codé, à faire avec le premier objet vu au
sol (O2 et suivants) :

- une courte attente de redétection avant la réévaluation ;
- l'approche par bonds pour un objet vu trop incertain (`sigma_m` > 1 m : étude objets §6.5).

Aujourd'hui, un objet vu entre 10 et 20 m dépasse souvent `sigma_m` 1 m. Il reste donc refusé
comme avant, sauf avec le lidar. Rien de cela ne roule en rue avant le corps sûr et l'odométrie
(préalables du 02/11).

Hors du lot : le « va là » de la console (ordre direct de David) reste un seul `aller_voir`
jusqu'à 40 m, comme avant.

**Relecture adverse Fable (10/12) et corrections** (rien de bloquant : stop, verrou, e_stop tenaient) :

1. **Une étape abandonnée par la route relançait la suite.** Les raisons de `goto.py` (« stalled »,
   « timeout », « off_track », « max_travel », « too_far ») sont celles qui POURSUIVENT la tâche
   de la bouche (`MoveTask.CONTINUE_REASONS`) : le LLM réémettait « aller voir », ordre neuf de David
   pour le sélecteur, et une suite repartait seule, compteurs (5 étapes, 300 s) remis à zéro.
   **Corrigé** : l'abandon ou le refus d'une étape par le régisseur porte la raison **préfixée**
   (`corps_etat.raison_etape` : « etape_stalled »), qui ferme la tâche ; le texte dit reste celui
   de la raison d'origine (`corps_etat.raison_dite`). Test croisé : sélecteur et `MoveTask`.
2. **Au-delà de 40 m, « j'y vais » puis « too_far » en boucle.** **Corrigé** : `par_etapes`
   seulement jusqu'à la borne du régisseur, désormais **source unique**
   (`theatre_contrats.objets.GOTO_MAX_DISTANCE_M`, reprise telle quelle par
   `didier_rehearsal.contracts` ; `goto.py` inchangé). Plus loin : « pas_ici » d'emblée.
3. **Retour seul vers la route depuis 30-40 m.** `_finir` armait la reprise « après geste » à la
   fin d'une suite. **Décidé (prudence roues)** : aucune reprise automatique après une suite par
   étapes, arrivée ou abandon ; David dit go. **Codé** : `Selecteur.loin_de_sa_route`, posé au départ
   de la suite (la reprise déjà armée tombe), levé quand la route revient à « on ». Tant qu'il est
   posé, aucune reprise ne s'arme : ni à la fin de la suite, ni après un stop de Didier ou un
   « regarde » qui la coupe, ni à la fin d'un geste qui la suit (pivot T95 compris).

Mineurs : `derniere` non dite = abandon (ci-dessus) ; tests ajoutés pour un stop de Didier ou un
« regarde » suivi d'une issue « arrived » non finale de l'étape coupée, un nouvel ordre de David et
un pivot T95 en cours de suite, un objet à 55 m et à 40 m pile au tableau. **Non fait** : couper une
étape en vol à 300 s. La borne est lue au départ de chaque étape ; une suite dure donc au plus
300 s plus une étape, elle-même bornée à 60 s par `goto.py`. Couper en vol demanderait un « stop »
de plus, sans gain de sécurité. **Garde « séance »** : laissée telle quelle. Un ordre de David passe
hors séance (R2 ne vise que les initiatives) ; une suite aussi, ses étapes comprises.

**Risque à mesurer en sim** : une étape de 10 m à la vitesse du sim doit tenir dans les 60 s de
`goto.py`. Mesuré à la fumée du 10/12 : 3,2 m en 10 s, donc environ 35 s. Une vitesse réduite
(fader, rue) peut la faire finir en « etape_timeout ». C'est un abandon sûr, mais la suite
s'arrête.

Tests gravés, et une mutation par garde qui les fait rougir :

- `didier_jeu/test/test_approche_par_etapes.py` (24 tests depuis la relecture Fable) ;
- `didier_rehearsal/test/test_director_etapes.py` (14) ;
- `theatre_contrats/test/test_objets.py` (+4) et `test_corps_etat.py` (+1) ;
- `didier_perception/test/test_tableau.py` (+3) ;
- `didier_vision/test/unit/test_move_task.py` (+5, le test croisé du point 1).

**Réplique vérifiée** (10/12, 8 appels, API Anthropic directe ; brut
[`2026-12-10-t115-approche.json`](../seances/bancs/2026-12-10-t115-approche.json)) : code de prod, personnage
« bougon », banc à 22 m `par_etapes`, « Rapproche-toi du banc » et « Va voir le banc, là-bas »,
2 tirages chacun. Résultats :

- `aller_voir` émis 4 fois sur 4 ;
- après `PARTI_LOIN`, Didier dit qu'il y va 4 fois sur 4 (« Vingt-deux mètres, David, pour un banc !
  Bon, j'y vais… ») ;
- jamais « trop loin », jamais d'arrivée prétendue ;
- « boulons » une fois (bougon, T114).

Épreuves à rejouer en sim : `objets`, `a1`, `conversation`, `corps_sur`. L'épreuve `objets` grave
le nouveau contrat depuis le 10/12 (elle était rouge 9/13 sur `d2ea0815` : son E2 testait encore le
refus). **E2a-e**, banc à 22 m :

- accepté `par_etapes`, la garde de la bouche le laisse passer ;
- une première étape arrêtée à au moins la distance moins 10 m (12,3 m attendus) ;
- roues : au plus 10,5 m pour cette étape, arrivée en 75 s au plus ;
- étape 2 envoyée seulement après la fin de l'étape 1.

**E2f-h**, vélo à 45 m : refusé « pas_ici » par la bouche et par le sélecteur, sans « j'y vais » ;
aucun ordre, aucune roue.

## 10. Limites de cette étude

- Le banc du §3.2 est petit (19 appels, un soir, un prompt). La forme recommandée (§3.3)
  **n'a pas été mesurée** : S4-0 peut la faire tomber.
- La liste des fonctions du §7 vient d'une lecture du code de `main` au 07/12 (`c186b621`),
  pas d'un essai de suppression.
- Le conflit entre la piste « cou » de « parle » et un regard tenu est lu dans les fichiers
  (`parle.json`, `gaze_follower_node.py`), pas observé en sim.
- T99 (suivi en accordéon mis en pause) n'est pas de S4 : il attend le premier suivi au sol.
