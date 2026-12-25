# Rapport de collecte : inclinaison à 2 axes (lecture le 25/12/2026)

Aucun fichier de rapport n'a été écrit. Toutes les URL ci-dessous ont été consultées le 25/12/2026.

**Marquage.** **[LU]** : page ouverte, avec extraction par un petit modèle intermédiaire. Seul le PDF du DLR a été lu directement. **(extrait)** : résumé rendu par le moteur de recherche, page non ouverte. Un chiffre destiné à une décision est à revérifier sur la page.

## 1. Couverture

J'ai atteint le plafond de 12 pages, en plus des recherches. Trois de ces chargements ont d'abord échoué :
- `arxiv.org/pdf/2604.21541` : trop gros, lu ensuite en version HTML.
- `pmc.ncbi.nlm.nih.gov/articles/PMC5438867` : page anti-robot, non lu.
- PDF du DLR : illisible par le lecteur web, mais lu depuis la copie téléchargée.

**Non couvert ou non trouvé :**
- Documentation géométrique propre à Berkeley Humanoid, Fourier, Agility ou Unitree.
- Fiches de rotules M8 (charge, jeu) : non cherchées.
- SFX-100 et SimTools : aucune donnée obtenue.
- Open Dynamic Robot (épaule) et poignet WAM : non trouvés.
- Orbita, Canfield, Omni-Wrist : non trouvés.
- Tripteron et 3-RSS sous plus de 10 kg : rien.
- Lames croisées, accouplement à mâchoires, ressort central, flexure en pivot porteur de robot : rien.
- Retours de casse ou de bruit de ressorts : rien.

## 2. Données par famille

### 2.1 « Cheville d'humanoïde » (2 moteurs, biellettes, cardan)

**Comparaison RSU / SPU** [LU] https://arxiv.org/html/2509.16469v1 (préprint)
- Les deux ont un cardan central et deux jambes latérales identiques de quatre corps chacune.
- RSU : manivelle et bielle, avec moteurs rotatifs à réducteur planétaire 9:1 à 19:1, choisi pour la réversibilité.
- SPU : vérins à vis (Wittenstein AL32, pas de 2 mm, course 160 mm).
- Plage requise : roulis ±35°, tangage −70° à +30°.
- Modes d'échec décrits : géométrique seulement (manivelle et bielle qui ne ferment plus), et singularités.
- Jeu, couples, répartition et débattement des rotules : absents de la page.
- (extrait) La RSU optimisée réduit la fonction de coût jusqu'à 41 % contre la série et 14 % contre une RSU conventionnelle.

**Synthèse par robot** [LU] https://humanoid.guide/parallel-ankle-mechanisms-humanoid-robots/ (site tiers)
- Optimus : vérins à vis à rouleaux.
- G1 : deux actionneurs près du haut de la jambe.
- H2 : câbles.
- Digit : moteurs proximaux et biellettes.
- Qualitativement, rotules et manivelles ajoutent « compliance, tolerance stack-up and wear points ».
- Aucun chiffre de jeu ni de répartition.

**Jeu mesuré sur un robot à roues et jambes, 30,7 kg** [LU] https://arxiv.org/html/2604.21541
- Roulis : environ 5 arcmin neuf, environ 50 arcmin après usage prolongé. La source indiquée est le **réducteur planétaire** de l'actionneur, pas les biellettes.
- Tangage : environ 4,56 arcmin, qui est une estimation de conception.
- Une dégradation est attribuée à des vis desserrées.
- Usure jusqu'à environ 0,5 mm sur un verrou de transformation, après plus de 80 cycles.

### 2.2 Simulateurs de mouvement DIY 2DOF

**FAQ xsimulator** [LU] https://www.xsimulator.net/community/help/faq-design-considerations-resources/
- Cardan conseillé plutôt qu'un joint homocinétique ou à rotules, qui « may allow unwanted lateral twist ».
- Cardan au plus près de l'embase du siège, avec recherche du point d'équilibre.
- Si joint à rotules : ajouter une croix anti-torsion.
- Exemples de levier : entraxe 60 mm pour 0,90 m/s et 333 N, 25 mm pour 0,38 m/s et 800 N.
- Levier de 70 mm à 600 mm du pivot : environ 6,5° de débattement total.
- Ressorts, pannes et charges admissibles : non traités.

**Fil d'un constructeur** [LU] https://www.xsimulator.net/community/threads/2dof-motion-sim-on-universal-joint-with-two-wiper-motor-from-mb-actros.15914/
- Moteurs 24 V d'environ 240 W, tiges filetées M8, cardan central.
- Cardan d'origine trop petit : « quite wobbly ».
- Rotules et biellettes qui coincent en bout de course, surtout en tangage.
- Tige M8 signalée comme risque en flexion, sans casse rapportée.
- Un autre membre indique qu'un joint à deux flasques et une tige M10 d'environ 15 cm tiennent sans flexion.
- Charge et angle : non donnés.

**Rotules bon marché** (extrait) https://xsimulator.net/community/goto/post?id=216427 et les autres messages du même lot (attribution message par message non vérifiée) : « The cheaper rod ends IMO slop out alot faster ».

### 2.3 Différentiels

**Synthèse** [LU] https://humanoid.guide/differential-joints-humanoid-robots/ (site tiers, chiffres à remonter aux articles d'origine)
- Couple de tangage = τA + τB. Couple de roulis = (τA − τB) × rapport des pignons (idéal, sans frottement).
- Les deux moteurs partagent une charge statique. L'article en tire des pertes Joule totales divisées par deux.
- Bras Blue (courroies GT3, poulies 16 et 114 dents) : hystérésis statique au pire 2,6 N·m, raideur 1,2 kN·m/rad.
- Un engrenage différentiel « adds another mesh », donc du jeu et de la compliance.
- Pannes :
  - un moteur ou un pilote en défaut neutralise les **deux** axes ;
  - les butées d'un moteur déforment l'espace de travail, qui n'est plus un rectangle.
- Taille iCub (câbles) : 45,8 N·m en tangage, 30,1 N·m en roulis, 27,2 N·m en lacet.
- Taille ToddlerBot (coniques) : deux servos de 1,0 N·m.

**Autres (extraits)**
- Brevet Stanford, différentiel à 3 câbles, sans jeu revendiqué : https://patents.justia.com/patent/11951619
- Poignet différentiel imprimé open source (nomenclature et STL, ni charge ni jeu donnés) : https://awesome.ecosyste.ms/projects/github.com%2Fpcrnjak%2Fdifferential-robot-wrist

### 2.4 Trois jambes (3-RRS, 3-RPS)

(extrait) https://doaj.org/article/489e7b9c84884d57a3dba6c3887b8982
- Plateau 3-RRS à 3 moteurs CC pour équilibrer une bille.
- Plateau de 0,6 kg et bille de 0,3 kg.
- Aucun exemple sous 10 kg ou plus.

### 2.5 Articulations sphériques parallèles

(extrait) https://robot.gmc.ulaval.ca/en/research/research-thrusts/parallel-mechanisms/the-agile-eye
- Agile Eye : 3-RRR sphérique à 3 degrés de liberté.
- Cône de 140°, torsion ±30°, plus de 1000°/s.
- Porte une caméra miniature. Aucune charge en kg publiée dans ce résultat.

### 2.6 Disques inclinés et coins rotatifs

Tout ce qui suit est en (extrait), et je n'ai trouvé **aucune charge chiffrée ni panne**.
- Deux coins empilés, moteurs logés **dans** les coins (donc embarqués). L'inclinaison va jusqu'à deux fois l'angle du coin, et une rotation d'ensemble donne la direction. Brevet : https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/5518245
- Plateforme à deux coins sur billes, entraînée par engrenages : https://patents.google.com/patent/US6182582
- Miroir à deux coins à moteurs indépendants, angle jusqu'à la somme des deux angles : https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11520139
- Jibo : trois sections à joints inclinés, 3 moteurs CC à courroies : https://spectrum.ieee.org/jibo-is-as-good-as-social-robots-get-but-is-that-good-enough/particle-1
  - Le résumé ajoute un encodeur et un capteur de référence par étage (billet d'un particulier, URL non isolée) et un câblage passé au centre (https://robohub.org/designing-jibo-subtracting-the-obvious-and-add-the-meaningful/).

### 2.7 Pivot élastomère

Tout est en (extrait). Aucun exemple de robot n'a été trouvé.
- Plot caoutchouc naturel, fluage (ISO 8013) de 2,4 % par décade : https://farrat.com/wp-content/uploads/2024/07/AVM-DS-NR62-Isomat-75x75-24a.pdf
- Variante à 1,3 % par décade : https://farrat.com/wp-content/uploads/2024/07/AVM-DS-NR44-Isomat-75x75-24a.pdf
- Formule de fluage physique et chimique : https://www-eng.lbl.gov/~shuman/NEXT/CURRENT_DESIGN/EP/rubber_durability.pdf
- Des brevets d'articulations élastomères indiquent que tenir de fortes charges impose une gomme mince, qui limite la rotation à quelques degrés. Ils demandent aussi des butées tenant compte du fluage. L'URL précise de chaque affirmation n'est pas isolée dans le résultat.

### 2.8 Compensation de gravité

**Torse DLR, tangage et roulis, un seul ressort** [LU, 8 pages] https://elib.dlr.de/139155/1/main_torso_impact_gravcomp.pdf
- **Principe :** un câble acier de 3 mm traverse les deux articulations (cardan sur roulements coniques) et comprime un ressort hélicoïdal. La longueur du chemin du câble varie avec l'inclinaison.
- **Actionnement :** 3 moteurs placés en bas, à câbles, avec Harmonic Drive 100:1.
- **Ressort :** 61,18 N/mm, précontrainte 27,64 mm, compression totale 55 mm, effort maximal 3360 N.
- **Câble et poulies :** câble donné pour 5350 N, poulies de 48 mm.
- **Couples aux extrêmes :** 228,8 N·m ventral, 163,5 N·m latéral.
- **Effet sur les moteurs :** en flexion ventrale maximale, 73 N·m par moteur avec compensation contre 112,3 N·m sans.
- **Essais :** 29 kg (équivalent bras, épaules, cou, tête). Essais dynamiques à 36 kg.
- **Écart au modèle :** moyen 2 N·m (ventral) et 5 N·m (latéral). Extrêmes de +12/−21 et +41/−31 N·m aux bords de l'espace de travail, attribués notamment au frottement et à la cinématique des poulies.
- **Chocs :** limiteurs de couple à billes R+W SLN, réglés à 135 N·m, à réenclenchement automatique tous les 30°. Essai avec 6 kg lâchés de 0,3 m, limiteur réglé à 65 N·m : déclenchement à 69,8 N·m.
- **Fatigue :** essais annoncés comme travaux futurs.
- L'article cite une compensation de taille à deux ressorts mobiles (Yun et al., IROS 2019), complète mais encombrante.

**Préprint arXiv 2608.30832 : il existe et il est lisible** [LU] https://arxiv.org/abs/2608.30832 et https://arxiv.org/html/2608.30832v1 (v1 du 31/08/2026)
- **Principe :** deux unités à came et galet (tangage, roulis) se partagent un seul ressort à gaz. Sa compression est la somme des deux déplacements, donc les deux couples sont couplés.
- **Ressorts étudiés :** 700 à 868 N sur 7 mm, et 1000 à 1405 N sur 10 mm.
- **Couples visés :** 127 N·m en tangage, 70 N·m en roulis, robot d'environ 65 kg.
- **Réduction simulée (moyenne, tangage / roulis) :**

| Cas | Ressort 700-868 N | Ressort 1000-1405 N |
|---|---|---|
| Découplé | 79 / 59 % | 98 / 95 % |
| Couplé | 68 / 52 % | 79 / 76 % |
| Charge de 4 kg | 56 / 46 % | 96 / 82 % |

- **Matériel :** cames en aluminium 7075-T6, galets HK0609FM, 2 moteurs à vis à billes. La contrainte calculée approche 500 MPa, près de la limite élastique.
- **Limites :** **aucun prototype physique** (CAO, simulation et éléments finis seulement). Jeu et usure non étudiés.

**Autres (extraits)**
- Delft, pendule inversé équilibré par trois barres de torsion, prototype, 99 % de travail en moins : https://repository.tudelft.nl/file/File_f0d5ea78-ad41-4ec2-a44d-f7cd86c73d7f?preview=1
- Brevet de taille compensée en tangage et roulis, même avec centre de gravité variable : https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/12083672
- Un ressort linéaire simple ne compense pas exactement le couple sur toute la course. L'URL de l'étude n'est pas isolée dans le résultat.

## 3. Tableau comparatif

| Mécanisme | Moteurs fixes ? | Pièces mobiles | Partage de charge | Jeu | Exemples à 10 kg ou plus | Pannes rapportées | URL |
|---|---|---|---|---|---|---|---|
| 2-RSU / 2-RSS + cardan | Proximaux | Cardan et 2 jambes de 4 corps [LU] ; total non donné | Deux moteurs sur les deux axes ; répartition chiffrée non trouvée | Non trouvé pour les biellettes | Chevilles G1 ; sièges 2DOF (charge non donnée) | Cardan sous-dimensionné, coincement en butée, rotules qui prennent du jeu (extrait) | [arXiv](https://arxiv.org/html/2509.16469v1), [fil](https://www.xsimulator.net/community/threads/2dof-motion-sim-on-universal-joint-with-two-wiper-motor-from-mb-actros.15914/) |
| 2-SPU + U (vérins) | Proximaux | Idem | Idem | Non trouvé | Optimus | Non trouvé | [guide](https://humanoid.guide/parallel-ankle-mechanisms-humanoid-robots/) |
| Différentiel (coniques, courroies, câbles) | Variable ; reculés sur Blue et iCub | 2 entrées, 1 sortie, porteur ; total non donné | Somme en tangage, différence en roulis | Blue : hystérésis 2,6 N·m | Taille iCub (couples ; masse portée non donnée) | Un moteur en défaut neutralise 2 axes | [guide](https://humanoid.guide/differential-joints-humanoid-robots/) |
| 3-RRS / 3-RPS | Non établi | Non trouvé | Non trouvé | Non trouvé | Aucun (0,9 kg) | Non trouvé | [DOAJ](https://doaj.org/article/489e7b9c84884d57a3dba6c3887b8982) (extrait) |
| Sphérique parallèle (Agile Eye) | Non établi | Non trouvé | Non trouvé | Non trouvé | Aucun (caméra) | Non trouvé | [Laval](https://robot.gmc.ulaval.ca/en/research/research-thrusts/parallel-mechanisms/the-agile-eye) (extrait) |
| Coins ou disques inclinés | Embarqués dans le brevet 5518245 | Non trouvé | Non trouvé | Non trouvé | Aucun chiffré | Non trouvé | [brevet](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/5518245), [Jibo](https://spectrum.ieee.org/jibo-is-as-good-as-social-robots-get-but-is-that-good-enough/particle-1) (extraits) |
| Pivot élastomère | Sans objet | Non trouvé | Sans objet | Non trouvé | Aucun en robot | Fluage de 1,3 à 2,4 % par décade | [Farrat](https://farrat.com/wp-content/uploads/2024/07/AVM-DS-NR62-Isomat-75x75-24a.pdf) (extrait) |
| 3 câbles + 1 ressort (torse DLR) | Oui, en bas | 3 câbles, poulies, ressort, 3 limiteurs, cardan | 3 moteurs et ressort | Non donné | 29 à 36 kg | Fatigue non testée ; écart au modèle aux extrêmes | [DLR](https://elib.dlr.de/139155/1/main_torso_impact_gravcomp.pdf) |
| Cames + 1 ressort à gaz partagé | 2 moteurs à vis | 2 cames, galets, 1 ressort | Ressort couplé aux 2 axes | Non étudié | Simulation seule | Aucune (pas de prototype) | [arXiv](https://arxiv.org/html/2608.30832v1) |

## 4. Contradictions et incertitudes

- **Jeu de 5 à 50 arcmin :** un résumé de recherche le présentait comme le jeu d'une cheville à mécanisme parallèle. La page l'attribue au **réducteur planétaire** de l'axe de roulis.
- **Joint central à rotules :** la FAQ xsimulator le déconseille (torsion latérale) sauf avec une croix anti-torsion.
- **Position du cardan :** la FAQ le veut près de l'embase. Elle mentionne aussi un avis favorable à un placement haut pour le rendu de conduite, dont le détail est dans une image non lue.
- **Torse DLR :** le texte cite un effort maximal de ressort de 3534 N « non dépassé », alors que le tableau IV donne 3360 N retenus et 3304 N optimisés. La compression maximale vaut 56 mm dans le texte et 55 mm dans le tableau.
- **Datasheet Farrat NR44 :** le résumé signale une valeur isolée de 35 % dans le tableau des caractéristiques, non vérifiée.
- **Différentiel et iCub :** la synthèse signale que l'article iCub se contredit sur l'axe qui reçoit la somme des couples.
- **Transposition :** les simulateurs trouvés emploient des moteurs d'essuie-glace, solution que tu as déjà étudiée. Je ne les rapporte que pour la mécanique (cardan, biellettes, rotules).