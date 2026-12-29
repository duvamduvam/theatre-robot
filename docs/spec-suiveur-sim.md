# Spec : le robot suiveur en sim, avec un personnage au clavier

Demande de David du 29/12 : déplacer son personnage aux flèches pour travailler le robot suiveur, et
parler à Didier au clavier, sans bruit. **Sim seulement (domaine 43).** Rien ne change sur le robot.

## 1. Ce qui existe déjà

- Le personnage (`partenaire`, lot T101) et ses flèches ; dans `nantes`, c'est un vrai bonhomme.
- Le suiveur (`person_follower`, `cmd_vel_follow` → corps sûr → mux, priorité 20), lancé nulle part.
- Le champ « Souffler un texte » (`chat_text`) et la séance `--muet`.

**Mesuré le 29/12 (monde `nantes`, départ `anneaux`), AVANT ce lot, avec l'ancien personnage :** la perception de prod voit le personnage de
face, de profil et de dos, de 1,5 à 6 m, et de face et de profil à 8 m (de dos à 8 m, elle a pris un
passant). Hauteur de boîte 0,76 à 2,7 m, 0,52 à 4 m, 0,35 à 6 m : le suiveur (cible 0,55) se tient donc
vers 4 m. Suiveur lancé à la main : il a roulé 6,9 m derrière le personnage, virage compris
(écart d'angle ≤ 5°), à 0,25 m/s au plus ; `follow off` l'a arrêté.

## 2. Le personnage

1. **Il regarde où il marche** : lacet = direction de marche, gardé à l'arrêt.
2. **Flèches dans le repère de Didier** : haut = devant lui, gauche = à sa gauche. Dans `nantes`, +x du
   monde part presque dans son dos. Le cap de Didier (`ground_truth/odom`) est lu quand la direction
   tenue CHANGE, puis figé tant qu'elle est tenue : sinon le suivi courbe la marche en boucle.
3. **Deux allures** : flèches = 0,5 m/s, Maj + flèches = 1,2 m/s (Didier suit à 0,25 m/s au plus).
4. Contrat `sim/partenaire_cmd` : champs FACULTATIFS `repere` (`monde` | `didier`) et `allure`
   (`lente` | `normale`). Absents = comportement d'aujourd'hui (`monde`, 1,2 m/s) : les épreuves ne
   changent pas. Cap de Didier inconnu : le personnage ne bouge pas, et le nœud le dit.

## 3. « Suis-moi »

1. `person_follower` est lancé par `complement_sim.launch.py` (garde 43), **désactivé**.
2. Bouton « Suis-moi » de la page scène, à bascule, visible seulement en répétition : il envoie
   `route off` PUIS `follow on` ; rappuyé, `follow off`. `follow` n'entre que dans la whitelist de
   répétition (43), jamais dans celle du robot.
3. **Jamais deux conducteurs sur `cmd_vel_follow`.** Le nœud lit `route_state` (latché) :
   `on` ou `goto` coupe le suivi, et `follow on` est REFUSÉ tant que c'est le cas. Route coupée par
   David, `route_driver` refuse déjà les `goto` : l'exclusion tient des deux côtés. `route off` et
   `follow on` arrivent sur deux topics sans ordre garanti : la page n'envoie `follow on` qu'une fois
   `route_state` vu à `off` ou `arrived`.
4. **Tout STOP coupe le suivi** et il ne repart que sur un nouveau « Suis-moi » : bouton STOP de la
   scène, STOP général, STOP de la console, « stop » dit ou tapé (`rehearsal/chat_move`). GO ne
   rallume PAS la route : « Suis-moi » l'a coupée, et le régisseur ne revient jamais sur une coupure de
   David. Seul **Route ON** la remet, et coupe alors le suivi par la règle 3.
5. État réel publié, latché, sur `follow_state` (`on` | `off`) : le bouton montre CET état, jamais le clic.
6. La logique de conduite (`follow_control.py`), ses plafonds et le corps sûr ne changent pas.

## 4. Tout au clavier

- **Entrée** hors d'un champ : le curseur va dans le champ de texte (onglet ouvert s'il le faut).
- **Échap** dans un champ : on en sort, les flèches marchent de nouveau. **Échap** hors champ : STOP.
- Le bouton dit « Dire » ; une ligne rappelle les touches.
- Aucun raccourci avec Ctrl, Alt ou Méta, ni pendant une composition d'accent (`isComposing`).

## 5. Tests

Purs : lacet, repère figé tant que la direction est tenue, allures, champs absents = avant. Nœud :
refus sous `on`/`goto`, chaque STOP coupe et ne repart pas seul, un zéro franc à la coupure, état
latché. Pont : `follow` refusé hors répétition, présent dans les deux STOP. Lancement : `follow` jamais
lancé hors 43 ni sur un Pi. Valeurs attendues écrites en dur ; chaque règle du §3 a son mutant rouge.

## 6. Hors lot

« Suis-moi » dit à la voix ; occlusion partielle (étude du suivi, §4) ; choix de la personne parmi les
passants ; vrai robot (relecture adverse et protocole caméra d'abord).
