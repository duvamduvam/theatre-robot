# Plan de vérification des 5 cartes avant commande (2026-11-05)

> Ce plan est l'étape 4 de [`plan-refonte-electrique.md`](plan-refonte-electrique.md), qui prime.
> Il remplace notamment « garder l'ancienne carte montée », impossible si tout le câblage change.

Demande de David : « un plan solide pour revérifier les cartes et limiter les risques ».
Panier JLCPCB prêt (5 cartes, 32,92 € avant TVA et douane), **rien n'est commandé**.

Le risque n'est pas l'argent (3,57 € la carte) : c'est de souder une carte fausse, de
perdre trois semaines, ou — pour L et P — de monter une chaîne de sécurité qui ne coupe
pas. Le plan va donc du moins cher au plus cher : la machine, puis le papier, puis une
relecture indépendante, puis le banc.

## Noms des cartes

| Nom | Dossier KiCad | Ancienne lettre | Rôle |
|---|---|---|---|
| **Puissance** | `carrier-p` | P | fusibles, borniers d'alimentation, mesure de courant |
| **Sécurité** | `carrier-l` | L | raccord du Pi, chien de garde, verrou d'armement, arrêt des roues |
| **Moteurs** | `carrier-m` | M | commande des roues et des servos (PCA9685), extension PCF8574 |
| **Audio** | `audio-relays` | — | relais audio, départs 12 V |
| **Odométrie** | `odometry` | — | lecture de la rotation des roues |

## 1. Ce que la machine a vérifié le 05/11 — FAIT

| Contrôle | Résultat |
|---|---|
| Les Gerber du panier sont ceux des `.kicad_pcb` actuels (ré-export, comparé fichier par fichier) | identiques, 5 cartes × 10 fichiers |
| ERC, toutes sévérités | 0 sur les 5 |
| DRC, erreurs | 0 violation, 0 pastille non connectée sur les 5 |
| DRC, avertissements | uniquement de la sérigraphie (recouvrements, bord de fente) |
| Parité schéma ↔ PCB indépendante (netlist exportée du schéma, comparée broche par broche, noms de nets ignorés) | 0 écart : 30 / 28 / 5 / 27 / 36 nets |
| Pile M / L / P (`check_stack.py`) | 0 défaut |
| Odométrie ↔ plaque à bandes (`check_stripboard.py`) | 0 écart sur 80 broches |
| Perçage mini / piste mini | 0,30 mm (vias) / 0,20 mm — dans le défaut du calculateur JLCPCB (0,3 mm) |

Les avertissements « parité » de KiCad (`net_conflict`, des centaines) ne sont que le
préfixe `/` des noms de nets générés : c'est pour ça que la comparaison indépendante a été
écrite. **Limite de tout ce tableau** : il prouve que les cartes sont cohérentes avec leurs
schémas, pas que les schémas sont justes ni que les pièces rentrent.

> **05/11, après ce tableau** : la carte L a reçu deux sorties Dupont du bus I²C du Pi
> (J13, J14). Contrôles refaits sur L : aucune pastille existante ne change de net, aucune
> piste existante ne disparaît, ERC 0, DRC 0, parité 0 écart, pile 0 défaut. Le panier porte
> les nouveaux Gerber de L. **Commande suspendue par David le 05/11 : les vérifications
> d'abord.**

## 1 bis. Implantation décidée le 05/11 : haut P+L, zone audio M+audio

David veut deux cartes en haut et deux vers l'audio, nappe de moins de 30 cm, répartition
laissée à l'agent. Plan : `plan-pile-cartes.png`. Ce choix annule le §4 de l'étude 100×100
pour M (la pile à trois) ; P sur L ne bouge pas. L'odométrie reste sur le coffre des alims.

Pourquoi celle-là : la seule liaison longue est L↔M, dont la coupure est sûre (R10 sur M
coupe les PWM) ; P, ses fusibles et ses 10 A restent loin de l'audio ; J11 (I²C vers
`audio-relays`) arrive à côté de sa cible. Mettre P près de l'audio aggravait la ronflette ;
éloigner L des deux autres doublait les nappes longues.

Conséquences :

| Sujet | Effet |
|---|---|
| Cartes | **aucune à refaire** ; seule la sérigraphie « BAS DE LA PILE » de M est à corriger |
| +5V et GND de la nappe, 30 cm de 28 AWG (≈ 0,213 Ω/m) | 32 mΩ (2 fils) + 21 mΩ (3 fils) : 16 mV à 0,3 A, négligeable |
| I²C 5 V sur 30 cm | à contrôler à l'oscillo au banc (fronts) ; un Hantek est disponible |
| **OE_WHEELS (broche 7) voisin de SCL (broche 6)**, sans masse entre eux | **à corriger** : voir ci-dessous |
| Fils V+ 10 A vers les PCA9685 | plus longs et **près de l'audio** : courants de servos pulsés. Paire torsadée, passés loin de MIC et du transfo |
| Coupure de la nappe | nouveau mode de panne réaliste (câble long dans le robot) : à inclure au protocole caméra |

**OE_WHEELS** : R10 (10 kΩ) tient OE haut quand Q1 est ouvert, donc le signal de sûreté est à
haute impédance, le long du fil d'horloge I²C actif en permanence. Sans risque sur 3 cm, à
ne pas laisser sur 30 cm. Correction proposée : échanger les broches 7 et 8 de la nappe L↔M
(GND en 7, OE en 8, la 9 est libre), ce qui met une masse entre SCL et OE. Touche la route
d'OE sur L et M, donc les deux cartes repassent tous les contrôles et la relecture.

### Hauteur de la pile de 3 (estimation du 05/11, rien n'est mesuré)

Lu dans les modèles 3D KiCad : supports 8,5 mm, IDC 9,1 mm, MSTBA 8,6 mm, bornier MKDS
13,8 mm. Le reste est **estimé** (modules, fiches, câbles) : à remplacer par des mesures.

| Tranche | Sans fiches | Avec fiches et fils |
|---|---|---|
| Pattes sous M + M | 4,6 | 4,6 |
| M → L (PCA9685 enfiché : support 8,5 + carte 1,6 + picots servos ≈ 8,5) | ≈ 20 | ≈ 30 avec les fiches servos |
| L + L → P (IDC et ISO1540 enfiché) | ≈ 17 | ≈ 22 |
| P + au-dessus de P (bornier, condensateurs, fiches) | ≈ 17 | ≈ 22 |
| **Total pile de 3** | **≈ 6 cm** | **≈ 8 cm** |
| Pile P + L seule | ≈ 4 cm | ≈ 5 cm |

Emprise : 100 × 100 mm plus les fiches et les fils sur les bords, à prévoir largement.
**Accès** : dans la pile, M est au fond et ses fiches servos sont sous L, il faut démonter
pour y toucher. C'est l'argument pour sortir M de la pile. Si la place le permet, M **à côté**
de la pile du haut garde l'accès et tient les fils 10 A loin de l'audio : mieux que la zone
audio, à vérifier sur le robot.

## 2. BLOQUANT trouvé — carte P : les pistes des départs 10 A sont trop étroites — ✅ LEVÉ le 05/11

> ✅ **Levé le 05/11 au soir par la sortie A** (élargir), sans cuivre 2 oz ni surcoût : chaque
> rail a reçu une plage de cuivre, aucune pastille n'a bougé. Un contrôle neuf,
> `carrier-p/check_power.py`, mesure le goulot de cuivre de 35 trajets et le convertit en
> ampères : 19 étaient sous leur exigence, **0 aujourd'hui**. ERC, DRC, sérigraphie, parité
> et pile à 0. **Trois limites restent**, détaillées dans `pcb/kicad/carrier-p/DESIGN.md` :
> fusibles amont à poser au coffre (15 A sur le 12 V, 10 A sur le 5 V), cavaliers JP1 et JP3
> limités à 3 A, col de 5,4 mm sur le 12 V vers l'ouest. **Gerber du panier à remplacer par
> `fab/carrier-p.zip`.** Le tableau ci-dessous décrit la carte d'AVANT.

Mesuré dans `carrier-p.kicad_pcb` : aucun plan de cuivre sur les rails de puissance
(seul GND en a), tout passe en pistes.

| Rail | Fusible | Piste la plus étroite | Tient en 1 oz (ΔT 10 / 20 °C) | À courant de fusible |
|---|---|---|---|---|
| `12V_BRAS` (F7) | 10 A | 2,0 mm | 3,9 / 5,4 A | **≈ +80 °C** |
| `VSERVO_F`, `VSERVO` (F2) | 10 A | 2,0 mm | 3,9 / 5,4 A | **≈ +80 °C** |
| tronc `+12V` (alimente F7, F8, F4 et JP1→F2) | 10+5+5+10 A | 1,5 à 2,5 mm | 3,2 à 4,6 A | non protégé par ses fusibles |
| tronc `+5V` (alimente F1, F3, F6) | 3+5+5 A | 2,0 mm | 3,9 / 5,4 A | idem |
| départs 5 A (LED, 12V aux, 24V) | 5 A | 1,5 mm | 3,2 / 4,3 A | ≈ +27 °C, acceptable |

Calcul : IPC-2221, couche externe, `I = 0,048 · ΔT^0,44 · A^0,725`. Il faudrait 4,7 mm
(ΔT 20 °C) à 7,2 mm (ΔT 10 °C) pour 10 A en 1 oz. La formule est prudente et un fusible
n'est pas une charge permanente — mais un fusible est là pour protéger ce qui le suit, et
les bras ASME-MR sont donnés « jusqu'à ~10 A pic pièce » : un moteur calé à 8 A ne fera pas
sauter un 10 A temporisé et chauffera la piste. La carte unique de juillet avait du cuivre
large ; le découpage en 100 × 100 l'a perdu sans que personne ne le recalcule.

Trois sorties, à choisir **avant** de commander P :

| | Coût | Ce que ça demande |
|---|---|---|
| **A. Élargir** : plans de cuivre sur les rails 10 A et les troncs | 0 € | reprendre `carrier-p/generate_pcb.py`, relancer tous les contrôles ; P est dense, la place n'est pas garantie |
| **B. Cuivre 2 oz** pour P seule | **+32,49 €** (lu au calculateur le 05/11) | rien ; 2,0 mm en 2 oz ≈ +26 °C à 10 A |
| **C. Fusibles calés sur les pistes** (F7 et F2 en 5 A) | 0 € | n'est juste que si les courants réels le permettent — jamais mesurés |

Recommandation : tenter A ; si la place manque, B. C seule revient à déplacer le problème.

**05/11, après le relevé filmé — C est écartée, et le tronc +5 V est à traiter comme le 12 V.**
Un fusible tient 1,5 fois son calibre pendant une heure : un 5 A ne protège pas une piste
donnée pour 3,9 à 5,4 A. Et la source du 5 V est lue : SD-50B-5, 10 A, que la fiche Mean Well
laisse monter à 105-150 % avant de décrocher. L'arrivée J20 n'a qu'une broche +5 V. Détail :
[`releve-2026-11-05.md`](releve-2026-11-05.md) §4.4.

## 2 bis. Vérifications ajoutées par le relevé du 05/11 — avant commande

Détail et preuves dans [`releve-2026-11-05.md`](releve-2026-11-05.md) §4.

| # | Vérification | Carte ou achat concerné |
|---|---|---|
| 1 | ✅ **Erreur confirmée puis CORRIGÉE le 05/11** : supports de l'isolateur I²C passés de 10,16 à **12,70 mm**, ordre VCC·SCL·SDA·GND, détrompage sérigraphié ; ERC, DRC, sérigraphie, parité, pile à 0, plus `carrier-l/check_iso1540.py` (cotes gravées du module). **Restent : module posé sur le gabarit régénéré, relecture du §4, et Gerber du panier à remplacer par `fab/carrier-l.zip`** | Sécurité |
| 2 | ~~Fiches du robot~~ ✅ **clos le 05/11** : pas de 5,08, fiches simples sans vis latérales, corps large de n × 5,08 mm (fiche technique KF2EDGWB fournie par David) — elles tiennent côte à côte sur J20 et J36. Commander les embases dans la même série 2EDG 5,08 | Puissance, Sécurité |
| 3 | **PCA9685 à acheter** : la ligne de `cout-cartes.md` est un shield, il faut un module au format du `HW-170` (62,2 × 25,4). **INA226** : brochage CJMCU-226 à confirmer sur la référence choisie | liste d'achats |
| 4 | **Second PCA9685** : cavalier 0x41, `i2cdetect`, « kill de la chaîne » module par module ; l'entrée de coupure du module servos est à la masse, il n'est pas dans la chaîne d'arrêt. Fréquence PWM des roues à relever avant et après | Moteurs, protocole caméra |
| 5 | **Relais 40 A sur un 12 V qui décroche** : refermetures répétées sur les condensateurs des drivers. À donner à la relecture du §4 et à provoquer au banc | Sécurité |
| 6 | **Hors cartes** : fusible général, distribution 24 V fusiblée, alimentation 12 V du VoiceTone C1 | cahier de câblage, achats |

## 2 ter. Relecture indépendante du 06/11 — un lot de corrections avant commande

Les deux cartes modifiées le 05/11 ont été relues par un agent distinct. **Résultat : ni
Sécurité ni Puissance ne sont commandables en l'état.** Détail et décisions dans
`pcb/kicad/carrier-l/DESIGN.md` et `pcb/kicad/carrier-p/DESIGN.md`, sections « Relecture
indépendante du 2026-11-06 ».

- **Sécurité** : WD_OK sans tirage (une broche ou une diode ouverte = « tout va bien ») ;
  nappe retournée côté Pi = masse sur le 5 V du Pi (probable mécanisme de l'incident du
  04/11). Plus R14, HEARTBEAT, 74HCT123, broches 7/8 de la nappe, relecture d'OE.
- **Puissance** : plages à 0,3-0,45 mm de pastilles d'une autre tension (pont de soudure =
  12/24 V sur le 5 V) ; exception d'échauffement injustifiée ; 24 V sans vrai fusible ;
  12 V de la sécurité partagé avec les départs bras.

Décisions attendues de David avant le lot : entrée 12 V séparée pour la sécurité sur la
carte Puissance (recommandé) ; calibre de F5.

## 2 quater. Relecture du lot de corrections (19-20/11) — toujours NON commandables

Lot appliqué le 19/11 (dépôt `didier` : 9b2f86c Sécurité, dbf3dc5 + 3e4769f Puissance), tous
contrôles à 0, relu par un agent Fable indépendant. Corrections bien présentes dans le cuivre,
cartes et Gerber identiques à la table, aucune régression de connexité, aucun test assoupli.
**Mais verdict : pas commandable.** À faire au prochain lot :

- **BLOQUANT — R22 100 kΩ ne fait pas retomber SAFE** (diviseur avec R14 47 kΩ : 3,45 V, lu
  « haut » par le 74HC74) → R22 à 4,7 kΩ (SAFE 0,61 V), valeur seule ; corriger le commentaire
  « D20 coupée = SAFE retombe » de la table (faux).
- **BLOQUANT — isolement de la Puissance tenu seulement parce que les signaux sont exclus** :
  J50.4 (+12V_NAP) à 0,25 mm de LED_DATA_5V, M8.6 (VSERVO) à 0,31 mm de SCL_5V, M7.1 (+3V3) à
  0,64 mm de VSERVO_IN. Compter les signaux dans `check_isolement` et dégager.
- Sécurité sans contrôle d'isolement : SDA_PI à 0,24 mm des bornes 12 V J42/J43, +5V à 0,29 mm
  des pastilles 12 V → porter `check_isolement` sur la carte Sécurité.
- Moteurs : la piste OE passe à 0,27 mm de J53.7 (GND) depuis l'échange 7/8 ; un pont colle OE à
  0 = PWM roues validés en permanence → dégager.
- Aucun repère de révision alors que l'échange 7/8 rend les révisions incompatibles : date ou
  « rév. B » en sérigraphie sur les trois cartes, et un contrôle « même net aux deux bouts ».
- Nappe P↔L : +5V_NAP et +12V_NAP voisins (J50.2/J50.4, idem J51) → intercaler une masse.
- Fusibles contournables par un pont (F1.2, F3.2 à 0,44 mm du +5V ; F8.1 à 0,39 mm) ;
  `check_nappe_retournee` ne couvre pas le décalage d'une colonne (J1.6 GND → 5 V du Pi) ni les
  masses sur GPIO ; J21 (entrée) au même format que les sorties, sans polarité sérigraphiée.
- **I5 MESURÉ le 20/11 par David : 9,9 kΩ entre OE et GND, module HW-170 nu et débranché, calibre 200 k.**
  Avec R10 = 10 kΩ, OE resterait à ~2,5 V → **R10 à passer à 1 kΩ** (OE ≈ 4,54 V > 3,5 V), valeur seule ;
  règle : tout module de rechange doit avoir un tirage d'OE ≥ 9,9 kΩ, sinon recalculer R10.
- Restent ouverts : I7, cas
  « 12 V sécurité présent, 5 V absent » à passer au protocole caméra, thermiques de soudure.

**Second lot appliqué le 21/11 (rév. B)** — dépôt `didier` : `a12ab15` (Moteurs + moteur commun
d'isolement), `9969ee3` (Sécurité + Puissance + pile). Détail par carte dans les `DESIGN.md`,
section « Relecture du lot de corrections ».

| Point | État |
|---|---|
| R22 → 4,7 kΩ, commentaire D20 corrigé | ✅ |
| Isolement Puissance : signaux comptés, les trois constats dégagés | ✅ moteur commun `pcb/kicad/isolement.py` |
| Isolement Sécurité (SDA_PI/J42-J43, +5V/12 V) et Moteurs | ✅ ; trouvé en plus : +12V à 0,19 mm de J43.1 (aval du coup-de-poing), dégagé |
| Moteurs : OE à 0,27 mm de J53.7 | ✅ contourne J53 par le sud (idem J52 côté Sécurité) |
| « REV. B 2026-11 » sur les trois cartes + même net aux deux bouts | ✅ contrôlés par `check_stack.py` |
| Nappe P↔L : masse entre +5V et +12V | ✅ 1/2 +5V, 3/4 GND, 5/6 +12V, 7/8 GND |
| Fusibles contournables (F1.2, F3.2, F8.1) | ✅ deux côtés d'un fusible = deux domaines ; F8 descend de 1 mm pour garder 10 A au 12V_BRAS |
| `check_nappe_retournee` : décalage d'une colonne, masses sur GPIO | ✅ J1.6 non connectée ; masses sur GPIO listées sans échouer |
| J21 : polarité sérigraphiée | ✅ « ENTRÉE 12V SECU », + / − |
| J21 : format distinct des sorties | ⬜ **à trancher par David** (quel bornier : pas, pôles, série — un achat de fiches) |
| R10 → 1 kΩ, règle du module de rechange | ✅ dans la table et le `DESIGN.md` de Moteurs |

Contrôles des trois cartes à 0 (ERC, DRC, sérigraphie, parité, pile, isolement, ISO1540, nappe
retournée, `check_power` 36/36) ; contrôle par mutation : les cartes d'avant rougissent sur chaque
constat de la relecture. Gerber et gabarits régénérés ; **panier JLCPCB non touché**. Restent
visibles sans être des défauts du contrôle : broches voisines GND/OE d'un même connecteur
(J52/J53.7-8 à 0,83 mm, pas de l'IDC). **Toujours non commandables** avant une nouvelle
relecture indépendante de la rév. B et le choix pour J21. Gabarits papier à reposer (F8, C6).

## 2 quinquies. Relecture Fable de la rév. B (21-22/11) — toujours NON commandables

Rév. B = `didier` a12ab15 (Moteurs) + 9969ee3 (Sécurité, Puissance). Relecteur Fable indépendant :
toutes les corrections annoncées sont dans le cuivre (R22 4k7 → SAFE 0,67 V ; R10 1 k → OE 4,54 V ;
nappe +5V/GND/+12V/GND ; fusibles dégagés ; J1.6 libre ; repère « REV. B 2026-11 »), table ↔ cuivre
0 écart sur 347 pastilles, Gerber identiques, contrôles mutés qui rougissent bien sur l'ancienne carte.
**Mais :**

- **B1 (Sécurité)** — la règle d'isolement (`isolement.py`, `SANS_DANGER = {5V, masse}`) ne compte pas
  les ponts vers +5V de RUN, GATE, SAFE, WD_OK (0,29 mm du plan +5V) : un pont valide les PWM roues,
  ou rend le verrou impossible à faire retomber, ou contourne le chien de garde. Il faut l'équivalent de
  `SURETE_MASSE` côté +5V pour ces nets.
- **B2 (Sécurité, Puissance)** — +3V3 et GPIO du Pi traités comme « signaux » : J51.13 (+3V3), SDA_PI,
  SCL_PI, LED_DATA_33… à 0,29 mm du plan +5V ; HEARTBEAT (GPIO26 direct) à 0,93 mm du +5V. Créer un
  domaine 3,3 V distinct.
- **B3 (Puissance)** — J21 (12 V sécurité) et J26 (5 V du Pi) même format 2 pôles 5,08, broche 1 au + :
  fiche croisée = 12 V sur le Pi. Préalable à la commande : format différent (choix de pièce, David).
- **B4 (Puissance)** — `check_power.py:94-97` : exigence 24V_IN abaissée de 5 A à 1 A en même temps que
  la piste passe à 0,8 mm (tient 2,9 A, charge < 0,1 A, protégée par le fusible amont P37 1 A du
  cahier). Assumé et documenté, mais c'est un contrôle assoupli : à accepter EXPLICITEMENT par David
  ou à revenir à une piste de 2 mm.
- **Importants** : I1 Q1 en TO-92 inline, GATE↔OE à 0,21 mm (pont → OE ≤ 2,4 V, PWM non coupés) ;
  I2 GND↔OE voisines J52/J53.7-8 (0,83 mm) alors que les broches 9-16 sont libres ; I3 ARM à 0,48 mm de
  SCL_5V (chaque front de SCL réarmerait) ; I4 nappe P↔L sertie à l'envers d'un bout = 12 V sur SCL_PI
  et SDA_5V (aucun contrôle, ajouter un test de continuité de nappe au §6) ; I5 « nappe L↔M débranchée
  = OE haut » FAUX (le +5V de Moteurs vient par la nappe ; corriger carrier_design.py, DESIGN.md,
  sérigraphie et l'étape 3 du §6) ; I6 piste +12V à 2,0 mm du centre de H2, sous l'entretoise.
- **Mineurs** : trous M2,5 de Moteurs à 0,25 mm des plans (entretoises nylon) ; LED_DATA_5V sous H3 ;
  SCL/SDA_5V à 0,31 mm de SCL/SDA_PI sur M7 ; GATE↔RUN_SENSE 0,21 mm ; C4 du 74HCT123 sans diode.
- Marge : SAFE haut ≈ 4,05 V pour 3,5 V ; si le 12 V sécurité tombe vers 10 V, coupure intempestive
  (côté sûr).

**Décision David (22/11) sur B4 : revenir à la piste LARGE** (exigence 5 A rétablie dans `check_power`) ; si elle ne passe pas sans réduire l'isolement, on revient vers David (repli : piste fine + étiquette « 1 A max » sur P37). **B3 (J21) — décision David (22/11) : on GARDE le bornier 5,08 2 pôles**, risque accepté (fiche croisée = Pi grillé, pas la chaîne roues) ; parades : étiquettes Marklife sur embase ET fiche de J21, J26, J25, LEDSTRIP1/2, sérigraphie « 12 V SÉCU » renforcée, fil P36 d'une couleur dédiée. Avis contraire noté (une étiquette se décolle).

Mesures brutes du relecteur : `/tmp/revB.Mw2I/` (hors dépôt, volatiles). Suite : troisième lot (règle
d'isolement de la Sécurité réécrite, domaine 3,3 V, Q1 et brochage OE, ARM, nappe, H2), puis nouvelle
relecture.

## 2 sexies. Troisième lot (rév. C, 22/11) — appliqué, toujours NON commandables

Dépôt `didier` : `daf2be9` (les trois cartes, un seul commit : moteur d'isolement commun et nappe
L↔M changée des deux côtés). Détail par carte dans les `DESIGN.md`, section « Relecture Fable de
la rév. B ». Les contrôles n'ont fait que se durcir.

| Point | État |
|---|---|
| B1 RUN/GATE/SAFE/WD_OK comptés contre le +5V | ✅ règle 4 de `isolement.py` ; **ESTOP_OK ajouté** (collé haut : verrou armé après le coup-de-poing). +5V de la Sécurité tracé à la main (le plan partait en îlots) |
| B2 domaine 3,3 V (Sécurité, Puissance) | ✅ +3V3 = rail, broches du Pi = signaux 3V3 ; J51.9/11/13 dégagés ; **U6.2 : R24 10 kΩ série** (HEARTBEAT → WD_IN), R23 côté U6 ; M7 dégagé |
| B3 J21 | ✅ bornier gardé (David) ; « 12V SÉCU » et « 5V PI » en 1,5 mm |
| B4 24V_IN | ✅ piste 2,2 mm, `check_power` 5 A (36/36) ; plans de masse à 0,6 mm du bord pour garder le retour total (16,8 mm), **aucun écart d'isolement réduit** |
| I1 Q1 | ✅ TO-92 au pas de 2,54 (pattes à plier) : 1,04 mm ; règle 6 limitée aux pièces gravées dans `BROCHAGE` |
| I2 OE sur la nappe L↔M | ✅ broche **13** des deux côtés (voisines NC ; nappe mal sertie : ni masse ni alimentation) |
| I3 sûreté ↔ signal | ✅ comptés ; bus I²C 5 V par le sud, LED2_DATA_5V par le nord, relectures, GATE, RUN, SAFE, ARM re-tracés |
| I4 nappe sertie à l'envers | ✅ §6 étape 2 bis + `pcb/kicad/check_nappes_serties.py` (échoue si OE rencontre masse/alim, liste les dangers connus) |
| I5 « nappe L↔M débranchée = OE haut » | ✅ phrase fausse corrigée (table, DESIGN.md, docstring ; la sérigraphie ne la portait pas) et §6 étape 3 |
| I6 cuivre sous les entretoises | ✅ +12V contourne H2 ; contrôle « rien d'autre que la masse à 3,5 mm (M3) / 3,0 mm (M2,5) » sur les trois cartes |
| Mineurs : trous M2,5, H3, M7, GATE↔RUN_SENSE | ✅ |
| Repère « REV. C 2026-11 » | ✅ (`check_stack.py`) |

**Contrôles, trois cartes** : ERC 0, DRC 0/0, sérigraphie 0, parité 0, `check_isolement` 0,
`check_iso1540` 0, `check_nappe_retournee` 0, `check_power` 0/36, `check_stack` 0,
`check_nappes_serties` 0. **Mutation sur les cartes rév. B** : `check_isolement` Sécurité 131,
Moteurs 9, Puissance 9 (chaque constat de la relecture présent), `check_power 24V_IN` 1,
`check_stack` 3, `check_nappes_serties` 2. Gerber, zips et gabarits régénérés ; **panier JLCPCB
non touché**.

**Reste ouvert** :
- Listés hors exigence, brochage imposé, 0,93 mm, sans parade sur la carte : **U7.1 SAFE ↔ U7.2
  +5V** et **U7.4 +5V ↔ U7.5 RUN** (74HC74 ; un pont garde le verrou armé — contrôle visuel des
  soudures), U6.13 WD_OK ↔ U6.14 WD_C ; J1.37 HEARTBEAT ↔ J1.38 RESTART (GPIO fixés par
  `robot_config.py` ; un pont fait redémarrer le Pi, côté sûr). À trancher en relecture.
- Nappe P↔L sertie à l'envers d'un bout : 12 V sur SCL_PI et SDA_5V, +3V3 à la masse — seule
  parade, le test de continuité (étape 2 bis) ; réordonner la nappe est possible mais non demandé.
- WD_RC / WD_C non classés « sûreté » (un pont raccourcit ou annule la constante du chien de
  garde : à analyser).
- Mineurs de la rév. B non traités : C4 du 74HCT123 sans diode ; marge de SAFE si le 12 V
  sécurité tombe vers 10 V.
- Gabarits papier à reposer (Q1, R13, C4, R22, R24 sur la Sécurité). Nouvelle relecture
  indépendante de la rév. C avant commande.

**Validé par David (04/12)** : R24 10 kΩ en série sur HEARTBEAT (carte Sécurité) et plans de masse de la Puissance à 0,6 mm du bord. Relecture adverse Fable de la rév. C lancée le 04/12.

## 2 septies. Relecture Fable de la rév. C (04/12)

Rév. C = `didier` daf2be9. Toutes les corrections de la rév. B sont dans le cuivre, aucun contrôle
affaibli, table ↔ cuivre 0 écart (367 pastilles), Gerber identiques, mutations OK.

| Carte | Verdict |
|---|---|
| Puissance | **COMMANDABLE** (mineurs seulement) |
| Moteurs | **COMMANDABLE sous réserve** : accepter M1.1/M1.2 (OE↔GND) et M1.2/M1.3 (OE↔SCL_5V) imposés par le module, + essai « OE sur M1.2 verrou tombé avec trafic I²C » au §6 |
| Sécurité | **NON COMMANDABLE** |

- **B-1 Sécurité** : `isolement.py:210` ignore les pastilles SANS NET, qui portent pourtant un potentiel :
  J1.2/J1.4 (5 V du Pi via la nappe) à 0,26 mm de SDA_PI/SCL_PI ; U7.6 (/Q, actif) à 0,81-0,93 mm de RUN
  (RUN à mi-rail → PWM possibles verrou tombé) ; U6.12 (/2Q haut) à 0,93 mm de WD_OK ; +5V à 0,44 mm de
  U6.4/U6.5 (sorties). Parade sans cuivre possible (couper broches 6 de U7, 4/5/12 de U6, retirer 2 et 4 de J1)
  — à décider ; le contrôle doit apprendre ces pastilles.
- **B-2 Sécurité** : WD_RC / WD_C non classés sûreté ; +5V à 0,48 mm de C4.2/R13.1, masse à 0,29 mm.
  Court-circuit de R13 ou C4 → probablement WD_OK figé haut (chien de garde contourné). Essai 5 min sur
  plaque à faire AVANT de re-router.
- **Importants** : I-1 voir Moteurs ci-dessus ; I-2 U7.1/U7.2 évitable (D par 100 kΩ = côté sûr) ;
  **I-3 les listes d'achats disent 74HC123, la carte exige un 74HCT123** (`achats-refonte.md:81`,
  `cout-cartes.md:279`) + facteur T du fabricant à mesurer ; I-4 U4.2/3 et U4.11/12 (sortie 5 V sur GPIO).
- Mineurs : îlot +5V flottant (M1), couplage WD_IN↔LED_DATA (M2, à l'oscillo), M7.6 à 0,26 mm de SCL_5V
  (M3), J39/J40 0,43 mm (M4), check_nappes_serties sans cas « mauvais connecteur J51/J52 » (M5),
  résidu carrier_design.py:285 (M6), Q1 inversé/BS170 (M7), relectures auto-test (M8), **§6 sans mesure
  de tension état par état (M9)**.
- R24/R23 : chien de garde correct dans tous les cas étudiés. OE broche 13 : jamais OE à 0 Moteurs alimentée.

Mesures du relecteur : `/tmp/revC/` (volatiles).

## 2 octies. Rév. D (25/12) — les deux bloquants de la carte Sécurité corrigés

Détail et cotes : `pcb/kicad/carrier-l/DESIGN.md` et `carrier-m/DESIGN.md` (dépôt des plans).

| Constat | Correction |
|---|---|
| B-1 broches sans net mais sous tension | **neuf trous supprimés** sur la Sécurité (J1.2, J1.4, J1.17 ; U6.4, U6.5, U6.12 ; U7.6, U7.8, U7.9) : la patte se coupe au ras du corps avant la pose, le pont de soudure n'est plus possible |
| B-1 contrôle aveugle | `isolement.py` classe chaque pastille sans net ; une pastille oubliée fait échouer |
| B-2 constante du chien de garde | WD_RC et WD_C à 1,0 mm du +5V, de la masse et de tout signal |
| I-2 SAFE voisin du +5V | D du verrou derrière **R25 100 kΩ** |
| I-3 74HC123 dans les achats | corrigé : 74HCT123 |
| **Trouvé en plus, Moteurs** : V+ des servos (M1.6, M2.6) à 0,83 mm du +5V | trous supprimés aussi |

Puissance : pistes et plages inchangées ; broche ALERT des deux INA226 sans trou (M7.5, M8.5).

**Relecture Fable de la rév. D (25/12)** : aucun bloquant. Puissance commandable ; Moteurs et Sécurité
sous réserve des essais écrits au §6 (étapes 0, 2 ter, 2 quater). Risque trouvé, antérieur à la
rév. D : après une coupure brève du 5 V avec le Pi vivant, le verrou pouvait se réveiller armé.
Ajouté : **C8 1 µF** sur SAFE. Calculé, pas essayé : **l'étape 0 du §6 précède la commande**.
C8 est postérieur à cette relecture (ticket T170). Contrat logiciel à écrire avec le battement GPIO26 : après
toute erreur I²C, battement suspendu au moins 300 ms.
Contrôles : `pcb/kicad/verifier.sh` (tous les contrôles des trois cartes, moins d'une minute).

**26/12, avant commande** : six **points de test** sur la carte Sécurité (5V, MASSE, CHIEN = WD_OK,
SURETE = SAFE, VERROU = RUN, OE ROUES), et tous les textes des **cinq** cartes à 1,5 mm de haut au
moins, chaque pièce nommée des deux côtés. Cuivre changé sur la Sécurité seulement ; postérieur, comme
C8, à la relecture Fable : à inclure dans la prochaine. Étiquettes « NAPPE P / M / L » remplacées par
PUISSANCE, MOTEURS, SECURITE.

**Restent, imposés par le brochage des circuits** : +5V ↔ RUN (U7.4/U7.5), broches 13 à 16 du chien de
garde, sortie 5 V ↔ broche du Pi (U4.2/U4.3, U4.11/U4.12). Parade : les mesures 2 ter du §6.

## 3. Gabarits papier 1:1 — toi, pièces en main (≈ 30 min)

`didier/pcb/kicad/gabarits/*.pdf` : pastilles, sérigraphie et contour à l'échelle 1.
Imprimer à 100 %, **mesurer d'abord le côté de la carte au réglet** (100 mm, 92 × 84 pour
l'odométrie) : si l'imprimante thermique déforme, tout le reste est faux. Puis poser chaque
pièce sur ses pastilles. C'est le seul contrôle qui confronte les empreintes au stock.

| Carte | À poser | Pourquoi |
|---|---|---|
| P, L | un bornier vert débrochable 2 et 6 points | le pas du stock n'a jamais été mesuré (5,08 / 3,81 / 3,5 ?) ; empreintes en 5,08 |
| P | un porte-fusible 5×20, un bornier à vis bleu, un condensateur 470 µF | empreinte Keystone 3512, pas 23,62 mm |
| P | un module INA226 **CJMCU-226** (6 broches) si tu en as | les supports M7/M8 attendent ce brochage ; taille supposée 26 × 20 |
| M | PCA9685, PCF8574 HW-171 | entraxe 35,56 mm du HW-171 « à vérifier » depuis juillet |
| L | un support DIP-14 et DIP-16, la nappe GPIO, un ISO1540 | |
| L | **le câble du BNO055 sur J10** | écart trouvé le 05/11 : `main-carrier/DESIGN.md` dit Qwiic = **JST-SH 1,0 mm**, l'empreinte posée est une **JST-PH 2,0 mm** (`jstph4`). Un câble Qwiic n'y entre pas. L'accès au bus du Pi pour l'INA226 est réglé le 05/11 par deux barrettes Dupont **J13/J14** (3V3 · SDA · SCL · GND) ; l'empreinte de J10, elle, reste à trancher |
| audio | une RCA, le transfo 600:600, un relais G5V-2 et un G5LE | empreintes RCA et transfo **provisoires** ; brochage G5V-2 à lire sur la fiche Omron |
| odométrie | un JST 4 points et 2 points de ta boîte, un PC817, le RP2040-Zero sur ses deux barrettes, la PTC, le TVS, le 100 µF | pas XH 2,50 non confirmé ; entraxe du Zero 15,24 |

Chaque pièce qui ne tombe pas = une empreinte à corriger avant commande. Me donner la
cote mesurée, pas « ça ne va pas ».

## 4. Relecture indépendante — avant commande

Les cartes L et P portent la chaîne d'arrêt des roues ; l'odométrie a été dessinée en une
soirée. Un agent **relecteur** (revue adversariale, ne corrige pas) relit, sans mon
raisonnement sous les yeux : la table de L net par net contre le contrat de la branche
`chaine-securite`, les nappes (que coupe chaque débranchement), et les ajouts de
l'odométrie (U6, U7, J7), seuls hors du contrôle plaque ↔ PCB.

## 5. Commander

> **DÉCIDÉ par David le 19/11 : la commande des cartes passe EN DERNIER**, une fois tout le
> reste de la refonte bouclé (gabarit carton, cahier de câblage complet, emplacements des
> boutons d'arrêt, masse en étoile relue), pour ne jamais commander deux fois. Le lot de
> corrections et les relectures peuvent avancer en parallèle : ils ne coûtent rien.


Quand 2, 3 et 4 sont soldés. Les réserves du 27/09 non couvertes par les gabarits restent
à lever : choix des deux PTC de nappe (maintien ≥ 0,5 A, ≤ 0,4 Ω sur le +5V) et courant
de la bobine du relais 40 A — elles ne changent pas le cuivre, donc ne bloquent pas la
commande. Vérifier à l'étape de paiement, avant de valider : TVA, droits, et que le mode
de port est bien DDP.

## 6. À réception — du sûr vers le risqué

0. **AVANT DE COMMANDER, sur plaque d'essai** (74HCT123 + 74HC74, D20, D21, R14 47 k, R22 4,7 k, C8 1 µF,
   20 Hz sur l'entrée ; aucun moteur) :
   - couper et remettre le 5 V **vingt fois**, battement présent, sans toucher ARM : RUN bas à chaque
     fois. Refaire sans C8 pour voir ce qu'il apporte ;
   - battement arrêté : RUN retombe en moins de 0,5 s ;
   - C4 court-circuité, puis R13 court-circuitée (quelques secondes, alim limitée à 100 mA),
     battement arrêté : noter si WD_OK reste haut.

1. **Carte nue** : continuité au multimètre entre rails (aucun court-circuit +5V/GND,
   +12V/GND) ; odométrie : **circuit ouvert entre GND et GNDPWR**.
2. **Soudée, hors robot, alim de labo limitée à 100 mA** : chaque carte seule ; tensions
   aux bornes des supports **avant** d'enficher un module ou un circuit.
2 bis. **Chaque nappe, avant son premier branchement** (relecture Fable de la rév. B, I4) :
   continuité au multimètre (bip), les deux connecteurs en main — fil k sur la broche k aux deux
   bouts, pour les 16 broches, et aucune continuité entre deux broches voisines. Une nappe sertie
   à l'envers d'un bout (connecteur retourné : n ↔ 17 − n ; ou rangées inversées : 1 ↔ 2…) ne se
   voit pas autrement ; sur la nappe Puissance↔Sécurité, retournée, elle met le 12 V sur SCL_PI
   (une broche du Pi) et sur SDA_5V, et le +3V3 du Pi à la masse (liste complète :
   `pcb/kicad/check_nappes_serties.py`). Marquer ensuite la broche 1 aux deux bouts.
2 ter. **Carte Sécurité, avant de la relier au Pi puis avant toute roue** (rév. D, 25/12) :
   Mesures sur les points de test, fil noir sur MASSE : CHIEN = WD_OK, SURETE = SAFE, VERROU = RUN.
   - hors tension, au bip, **aucune continuité** entre U7.4 et U7.5, U6.13 et U6.14, U6.14 et U6.15,
     U6.15 et U6.16, U4.2 et U4.3, U4.11 et U4.12 ;
   - sous tension, armée avec un battement simulé (20 Hz sur HEARTBEAT, 3,3 V) : arrêter le battement
     à l'état haut, puis à l'état bas → WD_OK et RUN retombent en moins de 0,5 s ;
   - rétablir le battement **sans** appuyer sur ARM : RUN reste bas ;
   - ouvrir le coup-de-poing : RUN retombe ; le refermer sans ARM : RUN reste bas.
   - première mise sous tension, puis dix coupures brèves du 5 V, battement présent : RUN bas
     avant tout appui sur ARM ;
   - tensions : SAFE sous 1,0 V battement arrêté, puis coup-de-poing ouvert (1,4 V = R14 de 10 k posée
     au lieu de 47 k) ; J43 à 0 V coup-de-poing ouvert ;
   - bip aussi entre U7.1 et U7.2.
   Un seul écart = la carte ne va pas sur le robot. **Tout refaire après une reprise au fer.**
2 quater. **Carte Moteurs** : au bip, aucune continuité M1.1–M1.2 (OE–masse) ni M1.2–M1.3 (OE–SCL).
   Reliée à la Sécurité : OE ≥ 4 V verrou tombé, ≤ 0,3 V armé. Puis verrou tombé et **écritures I²C en
   cours**, à l'oscilloscope : OE sans aucun creux, aucune impulsion en sortie du PCA9685 des roues.
3. **Pile M + L + P sur table**, sans moteurs, chaîne armée : débrancher chaque nappe et
   constater ce qui est VRAIMENT attendu (corrigé le 22/11, I5 : « OE haut » était faux pour la
   nappe Sécurité↔Moteurs) :
   - nappe Puissance↔Sécurité : la sortie relais (J43) retombe ; Moteurs perd aussi son +5V ;
   - nappe Sécurité↔Moteurs : Moteurs n'a plus de +5V, **OE est à 0 V, pas haut** (R10 n'est
     plus alimentée), les PCA9685 sont éteints. Constater : aucune impulsion sur les sorties PWM
     du PCA9685 des roues (oscilloscope) ; côté Pi, écritures I²C en échec, battement arrêté,
     **RUN_SENSE retombe** en moins de 250 ms ; nappe rebranchée, RUN reste bas jusqu'au
     réarmement. À refaire à l'étape 4 avec les SmartDrive40 branchés : leurs entrées peuvent
     alimenter le PCA9685 « à rebours » — si ses sorties battent, défaut à traiter avant le sol ;
   - fil OE seul coupé, ou verrou tombé (Q1 ouvert), Moteurs alimentée : OE haut (≈ 4,5 V).
4. **Sur le robot, roues hors sol, protocole caméra** (règle du projet, non négociable) :
   forward, e-stop, kill de la chaîne, **et débrancher chaque nappe en plein mouvement**.
5. Sol : seulement après 4, et après le test scénique (priorité 1 de `chantiers.md`).

On garde l'ancienne carte montée et fonctionnelle tant que 4 n'est pas vert : le retour
arrière doit rester un rebranchement.

## 7. Ce que ce plan ne couvre pas

La tenue mécanique dans le robot (hauteurs d'étage jamais mesurées), le bruit audio réel de
`audio-relays` (c'est son objectif n° 1, il ne se vérifie qu'à l'oreille), et la justesse
des schémas eux-mêmes au-delà de la relecture.
