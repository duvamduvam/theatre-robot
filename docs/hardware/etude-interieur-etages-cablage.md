# Intérieur du torse : étages coulissants, implantation et passage des câbles

**Étude du 2026-11-06, proposée — c'est l'étape 2 du
[`plan-refonte-electrique.md`](plan-refonte-electrique.md) (« implantation sur papier »), avec
l'ossature de l'étape 3 (cahier de câblage) et le modèle de l'étape 5 (étages).** Elle
part du [`releve-2026-11-05.md`](releve-2026-11-05.md) et des décisions des 05 et 06/11, et
elle ne revient sur aucune. **Implantation et chemins de câbles à jour : §12 (étude du 04/12)**,
qui remplace les §3 et §5 là où ils se contredisent. **Rien ici n'est mesuré** : la liste des mesures qui ferment
l'étude est au §7, et aucune plaque ne se découpe avant.

Pièces jointes :

| Fichier | Ce que c'est |
|---|---|
| [`schema-interieur-niveaux.svg`](schema-interieur-niveaux.svg) | le torse en coupe, niveau par niveau, avec les deux colonnes montantes |
| [`cablage/bornier-distribution.png`](cablage/bornier-distribution.png) | **le plan simple** : une ligne par tension, borniers verts 5,08 et cosses à vis, généré par `cablage/schema_bornier.py` depuis le cahier ; demandé par David le 07/11, à préférer pour lire la distribution ; depuis le 03/12 : rangées de la boîte de distribution puis de la caisse |
| [`cablage/schema-alim.svg`](cablage/schema-alim.svg) | la distribution d'énergie câble par câble, plus et masses, générée depuis le cahier par `cablage/schema_alim.py`, en trois colonnes caisse / boîte de distribution / charges (un seul point de distribution, 03/12) ; pointillés = câbles absents du cahier, proposés le 07/11 |
| [`cablage/schema-dessus.svg`](cablage/schema-dessus.svg) | les quatre boîtes imprimées vues de dessus (contrôle, audio, caisse, moteurs), dessinées comme des grilles (rangées au pas de 20 mm, colonnes C1/F1/C2/F2/C3), avec les 71 lignes de puissance et de masse partant de leur emplacement ; croisements dessinés en pont ; générée par `cablage/schema_dessus.py` (grilles du torse lues dans `longueurs.py`, celles de la caisse et des moteurs recopiées du README des plans) |
| [`cablage/cahier-cablage.csv`](cablage/cahier-cablage.csv) | **le cahier de câblage** : 105 lignes (14/12, retours de masse compris), une par fil ; `cablage/check_cablage.py` vérifie section contre fusible (0 erreur) ; longueurs calculées par `cablage/longueurs.py`, aucune à mesurer |
| `~/Nextcloud/dev/didier/plans/elec/etages/` (dépôt `didier`, hors de ce dépôt) | le modèle paramétrique OpenSCAD des plaques et des rails, rendus et DXF de démonstration |

---

## 0 bis. Cadre de l'étude complète — semaine du 10/11 (David, 08/11)

**Commande de David.** « Ça doit être super clean, c'est un peu ma carte de visite. Pro et
design. » L'intérieur de Didier se montre : à un technicien de salle, à un partenaire, en
photo. L'étude complète livre donc **des visuels de toute l'organisation interne**, pas
seulement des cotes. Trois exigences nouvelles s'ajoutent au cadre du §1, sans en retirer :

1. **Propre à montrer.** Aucun fil en l'air, aucune surlongueur lovée, aucune épissure :
   goulottes ou peignes imprimés dans les deux colonnes, faisceaux gainés, une couleur par
   tension (§5.3), étiquette Marklife à chaque bout, visserie et entretoises d'une seule
   famille, cartes alignées sur une même trame. Ce qui n'est pas beau est suspect : un
   faisceau désordonné cache toujours un fil qu'on ne sait plus suivre.
2. **Maintenable seul, sans démonter** (règle 6 du plan, grille §2 bis) : l'implantation est
   déroulée contre la grille avant d'être figée. Accès technique porte ouverte seulement ;
   en façade : coup-de-poing, armement, général, prise de charge, voltmètre.
3. **LED de contrôle en couleur**, lisibles porte ouverte, pour voir d'un coup d'œil ce qui
   est alimenté : **une LED par rail sur les boîtes de distribution**, dans la couleur du
   code des fils (rouge 24 V permanent, orange 24 V moteurs, jaune 12 V, violet 12 V audio,
   bleu 5 V contrôle et 5 V vision), chacune derrière son fusible — une LED éteinte = fusible
   sauté ou domaine isolé. Plus deux LED d'état sur la carte Sécurité : **chaîne d'arrêt armée**
   (vert) / **arrêt** (rouge), et **vie du Pi 4** (clignotant). Sur 24 V, résistance série
   calculée pour 2 mA (≈ 12 kΩ, 0,06 W) ; LED 3 mm en façade des boîtes, perçage prévu dans le
   modèle `plans/elec/bornier-distribution`. Rien de plus : une rangée de LED qui clignotent
   sans raison n'est plus un tableau de bord.

**Étages : PMMA coulé 5 mm fraisé à la CNC** (David, 08/11 — change l'avis D2 du §4.3, qui
préférait le laser). Conséquences : rayons intérieurs ≥ rayon de fraise (3 mm, à mettre en
paramètre du modèle), contour et trous en une passe, plaque bridée sur martyr ; **la CNC
d'eMode fait 300 × 180 mm, une plaque de 212 × 167 y entre de justesse** — à confirmer avec
la machine réelle avant de dessiner la plaque au maximum des pans. PMMA coulé obligatoire
(l'extrudé fond et colle à la fraise).

**Livrables de l'étude complète**, tous dans ce dossier et `plans/elec/` :

| Livrable | Forme | Outil |
|---|---|---|
| Vue éclatée du torse : 4 niveaux + porte, chaque élément à sa place | rendu 3D | OpenSCAD, modèle `etages/etage.scad` étendu en « montage complet » avec fantômes de tous les éléments du §2 |
| Une vue de dessus par niveau, cotée, avec chemins de câbles et colonnes | PNG + DXF | idem, projection par niveau |
| Façade et porte ouverte : ce qu'on voit, ce qu'on touche (interrupteurs, LED, fusibles, ports) | dessin 2D | SVG généré, comme `cablage/bornier-distribution.svg` |
| Schéma de câblage par niveau, dérivé du cahier (repères, couleurs, sections) | SVG | `cablage/schema_*.py` existants, étendus |
| Grille de maintenabilité remplie, geste par geste | tableau | plan §2 bis |
| Par carte : bord de sortie de chaque connecteur, droit ou coudé, hauteur libre | tableau | entrée de la session de corrections PCB |
| Fichiers de découpe des étages | DXF | `etage.scad`, après mesures et gabarit carton |

**Préalable non négociable : les mesures M1-M13 du §7.** Sans elles, les visuels seraient
des hypothèses dessinées proprement, ce qui est pire qu'un croquis. La séance commence par
le robot, pas par l'écran. Une feuille de mesures imprimable est à produire en premier.

## 0. En bref

1. **Cadre fixé par David le 06/11** (§1) : toute la hauteur du torse est reprise, de la
   tête aux roues ; le torse est un **octogone** ; les plaques restent dans les **cinq pans
   fixes** ; elles **coulissent** sur rails et sortent **par la porte audio**.
2. **Une fonction par niveau** (§3) : caisse basse = 24 V et moteurs ; coffre = conversion,
   distribution, réseau, odométrie ; étage milieu = audio et modules ; étage haut = logique et
   sécurité, les deux Pi suspendus dessous. Tout ce qui n'est pas sur une plaque est **debout
   sur un pan**, sur un support imprimé : plus rien ne tient par ses fils.
3. **Trois familles de câbles, deux colonnes montantes** dans les coins arrière, l'audio par
   la charnière seulement (§5). Chaque étage se sort en débranchant des fiches qui regardent
   la porte ; les colonnes passent dans des encoches et ne touchent jamais la plaque.
4. **Masse en étoile** sur une barre dans le coffre, une cosse par domaine (§6) : c'est la
   réponse aux quatre questions laissées ouvertes le 05/11.
5. **Deux incohérences à lever par la mesure** avant tout dessin définitif (§7) : la plaque
   actuelle fait 212 mm de large alors qu'un pan mesuré fait 130 mm utiles (les rails iront
   peut-être sur les montants bois, pas sur les pans) ; et 167 × 212 n'est pas la cote d'un
   octogone régulier.

---

## 1. Cadre : ce que David a tranché le 06/11 (ne pas re-trancher)

| Question | Réponse de David | Conséquence |
|---|---|---|
| Périmètre | **Tout l'intérieur** : étages, coffre des alims, caisse basse | le pack devient extractible, le relais 40 A et le fusible général ont une place, les convertisseurs un support |
| Forme | **Octogone**, pas hexagone — « c'est un octogone, pardon » | `overview.md` corrigé le même jour ; 8 pans de sapin 18 mm, dont **3 pans avant = la porte audio** |
| Emprise | **Même emprise qu'aujourd'hui, dans l'octogone, sans dépasser les 5 pans** | plaque = contour des 5 pans fixes, bord droit au bout des pans latéraux, jamais dans le volume de la porte |
| Démontage | **Coulissant sur rails** | deux rails sur les deux supports verticaux parallèles à l'axe de sortie ; la plaque flotte, rien de vissé dans le plexi |
| Ouverture | **Par la porte audio** | les fiches des cartes regardent la porte ; le faisceau audio de la porte doit laisser passer une plaque |
| Câbles | **De la tête aux roues** | colonnes jusqu'au cou et aux épaules, boucle de service pour la rotation du tambour de la bouche |

Décisions antérieures qui s'appliquent telles quelles : pile **Puissance sur Sécurité** en
haut, **Moteurs en zone audio** avec la carte Audio, nappe Sécurité-Moteurs < 30 cm (05/11) ;
**ASME (bras et cou) sur le pack 24 V** après le relais 40 A ; **SD-150B-12 dédiée à l'audio**,
verticale sur la paroi du coffre près de la porte ; SD-50B-12 gardée pour les yeux et la
boucle d'arrêt ; deux SD-50B-5, une par Pi (12/09) ; refonte **avant** tout roulage au sol.

---

## 2. Ce qu'il faut loger

Tout ce qui doit avoir une place, avec ce qu'on sait de son encombrement. Une case vide est
une mesure à faire (§7). « Niveau » est la proposition du §3.

| Élément | Encombrement connu | Fixation prévue | Niveau |
|---|---|---|---|
| Pack 18650 + BMS Daly | **7S** Li-ion, BMS 60 A décharge / 30 A charge, port commun (étiquette lue le 28/12) ; un fil « − » pris directement sur les cellules, avant le BMS, est à supprimer | tiroir ou berceau extractible | caisse basse |
| Fusible général + relais 40 A + barre 24 V | relais : modèle **non lu**, courant de bobine à mesurer | platine imprimée près du pack | caisse basse |
| SmartDrive40 ×2 | une carte lue, l'autre devinée ; bornier vert | vissées sur platine, câble de commande blindé | caisse basse |
| Chargeur Victron Blue Smart 24/5 IP65 | boîtier à liseré bleu, posé en vrac | **rangé** sous l'étage 320, sorti pour charger (28/12, §12.14) ; **prise de charge en panneau** | torse |
| Capteurs d'odométrie LJ18A3 ×2 + disques | berceau v5.1 dessiné (M18) | sur les paliers | caisse basse |
| SD-50B-5 ×2, SD-50B-12 | 159 × 97 × 38 chacune (fiche) | **debout**, 38 mm de pan chacune, support `support-sd50b5` (2 joues, PETG) | coffre |
| SD-150B-12 (à acheter) | 199 × 110 × 50 (fiche) | debout, même principe, support à dessiner (4 cm plus long) | coffre, paroi côté porte |
| Boîte de distribution du coffre (24 V permanent, 12 V, 5 V) | décidé par David le 07/11 : support imprimé comme la boîte grise, fils soudés au dos, borniers verts ; porte-fusible 5×20 de panneau à choisir | `plans/elec/bornier-distribution`, 126,2 × 133,25 × 30 | coffre |
| Boîte de distribution moteurs (24 V après relais) | même principe ; les 25 A passent par des cosses M5 et un fusible à lame en ligne | `plans/elec/bornier-distribution`, 86,2 × 89 × 30 | caisse basse |
| Routeur RUT955 | support en conception (`plans/supports/support-teltonika-rut955`), face avant vers la porte | debout sur la tranche | coffre |
| Carte Odométrie | 92 × 84 | entretoises M3 sur le coffre (décision 02/09) | coffre |
| Carte Audio | 100 × 100, entraxe 90 × 90 | entretoises M3 traversantes | étage milieu |
| Carte Moteurs | 100 × 100 | idem, **à l'aplomb de la pile** | étage milieu |
| VoiceTone C1 | boîtier à molettes, **non mesuré** | support imprimé sur un pan, molettes accessibles | pan, hauteur milieu |
| Récepteur Shure BLX4 | demi-rack, support `support-blx` déjà dessiné (2024) | sur un pan | pan, hauteur milieu |
| Pile Puissance sur Sécurité | 2 × 100 × 100, hauteur de pile **non mesurée** (modules enfichés, entretoises) | entretoises M3 traversantes | étage haut |
| Pi 4 + Pi 5 | plaque mère 109 × 172, **≥ 45 mm libres dessous** (`support-rpi4-rpi5`) | suspendus sous la plaque, traîneaux, poignées vers la porte | sous l'étage haut |
| Lidar 2D (décidé 02/11, à acheter) | support `support-lidar-c1` existe | à placer — **emplacement non décidé** | hors torse probablement |
| Mixette, ampli Focal, 3 HP, isolateur | sur la porte, inchangés | — | porte |
| Dos : 2 boutons + 2 LED ; coup-de-poing ; bouton d'armement | **emplacements à trouver** pour les deux derniers | — | pans |

**Budget de place, ordre de grandeur.** Un étage de 212 × 167 reçoit deux cartes de 100 côte
à côte, avec 4 à 10 mm entre elles selon la largeur réelle : c'est le point D3, à trancher au
gabarit carton. Un pan utile de 130 mm (mesure du 12/09) prend **trois convertisseurs debout**
(3 × 38 = 114 mm) qui avancent de 97 mm dans le volume : les quatre convertisseurs tiennent
sur deux pans du coffre. Rien n'est donc impossible en surface ; ce sont les **hauteurs
libres** qui ne sont pas connues (§7).

---

## 3. Implantation niveau par niveau

Voir [`schema-interieur-niveaux.svg`](schema-interieur-niveaux.svg). Du bas vers le haut, du
plus lourd et du plus bruyant au plus fragile.

### 3.1 Caisse basse — 24 V et moteurs, rien d'autre

- **Pack au fond de la caisse, fixé par sa patte métallique** (fait sur mesure, bas = équilibre ;
  David, 21/11) : il ne remonte pas par le torse. Le BMS reste accessible (Bluetooth pour
  l'indicateur de batterie, branche A0 de l'étude odométrie).
- **La caisse n'a pas de dessus : elle s'ouvre directement sur l'octogone du torse** (David,
  21/11). Les câbles montent sans passe-fil ni traversée de tôle ; la chaleur des convertisseurs
  monte dans le bas du torse (rails et supports en PETG, pas en PLA).
- **Fusible général** sur le + du pack, puis **relais 40 A** au plus près, sur une platine
  imprimée : le chemin pack → fusible → relais → barre « 24 V moteurs » fait quelques
  centimètres de câble de 6 mm².
- **Deux barres 24 V** : *permanente* (avant le relais : convertisseurs, routeur, chargeur) et
  *moteurs* (après le relais : SmartDrive ×2, ASME ×3). Tout ce qui doit survivre à un arrêt
  d'urgence est sur la permanente ; tout ce qui bouge est sur l'autre. **C'est la règle qui
  rend les bras et le cou coupés par le coup-de-poing** — ils ne l'ont jamais été.
- SmartDrive40 ×2 sur platine, **câble de commande blindé à embouts** à la place du câble
  réseau dégainé (anomalie 1 du relevé). La borne à leviers flottante et le connecteur de
  panneau pendant disparaissent (anomalie 2).
- **Prise de charge en panneau**, chargeur rangé à bord (§12.14) : on ne rouvre plus la caisse pour charger.
- Le boîtier perforé sombre non identifié : s'il est un convertisseur, il monte au coffre
  (mesure M4 du relevé).

### 3.2 Coffre des alims — conversion, distribution, réseau, odométrie

- Les **quatre convertisseurs debout sur les pans**, chacun sur deux joues imprimées (le
  support SD-50B-5 existe ; à décliner pour la SD-150). La **SD-150B-12 sur la paroi côté
  porte**, au plus près de l'ampli (décision du 06/11). Les trois SD-50 sur le pan opposé ou
  le pan arrière : loin de l'audio.
- **Bloc 24 V permanent** : porte-fusibles à lames, une voie par convertisseur et une pour le
  routeur, avec la **barre de masse en étoile** à côté (§6).
- Routeur sur son nouveau support, **deux RJ45 branchables**, face avant vers la porte.
- Carte Odométrie sur entretoises, près du passe-fil des capteurs (ses deux câbles descendent
  aux roues).
- Le **bornier gris imprimé disparaît** : ses départs 12 V et 5 V sont repris par les fusibles
  de la carte Puissance, alimentée par un seul tronc de 6 fils (J20).
- **Plancher du coffre : trois passe-fils à œillet** (colonne puissance, colonne logique,
  capteurs d'odométrie). Les surlongueurs lovées sous l'étage disparaissent : chaque fil est
  coupé à la longueur du cahier.

### 3.3 Étage milieu — audio et modules

- **Carte Moteurs à l'aplomb de la pile** (nappe Sécurité-Moteurs verticale, < 30 cm) ;
  **carte Audio côté charnière** (son 12 V et ses RCA sortent par là).
- **VoiceTone C1 et BLX4 sur les pans**, pas sur la plaque : la plaque est pleine avec deux
  cartes, et ces deux appareils ont des molettes et des antennes qu'il faut atteindre. Le
  VoiceTone perd sa sangle ; le support BLX4 dessiné en 2024 se réutilise s'il tient le
  récepteur à la bonne hauteur.
- L'abaisseur LM2596 de l'ancienne carte disparaît (prévu).

### 3.4 Étage haut — logique et sécurité

- **Pile Puissance sur Sécurité** sur quatre entretoises traversantes, fusibles et LED
  visibles à travers le plexi.
- **Les deux Pi sous la plaque**, sur le support à traîneaux déjà conçu : ses six vis à bois
  deviennent des M3 traversants, les poignées sortent **côté porte**. La **nappe GPIO** monte
  par une lumière de la plaque jusqu'à J1 de la carte Sécurité (repère rouge = broche 1 des
  deux côtés : incident du 04/11).
- **Hauteur nécessaire** : 45 mm sous la plaque (ventirad) + 5 mm de plaque + la hauteur de la
  pile avec ses modules enfichés (non mesurée). C'est le niveau le plus contraint : mesure M5.

### 3.5 Tête, cou, bras

- Les câbles de la tête (servos des yeux, rubans LED, ReSpeaker, caméra d'essai) montent par
  les colonnes jusqu'à la tablette blanche, puis **le long de l'arceau sous gaine tressée**
  avec un serre-câble tous les 10 cm. Plus de torsades libres le long du montant.
- **Le tambour de la bouche tourne** (ASME du cou) et porte les panneaux de LED de la bouche :
  le câble des LED et le signal data traversent une pièce mobile. **Boucle de service**
  dimensionnée sur la course angulaire réelle du cou — qui n'est **limitée nulle part dans le
  logiciel** (étude actionneurs, point ③). Deux solutions, à trancher sur mesure M10 : limite
  d'angle logicielle + boucle, ou bague collectrice si la course doit rester libre.
- **Les ASME des bras** reçoivent leur 24 V de la caisse basse par la colonne puissance, et
  leur signal de la carte Moteurs par la colonne logique ; les deux arrivent à l'épaule en
  boucle de service autour du pivot. Le **fil rouge** du connecteur 3 points des ASME **reste en
  l'air** (sortie 5 V, incident du 03/11). Le second connecteur des ASME (retour de position
  magnétique) est à identifier au passage : c'est un câble gratuit vers la détection de blocage.

### 3.6 Porte audio

Inchangée : mixette, ampli, isolateur et HP sont fixés **à l'intérieur de la porte** (David, 19/11).
Rien ne passe *à travers* la charnière. Mais les quelques câbles qui vont du torse à la porte
(12 V de l'ampli, USB Pi 5 → mixette) se plient à chaque ouverture : ils longent la
charnière **dans une seule gaine**, boucle de service et serre-câble de chaque côté. Il doit
**laisser passer une plaque qui sort** : la gaine se fixe en haut ou en bas de la charnière,
pas à hauteur des étages.

---

## 4. Les étages : conception

### 4.1 Forme

Le contour est celui des **cinq pans fixes** : pan arrière, deux pans diagonaux arrière, deux
pans latéraux, et un **bord avant droit au bout des pans latéraux**. Rien ne dépasse dans le
volume de la porte, même porte fermée. Deux **encoches** semi-circulaires au milieu des pans
diagonaux reçoivent les colonnes montantes (gaine de 20 mm). Angles arrondis R4 : le PMMA
part en fissure sur un angle vif.

Le modèle (`plans/elec/etages/etage.scad`) est entièrement paramétrique : largeur entre
supports, profondeur des diagonales, profondeur de plaque, et une liste de cartes et de
passages par niveau. Ses `assert` refusent une plaque où deux cartes ne tiennent pas, un trou
hors plaque, ou un rail plus long que son support. Il produit le DXF de découpe.

### 4.2 Rails et tenue

- **Deux rails en U**, PETG, vissés au bois par trois vis Ø4 × 20 max (sapin 18 mm, jamais
  traversé). Gorge = épaisseur de plaque + 0,8 mm, **butée arrière fermée** : c'est elle qui
  fixe la position de la plaque, pas le pan arrière (3 mm de retrait). Entrée chanfreinée
  côté porte pour présenter la plaque seul, à genoux devant le robot.
- **Verrou avant** : une vis moletée M3 dans un écrou piégé **du rail** (pas de filetage dans
  le plexi) traverse un trou à jeu de la plaque ; ou un loquet imprimé qui se rabat devant le
  bord. Mode spectacle : la plaque ne peut pas avancer sous une vibration.
- **Sur quoi vissés** : les deux supports verticaux parallèles à l'axe de sortie. Pans latéraux
  si la plaque les touche, **montants bois intérieurs** sinon — c'est l'incohérence n° 1 du
  §7, que seule la mesure M1 lève.
- **Fixation des cartes et des supports sur la plaque** : trous Ø3,4 à jeu, entretoises M3,
  **rondelles larges des deux côtés**, écrous nylstop, **pas de serrage fort**. Jamais de vis à
  bois, jamais de taraudage dans le plexi.

### 4.3 Matière — D2, avis

**PMMA coulé 5 mm, découpé au laser (eMode, Cholet), pour la plaque d'essai.** Raisons : la
plaque est une **tablette qui flotte dans deux rails**, elle ne tient aucun effort de
structure ; le laser fait contour, encoches, lumières et 30 trous en une passe, bords propres ;
la transparence montre fusibles et LED ; prix de matière lu le 05/11 (plan §5 bis). Le
polycarbonate encaisse mieux les chocs mais se fraise plutôt qu'il ne se lase (fumées), et
la CNC d'eMode (300 × 180 mm) prend une plaque de 212 × 167 de justesse : **à garder en repli
si une plaque PMMA casse** aux essais de roulage. Rails en PETG, pas en PLA : les
convertisseurs chauffent à 60 °C à proximité.

### 4.4 Hauteur entre étages

À fixer par les mesures M5 et M6. Ordre de grandeur des besoins : étage haut ≥ 45 (Pi) + 5 +
hauteur de pile ; étage milieu ≥ hauteur des modules PCA9685 enfichés + fiches 2EDG debout ;
au-dessus du coffre, la hauteur des convertisseurs debout (159, ou 199 pour la SD-150) décide
de l'altitude de l'étage milieu. **Si la SD-150 debout ne passe pas sous l'étage milieu, elle
se couche** sur son flanc (support à 2 joues identique, tourné).

---

## 5. Câbles

### 5.1 Trois familles, deux colonnes

| Famille | Ce qu'elle porte | Chemin |
|---|---|---|
| **Puissance** (rouge) | 24 V permanent et moteurs, 24 V des ASME, 12 V, 5 V, rubans LED, tronc J20 | **colonne puissance** : coin arrière **opposé à la charnière** de la porte |
| **Logique** (bleu) | bobine du relais 40 A, boucle du coup-de-poing, PWM des SmartDrive, signaux servo, USB, RJ45, nappe Sécurité-Moteurs | **colonne logique** : l'autre coin arrière |
| **Audio** (violet) | 12 V audio, RCA, USB mixette, HP, antennes | **jamais en colonne** : du coffre à la porte par la charnière ; les coaxiaux d'antenne seuls sous clips le long d'une paroi |

Quand deux familles se croisent, **à angle droit**, jamais en parallèle sur plus de quelques
centimètres. Les deux paires de sécurité (bobine du relais, boucle du coup-de-poing) sont
**torsadées, étiquetées, et leur débranchement fait partie du protocole caméra**.

### 5.2 Sortir un étage

Règle retenue, la plus simple : **les embases des cartes sont les connecteurs de l'étage** et
**regardent toutes la porte**. Le faisceau arrive des colonnes, longe le pan jusqu'au bord
avant, et ses fiches 2EDG se branchent sur les cartes ; chaque fiche est **retenue au pan par
un serre-câble** à 5 cm, pour qu'on ne puisse pas tirer la plaque sans l'avoir débranchée. Les
ports des Pi regardent aussi la porte (traîneaux). Pour sortir un étage : ouvrir la porte,
débrancher ce qui est devant soi, dévisser la vis moletée, tirer. **Aucun connecteur
intermédiaire** : chaque connecteur en plus est une panne possible.

Exception : la **nappe Sécurité-Moteurs** relie deux étages entre eux. Elle descend
verticalement entre les deux plaques, à l'aplomb des deux cartes, avec 5 cm de mou ; elle se
débranche côté Moteurs pour sortir l'étage milieu, côté Sécurité pour l'étage haut. Si sa
longueur mesurée dépasse 25 cm, D5 (échange des broches 7 et 8) se fait avant la commande.

### 5.3 Le cahier de câblage

[`cablage/cahier-cablage.csv`](cablage/cahier-cablage.csv) : **105 lignes** (14/12), une par fil,
colonnes du plan (repère, de, à, famille, tension, section, fusible, connecteur, chemin,
longueur, couleur, statut, note). Les fils viennent des connecteurs des cinq cartes KiCad
(relevés fichier par fichier le 06/11) et des appareils du relevé. Repères : `P` puissance,
`L` logique, `A` audio, `G` masses.

Ce qu'il fixe déjà, et qui ne dépend d'aucune mesure :

- **chaque fil de puissance a son fusible et sa section** : `check_cablage.py` les compare
  (table section/calibre conservatrice, coffre en bois non ventilé) et rougit sur une section
  trop faible ou un fusible manquant — vérifié par mutation ;
- les **fusibles amont** du 12 V (15 A) et du 5 V (10 A) au coffre (D8) ;
- **JP1 ouvert, V+ des yeux par J28** : le cavalier est limité à 3 A ;
- **J36, J37, J38 ne servent plus** aux ASME, qui partent de la barre 24 V moteurs ; leur
  sérigraphie se renomme après le protocole caméra, pas avant ;
- **une couleur par tension** (anomalie 8 du relevé) :

| Tension | Couleur du + | Retour |
|---|---|---|
| 24 V permanent | rouge | noir |
| 24 V moteurs (après relais) | orange | noir |
| 12 V | jaune | noir |
| 12 V audio | violet | noir |
| 5 V | bleu | noir |
| signaux | gris / blanc | — |
| audio | coaxial noir | blindage = masse audio seulement |

Le repère du cahier va sur une étiquette Marklife à chaque bout (15 s entre deux étiquettes,
sinon elle cale). Le script produira la liste d'étiquettes quand les longueurs seront là.

Ce qui manquait au cahier (réglé le 21/11 : longueurs calculées sur le modèle, plus de gabarit carton) : **66 longueurs** (après le gabarit carton, ruban
à mesurer en suivant le chemin réel), la tension d'alimentation du BLX4, la polarité du jack
du VoiceTone, le courant du klaxon, le modèle du relais 40 A et de son courant de bobine.

---

## 6. La masse en étoile — réponse aux quatre questions du 05/11

Proposition : **une barre de masse dans le coffre**, à côté du bloc 24 V, **une cosse par
domaine**, et aucun autre chemin de retour.

| Question du relevé §5.3 | Réponse proposée |
|---|---|
| Les sorties des Mean Well sont isolées : relie-t-on leur « − » à celui de la batterie, et où ? | **Oui, chacune par un seul fil à la barre.** Une sortie isolée laissée flottante prend un potentiel au hasard (fuites, ESD) ; référencée en un seul point, elle n'a pas de boucle. Le « − » de la batterie (sortie BMS) arrive par G01 (6 mm²) à la barre « − » de la caisse, qui rejoint l'étoile par un seul câble, G10, en 2,5 mm² (corrigé le 19/12). |
| La carte Odométrie garde une barrière GND / GNDPWR ; une barre unique la court-circuite-t-elle ? | **Non, tant que ses deux côtés ne se rejoignent qu'à la barre.** Son 12 V capteurs vient de la SD-50B-12 et son USB du Pi 4, tous deux du domaine contrôle : la barrière reste utile contre le bruit des capteurs sur 2 m de câble, et la seule jonction est le plan de masse de la carte Puissance (G21 par J26 côté Pi 4, G24 par J25 côté GNDPWR), loin de la carte Odométrie, sans boucle (corrigé le 19/12, note L13). Aucun fil GND ↔ GNDPWR sur la carte ni dans le faisceau. |
| La « masse du 12 V » | C'est le « − » de la SD-50B-12 : **une cosse à la barre**, et le GND de J20 revient de la pile par deux conducteurs du tronc — pas par la nappe, pas par un châssis. |
| Le Pi 5 relié en USB à la mixette donne à l'audio un retour qui ne passe pas par le fil prévu | **On l'accepte et on le rend unique** : le Pi 5 (SD-50B-5 n° 1) et l'audio (SD-150B-12) forment **un seul domaine « vision-audio »** — c'est la topologie du 12/09. **État réel (corrigé le 19/12)** : l'USB n'est pas le seul lien de masse. G31 relie la barre « − » audio à l'étoile, l'USB de la mixette (A05) en forme un second ; la boucle passe par le blindage (G26 → A04 → mixette → A05 → Pi 5 → G20 → étoile → G31). Le transfo 600:600 T1 de la carte Audio, **obligatoire** (cavaliers JP1/JP2 posés), la casse sur A04 ; G31 est conservé. Toujours pas de masse par l'ampli vers la tôle, ni de cosse « GND » du faisceau HP vers une barre. |

Les domaines, et leur unique cosse chacun : **pack et moteurs**, fusionnés par G09 (la barre
« − » des SmartDrive rejoint au plus court la barre « − » de la caisse, qui va à l'étoile par
G10) ; **contrôle** (SD-50B-5 n° 2, SD-50B-12) ; **vision-audio** (SD-50B-5 n° 1, SD-150B-12).
Le bois ne conduit pas ; l'arceau d'acier de la tête et la tôle de la
caisse ne sont reliés à rien et doivent le rester.

**Boîtiers des convertisseurs, borne FG (27/12, trou vu par David).** Chaque Mean Well a une borne 3
« FG » (⏚), reliée à son boîtier métallique : le cahier l'avait oubliée, et un seul des quatre était
branché dans l'ancien montage. Elle reçoit les parasites du filtre d'entrée et fait sauter le fusible si
un « + » touche le boîtier. Mean Well demande de la relier à la terre ; Didier n'en a pas, le « − »
du pack en tient lieu. **Un pont court entre les bornes 2 (entrée « − ») et 3 (FG) de chacun, G33 à
G36** : le défaut revient par G14-G17, déjà à la section du fusible. Jamais vers un « − » de sortie
(les parasites iraient dans l'électronique et l'audio), jamais vers la tôle. Pas de boucle tant que les
boîtiers ne touchent rien d'autre : les supports imprimés les isolent, à vérifier au multimètre après
montage (boîtier ↔ tôle : pas de bip).

**Retours ajoutés le 14/12 (G08-G31).** Le cahier ne comptait que 7 fils de masse : le « − »
de chaque charge (ASME, entrées des convertisseurs, routeur, Pi, ampli, VoiceTone, BLX4,
klaxon, cartes) n'avait ni repère, ni longueur, ni étiquette — vu par David sur le plan 3D
(« très peu de câbles noirs »). Chaque retour est maintenant une ligne `G`, même section et
même chemin que son « + », avec « paire avec Pxx » en note. Trois choix en découlent, **à
relire avec le reste de ce §** :

- **une barre « − » dans la caisse**, à côté de la barre 24 V permanente : le pack y arrive
  (G01, qui allait avant directement à l'étoile), la barre « − » des moteurs la rejoint au plus
  court (G09), les entrées « − » des convertisseurs en partent (G14-G17), et **un seul câble**
  la relie à l'étoile (G10). Le domaine pack garde donc sa cosse unique, et le courant des
  moteurs ne monte plus dans le torse ;
- **retours parallèles vers la carte Puissance** (G22 par J28, G30 par J21, en plus de G07 par
  J20) : même domaine contrôle, même goulotte COL-P, boucle de surface quasi nulle ; à défaut,
  il faudrait laisser ces broches GND en l'air.
- **une barre « − » dans le rail 12 V audio** (§12.6 point 4, appliqué le 14/12) : le − du
  SD-150B-12 y arrive à côté de son + (G05, qui allait avant directement à l'étoile), l'ampli,
  la carte Audio et le VoiceTone en repartent (G25-G27), et **un seul fil** la relie à
  l'étoile (G31, par CEINT-B). Sans G31, cette barre ne rejoignait rien.

**Corrections du 19/12 (relecture de la topologie de masse, décidées par David).**

- **Audio** : T1 obligatoire sur A04 (voir le tableau ci-dessus).
- **Commande des roues** : le GND d'entrée des MDS40B est commun avec B− (notice Cytron : bornier
  GND / 5V output / IN1 / IN2, aucun isolement) ; le courant moteur a donc un chemin parallèle par
  le GND de L06/L07 et la masse du PCA9685. Résistance 100 Ω 1/4 W en série dans ce GND, côté
  carte Moteurs, à vérifier à l'oscillo au banc (fronts PWM/DIR propres). **Mesuré le 20/12 :**
  bip entre GND d'entrée et VB− du SmartDrive (lien confirmé, résistance gardée) ; PAS de
  continuité entre le GND du signal ASME et son − de puissance (servo isolé) : aucune résistance
  sur L10-L12.
- **Klaxon** : relais auto 12 V externe ; K3 de la carte Audio n'en commande que la bobine (P31,
  G28) ; la puissance part de la boîte audio par son propre fusible (P43, 10 A provisoire,
  calibre après mesure du courant), passe le contact 30 → 87 (P44), et revient direct à la barre
  « − » audio (G32). La carte Audio et G26 ne portent plus le courant du klaxon.
- **Carte Moteurs** : deux chemins de masse, G23 et les 3 GND de la nappe L03 (28 AWG). G23 passe
  en 2,5 mm² et ne doit jamais être omis : sans lui, le retour des servos 12 V (F2 10 A) passe
  par la nappe.
- `check_cablage.py` contrôle maintenant la section de chaque retour G contre le fusible de son
  « + » apparié (cas gravés dans `test_check_cablage.py`).

Ne demandent pas de ligne : les câbles qui portent déjà leur retour (rubans LED P23/P24 en
3 fils, moteurs P38/P39 M+/M−, secteur S01, fiches servo 3 fils, USB, nappes) et le 24 V de
J20 (P15), qui revient par G07.

**Boîtes de distribution du torse : les vraies pièces imprimées (15/12).** David, sur le plan
3D : « un peu bizarre l'agencement », « pourquoi des éléments si grands, pourquoi tant de
vide », puis « des pièces 3D cohérentes et ajustées où je peux visser des gros JST ». Cause
trouvée : **deux conceptions coexistaient**. Le plan 3D gardait l'enveloppe de la boîte unique
du 07/11 (126 × 133) remplie de pièces inventées, et `schema-dessus.svg` dessine encore les
platines Blue Sea de `plans/elec/bloc-24v`, **remplacées le 07/11** par le support imprimé
(choix de David : embases vertes 2 points à brides, porte-fusibles 5×20, fils soudés au dos).
Depuis, la topologie a changé (03/12 : un câble par convertisseur ; 04/12 : rail audio à gauche)
sans que la pièce suive.

Ce qui est fait : `plans/elec/bornier-distribution/boite-bornier.scad` produit maintenant deux
boîtes de la même famille (même grille : rangées au pas de 20, colonnes C1 départ, F1 fusible,
C2 départ, F2 fusible, C3 entrée), **ajustées à leur contenu** :

| Boîte | Où | Taille | Rangées |
|---|---|---|---|
| `controle` | pan droit, de 75 à 208 | 106,2 × 133,25 × 30 | 24 V · 12 V contrôle · 12 V sécurité · 5 V contrôle · 5 V vision ; vis M6 d'étoile sur la paroi du haut |
| `audio` | pan gauche, de 100 à 233 | 46,2 × 133,25 × 30 | 12 V audio : carte Audio et VoiceTone sur fiche verte, entrée SD-150, ampli et fil d'étoile (G31) sur vis M5 (4 mm²) |

Chaque départ est UNE fiche verte qui porte son « + » et son « − » ; les « − » se rejoignent
au dos, un seul fil par boîte va à l'étoile. Rangées verticales, **entrées en bas** (au-dessus
de MONT-D / MONT-G, qui s'arrêtent sous la boîte), **départs par le haut** vers COL-P.
L'emplacement de chaque fil est dans `longueurs.py` (`GRILLE`, `PLACES`) : le plan 3D dessine
embases, fusibles et vis à leur place, et chaque fil part de sa fiche.

Conséquences au cahier : **P40 et G10 passent de 6 à 2,5 mm²**, avec un départ fusiblé 5 A à
la barre de la caisse (ils ne portent que le routeur, 3 A, et le 24 V de la carte Puissance,
1 A ; la fiche verte n'accepte pas plus de 2,5 mm²) ; P37 est un fil soudé au dos.

**Reste ouvert** (à ranger dans `docs/tickets.md` à la fusion) :

1. ✅ `schema-dessus.svg` redessiné sur les boîtes imprimées (19/12) : contrôle, audio, caisse, moteurs, plus de platines Blue Sea ;
2. la caisse garde ses barres schématiques : boîte `permanent` (départs des 4 convertisseurs
   et de P40, entrée et relais sur vis M5) à dessiner dans la même famille, `moteurs` existe ;
3. ✅ fusible amont 12 V ramené de 15 à **10 A** (David, 18/12) : le porte-fusible 5×20 tient 10 A,
   et la SD-50B-12 ne sort que 4,2 A ;
4. `plan-boites.png` (ce qui se branche où) à régénérer pour `controle` et `audio` ;
5. ✅ **cotes mesurées par David (18-19/12), les boîtes sont imprimables** :

   | Pièce | Cote | Valeur supposée | Variable |
   |---|---|---|---|
   | Embase verte 2 points à brides | longueur totale de la bride | ✅ **30 × 17 mesuré** (David, 18/12 ; fiche vendeur 30,42 × 17,5) → colonnes au pas de 23,5 : C1 17, F1 40,5, C2 64, F2 87,5, C3 111, la boîte garde sa taille | `2 × DEMI_EMBASE` |
   | | entraxe des deux trous de fixation, et leur Ø | ✅ **20, Ø5 mesuré** (David, 18/12 ; fiche : vis M2,5 conseillées) | `TROU_ECART`, `TROU_D` |
   | | corps qui passe dans la plaque (largeur × longueur) | 9 × 14 | `FENTE_X`, `FENTE_Y` |
   | Porte-fusible 5×20 de panneau | Ø du filetage | ✅ **12 mesuré** (David, 18/12) → trou 12,4 | `FUS_D` |
   | | longueur du filetage sous la rondelle (épaisseur de panneau admise) | ✅ **10 mesuré** (David, 18/12) : plaque de 5 entière, 5 pour l’écrou | `FUS_EP` |
   | | Ø de la tête | ✅ **rondelle blanche 15 mesurée** (David, 18/12 ; fiche vendeur : 15, hauteur 36, 29,2 sans la patte) | `FUS_TETE` |
   | | Ø de l'écrou sur les pointes | ✅ **15 sur plats, 16 sur pointes** (David, 18/12) → cuvette 18 | `FUS_LAM` |
   | Cosse œillet du stock (4 et 6 mm²) | Ø du trou | ✅ **M5 et M6 gardés** : David a les deux (19/12) | `COSSE_D`, `ETOILE_D` |
   | Boîte grise du coffre | comment elle est fixée (vis, pattes, entraxe) | ✅ 4 coins sur la plaque d'étage (David, 19/12) → pièce refaite : **4 pattes aux coins, vis à bois Ø4 fraisées de face**, contrôle 124,2 de large pattes comprises (pan 132,5) | `pattes()` |

**À relire par un œil indépendant avant câblage** : c'est de la masse et de l'audio, les deux
sujets où une bonne intention refait la boucle qu'elle voulait supprimer. **À mesurer après** :
le ronflement avant/après (étape 8 du plan), et le bruit des moteurs, jamais mesuré.

---

## 7 bis. Mesures relevées par David le 08/11

| Mesure | Valeur | Conséquence |
|---|---|---|
| Épaisseur du bois | **18 mm** | — |
| Largeur d'un pan | **145 mm à l'extérieur, 130 à l'intérieur** | 145 − 2 × 18 × tan 22,5° = 130,1 : **octogone régulier**, angles de 135° entre pans, coupes à 22,5° (M2 résolu par le calcul) |
| Hauteur du torse | **550 mm** | — |
| Étages | **étage 1 à 320 mm, étage 2 à 430 mm, mesurés depuis le haut du cadre métallique** (David, 08/11) | 110 mm entre les deux étages ; l'origine est le haut du cadre en métal, pas le bas du torse |
| Charnière de la porte | **côté gauche** | M7 ; vue supposée de face, à confirmer vue de l'intérieur |
| Ouverture de la porte | **318 mm** (M4) | la plaque de 311,8 passe avec ~3 mm par côté : **aucun faisceau ni rail ne doit empiéter sur l'ouverture** côté charnière ; à vérifier au gabarit carton |
| Coffre | **550 mm = tout le volume du torse en bois** (David, 08/11) | trois zones au-dessus du cadre métallique : **0 → 320 mm** sous l'étage 1, **320 → 430 mm** entre étages (110 mm, cartes et modules), **430 → 550 mm** au-dessus de l'étage 2 (120 mm). ⚠️ **Corrigé par David le 08/11 : les convertisseurs sont DANS LE CADRE MÉTALLIQUE**, avec le pack et les SmartDrive, pas dans le torse. Conséquences : la SD-150B-12 (199 × 110 × 50) et la boîte de distribution du coffre doivent tenir dans le cadre (cotes intérieures du cadre **non relevées**). **Bas du torse (zone 0 → 320) : le départ des alimentations** (David, 08/11) — c'est là que va la boîte de distribution du coffre (`plans/elec/bornier-distribution`), à la place du bornier gris, alimentée par les convertisseurs du cadre juste dessous : trajets courts, fusibles et LED de contrôle à hauteur de main porte ouverte |
| Dessus de l'étage 2 | photos existantes | `docs/pictures/robot-2026-11-05/`, à relire pour la tablette et le passage du cou |
| Caisse basse (cadre métallique) | **400 × 400 mm, 150 mm de haut** (David, 08/11) | les 4 convertisseurs y prennent aujourd'hui **la place des drivers moteur** (David). À plat, pack + 4 convertisseurs couvrent déjà 60 % du fond, avant SmartDrive, relais, fusible général et câbles |
| Posture de la caisse | **avant à 180 mm du sol, arrière à 80 mm** (David, 28/12) | 100 mm sur 400 : Didier penche en arrière de **14,5°**, torse compris. Les supports 3D de la caméra (pas montée pour le moment) et du lidar devront rattraper cette pente ; dans la caisse, « debout » veut dire perpendiculaire au fond, pas vertical |
| Roues | **trois roues identiques, Ø 230 mm** (David, 21/11 et 28/12) | deux motrices à l'avant, une libre à l'arrière. ≈ place de l'essieu et de la roue arrière, estimées sur photo |
| Pack batterie | **320 × 82 × 144 mm de haut**, mesuré par David pack sorti (28/12), debout contre la paroi arrière | 15 cellules en parallèle × 7 en série ; remplace l'estimation 280 × 100 × 75 |
| Récepteur BLX4 | **alimenté par le convertisseur 12 V** (M13) | 12 V, départ J8 de la carte Audio (cahier P32) |
| VoiceTone C1 (octaveur) | **140 × 90 × 60 mm, 420 g, alimentation 12 V** — trois sources revendeurs concordantes (recherche du 08/11), page fabricant non lue | à l'étage audio (110 mm de haut) : couché, molettes face à la porte, ou debout sur un pan (140 de haut, ça passe) |
| Routeur Teltonika RUT955 | **109 × 50 × 103 mm (L × H × P), 295 g**, alimentation 9-30 V DC par prise 4 points, boîtier alu, rail DIN ou fixation à plat — fiche RUT955 v1.1 lue le 08/11. ⚠️ Une ancienne révision mesure 80 × 106 × 46 mm : vérifier laquelle est montée | dans le bas du torse avec le départ des alimentations ; **antennes** : 2 LTE, 2 Wi-Fi, 1 GPS en SMA — à sortir ou à placer près d'une paroi bois, jamais dans la caisse en tôle |
| Charnière de la porte, vue de l'intérieur | **à gauche, vue depuis l'intérieur du robot** (David, 19/11) | M7 réglé : colonne **puissance** dans le coin arrière **droit** (opposé à la charnière), colonne **logique** dans le coin arrière gauche ; carte Audio côté gauche de l'étage milieu |
| Bras | **tournent sur 360°** (David, 19/11) | aucun câble ne doit traverser le pivot d'un bras : le servo reste fixe dans le torse, seul l'arbre tourne. Rien à faire si le bras ne porte rien d'électrique ; sinon bague collectrice obligatoire |
| Pack | **au fond de la caisse, fixé par une patte métallique** (David, 19/11) | M12 réglé : pas de tiroir, la dépose se fait en dévissant la patte ; le cahier garde un connecteur de puissance au pack pour le sortir sans outil électrique |
| Accès à la caisse | **la caisse n'est pas fermée sur le dessus** (David, 19/11) | ~~le pack sort par le haut~~ — **retiré le 21/11** : le pack reste au fond de la caisse (voir plus bas) |
| Charnière, vérification | photo `b:t124` (archives hors dépôt) : prise de l'extérieur, la charnière apparaît à **droite**, donc à **gauche vue de l'intérieur** | confirme la réponse de David ; modèle OpenSCAD mis à jour (`CHARNIERE_A_DROITE = false`, convention écrite) |
| Relais 40 A | **n'existe pas encore** : il fait partie de la chaîne de sécurité à acheter (bobine pilotée par J43 de la carte Sécurité) | M13 « référence du relais » retirée : rien à mesurer, le courant de bobine se lira sur la fiche du modèle choisi |
| Jack d'alimentation du VoiceTone | **+ à l'extérieur**, donc **centre négatif** (David, 19/11) | cahier P30 : fiche centre −, comme une pédale d'effet ; une fiche centre + l'abîmerait |
| Faisceau de la charnière (M4) | **les câbles restent à l'intérieur du torse** (David, 19/11) | M4 réglé : rien n'empiète sur l'ouverture de 318 mm, la plaque de 311,8 sort |
| Bout des bras | **rien d'électrique pour le moment** (David, 19/11) | bras à 360° sans contrainte de câble ; si un jour on y met quelque chose, bague collectrice obligatoire |
| Routeur RUT955 | **105 × 45 × 100 mm** mesurés par David le 19/11 | proche de la fiche v1.1 (109 × 50 × 103) : c'est la révision récente, pas l'ancienne (80 × 106 × 46) |
| Tambour de la bouche (cou) | **même ASME que les bras, capable de 360°, mais en jeu il tourne d'environ 180°** (David, 19/11) — **course exacte à MESURER par l'agent quand le matériel sera en main** (retour de position de l'ASME ou rapporteur filmé), avant de couper la boucle de service et de graver la butée logicielle | M10 réglé : **boucle de service** pour les câbles des LED de la bouche, dimensionnée pour ~180° avec marge. Comme le moteur peut faire 360°, une **butée d'angle logicielle** sur le cou devient obligatoire : sans elle, une consigne fausse arrache les câbles (point ③ de l'étude actionneurs) |
| Plaque quadrillée de la vidéo du 20/11 | **304 × 208 mm** (David, 20/11) | plus petite que la plaque calculée (311,8 × 218,9) : 7,8 mm de moins en largeur, 10,9 en profondeur. Bonne pour présenter les cartes, mais elle ne valide ni la largeur bois à bois ni l'appui des rails |
| Ouverture de la caisse sur le torse | **pas de dessus : la caisse s'ouvre sur l'octogone, ≈ 300 mm en largeur** (David, 20 et 21/11) | passage vertical libre pour les câbles caisse → torse (aucun passe-fil) ; le pack ne passe pas par là, il reste au fond |
| Convertisseur debout dans la caisse | **160 mm de haut, dépasse de 10 mm** au-dessus de la caisse (David, 20/11) | acceptable : la boîte de distribution du bas du torse est surélevée d'autant |
| Obstacles sur les pans latéraux | **des tasseaux, à 30, 300 et 430 mm depuis le haut du cadre** (David, 20/11) | 300 tombe 20 mm sous l'étage 1 (320) et 430 = l'étage 2 lui-même (support actuel) : les rails de l'étage 1 doivent passer au-dessus de l'obstacle à 300 ; à vérifier au gabarit |
| Coup-de-poing | **proposé sur le flanc, en haut, à 520 mm depuis le cadre**, juste sous la tablette (vidéo du 20/11) | à 90 mm au-dessus de l'étage 2 (430) : boucle courte jusqu'à la carte Sécurité de l'étage haut ; D13 en partie réglé (reste armement et lidar) |
| Hauteur du torse au-dessus du cadre métallique | **560 mm** (David, 20/11 — remplace les 550 du 08/11) | zone au-dessus de l'étage 2 : 430 → 560 = **130 mm** |
| Tasseaux et rails (proposition) | les tasseaux à 300 et 430 sont les appuis actuels des étages | **les rails des plaques coulissantes prennent la place des tasseaux de 300 et 430** (dépose des tasseaux, rails vissés aux mêmes hauteurs) ; le tasseau à 30 reste. À valider au gabarit |
| **Largeur intérieure entre les pans latéraux** | **320 mm MESURÉS** (David, 21/11 — « donné plein de fois ») | **fait foi** et remplace les 313,8 mm calculés le 08/11 depuis la largeur d'un pan : le torse n'est pas un octogone parfaitement régulier. Plaque = 320 − 2 × 1 mm de jeu = **318 mm** de large. Question close : ne plus la reposer |
| Pack batterie : il RESTE au fond de la caisse | **fait sur mesure pour s'y caser, bas = bon pour l'équilibre** (David, 21/11) | la ligne « le pack sort par le haut, à travers le bas du torse » (19/11) était une sur-interprétation : **retirée**. Aucune contrainte de passage du pack sur l'implantation du torse |
| Cartes Audio et Moteurs | **dans le torse, à l'étage de 320 mm**, jamais dans la caisse | la caisse (moteurs, SmartDrive, convertisseurs) est la pire zone pour le bruit : rien d'audio n'y descend. Seuls les convertisseurs y sont, dont la SD-150B-12 isolée, dans le coin opposé aux SmartDrive |
| Bouton d'armement | **en haut du pan latéral DROIT, entre le pan arrière et le bras** (vidéo du 20/11, David 21/11) | même zone que la carte Sécurité de l'étage haut : boucle courte ; D13 armement réglé |
| Lidar 2D | **sur le devant de la caisse** (décidé avec David, rappelé le 21/11) | câble USB du lidar → Pi 4 par l'ouverture caisse/torse ; D13 réglé |
| Longueurs des câbles (M14) | **calculées sur le modèle, plus de gabarit carton** (David, 21/11) | **FAIT 21/11** : `cablage/longueurs.py` remplit le cahier (66 fils, ≈ 45 m à couper) ; coupe = chemin le long des parois × 1,2 + 10 cm, arrondi aux 5 cm supérieurs ; couper puis raccourcir sur place. Reste sans longueur : P16 (chargeur, hors robot). Klaxon : 300 au-dessus de la caisse, même pan que le coup-de-poing (David, 21/11) → P31 = 50 cm |
| Plan 3D de l'agencement | **[`agencement-3d/`](agencement-3d/README.md)**, généré depuis les mêmes points que les longueurs (demande de David, 21/11) | a déjà servi : il a montré le pack et la SD-150 dépassant SOUS la caisse et trois SD-50 qui se chevauchaient dans le modèle — corrigés (convertisseurs debout en rangée contre la paroi arrière, chaîne 24 V moteurs au coin arrière droit, pack couché au milieu) |
| **Implantation de la caisse** (révisée avec David, 21/11) | **ce qu'on entretient DEVANT, face à la porte ; le pack AU FOND** : avant = moteurs de roue MY1016Z2 24 V 250 W **sans pattes** (fiche : 133 + arbre 18, Ø ≈ 100) avec SmartDrive debout entre eux et **Odométrie contre la paroi avant, près des roues** ; milieu = convertisseurs debout en rangée, fusible général, relais 40 A, barre moteurs ; fond = pack couché en travers | la 1re version mettait convertisseurs et chaîne 24 V derrière le pack (« l'enfer à maintenir ») et oubliait les moteurs. **Boîte de distribution** (remplace le bornier gris : arrivée 24 V, un fusible + une LED par départ, barre de masse) **contre le pan droit côté porte**, pour laisser le centre libre et descendre la main dans la caisse. **Ampli 70 × 180 et mixette 100 × 140 DEBOUT contre le pan avant de la porte**, largeur sur la largeur du pan, longueur à la verticale (corrigé avec David le 21/11 : « en travers » n’avait pas de sens). Fils P38/P39 SmartDrive → moteurs ajoutés au cahier |
| VoiceTone et récepteur BLX4 | ~~VoiceTone sous l'étage 320~~ → **VoiceTone debout au fond** (David, 22/12) ; **BLX4 DEHORS, au dos** : à l'intérieur du robot la réception était mauvaise (David, 21/11) | antennes directement sur le récepteur (A09 n'est plus un fil à tirer) ; P32 (12 V HF) et A01 (sortie micro → carte Audio) traversent le pan arrière par un passe-fil. Hauteur du BLX4 au dos à confirmer (450 supposés) |
| Charge | **prise 24 V à l'arrière de la caisse**, chargeur Victron Blue Smart IP65 24/5 (190 × 95 × 47 mm, 0,9 kg) rangé à bord et sorti pour charger (David, 28/12, §12.14) | plus de 230 V à bord : l'ancienne prise secteur ne sert plus, à déposer |
| **Distribution : un seul point** (David, 03/12) | **chaque convertisseur monte UN câble à la boîte de distribution** (bas du torse, pan droit, côté porte) ; **tous les départs partent de la boîte**, un fusible + une LED chacun : carte Puissance (5/12/24 V), Pi 5, routeur, ampli, carte Audio, VoiceTone, 12 V sécurité | rails : 24 V (P40 depuis la barre 24 V de la caisse), 12 V contrôle, 5 V contrôle, 5 V vision (P41), **12 V audio séparé** (P42), **dans un boîtier à part contre le pan GAUCHE, près de la charnière** (côté SD-150 et porte ; corrigé avec David le 04/12, le câble de l’ampli traversait le torse). Les convertisseurs restent alimentés en fils courts par la barre 24 V de la caisse. Avant : P21, P25, P28-P30, P36 partaient des convertisseurs, fusibles à aller chercher au fond de la caisse |
| Hauteurs depuis le HAUT DU CADRE (David, 21/11 ; le cadre n'est pas de niveau, les cotes « au sol » ne se convertissent pas) | **épaules (axe des bras) 480 ; cou (moteur du tambour) 720 ; arceau de tête (ReSpeaker) 780 ; ampli (porte) 200 ; mixette (porte) 440 ; bouton d'armement 510** | même référence que les étages (320/430) et la tablette (560) : cou et arceau sont au-dessus de la tablette, dans la tête ; armement à 10 mm du coup-de-poing (520) |
| Roues motrices | **à l'AVANT de la caisse** (moteurs compris), roue folle à l'arrière pour la stabilité (David, 21/11) | câbles moteurs, capteurs inductifs (L14/L15) et lidar partent tous vers l'avant de la caisse ; le pack au fond reste loin d'eux |
| Moteurs de roues | **250 W chacun** (David : choisis pour limiter la vitesse) | ≈ 10,4 A nominal par moteur sous 24 V, ≈ 21 A pour les deux ; usage courant du pack ≈ 31 A, pire cumul ≈ 51 A. Le fusible général de 40 A (temporisé) et 25 A par SmartDrive restent cohérents ; la mesure roues hors sol reste à faire pour les pointes de démarrage et le blocage |

Géométrie calculée (intérieur, bois à bois) : **313,8 mm entre pans latéraux**, 339,7 mm entre
coins, pans diagonaux arrière de 91,9 mm de profondeur, pans latéraux utiles de 130 mm.
**Plaque d'étage : 311,8 × 218,9 mm** (modèle `plans/elec/etages`, au lieu de 212 × 167).

Deux points ouverts que ces chiffres font apparaître :
1. ~~M1~~ **Réglé le 08/11 : l'étage actuel repose sur des supports imprimés en 3D**, d'où ses
   212 mm. Ils disparaissent avec la refonte : la nouvelle plaque va bois à bois, portée par
   les rails vissés sur les pans latéraux. La largeur utile est bien 313,8 mm.
2. ~~CNC trop petite~~ **Réglé le 08/11 : CNC du frère de David, 1500 × 1500 mm.** Toutes les
   plaques d'une pièce, et les 4 niveaux tiennent sur une seule plaque de PMMA (chute minimale).
   **La machine se pilote avec CNCjs, qui envoie du G-code** : le modèle sort du DXF, il faut
   donc une étape de FAO (DXF → G-code, avec la fraise, les passes, les attaches et l'origine)
   faite par le frère de David, ou générée par nous une fois connus le contrôleur (GRBL ?),
   la fraise et l'origine machine. PMMA coulé jamais testé sur cette machine : si besoin,
   David achète une **fraise 1 dent (« O-flute ») spéciale acrylique** ; rayon des coins
   intérieurs ≥ rayon de cette fraise (paramètre `R_COIN`). ⚠️ **Lentement ne veut pas dire
   mieux** : une avance trop faible fait frotter la fraise, le PMMA chauffe et fond. Ce qui
   compte, c'est la vitesse de broche et l'avance réglées ensemble, avec plusieurs passes peu
   profondes. Faire un essai sur une chute avant la vraie plaque.

### Convertisseurs : TOUT RESTE DANS LA CAISSE, convertisseurs debout sur la tranche (David, 08/11 — remplace la proposition ci-dessous)

Idée de David : garder les 4 convertisseurs dans la caisse, mais **posés sur la tranche**
(debout sur leur côté long) au lieu d'à plat. Chiffres : pack 28 000 mm² + convertisseurs sur
la tranche 28 076 mm² = **35 % du fond** (au lieu de 60 % à plat) ; reste 104 000 mm² pour les
2 SmartDrive, le relais, le fusible général, les barres et les câbles. Hauteurs : SD-50 97 mm,
SD-150 110 mm, dans les 150 mm de la caisse : **rien à remonter.**

**SmartDrive40 (Cytron MDS40B)**, cotes lues chez un revendeur le 08/11 (evelta.com, page
produit) : carte **105 × 106 × 38 mm**, **125 × 107 × 47 mm avec sa platine** ; 10-45 V, 40 A
continu, 80 A en pointe. Les deux avec platine : 26 750 mm². **Pack + convertisseurs sur la
tranche + 2 SmartDrive = 82 826 mm², soit 52 % du fond** ; il reste ~77 000 mm² pour le relais,
le fusible général, les barres et les câbles. Hauteur 47 mm + borniers et câbles : très loin
des 150 mm. **Tout tient dans la caisse, sans rien remonter.** À vérifier sur le robot : que
le modèle monté est bien le MDS40B (la sérigraphie lue au relevé dit « SmartDrive 4.0 / DS40B »).

Conditions pour que ça reste propre :
- **SD-150B-12 dans le coin opposé aux SmartDrive**, sorties audio vers la colonne : c'est un
  convertisseur isolé, mais ses fils de sortie ne doivent pas longer les fils moteurs ;
- **ventilation de la caisse** : convertisseurs et drivers chauffent dans une tôle fermée,
  quelques ouïes basses et hautes, et ne pas les coller entre eux (convection des SD) ;
- **4 sorties montent vers la boîte de distribution** (12 V, 12 V audio, 5 V × 2) au lieu d'un
  seul 24 V : à prévoir dans la colonne puissance, gainées par tension ;
- les convertisseurs se changent rarement : un accès par la caisse suffit, les fusibles et
  les LED restent dans la boîte, porte ouverte (règle 6).

L'octaveur monte toujours à l'étage audio.

### (Proposition précédente, remplacée) Convertisseurs dans le bas du torse

**Proposition : les 4 convertisseurs quittent la caisse et montent dans la zone basse du torse
(0 → 320 mm), debout sur les pans, à côté de la boîte de distribution.** La caisse garde ce qui
porte du gros courant : pack, fusible général, relais 40 A, barre 24 V moteurs, 2 SmartDrive.

| Pourquoi | Détail |
|---|---|
| Place | la caisse fait 160 000 mm² ; pack + 4 convertisseurs à plat en prennent 96 000. Les drivers retrouvent leur place |
| Courants forts courts | moteurs → SmartDrive → pack restent dans la caisse : 25 A sur quelques dizaines de cm |
| Distribution directe | les sorties 12 V et 5 V des convertisseurs entrent dans la boîte de distribution juste à côté |
| Bruit audio | la SD-150B-12 s'éloigne des drivers PWM et des moteurs (le ronflement est le problème n° 1 de la parole) |
| Ça tient | pan intérieur 130 mm : SD-50 (97 de large) et SD-150 (110) debout ; hauteur 159 et 199 mm dans 320 |
| Maintenance | fusibles, LED et convertisseurs au même endroit, porte ouverte (règle 6) |

**L'octaveur suit (David, 08/11).** Le TC Helicon VoiceTone C1, sanglé aujourd'hui au fond du
bas du torse, libère la zone des convertisseurs et monte à **l'étage milieu, avec l'audio**
(carte Audio, récepteur HF) — c'était déjà la proposition du §3.3. Il y gagne : signal audio
court entre carte Audio, octaveur et ampli, loin des convertisseurs et des moteurs ; molettes
**face à la porte**, réglables porte ouverte (règle 6). À relever : ses dimensions, la position
de ses jacks et de son alimentation, et la hauteur molettes comprises (l'étage offre 110 mm).

Coût : un seul câble 24 V permanent monte de la caisse vers le torse (6 mm², déjà au cahier
comme « alimentation du bloc »), au lieu de quatre sorties de convertisseurs. Supports : les
joues `support-sd50b5` existent, à décliner pour la SD-150.

## 7. Les mesures qui ferment l'étude

> **État au 21/11** (détail au §7 bis) — ✅ M1, M2, M3, M5, M9 (largeur 320 mesurée, tasseaux
> 30/300/430, torse 560, caisse ouverte sur le torse) ; ✅ M4 (les câbles restent dedans), M7
> (charnière à gauche vue de l'intérieur), M12 (le pack reste au fond), routeur, VoiceTone ;
> ✅ M11 sans objet. **Restent** : M10 tambour (~180° annoncé, course exacte mesurée par l'agent
> au remontage) ; M13 relais 40 A (pas encore acheté : la réf. sortira du choix) ; M14 ✅ longueurs
> calculées sur le modèle (`cablage/longueurs.py`, reste P16 chargeur, hors robot) ; D13 réglé ; relevé §6 :
> nombre de cellules + réf. du BMS, calibre des fusibles en place, second PCA9685 noir, boîtier
> perforé sombre. M6 et M8 se calculent sur le modèle, pas sur le robot.
>
> *(État au 08/11, historique : M4, M5, M7, M10, M12, M13 partiels ; accès caisse, routeur,
> lidar, coup-de-poing, façade hors liste.)*

Liste fermée. Les cinq premières décident de la forme des plaques ; sans elles, rien ne se
dessine. Prendre chaque cote **en haut et en bas** du niveau : un torse en sapin n'est pas
d'équerre.

| # | Quoi | Sert à |
|---|---|---|
| M1 | **Sur quoi s'appuie la plaque actuelle** : les pans latéraux ou des montants bois intérieurs ? Largeur bois à bois entre ces deux supports, à chaque niveau | forme, rails — lève l'incohérence n° 1 (pan 130 utile contre plaque 212) |
| M2 | Profondeur des pans diagonaux arrière (projection sur l'axe de la porte) et **leur angle** | contour (45° supposé) — lève l'incohérence n° 2 (167 × 212 n'est pas un octogone régulier) |
| M3 | Du pan arrière au bout des pans latéraux (profondeur maximale de plaque) | `PROF_PLAQUE` |
| M4 | Largeur de l'ouverture de la porte et épaisseur du faisceau à la charnière, porte ouverte | une plaque doit sortir |
| M5 | Hauteur libre : tablette → étage haut → étage milieu → plancher du coffre → fond de la caisse | altitude de chaque rail |
| M6 | Hauteur de la pile Puissance + Sécurité avec modules enfichés ; hauteur d'un PCA9685 enfiché sur Moteurs | M5, étage haut |
| M7 | Côté de la charnière de la porte, vu de l'intérieur | quel coin reçoit quelle colonne |
| M8 | Longueur réelle du chemin Sécurité → Moteurs à l'aplomb | D5 |
| M9 | Largeur utile de chaque pan du coffre entre montants, et hauteur du coffre | convertisseurs debout ou couchés, SD-150 |
| M10 | Course angulaire du tambour de la bouche (cou) et des bras ; diamètre des passages à l'épaule | boucles de service ou bague collectrice |
| M11 | Place libre sur la paroi côté porte du coffre pour la SD-150B-12 (199 × 110 × 50) | décision du 06/11 |
| M12 | Par où sort le pack aujourd'hui, et dimensions du pack avec BMS | tiroir extractible |
| M13 | Référence du relais 40 A, courant de sa bobine ; modèle du bloc d'alimentation du BLX4 ; polarité du jack du VoiceTone | cahier |
| M14 | Après le gabarit carton : les **66 longueurs** du cahier, ruban sur le chemin réel | cahier, étiquettes |

Et les lectures déjà demandées par le relevé (§6) qui restent ouvertes : étiquette des boîtiers
perforés, second PCA9685 noir, calibre de chaque fusible en place, BMS et cellules, photos de
la tête, du dos et du pack.

---

## 8. Dans quel ordre

Cette étude est l'étape 2 du plan. Ce qui suit la referme :

1. **Mesures M1-M13** (une séance, réglet et pied à coulisse, photos à chaque cote).
2. **Modèle renseigné**, rendus relus par David ; **gabarit carton** d'une plaque découpé au
   cutter, posé dans le robot avec les cartes et le support Pi dessus : c'est là que D3
   (deux cartes dans la largeur) se tranche.
3. **Une plaque d'essai** en PMMA 5 mm + deux rails PETG, montés sur le robot : glisse,
   verrou, passage par la porte. Si ça passe, le reste des plaques.
4. **Longueurs M14** sur le gabarit, cahier complété, étiquettes imprimées. Puis étape 4
   (commande des cartes, une seule) et étape 6 (montage à blanc sur table).

5. **Réglage des servos après remontage** (demandé par David le 19/11), roues hors sol, à
   vitesse réduite d'abord : mesurer la course réelle du cou (~180° annoncés) et des bras ;
   graver une **butée d'angle par servo** (cou en premier : les câbles des LED de la bouche en
   dépendent) ; revalider `RAMP_SPEED` et le réglage du regard (amorti 0,15 / 1,5, validé en
   12 V le 12/07) — **en 24 V un ASME va deux fois plus vite** (plan de refonte §5 ter).

Les **supports imprimés** à dessiner, dans l'ordre d'utilité : joues de la SD-150B-12 (copie
du support SD-50B-5 avec les cotes de la fiche), platine fusible + relais 40 A, platine des
SmartDrive, tiroir du pack, support du VoiceTone, boîtes de distribution (dessinées le 07/11 dans
`plans/elec/bornier-distribution`, à essayer sur une bande d'une rangée avant impression). Tous en PETG, vis à bois Ø4 × 20 max, modèle paramétrique avec rendu avant impression.

---

## 9. Décisions

| # | Décision | État |
|---|---|---|
| D2 | Matière et découpe | **DÉCIDÉ par David le 08/11 : PMMA coulé 5 mm fraisé à la CNC** (§0 bis). Rayons intérieurs ≥ 3 mm, plaque d'essai d'abord ; laser en repli si la CNC ne prend pas la plaque |
| D3 | Deux cartes dans la largeur de l'étage milieu | **au gabarit carton** après M1 ; repli si ça ne tient pas : carte Moteurs sur un pan, debout, à côté de la pile |
| D5 | Échange des broches 7 et 8 de la nappe | après M8 ; à faire si > 25 cm |
| D6 | Point de masse en étoile | **proposé §6**, relecture indépendante avant câblage |
| D11 | Rails sur les pans ou sur les montants | après M1 ; le modèle ne change pas |
| D12 | Boucle de service ou bague collectrice au cou | **Réglé le 19/11** : course réelle ~180° → **boucle de service + butée d'angle logicielle obligatoire** sur le cou (le moteur peut faire 360°) ; bague collectrice inutile |
| D13 | Emplacement du coup-de-poing, du bouton d'armement, du lidar | **réglé 21/11** : coup-de-poing flanc à 520, armement haut du pan droit entre arrière et bras, lidar devant la caisse |

Les décisions de David du 06/11 (§1) et celles du plan (D1, D4, D7, D8, D10) ne sont pas
rouvertes ici.

---

## 12. Implantation et chemins de câbles — étude du 04/12

**Proposée, modélisée le 04/12, rien n'est construit.** Le modèle (`cablage/longueurs.py`, plan
3D `agencement-3d/`) suit ce §12 depuis le 04/12 ; ce qui reste à faire est au §12.8.

**Cotes H1 à H3 : MESURÉES par David le 20/12** (les autres hypothèses « H — à confirmer »
du modèle restent marquées dans `longueurs.py`). Colonne de droite : ce que chaque mesure a décidé.

| # | Question (§12.7) | Hypothèse dans le modèle | Ce qui bouge si elle est fausse |
|---|---|---|---|
| H1 | servos des bras : dépassement du pan vers l'intérieur | **mesuré 20/12** : servo + moteur à ≈ 90 vers l'intérieur, de 455 à 550 au-dessus de la caisse ; modèle : (100 × 90 × 95) centré à z 502,5 | **pile CENTRÉE (y = 0)** : 20 de chaque côté entre pile (±50) et servo (|y| ≥ 70) ; coup-de-poing reculé à x = −100 ; chemin PILE-D (§12.3) pour les fils vers COL-P |
| H2 | caisse : distance libre entre le pack et l'arrière des moteurs | **mesuré 20/12** : 180 libres (le modèle en avait 185) | mesure prise à la BUTÉE du pack (cornière, 28/12) ; pack avancé de 5 (x −145 → −140, chargeur avec lui) ; rangée des SD-50 et épine 24 V à x = −35 (5 d'air avec le pack, 16,5 avec les SmartDrive) ; SD-50 reculés de 10 vers la droite (MONT-G) |
| H3 | hauteur libre au-dessus du pack, patte comprise | **caduc (28/12)** : le pack fait 144 de haut, son dessus arrive à 5 mm du haut de la caisse | chargeur sorti de la caisse, rangé sous l'étage 320 (§12.14) |

Elle répond au reproche de David sur le plan
3D : « pas pratique », fils tirés en ligne droite à travers le torse, emplacements supposés.
Elle ne revient sur aucune décision (§1, §7 bis, §9) ni sur aucune cote mesurée. Elle
remplace, là où ils se contredisent, les §3 et §5 écrits avant les mesures.

Matériau relu : §7 bis, le cahier (82 fils), `longueurs.py`, `agencement_3d.py`, les plans
`plans/elec/` (étages, boîte de distribution), `plans/supports/support-rpi4-rpi5`, les
planches du 20/11 et les photos `docs/pictures/` (`inside-view.jpg`, `arm-motor.jpg`,
`octaver.jpg`).

**Vocabulaire.** Droite et gauche sont celles **du robot** (la charnière de la porte est à
gauche). Les hauteurs se comptent depuis le **haut du cadre métallique**, comme partout au
§7 bis. « Devant » = côté porte.

### 12.1 Les six choix qui structurent tout

1. **Un côté par métier.** À droite, la force : boîte de distribution, colonne puissance,
   cartes Moteurs et pile Puissance-sur-Sécurité, chaîne 24 V de la caisse juste dessous. À
   gauche, les données à l'arrière (USB, réseau) et l'audio à l'avant, près de la charnière.
   Un fil ne change de côté qu'à deux endroits, contre le pan arrière : en bas (ceinture
   basse) ou en haut (ceinture haute). Jamais par le milieu.
2. **Les câbles vivent dans des goulottes vissées sur les pans**, nommées (§12.3). Le centre
   du torse reste vide : c'est le puits par lequel la main descend dans la caisse.
3. **Les plaques ne touchent plus les deux pans diagonaux arrière.** Au lieu de deux
   encoches rondes de 14 mm de rayon (trop petites, voir §12.6), la plaque recule de 30 mm sur
   toute la longueur de chaque pan diagonal : cela ouvre deux cheminées de 130 × 30 mm où les
   goulottes montent sans jamais gêner une plaque qui coulisse.
4. **Deux passages à la charnière, pas un** : un bas (150 à 220) pour le 12 V de l'ampli, un
   haut (380 à 415, entre les deux étages) pour la mixette. Aucun n'est à la hauteur d'une
   plaque, d'un Pi ou du VoiceTone qui sortent.
5. **Plus de 230 V à bord** (28/12) : le chargeur est rangé débranché, on le sort pour charger
   par la prise 24 V à l'arrière de la caisse (§12.14).
6. **Position de service.** Les faisceaux sont attachés au **bout avant** des pans latéraux et
   reviennent vers les cartes. Une plaque peut donc avancer d'environ 10 cm **sans rien
   débrancher** (le fil se détend au lieu de se tendre) : les fiches des cartes arrivent dans
   l'ouverture de la porte, sous les yeux.

```
                    ARRIÈRE — pan arrière : VoiceTone (bas), passe-fils du dos
   colonne DONNÉES ◢                                  ◣ colonne PUISSANCE + COMMANDE
   (USB, réseau)                                         (rails, 24 V moteurs, servos, sécurité)

   pan GAUCHE                    puits libre              pan DROIT
   avant : rail 12 V audio      (la main descend          boîte de distribution
   lisses audio et données       dans la caisse)          lisses force et commande

          ● charnière
                    DEVANT — porte : mixette (haut), HP, ampli (bas)
```

### 12.2 Où va chaque appareil

« Sûr » = découle d'une décision ou d'une cote de David. « Hypothèse » = renvoie au §12.7.

**Caisse (400 × 400 × 150), d'arrière en avant.**

| Bande | Appareil | Position proposée | Pourquoi | Statut |
|---|---|---|---|---|
| Fond | Pack | couché en travers contre la paroi arrière | décision | sûr |
| Sous l'étage 320, à gauche | **Chargeur Victron** (190 × 95 × 47), rangé, pas branché | bac imprimé, en face du routeur ; cordons enroulés dans la case du bas | il se prend par la porte ; le puits de la main reste vide | place vérifiée au plan, pas en vrai (28/12) |
| Milieu, à droite | Fusible général, **boîte « caisse »** (24 V permanent), relais 40 A, **boîte « moteurs »** (24 V après le relais) | les deux boîtes imprimées debout sur le fond, face à face, allée de 85 entre elles ; fusible puis relais devant la boîte « caisse », le couloir reste vide (24/12) | la main descend dans l'allée et atteint toutes les fiches et les fusibles | boîtes à leurs vraies cotes ; fusible et relais ≈ |
| Milieu, centre et gauche | SD-50B ×3 **debout, bornier en haut**, 10 mm d'air entre elles, dans un râtelier imprimé | rangée face au puits | borniers, LED et réglage visibles d'en haut ; debout = 5 °C de marge (`alim-5v-pi.md`) | sûr |
| Milieu, tout à gauche | SD-150B-12 sur la tranche | sous le rail 12 V audio | sa sortie monte droit au rail audio, 30 cm, loin des moteurs | sûr dans le principe |
| Contre la paroi avant, entre les moteurs | **SmartDrive ×2 l'un devant l'autre**, bornier en haut, **vissés direct sur la caisse** (24/12, §12.11) | 125 × 107 × 47 chacun avec la platine, 10 d'air entre les deux | on dévisse celui de devant, puis on recule et on lève celui de derrière | largeur entre les moteurs à mesurer |
| Devant | Moteurs MY1016Z2 : le corps dedans, réducteur, pignon et chaîne **dehors** | contre la paroi avant | photo `docs/pictures/wheel-motor.jpg` | sûr (longueur dedans à mesurer) |
| Au-dessus du moteur gauche | Carte Odométrie (92 × 84) | **à plat** (David, 24/12), sur une tablette imprimée pendue sous le coin de tôle | visible d'en haut, JST au bord arrière, USB vers le milieu, toutes les prises dans l'ouverture | 32 mm libres au-dessus du moteur, à vérifier |
| Dehors, devant | Lidar | face avant, passe-fil | décision | sûr |

**Bas du torse (0 à 320).**

| Appareil | Position proposée | Pourquoi | Statut |
|---|---|---|---|
| Boîte de distribution (126 × 133 × 30) + étoile de masse | à plat contre le **pan droit**, de 75 à 210 ; elle occupe toute la largeur du pan | décision ; au-dessus du tasseau de 30 et de la ceinture basse ; fusibles et LED lisibles en tournant la tête à droite | sûr |
| Rail 12 V audio + sa barre « − » | contre le **pan gauche, moitié avant**, de 150 à 215 | décision ; à 10 cm de la charnière | sûr |
| Routeur RUT955 | **à plat sous la plaque 320, à droite** (22/12), 7 mm d'air au-dessus pour les ailettes, face avant vers la porte, en retrait de 32 du bord de la plaque | il a laissé le pan arrière au VoiceTone ; sous la carte Moteurs, pas sous la carte Audio (un routeur 4G fait grésiller un câble audio voisin) ; RJ45 et voyants en façade ; tiré vers la porte pour changer une SIM ; antennes dehors, sur la plaque noire derrière la tête (A10, A11) | proposé ; le support debout déjà étudié (`plans/supports/support-teltonika-rut955`) est à refaire pour cette pose |
| VoiceTone C1 (140 × 90 × 60) | **debout au fond, contre le pan arrière** (David, 22/12), de 75 à 215, molettes vers la porte, prises en haut | comme aujourd'hui sur le robot (`octaver.jpg`), avec un support à la place de la sangle ; ses fiches montent à ≈ 285, il reste 30 sous l'étage 320. Contrepartie : sortir l'étage 320 demande de débrancher A02 et A03 côté carte Audio | sûr ; longueur des fiches (70) à vérifier |

**Étage 320 (plaque de 320 à 325).** Carte Audio à gauche, carte Moteurs à droite, toutes
deux au fond (décisions). Le devant de la plaque reste nu : c'est là que passent les bouts de
faisceaux.

**Étage 430.** Pile Puissance-sur-Sécurité au fond ; Pi 4 (gauche) et Pi 5 (droite) pendus
dessous, devant, sur le support à traîneaux existant : chaque Pi sort en 20 s vers la porte
sans toucher à la plaque. **Position gauche/droite de la pile suspendue à H1** : les servos
des bras sont à l'intérieur, sous la tablette, contre les pans latéraux (`arm-motor.jpg`), et
le modèle ne les contient pas.

**Porte.** Mixette en haut au centre (440), ampli en bas (200). `inside-view.jpg` montre
l'ampli **à côté** du gros haut-parleur central, du côté opposé à la charnière, pas au
centre : le 12 V de l'ampli traverse donc la porte en bas, tenu au bois par des serre-câbles.
L'ampli (Focal Impulse 4.320, fiche : 175 × 66,5 × 47) est **debout, à plat contre le pan
diagonal droit de la porte**, dos sur la face intérieure du bois, tourné de −45° autour de z
(boîte orientée, `ORIENTEES` dans `longueurs.py`) ; centre à z = 200 (de 112 à 288). Les
serre-câbles de la porte s'arrêtent à côté de lui, il n'y en a pas derrière. Décalé de 10 mm vers l'arrière du pan
(sinon son coin avant mord de 8 mm dans la boîte du gros HP, dimension approchée). Bornier
supposé (H) sur le petit côté bas : P28 et G25 y arrivent par le dessous.

**Dehors et pans.** BLX4 au dos ; klaxon **dehors sur le pan diagonal arrière droit du robot (à gauche pour qui le regarde), sous l'étage 430** (David, 21/12), relais auto **dedans** (David, 22/12), sur le pan droit au-dessus de la boîte contrôle, contre COL-P (z 255) ; seuls P44 et G32 traversent le pan, par un passe-fil derrière le klaxon ; bobine par COL-D → ceinture haute → COL-P (P31/G28 120 cm), puissance par la ceinture basse, plus et moins ensemble (P43 120, G32 140), P44 40 ; coup-de-poing à 520, armement pan droit 510 : sans
changement. **Recommandation : coup-de-poing sur le flanc droit**, du côté de la carte
Sécurité (boucle de 30 cm au lieu de 80) ; à gauche ça marche aussi, par la ceinture haute.

### 12.3 Les chemins de câbles

Matériel : tout est imprimé (`plans/elec/goulottes`, dépôt didier-atelier ; David, 23/12), vissé au
bois par des vis de 4 × 16. Les trois **colonnes** sont des goulottes à lamelles avec couvercle ; les
**horizontales**, des gouttières ouvertes vers le haut, qui suivent les angles de 135° d'une
seule pièce et débouchent dans des fenêtres des colonnes ; les deux **montées** et la **porte**, de simples serre-câbles
sur embases. 25 × 25 suffit partout : COL-P, la plus chargée, porte 22 fils à z 360, environ 170 mm² pour
360 utiles (diamètres extérieurs supposés).

| Code | Nom | Où | Ce qu'il porte | Taille |
|---|---|---|---|---|
| **COL-P** | colonne puissance | pan diagonal arrière droit, du cadre à la tablette, puis vers la tête | rails 5/12/24 V vers la pile, 24 V des servos, rubans LED | 25 × 25 |
| **COL-C** | colonne commande | même pan, à 30 mm de COL-P | signaux des servos, commande des roues (blindée), paires de sécurité, 12 V de l'odométrie | 25 × 25 |
| **PILE-D** | bord droit de la pile (20/12) | dessus de la plaque 430, serre-câbles à z 435 : pourtour de 5 mm de la pile (y −55), puis derrière elle jusqu'au pied de COL-P | les 12 fils de la pile vers COL-P (P15, P18, P20, P23-P26, P36, G07, G22, G23, G30) ; dans la bande de 20 mm pile ↔ servo, posés sur la plaque : le puits reste vide | serre-câbles |
| **COL-D** | colonne données | pan diagonal arrière gauche | USB, réseau, nappe caméra ; et, dans sa gaine à part, le 12 V de la carte Audio | 25 × 25 |
| **CEINT-B** | ceinture basse | horizontale, de 45 à 70, sur le pan arrière et les deux diagonaux | les seuls fils qui changent de côté en bas : masse audio vers l'étoile, puissance du klaxon (P43, G32) | 25 × 25 |
| **CEINT-H** | ceinture haute | horizontale sur le pan arrière, de 520 à 545, sous la tablette | ce qui va au bras gauche et aux boutons du dos | 25 × 25 |
| **LIS-D320**, **LIS-G320** | lisses de l'étage 320 | pans droit et gauche, de 345 à 370 (au-dessus du rail) | droite : force et commande de la carte Moteurs ; gauche : tout l'audio de la carte Audio | 25 × 25 |
| **LIS-D430**, **LIS-G430** | lisses sous l'étage 430 | pans droit et gauche, de 385 à 410 (sous le rail) | droite : 5 V du Pi 5 ; gauche : USB et réseau des Pi | 25 × 25 |
| **MONT-D** | montée droite (serre-câbles) | pan droit, du cadre au bas de la boîte contrôle (0 à 75) | les câbles des convertisseurs et de la barre 24 V vers la boîte, plus et moins ensemble | 25 × 25 |
| **MONT-G** | montée audio (serre-câbles) | pan gauche avant, du cadre au rail audio (0 à 150) | sortie de la SD-150, plus et moins ensemble | 25 × 25 |
| **CHARN-B** | charnière basse | gaine tressée souple, entre 150 et 220 | 12 V et télécommande (REM) de l'ampli | gaine 12 |
| **CHARN-H** | charnière haute | gaine tressée souple, entre 380 et 415 | ligne vers la mixette, USB de la mixette, USB de la webcam si elle est sur la porte | gaine 12 |
| **PORTE-B** | bas de la porte (serre-câbles) | de la charnière basse à l'ampli, à z 150 | 12 V et « − » de l'ampli (P28, G25), attachés ensemble | serre-câbles |
| **PORTE-H** | haut de la porte (serre-câbles) | de la charnière haute à la mixette, à z 440 | webcam (L18), ligne et USB de la mixette (A04, A05) | serre-câbles |
| **DOS** | passe-fils du pan arrière | deux œillets à 345, côté gauche | micro HF, 12 V du récepteur (le klaxon passe face à COL-D depuis le 21/12) | œillet 12 |
| **CAI-24** | couloir 24 V | au FOND de la caisse, tout droit entre les boîtes « caisse » et « moteurs » (24/12) | pack, fusible, boîtes, relais, SmartDrive | attaches collées |
| **CAI-D** | bord droit | haut du pack, puis dessus de la boîte moteurs, jusqu'à MONT-D (28/12) | sorties des convertisseurs et 24 V vers la boîte de distribution | serre-câbles |
| **CAI-SD** | 24 V des SmartDrive | fond de l'allée, puis monte à droite de la pile (24/12) | 24 V des SmartDrive | attaches collées |
| **CAI-CONV** | peigne des convertisseurs | sur le râtelier, côté pack | entrées 24 V et sorties des convertisseurs | peigne imprimé |
| **CAI-MOT** | allée des moteurs | rive droite, puis fond de l'allée | odométrie, capteurs, commande des SmartDrive jusqu'à CAI-AV | attaches collées |
| **CAI-AV** | rebord avant | sous la tôle, au-dessus du moteur droit (24/12) | commande des SmartDrive, loin du 24 V | attaches collées |
| **CAI-ODO** | tour de la tablette de l'Odométrie | au-dessus du moteur gauche (24/12) | USB de l'odométrie | serre-câbles |
| **CAI-G** | rive gauche | paroi gauche de la caisse, sous le rebord | USB de l'odométrie et du lidar | 25 × 25 |
| **CAI-AR** | coin arrière gauche | de la prise de charge au râtelier des SD-50, par-dessus la SD-150 (28/12) | charge 24 V, rien d'autre | gaine |
| **TÊTE-D**, **TÊTE-G** | montées de tête | prolongent COL-P/COL-C et COL-D à travers la tablette | droite : servos et LED ; gauche : USB du micro | gaine tressée |
| **SOUS-320** | dessous droit de l'étage 320 (22/12) | de COL-P au bord avant, sous la plaque, à z 300 | alimentation et réseau du routeur | serre-câbles |
| **PLAQUE** | sur une plaque | fil qui ne quitte pas sa plaque ou sa pile | nappes | serre-câbles sur la plaque |

**Règles de séparation.**

- **Audio** : uniquement à gauche et devant. Il ne croise les données qu'une fois, à angle
  droit, là où la lisse gauche de 320 passe devant COL-D.
- **Commande des roues** (L06, L07) : câble blindé, dans COL-C, jamais dans la même goulotte
  qu'un câble de puissance ; dans la caisse elle croise les câbles moteurs à angle droit.
- **Sécurité** (bobine du relais, coup-de-poing, armement) : paires torsadées dans COL-C,
  étiquetées, tout le trajet à droite puisque la carte Sécurité et le relais y sont.
- **230 V** : plus aucun à bord (28/12).
- **Rien dans l'ouverture de la porte** (318 pour une plaque de 318) : les gaines de charnière
  s'ancrent sur la face intérieure du pan gauche, hors des hauteurs balayées par une plaque
  qui sort (230 à 370 et 420 à 440).

### 12.4 Chaque fil du cahier sur son chemin

| Fils | Trajet |
|---|---|
| P01, P02, P03, P04 | CAI-24 |
| P05, P06, G06, G08 | CAI-24 → CAI-SD (fond de l'allée, puis droite de la pile) |
| P38, P39 | direct, du bornier au moteur voisin |
| P10, P11, P12, P13 | CAI-CONV |
| P16, G19 | CAI-AR → CAI-CONV |
| P40, G10 | CAI-D → MONT-D → boîte |
| G01 | CAI-24 |
| P17, G03, P19, G02, P41, G04 | CAI-CONV → CAI-D → MONT-D → boîte (chaque « + » avec son « − ») |
| P42, G05 | CAI-CONV → MONT-G → rail audio (barre « − » du rail pour G05) |
| G31 | CEINT-B → COL-P : **un seul fil** de la barre « − » audio à l'étoile (§12.6 point 4, appliqué le 14/12) |
| P37 | dans la boîte |
| P14, G18 | boîte → COL-P → SOUS-320 → routeur |
| P15, P18, P20, P25, P36, G07, G22, G30 | boîte → COL-P → PILE-D → pile (G07 dans l'autre sens) |
| P21 | boîte → COL-P → LIS-D430 → Pi 5 |
| P22, L01 | PLAQUE (étage 430, par la lumière de la plaque) |
| L02 | PLAQUE (dans la pile) |
| P23, P24 | pile → PILE-D → COL-P → TÊTE-D |
| P26, G23 | pile → PILE-D → COL-P → LIS-D320 → carte Moteurs |
| P27 | pile → COL-C → CAI-MOT → CAI-ODO → Odométrie |
| P07 | COL-P → CEINT-H → épaule gauche |
| P08 | CAI-24 → COL-P → épaule droite |
| P09 | CAI-24 → COL-P → TÊTE-D → cou |
| P33 | pile → COL-C → CAI-24 (descend contre le pack) → relais |
| P34 | pile → pan droit (direct) si le coup-de-poing est à droite ; sinon COL-C → CEINT-H |
| P35 | pile → pan droit (direct), 20 cm |
| L03 | PLAQUE à PLAQUE, verticale à l'aplomb, à droite |
| L04 | PLAQUE (étage 320) |
| A02, A03 | carte Audio → LIS-G320 → COL-D → VoiceTone |
| L05 | pile → CEINT-H → boutons du dos |
| L06, L07 | carte Moteurs → LIS-D320 → COL-C → CAI-MOT → CAI-AV → SmartDrive |
| L08, L09 | carte Moteurs → LIS-D320 → COL-C → TÊTE-D → yeux |
| L10 | carte Moteurs → LIS-D320 → COL-C → TÊTE-D → cou |
| L11 | carte Moteurs → LIS-D320 → COL-C → CEINT-H → épaule gauche |
| L12 | carte Moteurs → LIS-D320 → COL-C → épaule droite |
| L13, L21 | Pi 4 → LIS-G430 → COL-D → CAI-G (→ CAI-ODO → Odométrie), lidar |
| L14, L15 | CAI-ODO → CAI-MOT (Odométrie → roues, derrière les moteurs) |
| L16 | Pi 4 → bord avant de la plaque → LIS-D430 → COL-C → SOUS-320 → routeur |
| L17 | Pi 5 → LIS-D430 → COL-C → SOUS-320 → routeur |
| L18 | Pi 5 → webcam : direct si elle est sur un pan fixe, CHARN-H → PORTE-H si elle est sur la porte (H5) |
| L19, L20 | Pi 5 → bord avant de la plaque → LIS-G430 → COL-D → TÊTE-G |
| L22 | sur la carte, pas de fil |
| P28 | rail audio → CHARN-B → PORTE-B → ampli |
| P29 | rail audio → pan gauche → COL-D (gaine à part) → LIS-G320 → carte Audio |
| P30, G27 | rail audio → COL-D → VoiceTone |
| P31, P32, A01 | carte Audio → LIS-G320 → DOS |
| A04 | carte Audio → LIS-G320 → CHARN-H → PORTE-H → mixette |
| A05 | mixette → PORTE-H → CHARN-H → LIS-G430 → bord avant de la plaque → Pi 5 |
| A06, A07, A08 | restent sur la porte : A06 par PORTE-H, A07 et A08 directs |
| A09 | sur le récepteur, dehors |
| A10, A11 | routeur → COL-C → plaque noire au-dessus du torse : 2 antennes 4G et 2 Wi-Fi, dehors, derrière la tête (déjà posées par David ; GPS non branché). Boucle libre au routeur, qui sort avec l'étage 320 |

À leur endroit le plus chargé, COL-P porte une dizaine de câbles, COL-C sept, COL-D cinq dont
deux câbles réseau : tout tient dans les tailles ci-dessus, pas dans une gaine de 20 mm.

### 12.5 Accès, chaleur, bruit

**Gestes, porte ouverte.**

| Geste | Comment | Démontage |
|---|---|---|
| Lire les LED des rails, changer un fusible de départ | boîte du pan droit, rail audio du pan gauche, à hauteur de main | aucun |
| Voir les voyants du routeur, brancher un RJ45 | en façade, sous l'étage 320, à droite | aucun |
| Sortir un Pi, changer sa carte SD | débrancher, vis moletée, tirer le traîneau | aucun (20 s) |
| Brancher un écran ou un clavier sur un Pi | prises face à la porte | aucun |
| Régler le VoiceTone | molettes face à la porte, au fond en bas | aucun |
| Atteindre une fiche des cartes Audio ou Moteurs | tirer la plaque 320 de 10 cm (position de service) | une vis moletée |
| Sortir l'étage 320 (changer une carte) | débrancher les fiches de la plaque, tirer | fiches + une vis moletée |
| Régler ou débrancher un convertisseur, un SmartDrive | main dans le puits, borniers en haut | aucun |
| Changer le fusible général, voir le relais | main dans le puits, à droite | aucun |
| Changer un convertisseur | le sortir de son râtelier par le puits | 2 vis du râtelier |
| Sortir l'étage 430 (changer la carte Puissance ou Sécurité) | une quinzaine de fiches à débrancher, étiquetées | le plus long ; rare |
| Atteindre les moteurs de roue, le pack | sous le rebord | **démontage** (rare, assumé : le pack ne bouge jamais) |

Ce qui reste difficile et que cette étude ne résout pas : les fiches de la pile, au fond de
l'étage 430 entre les deux servos des bras, dans 70 mm de hauteur. À regarder de nouveau
maintenant que H1 est mesurée : pile centrée, 20 mm de chaque côté.

**Chaleur.** Ordres de grandeur, pas des mesures : les convertisseurs perdent 15 à 25 W en
jeu, les deux Pi, le routeur et l'ampli à peu près autant ; soit 40 à 50 W dans un corps en
bois fermé. La caisse ouverte sur le torse fait cheminée : il faut une entrée d'air en bas
(ouïes dans la tôle de la caisse, côté convertisseurs) et une sortie en haut (ouïes dans le
pan arrière, sous la tablette). Pas de ventilateur près du micro. Les convertisseurs gardent
10 mm d'air entre eux ; goulottes, râtelier et rails en PETG. **À mesurer une fois** porte
fermée après 30 min de jeu : la température sous la tablette et celle du Pi 5.

**Bruit audio.**

- Tout l'audio est à gauche et devant ; les moteurs, les SmartDrive et le 24 V des servos
  sont à droite et devant-bas. La SD-150 est le seul appareil audio de la caisse.
- La sortie de la SD-150 monte avec son « − » dans la même goulotte : pas de boucle.
- Le câble du micro HF (A01) est le plus fragile : 40 cm, seul dans la lisse gauche avec les
  deux fils 12 V de la carte Audio, loin du routeur et de la colonne puissance.
- L'audio rejoint les Pi par deux liens de masse : G31 (barre « − » audio → étoile) et l'USB de
  la mixette (A05). La boucle qu'ils forment passe par le blindage de A04 ; le transfo T1 de la
  carte Audio, obligatoire, la casse. G31 est conservé (§6, corrigé le 19/12).

### 12.6 Incohérences trouvées

| # | Où | Constat | Correction proposée |
|---|---|---|---|
| 1 | `longueurs.py`, `trace()` | un fil sans « colonne » ni « charnière » dans son chemin est tracé en ligne droite. Contrôle rapide sur les 74 fils tracés : 6 percent une plaque hors de tout passage (P26, L16, L17, L19, A01, A05), 7 traversent le milieu du torse (P07, P14, P27, P30, L12, L13, A04) | chemins nommés du §12.3 |
| 2 | `longueurs.py`, point `CHARN` | la charnière est placée au milieu du pan diagonal avant gauche, qui fait partie de la porte ; elle est à l'arête entre le pan gauche et la porte | deux points, bas et haut, sur l'arête |
| 3 | `etage.scad` | encoches de 14 mm de rayon : trop petites pour ce que portent les colonnes (deux câbles réseau, quatre USB, une dizaine de paires) | recul de 30 mm le long des pans diagonaux |
| 4 | cahier G05 | depuis le 04/12 le « + » de l'ampli part du rail audio à gauche, mais son « − » revient à l'étoile à droite : grande boucle, et un câble de 4 mm² qui traverse | barre « − » dans le rail audio, la SD-150 y arrive, un seul fil vers l'étoile par CEINT-B. **Appliqué le 14/12 (G05, G31)** ; touche à la masse en étoile : à faire relire avant câblage (§6) |
| 5 | cahier, colonnes `chemin` et `note` | quinze lignes parlent encore du « coffre » (P17, P19, P27, P36, L13 à L17, A10, G01 à G05) alors que les convertisseurs sont dans la caisse et l'Odométrie devant | codes du §12.3 |
| 6 | cahier P33, P34, P35 | passent par la colonne de gauche alors que la carte Sécurité, le relais et l'armement sont à droite ; les notes de P34 et L21 disent « emplacement à choisir » alors que c'est décidé | COL-C ; notes à jour |
| 7 | `agencement_3d.py`, `TAILLES` | boîte de distribution 90 × 40 × 60 au lieu de 126 × 133 × 30 (plan `bornier-distribution`) ; SmartDrive 85 × 25 × 60 au lieu de 105 × 106 × 38 (fiche lue le 08/11) : dessinés à leur taille, ils ne tiennent pas entre les moteurs | tailles réelles ; SmartDrive dans l'allée |
| 8 | modèle (**fait le 20/12** : servos modélisés, H1 mesurée) | les **servos des bras** n'y sont pas, alors qu'ils occupent le dessus de l'étage 430 contre les pans ; le gros haut-parleur central non plus, et l'ampli est dessiné à sa place | ajouter ces volumes (H1) |
| 9 | `longueurs.py`, Odométrie et SD-150 | placées sous le rebord de la caisse (l'ouverture fait ≈ 300), donc invisibles d'en haut | Odométrie en retrait ; SD-150 : accepter, on n'y touche pas |
| 10 | chargeur | trois versions : caisse (§3.1), bas du torse contre le pan arrière (modèle, « à valider »), arrière de la caisse (décision) ; P16 est noté « hors robot » au §7 mais a une longueur | rangé sous l'étage 320 (28/12, §12.14) |
| 11 | `etage.scad` | les deux Pi y sont l'un derrière l'autre au fond ; `longueurs.py` les met côte à côte devant (décision du 21/11). Le README des étages parle encore de 311,8 mm et de gabarit carton | mettre `etage.scad` à jour |
| 12 | §3, §5.1, §2 de cette étude | décrivent encore le coffre des alims, les convertisseurs sur les pans et le bornier remplacé par la carte Puissance | bandeau « remplacé par §7 bis et §12 » en tête de ces sections |
| 13 | §5.3 | « 74 lignes » ; le cahier en a 82 | corriger |

### 12.7 Hypothèses qui restent

| # | Hypothèse | Ce qui la lève |
|---|---|---|
| H1 | la pile de 100 × 100 tient au fond de l'étage 430 sans toucher les servos des bras | **levée le 20/12** : mesuré, elle tient centrée avec 20 mm de chaque côté |
| H2 | il reste environ 190 mm entre le pack et les moteurs : la rangée de convertisseurs (97) et l'allée des SmartDrive (38) y tiennent avec leurs jeux | **levée le 20/12** : 180 mesurés, ça tient (pack avancé de 5) |
| H3 | il y a au moins 55 mm libres au-dessus du pack, patte comprise | **fausse (28/12)** : pack de 144 de haut, chargeur déplacé (§12.14) |
| H4 | le torse est centré sur la caisse | se lit au remontage ; ne change que des longueurs, couvertes par la marge |
| H5 | la webcam du buste est sur un pan fixe, pas sur la porte | photo existante à relire ; sinon L18 passe par CHARN-H |
| H6 | les embases des cartes Audio et Moteurs sont sur le bord qui regarde la porte | à lire dans les fichiers KiCad (pas une question pour David) |
| H7 | la tablette se perce aux deux coins arrière pour TÊTE-D et TÊTE-G | au remontage |
| H8 | ~~klaxon dehors~~ **levée 21/12 : dehors, pan diagonal arrière droit du robot, sous l'étage 430** ; BLX4 à 450 au dos | déjà notées au §7 bis ; ne changent que deux longueurs |
| H9 | une SD-50B accepte d'être montée debout, bornier en haut | fiche Mean Well à relire (sens de montage) |
| H10 | le modèle monté est bien le SmartDrive MDS40B | étiquette à lire au démontage (déjà demandé au §7 bis) |

**Les trois questions à David** (une fois, une cote chacune) :

1. **Servos des bras, au-dessus de l'étage 430** : de combien chaque servo dépasse-t-il du pan
   vers l'intérieur, et entre quelles distances du pan arrière se trouve-t-il ?
2. **Caisse** : quelle distance libre entre le pack et l'arrière des moteurs de roue ?
3. **Au-dessus du pack** : quelle hauteur libre jusqu'au haut du cadre, patte de fixation
   comprise ?

### 12.8 Ce qu'il faudra changer pour que le plan suive

**Fait le 04/12** : points 1, 2, 3 (servos sous H1, HP central ≈, ampli sur le pan de porte
opposé à la charnière), 4, 5, 6, 7, 9, 10. Contrôle de tracé `fils_hors_chemins()` dans
`agencement_3d.py` (règles dans `longueurs.defauts_segment`) : aucun fil ne perce une plaque hors
lumière, ne traverse le volume central (hors nappes collées aux plaques), ne passe dans
l'ouverture de la porte ni ne traverse un pan hors passe-fil. Sur l'ancien modèle il rougit
30 fils (11 percent une plaque, 13 traversent le milieu, 3 l'ouverture de la porte, 14 un
pan) ; sur le nouveau, 0. Écarts au §12.4, imposés par la géométrie : **L12** passe par la
jambe droite de CEINT-H (de COL-C, au fond du pan diagonal, un fil en angles droits traverse
soit le milieu, soit le pan) ; **L18** passe par CHARN-H → PORTE-H car la webcam est dessinée sur
la porte (H5 reste ouverte). Codes ajoutés au §12.3 : **BORD-430** (dessous du bord avant de
la plaque 430), ~~LUM-320~~ (lumière d'A02/A03, supprimée le 22/12 : le VoiceTone est au fond), **LUM-430** (nappe GPIO et 5 V du Pi 4),
**LUM-430D** (descente de la nappe L03 à droite de la pile : **passage à valider**, le §12.8
point 11 ne prévoit qu'une lumière pour A02/A03). Routeur avancé de 25 pour se poser devant la
ceinture basse (les deux occupent le pan arrière entre 45 et 70). Cartes à x = −32 : « au fond »
ne permet pas plus avec le recul de 30 (le coin de la carte Audio toucherait la cheminée).
**Pas fait** : point 8 (G05, masse en étoile, à relire au §6 : G05 garde sa définition, par
CAI-CONV → MONT-D), points 11 et 12 (dépôt des plans, hors de ce dépôt). À noter pour le
point 11 : avec le recul, une plaque ne tient plus dans ses rails que sur 86 mm (de −27 à 59)
au lieu de 124. Les goulottes MONT-D et MONT-G croisent le tasseau gardé à 30 (entaille ou
goulotte interrompue).

Liste d'origine :

**`longueurs.py`**

1. Remplacer les trois passages `COL_P`, `COL_L`, `CHARN` et la fonction `trace()` par une
   table de **chemins nommés** (les codes du §12.3), chacun décrit par ses points le long des
   pans. Un fil = une suite de chemins ; sa longueur = la somme des tronçons parcourus, plus
   les deux bouts libres jusqu'aux appareils.
2. Corriger les points : charnière sur l'arête, à deux hauteurs ; routeur sous la plaque 320 à
   droite (22/12) ; chargeur au-dessus du pack (changé le 28/12, §12.14) ; SmartDrive dans l'allée ; Odométrie en retrait ;
   VoiceTone debout contre le pan arrière (22/12) ; étoile dans la boîte ; barre « − » du rail
   audio.
3. Ajouter les volumes manquants : servos des bras (après la question 1), gros haut-parleur
   central, ampli à sa vraie place sur la porte.

**`agencement_3d.py`, `agencement_freecad.py`**

4. Tailles réelles de la boîte de distribution et des SmartDrive.
5. Un calque « Chemins » : les goulottes dessinées comme des volumes, pour que le contrôle
   des chevauchements les voie.
6. Trois contrôles qui rougissent, à vérifier par mutation : aucun tronçon de fil hors d'un
   chemin nommé ; aucun fil à travers une plaque hors lumière ; rien dans l'ouverture de la
   porte ni dans le puits central.

**Cahier**

7. Colonne `chemin` : la suite de codes du §12.4, à la place du texte libre.
8. G05 : redéfini (SD-150 « − » → barre « − » du rail audio) et une ligne nouvelle pour le
   fil unique vers l'étoile — **après relecture de la masse**.
9. Notes périmées de P34, L21, P16 ; lignes « coffre ».
10. Longueurs recalculées : elles vont changer pour presque tous les fils (le total annoncé
    de 45 m aussi).

**`plans/elec/etages/etage.scad`** (dépôt des plans)

11. Recul de 30 mm le long des pans diagonaux à la place des encoches ; les deux Pi côte à
    côte devant ; sur la plaque 320, les trous du support du routeur (22/12 : plus de lumière
    A02/A03 ni de berceau du VoiceTone) ; README à jour.

**`plans/elec/bornier-distribution`**

12. Recompter les embases depuis la décision du 03/12 (un seul point de distribution) et
    dessiner le petit boîtier du rail audio avec sa barre « − ».

### 12.9 Relecture complète de l'agencement (22/12)

Chaque appareil relu selon trois questions : qu'est-ce qui le tient, comment on l'atteint, comment
on le sort. Les défauts trouvés et leur correction :

| Défaut | Correction |
|---|---|
| SmartDrive dessinés sans leur platine (105 × 106 × 38) et sans support | 125 × 107 × 47, un support imprimé chacun |
| Plaques d'étage tenues sur leurs 86 mm avant seulement, cartes en porte-à-faux derrière | un taquet sur le pan arrière sous chaque plaque (« Appui arrière ») |
| Boîtes « caisse » et « moteurs » remplacées par des barres de principe | à leurs vraies cotes, face à face, chaque fil sur son emplacement |
| SD-150 à 1 mm du moteur gauche | reculée, 9,5 mm |
| Coup-de-poing et armement dessinés dans le vide, à côté du torse | sur les pans diagonaux arrière, sous la ceinture haute |
| COL-D dans la SD-50 12 V | la colonne commence à 12 |
| 24 V des SmartDrive (40 A) faisant le tour de la caisse | tout droit par CAI-SD : P05 80 → 60 cm, P06 65 → 50, G06 80 → 60, G08 65 → 45 |
| L16 à travers le Pi 5, L14 et L15 à travers les moteurs, P01 à travers une boîte | trajets corrigés |
| VoiceTone, routeur et SD-50 sans support | pièces dessinées, §12.10 |
| Goulottes dessinées en tubes de couleur, prises pour des câbles | grises, à leur vraie section, à plat contre leur pan |

**Contrôles ajoutés** (`agencement_3d.py`, éprouvés par `test_agencement.py`) : goulottes à 45°
comparées par leur vrai pourtour ; supports compris dans les chevauchements ; `sorties_bloquees()` :
un étage sort droit par la porte, les appareils de la caisse sortent par le haut. Ils ne voient pas les
fiches et leur rayon de courbure, ni un fil qui traverse un appareil.

**À confirmer** (gardé pour plus tard) :

1. Largeur libre entre les deux moteurs, dans la caisse (200 supposés, 170 au moins ; §12.11).
2. Écart entre la caisse et les roues (65 mm avec la voie de 0,58 m).
3. Hauteur des fiches du VoiceTone (70 supposés, 30 de marge).
4. Place du capteur inductif des roues : dedans ou dehors.
5. De quel côté le pack sort ses câbles (bout droit supposé).
6. Coup-de-poing à gauche (décidé) ou à droite, près de la carte Sécurité (recommandé, fil plus court).

### 12.10 Supports imprimés et ordre de montage (22/12)

Toutes les pièces sont dessinées dans `plans/elec/supports-interieur` (dépôt didier-atelier), dans le repère de
`longueurs.py`. Son README donne l'ordre de montage du bas vers le haut, la visserie et le perçage du fond.

| Défaut trouvé en les dessinant | Correction |
|---|---|
| Rien ne portait le chargeur (« pont » de principe, 1 mm au-dessus du pack) | deux chevalets, 5 mm d'air |
| Pattes des boîtes « caisse » et « moteurs » dans le pack et le fusible général | plus de pattes : un pied chacune, 2 vis prises d'en haut |
| Boîtes « contrôle » et « moteurs » : rangées imprimées dans l'ordre inverse du plan | pièces en miroir |

Contrôle : chaque pièce croisée avec tous les appareils, goulottes et autres pièces, aucune ne se touche.

### 12.11 SmartDrive vissés sur la caisse (24/12)

David : les moteurs étaient dessinés trop larges. Vrai : 151 mm dedans, alors que le réducteur, le pignon et la
chaîne sont dehors. Il reste ≈ 200 entre les deux corps (**hypothèse**, `LARGEUR_ENTRE_MOTEURS`), au lieu de 89.

- Les deux SmartDrive passent sur la paroi avant, l'un devant l'autre, sans pièce imprimée ; `plans/elec/support-smartdrive`
  est abandonné. Prix à payer : celui de derrière, sous le rebord, ne se sort qu'après celui de devant.
- Avant de visser : platine isolée des bornes (+, −, sorties moteur), au multimètre, SmartDrive débranché.
- L'Odométrie, dessinée 70 × 50 pour 92 × 84 en vrai, va à plat au-dessus du moteur gauche (idée de David), sur
  `odometrie.stl`, pendue sous le coin de tôle : elle ne touche pas le moteur (chaleur, vibrations). Les coins de tôle de l'avant sont
  maintenant dessinés et contrôlés ; ils cachent environ la moitié de la carte, mais aucune prise. USB-C coudé conseillé.
- L'allée entre convertisseurs et moteurs est entièrement libre.
- Longueurs : P06 50 → 80 cm, G08 45 → 80, P27 et G24 175 → 215 ; P38 et P39 raccourcis de 10.

### 12.12 Fils posés, plus en l'air (24/12)

David : « on dirait de la plomberie, mais les fils ne restent pas comme ça au milieu ». Une vingtaine de fils
passaient en l'air dans la caisse, sur 10 à 48 cm ; trois traversaient un moteur ou un SmartDrive.

- Chaque chemin de la caisse est maintenant posé sur le fond, une paroi ou un support, tenu tous les 60 mm.
- Le relais 40 A passe devant le fusible général : le couloir 24 V va tout droit du pack aux SmartDrive, au fond.
- `fils_en_l_air()` refuse un plan où un fil fait plus de 90 mm sans appui dans la caisse, ou traverse un appareil.
- Au dessin : coins arrondis, fils côte à côte, serre-câbles en noir. Les longueurs restent calculées sur le trajet à angles droits, un peu plus long.
- H : ordre des bornes des SmartDrive ; tôle du dessus supposée aux quatre coins.

### 12.13 Porte sans goulotte (24/12)

David : « quel intérêt de les passer dans une goulotte pour 2 câbles ? ». Aucun : il passait 2 câbles en bas, 3 en haut,
et rien du cahier dans la verticale entre les deux.

- Les trois pièces de porte (`porte-basse`, `porte-haute`, `porte-montante`) et un couvercle ne sont plus à imprimer.
- PORTE devient PORTE-B et PORTE-H, tenus par des serre-câbles sur embases vissées. Le 12 V de l'ampli reste loin de l'audio.
- Charnière : la gaine est tenue à ses deux bouts et libre entre les deux, avec du mou pour l'ouverture. Longueurs inchangées.
- Les trois colonnes, les ceintures et les lisses gardent leurs goulottes.

### 12.14 Pack mesuré, chargeur rangé, prise de charge (28/12)

David a sorti la batterie et l'a mesurée : 82 de profond, 144 de haut, 320 de long. Le plan en comptait 100 × 75 × 280.

- **Pack** : debout contre la paroi arrière, derrière sa cornière de butée, qui existe déjà et reste. Décalé de 20 vers la
  droite du robot : centré, il toucherait la SD-150. Sortie du BMS supposée à droite (H).
- **Chargeur** : plus de place au-dessus du pack. David : dehors pour charger, mais rangé dedans. Bac imprimé `chargeur.stl`
  sous l'étage 320, à gauche ; il sort par la porte. Les deux chevalets et la ligne S01 (230 V) disparaissent.
- **Prise de charge** : XT60 de panneau à l'arrière, dans le coin gauche que le pack laisse libre, avec capuchon. Elle arrive
  sur la boîte caisse, rangée 2, derrière un fusible 10 A (P16, G19), et non sur le pack : le « − » passe ainsi toujours par
  P− du BMS. L'ancienne prise prenait d'après la vidéo son « − » directement sur les cellules : le BMS ne voyait pas la charge.
- **À vérifier en vrai** : profondeur du haut-parleur central, donnée à 60 sans mesure (5 mm d'air avec le chargeur) ; place
  des cordons dans la case de 33 de haut ; la connectique du chargeur, à adapter à la XT60.
