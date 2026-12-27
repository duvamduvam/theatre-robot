# Chorégraphies de Didier : quatre partitions pour les bugs

*Étude du 26/12/2026 (Fable), demandée par David après la séance des bugs (« l'impact visuel doit
être le plus important possible »). Elle détaille le §11.4 de
[`etude-bugs-theatraux.md`](etude-bugs-theatraux.md) : quatre bugs écrits geste par geste, pour
servir de modèle aux huit. Elle ne traite pas la danse sur une chanson, qui a son étude
([`../etude-danse.md`](../etude-danse.md), cinq questions encore ouvertes).*

## 0. Réponse courte

- Ce qui se voit de loin chez Didier, dans l'ordre : **le corps entier qui tourne**, puis les deux
  bras, puis la tête, puis les lumières. Les yeux et le visage ne comptent qu'à trois mètres.
- Une chorégraphie tient sur **un seul gag**, monté en trois marches : une fois petit, une fois
  plus grand, une fois trop grand. Puis un arrêt net.
- **L'immobilité est le geste le plus fort** : chaque partition a un vrai silence, corps figé,
  d'au moins une seconde et demie.
- Quatre partitions écrites ici : `coupure`, `court_circuit`, `tete_figee`, `mise_a_jour`.
- Limite à connaître : le vrai robot tournera au moins deux fois moins vite que la sim, et ses bras
  presque trois fois (§4). Les partitions sont écrites pour la sim ; le robot en jouera une version
  ralentie, à régler devant lui.

## 1. Ce que le corps sait faire

| Geste | Ce qu'on en voit à dix mètres | Vitesse en sim | Sur le vrai robot |
|---|---|---|---|
| Pivot sur place | tout : 1,50 m de robot qui tourne | 57° par seconde (plafond du corps sûr, arrière non vu) ; un tour complet = 6,3 s | 29° par seconde (plafond du corps sûr), et aucun pivot tant que le lidar ne voit pas les flancs |
| À-coup de pivot (0,2 s d'un côté, retour) | un sursaut du corps, environ 11° | net | mou : 6° au mieux |
| Deux bras ensemble | la silhouette change | 165° par seconde | 60° par seconde annoncés, jamais mesurés |
| Deux bras désaccordés | désordre, panique | idem | idem |
| Un bras seul | un signe | idem | idem |
| Tête | rien de dos ; de face, une intention | très rapide | très rapide |
| Lumières du corps | une couleur, un rythme ; seules visibles la nuit | immédiat | immédiat |
| Yeux, visage | rien au-delà de trois mètres | immédiat | immédiat |

Les roues s'écrivent à la consigne 0,29 au plus (57° par seconde) : au-delà, le corps sûr rabote en
silence et l'angle écrit n'est plus l'angle joué.

Interdits rappelés : ni avance ni recul dans un bug (étude bugs §11.3), jamais un bras seul tendu
levé et tenu, trois flashs par seconde au plus, tête à 30° au plus de chaque côté.

## 2. Cinq règles d'écriture

1. **Un gag par bug.** Si on ne peut pas le dire en une phrase (« sa tête est coincée »), il y en
   a deux.
2. **Trois marches.** Petit, moyen, énorme. Le public comprend à la première, attend à la
   deuxième, rit à la troisième.
3. **Un silence.** Corps figé une seconde et demie au moins, avant ou après le plus gros geste.
4. **Le corps contredit la bouche.** Il dit « tout va bien » pendant que ses roues l'emmènent.
   C'est là que l'exagération est drôle.
5. **Il finit où il a commencé**, face à sa route, bras au repos. La retombée dure deux secondes,
   pas plus : le bug est fini quand on le voit soulagé.

## 3. Quatre partitions

Temps en secondes depuis le début. « G » et « D » : gauche et droite de Didier. Les angles de roues
sont ceux de la sim. La colonne « Il dit » donne l'intention : la phrase est inventée par la bouche
(étude bugs §11.5).

### 3.1 `coupure` (16 s) : « on m'a débranché »

| Temps | Roues | Bras | Tête | Lumières et son | Il dit |
|---|---|---|---|---|---|
| 0 – 0,5 | arrêt net | figés où ils sont | figée | tout s'éteint d'un coup ; sifflement qui descend | (coupé au milieu d'un mot s'il parlait) |
| 0,5 – 2 | — | tombent, l'un après l'autre | pend sur le côté G, lentement | noir | — |
| 2 – 6 | — | — | — | noir, **silence complet** | — |
| 6 – 7 | sursaut : 20° à G et retour | jaillissent tous les deux, retombent à mi-hauteur | revient d'un coup | tout se rallume, blanc ; « hein ? » | — |
| 7 – 9 | quart de tour à G | mi-hauteur, tremblants | cherche à G | lumière qui hésite | il ne sait plus où il est |
| 9 – 12,5 | demi-tour à D, à fond | s'écartent | cherche à D, en retard sur le corps | idem | depuis combien de temps ? qui l'a débranché ? |
| 12,5 – 14,5 | quart de tour à G : retour au cap | redescendent | au centre | couleur normale | il soupçonne quelqu'un dans le public |
| 14,5 – 16 | — | repos | — | normal | — |

Le gag : quatre secondes où il n'y a plus personne. Tout le reste sert à faire sentir ce vide.

### 3.2 `court_circuit` (23 s) : « mes roues ne m'obéissent plus »

| Temps | Roues | Bras | Tête | Lumières et son | Il dit |
|---|---|---|---|---|---|
| 0 – 1 | arrêt net | — | regarde ses roues (en bas n'existe pas : à D puis à G) | un crépitement, une lumière qui saute | « oh » |
| 1 – 2 | à-coup à D, 20° | le D sursaute | — | crépitement | il minimise |
| 2 – 4,5 | à-coup à G, 60°, et retour | les deux sursautent | part à l'opposé | deux crépitements, lumières qui courent | il minimise moins |
| 4,5 – 6,5 | **figé** | en l'air tous les deux, immobiles | de face | lumières fixes, silence | « c'est passé » |
| 6,5 – 13 | un tour complet à G | désaccordés, grands | à l'opposé du sens, comme emportée | tout s'emballe, crépitement continu coupé de trous | il crie qu'on l'arrête |
| 13 – 19,5 | un tour complet à D, les bras deux fois plus vite | désaccordés, l'autre rythme | idem, autre côté | idem | il a le tournis, il accuse ses roues |
| 19,5 – 21 | deux à-coups de plus en plus petits | retombent par saccades | revient | les lumières ralentissent | — |
| 21 – 23 | — | repos | un dernier petit tour d'horizon | normal ; un dernier « clac » | il vérifie que personne n'a vu |

Le gag : le faux calme de 4,5 à 6,5 s. Sans lui, les deux tours ne sont que de l'agitation.

### 3.3 `tete_figee` (20 s) : « ma tête est coincée »

| Temps | Roues | Bras | Tête | Lumières et son | Il dit |
|---|---|---|---|---|---|
| 0 – 1 | arrêt net | — | part à G, à fond, et s'y bloque ; « clac » | visage gelé | — |
| 1 – 3 | — | — | deux petits essais de retour, ratés (2° puis revient) | grincement court à chaque essai | il constate |
| 3 – 5 | pivot de 30° à D : le corps tourne pour ramener le regard devant | — | **reste à G** : il regarde donc toujours de travers | grincement | il a une idée |
| 5 – 7 | encore 60° à D | commencent à aider : poussent vers le haut ensemble | reste à G | — | il insiste |
| 7 – 10 | encore 120° à D, vite | trois efforts des deux bras | reste à G | grincement long | il force, il accuse le vent ou un passant |
| 10 – 12 | **figé**, dos au public de départ | retombent | — | silence | il abandonne, vexé |
| 12 – 13 | — | — | revient toute seule au centre, d'un coup ; « clac » | visage surpris | « ah » |
| 13 – 17,5 | 210° à G : retour au cap, d'une traite | — | droite | normal | il fait comme s'il l'avait fait exprès |
| 17,5 – 20 | — | repos | un tout petit essai à G, prudent, et retour | — | — |

Le gag : il tourne tout le corps pour regarder devant, et plus il tourne, plus il regarde ailleurs.
La tête qui se débloque seule quand il a renoncé est la chute.

### 3.4 `mise_a_jour` (20 s) : « ne m'éteignez pas »

| Temps | Roues | Bras | Tête | Lumières et son | Il dit |
|---|---|---|---|---|---|
| 0 – 1,5 | arrêt net | garde-à-vous : les deux à mi-hauteur, raides | droite, fixe | lumière bleue fixe ; trois bips | il annonce sa mise à jour, voix de machine |
| 1,5 – 9,5 | huit crans de 30° à G, un par seconde, secs | raides | fixe | un bip par cran ; un ruban se remplit d'un huitième à chaque cran | il compte, s'impatiente, s'excuse auprès du public |
| 9,5 – 12,5 | **bloqué** : trois faux départs de 5° qui reviennent | raides, un tremblement | — | le même bip, trois fois, de plus en plus aigre | « ça n'avance plus », il supplie qu'on ne l'éteigne pas |
| 12,5 – 13,5 | — | — | regarde à D, à G : il guette quelqu'un | — | — |
| 13,5 – 16 | les quatre derniers crans d'un seul coup, 120° | — | — | quatre bips collés ; ruban plein, vert | soulagement |
| 16 – 17,5 | — | se relâchent d'un coup | un tour d'horizon | petite musique de fin | il essaie sa nouvelle version |
| 17,5 – 20 | — | un bras, puis l'autre, à mi-hauteur et retour | — | normal | « aucune différence », déçu |

Le gag : la barre de progression, c'est lui. Le tour complet le ramène à son cap sans retour à faire.

### 3.4 bis Les deux scènes refaites après la séance du soir (T200, 26/12)

`faux_redemarrage` (20 s) : « cinq sur cinq »

| Temps | Roues | Bras et tête | Visage et son | Il dit |
|---|---|---|---|---|
| 0 – 2 | arrêt net | les bras tombent, la tête pend | noir ; mise sous tension | — |
| 2 – 7,6 | 4 : 46° à G ; 5 : retour | 1 : bras G ; 2 : bras D ; 3 : la tête | compteur 1/5 à 5/5, un bip par pièce | — |
| 7,6 – 9 | — | — | 5/5, barre pleine, quatre bips | il n'en revient pas |
| 9,6 – 16,2 | 86° à G, 172° à D, retour | bras désaccordés, tête à l'opposé | fête | il les essaie toutes à la fois |
| 16,4 – 20 | — | un bras pend ; « clonk » | étonné | une pièce est retombée |

`begaiement` (19 s) : « c'était voulu »

| Temps | Roues | Bras et tête | Visage et son | Il dit |
|---|---|---|---|---|
| 0 – 2,2 | arrêt net | tête et bras butent avec la syllabe | « je, je, je, je suis là » | — |
| 2,4 – 5 | trois à-coups de 20° du même côté | un sursaut à chacun | court-jus à chacun | — |
| 5,4 – 9 | retour | — | — | il s'excuse, c'était voulu |
| 9 – 16,1 | trois à-coups de 29°, puis 172° dans l'autre sens, retour | les deux bras | tout s'emballe | ça le reprend |
| 16,4 – 19 | — | bute encore, plus grand | « je, je, je, je suis là » | — |

### 3.5 Ce que les fichiers jouent autrement (lot B5c, 26/12)

| Ligne de la partition | Joué | Pourquoi |
|---|---|---|
| « blanc », « bleue fixe », « lumières fixes », « vert » | scintillement cyan, respiration bleue, respiration verte | aucune lumière enregistrée n'est blanche ni fixe ; en créer une demande sa validation en sim |
| « un ruban se remplit d'un huitième à chaque cran » | le visage « mise a jour » avance en quatre images pendant les huit crans | pas de ruban de progression |
| les bras « s'écartent » | un vers l'avant, un vers l'arrière | un bras n'a qu'un axe, d'avant en arrière |
| `mise_a_jour`, crans de 30° et 120° | 31,5° (0,55 s) et 112° (1,95 s) ; il finit environ 25° avant son cap en sim | les pistes sont lues tous les 50 ms : un cran de 0,524 s durait 0,50 ou 0,55 s selon le départ ; et le corps glisse de 6 à 8 % |
| `mise_a_jour`, silence | 1,6 s (11,9 à 13,5 s), la tête ne guette qu'à 12,5 s | §2 demande 1,5 s au moins |

La colonne « Il dit » n'est pas codée (lot B5d).

## 4. Du simulateur au vrai robot

| Point | En sim | Sur le robot | Ce que ça change |
|---|---|---|---|
| Vitesse de pivot | 57° par seconde | 29° par seconde au plus, plafond du corps sûr | un tour complet prend 12 s, plus que la durée permise d'un pivot : les tours deviennent des quarts de tour |
| Pivot | permis | refusé tant que les flancs ne sont pas vus | sur le robot, d'abord les versions sans roues |
| Bras | 165° par seconde | 60° annoncés | les « jaillissent » deviennent des montées d'une seconde |
| Masse | sans effet | 50 kg qui changent de sens | les à-coups secs sont à essayer hors sol d'abord |

Les partitions gardent leur dessin (trois marches, un silence, la chute) ; les angles et les durées
se règlent devant le robot.

## 5. Suite

Ces quatre partitions sont la spec du lot B5c pour leurs bugs ; les quatre autres (`bras_en_greve`,
`faux_redemarrage`, `begaiement`, `tic`) s'écrivent sur le même moule après la première séance.
