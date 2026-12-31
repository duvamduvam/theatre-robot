# Rapport de collecte : expressivité avec peu de degrés de liberté

Toutes les pages ont été consultées le 25/12/2026. **[LU]** signale une page ou un PDF que j'ai ouvert. **(extrait)** signale le résumé d'un moteur de recherche, à vérifier sur la source avant de le citer.

## 1. Couverture

Le mandat dépassait le plafond de 12 pages, qui est atteint. Deux de ces chargements ont échoué (PMC : écran de vérification ; Backstage : erreur 403).

| Thème | État |
|---|---|
| 1. Inclinaison du buste | Une étude lue sur un buste à 1 axe (tangage, en simulation). Rien trouvé sur le roulis du buste, seulement sur le cou. |
| 2. Mobilité seule, animation | Takayama lu. Knight, ELEGNT, Hoffman en extraits seulement. |
| 3. Mouvement secondaire passif | **Aucune mesure sur l'effet d'un ressort passif auprès du public. Rien sur l'amortissement.** |
| 4. Un axe incliné plus rotation | **Aucune étude trouvée.** Kuri, Vector/Cozmo et Stretch non cherchés. |
| 5. Illusion d'inclinaison par la base | **Presque rien.** Ascento, lowriders, pattes-roues et suspension active non couverts. Aucun seuil de basculement. |
| 6. Respiration et repos | Deux études lues avec chiffres. |
| 7. Marionnette | Deux sources lues. Royal de Luxe et La Machine : aucun principe trouvé. |

## 2. Synthèse

| Source | DDL étudié | Résultat principal | Support | Niveau |
|---|---|---|---|---|
| Kaushik et Simmons, 2021 | buste, tangage | avant : tristesse ; arrière : surprise (p = 0,001) | vidéos de simulation, N = 145 | LU |
| Sirithunge et al., 2026 | cou, 1 à 3 axes | roulis : curiosité 53,5 % ; 3 axes : « rien » 37,3 % | vidéos, N = 17 | LU |
| Takayama et al., 2011 | animation d'un PR2 | anticipation : attrait 4,83 contre 4,27 sur 7 | animations, N = 273 | LU |
| Casso et al., 2022 | tête, tangage au repos | période lente : plus anthropomorphe et intelligent ; pas d'effet sur l'animacité | robot physique, N = 15 | LU |
| Mogi et al., 2025 | gonflement et rotation | animacité 2,12 (immobile) à 3,17 sur 5 | en ligne, 498 valides | LU |
| Knight et Simmons, 2014 | x, y, theta | accord machine 41,7 %, humains 41,2 % | trajectoires | (extrait) |

## 3. Détail par source

### Buste et cou

**Kaushik et Simmons, HRI 2021, robot Quori** [LU, article de 5 pages]
https://par.nsf.gov/servlets/purl/10310641
- Buste à 1 axe : avant 0,47 rad, arrière 0,21 rad, 1 rad/s au maximum (environ 27°, 12° et 57°/s, conversion de ma part). Bras à 2 axes chacun.
- 224 mouvements, 145 participants Mechanical Turk, chaque vidéo vue 6 à 7 fois en moyenne. **Robot simulé sous Gazebo, pas physique.**
- Tristesse : buste en avant (p = 0,001), grande amplitude (p = 0,001), bras lents (p = 0,004).
- Surprise : buste en arrière (p = 0,001), grande amplitude (p = 0,01), bras hauts (p = 0,001), bras rapides (p = 0,005).
- Vitesse du buste : rapide associé au dégoût (p = 0,007) et à la peur (p = 0,073, au-dessus du seuil de 0,05 des auteurs).
- **Intérêt et colère : aucune propriété du buste ne ressort.** La littérature humaine citée associe pourtant l'intérêt au penché avant. Les auteurs évoquent le besoin de davantage de degrés de liberté.
- La familiarité avec les robots aurait peut-être plus d'effet que le sens du buste.

**Sirithunge, Jeong, Guan, Iida, Hughes, prépublication arXiv, juillet 2026** [LU, pages 1-8 et 12-17]
https://arxiv.org/pdf/2607.07390
- Cou souple portant une tête, mû par un bras UR3. Angles de 5° et 10°, 1 à 3 répétitions.
- 17 participants, 714 réponses, 84 vidéos. Choix proposés : oui, non, curiosité, rien, autre.
- Roulis seul : curiosité 53,5 %. Tangage seul : accord 71,4 %. Lacet seul : désaccord 63,4 %.
- Trois axes ensemble : « rien » 37,3 %. Tangage et lacet : réponses éparpillées.
- Intensité perçue : 2,16 à 5° contre 2,57 à 10° (p < 0,001). « Rien » passe de 20,0 % à 14,8 %.
- Répétitions : intensité 2,24, 2,41, 2,47 (test global non significatif, p = 0,085).
- L'accélération faible donne plus d'entropie d'image que la forte. C'est une mesure de pixels, pas un jugement humain.

**Tête roulante à un axe d'inclinaison.** Des études sur l'inclinaison latérale de la tête et la curiosité sont apparues en recherche, mais je n'ai pas identifié leurs URL avec certitude. Je ne rapporte donc pas leurs chiffres.

### Mobilité seule et principes d'animation

**Takayama, Dooley, Ju, HRI 2011** [LU, pages 3-6]
https://www.wendyju.com/publications/151r-takayama.pdf
- Animations d'un PR2 par un animateur de Pixar, 273 répondants.
- Anticipation : assurance dans l'interprétation 5,69 contre 5,20 ; attrait 4,83 contre 4,27 ; approchable 5,05 contre 4,54 (tous p < 0,001).
- Compréhension de l'intention par mots-clés : **pas d'effet** (p = 0,37).
- Réaction au résultat : « compétent et intelligent » 4,72 contre 3,86 (p < 0,001).
- Faute d'articulation pour basculer le corps, **l'engagement est joué par une petite translation avant ou arrière**. La confiance est jouée par une petite montée ou descente du torse. L'effet de ces deux gestes n'est pas isolé.

**Knight et Simmons, RO-MAN 2014** (extrait)
https://ri.cmu.edu/publications/expressive-motion-with-x-y-and-theta-laban-effort-features-for-mobile-robots
- Efforts de Laban sur position et orientation : 41,7 % contre 41,2 % pour les humains. Il s'agit d'analyse de trajectoires ; la génération était renvoyée à plus tard.

**Hu et al. (Apple), ELEGNT, DIS 2025** (extrait)
https://arxiv.org/abs/2501.12493
- Lampe à 6 axes. Les mouvements expressifs augmentent l'engagement, surtout dans les tâches sociales.
- 21 participants et moindre réceptivité des plus âgés : rapporté par la presse, https://venturebeat.com/ai/apples-elegnt-framework-could-make-home-robots-feel-less-like-machines-and-more-like-companions

**Greeting Machine** [LU : article de presse, Evan Ackerman, IEEE Spectrum, 03/01/2019]
https://spectrum.ieee.org/greeting-machine-explores-extreme-minimalism-in-social-robots
- Une petite bille parcourt une sphère, entraînée par un bras magnétique intérieur.
- L'approche est lue le plus souvent comme une ouverture (une personne l'a jugée agressive). Au retrait, les participants se sentent souvent rejetés, certains fâchés.
- L'article ne donne ni effectif ni vitesses. Étude qualitative, RO-MAN 2018 (extrait) : https://cris.bgu.ac.il/en/publications/the-greeting-machine-an-abstract-robotic-object-for-opening-encou/

**Hoffman et Ju, JHRI 2014** (extrait) : plaide pour concevoir le robot à partir de son mouvement. https://doi.org/10.5898/JHRI.3.1.Hoffman. Rien obtenu sur Kip, Vyo ou Shimon.

**Aspirateur Create2 et efforts de Laban** (extrait) : la vitesse élevée est associée à une agréabilité plus haute. https://uwaterloo.ca/advanced-interface-design-lab/references/evaluation-laban-effort-features-based-social-attributes-and

### Mouvement secondaire

**Disney, personnage bipède (lignée BDX), 2025** [LU]
https://arxiv.org/html/2501.05204v1
- 15,4 kg, 0,66 m ; cou et tête à 4 axes (2,4 kg) ; torse 5,8 kg.
- **Les antennes sont motorisées** (1 axe chacune), et non passives. Elles sont pilotées en boucle ouverte et traitées comme sans effet sur la dynamique.
- Elles se couchent à la vitesse maximale et bougent avec les clignements dans l'animation de fond.
- Aucune étude de public formelle. Environ 10 h en public sans chute. Certains spectateurs remarquaient l'opérateur, ce qui nuisait à la crédibilité.

**Reachy Mini** (extrait) : les antennes sont deux servos Dynamixel XL330, pas des ressorts. https://wiki.seeedstudio.com/reachymini_platforms_reachy_mini_hardware/

**Keepon, Kozima** (extrait)
https://www.ei.tohoku.ac.jp/xkozima/carebots/robot-ponspec-eng.html
- 4 axes : lacet, tangage, roulis et rebond vertical.
- Le rebond utilise un treuil qui tire le corps vers le bas et un ressort dans le cou qui le remonte.
- Le corps en silicone, assez creux, se déforme à chaque changement de posture. Aucune mesure de cet effet n'est apparue.

### Un axe incliné sur étage tournant

**Jibo** (extrait) : trois sections qui se rejoignent en biais, reliées par des rotations motorisées à axe incliné. https://designawards.core77.com/Consumer-Product/34998/ et https://spectrum.ieee.org/jibo-is-as-good-as-social-robots-get-but-is-that-good-enough/particle-1. Aucun chiffre sur la réactivité.

### Base et basculement

- **ibuki**, androïde sur roues qui reproduit l'oscillation de la marche (extrait) : https://ir.library.osaka-u.ac.jp/repo/ouka/all/88102/32730_Dissertation.pdf
- **Oscillation verticale et émotion perçue** (extrait, page bloquée, aucun chiffre) : https://pmc.ncbi.nlm.nih.gov/articles/PMC9365172/
- **Basculement** (extrait) : note NIST sur les essais de stabilité applicables aux robots mobiles, https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.1955.pdf. Aucun seuil pour un robot social de 50 kg, et le texte de l'ISO 13482 n'a pas été consulté.

### Respiration et repos

**Casso, Li, Nazir, Delevoye-Turrell, 2022, robot Buddy** [LU]
https://arxiv.org/pdf/2209.00983
- Tête qui monte et descend, posture triste, périodes de 16, 12 et 4 s. 15 étudiants. Amplitude non trouvée dans les pages lues.
- Mouvement lent : plus anthropomorphe et plus intelligent (p < 0,001). Aucun effet sur l'animacité ni la sympathie.
- Les participants bougent nettement moins quand le robot oscille vite.

**Mogi, Saito, Nakata, 2025, MOFU** [LU]
https://arxiv.org/html/2509.09613v2
- Boule de 2,1 kg dont le diamètre passe de 210 à 280 mm, période de 6 s (5 à 7 s à deux robots). Un moteur et une vis.
- Animacité sur 5 : immobile 2,12 ; rotation 2,96 ; gonflement 2,61 ; les deux 3,17. Gonflement contre immobile : p < 0,001. Rotation contre gonflement : p = 0,072.
- En déplacement : 3,16 avec rotation et gonflement, contre 2,62 sans (p = 0,001).

**Terzioglu, Mutlu, Sahin, HRI 2020** [LU : résumé seulement]
https://peopleandrobots.wisc.edu/publications/Designing-Social-Cues-for-Collaborative-Robots-the-Role-of-Gaze-and-Breathing-in-Human-Robot-collaboration/
- La respiration d'un bras collaboratif a un effet positif sur la plupart des mesures de perception. Amplitude, période et effectif absents de la page. DOI : 10.1145/3319502.3374829.

### Marionnette et grandes machines

**Lewis, Collins, Hanson, Smith, Williams, 2026, « Invisible Strings »** [LU : les 100 000 premiers caractères sur environ 164 000]
https://arxiv.org/html/2607.03289
- Textes de marionnette et groupe de discussion avec trois marionnettistes, huit principes.
- Souffle : « A puppet is always breathing » ; il sert au repos, à l'émotion et à lancer le mouvement.
- Regard : « The focus of the puppet indicates its interest » ; enchaînement « see, feel, react ».
- Poids : le centre de gravité communique la personnalité et l'effort.
- « Henson punch » : la tête recule puis se lance en avant avec la parole.
- Les marionnettes à peu d'éléments demandent souvent de surjouer.

**Mark Blankenship, TDF Stages, 05/10/2012, War Horse** [LU]
https://www.tdf.org/on-stage/tdf-stages/how-to-be-a-war-horse-puppeteer/
- « You look more like a horse when you're just there breathing, listening to things. »
- « when you are still, the smaller, more detail-oriented things really do make an impact »
- « where he's looking is going to cue you into what he's thinking about. »

**Mécanisme du souffle de Joey** (extrait) : la poitrine coulisse verticalement, et le marionnettiste respire avec les genoux. Attribution probable à https://www.ted.com/talks/handspring_puppet_co_the_genius_puppetry_behind_war_horse

**The Sultan's Elephant** (extrait) : 22 manipulateurs, hydraulique et moteurs. https://en.wikipedia.com/wiki/The_Sultan%27s_Elephant

## 4. Contradictions et incertitudes

- **Sirithunge et al.** contient plusieurs incohérences :
  - Le rendement vaut 0,0121, 0,0061 et 0,0039 bit/J dans le texte, contre 143,24, 76,09 et 55,60 b/J sur la figure 5B.
  - La figure 5C place « roll+pitch » comme optimum, la discussion « roll+yaw ».
  - Le résumé dit que l'information culmine à 2 axes, alors que la figure donne 4,87 bits à 1 axe comme à 2.
- **Sirithunge** porte sur le cou et non le buste, et ne proposait ni recul ni surprise parmi les réponses.
- **Quori** : le penché avant ressort pour la tristesse, pas pour l'intérêt.
- **MOFU** : la période est de 6 s dans le texte et de « 66 s » dans le tableau 3, probablement une coquille.
- **War Horse** : une amplitude de souffle « de six pouces à un quart de pouce », attribuée à Basil Jones, est apparue dans un premier extrait. Une seconde recherche ne l'a pas retrouvée et Backstage a refusé l'accès. **Ne pas citer en l'état.**

## 5. Mesuré et avis de praticien

**Mesuré** (chiffres lus sur la page) :
- Quori : sens et amplitude du buste.
- Sirithunge : axes et angles du cou.
- Takayama : anticipation et réaction.
- Casso : période du mouvement de repos.
- Mogi : gonflement et rotation.

**Mesuré mais non vérifié** (extrait ou résumé) : Knight et Simmons, ELEGNT, Terzioglu, aspirateur Create2.

**Avis de praticien ou conception sans mesure** :
- Principes des marionnettistes (souffle, regard, poids, « Henson punch »).
- Témoignages des manipulateurs de War Horse.
- Démarche Disney (animation et déploiement public, sans étude).
- Mécaniques de Keepon, Jibo et Reachy Mini (descriptions techniques).
- Plaidoyer de Hoffman et Ju.

**Qualitatif, entre les deux** : Greeting Machine.