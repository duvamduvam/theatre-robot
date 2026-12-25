# Collecte actionneurs, lectures du 25/12/2026

## 1. Couvert et non couvert

La collecte est **partielle** : le mandat dépasse largement le plafond de 12 pages.

- **Pages** : 18 tentatives de lecture, dont 9 avec du contenu, 1 vide (Seeed) et 8 refusées (HTTP 429), surtout sur OpenELAB. Environ 25 recherches en plus.
- **Marquage** : **(lu)** = lu sur la page ; **(extrait)** = vu seulement dans un résumé de résultats de recherche, donc à vérifier avant usage. L'attribution d'un extrait à une URL précise peut être incertaine.
- **Lecture** : même les pages « lues » passent par un outil qui les résume avec un petit modèle. Un chiffre décisif se revérifie à l'œil.
- **Prix OpenELAB** : aucun n'a pu être lu sur la page, tous sont en (extrait).
- **Non couvert** :
  - moteurs : Damiao J4310, J4340, J6006, J8006, J10010 ; AK60-6, AK80-64 ; RMD-X6 ; Encos, HighTorque, LK Tech, CyberGear ;
  - servos : Feetech HLS3625/3930/3935 et SM85 ; Dynamixel P/Y ; prix du XH540 ;
  - divers : moteus, exemple chiffré de moteur plat avec courroie.
- **Vitesse à vide en 24 V** : lue seulement pour l'AK70-10 et le RSBL120-24.
- **Pays d'expédition** : lu nulle part.

## 2. Tableau de synthèse

| Actionneur | Nominal / crête N·m | Vitesse à vide | Masse | Frein | Bruit | Prix + URL | Fiabilité |
|---|---|---|---|---|---|---|---|
| RobStride 02 | 7 / 17 (lu) | 410 tr/min à 48 V ; 24 V non lu | 380 g | non mentionné | non lu | 21,51 à 164,95 € selon variante (extrait), [collection](https://openelab.io/collections/robstride) | non trouvé |
| RobStride 03 | 21 / 60 (lu) | 195 tr/min à 48 V | 900 g | non mentionné | non lu | 245,95 € TTC sans carte debug (extrait), [fiche](https://openelab.io/products/robstride03-qdd-60n-m-integrated-joint-motor-module) | non trouvé |
| RobStride 06 | 11 / 36 (lu) | 480 tr/min à 48 V | 621 g | non mentionné | non lu | jusqu'à 230,95 € ou 189,95 € selon l'instantané (extrait), [collection](https://openelab.io/collections/robstride) | non trouvé |
| Unitree GO-M8010-6 | couple non relu | non lu | environ 530 g (extrait) | non lu | non trouvé | 294,95 €, **épuisé** (extrait), [fiche](https://openelab.io/products/unitree-go-m8010-6-high-torque-foc-four-legged-robot-joint-micro-micromotor) | non trouvé |
| Damiao J8009P-2EC | crête 40 (extrait) ; nominal non lu | non lu | 1,00 kg (lu, nette ou colis non précisé) | non mentionné | non trouvé | 413,00 $ (lu), [Foxtech](https://store.foxtech.com/dm-j8009p-2ec-mit-driven-brushless-servo-joint-motor-with-dual-encoders-for-robotic-arms-actuator-for-robot) | non trouvé |
| CubeMars AK70-10 KV100 | 8,3 / 24,8 (lu) | 240 à 24 V, 480 à 48 V | 621 g | non mentionné | 58 dB à 65 cm | 398,90 $ (lu), [CubeMars](https://www.cubemars.com/product/ak70-10-kv100-robotic-actuator.html) | non trouvé |
| CubeMars AK80-9 V3.0 | 9 / 22 (lu) | 570 tr/min à 48 V | non lue | non mentionné | 60 dB à 65 cm | 655,79 € (lu), [RobotShop EU](https://eu.robotshop.com/products/cubemars-ak80-9-v30-kv100-ak-series-robotic-actuator) | non trouvé |
| SteadyWin GIM8108-8 | 7,5 / 22 (extrait) | non lu | 375 g (titre) | non lu | non trouvé | 115,95 € (extrait), [OpenELAB](https://openelab.com/products/steadywin-gim8108-8-gearmotor-robotics) | non trouvé |
| MyActuator X10-P7-40 | non lu | non lu | non lue | sans frein (extrait) | non trouvé | 765,14 € TTC (extrait), [RobotShop](https://eu.robotshop.com/products/myactuator-rmd-x-series-bldc-can-actuator-rmd-x10-p7-40-c-n) | non trouvé |
| Dynamixel XM540-W270-T | calage 10,6 à 12 V ; continu non indiqué | 30 tr/min | 165 g | non mentionné | non lu | 489,96 € TTC, dispo février 2027 (lu), [Génération Robots](https://www.generationrobots.com/en/403368-dynamixel-xm540-w270-t-servo-motor.html) | non trouvé |
| Waveshare RSBL120-24 | calage 120 kg·cm ; nominal non indiqué | 50 tr/min à 24 V | 485 g | non mentionné | non lu | 215,99 $ (lu), [Waveshare](https://www.waveshare.com/product/robotics/rsbl120-24.htm) | aucun avis |

## 3. Données par sujet et par source

### Moteurs intégrés

**RobStride**, tableau lu sur un [billet du revendeur OpenELAB](https://openelab.io/blogs/learn/robstride-joint-torque-thermal-sizing-can-setup) (ni fiche constructeur, ni mesure). Le couple nominal est donné à un point de test et n'est pas garanti en continu.

| Modèle | Nominal / crête N·m | Tension nominale (plage) | Vide | Masse | Réduction |
|---|---|---|---|---|---|
| RS05 | 1,8 / 5,5 | 48 V (15-60) | 480 tr/min | 191 g | 7,75 |
| EduLite 05 | 1,8 / 6 | 48 V (15-60) | 430 | 242 g | 9 |
| RS00 | 5 / 14 | 48 V (24-60) | 315 | 310 g | 10 |
| RS01 | 7 / 17 | 36 V (24-48) | 315 | 380 g | 7,75 |
| RS02 | 7 / 17 | 48 V (24-60) | 410 | 380 g | 7,75 |
| RS02-IP67 | 7 / 17 | 48 V (24-60) | 410 | 490 g | 7,75 |
| RS06 | 11 / 36 | 48 V (15-60) | 480 | 621 g | 9 |
| « 10P » | 14 / 42 | 48 V (15-60) | 125 | 460 g | 25 |
| RS03 | 21 / 60 | 48 V (15-60) | 195 | 900 g | 9 |
| RS04 | 35-40 / 120 (nominal selon le dissipateur) | 48 V (15-60) | 200 | 1 420 g | 9 |

- EduLite 05 : 69,95 €, 79,95 € ou 93,45 € selon l'instantané (extrait), [fiche](https://openelab.io/products/robstride-edulite-05-youth-edition).

**Évolution depuis le relevé du 25/10**

| Modèle | 25/10 | 25/12 |
|---|---|---|
| GO-M8010-6 | 313,95 € | 294,95 €, épuisé (extrait). Aussi 280 $ en rupture chez [AIFitLab](https://aifitlab.com/products/unitree-go-m8010-6-motor) (extrait) |
| J8009P | 450,40 € | 422,95 à 428,95 €, prix barré 582,75 € (extrait, [sélecteur OpenELAB](https://openelab.io/collections/motor-guide-joint-actuators?page=4)). Aussi 395 $, pilote V3 en attente, chez [AIFitLab](https://aifitlab.com/collections/damiao/products/damiao-dm-j8009p-2ec-servo-motor) (extrait) |
| AK80-9 | 55 dB à 65 cm | 60 dB à 65 cm, 655,79 € |
| RS02, RS03 | couples 6/17 et 20/60 | 7/17 et 21/60 selon le billet OpenELAB |

**MyActuator**, tous en (extrait) :
- X8-P20-120-E : [709,50 €](https://eu.robotshop.com/de/products/myactuator-rmd-x-series-bldc-actuator-201-planetary-reduction-ethercat-communication-120-nm-peak-torque), bus EtherCAT et non CAN.
- X8-P9-25 : [459,83 € TTC](https://eu.robotshop.com/nl/products/my-actuator-rmd-x8-pro-v2-can-bus-bldc-actuator-w-19-reduction-mc-x-300-o-driver).
- X8-P9-32-R : [916 € sur la fiche](https://eu.robotshop.com/products/myactuator-rmd-x8-p9-32-r), 891 € sur la collection.
- Variantes avec frein : « prix sur demande » chez [MyBotShop](https://www.mybotshop.de/MYACTUATOR_EN?ed=1).

**GIM8115-6** : 155 $ en attente chez Robotics Center, 200,95 à 307,95 € au [sélecteur OpenELAB](https://openelab.io/collections/motor-guide-joint-actuators?page=3) (extrait).

### Bruit

- [humanoid.guide](https://humanoid.guide/humanoid-joint-acoustic-noise/) (lu, article tiers ; conditions différentes, chiffres déclarés non comparables par l'article lui-même) :
  - planétaires Neugart PSN, catalogue : 57 à 68 dB(A) ;
  - réducteur harmonique SureGear : moins de 67 dB(A) ;
  - réducteur à traction Archimedes (essai du fabricant) : moins de 50 dB, minimum sous 37 dB ;
  - l'article ne couvre ni cycloïdal, ni courroie, ni cabestan.
- CubeMars AKE40-6 et AKE50-8 : [65 dB à 65 cm](https://www.cubemars.com/product/ake40-6-kv90-quasi-direct-drive-actuator.html) (extrait, déclaration fabricant).
- [Hackaday, 01/08/2026](https://hackaday.com/2026/08/01/testing-a-3d-printed-cycloidal-gearbox-design/) (lu) : un cycloïdal imprimé sur moteur pas à pas est moins bruyant qu'un planétaire imprimé. Jugement qualitatif, sans dB.
- Aucune mesure indépendante en dB trouvée pour RobStride, Damiao, Unitree, SteadyWin ou MyActuator. Aucune comparaison courroie contre planétaire trouvée.

### Cabestan (tout en extrait)

- [Banc PLA 8,55:1 avec ODrive](https://github.com/jshet/Capstan-Drive) : aucune donnée d'usure.
- [Forte, arXiv 2507.15693](https://arxiv.org/html/2507.15693v1) : cabestans à câble acier, courroies et structures imprimées ; engrenages conservés au poignet.
- Un rapport Sandia sur [corde synthétique sur poulie](https://www.osti.gov/biblio/1340266) (URL probable) la décrit comme « presque silencieuse ». Ce n'est pas un montage imprimé.
- Commentaire de lecteur Hackaday : fluage du plastique sous charge, surtout à chaud (anecdotique).
- Non trouvé : mesures de dB, de jeu ou d'endurance sur cabestan imprimé.

### Servos

- **Feetech STS3215** (modèle plus petit que ceux demandés) : [fil sur des pignons arrachés](https://groups.google.com/g/hbrobotics/c/wMPp7it97i4) ; un autre membre estime que l'électronique lâcherait avant les pignons (extrait).
- **STS3250** : 97 $ en attente chez [AIFitLab](https://aifitlab.com/collections/servo-motor/products/feetech-sts3250-servo-motor), 125 $ épuisé chez [rcdrone](https://rcdrone.top/products/feetech-sts3250-servo-motor) (extrait).
- **SM120BL** : pignons acier, jeu 0,8° selon [servodatabase](https://servodatabase.com/servo/feetech/sm120bl) ; 384 $ en attente chez AIFitLab (extrait).
- **ASME-MRB** : 380 kg·cm au démarrage, 340 en maintien, 12-24 V, 0,5 s/60° à 24 V (extrait, page revendeur non identifiée avec certitude). Aucun avis sur le bruit ou la casse.
- **RSBL120-24** (lu) : pignons acier 1:232, 9 à 24 V, 4 A rotor bloqué.

### Freins (tout en extrait)

- ATO, 24 V à manque de courant : [6 Nm 132,87 $](https://ato.com/6-nm-electromagnetic-power-off-brake), [8 Nm 148,76 $](https://www.ato.com/8-nm-electromagnetic-power-off-brake), 12 Nm 148,98 $.
- [MAB SLIM](https://www.mybotshop.de/Electromagnetic-brake-MAB-SLIM) : frein à ressort, 24-48 V, 0,06 à 38 Nm selon modèle, prix non lu.
- Mayr ROBA-servostop Cobot : frein d'articulation à arbre creux, prix non lu.
- Les Warner 24 V vus chez RS serrent sous tension : ils ne tiennent pas à la coupure.
- Ressorts de centrage avec moteur réversible : aucun retour trouvé. Seule donnée utile lue : couple de rétro-entraînement de l'AK70-10, 0,48 Nm.

### CAN et ROS 2 (tout en extrait)

- [RS485 CAN HAT Waveshare](https://www.waveshare.com/product/rs485-can-hat.htm) : 13,99 $, contrôleur MCP2515 sur SPI. Débit de 1 Mbit/s sur Pi 5 non vérifié.
- CANable V2.0 sur [Fruugo](https://www.fruugo.ie/canable-v20-canbus-transceiver-usb-to-protocol-analyzer-adapter-can20-serial-controller/p-419370181) (place de marché) : 16,95 à 30,18 € plus environ 7,40 € de port. L'URL ne correspond pas forcément à chaque prix.
- [candleLight FD Pengutronix](https://wwwlag2.kriton.pengutronix.de/catalogue/candlelightfd_3/) : 46 € HT, 54,74 € TTC, annoncé comme prototype.
- RobStride : [robstride_ros2](https://index.ros.org/r/robstride_ros2/), communautaire, composant ros2_control, version 0.3.0, distribution testée indiquée : Humble. Jazzy non confirmé.
- Damiao : bibliothèque Python [damiao-motor](https://pypi.org/project/damiao-motor/) sur SocketCAN ; aucun paquet ROS 2 trouvé.
- GO-M8010-6 : seulement un ancien paquet ROS Noetic vu ; aucun pilote ROS 2 trouvé.

### Moteurs plats avec réduction maison

Aucun exemple chiffré ni donnée de bruit trouvés pour les moteurs de cardan, 8108/9235 ou de hoverboard avec ODrive, moteus ou SimpleFOC et courroie.

## 4. Contradictions et incertitudes

- **AK80-9** : 55 dB dans ton relevé, 60 dB sur RobotShop EU. La fiche CubeMars de ce modèle n'a pas été relue.
- **J8009P** : Foxtech affiche 413 $ à la lecture, 398 $ dans l'extrait.
- **XM540** : 489,96 € TTC sur la fiche ; l'extrait annonçait aussi un prix remisé de 416,47 € et un délai de 4 semaines, alors que la fiche indique février 2027.
- **Masses RobStride** : d'autres revendeurs donnent 405 g (RS02) et 880 g (RS03), contre 380 et 900 g (extrait).
- **Prix OpenELAB** : les instantanés varient, et les fourchettes de collection (dès 21,51 €) mélangent visiblement moteurs et accessoires.
- **GO-M8010-6** : Robosavvy (UK) l'affiche à 631,58 £ (757,90 £), Desertcart à 360,84 £ (extrait).
- **ASME** : les prix vus (119,87 $ normal, 217 $ « soldé ») sont incohérents.
- **Fiabilité** : aucun retour d'utilisateur trouvé sur les moteurs intégrés. Cela ne vaut pas preuve de fiabilité. Des fils de dépannage AK80-9 et AK70-10 existent sur le [forum MyBotShop](https://forum.mybotshop.de/c/actuators/13), mais seuls les titres ont été vus.
- **Thèse de Politecnico di Torino** signalée par la recherche comme comparant planétaire et cycloïdal en acoustique : les pages consultées portent sur un actionneur de suspension en simulation. Je n'en retiens rien.