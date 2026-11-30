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
| T2 | 29/11 | relecture adverse L4b | Pas de signal de vie du robot pour la liaison : `corps/etat` n'existe qu'en sim. Armement refusé sur le vrai robot tant qu'il manque. | L4d-1 | décidé |
| T3 | 29/11 | relecture adverse L4b | `ros2 launch` tué par SIGTERM hors PID 1 laisse le nœud orphelin, armé, qui pousse encore (en conteneur, `stop_signal: SIGINT` le couvre). | L4d-1 (déploiement) | ouvert |
| T4 | 29/11 | relecture adverse L4b | Zone morte des faders à 10 % sans marge : à 11 %, reste armé indéfiniment à 1,6 cm/s. | L4d-1 (protocole caméra) | ouvert |
| T5 | 29/11 | L4b | La sono garde l'horloge murale (barre d'avance de la page scène) : un recul de l'heure du PC allonge une tenue de relais. | L5 | ouvert |
| T6 | 29/11 | fumée du 29/11 (#89) | `validate-rehearsal-route.sh` (hors plan de fumée) publie encore par `ros2 topic pub -1`, qui se perd à la découverte. | L5 | ouvert |
| T7 | 29/11 | fumée locale | L'envoi du statut `fumee-locale` sur la PR échoue parfois en fin de fumée (« mis en file »). | F (fumée) | ouvert |
| T8 | 29/11 | spec L4 | La luminosité du visage n'est pas envoyée par la télécommande (pas de contrat). | L4c | ouvert |
| T9 | 29/11 | fumée `conversation` D6 | Une réplique dit « je suis arrivé » sans geste correspondant : limite du protocole GESTE, pas de rattrapage dans le code. | S4 | connu |
| T10 | 30/11 | fumée de nuit (`dodo`) | Le battement du superviseur n'est plus au contrat des épreuves : CS12a supposait qu'aucun battement n'existait en sim, faux depuis L4a-2 (la télécommande bat) ; `corps_sur` ne se rejouait pas sur un changement de la télécommande. | F (fumée) | fait (#93) |
| T11 | 30/11 | fumée de nuit | Une épreuve bloquante rouge (`corps_sur`) annule les suivantes et `dodo` éteint le PC après 13 min : la nuit ne couvre plus le reste. Décidé : rejeu une fois seule, puis en `--tout` les bloquées sont jouées « non probantes » (jamais vertes). | F (fumée) | fait (branche fumee-t11) |
| T12 | 30/11 | fumée de nuit | `dodo` sur `origin/main` détaché : page marquée « essai, non commitée (checkout hors main) » alors que c'est main. Cause : HEAD détaché ≠ branche `main` (règle voulue), la page n'était PAS marquée essai ; programme : cause dite exactement ; reste côté `dodo` (`~/.bashrc`, à David : se mettre sur `main` au lieu de `--detach`, voir operations.md). | F (fumée) | fait (branche fumee-t11), reste `dodo` à David |
| D4 | 29/11 | [revue 1](revues/2026-11-29-revue-1.md) | `theatre_contrats` ne décrit que la moitié du bus (55 topics en littéral). | L5 | ouvert |
| D5 | 29/11 | revue 1 | `didier_rehearsal`, `didier_web`, `didier_drive` n'ont aucun test chez eux. | L5 | ouvert |
| D6 | 29/11 | revue 1 | Ajouter un appareil = étendre 51 listes gravées dans 11 fichiers. | L5 (mesuré en L4a) | ouvert |
| D7 | 29/11 | revue 1 | Vue d'architecture incomplète (cycle `didier_rehearsal` ↔ `didier_jeu`, `machines/` et tests hors vue). | avant L5 | ouvert |
| D8 | 29/11 | revue 1 | `jeu:=false` par défaut : la bouche commande le régisseur sans sélecteur. | L5 | ouvert |
| D9 | 29/11 | revue 1 | La bouche écrit sur le corps sans passer par le sélecteur (`face`, `animation`, `look`). | S4 | ouvert |
| D10 | 29/11 | revue 1 | Rattrapages du LLM absents de la liste connue. | S4 | ouvert |
| D11 | 29/11 | revue 1 | Six fichiers au-dessus de 1 000 lignes. | L5 / S4 | ouvert |
| D12 | 29/11 | revue 1 | La garde « domaine 43 = sim » écrite cinq fois, jamais dans `theatre_contrats`. | L5 | ouvert |
| D13 | 29/11 | revue 1 | Génération 1 vivante sur le chemin roues (`WheelsNode`, `Wheels.update`). | L5 (Opus mini) | ouvert |
| D14 | 29/11 | revue 1 | Doc qui ment (README, `packages/README.md`, `chantiers.md` trop long). | L5 | en partie (README à jour en L4a) |
| D15 | 29/11 | revue 1 | Code mort (`lcd/`, modules sans importeur…). | L5 | ouvert |
| D16 | 29/11 | revue 1 | QoS latché refait à la main 20 fois. | L5 | ouvert |
| D17 | 29/11 | revue 1 | Le cliquet de taille ne redescend pas et ignore `machines/`. | avec D7 | ouvert |
| D18 | 29/11 | revue 1 | `twist_deadman_node` et `wheels_node` sans test de nœud. Prévu en L4b, non fait (L4b n'a rien touché côté robot). | L5 | reporté |
| D19 | 29/11 | revue 1 | `e_stop`, seul verrou du mux, n'a aucun éditeur. | W1 | connu |

## Fermés

| # | Quoi | Fermé par |
|---|---|---|
| D1 | Le gabarit ne savait décrire qu'un appareil passif. | L4a-1 (#85) |
| D2 | Contrats de la télécommande absents de `theatre_contrats`. | L4a-1 (#85) |
| D3 | Plafond de vitesse du manche : dans la conf, 0,25 m/s. | L4b (#90) |
