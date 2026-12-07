# Étude : conduire et manipuler Didier à l'inclinaison de la main (BNO055 au gant)

Étude du 07/12/2026, née du ticket T49 (employer la centrale 9 DOF). **Deux décisions prises le 07/12 (§10) ; rien de fabriqué ni de codé.**
Question posée : la carte Adafruit BNO055, plaquée sur le gant, peut-elle servir de manette pour
déplacer le robot et le manipuler ?

**Réponse courte : oui pour le capteur, oui sans réserve pour manipuler (tête, regard), oui sous
une condition ferme pour les roues : la main ne commande que tant qu'un contact est TENU.**
Le matériel est en stock ; un essai au banc puis en sim ne coûte rien et tranche mieux que le papier.

## 1. Ce qu'on a déjà

- **Le module** : une Adafruit BNO055 neuve, barrette non soudée (`docs/hardware/inventaire-stock.md`,
  ligne c0258). Cartes RP2040 miniatures en stock aussi (XIAO RP2040, RP2040-One).
- **Un précédent** : l'ancien gant avait un mode « inclino ». Son dernier firmware
  (`legacy/dadou_control_ros/controller/circuit_py/code.py`) lisait en réalité un accéléromètre
  LSM303 ; la BNO055 y est commentée, et sa classe l'ouvrait à l'adresse 0x18, qui est celle du
  LSM303. Rien ne prouve que la BNO055 ait un jour tourné au gant. Le chemin `inclino` côté robot
  a été retiré de `main` avec l'ancienne chaîne des roues : il n'y a rien à réveiller, tout est à
  écrire dans la chaîne neuve.
- **La chaîne neuve** (spec L4) : un « manche » armé publie un Twist sur `cmd_vel_remote` à 20 Hz,
  plafond 0,25 m/s réglé dans `machines/telecommande/telecommande.yaml`, deadman de 400 ms,
  liaison lue sur `roues/battement`. Deux modèles de manche existent : `boitier` et `faders`.
- **L'état du gant** : en panne (T52 faux contact, T53 touches muettes) ; les boutons partent vers
  une bague du commerce, la conduite vers un joystick fait maison (étude
  `gant-boutons-au-doigt.md`, branche `l4d1c-4`).

## 2. Le capteur : ce qui est lu, ce qui ne l'est pas

Relevé web du 07/12 (agent chercheur-web). La fiche Bosch et les pages produit Adafruit du BNO055
n'ont pas pu être ouvertes ; ce qui en dépend est marqué **non lu**.

| Point | Valeur | Source |
|---|---|---|
| Alimentation | VIN 3,3 à 5 V ; SDA/SCL tolèrent 3 V ou 5 V, pull-up 10 k sur la carte | guide Adafruit, lu |
| Cadence | orientation (Euler, quaternion), gravité, gyro, accéléro : 100 Hz | guide Adafruit, lu |
| Adresse I2C | 0x28 ou 0x29 (broche ADR) | sérigraphie du module en stock |
| Calibration | perdue à chaque coupure (pas de mémoire) ; statuts 0 à 3 ; le cap saute quand le statut système passe de 0 à 1 | guide Adafruit, lu |
| I2C | « viole le protocole dans certains cas » ; **RP2040 cité parmi les cartes fiables** ; Raspberry Pi : I2C à ralentir | guide Adafruit, lu |
| I2C sur Pico hors CircuitPython | échecs rapportés sous MicroPython et Arduino, diagnostic contesté | forums, résumés non lus en page |
| Statut | « Active » chez DigiKey pour la carte Adafruit ; la puce seule est donnée « pas pour les nouveaux designs », Bosch ne publie pas d'avis d'arrêt | DigiKey lu ; forum Bosch, résumé |
| Prix si on en rachète une | 37,24 € TTC à l'unité, 1 405 en stock (DigiKey FR, réf. 2472) | lu le 07/12 |
| Dimensions, masse, consommation, précision, dérive du cap sans magnétomètre | **non lus** | à mesurer sur la carte |
| Retours d'expérience de gants à BNO055 | **rien trouvé** | |

Remplaçant souvent cité, le BNO085 (29,50 $ chez Adafruit, lu) : il n'apporte rien ici tant qu'on
n'utilise pas le cap. Aucun achat à prévoir.

## 3. Ce que la physique permet

Une centrale posée sur la main sait trois choses, de qualité très inégale :

1. **Pencher en avant ou en arrière, pencher sur le côté** : ces deux angles se lisent par rapport
   à la gravité. Ils ne dérivent pas, ne demandent pas de magnétomètre et ne changent pas quand
   David tourne sur lui-même. C'est le seul signal digne des roues.
2. **Tourner à plat (le cap)** : sans magnétomètre il dérive, avec magnétomètre il saute (lu au
   guide) et il se dérègle près de l'acier, des moteurs et des haut-parleurs. **Jamais pour les
   roues.** Utilisable en relatif sur un geste de quelques secondes (tourner la tête de Didier).
3. **Les secousses** (accélérations) : inutilisables pour conduire, à filtrer.

Conséquences de conception (de mémoire de la fiche, à confirmer au banc, lot G0) :

- mode de fusion sans magnétomètre (IMU) : aucune danse de calibration en 8, aucun saut de cap ;
- lire le **vecteur gravité** (ou le quaternion), pas les angles d'Euler, mal définis près de la
  verticale ;
- la commande est l'**écart** entre la pose de la main à l'instant où le contact est pris et la
  pose courante : aucun « centre » absolu à retrouver à l'aveugle.

Ordres de grandeur du poignet : une quarantaine de degrés confortables dans chaque sens. Proposition
de départ, à régler au banc : zone morte ±8°, pleine vitesse à ±30°, courbe douce près du centre.

## 4. Le point dur : une main n'a pas de ressort

Un manche lâché revient au centre et le robot s'arrête. Une main lâchée continue de vivre : elle
montre, elle salue, elle rattrape un chapeau, elle pend le long du corps en marchant (une main qui
balance fait des dizaines de degrés). David joue avec ses mains, dans la rue, au milieu des gens.

Trois façons de dire « maintenant la main conduit » :

| Façon | Ce qui se passe si David oublie ou gesticule | Avis |
|---|---|---|
| Armer sur l'écran, comme les faders | chaque geste d'acteur déplace 40 kg de robot dans le public | **non** |
| Bascule (un appui met, un appui retire) | pareil, dès que la bascule est oubliée | **non** |
| **Contact tenu** : pouce pincé sur l'index = la main conduit ; relâché = Twist nul immédiat | rien : lâcher est le geste naturel de tout imprévu | **la seule sûre** |

Il faut le dire nettement : le contact tenu est une forme d'homme-mort, et l'homme-mort a été
écarté le 29/11 (« je ne vais pas appuyer en permanence sur un bouton »). L'objection portait sur
un bouton serré pendant toute la conduite au manche. Ici le pincement EST le geste de conduite,
il ne s'ajoute à rien, et il règle deux gênes relevées à l'essai E2 (T50) : plus d'armement à
l'écran, plus de désarmement au bout de 10 s au centre. Mais c'est bien une décision à reprendre,
et **sans contact tenu, cette étude recommande de ne pas brancher la main sur les roues**.

Le contact se fait par pastilles conductrices pouce-index (piste déjà relevée dans l'étude des
boutons au doigt) ou par un bouton de la bague. Il doit être lu par la même carte que la centrale,
dans la même trame : un contact qui voyagerait par une autre liaison (radio de la bague) pourrait
arriver en retard sur l'inclinaison.

## 5. Pannes à couvrir avant toute roue

| Panne | Effet sans garde | Garde |
|---|---|---|
| Centrale figée (bus I2C bloqué, valeurs qui ne bougent plus) | dernière inclinaison rejouée sans fin | la trame porte le compteur d'échantillons du capteur ; l'hôte désarme si le compteur ou le bruit du gyro ne bougent plus (un capteur vivant n'est jamais parfaitement immobile) |
| Faux contact du câble (panne vécue : T52) | trames perdues ou redémarrage | numéro de séquence et CRC comme la trame `G` actuelle ; silence > 300 ms = désarmement ; le deadman de 400 ms couvre la suite |
| Contact tenu collé (pastilles en court-circuit, sueur) | conduite permanente | refus de prendre le contact s'il est déjà fermé au démarrage ; durée maximale d'une prise ; STOP de l'écran et de la bague inchangés |
| Capteur redémarré en cours de jeu | repère de gravité faux | statut de calibration dans la trame ; pas de prise de contact tant qu'il n'est pas bon |
| Main qui tremble ou marche | à-coups | filtre passe-bas et limite d'accélération côté hôte, avant le plafond |
| Chute de David | main dans n'importe quelle pose | le contact se relâche ; à défaut, inclinaison hors plage (> 60°) = arrêt |

Rien de tout cela ne remplace la chaîne existante (plafond, deadman, battement, corps sûr hors
conduite manuelle) : le gant devient un troisième modèle de manche, soumis aux mêmes règles.

## 6. Mécanique et câblage

La panne du gant actuel vient des jonctions entre le rigide et le tissu. Donc :

- centrale et carte RP2040 **sur une même plaque rigide** au dos de la main (I2C de 2 cm, quatre
  fils soudés, pas de fil qui travaille) ;
- un seul câble USB vers la télécommande, avec anti-traction ;
- le contact pouce-index : deux fils seulement vers les doigts, chacun sur sa broche ;
- le vibreur de l'ancien gant (`atelier/firmware/gant/ancien/vibrator.py`) mérite d'être gardé :
  une impulsion à la prise du contact et à la sortie de la zone morte remplace le « cran » qu'une
  main n'a pas.

## 7. Manipuler : le meilleur usage, et le moins risqué

La main qui oriente la **tête** de Didier (tourner à plat = tête à gauche ou à droite, pencher =
tête qui se lève ou se baisse) est une marionnette directe. Aucune roue, aucun risque, un vrai
gain de jeu. Le cap relatif suffit : pris à zéro à chaque contact, il n'a pas le temps de dériver
sur un geste de dix secondes (dérive à mesurer en G0). Le regard automatique reprend la main au
relâchement, par l'arbitrage des actionneurs déjà en place.

## 8. Face au joystick fait maison (T49)

| | Joystick au pouce | Inclinaison de la main |
|---|---|---|
| Retour au centre | ressort, immédiat | aucun : contact tenu obligatoire |
| Précision | bonne, connue | bonne en statique, à mesurer en marchant |
| Discrétion | un boîtier dans la main | rien dans la main, mais le geste se voit |
| Main libre pour jouer | non | oui, dès que le contact est relâché |
| Fabrication | boîtier à dessiner et imprimer | une plaque, quatre soudures |
| Manipuler la tête | possible, peu naturel | naturel |

Les deux ne s'excluent pas : même trame, même règle d'armement, deux valeurs de `manche.modele`.
Avis : **ne pas choisir sur le papier.** L'essai de la main coûte une soirée d'atelier et rien en
achat ; le joystick reste le choix de sûreté pour les roues, la main a toutes ses chances pour la
tête et peut-être pour la conduite.

## 9. Lots proposés

Ce sont des nouveautés sur la version migrée : elles passent après la sécurité et S4, sauf G0 qui
est un essai d'établi sans robot.

| Lot | Contenu | Risque roues | Ce qu'il tranche |
|---|---|---|---|
| **G0, banc** | souder la barrette, plaque centrale + RP2040, firmware CircuitPython qui sort gravité, compteur et calibration ; mesures : bus stable une heure, bruit au repos, angles en marchant main pendante puis main tenue, dérive du cap sans magnétomètre sur une minute, amplitude confortable | aucun | si le capteur tient ses promesses sur une main qui marche |
| **G1, sim** | trame `I` dans `telecommande_core` (protocole gravé par test), tête à la main, puis modèle de manche `inclinaison` en simulation seulement | aucun (sim) | si David aime conduire ainsi, et les réglages |
| **G2, vraies roues** | décision écrite sur le contact tenu, amendement de la spec L4, relecture adverse, protocole caméra roues hors sol | **oui** | la mise en service |

## 10. Décidé le 07/12

1. **Le contact tenu est retenu** pour ce mode de conduite : pouce pincé sur l'index = la main
   conduit, la pose à l'instant du pincement fait le centre, relâcher = arrêt. La décision du
   29/11 (pas d'homme-mort, armement à l'écran) reste celle des modèles `boitier` et `faders`.
2. **« Manipuler » = tout bouger, roues comprises** (tête, regard, bras, buste, roues). Une main
   ne donne que deux ou trois axes à la fois : il faut donc choisir l'organe commandé. Piste à
   essayer en G1 : un pincement par organe (pouce-index pour les roues, pouce-majeur pour la tête),
   chacun lu sur sa broche, dans la même trame que la centrale.

Reste à faire avant toute roue réelle : l'amendement de la spec L4 et la relecture adverse du lot G2.
