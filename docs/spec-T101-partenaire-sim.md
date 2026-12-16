# Spec T101 : le partenaire en sim, « viens par ici »

Décision de David du 14/12 : en sim, un **personnage qui le représente**, déplacé aux flèches du
clavier, dont la position est connue de Didier. « Viens par ici » devient un « aller voir » ce
personnage, comme un objet. Sur le vrai robot (position par la caméra) : plus tard, hors lot.

## 1. Ce qui existe

- La bouche connaît le NOM du partenaire (`CHAT_PARTENAIRE`, prompt système), mais il n'a ni
  position ni ligne dans « ce qui t'entoure » : sur « viens par ici », le LLM invente (`avancer`
  3 m, banc du 09/12).
- `aller_voir` sait aller vers tout objet du tableau `scene/objets` (résolution par nom, position
  lue à la décision, arrêt au bord de l'emprise, lot S4-f).
- Le monde `stage` a un `passant` (cylindre posé par `set_pose`, `passant_sim_node`) ; le monde
  `chantiers` des séances n'a aucun modèle mobile. La page scène n'écoute pas le clavier.

## 2. Principe

```mermaid
flowchart LR
  K[flèches, page scène] -->|sim/partenaire_cmd| N[partenaire_sim_node]
  N -->|set_pose 20 Hz| G[(Gazebo : modèle partenaire)]
  N -->|scene/partenaire, 5 Hz| O[objets_node]
  O -->|scene/objets : un objet de plus| B[bouche, sélecteur, régisseur]
```

1. **Modèle.** Dans `chantiers.sdf` (et `stage.sdf`), un modèle `partenaire` : cylindre statique de
   la taille d'une personne, couleur distincte du passant, posé près du départ de Didier.
2. **Nœud de sim `partenaire_sim_node`** (`didier_sim`, sur le modèle de `passant_sim_node`, même
   refus hors domaine 43). Entrée `sim/partenaire_cmd` : une direction tenue (dx, dy dans le repère
   du monde, chacun -1, 0 ou 1) ; sans message depuis 0,3 s, il s'arrête (touche relâchée ou page
   fermée). Vitesse de marche 1,2 m/s. Il pose le modèle par `set_pose` et publie la position qu'il
   vient de poser sur `scene/partenaire`.
3. **Contrat `scene/partenaire`** (`theatre_contrats`) : `{x, y, repere: "monde", t_ms}`. C'est la
   position du partenaire, d'où qu'elle vienne ; en sim, la vérité terrain. Aucun éditeur hors sim
   dans ce lot.
4. **Tableau.** `objets_node` ajoute UN objet au tableau quand le paramètre `partenaire_nom` est
   renseigné ET qu'une position fraîche (moins de 2 s) est connue : `id` `partenaire`, nom = le
   paramètre, alias « moi », emprise d'une personne (demi-taille 0,25 m), mêmes champs qu'un objet
   de la carte. Position périmée : l'objet sort du tableau. **Paramètre vide par défaut** : sur le
   robot, même si quelqu'un publie sur `scene/partenaire`, rien n'entre dans le tableau. Seul le
   lancement de la sim le renseigne (valeur de `CHAT_PARTENAIRE`, « David » par défaut en sim).
5. **Bouche.** Rien de nouveau dans les outils : le partenaire apparaît dans « ce qui t'entoure »
   comme les autres objets, avec la mention « ton partenaire ». « Viens par ici », « rejoins-moi »,
   « approche » se traduisent par `aller_voir` de cet objet. Si le banc (§4) montre que le LLM ne
   le fait pas, on change ce qu'on lui donne (libellé de la ligne ou description de l'outil),
   jamais un rattrapage par le code.
6. **Flèches.** Page scène : flèches du clavier tenues = direction, envoyée à 10 Hz par le pont web
   sur `sim/partenaire_cmd`, seulement quand la page n'est pas dans un champ de saisie. Le pont
   n'ouvre cette route que si le paramètre de sim est posé (comme `drive_enabled`, faux par
   défaut). Si la page a une vue de dessus, le partenaire y est dessiné et les flèches suivent
   l'orientation de cette vue ; sinon haut = +x du monde, gauche = +y.

## 3. Sécurité et limites

- **Roues.** `aller_voir` n'est pas modifié : même chaîne, mêmes refus, même corps sûr. La
  nouveauté est une CIBLE qui est une personne. Elle n'existe qu'en sim (paramètre vide ailleurs,
  nœud qui refuse hors domaine 43). L'alimenter sur le vrai robot est un autre lot, avec relecture
  adverse avant le terrain.
- La position de la cible est lue à la décision et figée pour le trajet (comportement actuel) :
  si le partenaire bouge pendant que Didier vient, Didier arrive où il était. Accepté pour ce lot.
- Distance d'arrêt : celle d'`aller_voir`, sans changement : `standoff_pour(0,25, garde du corps sûr)`
  = 0,25 + 0,90 + 0,5 = **1,65 m du centre** du partenaire (gravé, `test_director_goto.py`) ; `goto.py`
  arrive à 0,3 m près, donc au pire 1,35 m, au-dessus des 0,8 m demandés. *Corrigé le 15/12 :
  « au bord de l'emprise » était faux, l'emprise du partenaire est un rayon et la garde du corps sûr
  allonge l'arrêt.*
- `test_chantiers_world.py` grave les positions des POI : le partenaire n'est pas un POI, il n'y
  entre pas.

## 4. Lots

- **t-1, sim et tableau.** Modèle, nœud, contrat, paramètre et objet dans `objets_node`, lancement
  de la sim. Tests : logique pure du nœud (arrêt à 0,3 s, vitesse), contrat, tableau (paramètre
  vide = rien ; position périmée = objet retiré ; emprise), résolution de « David » et « moi ».
- **t-2, flèches.** Route du pont web et page scène, tests du pont.
- **t-3, banc de la bouche.** Outil hors prod, 10 appels de la bouche de prod avec le partenaire
  dans le tableau à 4 m : « viens par ici », « rejoins-moi », « approche-toi de moi ».
  **Critère : au moins 8 `aller_voir` du partenaire sur 10, aucun `avancer`.** Non tenu : changer
  le libellé, rejouer une fois, puis s'arrêter et le dire.
  **15/12 : NON MESURÉ** — crédit de l'API Anthropic épuisé (HTTP 400 sur les 10 appels, un appel de
  diagnostic). Outil `didier_vision/tools/banc_t101.py` prêt ; brut et compteur d'appels (11 sur 30)
  dans `docs/seances/bancs/2026-12-15-t101-partenaire.json` : la reprise part de ce fichier.
  **16/12 : TENU par OpenRouter (T125, gestes offerts au secours)** — passe 1 : 6/10, aucun
  `avancer` ; les 4 ratés sont tous « Viens par ici. » envoyé vers le banc (objet le plus proche
  devant). Changement unique : la description d'`aller_voir` (`ai/outils.py`) dit que « viens par
  ici », « rejoins-moi » viennent du partenaire, à rejoindre lui et pas un objet près de soi.
  Passe 2 : **10/10, aucun `avancer`**. Porte S4 (§3.5) rejouée après le changement : 26/28 comme
  avant, mêmes deux ratés. Brut : `docs/seances/bancs/2026-12-16-t101-partenaire-openrouter.json`.
- **t-4, fumée et docs.** Une épreuve existante de la sim étendue du plus petit contrôle : le
  partenaire est posé à un endroit, une demande `aller_voir` du partenaire part, Didier s'arrête
  **entre 1,2 m et 2,1 m** de lui, centre de Didier -> centre du partenaire (attendu 1,65 à 1,95 ;
  1,2 m garde la marge de sécurité, 2,1 m prouve qu'il est venu). *Corrigé le 15/12 : « moins de
  1,5 m » ne tenait pas compte de la garde du corps sûr.* Fait : `validate-objets.sh` E5a-c (16 -> 19).
  Docs : `operations.md` (les flèches), `interfaces.md`,
  tickets, chantiers.

## 5. Hors lot

- Position du partenaire sur le vrai robot (caméra, piste vue).
- Cible suivie pendant le trajet.
- Un vrai modèle de personnage animé.
