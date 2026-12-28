# Plan 3D du nouvel agencement intérieur (21/11)

**Généré** par [`../cablage/agencement_3d.py`](../cablage/agencement_3d.py) : ne pas éditer
`agencement.scad` à la main. Source unique = les points et trajets de
[`../cablage/longueurs.py`](../cablage/longueurs.py) — le dessin montre exactement ce qui a servi
à calculer les longueurs du cahier de câblage.

Ouvrir `agencement.scad` dans OpenSCAD pour tourner autour. En tête de fichier :
`MONTRER_TORSE`, `MONTRER_PORTE` (false par défaut = porte audio ouverte), `EQUIPEMENT_PORTE`
(ce qui est vissé sur la porte), `MONTRER_FILS`, `ZMAX`.
Pas de `difference()` dans le générateur : dans la fenêtre d'OpenSCAD 2021, les faces creusées
perdent couleur et transparence et cachent l'intérieur (vu le 21/11).

| Vue | Ce qu'elle montre |
|---|---|
| `agencement-porte-ouverte.png` | ce qu'on voit porte audio ouverte (sans l'équipement de la porte, parti avec elle) |
| `agencement-arriere-sans-pans.png` | colonnes COL-P et COL-C (rouges, pan diagonal droit), COL-D (bleue, gauche), ceintures, étages, caisse |
| `agencement-cote-droit-sans-pans.png` | les hauteurs : caisse, distribution, étages 320/430, tablette 560, tête |
| `agencement-caisse-vue-de-dessus.png` | l'implantation de la caisse (pack, convertisseurs, SmartDrive, lidar) |

Couleurs des fils : rouge puissance, bleu logique, violet audio, noir masse. Chemins de câbles
(étude intérieur §12.3, codes COL-P, CEINT-B, LIS-G320…) : volumes translucides, rouges à droite
(force et commande), bleus à gauche (données et audio) ; serre-câbles en noir. Les coins des fils sont arrondis au dessin seulement.

**Les fils suivent les chemins nommés** (depuis le 04/12) : la colonne `chemin` du cahier donne
la suite des codes, `longueurs.trace()` en tire le trajet qui sert à la longueur ET au dessin.
Le générateur refuse d'écrire le plan (code de sortie 1) si deux volumes se chevauchent
(appareils et goulottes droites) ou si un fil perce une plaque hors lumière, traverse le volume
central du torse, passe dans l'ouverture de la porte ou traverse un pan hors passe-fil
(`fils_hors_chemins()`).

**Mesuré** (David, 08-21/11) : torse 320 entre pans × 560, étages 320 et 430 (plaques reculées
de 30 le long des pans diagonaux arrière, étude §12.1), caisse 400 × 400 × 150 ouverte sur le torse, penchée (180 du sol devant, 80 derrière, 14,5° ; 28/12), trois roues Ø 230, épaules 480, cou 720, arceau 780, ampli 200, mixette 440
(dans la porte), armement 510, coup-de-poing 520, klaxon 300, roues motrices à l'avant, pack
320 × 82 × 144 debout (28/12), routeur 105 × 45 × 100, SD-150 160 de haut debout.
Fiches : boîte de distribution 126 × 133 × 30, SmartDrive 125 × 107 × 47 avec platine, SD-50 159 × 97 × 38,
SD-150 199 × 110 × 50, chargeur 190 × 95 × 47, VoiceTone 140 × 90 × 60.
**Hypothèses** (≈ dans `TAILLES`, H dans `longueurs.py`) : longueur entre
moteurs, butée du pack, sortie du BMS (tableau en tête de l'étude §12, et §12.14) ; gros HP central et ampli (boîte englobante) ; côté du coup-de-poing ; place de
l'essieu et de la roue arrière ; tête schématique.

## Version FreeCAD, par calques (21/11)

`agencement.FCStd` — généré par [`../cablage/agencement_freecad.py`](../cablage/agencement_freecad.py)
(FreeCAD 1.1.4 sans fenêtre, via [`../cablage/fc_construire.py`](../cablage/fc_construire.py)).
Dans l'arbre : un groupe par calque (01 Caisse … 13 Tête et bras avec les servos, 14 Chemins
de câbles, 15 Connecteurs des cartes, 16 Bornes des appareils, 17 Repères des fils, 20-23 Fils
par famille) ;
sélectionner un groupe puis **Espace** pour l'afficher ou le masquer. Chaque fil porte son repère
du cahier et sa longueur de coupe. Ne pas modifier le fichier à la main : relancer le script.

**Bornes (14/12).** Un fil ne part plus du centre de sa boîte. Sur une carte, il part de son
connecteur, à sa place relevée dans KiCad (rév. C, `CONNECTEURS` de `longueurs.py`), sort à plat
vers le bord le plus proche et contourne la carte : jamais par-dessus les composants.
Orientation des cartes : Sécurité et Moteurs nappe à droite, Puissance tournée de 180° dessus ;
Audio RCA vers la porte (**H**). Ailleurs, il arrive sur une borne de la face tournée vers son
chemin, les bornes côte à côte et chaque « − » à côté de son « + ». La boîte de distribution
montre ses trois pièces : rail 24 V, fusibles amont, étoile de masse.

## Planches de validation (21/12)

`python3 ../cablage/planches_agencement.py [dossier]` régénère le plan puis sort, pour chaque
ensemble (caisse, pack 24 V, convertisseurs, distribution, torse, porte, étages et cartes, Pi,
audio, sécurité, tête, chemins, fils par famille), quatre vues (3/4 avant, 3/4 arrière, dessus,
côté droit) cadrées sur l'ensemble, caisse et torse en fantôme, fond blanc et texte noir.
Sortie par défaut `~/tmp/didier/travaux/planches-agencement/` : `index.html` et `planches.pdf`
(une page par ensemble). Les images ne vont pas dans le dépôt : elles se régénèrent (≈ 5 min).
