# Tickets — tout ce qui est ouvert, au même endroit

*Créé le 30/11/2026 (demande de David : « du moment que tout va au même endroit, que c'est
enregistré et cohérent »).* Un problème, une dette ou un retour de séance qui n'est pas réglé
dans la PR où on le voit devient **une ligne ici**, le jour même, avec le lot qui le prendra.

- **Ici** : quoi, d'où ça vient, dans quel lot, l'état. Une ligne, pas un roman.
- **Ailleurs, et seulement par lien** : le détail d'une décision va dans la spec du lot
  (`docs/spec-*.md`), l'analyse d'une revue dans `docs/revues/`, un incident matériel dans
  `docs/incidents/`. L'ordre des lots vit dans [`chantiers.md`](chantiers.md).
- Les tickets JSON du bouton « Noter un problème » (page scène, télécommande en L4c) sont
  ramassés dans `traces/tickets/` ; celui qui demande une suite prend une ligne ici.
- **Fermer** : passer la ligne en « fait » avec la PR, puis la déplacer dans « Fermés » au
  ménage suivant. Jamais de suppression silencieuse.

## Ouverts

| # | Ouvert le | Origine | Quoi | Lot | État |
|---|---|---|---|---|---|
| T1 | 29/11 | relecture adverse L4b (#90), décision de David | « Liaison perdue » devient la 8e cause de désarmement : ré-armer à la main au retour du lien (aujourd'hui la conduite continue et Didier repart seul au retour du Wi-Fi). | L4d-1 | décidé |
| T2 | 29/11 | relecture adverse L4b | Pas de signal de vie du robot pour la liaison : `corps/etat` n'existe qu'en sim. Décidé : armement refusé sur le vrai robot tant qu'il manque. **À coder** : aujourd'hui l'armement passe avec une liaison `absente` (`logique.py:411`, revue 2 §1). | L4d-1 | décidé, pas codé |
| T3 | 29/11 | relecture adverse L4b | `ros2 launch` tué par SIGTERM hors PID 1 laisse le nœud orphelin, armé, qui pousse encore (en conteneur, `stop_signal: SIGINT` le couvre). | L4d-1 (déploiement) | ouvert |
| T4 | 29/11 | relecture adverse L4b | Zone morte des faders à 10 % sans marge : à 11 %, reste armé indéfiniment à 1,6 cm/s. | L4d-1 (protocole caméra) | ouvert |
| T5 | 29/11 | L4b | La sono garde l'horloge murale (barre d'avance de la page scène) : un recul de l'heure du PC allonge une tenue de relais. | L5 | ouvert |
| T6 | 29/11 | fumée du 29/11 (#89) | `validate-rehearsal-route.sh` (hors plan de fumée) publie encore par `ros2 topic pub -1`, qui se perd à la découverte. | L5 | ouvert |
| T7 | 29/11 | fumée locale | L'envoi du statut `fumee-locale` sur la PR échoue parfois en fin de fumée (« mis en file »). | F (fumée) | ouvert |
| T8 | 29/11 | spec L4 | La luminosité du visage n'est pas envoyée par la télécommande (pas de contrat). Il y en avait un : `robot_lights` `{"brightness"}` (global au ruban, visage et corps) ; 20 … 100 % = 0,06 … 0,3. | L4c | fait (L4c) |
| T9 | 29/11 | fumée `conversation` D6 | Une réplique dit « je suis arrivé » sans geste correspondant : limite du protocole GESTE, pas de rattrapage dans le code. | S4 | connu |
| T10 | 30/11 | fumée de nuit (`dodo`) | Le battement du superviseur n'est plus au contrat des épreuves : CS12a supposait qu'aucun battement n'existait en sim, faux depuis L4a-2 (la télécommande bat) ; `corps_sur` ne se rejouait pas sur un changement de la télécommande. | F (fumée) | fait (#93) |
| T11 | 30/11 | fumée de nuit | Une épreuve bloquante rouge (`corps_sur`) annule les suivantes et `dodo` éteint le PC après 13 min : la nuit ne couvre plus le reste. À trancher : continuer les épreuves indépendantes, ou rejouer. | F (fumée) | ouvert |
| T12 | 30/11 | fumée de nuit | `dodo` sur `origin/main` détaché : page marquée « essai, non commitée (checkout hors main) » alors que c'est main. | F (fumée) | ouvert |
| T13 | 30/11 | L4c (D23) | D23 ne visait que la télécommande : la page scène envoie toujours `{"presence": true}` à 2 Hz (main prise, onglet visible) et dans ses ordres, que le sélecteur lit en mode `exigeant` (non configuré). La retirer aussi, ou la garder ? Question à David. | — | fermé : gardée (David, 30/11 : « on peut la laisser du moment que je n'ai pas à appuyer un bouton en permanence » — elle est automatique, 2 Hz tant que la page a la main, aucun geste) |
| T14 | 30/11 | L4c (T8) | Le robot ne publie pas sa luminosité (démarre à 0,05) : l'écran Réglages de la télécommande montre 60 % tant qu'on n'a pas appuyé. | L4d-1 | connu |
| T15 | 30/11 | vue-archi (D7) | Trois dépendances « chemin » dans le CODE, qu'aucune revue n'avait vues : `didier_vision/tools/banc_pointage.py` importe `compute_tours` de `didier_rehearsal/tools` par `sys.path` et lit `chantiers.yaml` et `didier_sim/worlds/chantiers.sdf` ; `theatre_gabarit/essais.py` (bibliothèque) lit des tests de `didier_core` (gestes G2). Déclarées DETTE dans `architecture.toml`. | L5 | ouvert |
| T16 | 30/11 | vue-archi (D7) | Limites de la vue : les dépendances de test ne comptent pas dans les cycles (sinon `didier_core` ↔ `didier_rehearsal`, `didier_corps_sur`, `didier_jeu`… : le cœur porte les tests transverses) ; restent hors vue les `package.xml` (rien ne confronte leurs `depend` à la carte), le shell et les compose de `machines/` (`ros2 launch didier_*`), `deploy/` et `atelier/`. | L5 | connu |
| D4 | 29/11 | [revue 1](revues/2026-11-29-revue-1.md) | `theatre_contrats` ne décrit que la moitié du bus (55 topics en littéral). Revue 2 : y verser le reste de D2 — `rehearsal/cmd`, `rehearsal/state`, les valeurs de séance, `cmd_vel_remote` et `designate` existent deux fois (contrat + littéral du producteur), les payloads de `jeu/console` et la forme des fils du catalogue ne sont dans aucun contrat. | L5 | ouvert (aggravé) |
| D5 | 29/11 | revue 1 | `didier_rehearsal`, `didier_web`, `didier_drive` n'ont aucun test chez eux. | L5 | ouvert |
| D6 | 29/11 | revue 1 | Ajouter un appareil = étendre 51 listes gravées dans 12 fichiers. Mesuré par la revue 2 (aucune mesure n'avait été écrite) : la télécommande a touché 16 fichiers de test partagés, 28 fois sur 3 PR, +415 / −58 lignes. | L5 | ouvert |
| D7 | 29/11 | revue 1 | Vue d'architecture incomplète (cycle `didier_rehearsal` ↔ `didier_jeu`, `machines/` et tests hors vue). Fait : la vue lit aussi les lancements (`package=`, `FindPackageShare`, `get_package_share_directory`), les chemins vers un voisin, les tests (à part) et `machines/` ; carte exacte dans les deux sens ; cycle `didier_jeu` ↔ `didier_rehearsal` déclaré dette (L5), tout autre cycle rougit ; figure de `docs/architecture.md` vérifiée. | avant L5 | fait (branche vue-archi) |
| D8 | 29/11 | revue 1 | `jeu:=false` par défaut : la bouche commande le régisseur sans sélecteur. | L5 | ouvert |
| D9 | 29/11 | revue 1 | La bouche écrit sur le corps sans passer par le sélecteur (`face`, `animation`, `look`). | S4 | ouvert |
| D10 | 29/11 | revue 1 | Rattrapages du LLM absents de la liste connue. | S4 | ouvert |
| D11 | 29/11 | revue 1 | Six fichiers au-dessus de 1 000 lignes. | L5 / S4 | ouvert |
| D12 | 29/11 | revue 1 | La garde « domaine 43 = sim » écrite neuf fois (recompté par la revue 2 ; la n°1 disait cinq), jamais dans `theatre_contrats`. | L5 | ouvert |
| D13 | 29/11 | revue 1 | Génération 1 vivante sur le chemin roues (`WheelsNode`, `Wheels.update`). | L5 (Opus mini) | ouvert |
| D14 | 29/11 | revue 1 | Doc qui ment (README, `packages/README.md`, `chantiers.md` trop long). Revue 2 §4, dix écarts : la spec L4 dit « Rien de codé », `README.md` dit L3 « rien de codé » et L4b « en PR », `chantiers.md:21` fait 5 105 caractères, la spec A0 décrit l'ancien CS12, « huit » / « onze » suites pour 12. | spec L4 et README : L4c ; le reste : L5 | en partie fait (L4c : statut de la spec L4, lignes L3 et L4 du README, `topics.py` du battement) ; le reste ouvert (L5) |
| D15 | 29/11 | revue 1 | Code mort (`lcd/`, modules sans importeur…). | L5 | ouvert |
| D16 | 29/11 | revue 1 | QoS latché refait à la main 20 fois. | L5 | ouvert |
| D17 | 29/11 | revue 1 | Le cliquet de taille ne redescend pas et ignore `machines/` et le JavaScript (`validate-corps-sur.sh` 993 lignes, `scene.js` 1 896). Fait : `.py`, `.js`, `.sh` de `packages/` et `machines/`, même seuil (1 000) ; un plafond au-dessus de la taille réelle rougit (« baisse le plafond à X ») ; `scene.js` entre à 1 907 (L4c l'a allongé). | avec D7 | fait (branche vue-archi) |
| D18 | 29/11 | revue 1 | `twist_deadman_node` et `wheels_node` sans test de nœud. Prévu en L4b, non fait (L4b n'a rien touché côté robot). Revue 2 : depuis L4b le deadman est la seule couverture de la radio perdue ; TC10 l'éprouve en sim, le test de nœud manque — à faire avant le premier roulage de la neuve, pas après. | L4d-1 (était L5) | ouvert |
| D19 | 29/11 | revue 1 | `e_stop`, seul verrou du mux, n'a aucun éditeur. | W1 | connu |
| D20 | 30/11 | [revue 2](revues/2026-11-30-revue-2.md) | `web_bridge_node.py` est exactement à son plafond (1 240 lignes) : L4c (topic `ticket`, paire STOP / GO) fait rougir le cliquet à sa première ligne. Sortir la vidéo (`video.py`) d'abord, plafond baissé d'autant. Fait : 1 240 → 1 093 au premier commit, 1 086 en fin de lot (plafond baissé à 1 086). | **L4c, premier geste** | fait (L4c) |
| D21 | 30/11 | revue 2 | Sélection des épreuves par `chemins` tenue à la main : `theatre_contrats/` ne rejoue que `catalogue`, `machines/robot/corps_sur.yaml` (joué par CS12) ne rejoue pas `corps_sur`. T10 en était un cas. Deux lignes de `plan.toml` tout de suite, puis déduire les chemins des dépendances. | F (fumée) | ouvert |
| D22 | 30/11 | revue 2 | L'épreuve bloquante `corps_sur` dépend du conteneur `telecommande` et de son topic d'essai `telecommande/sim/figer` (CS12a) ; le cas « exigé, jamais entendu » n'est plus joué en sim ; TC16 laisse la sim sans télécommande (couvert seulement par `neuve` de l'épreuve suivante). L4c : CS12a ne dépend plus de la télécommande (le banc bat lui-même, « exigé, jamais entendu » rejoué) ; reste l'arrêt du service, devenu TC19. | F (fumée) | en partie fait (L4c) |
| D23 | 30/11 | revue 2 | Deux « superviseurs » (`superviseur/battement` pour le corps sûr, `jeu/console` `presence` pour le sélecteur), émis sans condition par la télécommande : « présent » = « appareil allumé ». **Tranché par David le 30/11 : on enlève les signaux de présence** (« on a enlevé le bouton homme-mort, Didier n'est quand même pas une arme mortelle »). Fait : la télécommande n'émet plus ni l'un ni l'autre ; aucun lecteur ne l'exigeait (corps sûr `exige: false`, sélecteur en mode `suppose`) ; CS12a remise sur le battement du banc. La page scène garde SA présence (2 Hz, main prise, onglet visible) : voir T13. | L4c | fait (L4c) |
| D24 | 30/11 | revue 2 | `cmd_vel_remote` (priorité 100, hors corps sûr) a deux écrivains et deux plafonds : la télécommande neuve (0,25 m/s) et `wheels_bridge` (tout `wheels` hors animation, jusqu'à 1,0 m/s). Règle de cohabitation à écrire, branche `remote` du pont à supprimer avec l'ancienne. | L4d-1 (avant le protocole caméra) | ouvert |
| D25 | 30/11 | revue 2 | Les tests de `telecommande_core` importent `didier_web` et `didier_corps_sur` et comparent des lignes de source exactes de 8 fichiers de 6 autres paquets. Visible depuis vue-archi : `[dependances_test]` de `architecture.toml` (5 voisins), un ajout rougit. | L5 (avec D5) | ouvert |
| D26 | 30/11 | revue 2 | Le repli n'est plus éprouvé : l'ancienne télécommande n'est plus dans la sim ni la fumée ; `machines/telecommande/` est hybride ; les deux gants pointent `legacy/dadou_control_ros`, que la spec L4 supprime en entier. | L4d-1 | ouvert |
| D27 | 30/11 | revue 2 | Forme des fils du catalogue dans aucun contrat ; une réplique mal formée lève dans le rendu et fait sortir le nœud qui porte le STOP (le seul écrivain d'aujourd'hui ne peut pas la produire). Fait : `theatre_contrats.fils` (décodeur tolérant), la télécommande ignore et DIT (refus `catalogue_mal_forme`) ; un test lie l'écrivain au contrat. | L4c | fait (L4c) |
| D28 | 30/11 | revue 2 | `verifier_appareil` ne contrôle pas ce qu'un appareil écrit hors de son préfixe (`PUBLIES`, dont un Twist) : reste de D1. | L5 | ouvert |
| D29 | 30/11 | revue 2 | `pannes` et `chantiers` envoient encore leurs ordres par la CLI `ros2 topic pub`, répétée dix fois (voir T6 pour le script hors plan). | F (fumée) | ouvert |

## Fermés

| # | Quoi | Fermé par |
|---|---|---|
| D1 | Le gabarit ne savait décrire qu'un appareil passif. | L4a-1 (#85) |
| D2 | Contrats de la télécommande absents de `theatre_contrats`. Fermé pour L4 par **recopie** (les producteurs gardent leur littéral) : le déplacement est versé dans D4 (revue 2). | L4a-1 (#85) |
| D3 | Plafond de vitesse du manche : dans la conf, 0,25 m/s. Vrai pour la télécommande neuve seulement : voir D24. | L4b (#90) |
