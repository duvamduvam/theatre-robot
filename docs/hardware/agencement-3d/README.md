# Plan 3D du nouvel agencement intérieur (21/11)

**Généré** par [`../cablage/agencement_3d.py`](../cablage/agencement_3d.py) : ne pas éditer
`agencement.scad` à la main. Source unique = les points et trajets de
[`../cablage/longueurs.py`](../cablage/longueurs.py) — le dessin montre exactement ce qui a servi
à calculer les longueurs du cahier de câblage.

Ouvrir `agencement.scad` dans OpenSCAD pour tourner autour. En tête de fichier :
`MONTRER_TORSE`, `MONTRER_PORTE` (false par défaut = porte audio ouverte), `MONTRER_FILS`, `ZMAX`.
Pas de `difference()` dans le générateur : dans la fenêtre d'OpenSCAD 2021, les faces creusées
perdent couleur et transparence et cachent l'intérieur (vu le 21/11).

| Vue | Ce qu'elle montre |
|---|---|
| `agencement-porte-ouverte.png` | ce qu'on voit porte audio ouverte |
| `agencement-arriere-sans-pans.png` | colonnes puissance (rouge) et logique (bleue), étages, caisse |
| `agencement-cote-droit-sans-pans.png` | les hauteurs : caisse, distribution, étages 320/430, tablette 560, tête |
| `agencement-caisse-vue-de-dessus.png` | l'implantation de la caisse (pack, convertisseurs, SmartDrive, lidar) |

Couleurs des fils : rouge puissance, bleu logique, violet audio, noir masse.

**Mesuré** (David, 08-21/11) : torse 320 entre pans × 560, étages 320 et 430, caisse
400 × 400 × 150 ouverte sur le torse, épaules 480, cou 720, arceau 780, ampli 200, mixette 440
(dans la porte), armement 510, coup-de-poing 520, klaxon 300, roues motrices à l'avant, pack
280 × 100 × 75, routeur 105 × 45 × 100, SD-150 160 de haut debout.
**Hypothèses** (≈ dans `TAILLES`, H dans `longueurs.py`) : place des appareils dans la caisse
et dans la boîte de distribution, tailles des SD-50, SmartDrive, VoiceTone, BLX4, ampli,
mixette ; côté gauche/droite du coup-de-poing et du klaxon ; roues et tête schématiques.

## Version FreeCAD, par calques (21/11)

`agencement.FCStd` — généré par [`../cablage/agencement_freecad.py`](../cablage/agencement_freecad.py)
(FreeCAD 1.1.4 sans fenêtre, via [`../cablage/fc_construire.py`](../cablage/fc_construire.py)).
Dans l'arbre : un groupe par calque (01 Caisse … 14 Colonnes, 20-23 Fils par famille) ;
sélectionner un groupe puis **Espace** pour l'afficher ou le masquer. Chaque fil porte son repère
du cahier et sa longueur de coupe. Ne pas modifier le fichier à la main : relancer le script.
