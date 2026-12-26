# Chorégraphies musicales : quatre numéros pour Didier

*Étude du 26/12/2026 (Opus), demandée par David. Elle donne le contenu ; la technique (être sur le
temps, compiler une danse en séquence) reste dans [`../etude-danse.md`](../etude-danse.md). Les
gestes, leurs vitesses et les règles d'écriture viennent de
[`etude-choregraphies.md`](etude-choregraphies.md).*

## 0. Réponse courte

- Quatre numéros courts, de 30 à 45 secondes, sur des chansons déjà présentes dans les archives du
  spectacle : **le gendarme**, **le slow**, **le héros au ralenti**, **le rock qui déraille**.
- Un numéro n'est pas une chanson entière. C'est **un personnage, un gag, une chute**.
- Didier danse **à l'arrêt**, en pivotant sur place : mêmes roues et mêmes bornes que les bugs.
  Danser en suivant David reste un chantier à part.
- Commencer par **le gendarme** : tempo net, gestes raides, donc faits pour lui.
- Avant tout : mesurer en sim le retard entre le départ du son et le premier geste (§5).

## 1. Le choix des musiques

Onze fichiers analysés le 26/12 (librosa 1.1). Les titres sont ceux des fichiers : les chansons ont
été mesurées, pas écoutées. À David de confirmer que chacune est bien celle qu'il croit.

| Fichier | Tempo | Régularité (écart entre temps) | Ce qui change dans le morceau | Retenu |
|---|---|---|---|---|
| `tactique-du-gendarme` | 129 | 24 ms | parties à 30, 43 et 58 s ; premier temps bien marqué | **oui** |
| `reality` | 76 (un temps sur deux des 152 mesurés) | 19 ms | calme de 27 à 40 s, puis ça s'ouvre | **oui** |
| `le-professionnel` | 96, par groupes de trois | 25 ms | presque rien, montée franche à 39 s, tout retombe à 107 s | **oui** |
| `great-balls` | 108 ou 161 selon la mesure : à trancher à l'oreille | 16 à 32 ms | parties à 13, 22 et 35 s | **oui** |
| `cirque` | 129 | 11 ms | très régulier, sans rupture nette | réserve : entrée ou sortie |
| `caca-kaki`, `annie`, `game-show1` | 136, 129, 161 | 10 à 19 ms | peu de contraste | réserve |
| `all-you-need-is-love`, `Indian-summer` | 103 | 24 à 28 ms | premier temps peu net | non |
| `lacrimosa` | 129 (douteux) | 29 ms | pas de pulsation à taper | non pour danser, belle pour une mort de bug |

## 2. Ce que Didier peut faire en un temps

| Geste | Slow (76) | Ralenti (96) | Gendarme (129) | Rock (161) |
|---|---|---|---|---|
| Durée d'un temps | 0,79 s | 0,63 s | 0,47 s | 0,37 s |
| Pivot en un temps, sim | 45° | 36° | 27° | 21° |
| Pivot en un temps, vrai robot (au mieux) | 23° | 18° | 13° | 11° |
| Bras en un temps, vrai robot (annoncé) | 47° | 38° | 28° | 22° |

Le tempo se tape avec la tête, les lumières et le visage. Les bras marquent la mesure. Les roues
font les phrases : un quart de tour demande quatre temps chez le gendarme, deux dans le slow.

## 3. Les quatre numéros

Les secondes sont celles de la chanson. « G » et « D » : gauche et droite de Didier.

### 3.1 Le gendarme (`tactique-du-gendarme`, de 0 à 45 s)

**Personnage :** un agent de circulation trop fier. **Gag :** il règle un trafic qui n'existe pas.

| Chanson | Mesures | Roues | Bras | Tête | Lumières |
|---|---|---|---|---|---|
| 0 – 15 s | 1 à 8 | — | un bras à mi-hauteur sur chaque premier temps, G puis D | hoche raide, un temps sur deux | bleu, un éclat par mesure |
| 15 – 30 s | 9 à 16 | quart de tour toutes les deux mesures : il fait les quatre coins du carrefour | les deux battent le « passez, passez » | précède le corps d'un temps | bleu et rouge en alternance |
| 30 – 32 s | 17 | **arrêt net** | les deux levés : « halte ! » | fixe le public | rouge fixe |
| 32 – 43 s | 18 à 23 | petits demi-pivots G et D, de plus en plus larges | désaccordés : il s'emmêle | cherche qui passer d'abord | s'affole |
| 43 – 45 s | 24 | se remet face au public | retombent | un seul hochement, digne | bleu |

**Chute :** il a créé un embouteillage tout seul, et il en est très content.

### 3.2 Le slow (`reality`, de 27 à 66 s)

**Personnage :** Didier amoureux. **Gag :** il invite quelqu'un, ou quelque chose, à danser : un
passant, une poubelle, un réverbère.

| Chanson | Roues | Bras | Tête | Lumières |
|---|---|---|---|---|
| 27 – 40 s | se balance : 15° à G, 15° à D, un côté toutes les deux secondes | montent lentement à mi-hauteur, les deux, et enlacent le vide | penche du côté du balancement | rose, très doux, respire |
| 40 – 53 s | un tour complet, lent, en huit pas | gardent l'étreinte | posée de côté, ne bouge plus | s'ouvre, rose et or |
| 53 – 60 s | **ne bouge plus** | se resserrent un peu | se redresse et regarde sa ou son partenaire | un seul point de lumière qui bat |
| 60 – 66 s | s'écarte d'un petit pivot, gêné | retombent d'un coup | se détourne, revient | normal |

**Chute :** il se rend compte qu'on le regarde. C'est le numéro le plus proche du Didier de la pièce,
amoureux de tout le monde, et le seul qui fasse participer quelqu'un sans le toucher.

### 3.3 Le héros au ralenti (`le-professionnel`, de 26 à 60 s)

**Personnage :** le héros de cinéma blessé. **Gag :** une lenteur sublime, pour un geste minuscule.

| Chanson | Roues | Bras | Tête | Lumières |
|---|---|---|---|---|
| 26 – 39 s | — | un seul, à mi-hauteur, avance vers un objet imaginaire, treize secondes pour l'atteindre | suit la main | blanc froid, très bas |
| 39 – 52 s (la musique s'ouvre) | demi-tour majestueux, d'un trait lent | les deux s'écartent, comme une cape | en retard sur le corps, puis fixe l'horizon | pleine lumière |
| 52 – 57 s | s'effondre en trois à-coups | tombent, l'un puis l'autre | pend | s'éteint par morceaux |
| 57 – 60 s | — | un bras se relève à moitié et retombe | un œil se rouvre | un dernier point, qui refuse de mourir |

**Chute :** il n'en finit pas de mourir. Peut enchaîner sur `coupure`.

### 3.4 Le rock qui déraille (`great-balls`, de 0 à 36 s)

**Personnage :** le chanteur de rock. **Gag :** le corps va plus vite que lui.

| Chanson | Roues | Bras | Tête | Lumières |
|---|---|---|---|---|
| 0 – 13 s | — | jouent du piano, petits gestes alternés | bat la mesure | un éclat par mesure |
| 13 – 22 s | petits à-coups G et D | piano de plus en plus large | bat un temps sur deux, à fond | rouge et orange, elles courent |
| 22 – 25 s | **figé** | en l'air tous les deux | de face | blanc fixe |
| 25 – 35 s | un tour et demi à G | désaccordés | emportée à l'opposé | tout s'emballe |
| 35 – 36 s | arrêt net | retombent | tombe de côté | noir |

**Chute :** il a grillé. C'est l'entrée idéale du bug `court_circuit` : la danse casse, le bug naît.

## 4. Règles communes

- **Roues :** pivots sur place seulement, par le même chemin et avec les mêmes bornes que les bugs
  ([étude bugs §11.3](etude-bugs-theatraux.md)). Didier s'arrête avant de danser et repart après.
- **Bras :** jamais un bras seul tendu levé et tenu. Les bras uniques des numéros restent à
  mi-hauteur.
- **Lumières :** trois éclats par seconde au plus. Un éclat par temps passe jusqu'à 180 à la minute.
- **« Stop » pendant la chanson :** au casque, Didier l'entend. Sur le robot, la musique sort de son
  corps et couvre le micro : la voix ne suffira pas, l'arrêt se fait par la télécommande ou la page.
  À dire à toute personne qui l'accompagne.
- **Bras du vrai robot :** 45 secondes de gestes répétés, échauffement jamais mesuré. Mesure de
  courant avant le premier essai long (étude danse §7).
- **Droits :** ces chansons sont du répertoire. En public, elles se déclarent comme les autres
  musiques du spectacle (étude danse §4.5). Les fichiers restent dans les audios privés, jamais dans
  le dépôt.

## 5. Suite

| Lot | Contenu | Préalable |
|---|---|---|
| C0 | mesurer en sim le retard entre le départ du son et le premier geste, sur dix lancements | le son des séquences sort en sim depuis le 25/12 : possible maintenant |
| C1 | l'outil qui transforme une danse écrite en mesures en séquence ordinaire (lot D0 de l'étude danse) | C0 |
| C2 | **le gendarme**, vu par David en sim, au casque | C1, et les roues des bugs (lot B5b) |
| C3 | les trois autres, si le gendarme plaît | C2 |

Le lot C2 vient après la séance des bugs refaits : même chemin de roues, déjà relu et essayé.

## 6. À David

1. **Quels numéros gardes-tu, et y a-t-il une chanson que tu veux absolument ?** N'importe quel
   fichier convient : mesurer son tempo prend quelques secondes.
2. **Qui lance la danse ?** Avis : toi d'abord, par un bouton. Didier de lui-même plus tard, comme
   pour les bugs.
