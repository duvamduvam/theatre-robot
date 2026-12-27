# Monde `nantes` : l'île de Nantes à l'échelle 1

Des Nefs à la grue Titan grise, 1 154 m, aux vraies positions. L'ancien monde `chantiers` (160 m, décor stylisé)
reste celui des épreuves automatiques.

## S'en servir

```
machines/sim/seance-chantiers.sh --monde nantes --depart anneaux      # séance
cd machines/sim && HEADLESS=true WORLD=nantes DEPART=anneaux docker compose up -d
```

Départs (`worlds/nantes.departs.yaml`) : `nefs` (défaut), `elephant`, `mail`, `grue_jaune`, `anneaux`,
`hangar_bananes`, `titan_grise`. Un nom inconnu est refusé, avec la liste. La route reprend devant Didier.

## Le régénérer

Tout est GÉNÉRÉ (`worlds/nantes.*`, `models/nantes/`, `didier_rehearsal/config/nantes*.yaml`) : ne rien éditer à la main.

```
python3 -m venv /tmp/v && /tmp/v/bin/pip install numpy scipy pillow shapely mapbox_earcut pyyaml
/tmp/v/bin/python telecharge.py <sources>             # 20 s
/tmp/v/bin/python gen.py <sources>                    # 47 s ; avec --geometrie (sol déjà peint) : 10 s
python3 ../../../didier_rehearsal/tools/compute_tours.py ../../worlds/nantes.sdf \
    ../../../didier_rehearsal/config/nantes.yaml > ../../../didier_rehearsal/config/nantes_tours.yaml
```

| Fichier | Rôle |
|---|---|
| `telecharge.py` | télécharge les données ouvertes |
| `gen.py`, `maillage.py`, `textures.py` | le monde : sol, bâtiments, monuments, arbres, eau |
| `objets.py` | les objets du jeu : textes et collisions repris de `chantiers`, posés à une place libre du parcours |
| `formes.py` | leur dessin (`models/nantes/objets/`, 1 s) ; `rails` garde ses formes simples |
| `didier.py` | Didier d'après ses photos (`models/didier/`, 1 s), option `maillages:=true` de l'URDF, mise par le launch pour `nantes` seul |
| `matieres.py` | leurs matières : bois, tôle larmée, affiches |
| `photos.py`, `planche.py` | photos du monde sans Didier, pour juger le rendu |

## Ce qui est vrai, ce qui est inventé

Vrais : tracé, sol (photo aérienne), emprise et hauteur des bâtiments, position des arbres et des monuments.
Inventés : façades des immeubles, détail des monuments (modelés d'après photos), petits objets du jeu.
Didier : proportions et pièces d'après ses photos ; l'arrière est supposé. À sa taille réelle (T206) : caisse,
torse, épaules et arceau mesurés ; tête, yeux, bras et roues lus sur photo.
Absent : la cale de lancement, faute d'équivalent sur ce tracé. La Loire n'a pas de reflets.

## Crédits (à garder)

- IGN : BD ORTHO, BD TOPO, LiDAR HD, Licence Ouverte Etalab 2.0.
- © les contributeurs d'OpenStreetMap, licence ODbL.
- ambientCG : textures, CC0.
- Panoramax : photos au sol consultées, aucune recopiée.
