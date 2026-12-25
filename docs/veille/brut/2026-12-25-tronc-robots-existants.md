# Collecte : articulation du torse ou de la taille sur des robots expressifs

Toutes les pages ont été consultées le 25/12/2026.

## Couverture

- **Budget** : le mandat dépassait le plafond de 12 pages. J'ai fait 12 lectures, dont 3 échecs et 1 simple redirection, plus des recherches.
- **Marques** :
  - **LU** : page ouverte. Le texte m'arrive par un outil d'extraction, donc revérifier mot à mot avant de citer. Exceptions lues directement : le PDF du DLR et la page de dépannage Reachy Mini.
  - **(extrait)** : résumé du moteur de recherche, page non ouverte.
- **Échecs** :
  - [CMU, torse « Tom »](https://www.etc.cmu.edu/projects/miracle-workshop-2/index.php/overview/mechanical) : erreur 404.
  - [PDF de l'article sur Pepper](https://scispace.com/pdf/a-mass-produced-sociable-humanoid-robot-pepper-the-first-1xtcj1ylha.pdf) : contenu vide, après redirection depuis typeset.io.
  - [PDF ELEGNT](https://arxiv.org/pdf/2501.12493) : trop gros pour être chargé.
- **Non trouvé** : mécanisme ou tenue dans le temps pour Disney A1000, La Machine / Royal de Luxe, Navel, Moxie, K-Scale K-Bot, Booster K1, mascottes robotisées.
- **Non couvert** : mécanisme de taille de Berkeley Humanoid Lite, Creature Technology, nouveautés depuis 2025 sur Keepon, Blossom, Quori et BDX.
- **Ta cible (10 à 20 kg, environ 120 °/s)** : je n'ai trouvé aucun robot de spectacle documenté dans ce cas.

## Sources lues

### 1. Torse DLR (le plus proche par la masse)
[PDF](https://elib.dlr.de/139155/1/main_torso_impact_gravcomp.pdf), article de recherche, LU (8 pages). Année non imprimée ; il cite des travaux de 2019.

- **Axes** : flexion avant et latérale en parallèle, plus une rotation en série (3 au cahier des charges, 2 réalisés et testés).
- **Mécanisme** : cardan sur roulements à rouleaux coniques, 3 câbles acier de 3 mm tirés par 3 moteurs, et **un seul ressort de compression** (61,18 N/mm) qui compense la gravité sur les deux axes.
- **Actionneurs** : moteurs ILM70x18, réducteurs Harmonic Drive 1:100, poulies de 50 mm de rayon.
- **Protection** : limiteur de couple mécanique à billes (R+W SLN) sur chaque sortie. Il se réenclenche seul après chaque 30° de course libre.
- **Amplitude visée** : flexion −83° / +25,6°, latérale ±33,4°.
- **Masse** : 40 kg maximum au cahier des charges ; 29 kg pour l'essai de compensation ; 36 kg pour l'essai dynamique.
- **Couples calculés** : jusqu'à 228,8 Nm en flexion et 163,5 Nm en latéral.
- **Dynamique testée** : 1,5 Hz, amplitude latérale 3,5° ; 5,5° atteints à vitesse maximale.
- **Chocs** : 6 kg lâchés de 0,3 m sur l'épaule, limiteur réglé à 65 Nm, déclenchement à 69,8 Nm. Réglage final retenu : 135 Nm.
- **Simplicité** : les auteurs le disent « easier to handle, easier to build and less prone to failure » que les torses musculo-squelettiques.
- **Architectures comparées** : moteurs dans les articulations, 4 vérins en parallèle, 4 moteurs à câbles, et la solution retenue.
- **Limite** : les essais de fatigue sont annoncés comme travaux futurs.

### 2. ToddlerBot
[arXiv 2502.00893v4](https://arxiv.org/html/2502.00893v4), article des concepteurs, LU.

- **Taille** : 2 axes, **lacet et roulis** (pas de tangage cité pour la taille).
- **Mécanisme** : différentiel à engrenages coniques imprimés, deux moteurs qui contribuent au couple sur chaque axe.
- **Moteurs** : 2 Dynamixel XC330-T288 (1,0 Nm de blocage). Un seul ne suffit pas à porter le haut du corps.
- **Jeu** : « minimal » avec des tolérances réglées finement ; environ 0,25° par moteur.
- **Robot entier** : 0,56 m et 3,4 kg.
- **Robustesse** : jusqu'à 7 chutes avant casse ; réparation en 21 min d'impression et 14 min de montage. Les pièces imprimées cassent plus volontiers au choc que le métal.
- **Cou** : tangage par biellettes parallèles, débattement généralement inférieur à 160°.

### 3. Olaf (Disney, 2025)
[arXiv 2512.16705v1](https://arxiv.org/html/2512.16705v1), LU. Une v2 existe, non lue.

- **Robot** : 88,7 cm, 14,9 kg, 25 degrés de liberté.
- **Torse ou taille** : aucune articulation décrite.
- **Cou** : 3 axes, mécanisme non détaillé.
- **Déport** : bras en 5 barres sphériques avec actionneurs dans le torse.
- **Échauffement** : surchauffes fréquentes du cou (grosse tête, petits actionneurs) au début ; 100 °C en 40 s sur le tangage du cou dans l'essai sans récompense thermique.
- **Chocs** : bras, nez, sourcils et cheveux tenus par aimants pour se détacher.

### 4. Pollen, Orbita (cou, poignets, épaules, coudes ; pas la taille)
[Documentation officielle](https://docs.pollen-robotics.com/hardware-guide/specifications/motors-actuators/), LU.

| | Orbita 3D | Orbita 2D |
|---|---|---|
| Mécanisme | 3 axes concentriques, parallèle | différentiel parallèle |
| Moteurs | 3 de 40 W | 2 de 60 W |
| Couple nominal / max | 3 / 15 Nm (lacet) | 12 / 16,5 Nm |
| Vitesse nominale / max | 50 / 70 tr/min | 50 / 70 tr/min |
| Débattement | tangage et roulis ±45° | rotation sans butée interne |
| Jeu nominal / max | 0,5° / 1° | 0,5° / 1° |
| Masse propre | 950 g | 1,9 kg |
| Charge | 3 kg, 5 kg max, à 10 cm | graphique seulement |

Aucune donnée de durée de vie.

### 5. Reachy Mini (tête sur plateforme de Stewart)
[Dépannage officiel](https://huggingface.co/docs/reachy_mini/troubleshooting), LU.

- **Usure** : grincements et poussière noire aux rotules des biellettes, qualifiés d'usure normale ; nettoyage et graissage.
- **Moteurs** : erreurs de surcharge et mise en protection thermique mentionnées.
- **Jeu** : les antennes (pas la tête) oscillent à la verticale à cause du jeu ; correction par un décalage d'environ 10°.
- **Limites** : tête en tangage et roulis ±40°.
- **Lot défectueux** : un lot de Dynamixel, surtout le moteur 4, est signalé par le [miroir Seeed](https://wiki.seeedstudio.com/reachymini_troubleshooting_motors_diagnosis/) (extrait, non daté).

### 6. Jibo
[IEEE Spectrum](https://spectrum.ieee.org/jibo-is-as-good-as-social-robots-get-but-is-that-good-enough), presse, LU.

- **Mécanisme** : 3 segments à joints inclinés, 3 moteurs CC à courroies, rotation continue, câblage par le centre.
- **Non donné** : angles d'inclinaison, masse, fiabilité.

### 7. InMoov (torse imprimé amateur)
[Fil du groupe InMoov du 13/07/2025](https://groups.google.com/g/inmoov/c/K5eXRyfQrrg), forum, LU.

- Un constructeur a cassé deux servos en forçant les vis sans fin dans leurs logements, et n'obtient que 85° au lieu de 90°.
- Gael Langevin (créateur) attribue cela à des vis sans fin trop serrées : rodage au dentifrice (PLA) ou à l'abrasif fin (ABS), impression sans supports.
- (extrait) Le ventre médian utilise [2 servos HS-805BB synchronisés](https://inmoov.fr/shoulder-and-torso/) ; l'attribution de ce détail à cette URL précise n'est pas vérifiée.
- (extrait) Un autre constructeur signale une [inclinaison qui dérive quand un bras bouge](https://groups.google.com/g/inmoov/c/zQN8ygOEiyA), corrigée par une centrale inertielle ; URL probable, non vérifiée.

### 8. Comparatif humanoïdes (tiers)
[humanoid.guide](https://humanoid.guide/waist-neck-joints-humanoid-robots/), LU, édition « August 2026 ».

- Aucune description de mécanisme de taille.
- Selon la page, les fabricants ne publient pas de valeurs nominales par articulation de taille.
- Une taille à 3 axes sur un petit robot peut coûter plus de stabilité qu'elle n'en apporte.

## Données en extrait seulement

- **Unitree R1** : taille à 2 axes en versions standard et EDU, aucune sur le R1 Air ([page officielle](https://www.unitree.com/R1), non ouverte).
- **Unitree G1** : variante à taille verrouillée, roulis et tangage fixes ([description URDF tierce](https://github.com/bastien-muraccioli/g1_description)).
- **Booster T1** : 1 axe (lacet ±58°) ([Génération Robots](https://www.generationrobots.com/blog/en/booster-t1-the-humanoid-development-platform-for-researchers-and-developers/)).
- **Fourier GR-3** : 3 axes ([support Fourier](https://support.fftai.com/en/docs/GR-X-Humanoid-Robot/GR3/GR-3_Introduction/)).
- **Pepper** :
  - Des goupilles libèrent les freins de la hanche et du genou pour la manipulation et le relevage après chute ([support](https://support.aldebaran.com/support/solutions/articles/80000955503-pepper-what-should-you-do-if-pepper-falls-)).
  - Des paliers plastiques équipent presque tous les actionneurs ([IEEE RAM, 09/2018](https://nxtbook.com/nxtbooks/ieee/roboticsautomation_september2018/index.php?startid=43)).
  - Aucune panne de hanche documentée trouvée.
- **Haru** : le prototype à 5 axes a une inclinaison du corps avant/arrière ([IEEE Spectrum](https://spectrum.ieee.org/haru-an-experimental-social-robot-from-honda-research)), mécanisme non décrit. Le [cou souple de 2024](https://www.kth.se/polopoly_fs/1.1498931.1790847554!/2024_AIM_HARU_Neck.pdf) est un continuum imprimé à 2 axes, pas un torse.
- **ELEGNT** : bras 6 axes avec tête lumineuse ([arXiv](https://arxiv.org/abs/2501.12493)) ; servos inconnus.
- **Mirokaï** : aucune articulation de taille listée ; 123 cm, 28 kg ([aiwiki, tiers](https://aiwiki.ai/wiki/enchanted_tools_mirokai)).
- **Ameca** : torse à 3 axes ([aiwiki, tiers](https://aiwiki.ai/wiki/engineered_arts_ameca)), mécanisme non trouvé.
- **Garner Holt** : figures le plus souvent pneumatiques, parfois hydrauliques ou électriques ; manuels de maintenance fournis, aucun nombre de cycles ([FAQ](https://garnerholt.com/ghp-inc/about-us/faq.aspx)).
- **Stuntronics** : moteurs CC électriques, 10 axes, figure acrobatique ([robotsguide](https://robotsguide.com/robots/stuntronics)).
- **La Machine** : vérins hydrauliques ou pneumatiques, pignons et chaînes ; rien de précis sur un buste.

## Contradictions et incertitudes

- **Puissance Orbita** : 40 W (3D) et 60 W (2D) dans la documentation, contre 90 W et 120 W dans les [fiches techniques](https://pollen-robotics.com/wp-content/uploads/2025/02/Reachy2-Dual-arms-Datasheet.pdf) (extrait).
- **Taille du G1** : le comparatif donne 1 axe au modèle de base ; le [dépôt officiel](https://github.com/unitreerobotics/unitree_ros/blob/master/robots/g1_description/README.md) (extrait) liste 3 axes même pour la variante dite verrouillée, qu'une description tierce donne avec roulis et tangage fixes.
- **GR-3** : les extraits mêlent des plages de lacet (±150°) et de tangage (−12° à +30°) sans que je puisse les recouper.
- **DLR** : la légende de la figure 9 parle de mouvement latéral alors que le graphique est annoté sur l'axe de flexion avant.
- **Masse DLR** : 36 kg correspond au haut du corps de l'essai dynamique, à des amplitudes de quelques degrés seulement, pas sur toute la plage.

## Tableau récapitulatif

| Robot | Mécanisme | Axes | Actionneur | Masse portée | Robustesse / simplicité selon la source | Lecture et URL |
|---|---|---|---|---|---|---|
| Torse DLR | cardan, câbles, 1 ressort, limiteurs de couple | 2 + rotation prévue | 3 moteurs + Harmonic Drive | 36 kg | conçu contre les chocs ; fatigue non testée | LU [DLR](https://elib.dlr.de/139155/1/main_torso_impact_gravcomp.pdf) |
| ToddlerBot (taille) | différentiel conique imprimé | lacet, roulis | 2 XC330 | haut d'un robot de 3,4 kg | compact ; 7 chutes avant casse (robot entier) | LU [arXiv](https://arxiv.org/html/2502.00893v4) |
| Olaf | pas de taille décrite ; 5 barres sphériques aux bras | cou 3 | Unitree, Dynamixel | non donnée | surchauffe du cou ; pièces aimantées | LU [arXiv](https://arxiv.org/html/2512.16705v1) |
| Orbita 3D (cou) | parallèle concentrique | 3 | 3 moteurs brushless | 3 à 5 kg à 10 cm | pas de donnée de durée | LU [Pollen](https://docs.pollen-robotics.com/hardware-guide/specifications/motors-actuators/) |
| Reachy Mini (tête) | Stewart | 6 | 6 Dynamixel | non donnée | rotules à regraisser | LU [HF](https://huggingface.co/docs/reachy_mini/troubleshooting) |
| Jibo | 3 segments inclinés, courroies | 3 rotations | 3 moteurs CC | non donnée | fluide et silencieux ; rien sur la durée | LU [Spectrum](https://spectrum.ieee.org/jibo-is-as-good-as-social-robots-get-but-is-that-good-enough) |
| InMoov (ventre) | vis sans fin imprimées, servos | non précisé | HS-805BB (extrait) | non donnée | ajustage délicat, servos cassés au montage | LU [forum](https://groups.google.com/g/inmoov/c/K5eXRyfQrrg) |
| Unitree R1 | non trouvé | 2 | non trouvé | non donnée | non trouvé | (extrait) [Unitree](https://www.unitree.com/R1) |
| Booster T1 | non trouvé | 1 (lacet) | non trouvé | non donnée | non trouvé | (extrait) [GR](https://www.generationrobots.com/blog/en/booster-t1-the-humanoid-development-platform-for-researchers-and-developers/) |
| Pepper | hanche et genou à freins | hanche 2, genou 1 | moteurs à réducteur (non vérifié) | non donnée | goupilles de déblocage ; pannes non trouvées | (extrait) [support](https://support.aldebaran.com/support/solutions/articles/80000955503-pepper-what-should-you-do-if-pepper-falls-) |