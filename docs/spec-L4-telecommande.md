# Spec L4 — télécommande neuve

**Statut : spec FERMÉE le 29/11/2026 (Fable, réponses de David le soir même, §11). L4a-1, L4a-2 et L4b
fusionnés (#85, #88, #90) ; L4c fusionné (#95) ; reste L4d. L4d-1 est coupé en deux
le 30/11 (§12, spec fermée par Fable ; David a répondu oui aux trois questions du §12.3) : L4d-1a,
logiciel en sim, fusionné (#99) après relecture adverse Fable ; L4d-1b, matériel.**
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
6. **Impro.** `jeu/impro` et `jeu/impro_state` sont contractés, sans aucun nœud derrière (lots
   impro gelés).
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
| `legacy/dadou_control_ros/` en entier, sa suite CI, son déploiement | **fin de L4d-1b** (protocole caméra 4/4 de la neuve ; question 3 du §12.3, oui de David le 30/11) | elle ne conduit plus depuis L4d-1a ; le repli réel est la page scène, éprouvée chaque nuit |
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
13. **GO** : `rehearsal/cmd` `"start"` si la séance est en `attente`, puis `jeu/console` `go`.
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
  - **Zone morte du cœur** (décision 21) : 10 % de la course, par axe ; « au centre » = chaque axe dedans (les deux faders, pas leur somme).
  - **Armer** est aussi refusé hors de l'onglet Conduire (sinon « onglet quitté » ne désarmerait plus rien). « Pas de jeu » ne l'empêche pas (§10 : la conduite est apportée au vrai robot).
  - **Désarmement** : les cinq Twist nuls partent d'un coup, puis `jeu/console` stop (décision 20) ; le STOP désarme d'abord puis envoie le STOP de la page scène, dont le `jeu/console` stop vaut celui du désarmement.
  - **Rendu bloqué** : aucun rendu depuis plus de 1 s, constaté au tic suivant (un seul fil : pendant le blocage rien ne part, le deadman de 400 ms arrête Didier). Le Twist part AVANT le rendu, pour qu'un rendu qui bloque ne retienne aucune consigne. `rendu_ms` est borné à 500 (au lieu de 1 000) pour garder la marge sous 1 s.
  - **Faders** (décision 22 bis) : modèle `manche.modele: faders` de la même famille ; avance = moyenne des deux, rotation = demi-différence ; un fader laissé en avant au lâcher bloque le réarmement jusqu'au retour des deux au centre. Pilote série : L4d-1b (décision 35).
  - **Liaison perdue n'est pas une cause de désarmement** (décision 19 : sept causes, pas huit) : manche armé, la conduite continue si `corps/etat` se périme ; seul l'armement est refusé. **Remplacé par L4d-1a** (décisions 26 à 28 : huit causes, et la liaison ne se lit plus sur `corps/etat`).
  - **Sim** : `telecommande/sim/manche` (position d'essai ; s'en taire = manche muet) et `telecommande/sim/figer` (le prochain rendu bloque) au contrat, refusés hors domaine 43 avec le pilote `sim`.
  - **Arrêt du nœud** : le gabarit (`theatre_gabarit/noeud.py`) prend SIGINT/SIGTERM lui-même ; avec le gestionnaire de rclpy, le contexte était fermé avant le repos et les Twist nuls ne pouvaient pas partir (mesuré le 29/11). Dès le premier signal, les suivants sont ignorés jusqu'à la sortie (un second signal interrompait le repos : un zéro sur cinq).
  - **Relecture adverse du 29/11** : anti-rebond de 1 s après un STOP ou un désarmement (armer et GO refusés : un second contact sur Lâcher ou sur le pied tombait sur Armer ou GO), bouton Armer hors de la zone de Lâcher ; armer depuis l'écran seulement ; une position illisible du manche ne compte pas (muet) ; horloge MONOTONE pour tous les délais de la logique (le gabarit ; l'enveloppe d'état garde l'heure murale, et la sono, dont le `debut_ms` est lu par la page scène, garde l'horloge murale).
  - **Épreuve** (§4) : TC8 à 100 % de vitesse manuelle, armer et pousser (exactement le plafond, Didier avance), TC9 lâcher, TC10 rendu bloqué (repère = la demande de blocage ; dernier Twist poussé ≤ 300 ms après, `cmd_vel` nul ≤ 1 s après lui, désarmé ≤ 1,5 s), TC11 manche muet (≤ 350 ms : au pire 300 ms de tics + une période de gigue ; 274 ms mesurés), TC12 GO après la conduite ; STOP, ordre refusé et GO deviennent TC13-TC15 ; TC16, EN DERNIER, l'arrêt du service télécommande manche armé (cinq nuls reçus).
- **L4c** (précisé le 30/11 en cours de lot, par l'implémenteur ; la spec reste fermée) :
  - **D20 d'abord** : la vidéo du pont web sort dans `didier_web/video.py` (comportement inchangé), le plafond du cliquet de `web_bridge_node.py` baisse à sa taille ; les ajouts de L4c sont compensés dans le même fichier (abonnements vidéo branchés sur `video.py`, code mort retiré).
  - **Paire STOP / GO de la page scène** (affichage seul) : jugée par le pont (`didier_web/paire_jeu.py`, la lecture du pied de l'écran de la télécommande sur `corps/etat` et `rehearsal/state`), envoyée dans `state.jeu_paire`, peinte par la page : STOP à anneau blanc = retenu par David (console, voix, route off) jusqu'au GO ; GO vert = séance en cours sans verrou ; aucune = pas de retour du robot ou séance pas lancée. STOP ne pâlit jamais. Le chemin du STOP et le GO ne changent pas ; « séance pas lancée » n'est PAS devenu un état qui lance la séance au GO (question 7 de l'étude UX, pour la page : hors « affichage seul »).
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
