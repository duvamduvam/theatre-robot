# Spec L4 — télécommande neuve

**Statut : spec FERMÉE le 29/11/2026 (Fable, réponses de David le soir même, §11). L4a-1, L4a-2 et L4b
fusionnés (#85, #88, #90) ; L4c fusionné (#95) ; reste L4d. L4d-1 est coupé en deux
le 30/11 (§12, spec fermée par Fable ; David a répondu oui aux trois questions du §12.3) : L4d-1a,
logiciel en sim, fusionné (#99) après relecture adverse Fable ; L4d-1b, matériel : machine,
déploiement et essai d'écran fusionnés (#106), le reste est L4d-1c, les pilotes matériels (§13,
spec du 02/12, fermée le même jour par les réponses du §13.11).**
Études mères : [`etude-architecture-globale.md`](etude-architecture-globale.md) §5.6 et §6 (ligne
L4), [`etudes/etude-ux-telecommande.md`](etudes/etude-ux-telecommande.md) (close le 29/11, maquette
[`maquette-regie.html`](etudes/ux-telecommande/maquette-regie.html)),
[`spec-L3-gabarit-sono.md`](spec-L3-gabarit-sono.md) (le gabarit).

Un implémenteur (Opus au minimum : ce lot ouvre un chemin roues) exécute un sous-lot sans rien
trancher. Si un fait du §0 s'avère faux sur pièce, il s'arrête et le rapporte.

**Porte de sortie du lot (étude §6)** : sim + protocole caméra 4/4 avant la mise en service ;
l'ancienne télécommande reste installée jusqu'à la fin de L4d-1b (protocole caméra 4/4 de la neuve ;
question 3 du §12.3, oui de David le 30/11) — sans la conduite depuis L4d-1a.

---

## 0. Faits relevés le 29/11 (sur `main` 5792c9b9)

1. **Chemin roues.** `twist_mux` (`packages/didier_drive/config/twist_mux.yaml`) : entrée
   `cmd_vel_remote`, priorité 100, délai 0,5 s ; elle ne passe pas par le corps sûr. En aval,
   `twist_deadman` coupe après 400 ms sans message. L'ancienne télécommande ne publie pas de
   Twist : elle publie `wheels` (StringTime), converti par `wheels_bridge`. **Les axes de son manche
   USB sont lus mais jamais publiés** (`usb_gamepad.py:327-363`) ; les roues ne viennent que du
   boîtier à faders. `wheels_bridge` sert aussi aux animations (`cmd_vel_anim`).
2. **Battement.** `superviseur/battement` (`std_msgs/Empty`, ≥ 5 Hz, périmé à 1,0 s) est contracté
   (`theatre_contrats/topics.py:135`) et écouté par `didier_corps_sur`, mais **personne ne le
   publie**. `exige: false` sur le robot et en sim.
3. **STOP, GO, ordres, séance.** Tout passe par `jeu/console` (`stop`, `go`, `va_la`, `joue_avec`,
   `ignore`, `reviens`, `plus_lent`, `presence`) et `rehearsal/cmd` (`start`). **`didier_jeu` et
   `didier_rehearsal` ne tournent qu'en domaine 43** : sur le vrai robot, aujourd'hui, il n'y a ni
   séance, ni verrou console, ni ordres. Le STOP de la page scène est défini dans
   `web_bridge_node.py:724-733` : Twist nul sur `cmd_vel_web`, `animation` = `false`,
   `jeu/console` `stop`.
4. **États lisibles**, tous latchés : `rehearsal/state` (`attente`, `en_cours`, `terminee`),
   `corps/etat` (marche, cause, phrase ; périmé à 3 s), `jeu/intention`, `scene/objets` (les cibles),
   `catalogue`, `deploy_sha`.
5. **Répliques.** « send » publie `audio` et `animation` avec la durée ; « stop » publie `audio`
   `"stop"` et `animation` `false`. Les playlists existent en **deux copies** (`data/json/playlists/`
   et `legacy/dadou_control_ros/json/playlists/`), dont deux fichiers diffèrent
   (`didier20_bis.json`, `pub1.json`). Le robot ne les publie pas.
6. **Impro.** `jeu/impro` et `jeu/impro_state` sont écrits et lus par le sélecteur
   depuis le 28/12 (lot L1, STOP IMPRO) ; la télécommande ne les emploie pas encore.
7. **Marquer un instant.** Seul mécanisme : le ticket « Noter un problème » de la page scène
   (`didier_web/tickets.py`), par WebSocket, qui écrit un fichier avec un instantané des topics.
8. **Gabarit.** `nouvel_appareil.py <nom>` produit **un** paquet `<nom>_core`, `machines/<nom>/` et
   l'entrée de sim ; `verifier_appareil` en dépend. Le registre ne connaît que les organes `audio`
   et `relais`.
9. **Boîtier.** `atelier/firmware/remote_usb/remote_protocol.py` (trame
   `R;seq;x;y;flags;crc8`, 50 Hz, 39 tests) existe ; le firmware (`code.py`) n'est pas écrit et
   **le boîtier n'est pas fabriqué**. Le gant n'est pas connecté.
10. **Écran.** LCD SPI 3,5" ILI9486, 480 × 320, tactile résistif (David, 29/11). Non vérifié sur
    l'appareil : le Pi `c` était éteint.
11. **Sim.** Le conteneur `telecommande` lance l'ancienne sans interface. La fumée n'y touche que
    par deux vérifications de `validate-machines.sh` (M3, M6).

---

## 1. Ce que L4 supprime

| Supprimé | Quand | Pourquoi c'est sûr |
|---|---|---|
| L'ancienne télécommande **dans la sim** (service, image, M3 et M6 dans leur forme actuelle) | L4a | la neuve la remplace ; le Pi `c` garde l'ancienne |
| La copie `legacy/dadou_control_ros/json/playlists/` | L4a | une seule vérité dans `data/`, publiée par le robot |
| Le bit « homme-mort » et les 4 boutons dans la doc du protocole du boîtier (le format de trame ne change pas) | L4d | décisions du 29/11 |
| `legacy/dadou_control_ros/` en entier, sa suite CI, son déploiement | **fin de L4d-1b** (protocole caméra 4/4 de la neuve ; question 3 du §12.3, oui de David le 30/11) ; **avancée le 02/12 à la fin de L4d-1c c-3** (décision 66) | elle ne conduit plus depuis L4d-1a ; le repli réel est la page scène, éprouvée chaque nuit |
| La branche « télécommande » de `wheels_bridge`, les machines `gant-*` : voir §12.1, « Ce que L4d-1a supprime » | L4d-1a | un seul écrivain sur l'entrée 100 du mux |

`wheels_bridge` **reste** pour les animations (fait 1). L'étude du 01/11 le donnait à
supprimer ; c'est requalifié ici. Sa branche vers `cmd_vel_remote` part en L4d-1a (décision 29).

---

## 2. Décisions

### Forme

1. **Un seul paquet, `telecommande_core`, généré par le gabarit.** L'étude du 01/11 en prévoyait
   trois (entrées, cœur, affichage). Sans touches ni homme-mort, les entrées se réduisent à deux
   pilotes, et le gabarit ne sait générer et vérifier qu'un paquet par appareil. Trois nœuds
   feraient trois processus pour un état unique.
2. **La séparation de l'étude est gardée à l'intérieur du paquet** : `logique.py` (pure, sans ROS,
   sans écran, horloge injectée), les pilotes (`manche`, `gant`), le nœud mince, et l'afficheur.
3. **Pas de bureau sur le Pi** (David, 29/11 : « la cible, c'est la Rpi sans GUI »). Ni X11, ni
   Wayland, ni navigateur. Décidé (question 2) : le noyau pilote l'écran par son overlay
   (`/dev/fb1` ou équivalent DRM) ; le nœud dessine chaque écran avec **Pillow** dans une image
   480 × 320 et la copie dans le framebuffer ; le toucher se lit par **evdev**. Un seul processus
   Python, aucune bibliothèque d'affichage, et c'est déjà la technique de l'ancien afficheur LCD
   (`legacy/.../gui/pillow/`). Le dessin reprend la maquette `maquette-regie.html` (couleurs,
   polices Ubuntu Sans, mises en page) ; la maquette reste la référence visuelle.
4. **Le rendu est une fonction pure** : `rendre(etat) -> Image`. Les tests comparent des images de
   référence ; en sim, le nœud écrit le PNG courant, que la page scène ou un simple navigateur
   affiche, et les touchers d'essai arrivent par un topic de sim. **Essai borné sur le vrai écran
   avant L4d** (2 h, Pi `c` allumé) : l'overlay fournit-il le framebuffer, combien d'images par
   seconde, le toucher répond-il en moins de 200 ms. Repli : pygame sur le même framebuffer, sans
   changer ni le cœur ni le rendu.
5. **Pas de copie de l'écran de la télécommande dans la page scène.** Le plan du 01/11 prévoyait
   d'afficher, dans la page scène du PC, un double de l'écran de la télécommande avec ses touches
   cliquables. La tuile « Appareils » montre déjà sa présence et son état ; le double est
   abandonné (David, 29/11).

### Ce que la page et le cœur se partagent

6. **L'état vit dans le cœur** : le fil choisi et sa position, l'onglet, le manche armé ou non,
   la liaison, le dernier refus. Le rendu ne garde rien.
7. **Une porte d'entrée : `logique.action(nom, origine, arg)`**, où l'origine vaut `ecran` ou
   `gant`. Un toucher est traduit en action par une table des zones de chaque écran, tirée du
   rendu. Le cœur publie son état sur `telecommande/etat` (latché, contrat du gabarit).
8. **L'écran montre l'état reçu du robot.** Sans `rehearsal/state` ni `corps/etat` frais (cas du
   vrai robot aujourd'hui, fait 3), le pied affiche « liaison » et STOP, l'onglet Ordres est
   grisé avec la mention « pas de jeu sur ce robot ». Rien n'est simulé côté télécommande.
9. **Les fils viennent du robot.** `catalogue_node` publie les playlists de `data/json/playlists/`
   dans le topic `catalogue` (clé `playlists`). La télécommande n'embarque aucune donnée.

### Actions

10. **Envoyer** : `audio` et `animation` avec la durée, comme l'ancienne (fait 5). **Coupe** :
    `audio` `"stop"` et `animation` `false`.
11. **Ordres** : les payloads de `jeu/console` de la page scène, à l'identique. Les cibles de
    « Va là » viennent de `scene/objets`.
12. **STOP de la télécommande** (écran ou gant) : désarmement du manche, puis les messages du STOP
    de la page scène (`animation` `false`, `jeu/console` `stop`). La page scène n'est pas modifiée
    (David, 29/11 : le STOP du gant suffit, inutile de toucher le STOP des autres écrans).
13. **GO** : `rehearsal/cmd` `"start"` si la séance est en `attente` ou `terminee` (T114, 11/12 : comme la page scène, règle unique `theatre_contrats.seance.LANCEES_PAR_GO`), puis `jeu/console` `go`.
14. ~~**Battement** : `superviseur/battement` à 5 Hz et `jeu/console` `presence` à 2 Hz, tant que
    le cœur tourne et que l'écran est rafraîchi.~~ **Retirée le 30/11 par David (D23)** : « on a
    enlevé le bouton homme-mort, Didier n'est quand même pas une arme mortelle ». La télécommande
    n'émet plus aucun signal de présence (voir « Précisé », L4c).
15. **BUG** : un topic `ticket` (texte), écouté par le pont web, qui écrit le ticket par
    `tickets.py` avec l'origine `telecommande`. Aucun second mécanisme.
16. **Réglages** : choix du fil, vitesse manuelle (facteur local du Twist), luminosité du visage.
    **Hors L4** : l'impro (fait 6 ; la touche STOP IMPRO du gant est réservée, sans effet),
    l'atelier, l'écran du gant.

### Précisé le 29/11 (en cours de L4a, par le coordinateur ; la spec reste fermée)

- **Sous-lots** : L4a est coupé en deux PR, chacune verte seule — **L4a-1** (contrat, paquet, logique, rendu, playlists, tests, architecture, CI) et **L4a-2** (service de sim, M3/M6, épreuve de fumée, listes gravées de la sim). La machine neuve (`docker/`, `scripts/`) arrive en L4a-2 pour la sim.
- **`machine.yml`** (décision 24) : `machines/telecommande/machine.yml` reste celui de l'ancienne télécommande jusqu'à L4d ; `test_gabarit.py` de `telecommande_core` grave la liste EXACTE des gestes restants (précisé le 29/11).
- **Organes** (décision 7) : un 3e type d'organe au registre, `temoin` — booléen en lecture seule, jamais d'ordre ; deux témoins, `liaison` et `manche` ; `ordres: {}` ; les lignes de `LISTES_A_ETENDRE` qui ne parlent que des ordres sont sans objet pour un appareil sans ordre, de façon générique ; la tuile « Appareils » sait afficher un `temoin` (précisé le 29/11).
- **Liaison** (décision 8) : « pas de jeu » (`corps/etat` jamais reçu) n'est pas « liaison perdue » (reçu puis périmé > 3 s) : pas de voile sans liaison perdue, Envoyer et Coupe restent disponibles, ordres et GO refusés, Ordres grisé (précisé le 29/11).
- **Nœud** : `NoeudAppareil` ne sert que l'état et le diagnostic ; le nœud mince crée lui-même (`ros.py`) les éditeurs et les abonnements latchés vers le robot, avec les QoS de `theatre_contrats.qos`. Le gabarit n'est pas étendu (précisé le 29/11, revue d'architecture n°1).
- **Réplique en cours** (David, 29/11, L4a-2) : l'écran Jeu l'affiche sur **2 lignes** (retour à la ligne au mot) au lieu de la tronquer ; au-delà de 2 lignes, « … » en fin de 2e ligne. Le rendu seul change (`ecran.py`) ; l'image de référence « jeu » est regénérée et le découpage est gravé en dur dans `test_ecran.py`.
- **Touches du gant C'EST MOI / REGARD LIBRE** (David, 29/11, L4a-2) : elles publient sur le topic EXISTANT `designate` (StringTime, commande non latchée, abonné de `person_tracker_node` : `"on"` = c'est moi, `"off"` = regard libre) — aucun topic nouveau ; le nom entre dans `theatre_contrats.topics` (`DESIGNATE`) et dans les espaces réservés aux noms d'appareil. Refusées sans liaison (« rien ne part »), pas sans jeu (le suivi n'en dépend pas). Actions du cœur : `c_est_moi`, `regard_libre`.
- **L4a-2, ce qu'elle fait de la sim** : la sim ne contient plus l'ancienne télécommande (service, image, `TELECOMMANDE_SANS_IHM`, chemin `legacy/dadou_control_ros/conf` de l'empreinte d'image et de la sélection du plan) ; le PNG de l'écran sort par le dossier des journaux (`log-telecommande/ecran.png`, plus lisible depuis le PC qu'un dossier propre) ; l'épreuve `telecommande` (TC1-TC10) joue sur une sim NEUVE du scénario `jeu-a1` (le GO y lance la séance), avant `objets` ; l'ordre « roues » de §4 (armer, pousser, lâcher, rendu bloqué, manche muet) et BUG attendent L4b et L4c.
- **Contrat** : `rehearsal/cmd`, `rehearsal/state` et ses valeurs (`theatre_contrats.seance`), `ticket` et `cmd_vel_remote` sont dans `theatre_contrats`, égalité gravée avec `didier_rehearsal` et le mux ; `telecommande_core` n'importe ni `didier_rehearsal` ni `didier_web` (précisé le 29/11).
- **L4b, le chemin roues** (précisé le 29/11 en cours de lot ; à relire en relecture adverse) :
  - **Plafond** (décision 17) : dans `machines/telecommande/telecommande.yaml`, `manche.lineaire_max` **0,25 m/s** (David : « la vitesse sera à régler dans la conf ») et `manche.angulaire_max` 1,0 rad/s ; les maxima du robot (`max_linear` 0,5 et `max_angular` 1,0 du pont web) sont les **bornes dures** de ces réglages. Twist = consigne bornée à [-1, 1] × vitesse manuelle × plafond, **puis** borné au plafond.
    **Amendé par la décision 68 (D46, c-2)** : `manche.angulaire_max` n'existe plus ; la rotation maximale est dérivée, 2 × `lineaire_max` / voie (0,58 m, celle de `wheels.py`), et `lineaire_max` est borné à 0,29 m/s pour qu'elle reste sous le maximum du robot (1,0 rad/s).
  - **Zone morte du cœur** (décision 21) : 10 % de la course, par axe ; « au centre » = chaque axe dedans (les deux faders, pas leur somme).
  - **Armer** est aussi refusé hors de l'onglet Conduire (sinon « onglet quitté » ne désarmerait plus rien). « Pas de jeu » ne l'empêche pas (§10 : la conduite est apportée au vrai robot).
  - **Désarmement** : les cinq Twist nuls partent d'un coup, puis `jeu/console` stop (décision 20) ; le STOP désarme d'abord puis envoie le STOP de la page scène, dont le `jeu/console` stop vaut celui du désarmement.
  - **Rendu bloqué** : aucun rendu depuis plus de 1 s, constaté au tic suivant (un seul fil : pendant le blocage rien ne part, le deadman de 400 ms arrête Didier). Le Twist part AVANT le rendu, pour qu'un rendu qui bloque ne retienne aucune consigne. `rendu_ms` est borné à 500 (au lieu de 1 000) pour garder la marge sous 1 s.
  - **Faders** (décision 22 bis) : modèle `manche.modele: faders` de la même famille ; avance = moyenne des deux, rotation = demi-différence ; un fader laissé en avant au lâcher bloque le réarmement jusqu'au retour des deux au centre. Pilote série : L4d-1b (décision 35).
  - **Liaison perdue n'est pas une cause de désarmement** (décision 19 : sept causes, pas huit) : manche armé, la conduite continue si `corps/etat` se périme ; seul l'armement est refusé. **Remplacé par L4d-1a** (décisions 26 à 28 : huit causes, et la liaison ne se lit plus sur `corps/etat`).
  - **Sim** : `telecommande/sim/manche` (position d'essai ; s'en taire = manche muet) et `telecommande/sim/figer` (le prochain rendu bloque) au contrat, refusés hors domaine 43 avec le pilote `sim`.
  - **Arrêt du nœud** : le gabarit (`theatre_gabarit/noeud.py`) prend SIGINT/SIGTERM lui-même ; avec le gestionnaire de rclpy, le contexte était fermé avant le repos et les Twist nuls ne pouvaient pas partir (mesuré le 29/11). Dès le premier signal, les suivants sont ignorés jusqu'à la sortie (un second signal interrompait le repos : un zéro sur cinq).
  - **Relecture adverse du 29/11** : anti-rebond de 1 s après un STOP ou un désarmement (armer et GO refusés : un second contact sur Lâcher ou sur le pied tombait sur Armer ou GO), bouton Armer hors de la zone de Lâcher ; armer depuis l'écran seulement ; une position illisible du manche ne compte pas (muet) ; horloge MONOTONE pour tous les délais de la logique (le gabarit ; l'enveloppe d'état garde l'heure murale, et la sono, dont le `debut_ms` est lu par la page scène, ne lit l'heure murale que pour le publier : T5, L5-6).
  - **Épreuve** (§4) : TC8 à 100 % de vitesse manuelle, armer et pousser (exactement le plafond, Didier avance), TC9 lâcher, TC10 rendu bloqué (repère = la demande de blocage ; dernier Twist poussé ≤ 300 ms après, `cmd_vel` nul ≤ 1 s après lui, désarmé ≤ 1,5 s), TC11 manche muet (≤ 350 ms : au pire 300 ms de tics + une période de gigue ; 274 ms mesurés), TC12 GO après la conduite ; STOP, ordre refusé et GO deviennent TC13-TC15 ; TC16, EN DERNIER, l'arrêt du service télécommande manche armé (cinq nuls reçus).
- **L4c** (précisé le 30/11 en cours de lot, par l'implémenteur ; la spec reste fermée) :
  - **D20 d'abord** : la vidéo du pont web sort dans `didier_web/video.py` (comportement inchangé), le plafond du cliquet de `web_bridge_node.py` baisse à sa taille ; les ajouts de L4c sont compensés dans le même fichier (abonnements vidéo branchés sur `video.py`, code mort retiré).
  - **Paire STOP / GO de la page scène** (affichage seul) : jugée par le pont (`didier_web/paire_jeu.py`, la lecture du pied de l'écran de la télécommande sur `corps/etat` et `rehearsal/state`), envoyée dans `state.jeu_paire`, peinte par la page : STOP à anneau blanc = retenu par David (console, voix, route off) jusqu'au GO ; GO vert = séance en cours sans verrou ; aucune = pas de retour du robot, séance pas lancée ou retenu par le corps sûr (T59, « retenu (corps sûr) »). STOP ne pâlit jamais. Le chemin du STOP et le GO ne changent pas ; « séance pas lancée » n'est PAS devenu un état qui lance la séance au GO (question 7 de l'étude UX, pour la page : hors « affichage seul »). **09/12 (T39 rouvert)** : c'est fait, le GO de la page lance la séance qui attend ou est terminée, et la paire ne dit plus « en route » pour un arrêt de Didier (`corps_etat.arret_de_didier`).
  - **BUG** (décision 15) : texte « noté depuis la télécommande (écran|gant) : onglet …, fil …, prochaine réplique n » ; refusé liaison perdue, accepté sans jeu ; le pont l'écrit par `tickets.py` (origine `telecommande`, même pare-rafale de 2 s que la page, sous verrou : deux threads) ; un texte illisible, en rafale ou non écrit est dit en ERROR au journal du pont, jamais levé.
  - **Luminosité du visage** (T8, décision 16) : le contrat EXISTANT `robot_lights` `{"brightness": x}` (aucun contrat neuf) ; 20 … 100 % = 0,06 … 0,3 (le haut de la réglette de l'ancienne télécommande) ; un envoi par appui, refusé liaison perdue. Le ruban est unique : visage ET corps.
  - **D23, décision de David du 30/11** : plus de `superviseur/battement` ni de `presence` (tic, GO, ordres). Le corps sûr garde son mécanisme superviseur (`exige: false` partout) ; le sélecteur garde le mode `exigeant` (non configuré) et la page scène sa propre présence. CS12a revient à sa forme d'avant #93 (le banc bat lui-même).
  - **D27** : la forme des fils du catalogue au contrat (`theatre_contrats.fils`) ; une réplique mal formée est ignorée et dite (refus `catalogue_mal_forme`), jamais une exception dans le tic.
  - **Épreuve** : TC3 = aucun signal de présence ; TC15 et TC17 = la paire de la page (lue dans le `state` du pont par un client en lecture seule) ; TC18 = BUG, un ticket écrit ; l'arrêt du service devient TC19, toujours en dernier.
  - **Captures** (sim du 30/11, séance jeu-a1, GO et STOP touchés sur l'écran simulé de la télécommande ; tuile Appareils avec la sono et la télécommande, paire allumée) : `docs/pictures/page-scene/l4c-go-1600.png`, `l4c-stop-1600.png`, `l4c-stop-telephone.png`. Prises par le protocole Chrome DevTools (`--screenshot` n'attend pas les `state` du pont).
- **L4d-1a** (précisé le 30/11 en cours de lot, par l'implémenteur ; la spec reste fermée) :
  - **Refus « pas parti »** : Envoyer, BUG, C'EST MOI, REGARD LIBRE et la luminosité gardent leur texte
    « pas parti : liaison perdue » (liaison perdue) ; liaison absente, ils disent `liaison_absente`,
    « refusé : aucun retour du robot ». Armer, GO et ordres disent « refusé : liaison perdue » ou
    « refusé : aucun retour du robot ». Ordre des refus de GO et des ordres : liaison, pas de jeu, jeu
    perdu, séance pas lancée, STOP actif.
  - **Pied « pas de jeu »** (décision 8, inchangée) : liaison `ok` mais ni `corps/etat` ni séance (le vrai
    robot après L4d-1a), le pied reste « Liaison · aucun retour du robot », comme liaison `absente`.
  - **Chemin d'arrêt d'une séquence rétabli** (relecture adverse B1, décision de David du 30/11) :
    `animations_node.send_msgs` publie `json.dumps("stop")` sur `wheels` avec `anim` faux à chaque
    fin de séquence et à chaque `animation false`. Avant L4d-1a, le pont en faisait un Twist nul
    immédiat (sur `cmd_vel_remote`) ; la première version de L4d-1a l'ignorait, laissant les roues
    d'une séquence au délai du mux puis au deadman. Le pont en refait un Twist nul immédiat, sur
    **`cmd_vel_anim`** (le canal qui faisait bouger les roues), jamais sur `cmd_vel_remote`, qui garde
    son seul écrivain ; sans l'avertissement « ignoré ». Tout autre `wheels` hors animation reste
    ignoré. Le zéro passe le corps sûr sans délai : `corps_sur` publie la sortie de `cmd_vel_anim_sur`
    dans le rappel même de la demande, et `filtrer` rend (0, 0) pour une consigne nulle dans tous
    ses cas (état non armé, zone ARRET, pause, ou passage). Corps sûr mort : le mux se tait et le
    deadman met zéro en 400 ms, comme avant. Le `{wheels: stop}` de l'ancienne télécommande (même
    forme) donne le même zéro : il ne fait qu'arrêter.
  - **Le pont** : `payload_to_speed` (`didier_drive/wheels_payload.py`) part avec `speed_factor`, son seul
    usage.
  - **Épreuve** : TC2 compte au moins 12 battements en 3 s d'horloge murale ; TC19 trouve le pid de
    `twist_deadman` par `pgrep` (exactement un, sinon KO sans rien geler) et le gèle par `os.kill` ; le
    gel est toujours levé (`finally`) ; « Armer » est touché après l'anti-rebond, manche RAMENÉ AU
    CENTRE (relecture adverse C1 : sinon « pas au centre » suffisait à refuser), le gel dure donc ≈ 3 s
    (et non 2 s). TC20 rejoue la conduite avec le contrôle d'avance de TC8 (cmd_vel au plafond,
    20 cm au moins en 2 s). Le manche est tiré en arrière en TC19 et TC22, poussé en TC20.
  - **TC19, contradiction levée** (décision de l'orchestrateur, 30/11) : liaison perdue, l'écran est le
    voile, qui ne se touche pas (`test_zones_pret_et_voile_gravees`) ; « Armer » touché pendant la
    coupure ne peut donc pas produire le refus `liaison_perdue`. TC19 exige à la place : toucher
    l'endroit d'« Armer » sous le voile ne fait rien — rien ne s'arme, témoin `manche` faux, aucun
    Twist sur `cmd_vel_remote`. Plus sûr qu'un refus. Le refus `liaison_perdue` d'armer reste gravé par
    les tests unitaires de `logique.py`.
  - **Gabarit** (T3) : le script d'entrée est `machines/<m>/scripts/launch-ros-in-docker.sh` ; sa dernière
    commande (hors commentaires et lignes vides) doit commencer par `exec ros2 launch `.

### Chemin roues (Opus au minimum, relecture adverse Fable avant le terrain)

17. **Twist direct sur `cmd_vel_remote`**, 20 Hz, seulement quand le manche est armé. Les maxima
    sont ceux du robot (`max_linear`, `max_angular` de la configuration du pont web), multipliés
    par la vitesse manuelle.
18. **L'armement est une règle du cœur**, pas de la page. Armer est refusé si la liaison est
    perdue, si le manche n'est pas au centre, ou si le pilote du manche est muet.
19. **Désarmement** sur : « Lâcher », STOP (écran ou gant), onglet quitté, 10 s manche au centre,
    **rendu bloqué depuis 1 s** (écran figé), **manche muet depuis 200 ms**, arrêt du
    nœud. Au désarmement : cinq Twist nuls, puis plus rien ; le deadman de 400 ms couvre la suite.
    **L4d-1a ajoute la 8e : liaison perdue** (décision 28).
20. **Après un désarmement, Didier reste à l'arrêt jusqu'à GO** : la télécommande envoie
    `jeu/console` `stop`.
21. **Le protocole du boîtier ne change pas** (fait 9) : le cœur ignore `flags`. Zone morte
    appliquée à bord, revérifiée dans le cœur.
22. **Les cas sans homme-mort sont écrits et testés** : manche coincé une fois armé (seul STOP ou
    le changement d'onglet l'arrête : limite assumée par David le 29/11), télécommande qui tombe,
    liaison radio perdue (deadman 400 ms). Le coup-de-poing W1 reste le seul arrêt matériel.
22 bis. **Les faders conduisent aussi** (David, 29/11 : « c'est testé, ça marche, c'est un bon
    backup »). Le boîtier à faders existant (RP2040-Zero, deux faders gauche / droite, trame série
    déjà lue par l'ancienne télécommande) devient un second pilote de la famille `manche`, à côté du
    boîtier RP2040 : même interface, choisi par la config de la machine. Il donne une consigne
    gauche / droite convertie en Twist par le cœur, sous le même plafond (décision 17) et les mêmes
    règles d'armement. **Un fader ne revient pas au centre tout seul** : armer exige les deux faders
    au centre, et le cas « fader laissé en avant quand on arme ou qu'on lâche » est à traiter et à
    faire relire en L4b. C'est le moyen de conduite disponible tant que le boîtier n'est pas fabriqué.

### Sim, déploiement

23. **En sim**, `telecommande` est le service généré par le gabarit, pilotes `sim` : un manche
    piloté par un topic d'essai, un gant muet. La page est joignable depuis le PC.
24. **Sur le Pi `c`** : `machines/telecommande/` devient l'entrée du gabarit (Dockerfile, compose
    ARM, overlay de l'écran dans `config.txt`, aucun bureau). Aucun rôle Ansible par appareil.
25. **Procédure de repli vers l'ancienne, écrite** dans `docs/operations.md` : une commande
    Ansible, vérifiée une fois.

---

## 3. Cible

```
        boîtier (manche, série)      gant (touches, série)
                 │                          │
            pilote manche              pilote gant
                 └────────────┬─────────────┘
                        logique.py  ◄── états du robot (latchés)
                              │
              ┌───────────────┼──────────────────┐
     rendre() → framebuffer  cmd_vel_remote    jeu/console, audio, animation,
     toucher ← evdev         (si armé)         rehearsal/cmd, ticket, robot_lights
```

---

## 4. Épreuve de fumée `telecommande`

Vérifications, dans cet ordre : le nœud est dans le graphe ; `telecommande/etat` est publié ;
aucun signal de présence ne part (D23 ; c'était « le battement arrive à 5 Hz ») ; « envoyer » produit `audio` et `animation` ; armer puis pousser le manche
fait avancer Didier (vérité terrain) ; « lâcher » l'arrête ; un rendu bloqué désarme en moins
de 1,5 s ; un manche muet désarme ; STOP pose le verrou console ; GO le lève ; un ordre sous STOP est
refusé et le refus est affiché ; la paire STOP / GO de la page scène suit (L4c) ; BUG écrit un ticket. `validate-machines.sh` : M3 et M6 visent le
nouveau nœud.

## 5. Tests exigés

- `logique.py` : chaque règle d'armement et de désarmement, valeurs gravées, horloge injectée ;
  chaque test est contrôlé par mutation de la règle.
- Contrat : chaque message publié a la forme exacte lue au §0, comparée à celle de la page scène.
- Rendu : une image de référence par écran de la maquette (9 écrans), comparée au pixel près ;
  la table des zones touchables est testée contre ces images.
- Gabarit : `assert not verifier_appareil(PKG)`. Architecture : `telecommande_core` déclaré avec
  `theatre_gabarit`, `theatre_contrats`, `theatre_interfaces`.

## 6. Sous-lots — une porte chacun

| Lot | Contenu | Porte |
|---|---|---|
| **L4a** | paquet généré, contrat, logique sans roues (fil, envoyer, coupe, ordres, STOP, GO, battement), rendu Pillow des écrans Régie, playlists dans le catalogue, service de sim | David joue un fil et donne un ordre en sim, depuis l'écran simulé |
| **L4b** | chemin roues (décisions 17 à 22), épreuve de fumée complète, **relecture adverse Fable** | fumée verte ; relecture sans bloquant |
| **L4c** | page scène : la grande paire STOP / GO allumée selon l'état (retour du 29/11, affichage seul), topic `ticket`, captures de la tuile Appareils | David retrouve l'état d'un coup d'œil sur la page scène |
| **L4d-1a** | logiciel, en sim, sans matériel (§12.1) : le battement de la chaîne roues `roues/battement` et la liaison qui se lit dessus, armement refusé sans lui (T2), 8e cause « liaison perdue » (T1), un seul écrivain de `cmd_vel_remote` (D24), tests de nœud du deadman et de `wheels_node` (D18), arrêt du nœud gravé au gabarit (T3), machines `gant-*` supprimées (D26), protocole caméra réécrit | fumée verte ; **relecture adverse Fable** sans bloquant ; robot redéployé hors robot |
| **L4d-1b** | matériel (§12.2), quand David a le Pi `c`, l'écran, le gant et les faders : essai d'écran (décision 4), pilotes écran et toucher, firmwares CircuitPython et pilotes série du gant et des faders, entrée `machines/telecommande`, déploiement Ansible en une commande, « Éteindre la télécommande », repos des faders mesuré (T4), repli éprouvé | protocole caméra 4/4 avec les faders (C1 à C4) avant tout roulage |
| **L4d-1c** | ce que #106 n'a pas livré de L4d-1b (D43, §13) : les quatre pilotes matériels (écran, toucher, faders, gant), les deux firmwares, le calibrage, « Éteindre », T3 mesuré, D40 à D42 ; cinq sous-lots c-0 à c-4 | une porte par sous-lot (§13.7) ; relecture adverse Fable en c-2 ; le protocole caméra vient après |
| **L4d-2** | firmware du boîtier à manche (son pilote hôte est celui de L4d-1b, décision 35) | boîtier fabriqué ; protocole caméra 4/4 avant tout roulage |

L4a à L4c se font en sim, sans attendre le matériel.

## 7. Interdits

Aucun changement de `twist_mux`, du deadman, de `didier_corps_sur` ni de la chaîne d'arrêt du
robot. **Deux exceptions, en L4d-1a seulement, écrites au §12.1** : le deadman publie un battement
(décision 26, aucun de ses deux rappels ne change) et `wheels_bridge` perd sa branche vers
`cmd_vel_remote` (décision 29). Aucune publication sur les topics de mouvement du vrai robot depuis un agent. Aucune règle dans
le rendu : une règle vit dans `logique.py` ou n'existe pas.

## 8. Hors L4

L'impro, l'atelier (moniteur des membres), l'écran du gant, le second gant, la conduite depuis la
page scène, le coup-de-poing W1, l'arrivée de `didier_jeu` sur le vrai robot.

## 9. Replis décidés d'avance

- Pillow n'atteint pas une cadence suffisante sur le framebuffer : pygame sur le même framebuffer
  (décision 4).
- Les deux copies de playlists divergent : l'implémenteur montre le diff à David, qui choisit.
  **Tranché par David le 29/11** : `didier20_bis.json` = la version legacy (17 répliques « darknet » de
  plus), copiée dans `data/json/playlists/` ; `pub1.json` = la version de `data/`. La variante legacy de
  `pub1.json` (entrée 1 en `"random animation": "bonjour"`) se retrouve par
  `git show 5e3646d1:legacy/dadou_control_ros/json/playlists/pub1.json`, même après la suppression de `legacy/`.

## 10. Risques

- **Sur le vrai robot, STOP, GO et Ordres n'ont pas d'effet de jeu** tant que `didier_jeu` n'y
  tourne pas (fait 3). La télécommande neuve y apporte le fil, la conduite et l'arrêt des roues.
- **Sans homme-mort, un manche armé reste dangereux** : la décision 19 réduit la fenêtre, elle ne
  la ferme pas.

## 11. Réponses de David (29/11, soir)

| # | Question | Réponse |
|---|---|---|
| 1 | Un paquet au lieu de trois (décision 1) ? | **oui** |
| 2 | Afficheur ? | **sur le Pi, sans interface graphique**, le plus simple et le plus robuste : Pillow vers le framebuffer, toucher par evdev (décisions 3 et 4) ; **validé** (« commence ») |
| 3 | Abandon du double de l'écran dans la page scène (décision 5) ? | **abandonné** (« c'est ok ») |
| 4 | STOP IMPRO réservé mais sans effet tant que l'impro est gelée ? | **oui** |
| 5 | « Éteindre la télécommande » depuis l'écran ? | **oui, dans L4d** |
| 6 | Un Twist nul en tête du STOP de la page scène (question du 28/11) ? | **non** : le STOP du gant suffit ; la page scène n'est pas modifiée (décision 12) |

---

## 12. L4d-1, coupé en deux (amendement du 30/11)

La revue d'architecture n° 2 ([`revues/2026-11-30-revue-2.md`](revues/2026-11-30-revue-2.md) §6.2)
a demandé la coupe : L4d-1 portait le matériel, quatre retours de la relecture de L4b et trois
dettes de la revue, et c'est le lot où la télécommande touche le vrai robot pour la première fois.

- **L4d-1a** : tout ce qui se décide et se prouve sans matériel, en sim. Il touche le côté robot
  de la chaîne roues (deux exceptions au §7) : **Opus au minimum, relecture adverse Fable avant la
  fusion**.
- **L4d-1b** : le Pi `c`, l'écran, le gant, les faders. Il ne commence qu'une fois L4d-1a fusionné
  et le robot redéployé avec lui. Opus au minimum (les pilotes du manche et du gant sont sur le
  chemin roues).

Les décisions continuent la numérotation du §2. Trois d'entre elles attendaient un mot de David
(§12.3) : il a répondu oui aux trois le 30/11 (T17) ; elles sont écrites dans la forme recommandée.

### 12.0 Faits relevés le 30/11 (branche `spec-l4d1`, sur `l4c` et `revue-archi-2`)

1. **Le vrai robot roule par `cmd_vel`.** `robot_config.py:48` : `WHEELS_CMD_VEL_ENABLED = True`.
   `wheels_node` est donc `WheelsCmdVelNode` : abonné à `cmd_vel`, il applique le Twist au PWM et
   garde un deadman local de 400 ms, contrôlé toutes les 100 ms. `robot_app.launch.py` inclut
   `drive.launch.py` : `twist_mux`, `corps_sur`, `twist_deadman` et `wheels_bridge` tournent déjà
   sur le Pi robot (`machines/robot/machine.yml`, `noeuds_attendus`).
2. **Rien ne dit à la télécommande que le robot l'entend.** `corps/etat` n'a qu'un écrivain,
   `didier_jeu` (`jeu_node.py:137`), qui ne tourne qu'en domaine 43. Aucun topic périodique ne
   sort de la chaîne roues. `corps_sur/etat` existe sur le vrai robot, mais son nœud sort sur une
   configuration refusée, et la télécommande est justement le chemin qui ne dépend pas de lui.
3. **L'armement passe sans robot.** `logique.py:415` ne refuse que la liaison `perdue` ; `absente`
   (jamais rien reçu) arme. Sans conséquence aujourd'hui : le pilote `materiel` est muet.
4. **Le second écrivain de `cmd_vel_remote`.** `wheels_bridge_node.py:45,80-83` y envoie tout
   `wheels` dont `anim` est faux, jusqu'à 1,0 m/s (`:32`). Qui publie un tel message :
   l'ancienne télécommande (faders `sliders_mapping.py:87` ; touches `button_config.py:92-96`, où
   `forward` vaut 0,5, soit 0,5 m/s ; réglette de vitesse `small_config.py:75` ; `{wheels: stop}`
   de la fenêtre des playlists) et `machines/robot/scripts/validate-cmdvel-protocol.sh:25`, dont
   les quatre épreuves du protocole caméra passent par là. **Rien dans `packages/`, rien dans les
   épreuves de `machines/sim/`.** *(Faux, relevé par la relecture adverse de L4d-1a, B1 :
   `animations_node.send_msgs` publie `"stop"` sur `wheels` avec `anim` faux à chaque fin de
   séquence et à chaque `animation false` — c'était le zéro immédiat qui arrêtait les roues d'une
   séquence. Rétabli, voir « Précisé L4d-1a ».)* Le `speed_factor` du pont (`:42`) ne se règle que par cette
   branche, et il s'applique aussi aux Twist des animations.
5. **Aucun roulage du vrai robot n'est permis aujourd'hui**, ni avec l'ancienne télécommande ni
   avec la neuve : depuis le namespace (L1b), le protocole caméra est à rejouer
   (`operations.md:31` et `:81-83`).
6. **Arrêt du nœud.** Le gabarit prend SIGINT et SIGTERM et publie les zéros. `ros2 launch`, lui,
   sort sur SIGTERM sans arrêter ses enfants (T3, relecture de L4b), et l'ignore quand il est le
   PID 1 (mesuré le 28/11). Sur un Pi : `launch-ros-in-docker.sh` finit par `exec ros2 launch`,
   le compose ARM n'a pas de `pid:` ; le launch est donc le PID 1 du conteneur, et si le PID 1
   meurt le noyau tue tout le conteneur. Ansible relance par `docker compose up -d
   --force-recreate` (`roles/conteneur`), le service s'arrête par `docker stop` : les deux
   envoient le `stop_signal` du compose, SIGINT. En sim, `pid: "service:monde"` : le launch n'y
   est pas PID 1.
7. **Les gants ne sont pas des machines.** `machines/gant-droit` et `gant-gauche` décrivent des Pi
   qui lanceraient `controller_node`. Dans l'ancienne télécommande, un gant est un Pico branché en
   USB série (`control_config.py:229-241`), firmware CircuitPython dans
   `legacy/dadou_control_ros/controller/circuit_py/` : une ligne `<x>` par touche, aucun signe de
   vie. Aucun gant n'est connecté.
8. **Les faders.** Trame de 2 ou 4 chiffres ASCII (10 à 99), 9 600 bauds, sans somme de contrôle ;
   le firmware n'est pas dans le dépôt, et rien ne dit qu'il émet au repos, ce que la règle
   « manche muet depuis 200 ms » exige.
9. **Tests de la chaîne roues côté robot.** `test_twist_deadman.py` (4 tests de la classe pure) et
   `test_wheels.py` (13 tests de l'action). Aucun test des deux nœuds. Le procédé du dépôt pour
   tester un nœud sans ROS : rclpy factice (`test_director_node.py`).
10. **Geler un processus dans une épreuve** a un précédent : `pkill -STOP` puis `-CONT`
    (`validate-rehearsal-faults.sh:76-78`).

### 12.1 L4d-1a — logiciel, en sim, sans matériel

#### Le signal de vie du robot

26. **`roues/battement`, publié par `twist_deadman`** (question 1). `std_msgs/Empty`, 5 Hz, sans
    fiabilité (best effort), profondeur 1, jamais latché ; nom relatif. Le nœud gagne un éditeur
    et **un second minuteur** de 200 ms, sur l'horloge **monotone** du système et non celle du
    nœud : le signal dit « ce processus vit et je l'entends », il ne doit pas ralentir avec Gazebo
    (0,49 du temps réel déjà mesuré, `operations.md` : une sim lente ferait clignoter la liaison). Ses deux
    rappels existants (`listener_callback`, `timer_callback`) ne changent pas d'un caractère.
    Pourquoi lui :
    - il tourne déjà sur le Pi robot et en sim, lancé par le même `drive.launch.py` ;
    - c'est le dernier maillon ROS avant les roues, et la seule couverture d'une radio perdue
      (D18). S'il se fige, son battement s'arrête avec lui et la télécommande désarme : aucun
      autre producteur ne donne cette garantie ;
    - ce n'est pas un superviseur : le sens est robot vers télécommande, personne côté robot ne
      l'écoute, rien ne s'arme dessus.

    Le nom est écrit en littéral dans le nœud, comme `cmd_vel_mux` (`didier_drive` ne dépend pas
    de `theatre_contrats`), et gravé égal à `theatre_contrats.topics.ROUES_BATTEMENT` par un
    test : un nom de plus dans D4. `roues` entre dans `ESPACES_RESERVES`.
27. **La liaison se lit sur ce battement, le jeu sur `corps/etat`.** Aujourd'hui un seul signal
    porte les deux ; ils se séparent, sans changer un seuil existant.

    | | Liaison (`roues/battement`) | Jeu (`corps/etat`, inchangé) |
    |---|---|---|
    | `ok` | reçu depuis 1,0 s au plus | reçu depuis 3 s au plus |
    | `perdue` / `perdu` | déjà reçu, plus depuis 1,0 s | déjà reçu, plus depuis 3 s |
    | `absente` / `absent` | jamais reçu | jamais reçu |

    - **Tout ce qui part vers le robot exige la liaison `ok`** : armer, Envoyer, BUG, C'EST MOI,
      REGARD LIBRE, luminosité, ordres, GO. `absente` refuse comme `perdue` (refus
      `liaison_absente`, « refusé : aucun retour du robot »). C'est le « armement refusé sur le
      vrai robot tant que le signal n'existe pas » (T2), obtenu sans cas particulier : un robot
      déployé sans L4d-1a ne bat pas.
    - **STOP et Coupe ne sont jamais refusés**, comme aujourd'hui.
    - **Ordres et GO exigent en plus le jeu** : `absent` et séance inconnue donnent « pas de jeu
      sur ce robot » (inchangé) ; `perdu` donne un refus neuf, `jeu_perdu`, « refusé : le jeu ne
      répond plus ». Armer et Envoyer n'en dépendent pas.
    - **Le voile** ne s'affiche que liaison `perdue`. Liaison `absente` : pied « Liaison · aucun
      retour du robot ». Le témoin `liaison` de l'état publié et la coche « robot » de l'écran
      Prêt suivent la liaison ; le verrou de David et la coche « corps sûr » suivent le jeu.

    1,0 s pour 5 Hz : les chiffres du battement du superviseur (`theatre_contrats/topics.py`),
    déjà dans la maison. La constante vit dans `logique.py` (`LIAISON_PERIMEE_MS = 1000`), la
    période dans le nœud ; `topics.py` documente les deux.
28. **8e cause de désarmement : liaison perdue** (T1). Dans `_surveiller`, après « écran figé » et
    « manche muet » (la cause la plus proche est dite la première), avant « 10 s au centre » :
    liaison autre que `ok`, désarmement ordinaire (cinq Twist nuls, `jeu/console` stop,
    anti-rebond de 1 s, bandeau « manche désarmé : liaison perdue »). **Rien ne réarme seul** :
    au retour du lien, David ramène le manche au centre et touche « Armer ».
    Ce que ça garantit : le robot s'arrête à 400 ms (deadman), la télécommande désarme au plus
    tard 1,05 s après le dernier battement reçu ; un lien revenu après ne fait plus repartir
    Didier. Limites assumées, écrites au README du paquet :
    - une coupure de moins d'une seconde : Didier s'arrête à 400 ms et repart au retour, manche
      encore en main ;
    - un lien coupé dans un seul sens (la télécommande entend le robot, pas l'inverse) : le
      deadman arrête, la télécommande reste armée ;
    - `cmd_vel_remote` est publié en fiable, profondeur 10 : au retour d'un lien, jusqu'à dix
      Twist en attente partent d'un coup. Après un désarmement les cinq derniers sont les zéros :
      l'à-coup dure quelques millisecondes ; C3 (b) le regarde à la caméra.

#### Un seul écrivain sur l'entrée 100 du mux

29. **La branche « télécommande » de `wheels_bridge` est supprimée** (D24, question 2). Le pont
    n'a plus d'éditeur sur `cmd_vel_remote` ; un `wheels` dont `anim` est faux est ignoré et dit
    au journal (un avertissement par seconde au plus), sauf `"stop"`, qui donne un Twist nul sur
    `cmd_vel_anim` (décision de David du 30/11, « Précisé L4d-1a ») ; `speed_factor` disparaît avec la branche
    (fait 4 : les animations sortent à pleine échelle, comme partout où l'ancienne télécommande
    ne tourne pas). La branche `anim` vers `cmd_vel_anim` ne change pas.
    Pourquoi supprimer plutôt qu'écrire une règle de cohabitation :
    - l'entrée 100 contourne le corps sûr ; une règle « jamais les deux en même temps » ne
      tiendrait que par la discipline, et le plafond de 0,25 m/s ne vaudrait que pour l'une ;
    - cette branche ne sert à personne qui roule : aucun roulage n'est permis avant le protocole
      caméra (fait 5), et le protocole se rejoue avec la neuve ;
    - le secours de conduite décidé par David, ce sont les faders, par la neuve (22 bis).

    **Ce que ça retire, à dire à David** : l'ancienne télécommande ne peut plus faire tourner les
    roues, et son `{wheels: stop}` n'a plus d'effet. Ce dernier n'était pas un arrêt : un Twist
    nul sur l'entrée 100, qui masque les autres 0,5 s. L'arrêt d'une séquence par l'ancienne
    reste `animation` `false`, inchangé.
    Gravé : un test lit `packages/` et n'y trouve qu'un éditeur de `cmd_vel_remote`,
    `telecommande_core` ; en sim, l'épreuve le relit dans le graphe (TC21).

#### Tests de nœud (D18)

30. **`twist_deadman_node` et `wheels_node` ont leurs tests de nœud avant le protocole caméra**,
    par rclpy factice, dans `packages/didier_core/test/unit/` (à côté de `test_twist_deadman.py` ;
    leur déménagement chez `didier_drive` est D5, L5). Ils gravent le comportement d'aujourd'hui,
    plus le battement ; ils ne changent aucune règle. Valeurs écrites en dur, jamais recalculées
    avec le code testé.

    `test_twist_deadman_node.py` :
    - un Twist reçu sur `cmd_vel_mux` ressort identique sur `cmd_vel`, dans le même rappel ;
    - jamais nourri : un Twist nul à chaque tic ;
    - nourri à t = 1 000 ms : rien au tic de 1 400, un nul à 1 401 puis à **chaque** tic suivant ;
    - l'horloge est celle du nœud (`get_clock`), pas l'heure du système ;
    - noms relatifs `cmd_vel_mux` et `cmd_vel`, type Twist, profondeur 10, tic de 50 ms,
      `timeout_ms` 400 par défaut ;
    - `roues/battement` : un `Empty` par appel du second minuteur (200 ms, horloge monotone),
      nourri ou non, expiré ou non ; QoS best effort, profondeur 1 ; nom égal au contrat.

    `test_wheels_node.py` :
    - `WHEELS_CMD_VEL_ENABLED` vaut vrai dans `robot_config` et `main` construit alors
      `WheelsCmdVelNode` ;
    - abonnement relatif `cmd_vel`, type Twist ; un Twist (0,2 ; 0,5) appelle
      `apply_twist(0.2, 0.5)` ;
    - le minuteur (100 ms) appelle `process` ; une exception de `process` est journalisée et le
      tic suivant l'appelle encore ;
    - de bout en bout avec un faux PCA9685 et une horloge pilotée : un Twist, puis le silence ;
      au premier tic après 400 ms les deux PWM sont à 0.

    Contrôle par mutation, à noter dans la PR, chaque mutation devant rougir au moins un test :
    retirer la republication, publier le nul une seule fois, 400 changé en 4 000, horloge murale
    à la place de celle du nœud, battement retiré, battement conditionné à l'état du deadman,
    `process` retiré du minuteur, `apply_twist` aux arguments inversés.

#### Arrêt du nœud (T3)

31. **T3 se ferme au déploiement, par construction : sur un Pi, le launch d'un appareil est le
    PID 1 de son conteneur.** Tué, quel que soit le signal, il emporte tout le conteneur (fait
    6) : un nœud orphelin et armé ne peut pas exister, et le deadman du robot couvre l'absence
    de zéros. L'arrêt propre, lui, passe par SIGINT, que le launch relaie. Trois conditions, dont
    deux sont neuves au gabarit (`verifier_appareil`, geste G8) :
    - `stop_signal: SIGINT` dans le compose ARM (déjà gravé) ;
    - **pas de `pid:` dans le compose ARM** (neuf) ;
    - **la dernière commande du script d'entrée est `exec ros2 launch`** (neuf).

    La sono et la télécommande les passent déjà. Rien n'est ajouté au nœud ni au launch : une
    protection de plus dans le nœud (se tuer à la mort du parent) doublerait une garantie du
    noyau. Reste connu, hors Pi : en sim le launch n'est pas PID 1 (`pid: "service:monde"`) ;
    l'arrêt du service y passe par SIGINT et TC22 l'éprouve. Hors conteneur, le pilote `materiel`
    n'a ni écran ni toucher : on ne peut pas armer. La mesure sur le vrai Pi (arrêts du service,
    redéploiement, extinction, manche armé) est en L4d-1b (décision 41).

#### L'ancienne télécommande et les gants (D26)

32. **Les machines `gant-droit` et `gant-gauche` sont supprimées**, avec les groupes `glove-left`
    et `glove-right` de `deploy/hosts` et leurs lignes de `test_arborescence.py` et de
    `machines/README.md`. Un gant est un périphérique USB de la télécommande (fait 7, §3), pas un
    Pi : ces entrées décrivent un montage qui n'existe plus et ne déploieraient que l'ancienne.
    Le gant revient en L4d-1b comme pilote série (décision 36).
    **L'ancienne télécommande reste le repli** jusqu'à la fin de L4d-1b (§1, question 3 : oui), avec
    un périmètre écrit dans `operations.md` : le fil, les animations, le visage ; **plus la conduite**
    (décision 29). Sa suite CI et les trois tests du cœur qui lisent ses
    compose restent tant qu'elle reste. `machines/telecommande/machine.yml` n'est pas touché en
    L4d-1a ; le repli est éprouvé sur le Pi en L4d-1b (décision 42).

#### Le protocole caméra, réécrit

33. **`validate-cmdvel-protocol.sh` ne publie plus aucun mouvement.** Ses quatre épreuves passaient
    par la branche supprimée (fait 4). Le fichier garde son nom et sa place (dix-sept fichiers
    le citent) ; il devient le guide et le lecteur de preuves du protocole de L4d-1b : il
    annonce chaque geste, David le fait aux faders, le script lit `robot.log` et les topics et rend
    le verdict. Il garde ce qui n'est pas un mouvement : le verrou `e_stop` et la mort du deadman.

    | | Geste de David (roues hors sol, caméra en face) | Attendu |
    |---|---|---|
    | **C1** conduire | armer, pousser les deux faders, les croiser, lâcher ; refaire à 40 % de vitesse manuelle | sens des roues juste (avant, arrière, gauche, droite) ; PWM du plafond 0,25 m/s puis réduit ; arrêt au lâcher |
    | **C2** repos des faders (T4) | armer, dix allers et retours au centre sans regarder, puis ne plus toucher | aucune roue ne tourne faders lâchés, dix fois sur dix ; « 10 s au centre » désarme |
    | **C3** on coupe, faders poussés | (a) `e_stop` verrouillé puis levé ; (b) Wi-Fi de la télécommande coupé 10 s ; (c) service de la télécommande arrêté | (a) aucune roue sous verrou ; (b) arrêt en moins de 1 s, écran « liaison perdue », **pas de reprise au retour** ; (c) arrêt en moins de 1 s |
    | **C4** en dernier, destructif | `twist_deadman` tué en plein mouvement | coupure locale de `wheels_node` en moins de 1 s ; télécommande désarmée « liaison perdue » ; puis service du robot relancé |

    Le texte complet va dans `operations.md` (§ protocole caméra) ; le verrou L1b y renvoie.
    Aucun agent ne publie sur un topic de mouvement du vrai robot (§7, inchangé).

#### Ce que L4d-1a supprime

| Supprimé | Pourquoi c'est sûr |
|---|---|
| L'éditeur `cmd_vel_remote` de `wheels_bridge`, sa branche `anim` faux, `speed_factor` | décision 29 ; le seul éditeur de `wheels` hors animation dans `packages/`, `animations_node`, n'y envoie que `"stop"`, qui reste un zéro immédiat, sur `cmd_vel_anim` (B1, décision de David du 30/11) ; aucun dans la sim |
| La conduite par l'ancienne télécommande (faders, touches, réglette de vitesse, `{wheels: stop}`) | aucun roulage permis avant le protocole caméra ; le secours est aux faders de la neuve |
| Les quatre épreuves `ros2 topic pub … wheels` du protocole caméra | décision 33 : remplacées par C1 à C4, aux faders |
| `machines/gant-droit/`, `machines/gant-gauche/`, les groupes `glove-*` de l'inventaire | décision 32 : aucun gant connecté, aucun Pi de gant |
| L'armement et les envois avec une liaison `absente` | décision 27 |
| La liaison lue sur `corps/etat` ; « liaison perdue n'est pas une cause » (précisé le 29/11) | décisions 27 et 28 |

Ni le STOP ni son chemin ne bougent. Les chemins roues qui restent : la télécommande neuve sur
`cmd_vel_remote`, les trois entrées autonomes par le corps sûr.

#### Épreuve de fumée

Tout par rclpy, dans l'épreuve `telecommande` ; aucun `ros2 topic pub`. L'arrêt du service reste
en dernier. `packages/didier_drive/` entre dans ses `chemins` (le deadman fait sa liaison) ;
`attendu` passe à 22.

- **TC2, étendu** : `roues/battement` arrive à 4 Hz au moins sur 3 s d'horloge murale ; le témoin
  `liaison` est vrai.
- **TC19, liaison perdue** : armé, manche poussé, `pkill -STOP` de `twist_deadman` (repère : cet
  instant). Cinq Twist nuls sur `cmd_vel_remote` en 1,5 s au plus, puis plus rien ; témoins
  `manche` et `liaison` faux ; « Armer » touché pendant la coupure : refus `liaison_perdue`.
- **TC20, le lien revient** : `pkill -CONT`, manche toujours poussé. Témoin `liaison` vrai en 1 s
  au plus ; **aucun Twist non nul sur `cmd_vel_remote` pendant 3 s** ; `cmd_vel` nul à la fin.
  Puis manche au centre, « Armer », pousser : Didier avance (le réarmement à la main marche) ;
  « Lâcher ».
- **TC21, un seul écrivain** : le graphe ne connaît qu'un éditeur de `cmd_vel_remote`, le nœud
  `telecommande`.
- **TC22** : l'arrêt du service (l'ancien TC19).

Geler le deadman fige aussi `cmd_vel` : en sim, Gazebo garde la dernière consigne et Didier
dérive le temps du gel (2 s). C'est un artefact du banc, dit dans l'en-tête de l'épreuve ; sur le
robot, le deadman local de `wheels_node` coupe (C4). L'épreuve ne juge pas la position.

#### Tests exigés

- `logique.py` : la table de la décision 27 ligne à ligne ; la 8e cause à 1 000 ms (armé) et
  1 001 ms (désarmé) du dernier battement, horloge injectée ; pas de réarmement au retour ;
  l'ordre des causes ; chaque règle contrôlée par mutation. Les tests qui armaient sans liaison
  reçoivent un battement.
- Contrat : `ROUES_BATTEMENT`, son type et sa QoS des deux côtés ; `std_msgs` au `package.xml` de
  `telecommande_core`.
- Rendu : les images de référence ne changent pas (aucun écran neuf).
- Pont : `wheels` avec `anim` vrai sort sur `cmd_vel_anim` comme avant ; avec `anim` faux, rien ne
  sort ; le nœud n'a pas d'éditeur `cmd_vel_remote` (rclpy factice).
- Gabarit : les deux conditions neuves de G8, chacune rougie par un compose ou un script fautif.
- Décision 30 pour les deux nœuds.

#### Documentation du lot, critère de fin

`README.md` de `telecommande_core` (liaison, huit causes, limites), `machines/telecommande/README.md`,
`theatre_contrats/topics.py`, en-têtes de `drive.launch.py` et de `twist_mux.yaml` (un écrivain),
`operations.md` (protocole C1 à C4, périmètre du repli), `machines/README.md`, `README.md`,
`chantiers.md`, `tickets.md`.

**Fin de L4d-1a** : suites vertes ; fumée verte (épreuve `telecommande` 22/22, `corps_sur`,
`pannes` et `chantiers` rejouées, puisque `didier_drive` change) ; **relecture adverse Fable sans
bloquant**, sur le diff et sur cette section ; robot redéployé sur le Pi de rechange hors robot
(`deploy-pios.yml -e target_group=robot`, `ecart-pi.sh robot` vert, `/didier/roues/battement` vu
à 5 Hz depuis le PC).

### 12.2 L4d-1b — matériel

Quand David a sur l'établi le Pi `c`, l'écran 3,5" ILI9486 480 × 320 tactile, un gant et le
boîtier à faders. Un fait faux sur pièce : l'implémenteur s'arrête et le rapporte.

34. **Essai d'écran, borné à 2 h, avant d'écrire un pilote** (décision 4). Trouver l'overlay qui
    donne un framebuffer de 480 × 320 sans bureau (`multi-user.target`), y copier les neuf images
    de référence, lire le toucher par evdev. Mesures notées dans `operations.md` : images
    complètes par seconde (rendu Pillow, conversion, copie), délai entre le doigt et l'événement.
    - 5 images par seconde ou plus, toucher sous 200 ms : on garde `rendu_ms: 200` ;
    - entre 2 et 5 : `rendu_ms` monte, 500 au plus (sa borne) ;
    - sous 2 : repli pygame (§9), sans toucher ni au cœur ni au rendu.
35. **Une seule trame pour le manche, quel que soit le boîtier.** Les faders reçoivent un
    firmware CircuitPython (`atelier/firmware/faders/code.py`) qui émet la trame du boîtier,
    `R;seq;gauche;droite;00;crc8`, 50 Hz, sans condition, zone morte appliquée à bord. Elle
    apporte ce qui manque à l'ancienne (fait 8) : émission au repos, numéro de séquence, CRC.
    `manche.modele` dit seulement comment lire les deux axes.
    - `remote_protocol.py` déménage dans `telecommande_core/pilotes/` (un paquet ROS n'importe
      rien d'`atelier/`) : une seule copie, que le script de flash pose sur le Pico avec
      `code.py` ; ses 39 tests suivent dans le paquet.
    - Pilote hôte `manche` : pyserial sur `/dev/didier-manche` (règle udev sur le numéro de
      série, comme le lidar), `decode_frame`, axes divisés par 1 000. Trame refusée : elle ne
      compte pas. Port absent ou perdu : santé `absent`, nouvel essai chaque seconde ; le cœur
      voit un manche muet.
    - Conséquences : l'ancienne télécommande ne lit plus ce boîtier (elle ne conduit plus,
      décision 29) ; l'ancien firmware est copié dans `atelier/firmware/faders/ancien/` avant
      le flash s'il est lisible ; **L4d-2 n'a plus de pilote hôte à écrire**.
    - `machines/telecommande/telecommande.yaml` passe à `modele: faders`. La sim lit ce fichier :
      l'épreuve lit le modèle et pousse `{"gauche", "droite"}`.
36. **Le gant : un état à 20 Hz, pas une ligne par touche.** Trame `G;seq;touches;crc8`, même
    grammaire et même CRC, dans le même module ; `touches` est un masque : SUIVANT, STOP, STOP
    IMPRO, C'EST MOI, REGARD LIBRE. Le pilote hôte rend une action par front montant. L'état
    répété donne ce que la ligne par touche n'a pas : un gant débranché se voit (santé `absent`,
    coche « gant » de l'écran Prêt), et le STOP du gant doit pouvoir se vérifier avant de jouer.
    Firmware `atelier/firmware/gant/code.py`, repris du clavier matriciel de l'ancien
    (`circuit_py/`), sans l'accéléromètre ; `/dev/didier-gant`. Un seul gant (§8).
37. **Pilotes écran et toucher.** Écran : le chemin du framebuffer dans `telecommande.yaml`
    (`ecran.fb`), taille et profondeur relues au démarrage ; autre chose que 480 × 320 : santé
    `erreur`. Toucher : evdev, calibration mesurée aux quatre coins et écrite dans
    `telecommande.yaml` ; **un toucher part à l'appui**, pas au relâchement (STOP agit tout de
    suite), un seul par contact.
38. **`machines/telecommande` devient l'entrée du gabarit** (décision 24). `machine.yml` neuf :
    les quatre paquets, `launch_cmd`, `sentinelle_build`, `noeuds_attendus`
    (`/didier/telecommande`), `sha_deploye`, règles udev, unité d'extinction. Compose ARM : accès
    aux périphériques par classe (`device_cgroup_rules` : séries USB, entrées, framebuffer) et
    `/dev` monté en lecture seule, jamais `privileged`. Le commentaire de L4a (« `devices:`
    nommés ») est remplacé : un périphérique nommé et absent empêche le conteneur de démarrer,
    donc le STOP de l'écran. **Critère : le conteneur démarre sans gant ni faders et les retrouve
    au branchement, sans redémarrage.** L'overlay de l'écran et la cible sans bureau passent par
    `config-hote`, étendu de façon générique (aucun rôle par appareil). `test_gabarit.py` passe à
    `assert not gestes` ; les trois listes de `test_arborescence.py` reçoivent la machine.
39. **Déploiement en une commande** : `ansible-playbook -i hosts deploy-pios.yml -e
    target_group=control`, puis `./ecart-pi.sh control` vert, `attendu/control.txt` gravé. Aucun
    geste avant ni après, sauf un redémarrage si l'overlay vient de changer, que le playbook
    annonce. Prouvé en rejouant sur un `~/ros2_ws` effacé.
40. **« Éteindre la télécommande »** (réponse 5 du §11). Une 4e ligne de l'écran Réglages ouvre
    une confirmation (10e écran, image de référence) : « Éteindre » et « Retour », hors de la
    zone de la ligne touchée (leçon de Lâcher / Armer). L'action `eteindre` n'est acceptée que de
    l'écran ; elle désarme d'abord (zéros, `jeu/console` stop), puis appelle une 5e famille de
    pilotes, `hote` : en sim elle note la demande, sur le Pi elle écrit un fichier dans un dossier
    monté. Une unité systemd `.path` versionnée (`machines/telecommande/systemd/`) le voit et
    éteint l'hôte ; Docker arrête le conteneur par SIGINT. Le conteneur n'a aucun droit sur
    l'hôte. **L'unité ne s'essaie qu'avec un faux `systemctl` en tête du PATH** (`CLAUDE.md`) ;
    la vraie extinction, c'est le doigt de David.
41. **Repos des faders (T4) : mesurer, puis régler à bord.** Un fader n'a pas de ressort. Le
    script de mesure lit la trame brute pendant que David fait dix retours au centre sans
    regarder, par fader. La zone morte **du firmware** vaut le plus grand écart mesuré plus cinq
    points de la demi-course, dix au moins ; elle est ré-étalée (`apply_deadzone`), et le cœur
    garde ses 10 % par-dessus. La marge qui manquait (à 11 %, armé pour toujours à 1,6 cm/s) vient
    de là, pas d'un réglage de plus dans le cœur. Au-delà de trente points : on s'arrête, les
    faders ne tiennent pas un centre à l'aveugle, David tranche (repère sur le boîtier). Jugé par
    C2. Sur le Pi, on mesure aussi T3 : manche armé, cinq zéros vus depuis le PC à l'arrêt du
    service, au redéploiement et à « Éteindre ».
42. ~~**Le repli, éprouvé avant de réécrire `machine.yml`**~~ **Sans objet** (D26) : David a répondu
    oui à la question 3 le 30/11 — l'ancienne est supprimée à la fin de L4d-1b, le repli réel est la
    page scène, éprouvée chaque nuit.
43. **T14** : pas de retour de luminosité côté robot (un contrat de plus dans le nœud des lumières
    pour une ligne d'écran). L'écran affiche « — » tant qu'on n'a pas appuyé, puis la valeur
    envoyée.

**Porte de L4d-1b** : `ecart-pi.sh control` vert ; protocole caméra **C1 à C4, 4/4**, avec les
faders, avant tout roulage ; relecture adverse Fable des deux pilotes série et du firmware.

**Ce que David fait** :

1. Poser sur l'établi le Pi `c` avec l'écran monté, le boîtier à faders et un gant, branchés en
   USB sur le Pi ; allumer.
2. Tenir le bouton BOOT de chaque Pico en le rebranchant, à la demande (pose de CircuitPython).
3. Un quart d'heure de mesures : toucher les quatre coins de l'écran, dix retours au centre de
   chaque fader sans regarder, montrer les cinq touches du gant.
4. Le protocole caméra, une demi-heure : Didier roues hors sol, caméra en face, les gestes de C1
   à C4 que le script annonce.
5. Toucher « Éteindre » une fois.

### Précisé L4d-1b (01/12, relevés sur le Pi `c` ; la spec reste fermée)

- **Matériel branché** : Pi 4 Rev 1.2, Raspberry Pi OS Lite trixie, noyau 6.18 ; écran = Waveshare
  « 3.5inch HDMI LCD » (corrigé le 01/12 sur la carte) : l'**image passe par le HDMI** (EDID lu comme
  un 1280 × 720 générique), seul le **toucher XPT2046** est sur le GPIO, en SPI ; gant = Raspberry Pi
  Pico, CircuitPython 9.2.4 ; faders = Waveshare RP2040-Zero, CircuitPython 8.2.6. Les deux anciens
  firmwares sont copiés dans `atelier/firmware/{gant,faders}/ancien/` : celui du gant (module `keypad`)
  n'est **pas** celui de `legacy/…/circuit_py/` (`adafruit_matrixkeypad`), c'est lui que reprend la
  décision 36.
- **Écran (décision 34)** : pas d'overlay d'affichage. Le HDMI est forcé en 720 × 480 à 60 Hz par
  `video=HDMI-A-1:720x480@60` dans `cmdline.txt` (`cmdline_txt` du `machine.yml` ; 480 × 320 forcé =
  « no signal », vu le 01/12 ; le dessin en 480 × 320 est agrandi dans `/dev/fb0`) : sous KMS
  (`vc4-kms-v3d`), les `hdmi_group`/`hdmi_mode`/`hdmi_cvt` de `config.txt` que donne le wiki Waveshare
  ne valent que pour le firmware. Le framebuffer de la télécommande est donc `/dev/fb0`. Si KMS refuse
  ce mode (horloge pixel basse), on le voit à `virtual_size` et on revient ici. Le premier essai
  (overlay `piscreen`, `fb1`, « 31 images/s ») écrivait dans le framebuffer d'un écran SPI absent : nul.
- **Toucher** : overlay `ads7846` du noyau, `cs=1`, PENIRQ sur **GPIO25** (0 interruption sur GPIO17
  pendant 70 s de toucher ; GPIO25 lu haut avant tout overlay), paramètres du wiki Waveshare sauf
  `keep_vref_on` (inconnu de l'overlay du noyau : il vise l'overlay maison `waveshare-ads7846`, à
  télécharger, écarté) et l'espace de « ymax =3900 ». **Remplacé le 02/12** (dalle résistive en
  panne, T42), voir le point suivant.
- **Écran remplacé (02/12, T42)** : KeDei **KD0350AV02** (« 3.5 HDLCD USB Touch »), enfiché sur le
  GPIO qui l'alimente (plus stable que le KD0350BV01 essayé le matin, dont le toucher capacitif USB
  `1a86:e5e3` marche aussi mais demande un câble). Image en HDMI ; EDID : 720 × 480 (natif), 640 × 480,
  720 × 400 ; le `video=HDMI-A-1:720x480@60` déjà posé convient (framebuffer 720 × 480, 26 images/s).
  Aucun périphérique USB. Toucher **XPT2046 sur SPI0 CE0** (CE1 muet), PENIRQ sur **GPIO25** ; lu en
  direct par spidev : repos x=0, y=4095, z1≈0, z2≈4090, appui z1 jusqu'à 1369. Overlay `ads7846`
  chargé à chaud (`cs=0,penirq=25,penirq_pull=2,speed=50000,swapxy=0,xohms=150`) : 82 appuis et 355
  positions en 15 s. **Jamais `pmax`** : avec `pmax=255` (réglage du Waveshare), 22 400 interruptions et
  aucun appui, le pilote rejette tout échantillon dont la résistance calculée dépasse `pmax`. Coins bruts
  (ABS_X, ABS_Y, `swapxy=0`, croix à 20 px des bords du dessin 480 × 320) : haut-gauche 3396, 405 ;
  haut-droite 3484, 3732 ; bas-droite 522, 3734 ; bas-gauche 648, 442 — le brut X est la verticale,
  inversée, le brut Y l'horizontale. `config_txt` = `dtparam=spi=on` +
  `dtoverlay=ads7846,cs=0,penirq=25,penirq_pull=2,speed=50000,swapxy=1,invx=1,xohms=150` : le noyau
  inverse AVANT d'échanger (`touchscreen_apply_prop_to_x_y`), donc c'est `invx` (le brut X) qui redresse
  la verticale devenue ABS_Y. Attendu, **non mesuré** : ABS_X ≈ 420 → 3733 de gauche à droite, ABS_Y ≈
  655 → 3510 de haut en bas. Lien stable `/dev/input/didier-toucher` par le nom « ADS7846
  Touchscreen » (règle udev). Le calibrage brut → pixel n'est écrit nulle part dans
  `telecommande_core` (pilote `materiel` encore absent) : il viendra avec le pilote toucher.
- **`/dev` en lecture seule (décision 38)** : monté sous `/hote/dev`, pas sur `/dev`, qui masquerait le
  `/dev/shm` du conteneur (transport mémoire partagée de DDS). Les chemins des pilotes (`ecran.fb` =
  `/hote/dev/fb0`, `/dev/didier-*`) se lisent donc sous `/hote/dev`.
- **Toucher à 200 ms ou plus avec 5 images/s ou plus** : la décision 34 n'a pas de règle pour ce cas ;
  le script d'essai le signale « à trancher », il ne choisit pas.
- **Domaine 42** : les pilotes matériels restent `absent` tant qu'ils ne sont pas écrits ; sans toucher
  ni manche, aucune action ne part et l'armement est refusé (manche muet), même si un robot publie
  `roues/battement` sur le réseau (le Pi .131 le fait, hors robot, depuis D30).
- **Faders, ancien firmware** (relevé le 01/12) : trame `<GGDD>` à 5 Hz, seulement inverseur fermé,
  chaque fader ramené à 10-99 ; près du haut `<9476>`/`<9477>` (gigue ±1 à droite) ; posés « au
  centre » à la main, sans cran ni repère : `<4748>` sur 30 trames (6 s), soit 7 points sous le milieu
  théorique 54,5, environ 16 % de la demi-course — la zone morte de 10 % refuse l'armement (« pas au
  centre »).
- **T4, décidé le 01/12 : centre calibré.** Le centre se mesure une fois, posé à la main, et se grave
  **par fader** dans `machines/telecommande/telecommande.yaml` ; la zone morte se compte autour de ce
  centre ; un repère physique est tracé sur le boîtier. Les valeurs relevées (47 à gauche, 48 à droite)
  sont dans l'échelle 10-99 de l'ancien firmware : elles se re-mesurent dans l'échelle de la trame
  `R;…` du nouveau (décision 35), et les clés arrivent avec le pilote des faders (`reglages.valider`
  refuse aujourd'hui toute clé inconnue). La décision 41 (dix retours au centre, zone morte du
  firmware) s'applique autour du centre calibré.

### 12.3 Questions à David

Réponse de David le 30/11 (T17) : « oui c'est bon vas y » — oui aux trois, la forme recommandée partout.

| # | Question | Réponse |
|---|---|---|
| 1 | Le signal de vie du robot sort du deadman (`twist_deadman` publie `roues/battement`) : d'accord pour toucher ce nœud, sans changer ses deux rappels ? | **oui** : c'est le seul producteur dont le silence veut dire « le maillon de sécurité ne tourne plus » ; ses tests de nœud arrivent dans le même lot (décision 26) |
| 2 | L'ancienne télécommande ne peut plus faire tourner les roues dès L4d-1a (faders, touches, `{wheels: stop}`) : d'accord ? | **oui** : rien ne roule avant le protocole caméra, et une entrée qui contourne le corps sûr n'a qu'un écrivain, plafonné (décision 29) |
| 3 | Supprimer l'ancienne télécommande à la fin de L4d-1b (protocole caméra 4/4 de la neuve) au lieu d'attendre le premier roulage au sol ? | **oui** : elle ne conduit plus, ne tourne nulle part depuis L4a-2, et le premier roulage attend la refonte électrique. Le repli réel est la page scène, éprouvée chaque nuit ; la décision 42 est sans objet |

---

## 13. L4d-1c — pilotes matériels (spec du 02/12)

La revue d'architecture n° 4 ([`revues/2026-12-02-revue-4.md`](revues/2026-12-02-revue-4.md), D43)
a nommé le reste de L4d-1b : #106 a livré la machine, le déploiement et l'essai d'écran, pas les
pilotes. Sur le Pi `c`, les quatre familles du pilote `materiel` sont `absent` : il n'existe
aujourd'hui aucune télécommande physique en marche. **L4d-1c écrit les quatre pilotes**, ferme ce
que D43 énumère, et s'arrête à la porte du protocole caméra.

Les décisions 35 à 37, 40 et 41 du §12.2 restent la base ; ce qui en change est dit « amendé ». La
numérotation continue (44 et suivantes). Opus au minimum (le manche est sur le chemin roues),
**relecture adverse Fable avant la fusion de c-2**. Les trois questions du §13.9 ont leur réponse
(§13.11, décisions 62 à 66) : la spec est fermée. Un fait du §13.0 faux sur pièce :
l'implémenteur s'arrête et le rapporte.

### 13.0 Faits relevés le 02/12 (branche `spec-l4d1c`, sur `main` 67e7be52)

**Matériel, mesuré le 02/12 sur le Pi `c`** (repris tels quels) :

1. **Pi 4 Rev 1.5, 2 Go**, Ethernet 192.168.1.162. L'ancien Pi Rev 1.2 est écarté (T43).
2. **Écran KeDei KD0350AV02** : image en HDMI, 720 × 480. La télécommande dessine en 480 × 320,
   agrandi × 1,5 dans `/dev/fb0` (`vc4drmfb`, 16 bits). Rendu complet mesuré : **26 images/s** ;
   les dix vues sont identiques aux références.
3. **Toucher XPT2046** en SPI (CE0, PENIRQ GPIO25), overlay `ads7846` avec `swapxy=1,invx=1`,
   **sans `pmax`** (`machines/telecommande/machine.yml:41`) ; lien stable
   `/dev/input/didier-toucher` (`udev/99-didier-telecommande.rules:13`). Coins bruts, croix à
   20 px des bords : haut-gauche 427, 599 ; haut-droite 3764, 507 ; bas-droite 3752, 3572 ;
   bas-gauche 378, 3345. 110 appuis en 30 s ; de l'évènement à l'image affichée : **33 ms en
   moyenne, 60 ms au pire**. Aucun calibrage n'existe dans `telecommande.yaml`.
4. **Faders** : RP2040-Zero, `/dev/didier-manche` (`udev/…rules:9`), ancien firmware : trame
   `<GGDD>` à 5 Hz, inverseur fermé ; centre posé à la main mesuré à 47 / 48 (échelle 10-99). T4
   est décidé : centre calibré, gravé par fader dans `telecommande.yaml`, repère tracé sur le
   boîtier.
5. **Gant** : Raspberry Pi Pico, `/dev/didier-gant` (`udev/…rules:8`), ancien firmware, clavier
   3 × 4.

**Code, lu sur la branche** :

6. **L'interface existe.** Quatre protocoles (`pilotes/base.py:21-45`) et le composite `Pilotes`
   (`:48-53`). Le pilote `materiel` construit quatre `AbsentMateriel` (`pilotes/materiel.py:12-38`).
7. **Tout passe par le tic, à un seul fil.** `logique.py:243-256` lit le manche, le toucher et le
   gant, surveille, publie le Twist, puis dessine. Une exception dans un rappel met les pilotes
   au repos et fait sortir le nœud en code 1 (`theatre_gabarit/noeud.py:218-230`) ; Docker le
   relance (`docker-compose-arm.yml:21`). Un pilote qui lève tue donc le nœud, un pilote qui
   bloque fige le tic.
8. **« Manche muet » est déjà une règle.** Aucune position depuis 200 ms (`logique.py:64`,
   `:457-458`) : armer est refusé (`:442`), armé on désarme (`:485-486`). Une lecture illisible ne
   compte pas (`:99-102`, `:243`).
9. **« Écran figé » aussi.** `_rendu_t` est posé après `afficher` (`:254-256`) ; vieux de plus de
   1 s, il désarme (`:483-484`). Un armement accepté alors que le rendu est vieux est défait dans
   le même tic, avant tout Twist (`:250-253`).
10. **La santé de trois familles ne sort pas du nœud.** Le diagnostic ne lit que les organes de
    l'enveloppe (`theatre_gabarit/noeud.py:88-94`), qui n'en porte que deux, `liaison` et
    `manche` (`logique.py:230-231`). La santé de l'écran, du toucher et du gant n'atteint ni
    `diagnostics` ni la tuile « Appareils » ; seule la coche « gant » la lit (`:637`).
11. **D42, où on en est.** Les trois entrées d'essai ne sont créées qu'avec le pilote `sim`
    (`theatre_gabarit/noeud.py:187-192`, `telecommande_core/noeud.py:21-23`), lui-même refusé hors
    domaine 43 (`theatre_gabarit/pilotes.py:54-56`). `injecter` est vide dans `AbsentMateriel`
    (`materiel.py:24-25`) ; les deux tests qui le disent ne connaissent que cette classe
    (`test/test_pilotes.py:49-54`, `:89-93`).
12. **Les réglages refusent toute clé inconnue** (`reglages.py:42`, `:45`, `:51`).
    `machines/telecommande/telecommande.yaml` n'a ni framebuffer, ni toucher, ni port, ni centre,
    et dit encore `modele: boitier` (`:12`).
13. **Un test interdit le texte `import evdev`, `import serial`, `import fcntl` dans
    `materiel.py`**, même à l'intérieur d'une fonction (`test/test_pilotes.py:65-67`).
14. **Le code éprouvé sur le Pi est dans `machines/telecommande/scripts/essai_ecran.py`** :
    géométrie relue dans sysfs, conversion RGB565 et copie d'un bloc (`:53-89`), un appui par
    contact (`:149-167`), croix des coins (`:191-207`). Sa conversion brut → pixel n'utilise que
    deux coins opposés (`:210-220`). Or les quatre coins du fait 3 ne forment pas un rectangle :
    227 bruts entre les deux coins du bas, soit **22 px** sur la verticale ; l'onglet le plus
    petit fait 60 × 34 px (`ecran.py:28`, `:32`).
15. **L'ancien firmware des faders ne peut pas conduire.** Il n'émet que si l'inverseur est fermé
    et une fois toutes les 200 ms (`atelier/firmware/faders/ancien/code.py:42-43`, `:51`) : sa
    période vaut le seuil « muet ». La décision 35 (trame `R;…` à 50 Hz, sans condition) tient.
16. **L'ancien firmware du gant** émet `<n>` par appui, répété toutes les 250 ms tant que la
    touche est tenue (`atelier/firmware/gant/ancien/glove_keys.py:9`, `:42-46`), `n` de 0 à 11
    (`:24-27`) ; aucun signe de vie. Les deux Pico se déclarent aussi clavier USB (T26).
17. **Le protocole du boîtier** vit dans `atelier/firmware/remote_usb/remote_protocol.py`
    (`encode_frame` `:108`, `decode_frame` `:214`, qui refuse sans jamais lever, `apply_deadzone`
    `:293`), ses 39 tests dans `packages/didier_core/test/unit/test_remote_protocol.py`.
18. **L'image** a `python3-evdev` (`machines/telecommande/packages-docker.txt:4`), pas pyserial ;
    le conteneur lit `/dev` de l'hôte sous `/hote/dev` (`docker-compose-arm.yml:43`, `:47-50`).
19. **T22 et D34** : la liaison est `ok` dès un battement de moins d'une seconde
    (`logique.py:147-151`) ; `twist_deadman` est lancé sans relance
    (`packages/didier_drive/launch/drive.launch.py:97-102`).
20. **L'ancienne télécommande n'a plus aucun usage.** Elle n'est déployée nulle part
    (`machine.yml:7-8`), absente de la sim depuis L4a-2, et plus aucune machine ne définit
    `local_project_dir` (`deploy/roles/synchronise/tasks/main.yml:123-126`). Ce qui la tient
    encore : 324 fichiers, une suite de CI (`.github/workflows/tests.yml:66-68`) et trois tests
    du cœur qui lisent ses compose et ses scripts (`test_compose_sim.py:135`, `:213` ;
    `test_robot_app_sim.py:216` ; `test_namespace_contract.py:29`, `:214`, `:266`, `:312`).
21. **Le protocole caméra ne peut pas se jouer tout de suite** : le Pi robot reste hors du robot
    jusqu'au nouveau circuit (`chantiers.md:10`). C1 à C4 demandent les roues, hors sol.
22. **D40, D41** : le calcul de `cmdline.txt` est une boucle Jinja dans une tâche
    (`deploy/roles/config-hote/tasks/main.yml:169-183`), écrite sans copie de secours
    (`:191-197`) ; l'annonce du redémarrage est la dernière tâche du premier rôle (`:207-214`,
    `deploy/deploy-pios.yml:23`) et rien ne lit `/var/run/reboot-required` (`:199-205`).

### 13.1 Décisions communes aux quatre pilotes

44. **Un module par famille, `materiel.py` ne fait qu'assembler.**
    `pilotes/ecran_fb.py`, `pilotes/toucher_evdev.py`, `pilotes/serie.py` (lecteur de port,
    manche, gant) et `pilotes/trames.py` (l'actuel `remote_protocol.py`, décision 35). numpy,
    evdev et pyserial sont importés **à l'appel** (`preparer`) : le paquet s'importe sur le PC et
    en CI sans eux. Le test du fait 13 est réécrit : aucun import de ces bibliothèques au niveau
    module, dans tout `pilotes/` (lecture de l'arbre syntaxique, pas du texte).
    `python3-serial` entre dans `packages-docker.txt`.
45. **Un pilote ne lève jamais, ne bloque jamais, n'écrit jamais vers une entrée** (fait 7).
    Toute erreur d'accès (`OSError`) est attrapée et devient une santé. Lectures non bloquantes
    (série `timeout=0`, evdev tant que `select` rend prêt), tampon de ligne borné à 256 octets.
    Le toucher, le manche et le gant sont ouverts pour lire ; rien n'est écrit sur un port série
    (un octet 0x03 arrêterait le `code.py` d'un Pico). Périphérique absent ou perdu : nouvel
    essai d'ouverture **une fois par seconde**, sans redémarrer le nœud (critère de la décision
    38). L'horloge du pilote est injectée (`time.monotonic` par défaut), pour les tests.
46. **Une règle vit dans `logique.py`, pas dans un pilote** (§7). Un pilote transforme un signal
    en valeurs : calibrage, zone morte du matériel, un appui par contact. Il ne décide ni
    d'armer, ni de désarmer, ni d'un refus.
47. **Trois témoins de plus dans l'enveloppe** (fait 10) : `ecran`, `toucher`, `gant`, valeur
    vraie si la santé est `ok`, avec leur santé. `diagnostics` passe en ERROR dès qu'une famille
    n'est pas `ok`, message « toucher absent », par la règle existante du gabarit, sans la
    toucher ; la tuile « Appareils » les affiche sans changement. `logique.py` est au cliquet de
    taille : les lignes ajoutées sont compensées, ou le plafond relevé et dit dans la PR.
48. **Écran ou toucher en panne = « écran figé »**, la cause qui existe (fait 9) : un rendu ne
    compte (`_rendu_t`) que si, après `afficher`, l'écran **et** le toucher sont `ok`. Armé, on
    désarme en 1 s au plus ; un armement tenté est défait au même tic, avant tout Twist non nul. Pourquoi
    le toucher : sans lui, « Lâcher » et le STOP de l'écran n'existent plus. Pas de neuvième
    cause, pas de refus neuf.
49. **D42, fermé pour les pilotes à écrire.** Un test paramétré sur **toutes** les classes de
    `telecommande_core/pilotes/` hors `sim.py`, trouvées par parcours des modules (un pilote
    ajouté plus tard y entre sans qu'on y pense) : (a) le corps d'`injecter` et de `figer` est
    vide (docstring seule), lu dans l'arbre syntaxique ; (b) sur le pilote construit par
    `materiel.fabrique`, avec des périphériques factices branchés, `injecter(…)` puis `lire()`
    ne rend que ce que le périphérique factice a émis, et `figer(5000)` ne retarde pas
    `afficher`. Mutant : une ligne dans un `injecter` matériel, le test rougit. C'est la seconde
    barrière ; la première reste `abonner_sim`.
50. **Réglages** (`reglages.py`, bornes dures, refus = sortie code 2). Les défauts du paquet
    laissent chaque chemin vide : une famille sans chemin est `absent`.

    | Clé | Valeur du Pi `c` | Bornes |
    |---|---|---|
    | `ecran.fb` | `/hote/dev/fb0` | texte |
    | `toucher.peripherique` | `/hote/dev/input/didier-toucher` | texte |
    | `toucher.coins` | les quatre coins du fait 3 | entiers de 0 à 4095 ; 1 000 bruts au moins entre gauche et droite, entre haut et bas |
    | `manche.port` | `/hote/dev/didier-manche` | texte |
    | `manche.centre` | `[gauche, droite]`, à mesurer | chacun dans [-300 ; 300] (millièmes de la demi-course) |
    | `manche.zone_morte` | à mesurer | [0 ; 300] ; avec `faders`, 100 au moins (décision 41) |
    | `gant.port`, `gant.touches` | `/hote/dev/didier-gant`, à relever | cinq actions, cinq numéros distincts de 0 à 11 |

    La sim lit ce même fichier : ses pilotes ignorent ces clés.
51. **Le calibrage se mesure par un script, s'écrit à la main dans le dépôt.**
    `machines/telecommande/scripts/calibrer.py` (`toucher`, `faders`, `gant`) remplace
    `essai_ecran.py`, dont le code part dans les pilotes : le script **appelle les fonctions des
    pilotes**, il ne les recopie pas (ce qui est mesuré est ce qui tournera). Il se lance nœud
    arrêté, dans un conteneur éphémère de la même image (commande exacte dans `operations.md`),
    affiche les lignes YAML à recopier, n'écrit rien d'autre qu'un JSON de mesures dans
    `~/ros2_ws/log/`. Les valeurs entrent dans `telecommande.yaml` par un commit, puis un
    déploiement.

### 13.2 Écran — `pilotes/ecran_fb.py`

52. **Ce qu'il fait.** `preparer` ouvre `ecran.fb` et relit la géométrie dans
    `/sys/class/graphics/<fb>/`. `afficher(vue)` : `ecran.rendre(vue)`, agrandissement,
    conversion RGB565 petit-boutiste, copie d'un bloc — le code de `essai_ecran.py:53-89`, sans
    sa branche 32 bits (jamais mesurée). Chaque rendu est écrit, même identique au précédent.
    `figer` : vide (décision 49).
    - **Santé** : `absent` si le chemin est vide ou n'existe pas ; `erreur` si la géométrie
      n'est pas 16 bits au rapport 3:2, ou si une écriture échoue ; `ok` sinon.
    - **Ce qu'il ne voit pas** : un câble HDMI débranché ou une dalle éteinte (le framebuffer
      existe toujours). Limite écrite au README ; David le voit.
    - **`rendu_ms` reste 200** (26 images/s, toucher à 60 ms au pire : verdict de la décision 34).
    - **À constater en E1** : la console du noyau partage `/dev/fb0`. Si un curseur ou du texte
      apparaît par-dessus l'écran, `vt.global_cursor_default=0` s'ajoute à `cmdline_txt` — une
      deuxième option, donc après D40 (décision 61).

    **Tests, valeurs gravées** : (255, 0, 0) donne les octets `00 F8`, (0, 255, 0) `E0 07`,
    (0, 0, 255) `1F 00`, blanc `FF FF` ; une image 480 × 320 donne 691 200 octets pour un
    framebuffer 720 × 480 de pas 1 440 ; géométrie 1280 × 720 ou 32 bits : `erreur`, rien
    d'écrit ; chemin absent : `absent`, `afficher` ne lève pas ; écriture qui échoue (fichier
    factice fermé) : `erreur`, puis `ok` au rendu réussi suivant. **Mutants** : rouge et bleu
    échangés, gros-boutiste, pas d'agrandissement, exception non attrapée, santé toujours `ok`.

### 13.3 Toucher — `pilotes/toucher_evdev.py`

53. **Ce qu'il fait.** `lire()` vide les évènements en attente et rend un `(x, y)` en pixels
    480 × 320 **par contact, à l'appui** (décision 37) : `BTN_TOUCH` à 1, position prise au
    `SYN_REPORT` qui suit (`essai_ecran.py:149-167`). Rien au relâchement, rien pendant que le
    doigt glisse. Deux fonctions pures, testées sans evdev :
    - `contacts(evenements)` sur des triplets `(type, code, valeur)` ; les codes sont gravés en
      nombres (`EV_SYN` 0, `EV_KEY` 1, `EV_ABS` 3, `ABS_X` 0, `ABS_Y` 1, `BTN_TOUCH` 330) ;
    - `brut_vers_pixel(x, y, coins)` : interpolation **bilinéaire sur les quatre coins** (fait
      14 : deux coins ne suffisent pas), bornée à l'écran.

    **Calibrage** : `toucher.coins`, d'abord les valeurs du fait 3. `calibrer.py toucher`
    affiche neuf croix (colonnes 20, 240, 460 ; lignes 20, 160, 300), trois appuis par croix,
    médiane. Les quatre coins donnent `coins` ; les cinq autres croix contrôlent : **10 px
    d'écart au plus**, sinon arrêt et rapport. Puis cinquante appuis francs comptés à l'écran :
    **50 contacts, ni 49 ni 51**.
    - **Repli décidé d'avance** : si un appui en donne deux, le pilote ignore un appui qui suit
      un relâchement de moins de 60 ms, et le compte est refait. **Appliqué après E1 (02/12,
      16 h 45)** : 51 contacts pour 50 appuis. Le délai se mesure à l'heure du NOYAU (`timestamp()`
      de l'évènement) : `contacts` lit des `(type, code, valeur, heure)` au lieu de triplets.
      `REBOND_S = 0.060` est une constante du pilote (aucune clé de réglage). Gravé : un second
      appui à 40 ms puis 59 ms d'un relâchement est ignoré, à 60 ms puis 80 ms il compte ; cinq
      mutants rouges. `calibrer.py` compte par le même `lire_bruts`, donc avec le repli.
    - **Mesures de E1 (02/12)** : contrôle des cinq croix hors coins à **6,3 px** au plus ; coins
      gravés dans `telecommande.yaml` : haut-gauche 392, 689 ; haut-droite 3715, 638 ; bas-droite
      3694, 3583 ; bas-gauche 380, 3583. La croix (460, 20) a reçu un premier contact aberrant
      (1991, 676) avant deux justes : la médiane de trois l'a écarté. Le compte de cinquante
      appuis est à refaire avec le repli.
    - **Santé** : `absent` (chemin vide, périphérique introuvable ou disparu), `ok` (ouvert).
      **Ce qu'il ne voit pas** : une dalle qui ne répond plus (T42) n'émet rien, comme un écran
      que personne ne touche. Limite écrite.

    **Tests, valeurs gravées** : chacun des quatre coins bruts rend sa croix à 1 px près ((20, 20),
    (460, 20), (460, 300), (20, 300)) ; le brut (2080, 2006), moyenne des coins, rend (240, 160)
    à 1 px près ; un brut hors des coins est ramené dans [0 ; 479] × [0 ; 319] ; la suite
    « `ABS_X` 427, `ABS_Y` 599, `BTN_TOUCH` 1, `SYN` » rend un contact ; les `ABS` et `SYN` qui
    suivent, doigt posé, n'en rendent aucun ; après `BTN_TOUCH` 0 puis 1, un second ; un
    `BTN_TOUCH` 1 sans position connue n'en rend pas ; périphérique qui disparaît en lecture :
    `absent`, liste vide, aucune exception. **Mutants** : contact au relâchement, un contact par
    `SYN`, deux coins au lieu de quatre, axes échangés, sortie non bornée.

### 13.4 Manche (faders) — `pilotes/serie.py`, `pilotes/trames.py`, firmware

54. **Le firmware des faders émet le brut ; le centre et la zone morte sont appliqués par le
    pilote hôte** (décisions 35 et 41 **amendées pour le modèle `faders`**). T4 grave le centre
    dans `telecommande.yaml` : une zone morte comptée autour de lui ne peut pas vivre dans le
    Pico sans y recopier le centre. Un seul endroit, réglable sans reflasher. Le boîtier à manche
    (L4d-2) garde sa zone morte à bord : son manche a un ressort.
    - `atelier/firmware/faders/code.py` : 50 Hz, **sans condition**,
      `encode_frame(seq, gauche, droite, 0)`, chaque fader ramené linéairement à
      -1000 … +1000 autour du milieu de l'ADC, le droit inversé comme aujourd'hui
      (`ancien/code.py:40-41`). L'inverseur n'est plus lu. `boot.py` : un seul port série, clavier,
      souris et MIDI coupés, `CIRCUITPY` gardé pour le flash (T26). La boucle attrape toute
      exception : un firmware arrêté se tait, et le silence est le cas sûr.
    - `trames.py` : `remote_protocol.py` déménagé tel quel avec ses 39 tests (décision 35) ; le
      script de flash le pose sur le Pico avec `code.py`. Une seule copie.
55. **Le pilote.** `lire()` vide le port, découpe en lignes, passe chacune à `decode_frame`,
    rend les positions valides dans l'ordre, `(a, b)` en [-1 ; 1]. Avec `faders` :
    `apply_deadzone(brut, centre, 1000 - |centre|, zone_morte) / 1000` par fader — la demi-course
    retenue est le côté court, pour que les deux sens atteignent la pleine échelle. `flags` et
    `seq` ne sont pas lus (décision 21). `injecter` : vide.
    - **Santé** : `absent` (chemin vide, port introuvable ou perdu) ; `erreur` (port ouvert,
      aucune trame valide depuis 1 s : mauvais firmware, bruit) ; `ok`.
    - **Calibrage (T4, décision 41)** : `calibrer.py faders` lit la trame brute pendant dix
      retours au centre par fader, sans regarder, repère tracé. `centre` = la médiane ;
      `zone_morte` = le plus grand écart + 50, 100 au moins. **Au-delà de 300 : arrêt**, les
      faders ne tiennent pas un centre à l'aveugle, à trancher. Les 10 % du cœur restent
      par-dessus (`logique.py:68`).
    - `telecommande.yaml` passe à `modele: faders` ; l'épreuve `telecommande` lit le modèle et
      pousse `{"gauche", "droite"}` (décision 35).

56. **En panne, côté sécurité : rien de neuf, tout passe par « manche muet »** (fait 8).

    | Ce qui arrive | Ce que rend le pilote | Ce que fait le cœur (règles existantes) |
    |---|---|---|
    | câble débranché, Pico éteint | santé `absent`, aucune position | muet à 200 ms : armer refusé (`manche_muet`) ; armé, cinq Twist nuls, `jeu/console` stop, « manche désarmé : manche muet » |
    | trame corrompue (CRC, champ hors borne, ligne tronquée) | la trame ne compte pas | rien si la suivante est bonne ; muet si elles le sont toutes |
    | silence, port ouvert (firmware planté, ancien firmware) | santé `erreur` après 1 s | muet à 200 ms, comme débranché |
    | rebranché | santé `ok` sans redémarrage | **rien ne réarme seul** : faders au centre, puis « Armer » |

    En sim, le désarmement arrive en 350 ms au plus (TC11, 274 ms mesurés). Le deadman du robot
    (400 ms) couvre le cas où la télécommande entière se fige.

    **Écrit en c-2** (revue 5 §5, points 1, 2, 6 et 7) : `lire()` vide tout le port à chaque tic, la
    trame la plus récente en dernier (test sur plusieurs tics en attente, mutant « une ligne par
    appel ») ; l'ouverture du port se fait dans un fil à part, le tic ne l'attend jamais ; `boot.py` ne
    déclare qu'un port de DONNÉES, sans console ni REPL (aucun octet ne peut arrêter `code.py`, et le
    lien udev n'a qu'un port à viser) ; le firmware n'émet que port ouvert par un lecteur (DTR, que
    pyserial et le noyau lèvent à l'ouverture), rien ne s'entasse sans lecteur ; le pilote n'écrit
    rien et ne règle jamais 1 200 bauds. **Décision 55 amendée par la relecture adverse de c-2** : la
    zone morte s'applique en BRUT autour du centre, avant la mise à l'échelle (le calibrage la mesure
    en brut ; comptée après l'échelle, un centre excentré la rétrécissait : centre 300, zone 300,
    un retour à 270 du centre rendait 0,12). Valeurs de la décision 56 regravées : centre -169, zone
    150 : -19 et -319 → 0 ; -18 → 0,001 ; 0 → 0,027 ; -585 → -0,39 ; 662 et 1 000 → 1. `manche.port`, `centre` et `zone_morte` s'écrivent ensemble
    (un port sans centre est refusé) : le dépôt garde `port` vide jusqu'au calibrage de E2.

    **Tests, valeurs gravées.** Trames : `R;7;-169;-146;00;86` est acceptée ; la même avec `87`,
    avec `-1690`, ou coupée après `-146` est refusée. Calibrage, centre -169, zone morte 150 :
    brut -169 → 0 ; -44 → 0 ; -43 → 0,001 ; 0 → 0,062 ; -585 → -0,411 ; 662 → 1,0 ; 1000 → 1,0 ;
    -1000 → -1,0. Lecteur, sur un port factice : deux trames dans un même paquet d'octets rendent
    deux positions dans l'ordre ; une trame coupée entre deux lectures est recollée ; 300 octets
    sans fin de ligne sont jetés et la trame suivante est lue ; port qui lève en lecture :
    `absent`, liste vide, réouverture tentée une fois par seconde d'horloge injectée ; aucune
    trame valide pendant 1 001 ms : `erreur`. Nœud : avec ce pilote, les règles « muet » de
    `test_roues.py` passent sans changement. **Mutants** : CRC non vérifié, centre ignoré,
    gauche et droite échangés, position rendue sur trame refusée, `lire` bloquant, exception non
    attrapée, dernière position répétée quand le port se tait (le pire : il masque « muet »).

### 13.5 Gant — dans L4d-1c, en dernier sous-lot

57. **Le gant est dans le lot, en c-4, hors du chemin du protocole caméra.** Dedans : il partage
    le lecteur de port et le module de trames, que la relecture adverse de c-2 aura lus ; l'écrire
    plus tard, c'est rouvrir un fichier relu. En dernier : il lui faut un firmware neuf et la
    table de ses touches, et le protocole caméra se joue aux faders. En attendant, sa famille
    reste `absent`, la coche « gant » de l'écran Prêt est décochée : c'est vrai.
    - **Trame** (décision 36, **amendée**) : `G;seq;masque;crc8` à 20 Hz, sans condition, même
      CRC ; `masque` = les **douze touches brutes** sur trois chiffres hexadécimaux. La
      correspondance touche → action vit dans `gant.touches` (`suivant`, `stop`, `stop_impro`,
      `c_est_moi`, `regard_libre`), relevée par `calibrer.py gant`. Firmware
      `atelier/firmware/gant/code.py`, repris du clavier de `ancien/` ; le vibreur reste local au
      Pico ; même `boot.py`.
    - **Pilote** : une action par **front montant**, `stop` en tête si plusieurs arrivent
      ensemble. La première trame après une ouverture du port ne produit aucun front : une touche
      tenue au branchement n'envoie rien. Une touche hors table est ignorée.
    - **Santé** comme le manche. **Côté sécurité** : un gant muet ne désarme pas et n'empêche pas
      d'armer (on ne conduit pas au gant ; le STOP de l'écran reste) ; son STOP n'est jamais
      refusé (`logique.py:314-322`) ; armer depuis le gant reste refusé (`:438`).

    **Tests, valeurs gravées** : masque `000` puis `004` avec `stop: 2` rend `["stop"]` ; `004`
    répété ne rend rien ; `004` en première trame ne rend rien ; `005` avec `suivant: 0` et
    `stop: 2` rend `["stop", "suivant"]` ; CRC faux : rien. **Mutants** : niveau au lieu de
    front, première trame comptée, `stop` après les autres, CRC non vérifié.

    **Écrit en c-4** (branche `l4d1c-4` ; lectures de la spec, rien de re-tranché) : « ensemble » =
    lus au même tic (`stop` passe devant une touche enfoncée une trame plus tôt et lue au même
    appel) ; la première trame **valide** après chaque ouverture du port pose l'état, une trame
    refusée ne le change pas ; « même `boot.py` » = un fichier du gant aux mêmes appels que celui des
    faders (un test compare les deux) ; le vibreur est `ancien/vibrator.py`, posé tel quel ; le
    clavier est celui du CODE de l'ancien (lignes GP6 à GP9, colonnes GP10 à GP12 ; son README dit
    l'inverse). `AbsentMateriel` disparaît avec la dernière famille sans pilote (§13.8). **À savoir
    pour E4** : STOP IMPRO reste sans effet ni bandeau (décision 16) — « l'écran dit l'action » ne
    vaut pas pour lui ; les touches du gant n'écrivent rien au journal du nœud (T50 (1), T51).
    **Relecture adverse de c-4, écrit** : décisions 77 (firmware, masque = tenues OU enfoncées depuis
    la trame précédente, enfoncées remises à zéro à chaque échéance de trame, émise ou non) et 78
    (`logique.py` : `stop` parmi les touches d'une lecture -> seul `stop` agit) ; `code.py` joué sur
    l'hôte par `test_firmware_gant.py` (0 tape perdue sur cent phases à 20, 40 et 60 ms) ;
    `calibrer.py gant` n'annonce le gant qu'après une trame valide (l'ancien firmware : arrêt en 3 s).

### 13.6 « Éteindre », T3, D40, D41

58. **« Éteindre la télécommande »** : décision 40, inchangée (famille `hote`, écran de
    confirmation, onzième image de référence, unité `.path`), en c-3. Elle désarme d'abord :
    gravé par un test. L'unité ne s'essaie qu'avec un faux `systemctl` en tête du PATH.
59. **T3 se mesure en c-3** : manche armé, cinq Twist nuls vus depuis le PC à l'arrêt du
    service, au redéploiement et à « Éteindre » (décision 41).
60. **D41, en c-0 : un redémarrage dû ne passe plus inaperçu.** `ecart-pi.sh` est **rouge** tant
    que `/var/run/reboot-required` existe sur le Pi ; l'annonce est rejouée en `post_tasks` de
    `deploy-pios.yml`, dernière ligne du déploiement ; la liste noire de `vc4` (`usb-audio`)
    pose le même témoin. En tête du lot, parce que le calibrage du toucher ne vaut que sur
    l'overlay réellement chargé : mesurer sur un Pi qui attend son redémarrage fausserait `coins`.
61. **D40, en c-0 : le calcul de `cmdline.txt` devient une fonction testée**, avant toute
    deuxième option (décision 52). Un filtre `deploy/filter_plugins/cmdline.py`, fonction pure,
    que la tâche appelle ; un test du dépôt grave les neuf cas de la revue 4 §1 ; une option sans
    `=` et un `root=` vide sont **refusés** ; ~~`backup: yes` à l'écriture~~. Une option retirée de
    la liste reste sur le Pi : limite écrite dans `operations.md` (la retirer demanderait de
    marquer les options posées, hors de la plus petite correction).
    **Amendée le 02/12 (c-0)** : `backup: yes` est impossible — Ansible nomme sa copie
    `….AAAA-MM-JJ@HH:MM:SS~`, `:` est interdit sur la FAT de `/boot/firmware` et l'écriture
    échouerait à chaque changement. À la place, **une copie à nom fixe sur la même partition**,
    `/boot/firmware/cmdline.txt.precedent` : le contenu actuel, écrit juste avant une écriture qui
    change `cmdline.txt`, et seulement alors ; une seule copie, pas d'historique. Pourquoi la même
    partition : un Pi qui ne démarre plus se répare carte SD sortie, lue sur n'importe quel PC, et
    seule la FAT de démarrage y est lisible partout (`/var/backups`, en ext4, non). Gravé : la
    copie entre la garde `root=` et l'écriture, conditionnée au changement. Aussi gravés et
    validés : un fichier du Pi sur plusieurs lignes et une entrée de deux mots sont refusés ;
    un connecteur changé laisse l'ancien `video=` (même limite que le retrait).

### 13.7 Sous-lots — une porte chacun

Une PR par sous-lot, verte seule. Chaque porte comprend : les suites vertes ; **la fumée
ciblée** `cd machines/sim && python3 -m fumee --rev <branche>` (les épreuves des chemins
touchés : `telecommande` 22/22 et `corps_sur` au moins) ; le déploiement
`ansible-playbook -i hosts deploy-pios.yml -e target_group=control` ; `./ecart-pi.sh control`
**vert**. Aucun agent ne publie de mouvement sur le vrai réseau : dans les essais, c'est la main
de David sur les faders, l'agent lit.

| Sous-lot | Contenu | Porte, en plus |
|---|---|---|
| **c-0** préalables, sans matériel | D42 (décision 49, sur `AbsentMateriel` d'abord), D41, D40 (60, 61), le paragraphe « Repli » d'`operations.md` corrigé (il décrit une machine qui n'existe plus) | un redémarrage dû rend `ecart-pi.sh control` rouge, constaté une fois sur le Pi |
| **c-1** écran et toucher | décisions 44 à 48, 50 à 53 ; `calibrer.py` ; `essai_ecran.py` supprimé ; mesures de l'essai d'écran reportées dans `operations.md` (décision 34) | **E1** |
| **c-2** manche | décisions 54 à 56 et leurs clés ; firmware et `boot.py` des faders (T26) ; T4 ; **T22 et D34 : décisions 62 à 65** (`logique.py`, `ecran.py`, épreuve TC19) ; `modele: faders` et l'épreuve | **E2** ; **relecture adverse Fable** sans bloquant (pilotes série, firmware, diff de `logique.py`) |
| **c-3** mise en service | « Éteindre » (58), T3 mesuré (59), documentation, **suppression de l'ancienne télécommande** (décision 66) | **E3** |
| **c-4** gant | décision 57 et ses clés ; T26 pour le gant | **E4** |

**Ce que David fait** (Pi `c` sur l'établi, écran monté, faders et gant branchés en USB) :

- **E1, dix minutes.** Regarder l'écran Jeu une minute : net, sans curseur ni texte de console.
  `calibrer.py toucher` : neuf croix, trois appuis chacune, puis cinquante appuis comptés. Après
  le redéploiement avec les coins mesurés : toucher chaque onglet cinq fois, **20 sur 20**.
- **E2, vingt-cinq minutes**, Pi robot allumé **hors du robot**, aucun moteur relié. Tenir BOOT
  en rebranchant les faders (pose du firmware). Tracer le repère du centre. `calibrer.py
  faders` : dix retours au centre par fader, sans regarder. Après redéploiement : « Armer »,
  pousser les deux faders (l'écran montre l'avance ; le PC lit 0,15 m/s sur `cmd_vel_remote`, à
  60 % de vitesse manuelle, puis sur `cmd_vel` du Pi robot), le fader gauche seul (rotation
  négative, vers la droite), lâcher ; dix retours au
  centre, l'écran dit « au centre » dix fois ; attendre : « 10 s au centre » désarme.
  **Débrancher les faders, armé** : désarmé « manche muet », cinq Twist nuls vus du PC.
  Rebrancher : témoin `manche` sain sans redémarrage, toujours désarmé. Puis **Pi robot
  éteint** : point rouge en tête d'écran, « Armer » refusé, mais une réplique envoyée part
  quand même (le bandeau la dit, le PC la lit sur `audio`).
  **Précisé en c-2 (T46, D46, D47)** : déroulé et compte au journal du nœud dans `operations.md`
  § « Essai E2 » — 20 appuis sur les onglets, 50 appuis comptés, STOP et « Lâcher » touchés
  armé (cinq chacun, plus cinq STOP frappés sec : un appui de moins de trois échantillons ne
  rend rien, décision 70, l'essai le mesure), faders au centre, dans la zone morte (le journal
  écrit la valeur après elle : 0), un seul, croisés ; un signe faux sur « les deux à fond »
  arrête l'essai ; valeurs
  attendues à 60 % : deux à fond 0,15 m/s et 0 rad/s, le gauche seul 0,075 et −0,259, croisés 0
  et −0,517.
- **E3, dix minutes**, même banc. Armé, faders poussés : couper le réseau de la télécommande
  dix secondes (« manche désarmé : liaison perdue », point rouge, pas de reprise au retour) ;
  arrêter le service ;
  toucher « Éteindre » — cinq Twist nuls vus du PC chaque fois. C'est la répétition à blanc de
  C3 (b) et (c).
- **E4, dix minutes.** Tenir BOOT en rebranchant le gant. `calibrer.py gant` : montrer les cinq
  touches. Après redéploiement : chaque touche une fois, l'écran dit l'action ; **STOP du gant,
  manche armé : désarmé**. Débrancher le gant : la coche « gant » tombe.
- Hors essais : fixer le bail DHCP du Pi `c` sur la box (T29), sortir le Pi Rev 1.2 du stock (T43).

**Fin de L4d-1c, et la suite.** c-3 fusionné, la ligne 5 de la liste du premier roulage
(`operations.md`, § « Avant le premier roulage au sol ») est cochée, la ligne 6 dès c-2. Le **protocole caméra C1 à C4** est la ligne 7 : il n'est pas
dans L4d-1c. Il se joue aux faders, roues hors sol, caméra en face, guidé par
`machines/robot/scripts/validate-cmdvel-protocol.sh`, dès que le Pi robot est remonté sur le
robot (fait 21). Tout changement du chemin roues fait après E2 (`logique.py`, `serie.py`, le
firmware des faders) oblige à rejouer E2 avant C1.

### 13.8 Ce que L4d-1c supprime, interdits

| Supprimé | Quand | Pourquoi c'est sûr |
|---|---|---|
| `AbsentMateriel` comme pilote des quatre familles | c-1 à c-4, famille par famille | remplacé ; une famille sans chemin reste `absent` |
| `machines/telecommande/scripts/essai_ecran.py` | c-1 | son code est dans les pilotes, ses mesures au §13.0 ; `calibrer.py` le remplace |
| L'ancien firmware **sur** les deux Pico | c-2 (faders), c-4 (gant) | copies gardées dans `atelier/firmware/*/ancien/` ; plus rien ne lit `<GGDD>` ni `<n>` |
| L'inverseur des faders comme condition d'émission | c-2 | la trame part sans condition (décision 35) ; armer se fait à l'écran |
| `atelier/firmware/remote_usb/remote_protocol.py` et `test_remote_protocol.py` du cœur | c-2 | déménagés dans `telecommande_core` (décision 54), une seule copie |
| `legacy/dadou_control_ros/` (324 fichiers), sa suite de CI, les lectures des trois tests du cœur (fait 20), la branche `local_project_dir` de `synchronise` | **c-3** (décision 66) | déployée nulle part, absente de la sim, plus de conduite depuis L4d-1a ; l'ancien firmware du gant est déjà copié hors d'elle |

**Interdits**, en plus du §7 : aucune règle dans un pilote ; aucune écriture sur un port série ;
jamais `privileged` ni `devices:` nommés ; aucun Pico flashé sans David devant ; la vraie
extinction, c'est son doigt ; **rien ne change côté robot** : ni `twist_deadman`, ni son launch, ni
`twist_mux`, ni le corps sûr (décision 63) — aucun redéploiement du robot n'est dû à ce lot.

### 13.9 Questions à David

Trois décisions, posées le 02/12 avec une recommandation (en gras). **Répondues le même jour :
§13.11** — la question 2 n'a pas suivi la recommandation.

**1. Faut-il plus d'un « je suis là » du robot pour avoir le droit d'armer ? (T22)**
Le robot envoie un petit signal cinq fois par seconde, qui dit « je tourne et tu m'entends ».
Aujourd'hui, un seul signal reçu dans la dernière seconde suffit pour armer le manche. Avec un
Wi-Fi qui passe mal, on peut donc armer sur un signal isolé ; la télécommande désarme une
seconde après si rien ne suit.

1. Ne rien changer, et l'écrire. Simple ; au pire Didier bouge moins d'une seconde avant
   l'arrêt.
2. **Exiger trois signaux dans la dernière seconde pour armer** (on en attend cinq). Pour armer
   seulement : le reste ne change pas. Un Wi-Fi trop faible se voit avant de rouler, pas
   pendant. Quelques lignes dans la logique, relues avec le reste.
3. Exiger deux secondes de signal sans trou. Plus strict, mais on attend deux secondes après
   chaque coupure, même courte.

**2. Si le petit programme du robot qui envoie ce signal s'arrête, la télécommande ne peut plus
rien envoyer : ni réplique, ni lumière, ni « bug ». On l'accepte ? (D34)**
Ce programme est le dernier gardien des roues (il les coupe quand plus rien n'arrive). C'est
exprès que la télécommande l'écoute. Mais s'il plante, il ne redémarre pas seul : il faut
relancer le robot. STOP, Coupe et la page scène marchent toujours.

1. L'accepter et l'écrire : une panne du gardien des roues arrête tout côté télécommande, on
   finit à la page scène.
2. **Le faire redémarrer seul au bout de deux secondes, et écrire le reste.** La télécommande a
   déjà désarmé ; au retour le fil repart, les roues demandent de réarmer à la main. Une ligne
   dans le lancement du robot, mais sur la chaîne des roues : robot à redéployer, et l'essai C4
   (« on tue le gardien ») attendra son retour au lieu d'un redémarrage à la main.
3. N'exiger le signal que pour conduire ; les répliques partiraient sans savoir si le robot
   écoute. L'écran pourrait alors dire « envoyé » à un robot éteint : c'est ce qu'on a voulu
   éviter.

**3. L'ancienne télécommande : on la supprime du dépôt quand la neuve marche sur l'établi, ou
on attend l'essai des roues à la caméra ?**
La règle actuelle dit « après l'essai caméra ». Or cet essai attend que le Pi du robot soit
remonté avec le nouveau circuit, sans date. L'ancienne n'est plus installée nulle part et ne
conduit plus.

1. **La supprimer à la fin de c-3** (la neuve joue le fil, conduit et s'éteint sur l'établi).
   324 fichiers et une suite de tests en moins ; son contenu reste dans l'historique git.
2. Attendre l'essai caméra, comme écrit. Rien à décider, mais le dépôt garde ce poids sans date.

### 13.10 Risques

- **Le toucher résistif** : un appui pris au premier échantillon peut tomber à côté ou compter
  double. Mesuré en E1 (neuf croix, cinquante appuis) : 51 pour 50 le 02/12, repli appliqué
  (décision 53), compte à refaire ; un premier contact aberrant vu sur une croix, écarté par la
  médiane.
- **Aucun logiciel ne voit un écran noir ou une dalle morte** (décisions 52 et 53). Armé, il
  reste les faders au centre dix secondes, le gant, ou débrancher les faders.
- **Sans homme-mort et sans ressort**, un fader laissé poussé roule jusqu'au STOP (§10) : le
  centre calibré et C2 réduisent le risque, ils ne le ferment pas.
- **E2 n'est pas le protocole caméra** : il prouve la chaîne jusqu'à `cmd_vel`, pas le sens ni
  l'arrêt des roues. Rien ne roule avant C1 à C4.
- **Le pilote répète une vieille position** : le pire défaut possible d'un pilote de manche,
  parce qu'il rend « muet » invisible. Il a son mutant (décision 56) et il est le premier point
  de la relecture adverse.

### 13.11 Réponses (02/12)

Les trois questions du §13.9 sont tranchées. Faits relus pour les écrire : `noeud.py` ne porte
aucun refus (aucune règle, `test_contrat_noeud.py:145`) ; tout passe par `_refus_liaison`
(`logique.py:551-553`), appelé à six endroits (`:335`, `:424`, `:441`, `:515`, `:534`, `:563`).

62. **T22 : trois battements dans la dernière seconde pour armer** (question 1, option 2).
    `_a_armer` exige au moins `BATTEMENTS_POUR_ARMER = 3` battements reçus depuis
    `LIAISON_PERIMEE_MS` ; la logique garde les trois derniers instants, rien de plus. Refus neuf
    `liaison_faible`, « refusé : liaison trop faible pour armer », dit après `liaison_perdue` et
    `liaison_absente`, avant « manche muet ». **Pour armer seulement** : la liaison `ok`, la 8e
    cause et le témoin `liaison` gardent leur règle (un battement de moins d'une seconde).
    Tests gravés : battements à 0, 400 et 800 ms, armer à 1 000 : accepté ; à 1 001 : refusé
    (`liaison_faible`) ; deux battements seulement : refusé ; armé, les battements cessent :
    désarmé à 1 001 ms du dernier, comme aujourd'hui. Mutants : 3 changé en 1, fenêtre de 10 s,
    règle appliquée aussi à la surveillance.
63. **D34 : seule la conduite exige le battement** (question 2, option 3 ; la relance du deadman
    n'est pas retenue). `roues/battement` est le signal de sécurité des roues : il garde
    l'armement, `cmd_vel_remote` et la 8e cause, inchangés. Les envois sans danger n'en dépendent
    plus : ils partent toujours, et se perdent sans dommage si le robot n'écoute pas. **La
    décision 27 est amendée** : « tout ce qui part vers le robot exige la liaison `ok` » devient
    « armer exige la liaison ». Rien de neuf côté robot, aucun redéploiement.

    | Envoi | Aujourd'hui, liaison `perdue` ou `absente` | Après |
    |---|---|---|
    | Envoyer, SUIVANT du gant, réplique touchée dans la liste (`logique.py:335`, `:350`, `:392`) | refusé | **part** |
    | Luminosité du visage (`:424`) | refusée | **part** |
    | BUG, écran ou gant (`:515`) | refusé | **part** |
    | C'EST MOI, REGARD LIBRE (`:534`) | refusés | **partent** |
    | GO (`:325`, par `_refus_jeu` `:563`) | refusé | **part**, sous ses conditions de jeu |
    | Les cinq ordres : Va là, Joue avec lui, Ignore, Reviens, Plus lent (`:540`, `:407`) | refusés | **partent**, sous leurs conditions de jeu |
    | **Armer** (`:441`) | refusé | **refusé**, plus la décision 62 |
    | STOP, Coupe | jamais refusés | inchangé |

    GO et les ordres gardent ce qui dépend du **jeu** (`corps/etat`, `rehearsal/state`), qui est
    un autre signal : pas de jeu, jeu perdu, séance pas lancée, STOP actif. `_refuser_envoi` et
    les refus « pas parti » disparaissent ; `liaison_perdue` et `liaison_absente` ne servent plus
    qu'à armer.
64. **L'écran dit la liaison sans rien bloquer : le voile est supprimé.** Il couvrait tout
    l'écran et ne se touchait pas (`logique.py:591-592`, `:681-684` ; `ecran.py:444`) : gardé, il
    empêcherait les envois que la décision 63 libère, et son texte « rien ne part » serait faux.
    La liaison se lit : au **point de l'en-tête**, vert ou rouge, sur tous les écrans
    (`ecran.py:275`) ; à la coche « robot » de l'écran Prêt (`logique.py:636`) ; sur l'écran
    Conduire, dont la troisième ligne devient « liaison perdue : pas de conduite » ou « aucun
    signal des roues : pas de conduite » ; au bandeau « manche désarmé : liaison perdue » ; au
    témoin `liaison`. L'image de référence du voile (`test/references/coupe.png`) part, celle de
    l'écran Conduire est regénérée et relue à l'œil ; `test_zones_pret_et_voile_gravees` suit.
65. **D37 : le pied juge comme la page scène.** `_pied` ne lit plus le battement
    (`logique.py:609-612`). Après « Manuel » (armé), il suit la lecture de
    `didier_web/paire_jeu.py:27-39` : pas de `corps/etat` frais (jamais reçu **ou périmé**) →
    « Liaison · aucun retour du robot », bouton STOP ; puis la séance ; puis le verrou ; sinon
    « Go ». Deux écarts d'aujourd'hui se ferment : un battement perdu ne masque plus un jeu qui
    répond, et un jeu périmé n'affiche plus « Go » d'un côté et « pas de retour » de l'autre. Un
    test joue la même table de cas (`corps/etat` absent, périmé, frais ; séance ; verrou) des
    deux côtés et compare ce qui est allumé. La table `CAUSES_VERROU` écrite deux fois reste à
    verser au contrat (D37, L5-2a). **T59 (branche `l5-t59`)** : après le verrou de David, une
    cause du corps sûr (`corps_etat.CAUSES_CORPS_SUR` : verrou ou zone) donne « Retenu · corps
    sûr », fond `attente`, bouton STOP (un GO ne lèverait pas le corps sûr) ; la page n'allume
    rien et dit « retenu (corps sûr) ». Avant, ces deux causes donnaient « Go · en route ».
66. **L'ancienne télécommande est supprimée à la fin de c-3** (question 3, option 1) : la ligne
    du §13.8, sans condition. Le §1 est mis à jour.

**Ce que ça change ailleurs** : le tout en **c-2**, dans le diff relu par la relecture adverse.
Épreuve `telecommande`, toujours 22 vérifications : **TC19** — deadman gelé, « Armer » touché
rend le refus `liaison_perdue` (rien ne s'arme, aucun Twist ; c'était « sous le voile »), et
« Envoyer » touché pendant la coupure **part** (`audio` et `animation` reçus). Tests de
`logique.py` : chaque ligne du tableau de la décision 63, liaison `perdue` puis `absente` ; les
tests qui gravaient un refus « pas parti » sont réécrits, pas supprimés. `README.md` du paquet
(point 1, « Liaison et jeu »), `operations.md` (C3 b : « liaison perdue » se lit au bandeau et au
point rouge). Mutants : `_refus_liaison` remis dans `_a_envoyer` ; retiré de `_a_armer` (le
plus grave : il doit rougir un test **et** TC19).

**Risque accepté** : une réplique envoyée à un robot éteint s'affiche comme envoyée et le fil
avance. Le point rouge le dit ; rien d'autre.

### 13.12 Décisions du 02/12 avant c-2 (chemin des roues)

Prises le 02/12 au soir, après la revue 5, sur les recommandations ; elles valent pour c-2 et sa
relecture adverse.

67. **c-2 est lancé en entier**, rôle `conteneur` compris (T45) : l'image est reconstruite quand
    l'empreinte de sa recette change (`conf/docker/Dockerfile`, `conf/packages-docker.txt`,
    `conf/requirements.txt`, même définition que `machines/sim/fumee/images.py`), sur les trois
    machines, jamais à chaque déploiement ; un écart d'empreinte rougit `ecart-pi.sh`.
68. **D46 — un fader au centre laisse sa roue à 0.** La vitesse angulaire maximale du manche est
    **dérivée** : ω_max = 2 · v_max / voie, avec la voie de `wheels.py` (0,58 m) comme seule source.
    La clé `manche.angulaire_max` de `telecommande.yaml` est **supprimée** (amende la décision 17).
    Test de bout en bout fader → Twist → PWM : un fader à fond et l'autre au centre → PWM 0 sur la
    roue au centre.
    **Écrit en c-2** : la voie est recopiée dans `telecommande_core/contrat.py` (`VOIE_M`, l'image de la
    télécommande n'embarque pas `didier_core`) et `didier_core/test/unit/test_faders_au_pwm.py` la
    compare à `Wheels.WHEEL_SEPARATION` ; ce test traverse `logique.py` et `wheels.py` et grave les PWM
    (un fader à fond, l'autre au centre, à 20, 40, 60, 80 et 100 % : PWM 0 sur la roue au centre ; les
    deux à fond : roues égales ; croisés : pivot). Conséquence de la borne de la décision 17 :
    `lineaire_max` s'arrête à 0,29 m/s (1,0 × 0,58 / 2), la borne rétrécit ; 0,25 inchangé.
69. **D45 — un toucher est jugé sur la vue affichée** au moment du contact (la dernière image
    rendue), jamais sur une vue recalculée ; écran en `erreur` ⇒ aucun toucher n'agit.
    **Écrit en c-2** : `logique.py` garde la vue de son dernier rendu (`_affichee`) et y cherche la
    zone ; écran pas `ok` (ou jamais rendu) : le toucher est ignoré. Conséquence voulue : juste après
    un changement d'écran, le doigt agit sur ce qui est encore affiché (≤ 200 ms) ; l'épreuve
    `telecommande` attend donc un rendu (`RENDU_S`) avant un toucher qui suit un changement d'état
    (TC13, TC19). Tests : le scénario de la revue (verrou à 1 100, STOP visé à 1 150 → STOP),
    écran `erreur`, toucher avant le premier rendu ; mutants « vue recalculée » et « écran non lu ».
    Relecture adverse de c-2 : l'argument aussi vient de l'écran affiché — « Va là » résout la ligne
    touchée dans la liste du dernier rendu (ses lignes portent l'`id`), pas dans `scene/objets`
    courant, qui a pu se réordonner entre l'image et le doigt.
70. **D47 — position d'un appui** : trois échantillons consécutifs proches (≈ 30 ms), leur médiane ;
    l'appui n'agit qu'ensuite. L'anti-rebond de 60 ms (décision 53) reste.
    **Écrit en c-2** (`toucher_evdev.contacts`, amende les valeurs gravées de la décision 53 : un
    contact demande désormais trois `SYN_REPORT`) : proches = 100 bruts au plus par axe (≈ 13 px en x,
    ≈ 10 px en y, sous le plus petit onglet) ; un appui relâché avant d'être stable ne rend rien ; un
    seul contact par appui. Gravé : le contact aberrant de E1 (1991, 676), suivi de trois justes, rend
    la croix (460, 20) à 1 px près (au premier échantillon : (232, 21), « Conduire ») ; deux aberrants
    puis un juste : rien. Mineur de la revue 5 corrigé au passage : une heure du noyau qui recule
    (NTP) ne fait plus un rebond. **À constater en E2** : le noyau n'émet un `SYN_REPORT` que si une
    valeur change (position ou pression) ; un doigt parfaitement immobile dès le premier échantillon
    n'en donnerait pas trois — le compte « 50 contacts pour 50 appuis » au journal le dira.
71. **GO refusé pendant 1 s après son apparition** (décision de David du 02/12, sur recommandation) :
    quand le bouton du pied passe de STOP à GO (arrêt vocal, STOP console, route off, venu d'ailleurs
    que de ce doigt), un GO touché moins de `REBOND_MS` après l'image qui l'a montré la première fois
    est refusé (« GO trop tôt »). Cas visé : le doigt qui visait STOP touche le GO apparu 50 ms plus
    tôt. Au pire, retoucher GO une seconde plus tard. S'ajoute au rebond après STOP/désarmement
    (décision du 29/11), ne le remplace pas.
    **Écrit en c-2** : à chaque rendu, `logique.py` relève les rectangles des zones GO de l'image
    (écran `ok` seulement, sinon aucune) ; un GO qui n'était pas sur l'image précédente date son
    apparition de ce rendu (horloge monotone) ; un écran qui revient d'erreur fait donc apparaître son
    GO. La tuile « lance la séance » de l'écran Prêt envoie le même `jeu/console` go et suit la même
    règle : elle apparaît à l'endroit des boutons Envoyer/Coupe de l'écran Jeu (séance terminée sous le
    doigt), même risque. Le GO du gant n'est pas retenu (il ne vise rien à l'écran). Refus
    `go_trop_tot`, « refusé : GO trop tôt, retouche dans 1 s ». Conséquence : un GO touché moins de 1 s
    après le premier rendu, ou après être passé sur l'onglet Jeu, est refusé. Tests : verrou vocal à
    1 100, GO montré au rendu de 1 200, touché à 1 250 et 2 199 refusé, à 2 200 accepté ; tuile Prêt ;
    gant ; écran revenu. L'épreuve `telecommande` attend, avant TC16, 1 s après le verrou de TC13
    (rendu suivant compris).
72. **STOP passe toujours, même écran en erreur** (décision de David du 02/12, amende la décision 69) :
    écran pas `ok` (ou jamais rendu), un toucher dans la bande du pied envoie STOP ; tout autre toucher
    reste ignoré. Raison : Didier qui se promène seul (sans manche armé) n'aurait sinon aucun arrêt
    depuis l'écran ; le désarmement automatique ne couvre que les roues au manche.
    **Écrit en c-2** : la bande du pied est `ecran.dans_le_pied` (toute la largeur, y de 262 à 319,
    `CORPS_Y1` à `HAUTEUR`), pas seulement le bouton : rien n'est montré, le doigt n'a pas de cible
    plus précise. Le contact passe par `action("stop")`, le chemin du STOP normal (désarmement du
    manche d'abord, décision 12, puis le rebond). Tests : écran `erreur` et pied → `animation` false,
    `jeu/console` stop ; manche armé → cinq Twist nuls d'abord ; toucher ailleurs (y = 261 compris) →
    rien ; jamais rendu et pied → STOP.
73. **« Éteindre » arrête Didier d'abord** (décision de David du 03/12, amende la décision 58) :
    manche armé ou non, « Éteindre » confirmé passe par le chemin du STOP (désarmement du manche
    s'il est armé, décision 12, puis `jeu/console` stop et `animation` false), et seulement ensuite
    demande l'extinction à l'hôte. Raison : éteindre la télécommande, c'est perdre son bouton STOP ;
    Didier qui se promène seul doit être arrêté avant, il repart au GO d'une autre console.
    **Écrit en c-3** (branche `l4d1c-3`) : `_a_eteindre` appelle `_a_stop` (le STOP de la page
    scène, à l'identique : Twist nuls si armé, `animation` false, `jeu/console` stop), puis le pilote
    `hote` ; aucun anti-rebond n'arrête la demande (un « Éteindre » 1 ms après un STOP renvoie le STOP
    et appelle l'hôte). Gravé par `test_eteindre.py` : armé, cinq nuls, `animation` false,
    `jeu/console` stop, puis l'hôte ; désarmé, `animation` false, `jeu/console` stop, puis l'hôte ;
    hôte qui refuse, le STOP est parti. Mutants rouges : STOP retiré, ordre inversé, désarmement seul
    à la place du STOP, anti-rebond devant la demande.
    **Relecture adverse de c-3** (Fable, 03/12, rien de bloquant ; règles ajoutées, toutes dans le
    sens sûr) : (1) liaison pas `ok` : on éteint quand même, mais le bandeau le dit (« extinction : STOP
    non confirmé, liaison perdue » ou « absente ») ; (2) les boutons de la confirmation sont en BAS du
    corps, sous TOUTES les lignes de Réglages (une rafale sur Vitesse ou Luminosité tombait sur
    « Éteindre »), et « Éteindre » est refusé pendant 1 s après l'image qui montre la confirmation
    (« Éteindre trop tôt », même règle que GO, décision 71 ; redaté à chaque réouverture) ; (3) demande
    posée, état « extinction en cours » : Armer et GO refusés (bandeau) jusqu'à la mort du nœud ; (4) la
    confirmation se referme seule après 10 s sans contact. Côté mesure (décision 74), `compter_nuls.py`
    ne compte jamais bonne une rafale encore en cours au Ctrl-C, sort en code 1 dès un KO, et dit que
    « coupée net » est vu du PC : la preuve d'E3 est le `ps` vide.
74. **T3 se mesure en tuant le conteneur, manche armé** (décision de David du 03/12, amende la
    décision 59 ; question 1 du rapport de c-3 : « Éteindre » ne s'atteint qu'en quittant Conduire,
    qui désarme déjà). En E3, manche ARMÉ, David conduit (faders poussés), on tue brutalement le
    conteneur de la télécommande depuis le PC : `docker kill` (SIGKILL), puis une seconde fois un
    arrêt par SIGTERM. Attendu, lu depuis le PC par `compter_nuls.py` : **plus aucun Twist non nul
    après la mort** — cinq nuls si le chemin propre a le temps de partir, sinon rien, et le deadman de
    400 ms du robot coupe ; et **aucun processus de la télécommande vivant sur le Pi** (`ps` après
    coup). « Éteindre » se vérifie à part, manche désarmé (décision 73 : STOP puis extinction).
    **Écrit en c-3** (branche `l4d1c-3`) : `compter_nuls.py` juge une rafale finie bonne si elle finit
    par zéro à cinq nuls après un Twist non nul (« chemin propre », « interrompu », « coupée net ») ;
    plus de cinq nuls ou aucun Twist non nul : à lire ; l'échec, des Twist qui arrivent encore au
    Ctrl-C, est dit `KO`. Déroulé : `operations.md` § « Essai E3 ». Précisé : `docker stop` seul
    enverrait SIGINT (le `stop_signal` du compose, l'arrêt PROPRE, déjà éprouvé par TC22) ; le SIGTERM
    s'envoie par `docker stop --signal SIGTERM`. Le `ros2 launch` en PID 1 l'ignore (mesuré le 28/11
    sur la sono) : la télécommande conduit encore jusqu'au SIGKILL de Docker, 10 s plus tard.
75. **Zone morte des faders jusqu'à 400** (décision de David du 03/12, essai E2, amende la décision 50) :
    dix retours au repère à l'aveugle par fader donnent un écart de 307 bruts (gauche -294 … +54, droit
    -236 … +189, sur -1 000 … +1 000) ; zone morte 357, centre [-105, -118]. Les faders sans cran ne
    tiennent pas mieux un centre à l'aveugle ; ils restent un **secours** (décision de David) : la
    conduite principale sera un boîtier joystick (ticket T49). `ZONE_MORTE_MAX` passe de 300 à 400.
76. **L'accusé du STOP se lit à la couleur du bouton** (décisions de David du 05/12, ticket T56) :
    pas de nouveau chemin, l'accusé se lit sur un retour qui existe déjà. En jeu, David ne lit pas de
    texte, il voit une couleur. **STOP au repos = rouge**, comme avant. **Touché et pas encore accusé =
    le STOP clignote** (rouge), tant que l'accusé n'est pas arrivé, sans limite de temps ; le délai ne
    crée pas de couleur, il sert seulement au texte du bandeau (« STOP non reçu · retente » après 3 s
    sur la télécommande, 5 s sur la page scène). **Accusé reçu = le STOP passe en gris**, et reste gris
    jusqu'à ce que Didier reparte (le verrou levé = retour au rouge). Pas d'orange ni de vert (le vert
    pousserait à toucher GO). Le gros STOP du panneau Jeu de la page scène suit le même code.
    **Accusé = le verrou de David vu dans `jeu/intention`** (son champ `verrou`, booléen, republié
    toutes les 0,5 s et publié tout de suite après un stop par `relayer_stop`), dans un message reçu
    APRÈS le toucher. Pas `corps/etat` (relecture adverse de T56) : il dit l'état du CORPS, pas la
    réception du STOP — sous la zone du corps sûr il disait « non reçu » à tort, sous le verrou du corps
    sûr il donnait un faux gris (republication d'un jeu relancé). **Le cycle ne s'ouvre qu'avec un jeu
    vivant** au toucher (`corps/etat` frais : 3 s télécommande, 5 s page) ; sans jeu (vrai robot sans
    `didier_jeu`, mode dégradé), le STOP reste rouge, le pied dit déjà « aucun retour du robot ». **Le
    cycle se ferme** à l'accusé (gris), sur un GO envoyé (télécommande ou page, chacune le sien) ou sur
    un nouveau STOP avec un jeu vivant (qui le relance). **Un nouveau STOP sans jeu vivant ne change
    rien** (seconde relecture, N1 corrigé : le « retente » parti lui aussi dans le vide effaçait
    l'alarme) : le cycle en cours clignote encore et « STOP non reçu · retente » reste (sur la
    télécommande, c'est le bandeau de ce STOP) ; sans cycle, il n'en ouvre pas. Rien ne change à ce que publient les STOP, ni au bouton GO et à ses règles.
    **Écrit en L5 (branche `l5-t56`)** : `logique.vue()["stop_bouton"]` (`rouge`, `eteint` = la
    demi-période sombre du clignotement, 500 ms, ou `gris`), dessiné par `ecran._pied` sur le bouton
    STOP seulement ; `_a_stop` publie exactement comme avant, puis `_suivre_accuse` lit le jeu et le
    pied (une erreur y est journalisée, jamais levée vers le STOP) ; l'accusé est lu par
    `Telecommande.intention`. Le pied garde sa règle (décision 65) : un verrou de David y remplace STOP
    par GO dès que `corps/etat` le dit — **ce qu'on voit alors, c'est le pied « Stop » rouge plein avec
    le bouton GO vert, le gris ne se voit pas** (aucun élément STOP ne reste à l'écran). Le gris se voit
    quand le pied garde STOP : cause du corps sûr (zone ou verrou : « Retenu · corps sûr » depuis T59, branche `l5-t59`), ou
    tant que `corps/etat` n'a pas encore suivi l'intention. Gris et jeu plus `ok` : rouge, le gris
    revient avec le jeu. Un bandeau plus récent passe 2,5 s devant « STOP non reçu · retente ». Page
    scène : `jeu/intention` arrive déjà dans les topics du `state` ; le cycle dans `scene_jeu.js`
    (écouteurs posés après celui d'`envoyerJeu`, qui reste intact ; classes `jeu-stop-attente`,
    `jeu-stop-accuse`, rafraîchies toutes les 250 ms). **Limites acceptées** : une intention publiée
    AVANT le toucher et traitée après compte comme accusé. Fenêtre : sur la télécommande, une intention
    encore en vol (ou en file) au moment du toucher ; sur la page, la période du `state` (2 s : le
    `state` qui suit le clic peut porter une intention publiée avant lui). Elle dit `verrou` vrai si
    David l'avait posé à sa publication — y compris juste avant un GO : un STOP fait juste après un GO
    (moins d'une fenêtre) peut ainsi recevoir un faux gris si le jeu meurt entre le GO et le STOP
    (seconde relecture, N2). Et un `jeu_node` relancé qui relit une route coupée par David reprend son verrou
    et donne le gris à un STOP perdu — Didier est déjà arrêté par David, c'est accepté. Tests :
    `telecommande_core/test/test_accuse_stop.py`, `didier_web/test/test_accuse_stop.py` (le vrai
    `scene_jeu.js` joué par node ; sans node, sautés comme les autres tests node de la suite).
    Mutants, rejoués sur le code final : 32, tous rouges — 27 écrits avec le lot (accusé, ouverture et
    fermeture du cycle, N1 des deux côtés, bandeau, bornes 3 s / 5 s, clignotement, couleurs) et 5 des
    relecteurs (rafraîchissement, deux règles CSS, `jeu/intention` dans le `state`, accusé suivi avant
    le désarmement — N3). Les 17 mutants de la première version (accusé sur `corps/etat`) ne
    s'appliquent plus : leur code est parti.
77. **Le gant retient tout appui jusqu'à la trame suivante** (décision de David du 04/12, relecture adverse
    de c-4, amende la décision 57) : le masque émis est « touches tenues OU enfoncées depuis la
    dernière trame ». Sans cela, un appui enfoncé puis relâché entre deux trames (50 ms) vibrait sans
    jamais partir : 63 STOP perdus sur 100 à 20 ms, 23 à 40 ms, rejoués sur le firmware. Une tape,
    même sèche, part au moins une fois ; le vibreur ne ment plus. Contrôle en E4 : dix STOP en tapes
    sèches, comptés au PC.
78. **Un STOP efface les autres touches du même tic** (décision de David du 04/12, relecture adverse de
    c-4, précise la décision 57) : si `stop` arrive avec d'autres fronts dans la même lecture, seul
    `stop` agit, les autres sont ignorés. Sans cela, STOP + SUIVANT au même tic faisait partir une
    réplique (son et animation 5 s) juste après le STOP, et le bandeau « STOP envoyé » était écrasé.
    **Complétée le 29/12** (relecture adverse de T219) : la règle ne tenait que dans un tic, SUIVANT 50 ms
    après le STOP partait encore. Après TOUT STOP, du gant ou de l'écran, le gant ne fait que STOP pendant
    `REBOND_MS` (1 s). Un désarmement sans STOP (onglet quitté, « Lâcher ») ne le fait pas taire.
    **Touches suspectes** (seconde relecture du 29/12) : SUIVANT effleuré pendant ce silence, tenu, puis relâché
    après lui en tremblant, partait encore. Toute touche vue enfoncée pendant le silence est ignorée jusqu'à
    `REBOND_MS` après son relâchement ; elle seule, le silence du gant n'est pas prolongé. La touche de STOP
    n'est jamais suspecte. Hors silence, l'anti-rebond ne change pas. Règles dans
    `telecommande_core/filtre_gant.py`, pur.
    **Touche collée** : enfoncée sans interruption depuis 5 s (`COLLE_MS`), elle est dite au bandeau tant que ça
    dure, « bouton N collé » ou « STOP du gant collé : STOP à l'écran » (collé, il n'envoie plus rien) ; un
    bandeau plus récent et « STOP non reçu » passent devant. Conduire n'a pas de bandeau : c'est dit sur la
    ligne du compte à rebours, quand elle est libre. Aucun effet sur l'envoi des STOP.
79. **Les boutons du gant se réassignent à l'écran** (demande de David du 29/12, T219 ; amende les décisions
    50 et 57) : des touches du gant manquent ou tremblent (T53), et refaire `calibrer.py gant` puis déployer
    pour chacune est trop long.
    - **Table incomplète admise** : `stop` obligatoire avec un port, les autres facultatives. S'ajoutent aux
      cinq actions `coupe`, `haut`, `bas` et `bug`, qui ont un sens sans regarder l'écran. Jamais armer,
      lâcher, GO, éteindre ni un onglet.
    - **À l'écran** : Réglages, « Boutons du gant », une action, un appui. Le premier front est retenu et
      n'exécute rien ; ensuite, le gant ne fait que STOP pendant 1 s, et le bouton retenu est ignoré jusqu'à 1 s
      après son RELÂCHEMENT (touche suspecte, décision 78) : resté collé, il ne rend muet que lui. Le silence
      est redaté au tic qui suit l'affectation : une carte SD lente l'aurait mangé. Une touche déjà prise change d'action, l'ancienne passe à « aucun », dit au bandeau.
      Abandon : « Retour », ou 10 s après l'OUVERTURE de l'attente, qu'aucun contact ne prolonge ; le même
      silence d'1 s suit l'expiration (un appui 50 ms trop tard ferait l'ancienne action), dite « abandonné,
      rien de changé ». Gant débranché ou
      muet : l'écran d'attente le dit.
    - **Garde** : changer ou libérer un bouton est refusé pendant `REBOND_MS` après l'image qui montre la liste
      ou l'attente, comme « Éteindre » : « Retour » touché deux fois tombait sur « Noter un bug ». STOP,
      « Retour » et le gant n'en dépendent pas.
    - **STOP** : son bouton n'est jamais retenu, il fait STOP et ferme l'attente, comme le STOP de l'écran.
      Il change de bouton en DEUX appuis du même (un rebond, moins d'1 s après le relâchement, ne compte pas ;
      un autre bouton recommence), et l'ancien reste STOP jusqu'au second. Il n'en est jamais privé. Manche armé, l'écran n'est pas atteignable : passer sur
      Réglages désarme (« onglet quitté »).
    - **Gardé** dans `gant.memoire` (JSON, dossier des journaux déjà monté), qui prime d'un bloc sur
      `gant.touches`. Même règle de validation que le YAML ; refusé : la table du YAML, dit au
      journal, au bandeau dès le démarrage jusqu'au premier contact, et dans la liste, tant qu'aucune table
      neuve n'est en service, même pas gardée.
      Écrit à côté puis renommé, sans `fsync` : il se ferait dans le fil du tic, qui porte le STOP. Une
      coupure de courant dans les secondes qui suivent peut donc rendre l'ancienne table, jamais une moitié.
    - **« Aucun »** n'est sous aucune action de la liste (second contact). La 5e ligne de Réglages descend à
      y 218 : les boutons de la confirmation d'« Éteindre » passent de 62 à 36 px de haut, pour rester sous
      toutes les lignes (décision 40).
    - Tests : `test/test_boutons_gant.py`, 22 mutants, tous rouges ; 34 de plus avec la relecture du 29/12, 25 avec la seconde.
80. **Pastille « SIM »** (relecture adverse de T219, 29/12) : la même télécommande conduit le vrai robot ou la
    sim, et un redémarrage du Pi la rend au vrai robot en pleine séance. En domaine 43, « SIM » est en tête
    de TOUS les écrans, à droite des onglets, hors de toute zone tactile ; rien en 42 ni ailleurs. Le nœud
    passe son `ROS_DOMAIN_ID` à la logique (`theatre_contrats.domaine.est_sim`).
