# Séance sim interactive du 25/12 — David à la voix

Code : main `7617e6fb` (T157 et T158 compris). Scénario `chantiers`, graine 0, 20 pannes jouées, de 10:00:52 à 10:15:52.
Journaux : `~/tmp/didier/sim/seances/2026-12-25_1017/` (hors dépôt). Micro : casque USB.

## Retours de David, et ce que disent les journaux

| Heure | Retour | Constat | Suite |
|---|---|---|---|
| 10:04:28 | Il dit bonjour au derrière de l'éléphant ; prévenu, il se tourne et redit bonjour | Il a choisi un **demi-tour** (180°) et salue l'éléphant « côté visage » alors que le tableau le donne « à 2 m **derrière toi** ». Le tableau dit aussi « tu ne peux pas en faire le tour » ; rien ne dit où est la tête d'un objet | T159 |
| 10:10:16 | « Je suis toujours en train d'avancer », immobile | Panne jouée `reboot_sans_reprise` à 10:10:08 : le pilote de route meurt pendant « avancer 3 m ». L'issue du geste n'arrive jamais au jeu : le corps reste « en plein geste » 61 s (10:10:08 → 10:11:09), et la bouche le répète. Reparti au GO de David à 10:10:57 | T160 |
| 10:09:40 (heure probable) | Pourquoi un stop en pleine ligne droite ? | Le régisseur l'arrête pour un **pigeon à 17 m, hors de vue**. Même arrêt à 10:13:05 (grue) et 10:14:42 (panneau d'information). Une seconde plus tôt, le sélecteur refusait un arrêt à la table basse (« déjà arrêté il y a moins de 120 s ») : l'arrêt du régisseur ne passe pas par ce délai | T130, T161 |
| 10:09:59 | Il va voir le panneau, puis continue sa route | Aucun ordre « va voir le panneau » n'est parti : à « avance alors », il avance de 3 m et parle du panneau, puis la panne ci-dessus. Le GO le remet sur sa route | T160, T162 |
| 10:11:51 | « Je roule toujours vers ce panneau violet », panneau derrière | Le tableau disait à la même seconde : `poster_bizarre` (panneau violet et vert) « à 6 m derrière toi ». Aucun démenti | T162 |
| 10:14:25 | David ne dit rien, réponse sur « un chien qui mange une télécommande » | Pannes **jouées** par la régie : phrase fantôme `parle_au_bus` pendant `contresens`. Pas un défaut de Didier, mais rien ne le montre à l'écran | T163 |
| 10:16:24 | « Je roule sur le chemin », immobile | « avancer 3 m » accepté par le jeu puis refusé par le régisseur (`bord_du_chemin`) dans le même dixième de seconde. La bouche ne lit que la première réponse : « ton corps a commencé » | T164 |
| 10:16:37 | « Je suis au bord du chemin et ça s'arrête » ; bon rattrapage | Le refus est dit 13 s après, le rattrapage (« je roulais seulement dans ma tête ») 26 s après. Apprécié de David | T164 |

## Vu en plus dans les journaux

- 10:12:53 : **rattrapage à tort.** « Me voilà reparti » démenti pendant 1,3 s de panne `fader_mort` ; servi 13 s plus tard, alors que Didier roulait depuis 14 s : il s'excuse d'être arrêté. Le metteur en scène garde la même idée fausse et l'arrête à 10:13:05 (T165).
- 10:05:12 : « Continue vers les anneaux » → il va vers le carrousel tout droit, **à travers l'éléphant**, et cale (« stalled ») ; il accuse le manège. Pas de contournement d'obstacle dans un aller voir (T166).
- 10:08:26 : « je suis dans l'allée centrale » après un simple pivot de 30° (famille T162).
- 10:02:39 et 10:07:08 : l'écoute rend du russe et de l'arabe malgré le réglage français ; Didier y répond (T167).
- 10:00:57 : arrêt d'urgence vocal sur une phrase qui ne lui était pas adressée, 5 s après le GO ; arrêté jusqu'au GO de 10:03:26. Le micro écoute et répond **avant** le GO, donc aussi aux conversations de David (T168).

## Ce qui a bien marché

- « Va voir » la grue : arrêt au bord du chemin, dit honnêtement. « Recule » : refusé clairement.
- Les refus de la sécurité (trop près devant) sont dits tout de suite et justes.
