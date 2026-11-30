# Spec L4 — télécommande neuve

**Statut : spec FERMÉE le 29/11/2026 (Fable, réponses de David le soir même, §11). L4a-1, L4a-2 et L4b
fusionnés (#85, #88, #90) ; L4c fait le 30/11 (branche `l4c`) ; reste L4d.**
Études mères : [`etude-architecture-globale.md`](etude-architecture-globale.md) §5.6 et §6 (ligne
L4), [`etudes/etude-ux-telecommande.md`](etudes/etude-ux-telecommande.md) (close le 29/11, maquette
[`maquette-regie.html`](etudes/ux-telecommande/maquette-regie.html)),
[`spec-L3-gabarit-sono.md`](spec-L3-gabarit-sono.md) (le gabarit).

Un implémenteur (Opus au minimum : ce lot ouvre un chemin roues) exécute un sous-lot sans rien
trancher. Si un fait du §0 s'avère faux sur pièce, il s'arrête et le rapporte.

**Porte de sortie du lot (étude §6)** : sim + protocole caméra 4/4 avant la mise en service ;
l'ancienne télécommande reste installée jusqu'au premier roulage au sol réussi de la neuve.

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
| `legacy/dadou_control_ros/` en entier, sa suite CI, son déploiement | **après** le premier roulage au sol de la neuve | étude §5.6 : l'ancienne est le repli |

`wheels_bridge` **reste** : les animations en dépendent (fait 1). L'étude du 01/11 le donnait à
supprimer ; c'est requalifié ici.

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
  - **Faders** (décision 22 bis) : modèle `manche.modele: faders` de la même famille ; avance = moyenne des deux, rotation = demi-différence ; un fader laissé en avant au lâcher bloque le réarmement jusqu'au retour des deux au centre. Pilote série : L4d-1.
  - **Liaison perdue n'est pas une cause de désarmement** (décision 19 : sept causes, pas huit) : manche armé, la conduite continue si `corps/etat` se périme ; seul l'armement est refusé.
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

### Chemin roues (Opus au minimum, relecture adverse Fable avant le terrain)

17. **Twist direct sur `cmd_vel_remote`**, 20 Hz, seulement quand le manche est armé. Les maxima
    sont ceux du robot (`max_linear`, `max_angular` de la configuration du pont web), multipliés
    par la vitesse manuelle.
18. **L'armement est une règle du cœur**, pas de la page. Armer est refusé si la liaison est
    perdue, si le manche n'est pas au centre, ou si le pilote du manche est muet.
19. **Désarmement** sur : « Lâcher », STOP (écran ou gant), onglet quitté, 10 s manche au centre,
    **rendu bloqué depuis 1 s** (écran figé), **manche muet depuis 200 ms**, arrêt du
    nœud. Au désarmement : cinq Twist nuls, puis plus rien ; le deadman de 400 ms couvre la suite.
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
| **L4d-1** | Pi `c` et son écran, sans le boîtier : essai d'écran (décision 4), pilotes série du gant et des faders, entrée `machines/telecommande`, déploiement, « Éteindre la télécommande » avec confirmation, repli écrit ; **décidé le 29/11 (relecture adverse de L4b)** : 8e cause de désarmement « liaison perdue » (ré-armer à la main au retour du lien), un vrai signal de vie du robot pour la liaison (aujourd'hui `corps/etat`, sim seulement) et armement refusé sur le vrai robot tant qu'il n'existe pas ; `ros2 launch` tué par SIGTERM hors PID 1 laisse le nœud orphelin et armé (`stop_signal: SIGINT` le couvre en conteneur ; à fermer au déploiement) ; zone morte des faders (10 % sans marge) jugée au protocole caméra | Pi `c` allumé avec l'écran ; protocole caméra 4/4 avec les faders avant tout roulage |
| **L4d-2** | firmware du boîtier à manche, son pilote | boîtier fabriqué ; protocole caméra 4/4 avant tout roulage |

L4a à L4c se font en sim, sans attendre le matériel.

## 7. Interdits

Aucun changement de `twist_mux`, du deadman, de `didier_corps_sur` ni de la chaîne d'arrêt du
robot. Aucune publication sur les topics de mouvement du vrai robot depuis un agent. Aucune règle dans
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
