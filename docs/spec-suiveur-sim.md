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
   **Depuis le 30/12 (retour de David), dans l'image affichée** : champ `angle` = orientation de la vue
   choisie. La vue « Large » filme Didier de face : haut y ramenait le personnage vers la caméra.
3. **Deux allures** : flèches = 0,5 m/s, Maj + flèches = 1,2 m/s (Didier suit à 0,25 m/s au plus).
4. Contrat `sim/partenaire_cmd` : champs FACULTATIFS `repere` (`monde` | `didier`) et `allure`
   (`lente` | `normale`). Absents = comportement d'aujourd'hui (`monde`, 1,2 m/s) : les épreuves ne
   changent pas. Cap de Didier inconnu : le personnage ne bouge pas, et le nœud le dit.

## 3. « Suis-moi »

1. `person_follower` est lancé par `complement_sim.launch.py` (garde 43), toujours **désactivé** (aucun
   paramètre) ; le nœud refuse aussi lui-même de démarrer hors domaine 43.
2. Bouton « Suis-moi » de la page scène, à bascule, visible seulement en répétition : il envoie
   `route off` et `follow on` ensemble ; rappuyé, `follow off`. Il rend le focus après le clic, sinon
   Espace le rebasculerait. `follow` n'entre que dans la whitelist de
   répétition (43), jamais dans celle du robot.
3. **Jamais deux conducteurs sur `cmd_vel_follow`.** Le nœud lit `route_state` (latché) :
   `on` ou `goto` coupe le suivi, et `follow on` ne démarre rien tant que c'est le cas. Route coupée par
   David, `route_driver` refuse déjà les `goto` : l'exclusion tient des deux côtés. `route off` et
   `follow on` arrivent sur deux topics sans ordre garanti : **le nœud** garde la demande 5 s au plus,
   jusqu'à voir `route_state` à `off` ou `arrived`. La page n'en retient aucune : un STOP venu
   d'ailleurs ne l'atteignait pas, et le suivi partait après lui (relecture du 29/12).
4. **Tout STOP coupe le suivi, demande en attente comprise,** et il ne repart que sur un nouveau « Suis-moi » : bouton STOP de la
   scène, STOP général, STOP de la console, « stop » dit ou tapé (`rehearsal/chat_move`), « Finir »
   (`rehearsal/cmd`). GO ne
   rallume PAS la route : « Suis-moi » l'a coupée, et le régisseur ne revient jamais sur une coupure de
   David. Seul **Route ON** la remet, et coupe alors le suivi par la règle 3.
5. État réel publié, latché, sur `follow_state` (`on` | `off` | `attente`) : le bouton montre CET état, jamais le clic.
6. **Le corps sûr doit être armé** (`corps_sur/etat` = `ARME`) : verrouillé, pas encore armé, illisible
   ou jamais reçu, `follow on` est refusé et le suivi coupé. Réarmer ne relance rien. Un obstacle
   (zone `ARRET`) ne coupe pas : le corps sûr retient les roues, il reste armé.
7. **Personne perdue 10 s d'affilée**, ou jamais vue : suivi coupé. Avant ces 10 s, un passant vu près de l'endroit où
   elle a disparu peut être pris pour elle.
8. **Pilote perdu** (onglet fermé, réseau, main prise par une autre page) : le pont web publie
   `follow off` avec le zéro de `cmd_vel_web`, en répétition seulement.
9. La logique de conduite (`follow_control.py`), ses plafonds et le corps sûr ne changent pas.
10. **La personne suivie est verrouillée** ; « regard libre », « c'est moi » ou un changement de caméra coupent le suivi
   (T237, §3 quater) : au départ du suivi, le nœud publie `designate` à l'azimut de David (§3 bis,
   règle 2), et « off » à la coupure. Mesuré le 29/12 avec le personnage de 1,88 m :
   vu de 1,5 à 8 m, mais à 4 m, de face et de dos, la vision prenait un passant ; verrouillé, il est tenu
   jusqu'à 11,5 m, et Didier l'a suivi sur 7 m, virage compris (0,25 m/s au plus, arrêt à 4,6 m).

## 3 bis. Il suit David, pas un passant (retour de séance du 29/12)

**Vu en séance :** au clic, David était DERRIÈRE Didier. La désignation prend la personne la plus centrée :
Didier s'est verrouillé sur un couple de passants, s'est arrêté devant lui (boîte 0,48) et n'a plus bougé,
bouton vert, David 8 m dans son dos. Une limite de distance n'y aurait rien fait : le couple était proche.

En sim, la position de David est connue (`scene/partenaire`), comme celle de Didier (`ground_truth/odom`).
Le nœud s'en sert pour savoir QUI suivre ; la caméra reste seule à commander l'avance.

1. **Se tourner vers lui.** Suivi actif et David hors de l'axe (écart de cap > 20°) : rotation sur place vers
   lui, au plus court, avance NULLE, vitesse bornée par `max_ang`. Fini sous 10° (hystérésis).
2. **Ne désigner qu'une fois face à lui, et à SON azimut** (T241) : `designate` = `{"azimut": x}`, l'azimut attendu
   de David à cet instant. La vision prend la personne la plus proche de cet azimut, à 0,3 au plus ; s'il n'y a personne là, elle
   attend et ne choisit personne d'autre. Avant, elle prenait la plus centrée : un passant plus centré que David était
   repris sans fin. Ensuite, n'accepter une boîte que si son azimut est celui attendu
   pour David (cap relatif et champ réel de la caméra), à une tolérance écrite et testée. Une autre boîte est
   ignorée : elle ne fait ni avancer, ni tourner, ni durer le suivi.
3. **Mauvaise personne tenue 1 s** alors que David est dans l'axe : `designate` « off », puis de nouveau l'azimut de
   David à cet instant, une fois par seconde au plus.
   Une boîte admise mais restée 1 s à plus de 0,1 de l'azimut de David compte aussi : même remède (T241).
4. **Position de David ou cap de Didier absents ou vieux de plus de 2 s : le suivi ne roule pas** et se coupe
   par la règle 7. Jamais de repli sur « la personne la plus centrée ». Âge jugé à la réception, horloge du nœud.
5. Les règles 3 à 8 du §3 priment sur la rotation : tout STOP la coupe aussi, avec le zéro franc.
6. **Plus près et plus vite, en sim seulement**, par paramètres de `complement_sim.launch.py` :
   `target_height` 0,75 (vers 2,9 m au lieu de 4), `max_lin` 0,5 m/s, l'allure des flèches seules. Les défauts du
   code et les plafonds absolus ne bougent pas. Avec Maj (1,2 m/s), David sème Didier : voulu.
7. **Le bouton dit ce qui se passe.** `follow_state` garde ses trois valeurs ; la page affiche à côté un texte
   lu sur un nouveau topic latché `follow_info` : « il se tourne vers toi », « il te suit », « il ne te voit pas »,
   « il attend : ta position ou la sienne manque », « il est assez près », ou la cause de la dernière coupure ou du dernier refus.

8. **Précisions du 29/12, après le codage.** (a) À chaque départ et avant CHAQUE désignation, Didier tourne
   jusque sous 10°, même parti d'un écart de 10 à 20° (posé contre un passant plus centré, avant T241 ; gardé). Le
   seuil de 20° ne vaut qu'une fois David tenu. (b) Le compte des 10 s sans voir David est suspendu pendant la
   rotation, et repart de zéro à sa fin ; une rotation de plus de 20 s d'affilée coupe le suivi (« il n'arrive pas à
   se tourner vers toi »). Les rotations qui s'enchaînent sans qu'une seule boîte de David soit acceptée se cumulent
   dans ces 20 s : le suivi finit toujours par se couper. (c) David dans l'axe et AUCUNE boîte acceptée depuis 1 s, qu'il y ait une
   mauvaise boîte ou pas de boîte : même remède que la règle 3, une fois par seconde au plus.

9. **Après la relecture adverse du 29/12.** (a) **La taille doit aller avec la distance.** L'azimut seul laisse passer
   un passant posé entre David et Didier, ou derrière David. La distance de David est connue : une boîte dont la
   hauteur s'écarte trop de celle attendue à cette distance est refusée comme une boîte hors d'azimut. Hauteur
   attendue calée sur les mesures (0,75 à 2,9 m, personnage de 1,88 m), saturée de près quand il sort du cadre ; la
   tolérance est écrite et doit laisser marcher David de face, de dos et de profil, de 1,5 à 8 m. (b) **Une boîte
   dont un champ n'est pas fini est refusée**, par le guide et par `FollowControl` : un seul NaN y donnait l'avance
   maximale. (c) **30 s, en temps réel, sans boîte de David acceptée : coupure**, rotation comprise. Cette borne unique
   remplace le cumul de 20 s de la règle 8 (b), qui pouvait durer 33 minutes ; les 10 s hors rotation restent.
   (d) **Caméra autre que celle de Didier : pas de suivi.** Refusé au départ, coupé en route.

Clôt T234 en sim. Sur le vrai robot, sans position connue, la question reste entière.

## 3 ter. « Suis-moi » dit ou tapé (T230)

La bouche fait EXACTEMENT ce que fait le bouton : `route off` et `follow on`. Le suiveur, le sélecteur, le régisseur et
le corps sûr ne changent pas ; ils gardent tous leurs refus et toutes leurs coupures.

1. **Reconnu par des mots, avant le LLM**, comme l'arrêt d'urgence : l'énoncé ne contient QUE l'ordre et des mots de
   remplissage (« Didier, suis-moi », « allez, suivez-moi s'il te plaît »). Une question (« tu me suis ? »), une négation, ou un
   autre mot (« je suis moi-même », « suis-moi du regard ») : pas d'ordre, la phrase va au LLM. Module pur, à côté d'`emergency.py`,
   même normalisation.
2. **« Ne me suis plus », « arrête de me suivre »** : `follow off`, même règle stricte. Un doute entre les deux = pas de départ.
3. **Sim seulement, deux verrous** : `chat_node` ne crée les publishers que si `CHAT_SUIVI` est posé (compose de la sim, absent des
   Pi) ET si le domaine est 43. Sinon la phrase va au LLM comme aujourd'hui.
4. **Un ordre donné avant un STOP ne part jamais après lui.** Un « suis-moi » tapé attend la fin de la réplique (un arrêt tapé, lui, part dès sa réception, T231), une parole attend
   la transcription. La demande porte l'heure où elle a été reçue (texte) ou dite (parole) ; tout STOP vu depuis (`rehearsal/chat_move`
   « stop », `jeu/console` stop, `rehearsal/cmd` stop ou abort, `follow` off) l'annule. Heure inconnue : pas de départ.
5. **Jamais depuis l'écoute garde** (pendant que Didier parle, elle entend son écho), ni sous la panne simulée « sourd » (il n'a
   rien entendu), ni depuis une réplique de Didier ou un tour spontané. « Ne me suis plus », lui, passe malgré la panne.
6. **Sa réplique ne ment pas.** Tour de `dire` seul, sans geste (la route est coupée, un geste serait refusé), avec une
   direction : on vient de lui demander de suivre, son corps s'en occupe, une phrase courte, sans affirmer qu'il avance déjà. Demande
   annulée : `dire` seul aussi (un geste le ferait repartir après le STOP), il dit qu'il faut le redire.

**Règles ajoutées après la relecture adverse du 29/12 (elles priment sur les précédentes) :**

7. **Strict pour partir, large pour s'arrêter.** Départ : « suis-moi », « suivez-moi » seulement ; « tu me suis » n'en est plus un
   (à l'oral, rien ne le distingue de la question). Arrêt : l'énoncé CONTIENT une négation de suivre (« ne me suis / suit / suivez
   plus » ou « pas », avec ou sans « ne », « tu » devant) ou un verbe d'arrêt suivi de « me / nous suivre » (arrête, arrêtes, arrêter,
   arrêtez, cesse, cessez), quels que soient les autres mots, et même avec un « ? ». Couper à tort ne coûte rien.
8. **Même protection que tout ordre qui met en marche** (`_emit_start`) : attendre que l'écoute garde précédente ait fini de juger ce
   qu'elle a entendu, puis vérifier et publier sous son verrou. Attente dépassée = pas de départ.
9. **L'arrêt du suivi est entendu pendant que Didier parle**, avec ou sans casque : la garde publie `follow off`, sans couper la réplique.
10. **Un ordre expire 30 s après sa réception**, et la pause du chat oublie celui tapé avant ou pendant.
11. **Annulent aussi un ordre en attente** : le corps sûr qui n'est pas armé (`corps_sur/etat`), et `route on` (David a choisi la route).
12. **Heure d'un message = son arrivée**, pas l'exécution du callback (même lecture que `chat_move`, T191).
13. **La réplique du départ ne reçoit pas l'état « ta route est coupée »**, qui contredit la direction ; le vérificateur de la réflexion non plus.

« Stop » puis « suis-moi » tapés pendant la même réplique : l'arrêt part à sa réception, puis le suivi part quand « suis-moi » est servi (l'ordre est donné après l'arrêt, T231). Accepté en sim :
un suivi lancé à la voix sans page ouverte ; il se coupe toujours après 10 s sans David. À reprendre avant le vrai robot.

## 3 quater. Rien ne repart seul, personne ne se trompe d'état (31/12)

1. **David reprend la conduite** (T240) : tout ordre de `cmd_vel_remote`, ou un ordre non nul de `cmd_vel_web`, coupe le suivi ;
   « Suis-moi » est refusé tant qu'il conduit (0,5 s). Le mux masquait le suivi, qui repartait seul au relâchement.
2. **Page perdue** (T235) : le battement de la page (`jeu/console`, 2 Hz) absent 3 s coupe le suivi, ou la demande qui attend. La page
   ne bat que visible : **onglet caché ou fenêtre réduite, le suivi se coupe en 3 s**. Sans battement à la réception de la demande
   (suivi lancé à la voix, page fermée), il est accepté : sim seulement, à reprendre avant le vrai robot.
3. **Suiveur figé plus de 2 s** (T236) : il se coupe au dégel, demande en attente comprise, et refuse un `follow on` resté plus de 2 s
   dans sa file (le STOP qui le suivait a pu en être évincé). Muet, un clic sur « Suis-moi » n'envoie que `off`. **Suiveur mort** : `follow_state` est republié chaque seconde ; vieux de
   3 s, la page dit « le suiveur ne répond plus » et `corps/etat` ne dit plus qu'il suit.
4. **Personne libérée par un autre** (T237) : un `designate` qui n'est pas le sien coupe le suivi, sans « off » : le choix de l'autre reste. « Suis-moi » après « c'est moi »
   désigne de nouveau David, d'après sa position : voulu.
5. **Rotation à l'aveugle** (T240) : cap de Didier plus vieux que 0,5 s, il ne tourne plus (2 s avant).
6. **Il sait qu'il suit** (T232) : `corps/etat` dit `en_route`, « Tu suis David », avec `suit: true` ; aucun geste ni bug joué, le
   tableau dit « Tu marches. », et le pied de la télécommande comme la paire de la page disent « en route » même hors séance (STOP offert).
7. **Panne « retard »** (T233) : route coupée, les ordres retardés sont jetés et remplacés par un zéro. Panne « gel » : c'est ce zéro qu'elle répète.

## 4. Tout au clavier

- **Entrée** hors d'un champ : le curseur va dans le champ de texte (onglet ouvert s'il le faut).
- **Échap** dans un champ où l'on tape du texte : on en sort, les flèches marchent de nouveau. **Échap**
  partout ailleurs (curseur, case, liste et bouton compris) : STOP.
- Le bouton dit « Dire » ; une ligne rappelle les touches.
- Aucun raccourci avec Ctrl, Alt ou Méta, ni pendant une composition d'accent (`isComposing`).

## 5. Tests

Purs : lacet, repère figé tant que la direction est tenue, allures, champs absents = avant. Nœud :
attente sous `on`/`goto`, chaque STOP coupe (attente comprise) et ne repart pas seul, un zéro franc à la coupure, état
latché. Pont : `follow` refusé hors répétition, présent dans les deux STOP. Lancement : `follow` jamais
lancé hors 43 ni sur un Pi. Valeurs attendues écrites en dur ; chaque règle du §3 a son mutant rouge.

## 6. Hors lot

Occlusion partielle (étude du suivi, §4) ; choix de la personne parmi les
passants ; vrai robot (relecture adverse et protocole caméra d'abord).
