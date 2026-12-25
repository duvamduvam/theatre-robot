# Étude — articuler le tronc de Didier (2026-10-25)

> **Statut : ÉTUDE, rien d'acté.** Recherche web du 25/10 (4 collectes parallèles + passe
> ciblée), croisée avec le stock (`.iaction/connaissances/inventaire-stock.md`).
> Tous les prix cités ont été **lus sur la page** à la date indiquée ; ceux qui ne
> viennent que d'un extrait de moteur de recherche sont marqués *(extrait)* et ne
> doivent pas entrer dans une commande sans relecture.

> ⚠️ **RÉVISION du 25/10 (soir) — lire d'abord le §10.** Les vérins électriques des
> §0 et §4 sont **déclassés pour l'expressivité** : ~25°/s, quand un buste humain
> détendu se penche à 60-104°/s. Le §10 les remplace par des moteurs rapides et
> réversibles. La construction est prévue dans ~2 ans : on optimise l'expressivité,
> pas le prix d'aujourd'hui.

> ⚠️ **RÉVISION du 25/12 — lire d'abord le §11.** Recherche refaite sous le critère
> « simple et solide ». Elle garde le cardan, remplace les courroies du §10 par deux
> biellettes poussées par des moteurs fixes, et montre que l'accélération est bornée par
> le basculement de la base : l'objectif de 20 rad/s² du §10 ne tient pas.

> ✅ **CHOIX DE DESSIN du 25/12 (soir) — §12.** À la demande de David, le modèle v2 est
> dessiné avec **deux moteurs qui tirent chacun une boucle de câble**, mécanisme apparent.
> Le cardan, les moteurs fixes et les limites du §11 restent ; les biellettes deviennent
> la variante de repli.

## 0. Cible : la PROCHAINE version (Didier v2, concept « robot triangle »)

> Précisé par David le 25/10 : l'étude vise la **v2**, pas le Didier actuel. Les §4.2,
> 4.3 et 9 ci-dessous (2 vérins sur un cardan, MDDS30 de rechange, peser/couper le
> torse actuel) sont **remplacés** par cette section. Le reste (familles écartées,
> ressorts, respiration, sécurité) tient toujours.

**Schéma** : `docs/pictures/tronc-v2-verins.svg`, généré par
`docs/outils/schema_tronc_v2.py` (cotes copiées du concept, cinématique calculée —
relancer le script si le concept change).

**La v2 a déjà la place.** Le concept (`~/Nextcloud/dev/didier/plans/concepts/triangle-3roues`)
pose le corps sur une **colonne télescopique** (±40 mm) terminée par un **cardan Ø110**,
avec **3 ancrages de vérins** entre les pointes du caisson (r405) et le dessous du corps
(r215, z705). Il n'y a rien à inventer, seulement à **motoriser ces 3 vérins** :

- **3 vérins = 3 mouvements** : hauteur (les 3 ensemble), tangage (V0 avant contre
  V120 + V240), roulis (V120 contre V240) ;
- ⚠️ **Ça rouvre une décision du 16/07.** Le concept a acté des vérins **à gaz,
  passifs**, parce qu'un vérin électrique autobloquant n'a aucune souplesse et se
  fait marteler par les chocs de la scène (seuils, appuis). Le plan-de-route avait
  posé la condition d'un retour à l'actif : **un étage élastique en série**
  (silentbloc ou ressort précontraint à l'ancrage), **jamais le vérin seul**. La
  proposition la respecte ;
- le **vérin** : 24 V, **course 100 mm**, potentiomètre 10 kΩ, autobloquant, IP65,
  modèle 0041502-2 — **110,00 €** (alu), lu le 25/10 :
  <https://verinelectrique.fr/products/verin-electrique-2000n-100mm-actionneur-lineaire-avec-potentiometre>.
  Entraxe des œils : **235 mm rentré / 335 mm sorti**, œils Ø6. Expédié de **Hong
  Kong** (3 à 7 jours ouvrés) ; la page annonce **~20 % de droits à l'import**.
  Choisir la variante **300 N à 40 mm/s** au moment de la commande ;
- **cinématique** (calculée par le script) : entre les ancrages actuels il y a
  322 mm, soit le vérin **presque à fond**. Il faut donc monter l'ancrage bas de
  **z445 à z468**, ce qui centre dans la course la plage utilisée à ±15°. Résultat :
  à ±15°, le vérin va de 241 à 329 mm, et il reste ±6 mm pour la hauteur ; à ±10°,
  il va de 252 à 311 mm, et il reste ±17 mm. La hauteur ±40 du concept et la
  pleine inclinaison ne sont **pas cumulables** : le logiciel bornera la somme ;
- la version **150 mm** (285/435, 115,00 €) a été essayée : son ancrage bas
  tomberait à z370, **sous le dessus du caisson** (z440). Elle ne loge pas ;
- **effort** : la colonne ne porte que le cisaillement et la torsion. Le **poids du
  corps** (10-20 kg) passe donc **par les vérins**. Avec ~190 N répartis sur 3 vérins
  inclinés d'environ 36°, plus le couple de bascule repris sur 21,5 cm, on reste
  sous ~200 N par vérin au pire (ordre de grandeur, à refaire au bilan de masse),
  pour 300 N disponibles ;
- **commande** : 3 canaux de pont en H (le MDDS30 n'en a que 2 ⇒ un driver de plus,
  à choisir) et 3 entrées ADC (RP2040). Un nœud `torso` à deadman, comme la note
  sécurité des anneaux tournants l'exige pour tout actionneur de cette classe ;
- **budget vérins** : 3 × 110,00 € = 330 € + droits, contre 45 à 105 € pour les vérins
  à gaz du plan-de-route.

## 1. Cahier des charges (David, 25/10)

| Critère | Valeur |
|---|---|
| Mouvements | **tangage** (pencher avant/arrière) + **roulis** (pencher sur les côtés) ; ondulation/respiration en bonus. Pas de rotation demandée |
| Amplitude | **petite : ±10-15°** |
| Masse au-dessus de l'articulation | **10 à 20 kg** (torse, bras, tête, électronique) — **non pesée** |
| Exigences | résistant (spectacle, chocs), pas cher, réactif — une latence est acceptable |

## 2. Ordres de grandeur (calcul, pas de source)

Hypothèse : centre de gravité du haut du corps à `h` = 30-40 cm au-dessus du pivot.

- **Couple statique** à tenir : `m·g·h·sin θ`. Pire cas (20 kg, 40 cm, 15°) :
  **20,3 N·m par axe**. Cas léger (10 kg, 30 cm, 10°) : 5,1 N·m. Prévoir une marge ×1,5
  pour la dynamique et les chocs.
- **C'est un pendule inversé** : la gravité aggrave l'inclinaison. Un actionneur
  réversible (servo, moteur sans balais, pas-à-pas sans courant) **laisse tomber le
  buste en butée** en cas de coupure. D'où le critère n° 1 ci-dessous.
- **Déplacement du centre de gravité du robot entier** à 15° : 20 kg × 0,35 m × sin 15°
  / 50 kg ≈ **3,6 cm**. Négligeable à l'arrêt ; à surveiller en roulant et au freinage
  (le buste penché en avant, Didier qui freine : les deux effets s'ajoutent).

## 3. Les familles examinées

| Famille | Verdict | Pourquoi |
|---|---|---|
| **Vérins électriques à vis trapézoïdale (Acme) avec potentiomètre** | ✅ **RETENU** | Autobloquants (tiennent sans courant), force largement suffisante, position absolue, 24 V, IP65, ~100 € pièce |
| Vérin DIY pas-à-pas NEMA17 + vis trapézoïdale imprimé 3D | 🟡 **Plan B économique** | Le moins cher et le plus silencieux (driver pas-à-pas silencieux), autobloquant avec une vis à petit pas. Mais **pas de position absolue** (il faut une prise d'origine par fin de course), perte de pas sous choc, robustesse artisanale. Force « 450 N » annoncée *(extrait, probots.co.in)* ; prix non relevés |
| Moteurs d'essuie-glace + potentiomètre (classique des simulateurs de course 2 axes) | ❌ | Couples catalogue de 3,5 à 7 N·m *(extrait)*, 10-23 N·m selon les forums (aucune fiche constructeur) ; neufs 88 à 217 € *(extrait)* donc pas moins chers qu'un vérin ; **jeu et usure rapide** rapportés par xsimulator (les gens ajoutent des ressorts de précharge) ; bruyants ; potentiomètre et accouplement à bricoler sur des arbres cannelés |
| Gros servos (RS485 24 V 120 kg·cm, Feetech STS3250…) | ❌ | 120 kg·cm = 11,8 N·m **bloqué** (le couple continu est bien plus bas) < 20 N·m ; réversibles ; aucun retour de fiabilité trouvé. RobotShop : 69,52 $ affiché pour le 120 kg·cm le 25/10, avec un faux prix barré (347,59 $) — prix douteux |
| Actionneurs de robotique à moteur sans balais (Robstride 02, CubeMars) | ❌ | 6 N·m nominal (17 en crête), 219,95 € l'axe (openelab, 25/10), 48 V nominal, **réversibles** : buste en butée à la coupure |
| Pas-à-pas NEMA23 + réducteur planétaire 20:1 | ❌ | 35 N·m nominal, mais 139,99 $ le réducteur **seul** (VXB, 25/10) + moteur + driver ; doit rester alimenté pour tenir |
| Câbles/tendons, colonne souple (ressort, élastomère, sandow) | ❌ comme actionnement | Aucune source ne montre une colonne souple qui porte 10-20 kg : le torse à câbles de référence (LARMbot, PMC9502744) mesure 26 cm et tire 1,3 N par câble, avec des pertes de tension. Le caoutchouc flue sous charge statique. **Mais les ressorts ont un rôle d'appoint** (§5) |
| Muscles pneumatiques (Festo DMSP) | ❌ | Compresseur, vannes, **bruit**, deux muscles par axe ; ~200 £ le plus petit (Hydraquip, 25/10) |

## 4. Recommandation

**Une articulation à 2 axes (cardan) + 2 vérins électriques 24 V à potentiomètre : un
devant pour le tangage, un sur le côté pour le roulis.**

### 4.1 Le vérin

Référence trouvée : vérin 50 mm de course à potentiomètre, verinelectrique.fr, lu le
25/10 ([page](https://www.verinelectrique.fr/products/verin-electrique-2000n-50mm-actionneur-lineaire-avec-potentiometre)) :

- **100,00 €** (alu) / 122,00 € (inox), TVA non précisée ;
- 12/24/36/48 V — **prendre 24 V** (le rail existe) ;
- le couple force-vitesse se **choisit à la commande** : **300 N à 40 mm/s** est le bon
  point (250 N à 55 mm/s si on veut plus vif) ;
- potentiomètre 10 kΩ, **autobloquant**, IP65, 46 à 56 dB, **cycle de service 20 %,
  5 min en continu au maximum**.

Concurrent noté : MPP-CCS (motionproplus), 200 N à 50 mm/s, < 45 dB, 129,00 € HT, lu le
25/10 — plus silencieux, mais **sans retour de position** sur la page : écarté tant
qu'une version à potentiomètre n'est pas trouvée.

À vérifier avant la commande : longueur rétractée (encombrement dans la caisse), pays
d'expédition (droits si hors UE), présence de fins de course internes.

### 4.2 La géométrie

- Course 50 mm pour ±15° ⇒ **bras de levier ≈ 9,7 cm** (`L = course / (2·sin 15°)`).
- Force demandée au pire cas : 20,3 N·m / 0,097 m ≈ **210 N** pour 300 N disponibles
  (marge ×1,4 sans ressorts, ~×5 avec, §5).
- Vitesse : 40 mm/s ⇒ ~24°/s : **±15° balayés en 1,3 s**, un geste de 10° en 0,4 s.
  Ce n'est pas nerveux, c'est **posé** — compatible avec « une latence acceptable ».
- **Rotules aux deux bouts de chaque vérin** : la charge latérale détruit un vérin bien
  avant la surcharge axiale (blog Firgelli, sim racing 3 axes). Le cardan porte le
  poids ; les vérins ne portent que le couple.
- **Butées mécaniques à ±17°** (au-delà de la course logicielle) : en cas de
  potentiomètre arraché, c'est elles qui arrêtent, pas le moteur.

Le cardan : un croisillon de transmission (agricole/auto) ou deux axes croisés sur
paliers à roulement. Il doit porter 100-200 N axial + les chocs. **Prix non relevés** —
le seul lu (cardan double 16 mm, Simply Bearings, 77,54 £ HT) est un modèle de
transmission d'arbre, pas le bon type.

### 4.3 Commande — rien à acheter

- **Cytron MDDS30** (en stock, 2 canaux = 2 vérins) ⚠️ c'est la **rechange des roues** :
  l'utiliser ici supprime la rechange.
- **RP2040** (en stock) : 2 entrées ADC lisent les potentiomètres, boucle de position
  locale ; liaison série vers le Pi comme l'odométrie.
- Côté ROS : un nœud `torso` à **deadman** (commande périmée ⇒ moteurs coupés, le vérin
  autobloquant garde la pose), branché sur l'arbitrage `animation_state` comme le cou.
- **Simulation d'abord** : 2 articulations dans l'URDF, protocole caméra sur le vrai
  robot avant toute séance avec l'acteur.

## 5. Ressorts de centrage — l'appoint qui change tout

Des ressorts entre la base et le torse qui **rappellent au centre** compensent la
gravité. Si leur raideur angulaire `k_θ` vaut un peu plus que `m·g·h`, le buste devient
**passivement stable** et le vérin ne fournit plus que la différence :

- pire cas (`m·g·h` = 78,5 N·m/rad), ressorts à `k_θ` ≈ 100 N·m/rad : à 15°, le vérin
  ne fournit plus que **~6 N·m au lieu de 20** ;
- réalisation : 4 ressorts de compression en croix, à 12 cm du pivot ⇒ ~3,5 N/mm chacun
  (`k_θ = 2·k·r²` par axe), environ 31 mm de débattement à 15° ;
- ⚠️ **à régler sur la masse RÉELLE** : des ressorts calculés pour 20 kg sur un buste de
  10 kg tireraient trop (18 N·m à 15°) — on aurait déplacé le problème. **Peser d'abord.**

Bénéfices : vérins à 20 % de leur force (moins de chauffe malgré le cycle de 20 %, moins
de bruit, durée de vie). Sans effet sur la sécurité à la coupure : le vérin autobloquant
fige déjà la pose. Optionnel si le buste pesé fait ≤ 12 kg.

## 6. Respiration et ondulation — un actionneur à part

**Ne pas la confier aux vérins** : un mouvement permanent viole le cycle de service de
20 %. Les réalisations trouvées *(extraits ; hackster, robotshop)* : un petit servo
avec une came excentrique qui soulève un panneau de poitrine, ou des demi-coques
écartées par une crémaillère. Pour Didier : **un servo sur le PCA9685 existant**
derrière un panneau de torse — zéro électronique nouvelle. L'« ondulation » ample reste
possible avec les vérins, ponctuellement (quelques degrés, pas en boucle).

## 7. Sécurité

- **Coupure** : vérin autobloquant ⇒ la pose est figée, pas de chute du buste.
- **Perte de liaison** : deadman du nœud `torso` (moteurs coupés, pose figée).
- **Pincement** : l'interstice torse/base s'ouvre et se ferme de ~5 cm au bord (20 cm de demi-largeur × sin 15°), à
  hauteur des mains de l'acteur ⇒ **soufflet ou jupe souple** obligatoire.
- **Roues** : interdire ou réduire l'inclinaison au-delà d'un seuil de vitesse (le
  freinage buste en avant cumule les deux effets). Règle à poser dans la spec, à
  valider au protocole caméra.

## 8. Budget connu (prix lus le 25/10)

| Poste | Prix |
|---|---|
| 2 vérins 24 V, 50 mm, potentiomètre | 2 × 100,00 € (TVA non précisée) |
| Driver + microcontrôleur | 0 € (stock — mais coûte la rechange MDDS30) |
| Cardan, 4 rotules, ressorts, butées, soufflet | **non relevé** |

## 9. Ce qui reste à lever, dans l'ordre (v2)

1. **Trancher actif/passif** pour la v2 (décision du 16/07 à rouvrir ou non, §0).
2. **Choisir l'étage élastique** de l'ancrage bas (silentbloc, ressort précontraint) :
   raideur assez forte pour ne pas faire tanguer le corps, assez souple pour
   absorber un seuil.
3. **Reporter l'ancrage bas z468** dans `caisson.py` (chape de vérin) et
   `robot_triangle.py`, puis vérifier l'enveloppe basse des bras (contrainte
   z≈672, qui dépend de la trajectoire des vérins).
4. **Driver 3 voies** et budget actionneurs (le concept compte déjà 11 actionneurs).
5. Spec fermée : nœud `torso`, mélange hauteur/tangage/roulis, bornes logicielles,
   deadman, règle « pas d'inclinaison pleine en roulant ».

## 10. Expressivité d'abord (révision du 25/10, soir)

### 10.1 Le cahier des charges chiffré

| Référence | Vitesse du buste | Source |
|---|---|---|
| Humain, flexion avant **confortable** | 60 à 104 °/s | PMC11253345 (lu ; 12 hommes de ~66 ans, donc borne basse) |
| Humain, flexion avant **maximale** | 137 à 200 °/s | idem |
| Révérence debout (descente) | ~50 °/s en moyenne (60° en 1,2 s) | Kawabata et al. (lu, vitesse calculée) |
| Quori (robot social, taille 1 axe) | < 1 rad/s (< 57 °/s), < 1 rad/s² | arXiv 2109.00662 (lu) — jugé posé, pas vif |
| Vérins électriques du §0 | **~25 °/s** | calcul §4.2 |
| Moteurs de jambe Disney BDX | 20-30 rad/s, 24-34 N·m en crête | arXiv 2501.05204 (lu) |

**Objectif retenu : ~120 °/s en pointe et ~20 rad/s² d'accélération** sur de petits
angles. Ça couvre l'humain détendu avec de la marge et permet un sursaut, un rebond, un
dépassement suivi d'un retour. À noter (Hirose 2020, PMC7500322, lu) : un mouvement
**légèrement moins lisse** que la trajectoire mathématiquement idéale paraît plus
naturel. Il ne faut donc pas tout filtrer.

Aucune donnée n'a été trouvée sur le sursaut, l'inclinaison d'écoute, le rire ou la
respiration : ce seront des réglages de scène.

### 10.2 Ce que font les robots expressifs

- **Keepon** (Kozima, page lue) : l'inclinaison passe par **2 cardans reliés par
  4 fils**, avec les moteurs en bas. C'est l'idée « câbles » de David, en miniature
  (tilt ±40°, side ±25°, Maxon 1,5 W).
- **Blossom** (Cornell/Google, Spectrum 2017, lu) : structure tendue par câbles, et
  « la souplesse donne un mouvement imparfait, vivant ».
- **Quori** (lu) : **compensation de gravité par contrepoids** (16 → 2,5 N·m), moteur
  de lève-vitre, patins de friction contre le jeu. C'est la preuve que compenser divise
  le moteur par six, mais avec un moteur lent : posé, pas vif.
- **Disney BDX** (lu) : moteurs quasi directs (faible réduction, réversibles) partout
  où le mouvement doit vivre ; « un design simple qui sert l'intention créative ».

### 10.3 Les moteurs rapides et réversibles (prix lus le 25/10)

| Moteur | Couple nominal / crête | Vitesse | Prix lu |
|---|---|---|---|
| Robstride 02 | 6 / 17 N·m | 410 tr/min à vide | A$328,12 TTC (Pakronics) |
| Unitree GO-M8010-6 | ? / 23,7 N·m | 30 rad/s à 24 V | 313,95 € (OpenElab) |
| Robstride 03 | 20 / 60 N·m | — | A$509,15 TTC (Pakronics, rupture) |
| Damiao J8009P | 20 / 40 N·m | 160 tr/min (24 V), 320 (48 V) | 450,40 € (OpenElab) |
| CubeMars AK80-9 | 9 / 18 N·m | 390 tr/min nominal | 479,90 $ (site officiel) — **55 dB à 65 cm**, seul bruit chiffré |

Ils sont **réversibles** : un choc fait reculer le moteur au lieu de marteler une vis.
C'est ce qui lève l'objection du 16/07 sans étage élastique ajouté, et leur raideur se
règle en logiciel. **Leur défaut** : sans courant, ils ne tiennent rien. Le cas de
coupure doit donc être traité mécaniquement (voir plus bas).

### 10.4 Deux architectures, et mon avis

**A — 2 moteurs sur les axes du cardan + ressorts de centrage (RETENUE le 25/10 par
David : « le mouvement est plus important », la respiration reste un bonus).**

Schéma : `docs/pictures/tronc-v2-moteurs.svg`, généré par
`docs/outils/schema_tronc_v2_moteurs.py`, qui fait aussi le calcul ci-dessous. Le
schéma `tronc-v2-verins.svg` du §0 est **périmé**.

- **Colonne FIXE** et cardan. M1 (roulis) est fixé à la colonne ; M2 (tangage) est
  fixé sous le corps. Chacun attaque son axe par une **courroie HTD 1:4**, silencieuse,
  la même technologie que les anneaux tournants.
- **4 ressorts de centrage** en croix (r130) entre un plateau fixe sur la colonne et le
  dessous du corps. La raideur visée vaut 1,2 × `m·g·h` = 82 N·m/rad, soit
  ~2,4 N/mm par ressort et ~34 mm de flèche à 15°. À 15°, le moteur ne tient plus que
  **3,8 N·m**.
- **Dynamique** (hypothèses : 20 kg, centre de gravité à 35 cm) :
  - inertie ≈ 3,2 kg·m² ;
  - 20 rad/s² demandent **67 N·m de pointe à l'axe**. Le chiffre de ~50 N·m écrit plus
    tôt était sous-estimé : il oubliait l'inertie propre du cylindre ;
  - avec la courroie 1:4, cela fait **17 N·m et 8,4 rad/s au moteur** pour 120 °/s.
    La courroie 1:3 a été écartée : il faudrait 22 N·m, collé aux 23,7 N·m de crête
    du GO-M8010-6.
- **Moteurs** : Unitree GO-M8010-6 (23,7 N·m en crête, marge ×1,4, 30 rad/s,
  313,95 €), ou Robstride 03 (60 N·m en crête, large ; vitesse non lue).
- **À la coupure, les ressorts ramènent le buste au centre** : la sécurité la plus
  simple possible, sans frein et sans logiciel. Des butées caoutchouc arrêtent à ±17°.
- **Ce que ça simplifie dans le concept** :
  - plus de vérins ni de colonne télescopique : 2 actionneurs au lieu de 3 ;
  - **l'enveloppe basse des bras (z≈672) disparaît**, puisqu'elle venait de la
    traversée des vérins ;
  - la respiration (bonus) passe par un panneau de poitrine et un petit servo (§6).

**B — Vérins à gaz qui poussent + 3 câbles qui tirent (l'idée de David).**
- Les vérins à gaz portent le poids et **tendent les câbles en permanence** (une
  précharge d'environ 100 N par câble évite tout mou).
- Trois treuils en bas, dans le caisson, avec des moteurs de la classe
  Robstride 02 / Unitree GO-M8010. Chiffres pour un tambour de Ø40 :
  - pencher de 15° demande 56 mm de câble ;
  - à 120 °/s, le câble défile à ~0,45 m/s, soit ~22 rad/s au tambour (le GO-M8010
    fait 30 rad/s) ;
  - en pointe, ~230 N par câble, soit ~4,6 N·m (17 à 23,7 N·m disponibles).
- **Ce que B a en plus** : la **hauteur pilotée**, donc la respiration et le
  « gonflement » du corps, et des moteurs bas et protégés dans le caisson.
- **Ce que B coûte** :
  - 3 moteurs au lieu de 2 ;
  - des câbles d'acier (pas de Dyneema, qui s'allonge) à surveiller et à changer ;
  - un **courant de maintien permanent** pour tenir la précharge (~2 N·m par
    moteur) ;
  - à la coupure, les câbles se détendent : le corps monte en butée et le cardan
    reste libre. Il faut donc des **freins qui se serrent à la coupure** sur les
    treuils, ou des ressorts de centrage comme en A ;
  - le frottement des joints des vérins à gaz peut gâcher les tout petits gestes.

**Mon avis (confirmé par le choix de David)** : partir sur **A**. Même vitesse et même souplesse que B, avec moins de
pièces, et une sécurité à la coupure que les ressorts assurent seuls. B se justifie
si la respiration par la hauteur devient un vrai désir de mise en scène : c'est le seul
gain que A ne donne pas (A peut toujours confier la respiration à un petit servo, §6).

### 10.5 Ce qui reste à lever

1. **Bruit** : une seule mesure (55 dB à 65 cm, AK80-9). C'est le critère de théâtre le
   moins documenté. Mesurer un moteur au banc avant de choisir.
2. **Ressorts de centrage** : forme (torsion sur les axes du cardan, ou compression en
   croix) et réglage sur la masse **réelle** de la v2.
3. **Les prix bougent vite** (écarts de 189 à 328 « dollars » pour le même Robstride
   selon le revendeur) : tout relire au moment de l'achat, dans ~2 ans.
4. **Lire le préprint arXiv 2608.30832** (un seul vérin à gaz partagé pour tangage et
   roulis, sur des chevilles d'humanoïde), téléchargé mais illisible par l'outil.

## 11. Simple et solide d'abord (recherche complète du 25/12)

> Demande de David le 25/12 : refaire la recherche en entier, sous le critère « des
> déplacements expressifs du torse, en restant simple et solide mécaniquement ».
> Quatre collectes web parallèles, rapports bruts dans `veille/brut/2026-12-25-tronc-*.md`
> (robots existants, mécanismes, actionneurs, expressivité). **Proposition, rien d'acté.**
> Les prix marqués *(extrait)* n'ont pas été lus sur la page du vendeur.

### 11.1 En bref

1. **Le cardan central reste la bonne pièce porteuse.** Toutes les sources qui font pencher
   une charge lourde l'utilisent ; aucun mécanisme plus exotique n'a d'exemple à 10 kg.
2. **Changer la commande : deux moteurs fixés à la colonne, qui poussent le dessous du
   corps par une manivelle et une biellette à rotules** (solution C), à la place des
   courroies et du moteur embarqué de la solution A. Moins de pièces, aucun câble qui
   bouge, rien à tendre, et les pièces d'usure se changent en cinq minutes.
3. **La limite n'est pas le moteur, c'est le basculement de la base.** Un corps de 20 kg
   accéléré à 20 rad/s² (objectif du §10) soulèverait une roue : la base bascule dès
   9 rad/s². L'accélération utile est de 4,5 à 12 rad/s² selon la masse du corps. Un geste
   de 10° prend alors 0,24 à 0,39 s, ce qui reste vif.
4. **Conséquence : un moteur plus petit suffit**, et les ressorts de centrage deviennent
   un confort (retour au centre à la coupure) au lieu d'une condition de fonctionnement.
5. **Commencer par un seul axe, le tangage.** C'est celui dont le sens est le mieux
   établi ; le roulis s'ajoute plus tard en remplaçant une biellette fixe par le second
   moteur, sans rien redessiner.
6. **La respiration ne demande plus d'actionneur à part** : un moteur réversible n'a pas
   de cycle de service, un tangage lent de ±1° la joue.
7. **La masse du corps décide de tout** et elle n'est ni pesée ni totalisée dans le
   modèle. Viser 10 à 12 kg au-dessus du cardan vaut plus que n'importe quel moteur.

### 11.2 Ce que la recherche a trouvé

**Robots existants.** Aucun robot de spectacle documenté ne penche 10 à 20 kg à 120 °/s.

| Référence | Ce qu'elle apporte | Source |
|---|---|---|
| Torse de recherche du DLR, 29 à 36 kg | Cardan sur roulements coniques, 3 câbles, **un seul ressort** qui compense la gravité sur les deux axes, **limiteurs de couple** contre les chocs (6 kg lâchés de 0,3 m sur l'épaule). Jugé par ses auteurs plus simple et moins sujet aux pannes que les torses à muscles. Fatigue non testée | [DLR](https://elib.dlr.de/139155/1/main_torso_impact_gravcomp.pdf) (lu) |
| Sièges de simulateur à 2 axes (amateurs) | Cardan central + 2 moteurs + manivelles + biellettes, pour porter une personne. Pannes rapportées : cardan trop petit (« quite wobbly »), biellettes qui coincent en bout de course, rotules bon marché qui prennent du jeu. Conseil : cardan plutôt que rotule centrale, qui laisse le siège tourner | [FAQ xsimulator](https://www.xsimulator.net/community/help/faq-design-considerations-resources/), [fil d'un constructeur](https://www.xsimulator.net/community/threads/2dof-motion-sim-on-universal-joint-with-two-wiper-motor-from-mb-actros.15914/) (lus) |
| Chevilles d'humanoïdes | Même montage (cardan + 2 jambes manivelle-biellette), moteurs réversibles à réducteur planétaire 9:1 à 19:1. Mode d'échec décrit : géométrique seulement (le mécanisme ne ferme plus) | [arXiv 2509.16469](https://arxiv.org/html/2509.16469v1) (lu) |
| Robot à roues et jambes de 30,7 kg | **Le jeu vient du réducteur du moteur, pas des biellettes** : 5 minutes d'arc neuf, 50 après usage prolongé ; une dégradation attribuée à des vis desserrées | [arXiv 2604.21541](https://arxiv.org/html/2604.21541) (lu) |
| ToddlerBot (taille à différentiel imprimé) | Un seul moteur ne porte pas le haut du corps ; pièces imprimées cassées au bout de 7 chutes, réparées en 35 min | [arXiv 2502.00893](https://arxiv.org/html/2502.00893v4) (lu) |
| Reachy Mini (tête sur 6 biellettes) | Rotules qui grincent et font de la poussière noire : usure dite normale, nettoyage et graisse | [dépannage officiel](https://huggingface.co/docs/reachy_mini/troubleshooting) (lu) |
| Olaf (Disney, 2025) | Pas de taille articulée ; surchauffe du cou (grosse tête, petits moteurs) ; pièces fragiles tenues par aimants pour se détacher au choc | [arXiv 2512.16705](https://arxiv.org/html/2512.16705v1) (lu) |

**Mécanismes écartés**, faute de preuve sous cette charge ou pour leur complexité :

| Famille | Pourquoi non |
|---|---|
| Différentiel (pignons coniques, courroies, câbles) | Un moteur en défaut fait perdre **les deux** axes ; un engrenage de plus, donc du jeu ; pièces à ajuster |
| Plateforme à 3 jambes, articulation sphérique parallèle | Seuls exemples trouvés : 0,9 kg et une caméra miniature |
| Deux disques inclinés (principe de Jibo) | Aucune charge chiffrée, aucun retour de panne ; moteurs embarqués dans les disques |
| Pivot en élastomère ou colonne souple | Aucun exemple en robot ; fluage de 1,3 à 2,4 % par décade *(extrait)* |
| 3 câbles + ressort (DLR) | Trois moteurs, des câbles à surveiller : c'est la solution B du §10, en plus lourd |
| Cames + ressort à gaz partagé (arXiv 2608.30832, point 4 du §10.5, **lu**) | Simulation seule, aucun prototype ; contraintes proches de la limite de l'aluminium |
| Corps posé sur ressort, sans moteur | Aucune mesure trouvée ; 10 à 20 kg qui oscillent librement sur une base dont le basculement est le risque n° 1 |
| Un seul axe + rotation de la base | Aucune étude trouvée ; la base met du temps à s'orienter (braquage à 40-60 °/s) |

**Ce que le public lit dans un buste qui penche.**

| Résultat | Source |
|---|---|
| Buste à **un seul axe** (tangage), 145 personnes, robot simulé : en arrière = surprise, en avant = tristesse ; l'intérêt ne ressort pas du buste seul. Vitesse maximale 57 °/s | [Kaushik et Simmons, 2021](https://par.nsf.gov/servlets/purl/10310641) (lu) |
| Sur un cou, 17 personnes : roulis seul = curiosité (53,5 %), tangage seul = accord (71,4 %) ; **trois axes à la fois = « rien » pour 37,3 %**. Intensité perçue 2,16 à 5° contre 2,57 à 10° | [Sirithunge et al., 2026](https://arxiv.org/pdf/2607.07390) (lu ; prépublication, incohérences internes relevées) |
| L'anticipation avant un geste rend le robot plus attirant (4,83 contre 4,27 sur 7, 273 personnes) ; faute d'articulation du buste, l'engagement y est joué par un **petit pas en avant ou en arrière** | [Takayama et al., 2011](https://www.wendyju.com/publications/151r-takayama.pdf) (lu) |
| Un gonflement lent (période 6 s) fait passer la sensation de vie de 2,12 à 2,61 sur 5 ; ajouté à une rotation : 3,17 | [Mogi et al., 2025](https://arxiv.org/html/2509.09613v2) (lu) |
| Mouvement de repos lent (périodes de 12 à 16 s) : jugé plus intelligent ; rapide (4 s) : le public bouge moins | [Casso et al., 2022](https://arxiv.org/pdf/2209.00983) (lu) |
| Marionnettistes : « une marionnette respire toujours » ; le regard dit l'intérêt ; la tête recule puis part en avant avec la parole | [Lewis et al., 2026](https://arxiv.org/html/2607.03289) (lu en partie) |

Trois conséquences pour Didier : **un axe à la fois** se lit mieux que deux mélangés ;
**5 à 10° suffisent** ; le souffle et le regard (l'anneau du visage) comptent autant que
le penché.

### 11.3 La limite vient du basculement, pas du moteur

Calcul : `outils/schema_tronc_v2_biellettes.py`. Accélérer le corps demande à la base un
moment, compté autour de l'arête d'appui du triangle, de `(I + m·h·(z + h))·α` (`z` =
hauteur du cardan, 0,70 m). Le poids du robot (50 kg, arête à 185 mm) ne rappelle que
73 à 83 N·m une fois le corps penché.

| Corps au-dessus du cardan | La base bascule à | Accélération retenue (roue opposée déchargée de moitié) | Geste de 10° | Couple de pointe à l'axe |
|---|---|---|---|---|
| 10 kg, centre de gravité à 30 cm | 24,8 rad/s² | 12,4 rad/s² | 0,24 s (pointe 84 °/s) | 23,3 N·m |
| 15 kg, à 35 cm | 12,8 rad/s² | 6,4 rad/s² | 0,33 s (61 °/s) | 28,6 N·m |
| 20 kg, à 35 cm | 9,1 rad/s² | 4,5 rad/s² | 0,39 s (51 °/s) | 32,1 N·m |

- L'objectif du §10.1 (20 rad/s², donc 67 N·m de pointe) est **hors d'atteinte pour la
  base** au-delà de 10 kg : il ne faut plus dimensionner dessus. La vitesse de 120 °/s
  n'est atteinte que sur de grands gestes ; à 10°, la pointe est de 51 à 84 °/s, dans la
  plage d'un buste humain détendu (60 à 104 °/s, §10.1).
- Le pire cas est un geste perpendiculaire à un côté du triangle ; vers une pointe la
  marge double. Le logiciel bornera l'accélération, et davantage en roulant.
- **Un corps de 10 kg bouge presque trois fois plus vite qu'un corps de 20 kg**, avec le
  même moteur. L'allègement du haut (enceintes, viroles, habillage) est le premier levier.
- Hypothèses à refaire au bilan de masse : 50 kg au total, corps en cylindre plein,
  basculement sur sol plat à l'arrêt.

### 11.4 Proposition : cardan + deux biellettes (solution C)

Schéma : `pictures/tronc-v2-biellettes.svg` (de principe, cotes à recaler sur la CAO).

- **Colonne fixe et cardan**, comme en A. Le cardan porte tout le poids : deux axes acier
  croisés sur quatre paliers du commerce, dimensionné large (c'est la panne n° 1 des
  simulateurs).
- **Deux moteurs réversibles vissés sur la colonne**, à 90° l'un de l'autre : un devant
  (tangage), un sur le côté (roulis). Chacun porte une **manivelle de 60 mm** et pousse le
  dessous du corps, à 150 mm de l'axe, par une **biellette de 130 mm à deux rotules**.
- **Réduction de 2,5 au neutre à 3,5 en bout de course** : elle augmente là où la gravité
  tire le plus. Une manivelle de 50 mm a été essayée : le mécanisme ne ferme plus à la
  butée de 17°.
- **Butées caoutchouc à ±17°** sous le corps ; à 17° la manivelle est à 49°, loin de
  l'alignement.
- **Ressorts de centrage : recommandés, plus obligatoires.** Ils ramènent le buste au
  centre à la coupure et soulagent le moteur. S'ils sont mal réglés, ou si l'un casse,
  le moteur tient quand même la pose.

**Ce que C change par rapport à A (§10.4) :**

| | A : courroies sur les axes | C : biellettes |
|---|---|---|
| Moteurs | un sur la colonne, **un embarqué sous le corps** | **les deux fixes** sur la colonne |
| Câbles des moteurs | un faisceau qui fléchit à chaque geste | aucun câble en mouvement |
| Transmission | 2 courroies, 4 poulies, tendeurs, entraxes précis | 2 manivelles, 2 biellettes, 4 rotules |
| Réglage | tension des courroies | longueur de biellette (filetage), une fois |
| Usure | courroie (dents), invisible sans démonter | rotules : visibles, changées en cinq minutes |
| Choc sur le corps | repris par les dents de courroie puis le moteur | repris par la biellette puis le moteur, qui recule |
| Couple de pointe au moteur (20 kg, 4,5 rad/s²) | 8 N·m après 1:4 | 13 N·m après 2,5 |
| Point faible | précision de montage | rotules bon marché (jeu), géométrie à borner par butées |

**Moteur.** Avec la réduction minimale de 2,5 :

| Moteur (48 V) | À l'axe : nominal / crête | Tient 15° sans ressort à 20 kg (17,8 N·m) | Prix |
|---|---|---|---|
| RobStride 02 (7 / 17 N·m, 380 g) | 17,5 / 42,5 N·m | non, de peu ; oui jusqu'à 15 kg | non lu |
| **RobStride 06 (11 / 36 N·m, 621 g)** | **27,5 / 90 N·m** | **oui** | 189,95 à 230,95 € *(extrait)* |
| RobStride 03 (21 / 60 N·m, 900 g) | 52,5 / 150 N·m | oui, très large | 245,95 € *(extrait)* |

Couples lus le 25/12 sur le [tableau du revendeur OpenELAB](https://openelab.io/blogs/learn/robstride-joint-torque-thermal-sizing-can-setup),
pas sur une fiche constructeur. Le GO-M8010-6 du §10 est **épuisé** chez deux revendeurs
*(extrait)*. La classe du RobStride 06 suffit dans les trois cas de masse ; le choix se
fera au bilan de masse, et tous les prix sont à relire à l'achat.

**Construire en deux temps.** D'abord le tangage seul : un moteur, et à la place du second
une **biellette fixe** qui verrouille le roulis. C'est déjà le buste à un axe de l'étude
Quori, plus la respiration. Le roulis s'ajoute en remplaçant la biellette fixe par le
second moteur.

**Respiration.** Le §6 la confiait à un servo à part parce qu'un vérin ne supporte pas le
mouvement permanent. Un moteur réversible n'a pas cette limite : ±1° de tangage sur une
période de 6 à 12 s, autour du neutre, où le couple à tenir est presque nul.

### 11.5 Sécurité et tenue

- **Coupure** : avec ressorts, retour au centre ; sans, le buste descend en butée. L'énergie
  en jeu est faible (2,3 J pour 20 kg qui tombent de 15°), mais le centre de gravité du
  robot se décale de 3,6 cm : c'est une raison de garder les ressorts.
- **Choc** : le moteur recule, et sa limite de couple logicielle joue le rôle des
  limiteurs mécaniques du DLR. Pièces fragiles du haut tenues pour se détacher (idée
  d'Olaf).
- **Perte de liaison** : nœud `torso` à deadman, comme au §7 ; couple coupé, retour au
  centre par les ressorts.
- **Pincement** : inchangé (§7), soufflet ou jupe souple entre corps et base.
- **En roulant** : amplitude et accélération réduites, règle à poser dans la spec.

### 11.6 Ce que la recherche n'a pas trouvé

- **Bruit** : aucune mesure indépendante pour RobStride, Damiao ou Unitree. Seuls
  chiffres, déclarés par le fabricant : CubeMars AK70-10 à 58 dB et AK80-9 à 60 dB, à
  65 cm (le §10.3 notait 55 dB pour ce dernier). **À mesurer au banc avant tout achat en
  nombre** : c'est le critère de théâtre.
- **Fiabilité des moteurs intégrés** : aucun retour d'utilisateur trouvé, ce qui ne
  prouve rien.
- **Pilote ROS 2** : `robstride_ros2` existe (communautaire, testé sous Humble) ; Jazzy
  non confirmé. Interface CAN du Pi 5 à 1 Mbit/s non vérifiée.
- **Tenue des rotules** dans le temps, charge et jeu : non cherchés (fiches à lire).
- **Effet réel sur un public** d'un buste lourd : toutes les mesures portent sur des
  vidéos ou de petits robots.

### 11.7 Ordre proposé

1. **Bilan de masse du corps** au-dessus du cardan dans la CAO du concept (masse et
   hauteur du centre de gravité) : il fixe l'accélération permise et le moteur.
2. **Un moteur au banc** (classe RobStride 06) avec une manivelle, une biellette et une
   masse sur un bras : mesurer le bruit, la chauffe à 15° tenus, la tenue au choc.
3. Reporter la solution C dans `colonne_suspension.py` (colonne fixe, supports moteurs,
   butées), à la place des vérins à gaz.
4. Spec fermée du nœud `torso` : bornes d'angle et d'accélération, deadman, règle en
   roulant, respiration.

**Décisions à prendre par David** : C à la place de A (§10.4, retenue le 25/10) ; un axe
d'abord ; abandon de l'objectif de 20 rad/s².

## 12. Solution D, dessinée : deux boucles de câble (25/12, soir)

> Idée de David : « deux moteurs qui tirent devant/derrière et à droite/à gauche »,
> « mécanisme apparent pour le moment ». Dessinée dans le concept triangle (dépôt
> d'atelier, `concepts/triangle-3roues/tronc.py`). C'est une **implantation**, pas un plan
> de fabrication.

![Mécanisme, corps retiré](pictures/tronc-v2-boucles.png)
![Robot penché de 12° en avant et 8° de côté](pictures/tronc-v2-penche.png)

- **Une boucle par axe.** Le câble part d'une attache du corps, descend dans l'âme creuse du
  caisson par une poulie de renvoi, fait un tour sur le tambour du moteur où il est ancré,
  et remonte à l'attache opposée. Deux moteurs suffisent alors que des câbles séparés en
  demandent trois.
- **Moteurs et batterie dans le caisson** (demande de David) : il descend de 110 mm entre les
  roues, batterie au centre, un moteur de chaque côté, fond démontable (garde au sol 270 mm).
  Chaque poulie de renvoi est tournée vers son tambour.
- **Attaches à la hauteur du cardan** (z = 655 mm), à 160 mm de l'axe : la longueur de la
  boucle varie de 0,3 mm au plus sur toute la plage, un petit tendeur suffit.
- **Le tangage est l'axe fixe du cardan** : le roulis ne tire pas sur la boucle du tangage.
- **Tambour de 45 mm de rayon, réduction constante de 3,56.** Pour les trois cas du §11.3,
  la pointe demandée au moteur est de 6,5 à 9 N·m, pour 11 N·m nominaux (RobStride 06), et la
  force dans le câble de 146 à 201 N. À la crête du moteur (36 N·m), elle monterait à
  800 N : le couple sera borné par logiciel, et le câble choisi pour ce cas.
- **Quatre ressorts**, du caisson au corps (250 mm, tassés de 16 % au plus), ramènent au centre à la coupure ; une couronne de caoutchouc arrête
  le corps à 17° dans toutes les directions.

| | C : biellettes (§11) | D : boucles de câble |
|---|---|---|
| Alignement | rotules, jeu possible | tolérant |
| Entretien | rotules | tension et usure du câble |
| Rupture d'une liaison | axe libre, ressorts et butée | axe libre, ressorts et butée |
| Place | au-dessus du caisson, autour de la colonne | dans le caisson, deux renvois par axe |

**Pourquoi un brushless et pas un pas-à-pas** : il cède quand on pousse le corps, garde sa
position et tient mieux sa force en vitesse. Un pas-à-pas à codeur suffit pour l'essai au
banc d'un axe.

**Ouvert par ce dessin :**

1. **Suspension verticale supprimée** : colonne fixe, il ne reste que les pneus.
2. **Rack électronique à redessiner** autour de la colonne, entre câbles et ressorts.
3. **Moteurs enfermés** : accès par la trappe du fond, chauffe à mesurer. L'angle mort des
   lidars est levé en les plaçant à gauche et à droite sur un pied de 60 mm (calcul 2D, au loin).
4. **Protection des doigts** près du public : le mécanisme apparent n'est admis qu'en atelier.
5. **Masse du corps** toujours inconnue : elle fixe ressorts et accélération.
6. Câble (matière, diamètre, ancrage) et bruit : au banc.
