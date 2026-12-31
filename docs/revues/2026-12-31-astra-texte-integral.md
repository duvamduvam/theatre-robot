# Texte intégral des réponses de GPT-6 Astra (31/12/2026)

Commit relu : `f77afdf4`. Texte brut, non corrigé ; mise en forme du chat perdue.
Tri et contrôle : [revue externe](2026-12-31-revue-externe-astra.md).

---

# Lot 01-roues-corps-sur

Les quatre repères, dans l’ordre : 5c6e90, 38f307, 05376b, 2050db. Aucun ne manque.

Repères reçus, dans l’ordre : 5c6e90 — 38f307 — 05376b — 2050db. Aucun ne manque.

J’ai lu les 36 fichiers et reproduit plusieurs cas limites dans les modules Python purs extraits du texte. Je n’ai pas exécuté ROS, Gazebo ni le matériel. Les dépendances absentes ne sont pas considérées comme vérifiées.

## 1. Critique — un payload NaN devient une commande d’avance finie

Localisation : packages/didier_drive/didier_drive/wheels_payload.py:47-48

```
47| left = max(-1.0, min(1.0, left))
48| right = max(-1.0, min(1.0, right))
```

Scénario. Un StringTime avec anim=True contient [NaN,NaN]. Le json.loads utilisé par wheels_bridge_node.py:65 accepte ces valeurs. Avec cet ordre des arguments, le bornage Python transforme chaque NaN en 1.0.

Résultat reproduit : payload_to_pair(...) renvoie (1.0, 1.0).

Conséquence. Une commande invalide devient une avance valide. Le contrôle des valeurs finies du corps sûr et du deadman ne peut plus la détecter. Si les autres autorisations sont réunies, le robot avance au plafond du canal au lieu de s’arrêter.

Plus petite correction. Avant toute division ou saturation, vérifier que les deux valeurs sont numériques, non booléennes et finies, dans les deux formats, liste et dictionnaire. Sur une valeur invalide, produire un arrêt explicite plutôt qu’une paire saturée ou une exception.

Certitude : certain, reproduit.

## 2. Critique — un balayage entièrement NaN déclare l’espace libre et nourrit la garde

Localisation : packages/didier_corps_sur/didier_corps_sur/balayage.py:111,116-117,135

```
111| d_min = d_essieu = math.inf
116| if not math.isfinite(r):
117| continue
135| return Lecture(tuple(motifs), d_min, d_min == 0.0, len(distances), valides, temoin, d_essieu)
```

Scénario. Avec lidar.temoin.exige: false, comme dans la configuration fournie, le pilote continue à publier 360 valeurs NaN, avec une géométrie finie et des horodatages frais croissants. Le nombre de rayons est suffisant ; aucun motif ne signale l’absence totale de mesures exploitables.

Résultat reproduit : valide=True, d_min_m=inf, puis zone LIBRE. moteur.py:164-165 appelle alors balayage_valide(t).

Conséquence. Un capteur devenu illisible peut armer le corps sûr ou libérer sa zone d’arrêt, puis autoriser l’avance alors qu’aucun obstacle n’est réellement observé. Les NaN ont disparu avant le contrôle de Zones, qui ne reçoit que inf.

Plus petite correction. Ajouter un motif d’invalidité pour un balayage entièrement NaN ou constitué de mesures rejetées. Distinguer explicitement les mesures invalides d’un « aucun retour » éventuellement représenté par +inf selon le contrat du pilote. Un balayage illisible ne doit ni nourrir la garde ni libérer les zones.

Certitude : certain, reproduit. La configuration effectivement déployée sur la machine n’est pas fournie.

## 3. Critique — une géométrie de scan dégénérée conserve une couverture déclarée fictive

Localisation : packages/didier_corps_sur/didier_corps_sur/balayage.py:106

```
106| if not (math.isfinite(angle_min) and math.isfinite(increment)):
```

La couverture reste calculée uniquement à partir des masques, dans packages/didier_corps_sur/didier_corps_sur/couverture.py:82 :

```
82| if dans_masque(relevement_deg(pose, x, y), masques):
```

Scénario. Un scan contient 360 distances de 5 m, mais angle_increment=0. Tous les points sont placés sur le même rayon. Le scan passe néanmoins la validation ; la couverture calculée au démarrage continue d’annoncer l’avant comme vu. Un scan tronqué sur un secteur étroit présente le même défaut de principe.

Résultat reproduit pour l’incrément nul : valide=True, distance minimale 5.03, zone LIBRE.

Conséquence. Le robot peut avancer vers un obstacle situé hors de l’unique direction effectivement observée, sans déclencher avant_aveugle ni capteur_perdu.

Plus petite correction. Refuser les scans dont la géométrie ne correspond pas à celle sur laquelle repose la couverture : incrément non nul, étendue et résolution attendues. Si plusieurs géométries sont autorisées, intégrer leur champ réellement balayé au calcul de couverture plutôt que conserver la couverture statique.

Certitude : certain, reproduit.

## 4. Majeur — les commandes anciennes sont réhorodatées comme fraîches à leur traitement

Localisation : packages/didier_drive/didier_drive/twist_deadman_node.py:66,89-90

```
66| self.subscription = self.create_subscription(Twist, CMD_VEL_MUX_TOPIC, self.listener_callback, 10)
89| self.deadman.feed(self.now_ms())
90| self.publisher.publish(twist)
```

Même problème à l’entrée du corps sûr, dans packages/didier_corps_sur/didier_corps_sur/corps_sur_node.py:140 :

```
140| self._publier(self.corps.consigne(canal, self._maintenant(), msg.linear.x, msg.angular.z))
```

Scénario. Une commande non nulle reste dans une file DDS ou attend pendant une suspension de l’exécuteur. La source s’arrête. Lors de la reprise, le message est traité comme une commande nouvelle, même si son émission remonte à plus que le délai de garde. Un zéro éventuellement publié auparavant par le timer peut ainsi être suivi de cette ancienne commande non nulle.

Conséquence. Reprise ou prolongation du mouvement sans ordre encore valide. Le deadman mesure le temps depuis le traitement local, pas depuis l’émission de l’ordre. Les Twist sans horodatage ne permettent pas de distinguer les deux.

Plus petite correction. Transporter une échéance ou un horodatage d’origine vérifiable, conservé jusqu’au dernier contrôle avant actionnement, et rejeter les commandes expirées avant de nourrir la garde. Passer les files de commandes à profondeur 1 réduit l’arriéré, mais ne corrige pas à lui seul le défaut.

Certitude : certain pour l’acceptation d’une commande retardée ; le délai réel dépend du transport et de l’ordonnancement.

## 5. Majeur — le corps sûr oublie un arrêt d’urgence déjà actif au redémarrage

Localisation : packages/didier_corps_sur/didier_corps_sur/garde.py:85

```
85| self._e_stop = False
```

packages/didier_corps_sur/didier_corps_sur/contrat.py:63

```
63| E_STOP: Qos(fiable=True, profondeur=10),
```

Le champ latche vaut par défaut False ; cet abonnement est donc VOLATILE.

Scénario. L’arrêt d’urgence a été publié à True, puis le corps sûr redémarre alors que l’arrêt reste enclenché. Si l’émetteur ne republie qu’aux changements d’état, le nouvel abonnement ne récupère pas la valeur précédente. Même un éditeur TRANSIENT_LOCAL ne fournit pas ici une garantie de récupération historique à cet abonnement volatile.

Conséquence. Le corps sûr peut repasser ARME après la santé capteur et le battement superviseur, puis publier des commandes autonomes alors que l’arrêt d’urgence est toujours actif. Le passage effectif aux roues dépend du verrou du mux et de son propre état : son implémentation n’est pas fournie.

Plus petite correction. Initialiser l’arrêt d’urgence à un état inconnu bloquant, levé uniquement après réception d’un état explicite. Pour récupérer l’état après redémarrage, rendre compatibles la publication persistante et l’abonnement TRANSIENT_LOCAL. Vérifier la même propriété sur la voie remote/mux.

Certitude : certain pour le corps sûr ; à vérifier pour l’effet final aux roues, faute du producteur e_stop et du code du mux.

## 6. Majeur — l’arrêt du dernier deadman ne publie aucun arrêt des roues

Localisation : packages/didier_drive/didier_drive/twist_deadman_node.py:110-114

```
110| rclpy.spin(node)
111| except Exception as e:
112| logging.error(e, exc_info=True)
113| finally:
114| rclpy.shutdown()
```

Scénario. Une commande non nulle vient d’être publiée sur cmd_vel, puis le processus s’arrête ou quitte spin sur exception. Le finally ferme ROS sans publier de zéro et sans destruction explicite du nœud. Une exception journalisée peut également conduire à une fin normale du programme, sans code d’échec explicite.

Conséquence. La dernière consigne aval reste non nulle. Si le contrôleur moteur ne possède pas de garde indépendante, le mouvement peut persister après la mort du maillon censé l’arrêter. Je ne peux pas affirmer que cette garde aval manque : wheels_node et le pilotage matériel sont absents.

Plus petite correction. Pour l’arrêt contrôlé, commander zéro pendant que le contexte ROS est encore utilisable, détruire explicitement le nœud et retourner un code d’échec après exception. Cela ne couvre ni SIGKILL ni un processus figé : vérifier ou ajouter une expiration indépendante côté actionneur.

Certitude : certain pour l’absence de zéro et le traitement de l’exception ; à vérifier pour la persistance physique. Critique si aucune garde aval n’existe.

## 7. Majeur — une avance interdite par la durée sort avant le zéro de coupure

Localisation : packages/didier_corps_sur/didier_corps_sur/moteur.py:190,193-194

```
190| self.garde.noter_sortie(canal, t, v_sortie == 0.0 and w_sortie == 0.0, avance=v_sortie != 0.0)
193| sorties.append(Sortie(canal, v_sortie, w_sortie, motif))
194| return sorties + self._zeros_si_bascule(t)
```

Scénario. Un pivot pur autorisé dure 6 secondes : il reste sous la limite de pivot de 12 secondes. Une demande d’avance arrive ensuite. filtrer l’accepte encore ; c’est noter_sortie, après le filtrage, qui constate qu’une avance ferait désormais appliquer la borne de 4 secondes et active pause_duree.

Résultat reproduit : la méthode renvoie successivement :

(v=0.2, w=0.0, motif=None)
(v=0.0, w=0.0, motif=PAUSE_DUREE)

Conséquence. Le nœud publie réellement une commande d’avance puis un zéro. Ces publications ne sont pas atomiques ; un consommateur peut appliquer la première avant de recevoir la seconde. La règle annoncée « pivot de 6 s suivi d’une avance : coupé aussitôt » n’est donc pas respectée.

Plus petite correction. Si noter_sortie fait apparaître la pause, remplacer la sortie candidate par un zéro avant de l’ajouter aux publications, et enregistrer la sortie réellement émise comme nulle. Ne pas publier un ordre interdit pour le compenser ensuite.

Certitude : certain, reproduit.

## 8. Majeur — la configuration réelle autorise la suppression complète de la durée maximale

Localisation : packages/didier_corps_sur/didier_corps_sur/reglages.py:204-205

```
204| _exiger(garde.duree_max_mouvement_s >= 0 and garde.pause_s >= 0,
205| "duree : duree_max_mouvement_s et pause_s ≥ 0 attendus (0 = durée non bornée)")
```

packages/didier_corps_sur/didier_corps_sur/garde.py:230-232

```
230| if self.p.duree_max_mouvement_s <= 0:
231| self.pause_duree = False
232| return
```

Scénario. Dans un YAML terrain: reel, définir duree_max_mouvement_s: 0. Le chargeur accepte cette configuration, y compris en domaine 42. La garde désactive alors les limites de translation et de pivot, malgré la borne séparée de 15 secondes imposée au paramètre de pivot.

Résultat reproduit : configuration réelle acceptée ; pause_duree=False après une séquence de sorties allant jusqu’à 100 secondes.

Conséquence. Une source restant active peut entretenir un mouvement sans limite de durée. Le contrôle du paramètre de pivot donne alors une garantie qui n’est pas appliquée.

Plus petite correction. Réserver la valeur zéro au terrain de simulation. En réel, imposer une durée strictement positive, plafonnée à la limite approuvée ; imposer également une pause strictement positive si elle doit représenter un arrêt effectif.

Certitude : certain, reproduit. Le contrat de domaine absent n’a pas été simulé : le cas terrain: reel testé ne prend pas sa branche.

## 9. Majeur — un battement tardif efface la perte du superviseur avant son évaluation

Localisation : packages/didier_corps_sur/didier_corps_sur/garde.py:120-122

```
120| def battement(self, t: float) -> str:
121| self._battement_t = t
122| return self.tic(t)
```

Scénario. Le dernier battement date de t=0, avec une expiration à 1 seconde. Un tic à 0.99 ne constate pas encore de perte ; le capteur reste sain. Un nouveau battement arrive à 1.02, avant le prochain tic. La méthode remplace l’ancien horodatage avant de vérifier sa péremption.

Conséquence. La liaison a dépassé son délai autorisé, mais le corps reste ARME au lieu de verrouiller et d’exiger un réarmement. La correction déjà appliquée au capteur dans balayage_valide, qui évalue l’ancien état avant de le rafraîchir, manque pour le superviseur.

Plus petite correction. Appeler self.tic(t) avant d’écrire _battement_t, puis réévaluer après mise à jour. Une perte constatée reste ainsi verrouillée même si le battement vient de reprendre.

Certitude : certain, reproduit.

## 10. Majeur — dépendance ROSIDL inexistante sous son nom déclaré

Localisation : packages/theatre_interfaces/package.xml:12

```
12| <buildtool_depend>rosidl_default_generator</buildtool_depend>
```

Scénario. Installation des dépendances depuis les manifests dans un environnement Jazzy propre.

Conséquence. La dépendance déclarée est rosidl_default_generator, alors que le paquet standard est rosidl_default_generators, au pluriel. La résolution des dépendances échoue ; une image prééquipée peut masquer le problème sans corriger le manifest.

Plus petite correction. Remplacer le nom par rosidl_default_generators. Vérifier ensuite la cohérence du find_package dans le CMakeLists.txt, non fourni.

Certitude : certain pour le nom erroné ; compilation complète non exécutée.

Fichiers jugés sains dans le périmètre fourni

Aucun défaut établi à la lecture dans les fichiers suivants — ce n’est pas une validation matérielle ou exhaustive :

packages/didier_drive/setup.py
packages/didier_drive/didier_drive/__init__.py
packages/didier_corps_sur/package.xml
packages/didier_corps_sur/setup.py
packages/didier_corps_sur/didier_corps_sur/__init__.py
packages/didier_corps_sur/didier_corps_sur/filtre.py, pour les paramètres validés ; le défaut d’ordre de publication est dans moteur.py.
packages/didier_corps_sur/didier_corps_sur/zones.py, pour son contrat d’entrée ; les scans illisibles sont incorrectement déclarés valides en amont.
packages/didier_corps_sur/didier_corps_sur/geometrie.py, pour les calculs sur des paramètres finis et cohérents, pas pour l’exactitude des cotes physiques.
Les six définitions fournies sous packages/theatre_interfaces/msg/ et packages/theatre_interfaces/srv/.
Ce que je n’ai pas pu juger
Arrêt physique après mort ou gel du processus : wheels_node, commande PWM, contrôleur moteur, garde matérielle, état des sorties au démarrage et coupure d’énergie absents.
Homme-mort et liaison télécommande : code telecommande_core absent. Le commentaire « un seul écrivain » ne démontre ni l’exclusivité ni l’expiration des ordres.
Arrêt d’urgence de bout en bout : producteur, câblage et implémentation exacte de twist_mux absents. En particulier, je n’ai pas validé qu’un verrou publie un zéro plutôt que de simplement interrompre le flux et laisser le deadman attendre son expiration.
Configuration réellement déployée : le lancement charge /home/ros2_ws/src/robot/conf/corps_sur.yaml, pas nécessairement le YAML de référence fourni. Cotes, masques, témoin optique, superviseur exigé et calibration vitesse/PWM restent à vérifier.
Sécurité informatique : politiques DDS/SROS2, permissions de publication et de réarmement, exposition réseau et implémentation web absentes. Le domaine ROS et le namespace ne prouvent pas une autorisation d’accès.
Intégration et outils de mesure : contrats theatre_contrats, pilote lidar, URDF, Docker Compose, unités systemd, fichiers CMake et tests cités absents. Les deux outils de mesure ne sont pas classés parmi les fichiers sains ; leurs résultats de calibration et leur orchestration n’ont pas été validés.

---

# Lot 02-coeur-lib

71eddf → c030a9 → 3b3fdc → dcd13d

Les quatre repères sont présents dans le fichier joint, jusqu’à sa fin.

Repères, dans l’ordre : 71eddf → c030a9 → 3b3fdc → dcd13d. Aucun ne manque dans le fichier joint.

Relecture statique et reproductions isolées sur doubles de test, sans exécution ROS ni matériel. Les commentaires ne sont pas traités comme des preuves de sécurité.

Critiques — roues
## 1. La sortie du processus ne coupe pas les roues ; son blocage neutralise aussi le dernier homme-mort

Chemin : packages/didier_core/didier_core/nodes/wheels_node.py:67–68

```
67| finally:
68| rclpy.shutdown()
```

Le contrôle d’arrêt est exécuté par ce même nœud :

```
44| self.timer = self.create_timer(0.1, self.timer_callback, clock=Clock(clock_type=ClockType.STEADY_TIME))
```
Déclenchement : une consigne non nulle est appliquée, puis arrêt normal du nœud, interruption clavier, arrêt du contexte ROS, processus tué ou bloqué.
Conséquence : à la sortie, aucune écriture de PWM nul ; en cas de blocage ou de mort, plus de minuteur pour appliquer les 400 ms. Si le PCA9685 et la puissance moteur restent alimentés sans coupure indépendante, la dernière sortie peut persister.
Plus petite correction : pour une sortie normale, appeler une coupure robuste dans le finally, avant destruction du nœud et arrêt ROS. Pour un processus mort ou bloqué, un finally ne suffit pas : il faut une autorisation moteur à expiration, contrôlée indépendamment de ce processus, par exemple via une coupure matérielle/OE.
Certitude : certain pour l’absence de coupure logicielle. Le maintien effectif des moteurs dépend du câblage et d’une éventuelle sécurité indépendante, non fournis.
## 2. Une erreur I²C sur un canal empêche de tenter l’arrêt de l’autre

Chemin : packages/didier_core/didier_core/actions/wheels.py:157–159

```
157| def stop(self):
158| self.left_pwm.duty_cycle = 0
159| self.right_pwm.duty_cycle = 0
```

L’accès à cette coupure dépend aussi de lectures matérielles :

```
139| if self.left_pwm.duty_cycle != 0 or self.right_pwm.duty_cycle != 0:
167| if self.left_pwm.duty_cycle == 0 and self.right_pwm.duty_cycle == 0:
```
Déclenchement : erreur, même transitoire, lors de l’écriture du zéro gauche. Autre cas : une lecture préalable échoue lors du traitement d’un Twist nul ou du minuteur.
Conséquence : dans le premier cas, aucune tentative de coupure droite ; dans le second, aucune coupure n’est tentée pendant cet appel. Le except OSError: self.stop() d’update_cmd() hérite du même défaut.
Plus petite correction : tenter les deux écritures indépendamment, conserver puis signaler les erreurs après les tentatives. Ne pas conditionner une coupure de sécurité à une lecture préalable réussie. Sur sortie inconnue, retirer l’autorisation matérielle si elle existe.
Certitude : certain. Reproduit : erreur gauche → zéro tentative d’écriture droite, PWM droit inchangé.
## 3. Une consigne retardée est acceptée comme fraîche et réarme les 400 ms

Chemin : packages/didier_core/didier_core/nodes/wheels_node.py:38–42

```
38| self.subscription = self.create_subscription(
39| Twist,
40| CMD_VEL_TOPIC,
41| self.cmd_vel_callback,
42| 10)
```

Chemin : packages/didier_core/didier_core/actions/wheels.py:114

```
114| self.move_time = maintenant_ms()
```
Déclenchement : l’abonnement existe déjà ; son traitement est suspendu ou retardé pendant que des commandes s’accumulent. À la reprise, une ancienne commande de mouvement est distribuée.
Conséquence : le message ne porte pas d’âge exploitable ici : le code applique la consigne puis démarre un nouveau délai de 400 ms à partir de son application, pas de son émission. Une consigne devenue invalide peut donc remettre les roues en mouvement.
Plus petite correction : transmettre et vérifier une date d’émission/échéance selon un contrat temporel explicite, puis couper sur commande périmée. Passer la profondeur à 1 réduit l’historique, mais ne rend pas fraîche la dernière commande conservée.
Certitude : certain pour l’acceptation locale sans contrôle d’âge. Je ne peux pas établir les protections supplémentaires du producteur : twist_deadman et sa configuration ne sont pas fournis.
Majeurs — commandes et actionneurs
## 4. La durée réellement jouée peut différer de celle soumise à la validation des roues

Chemin : packages/didier_core/didier_core/sequences/animation_manager.py

```
274| self.duration = msg[DURATION]
297| if roues and not self.roues_autorisees(self.current_animation):
303| self.wheels_animation = Track.emissions(roues, self.duration, now)
```
Déclenchement : lancement d’une séquence ordinaire avec roues, validée pour sa durée de fichier, mais avec une surcharge DURATION plus longue. L’exception qui interdit cette surcharge concerne seulement les « bugs joués ».
Conséquence : la validation reçoit self.current_animation, dont la durée reste celle du fichier ; l’exécution utilise une autre durée. Si la validation porte bien sur {duration, wheels}, comme annoncé dans ce fichier, un déplacement plus long que celui validé est autorisé.
Plus petite correction : refuser la surcharge de durée pour une piste roues non vide, ou faire valider le contenu effectif comprenant la durée surchargée.
Certitude : probable. La divergence entre contenu vérifié et exécuté est certaine ; la vérification exacte dépend de theatre_contrats.donnees.roues_validees, absent.
## 5. Le moteur temporel rejoue des ordres de mouvement déjà dépassés

Chemin : packages/didier_core/didier_core/sequences/track.py:86–91

```
86| if self._index < len(self._activations):
87| instant, value = self._activations[self._index]
88| if now_ms - self._start_ms >= instant:
89| self._index += 1
90| self._last_value = value
91| return value
```
Déclenchement : séquence de 10 s : avance à 0 ms, arrêt à 1 000 ms ; premier traitement seulement à 2 000 ms, avant la fin globale.
Conséquence : le premier poll() rend encore l’avance ; le suivant seulement rend l’arrêt. Après une suspension, l’ordonnanceur émet donc un mouvement qui aurait déjà dû être terminé, au lieu de l’état courant.
Plus petite correction : pour les pistes de consigne de mouvement, consommer les activations échues et ne rendre que la dernière applicable, ou abandonner la piste avec arrêt si le retard dépasse une limite. Ne pas appliquer aveuglément cette fusion aux événements audio.
Certitude : certain. Reproduit : à 2 000 ms, [50, 50] ; à 2 050 ms, [0, 0]. L’effet final sur les roues dépend du pont wheels_bridge, absent.
## 6. Une consigne servo valide de 1 devient 99 — le suivi des yeux la produit réellement

Chemin : packages/didier_core/didier_core/actions/servo.py:171–173

```
171| if 0 < value <= 1:
172| value = value * 100
173| self.target_pos = max(INPUT_MIN, min(INPUT_MAX, value))
```

Producteur concerné, packages/didier_core/didier_core/nodes/gaze_follower_node.py :

```
143| self.declare_parameter("eye_gain", 49.0)
144| self.declare_parameter("eye_center", 50)
145| self.declare_parameter("eye_direction_sign", -1)
```
Déclenchement : suivi activé, personne au bord droit : avec ces réglages, la consigne des yeux converge vers 1.
Conséquence : le servo reçoit une cible 99, à l’extrémité opposée. La rampe limite la vitesse, pas cette inversion de destination. La simulation du regard ne traverse pas cette conversion matérielle.
Plus petite correction : supprimer l’interprétation implicite en fraction ; conserver une seule unité, 0–99. Si des producteurs utilisent réellement des fractions, leur donner un champ ou une conversion explicite.
Certitude : certain. Reproduit sur les deux classes : sortie du regard 1, cible du servo 99.
## 7. Une consigne servo NaN provoque un déplacement vers la borne haute

Chemin : packages/didier_core/didier_core/actions/servo.py

```
132| elif isinstance(msg[self.servo_type], (int, float)) and not isinstance(msg[self.servo_type], bool):
173| self.target_pos = max(INPUT_MIN, min(INPUT_MAX, value))
```
Déclenchement : Servo.update() reçoit un flottant NaN, ou appel direct à set_target(NaN).
Conséquence : ce bornage ne rejette pas NaN : avec cet ordre des arguments, la cible devient 99. Une valeur invalide commande donc un déplacement réel.
Plus petite correction : vérifier le type et math.isfinite() avant toute modification d’état ; refuser la consigne et appliquer la politique de repli définie. Étendre cette validation aux positions de repos et paramètres aléatoires.
Certitude : certain dans l’action, reproduit. L’acceptation de NaN depuis le JSON dépend du codec theatre_contrats.stringtime, absent ; je ne la suppose pas.
## 8. Un seul azimut NaN empoisonne durablement le suivi du regard

Chemin : packages/didier_core/didier_core/move/gaze_control.py

```
308| if confidence < self.confidence_min:
317| self.ema = self.ema_alpha * azimuth + (1.0 - self.ema_alpha) * self.ema
329| return max(low, min(high, raw))
```

Le nœud transmet directement les coordonnées ROS, sans filtre numérique :
packages/didier_core/didier_core/nodes/gaze_follower_node.py:297

```
297| self.gaze.update(msg.point.x, msg.point.y, msg.point.z, now)
```
Déclenchement : un PointStamped avec azimut NaN et confiance valide, suivi de détections normales.
Conséquence : l’EMA reste NaN ; le bornage choisit la borne haute. Les détections normales rafraîchissent le délai sans réparer l’EMA : le cou reste attiré vers cette borne au lieu de suivre la cible.
Plus petite correction : rejeter les valeurs non finies avant de modifier l’EMA ou l’horodatage ; vérifier également les plages d’azimut et de confiance. Réinitialiser un état de filtre déjà non fini.
Certitude : certain. Reproduit : cible 70 avec les réglages par défaut, toujours 70 après une détection valide centrée.
## 9. Les échéances d’animation et de servo utilisent encore l’heure murale

Chemin : packages/dadou_utils_ros/dadou_utils_ros/utils/time_utils.py:16

```
16| return round(time.time() * 1000)
```

Chemin : packages/didier_core/didier_core/actions/servo.py

```
107| self.animation_deadline = TimeUtils.current_milli_time() + msg[DURATION] + self.ANIMATION_STOP_MARGIN
193| dt = (now - self._last_process_time) / 1000.0
```
Déclenchement : correction de l’heure système pendant une animation ou une rampe.
Conséquence : un recul prolonge l’échéance du mode aléatoire et la durée des animations ; une avance donne un grand dt et peut faire franchir toute la rampe en une seule écriture. La protection monotone des roues ne corrige pas ces autres actionneurs.
Plus petite correction : employer une horloge monotone cohérente pour les durées, échéanciers et rampes ; conserver l’heure murale seulement pour les dates publiées ou journalisées.
Certitude : certain. Je ne déduis pas de ce défaut un maintien des roues : le comportement du pont d’animation manque.
## 10. La position servo zéro disparaît à la publication des animations

Chemin : packages/didier_core/didier_core/sequences/animation_manager.py:414–415

```
414| if event_action:
415| events[key] = event_action
```
Déclenchement : une piste de cou, bras ou yeux contient une keyframe numérique 0, après une position non nulle.
Conséquence : Track.poll() consomme la keyframe, mais elle n’est jamais publiée. L’actionneur conserve sa cible précédente au lieu d’atteindre la position demandée.
Plus petite correction : tester event_action is not None, puisque None représente ici l’absence d’événement.
Certitude : certain. Contrairement au commentaire voisin, une liste [0, 0] est vraie en Python : ce défaut ne supprime pas cette paire roues ; il supprime notamment le zéro numérique des servos.
## 11. Un paramètre NaN fait dépasser le plafond absolu du suivi aux roues

Chemin : packages/didier_core/didier_core/move/follow_control.py

```
110| self.max_ang = min(abs(config.max_ang), ABS_MAX_ANG)
189| return current + (step if delta > 0 else -step)
```
Déclenchement : max_ang=NaN, suivi activé, détections valides centrées continuellement reçues. Le nœud convertit ce paramètre en float, sans vérifier qu’il est fini.
Conséquence : self.max_ang reste NaN. La cible angulaire devient NaN, puis le limiteur soustrait ang_slew à chaque tick. La vitesse publiée dérive au-delà du plafond annoncé de 1 rad/s.
Plus petite correction : refuser les paramètres non finis et les plages incohérentes au constructeur ; contrôler également que les sorties finales sont finies et bornées avant publication.
Certitude : certain. Reproduit : −1,5 rad/s après dix ticks, avec une cible centrée. Portée actuelle : simulation, puisque le nœud refuse les domaines autres que 43.
## 12. Une coupure de relais échouée est oubliée, sans nouvelle tentative

Chemin : packages/sono_core/sono_core/pilotes/materiel.py:114–117

```
114| self.pcf.write_pin(canal, actif if haut else not actif)
115| self.en_erreur = False
116| except Exception: # noqa: BLE001 — bus I2C en défaut : organe en erreur, nœud vivant
117| self.en_erreur = True
```

Chemin : packages/sono_core/sono_core/logique.py:89–90

```
89| self.pilote.relais.ecrire(self.relais_conf[nom]["canal"], False)
90| del self._fin_ms[nom]
```
Déclenchement : le relais a été activé ; l’écriture de repos à l’échéance rencontre une erreur I²C, puis le bus redevient disponible.
Conséquence : le pilote masque l’échec à l’appelant, qui supprime l’échéance. Le relais peut rester actif indéfiniment, sans nouvelle tentative automatique. L’état logique le présente inactif ; une écriture réussie sur un autre canal peut en plus effacer en_erreur.
Plus petite correction : faire remonter un résultat explicite d’écriture ; conserver la coupure en attente jusqu’à sa réussite et publier « état inconnu/erreur ». Ne pas effacer une erreur d’un canal parce qu’un autre fonctionne.
Certitude : certain. Reproduit avec le comportement d’échec du pilote. La gravité physique précise dépend de ce que les relais commandent, non fourni.
## 13. Les impulsions « bornées » des relais accumulent une durée sans plafond

Chemin : packages/sono_core/sono_core/logique.py:123–128

```
123| tenue = self.relais_conf[valeur]["tenue_ms"]
124| if valeur in self._fin_ms:
125| self._fin_ms[valeur] += tenue
126| else:
127| self.pilote.relais.ecrire(self.relais_conf[valeur]["canal"], True)
128| self._fin_ms[valeur] = t_ms + tenue
```
Déclenchement : rafale de répétitions du même ordre pendant une impulsion.
Conséquence : la borne de 10 s des réglages ne borne pas la durée d’activation. Cent ordres de 10 s reçus en 99 ms maintiennent le relais pendant 1 000 s, même si toute communication cesse ensuite.
Plus petite correction : si la répétition doit renouveler une impulsion, poser l’échéance à t_ms + tenue plutôt que l’incrémenter. Pour garantir une activation continue maximale même sous flux permanent, conserver aussi une échéance dure depuis le premier front d’activation et imposer un retour au repos.
Certitude : certain, reproduit.
Fichiers jugés sains dans leur périmètre propre

Sans défaut identifié lors de cette relecture — ce n’est pas une certification de leurs dépendances ni du matériel :

packages/didier_core/didier_core/actions/action.py
packages/didier_core/didier_core/nodes/message_action.py
packages/didier_core/didier_core/robot_static.py
packages/didier_core/didier_core/visual/face_preview.py
packages/dadou_utils_ros/dadou_utils_ros/constantes.py
packages/sono_core/sono_core/pilotes/sim.py
Les fichiers __init__.py vides fournis.
Ce que je n’ai pas pu juger
Chaîne complète d’arrêt et d’autorisation : arrêt d’urgence matériel, contacteur/OE, homme-mort de télécommande, délai de garde, réarmement et arrêt sur perte de liaison. Il manque le câblage, corps_sur, twist_mux, twist_deadman, wheels_bridge et leurs configurations.
NaN et bornes dans la conversion finale des roues : didier_drive.diff_drive.DiffDrive manque. Je n’affirme donc pas qu’un NaN entrant dans apply_twist() atteint le PWM.
Démarrage matériel et partage du PCA9685 : les roues fixent une fréquence de 60 Hz ; les servos construisent chacun un ServoKit sans adresse ni fréquence explicites. Il faut les versions des pilotes, les adresses des cartes et le câblage pour déterminer les réinitialisations et interférences réelles.
QoS de bout en bout et fraîcheur des perceptions : les producteurs vision/odom, leurs horodatages et les paramètres de transport manquent. Plusieurs consommateurs utilisent l’heure de réception ; je ne peux pas établir l’âge maximal réel des données.
Validations externes : codec StringTime, validation des fichiers et chemins, empreintes du registre, contrats d’objets et comportement de theatre_gabarit. Les commentaires seuls ne permettent pas de les valider.
Sécurité informatique déployée : droits de publication DDS, SROS2, exposition réseau, permissions des fichiers et services. Aucun de ces éléments n’est fourni ; je ne peux ni conclure à une isolation effective, ni affirmer qu’un tiers peut publier sur cmd_vel.
Effets physiques et temporels réels : distance d’arrêt, inertie, polarités, délais I²C, ordonnanceur sous charge et comportement des sorties pendant une panne d’alimentation. Aucun essai matériel n’a été réalisé.

---

# Lot 03-telecommande-contrats

Repères reçus, dans l’ordre : b4a974 — 23276c — 697769 — 6393e9. Les quatre sont présents.

Repères, dans l’ordre : b4a974 — 23276c — 697769 — 6393e9. Les quatre sont présents.

Relecture statique complétée par des reproductions ciblées en Python, sans ROS ni matériel. Les émissions fautives décrites ci-dessous sont distinguées de leurs effets physiques : le multiplexeur, le deadman et les actionneurs ne figurent pas dans ce fichier.

Critiques
## 1. Une commande manuelle reste active sans présence de l’opérateur

Chemin : packages/telecommande_core/telecommande_core/logique.py:363–364

```
363| if self._arme:
364| self.publier(contrat.CMD_VEL_REMOTE, self._twist())
```

Le maintien hors centre empêche précisément le désarmement temporisé :

```
749| if not self._au_centre():
750| self._centre_ms = None
```
Déclenchement : armer les faders au centre, avancer un fader, puis abandonner la télécommande en la laissant alimentée. Le fader conserve mécaniquement sa position ; les trames, les battements et les rendus continuent normalement.
Conséquence : publication de vitesses non nulles sans limite de durée. Un watchdog de communication ne détecte pas cette perte de contrôle humain puisque les commandes continuent d’arriver. C’est un choix explicite du code, mais il reste dangereux près du public.
Plus petite correction : conditionner toute publication non nulle à un dispositif de maintien physique, avec désarmement verrouillé lors de son relâchement ou de sa perte. Un délai d’inactivité des communications ne remplace pas cette condition.
Certitude : certain pour la poursuite des commandes. L’existence éventuelle d’un dispositif matériel indépendant n’est pas vérifiable ici.
## 2. Deux contacts sur une même image peuvent envoyer un déplacement que personne n’a sélectionné

Chemin : packages/telecommande_core/telecommande_core/logique.py:598–603

```
598| if self.sous == "cibles":
599| cibles = self._cibles_visees(t_ms)
600| self.sous = None
601| if not isinstance(arg, int) or not 0 <= arg < len(cibles):
602| return self._refuser("cible_inconnue", arg, t_ms)
603| return self._ordre("va_la", t_ms, cibles[arg]["id"], cibles[arg]["nom"])
```
Déclenchement : l’écran affiche les tuiles « Ordres ». Avant le prochain rendu, toucher « Va là », puis « Joue avec lui ». Le premier contact met self.sous à "cibles". Le second est encore traduit depuis l’image Ordres, en choisir(1), mais exécuté comme le choix d’une cible.
Conséquence : émission de {"cmd": "va_la", "cible": ...} vers la deuxième cible, sans que la liste des cibles ait jamais été montrée.
Reproduction : deux contacts (30, 70) puis (180, 70) sur la même vue Ordres ont produit ('jeu/console', {'cmd': 'va_la', 'cible': '1'}).
Plus petite correction : après une transition d’écran, ignorer les contacts non-STOP jusqu’au rendu suivant. Cela empêche d’interpréter une ancienne zone choisir dans un nouveau contexte.
Certitude : certain. L’exécution du déplacement par le sélecteur dépend de son code, absent.
## 3. Un STOP peut être suivi immédiatement d’un nouveau lancement d’animation issu du même lot de contacts

Chemin : packages/telecommande_core/telecommande_core/logique.py:353–354

```
353| for x, y in self.pilotes.toucher.lire():
354| self._toucher(x, y, t_ms)
```

Le lancement suivant n’a aucune garde STOP ou anti-rebond :

```
517| for topic, cle in ((contrat.AUDIO, "audio"), (contrat.ANIMATION, "animation")):
518| if cle in replique:
519| self.publier(topic, replique[cle], duree)
```
Déclenchement : dans l’écran Jeu, deux contacts sont en attente : STOP, puis Envoyer. Ils sont tous deux exécutés ; le silence du gant ne protège pas la file tactile.
Conséquence : le nœud publie successivement arrêt d’animation, STOP console, arrêt audio, puis nouvelle animation. Si cette animation comporte une piste roues et que son consommateur ne maintient pas un verrou global, le STOP est annulé pour cette source.
Reproduction : contacts (400, 290) puis (400, 70) ; la dernière publication obtenue est ('animation', 'animation-test', 0), après les trois arrêts.
Plus petite correction : donner au STOP la priorité sur tout le lot d’entrées et supprimer les autres actions de ce lot ; appliquer aussi la garde de rebond aux actions qui relancent une animation.
Certitude : certain pour l’ordre des publications ; à vérifier pour la reprise physique, faute du consommateur animation et de son arbitrage.
## 4. Une même trame de faders répétée renouvelle indéfiniment l’autorisation de mouvement

Chemin : packages/telecommande_core/telecommande_core/pilotes/serie.py:158–162

```
158| trame = decode_frame(ligne)
159| if trame is not None:
160| bruts.append((trame.x, trame.y))
161| if bruts:
162| self.valide_t = self.horloge()
```

Puis, dans packages/telecommande_core/telecommande_core/logique.py:352 :

```
352| self._lecture, self._lecture_ms = lectures[-1], t_ms
```
Déclenchement : après l’armement, le firmware ou une couche de transport répète sa dernière trame non nulle, avec le même numéro seq, au lieu d’acquérir de nouvelles positions.
Conséquence : seq est décodé mais abandonné. Chaque répétition remet la fraîcheur du manche à zéro ; ni « manche muet » ni le deadman aval alimenté par les Twist ne détectent l’échantillon figé.
Reproduction : la même trame seq=7, axes bruts 800,800, est acceptée deux fois et rend deux fois (0.777, 0.777).
Plus petite correction : conserver le dernier numéro de séquence accepté et ne pas rafraîchir la lecture sur un doublon. Traiter explicitement le bouclage et le redémarrage du compteur, ce dernier imposant un retour désarmé.
Certitude : certain pour l’acceptation des répétitions. Le firmware producteur n’est pas fourni ; je ne prétends pas qu’il présente actuellement cette panne.
## 5. Les commandes de roues peuvent survivre au délai de sécurité dans les files ROS

Chemin : packages/telecommande_core/telecommande_core/ros.py:22

```
22| publieurs[contrat.CMD_VEL_REMOTE] = ros.create_publisher(Twist, contrat.CMD_VEL_REMOTE, qos.volatile(10))
```

Profil utilisé : packages/theatre_contrats/theatre_contrats/qos.py:17

```
17| return QoSProfile(depth=depth)
```
Déclenchement : un abonné déjà apparié prend du retard, ou la liaison télécommande→robot subit une interruption alors que le retour roues/battement continue. Des commandes non nulles restent en attente puis sont livrées après leur utilité.
Conséquence : VOLATILE interdit le rejeu historique à un nouvel abonné, pas le traitement tardif par un abonné existant. La profondeur 10, la fiabilité et l’absence d’expiration permettent un historique de commandes ; le Twist ne porte aucune date d’acquisition. Un récepteur qui date leur traitement peut les prendre pour des commandes neuves.
Plus petite correction : passer les commandes de vitesse en historique profondeur 1 des deux côtés et leur imposer une expiration effective. La profondeur 1 seule ne suffit pas : ajouter une durée de vie DDS et/ou un horodatage vérifié au récepteur selon le budget de sécurité retenu.
Certitude : probable pour le redémarrage des roues. L’absence de garantie de fraîcheur côté émetteur est certaine ; les abonnements de twist_mux et le traitement temporel du deadman manquent.
Majeurs
## 6. Un STOP tenu à la connexion du gant est entièrement ignoré

Chemin : packages/telecommande_core/telecommande_core/pilotes/serie.py:213–215

```
213| if self._masque is not None:
214| fronts += [n for n in range(TOUCHES_GANT) if masque & ~self._masque & (1 << n)]
215| self._masque = masque
```
Déclenchement : le gant se reconnecte pendant une conduite ; l’opérateur appuie sur STOP avant la première trame valide et le maintient.
Conséquence : cette première trame initialise seulement le masque. Les suivantes ne produisent aucun front ; aucun STOP n’est envoyé tant que le bouton n’est pas relâché puis réappuyé. La santé du gant n’interdit pas la conduite.
Reproduction : première trame avec la touche STOP enfoncée : lire() rend [], tandis que tenues() contient bien cette touche.
Plus petite correction : conserver l’inhibition initiale pour les autres actions, mais émettre STOP si sa touche est déjà enfoncée dans la première trame valide.
Certitude : certain.
## 7. Un état du corps illisible devient un état frais autorisant les commandes et affichant « Arrêté »

Chemin : packages/telecommande_core/telecommande_core/logique.py:259–260

```
259| etat = corps_etat.decoder(brut)
260| self._corps = (etat, t_ms)
```

Le pied finit alors par :

```
892| return {"classe": "attente", "etat": "Arrêté", "texte": "GO le relance", "bouton": "go"}
```
Déclenchement : après réception d’une séance en_cours, recevoir un corps/etat invalide. Son décodeur rend INCONNU, mais corps() lui attribue une date fraîche.
Conséquence : _jeu() vaut "ok" ; _verrou_actif() devient faux ; les ordres ne sont plus refusés localement pour STOP actif. L’écran transforme l’état inconnu en « Arrêté · GO le relance ».
Reproduction : après corps("illisible", 100), résultat obtenu : jeu ok, pied Arrêté avec GO, _refus_ordre(100) == None.
Plus petite correction : distinguer explicitement état reçu et état valide/connu. Un état inconnu doit afficher l’absence de retour exploitable, conserver un bouton STOP et refuser GO ainsi que les ordres nécessitant cet état.
Certitude : certain. Le maintien d’un verrou indépendant par le sélecteur reste à vérifier.
## 8. L’accusé de STOP accepte une intention antérieure au STOP

Chemin : packages/telecommande_core/telecommande_core/logique.py:292–293

```
292| if self._stop == "attente" and verrou is True:
293| self._stop = "accuse"
```
Déclenchement : une intention verrou=true correspondant à un ancien arrêt reste en vol. Entre-temps, un GO a levé cet arrêt. L’opérateur émet un nouveau STOP ; l’ancienne intention est traitée juste après.
Conséquence : le nouveau STOP est affiché comme accusé, même s’il n’a pas été appliqué. Aucun identifiant ni ordre causal ne rattache le retour au STOP courant. Cette limite est documentée, mais elle rend l’indication de sécurité trompeuse.
Plus petite correction : ne plus présenter ce retour non corrélé comme un accusé. Pour conserver cette fonction, faire porter au STOP un identifiant repris par le consommateur après application ; un simple instant de traitement local ne suffit pas.
Certitude : certain pour le faux appariement. Le code du consommateur chargé d’appliquer et d’acquitter STOP n’est pas fourni.
## 9. Une calibration tactile croisée est acceptée et peut rendre le STOP inaccessible

Chemin : packages/telecommande_core/telecommande_core/reglages.py:102

```
102| if min(abs(hd[0] - hg[0]), abs(bd[0] - bg[0]), abs(bg[1] - hg[1]), abs(bd[1] - hd[1])) < ECART_COINS_MIN:
```

Conversion : packages/telecommande_core/telecommande_core/pilotes/toucher_evdev.py:93–94

```
93| if det == 0: # impossible avec des coins validés (reglages : 1 000 bruts d'écart)
94| break
```

Déclenchement : charger les coins suivants, tous acceptés par _coins() :

haut_gauche = [0, 0]
haut_droite = [3000, 0]
bas_droite = [0, 3000]
bas_gauche = [3000, 3000]

Les deux coins du bas sont inversés.

Conséquence : le déterminant est nul à l’initialisation de Newton. La fonction sort de la boucle et renvoie néanmoins un pixel valide : (240, 160) pour tous les contacts, y compris ceux destinés au STOP. Le périphérique reste déclaré ok.

Plus petite correction : refuser au chargement les quadrilatères croisés ou dégénérés ; à la conversion, renvoyer un échec si le déterminant est nul ou si l’inversion n’a pas convergé, jamais une position centrale inventée.

Certitude : certain, reproduit avec les fonctions fournies.

## 10. Un message JSON profondément imbriqué fait sortir le nœud portant le STOP

Chemin : packages/theatre_contrats/theatre_contrats/corps_etat.py:625–627

```
625| v = json.loads(raw)
626| except (ValueError, TypeError):
627| return INCONNU
```

Appel direct depuis ROS : packages/telecommande_core/telecommande_core/ros.py:59

```
59| lambda msg, r=rappel: r(msg.msg, horloge_ms()), qos.latched())
```
Déclenchement : un producteur défectueux, ou un participant disposant d’un accès en publication au domaine DDS, envoie sur corps/etat un JSON comportant une imbrication excessive.
Conséquence : RecursionError traverse le décodeur et le rappel ROS. NoeudAppareil.tourner() tente le repos puis sort en code 1 : perte de la télécommande et de son STOP. Le même défaut de capture existe dans plusieurs autres entrées, notamment seance, intention, catalogue et le décodage des objets.
Reproduction : un tableau JSON imbriqué 10 000 fois fait lever RecursionError à corps_etat.decoder().
Plus petite correction : borner la taille avant décodage et capturer RecursionError aux frontières d’entrée, avec rejet explicite. Pour corps/etat, traiter ce rejet comme inconnu, conformément au constat 7.
Certitude : certain. L’accessibilité du domaine DDS depuis un réseau non fiable n’est pas déterminable avec les fichiers reçus.
Fichiers jugés sains dans leur périmètre local

Aucun défaut concret retenu dans :

packages/telecommande_core/config/telecommande.yaml ;
packages/telecommande_core/launch/telecommande.launch.py ;
packages/telecommande_core/telecommande_core/pilotes/base.py ;
packages/telecommande_core/telecommande_core/pilotes/materiel.py ;
sous packages/theatre_contrats/theatre_contrats/ : console.py, keys.py, organs.py, seance.py, emprise.py, dementi.py ;
packages/theatre_gabarit/theatre_gabarit/lancement.py.

Cela signifie aucun défaut identifié dans le code reçu, pas une validation de leur intégration ni une certification de sûreté. Les autres fichiers non cités dans les constats ne sont pas implicitement déclarés sains.

Ce que je n’ai pas pu juger
Arrêt réel des roues : twist_mux.yaml, implémentation de twist_deadman, pont roues, contrôleur moteur et firmware moteur absents. Impossible de confirmer les 400 ms annoncées, l’arrêt après mort du processus, ou l’absence de reprise par une source de priorité inférieure.
Arrêt d’urgence indépendant : aucun schéma électrique, contacteur, circuit d’inhibition ou comportement du variateur fourni. Le STOP logiciel examiné ne permet pas de conclure sur un arrêt d’urgence matériel.
Application des STOP/GO et animations : sélecteur de jeu, régisseur et gestionnaire d’animations absents ; leurs verrous peuvent limiter certaines conséquences, mais je ne les suppose pas.
Déploiement réel : configuration de machines/telecommande, Dockerfile, dépendances installées, montages, unité d’extinction et permissions absents. Le squelette fourni ne prouve pas la configuration de la machine.
Sécurité réseau : politiques DDS/SROS 2, pare-feu et isolation réseau absents ; aucune conclusion possible sur les auteurs effectivement autorisés à publier.
Comportement temporel sur matériel : aucune mesure des blocages framebuffer, des files USB, de l’ordonnancement ROS, du freinage ou de la distance d’arrêt. Les reproductions effectuées portent sur la logique Python, pas sur ces garanties physiques.

---

# Lot 04-jeu

Repères, dans l’ordre : c44fce — d73c3e — 1a9653 — 088eeb. Les quatre sont présents.

Repères : c44fce — d73c3e — 1a9653 — 088eeb. Les quatre sont présents.

J’ai relu le fichier joint et reproduit cinq comportements sur les méthodes extraites, avec dépendances simulées : perte de supervision, résultat ancien accepté, annulation sans arrêt, reprise après Route OFF, homonyme non détecté. Ce ne sont pas des essais ROS ni des essais des roues. Le régisseur, les contrôleurs et le corps sûr manquent : je distingue donc les défauts certains du sélecteur de leurs conséquences physiques dépendant de l’aval.

## 1. La perte du superviseur ne coupe pas un déplacement engagé

Gravité : critique — Certitude : certain dans le sélecteur ; arrêt indépendant en aval à vérifier.

packages/didier_jeu/didier_jeu/selecteur.py:1764

        if self.en_cours is not None and self.en_cours.origine == DAVID:

Même fichier, lignes 1767–1768 :

            self.leader = None
            return

La branche SUPERVISEUR_ABSENT appelle bien choisir(..., False) dans arbre.py:73, mais cette permission ne filtre que les nouveaux candidats. Elle n’annule pas l’action engagée. _suivre_engagement, appelé auparavant au tick, ne contrôle pas non plus la présence pour un déplacement ordinaire.

Scénario : mode exigeant, console présente, ordre va_la ou geste vocal accepté. La console se déconnecte pendant le déplacement. Après superviseur.silence_max_s = 1.0, le sélecteur conserve l’engagement et n’émet aucun arrêt.
Conséquence : ce contrôle de présence n’est pas un homme-mort. Le déplacement reste autorisé par le sélecteur jusqu’à son issue ou son échéance. La reproduction conserve l’engagement avec zéro sortie dans la branche « superviseur absent ».
Plus petite correction : au début du tick, avant le suivi des engagements et toute nouvelle émission, détecter la perte de supervision ; envoyer une seule demande d’arrêt pour le mouvement actif, supprimer ses étapes restantes et empêcher sa reprise automatique. Le retour d’un battement ne doit pas, seul, relancer le déplacement.
Limite : je ne peux pas déterminer si un homme-mort indépendant du sélecteur arrête effectivement les roues.
## 2. Après le pivot vers une personne, l’avance part sans revérifier sa présence ni sa distance

Gravité : critique — Certitude : certain pour l’émission ; protection de proximité aval à vérifier.

packages/didier_jeu/didier_jeu/selecteur.py:823–824

        if resultat == "arrived" and e.etapes:
            self._etape_suivante(e, now)

Même fichier, ligne 1515 :

        self.sorties.append(("chat_move", etape))

L’approche est préparée comme une liste « tourner, puis avancer » aux lignes 1930–1935. Les contrôles de piste et de distance sont faits avant son lancement, pas lors du passage à l’avance.

Scénario : une personne est suffisamment loin lors du va_la p1. Le robot pivote. Pendant le pivot, la personne s’approche au-delà de approche.hauteur_max, ou la vision se tait depuis plus de pistes.perte_s. Le résultat arrived du pivot déclenche néanmoins l’avance configurée de 1 m.
Conséquence : une commande de translation part alors que la condition qui l’autorisait n’est plus vraie. Le régisseur reçoit un simple avancer, pas une demande lui permettant nécessairement de retrouver la piste p1.
Plus petite correction : avant d’émettre l’étape avancer d’une action approcher, relire la piste courante avec now, vérifier son identité, sa fraîcheur, _assez_loin, le verrou et la supervision. Si une garde échoue, abandonner les étapes restantes sans reprise automatique.
Limite : les distances d’arrêt et la protection effective contre la personne dépendent du corps sûr, absent.
## 3. La détection des homonymes intervient après le retrait des séquences à roues

Gravité : critique — Certitude : certain pour le défaut de détection ; sélection dangereuse par l’exécuteur à vérifier.

packages/didier_jeu/didier_jeu/jeu_node.py:127

                pools, sans_emploi, doublons = par_emploi(candidates(p("sequences_dir")),

packages/didier_jeu/didier_jeu/repertoire.py:89

            and not s.roues]

par_emploi vérifie les doublons par s.nom, mais ne reçoit que les candidats déjà filtrés.

Scénario : normal/salut.json contient un type bonjour, sans roues ; bugs/salut.json contient une piste roues. Le second est retiré par candidates, donc la collision de noms disparaît avant la vérification.
Conséquence : le sélecteur accepte et publie salut comme animation sans roues. Si animations_node résout ce nom vers l’autre fichier, il lance une séquence à roues en dehors des gardes prévues pour les bugs joués. Cette résolution par nom est indiquée dans le fichier, mais son implémentation n’est pas fournie.
Reproduction : les deux fichiers homonymes sont présents ; par_emploi(candidates(...)) accepte néanmoins salut.
Plus petite correction : établir les collisions sur toutes les séquences avant leur filtrage. Refuser tout candidat dont le nom possède un homonyme, même si cet homonyme est exclu, sans type ou doté de roues.
Fichier nécessaire pour conclure sur l’exécution : robot/actions/abstract_json_actions.py, ainsi que le chargement d’animations_node.
## 4. Un résultat d’ancien mouvement peut faire avancer le mouvement courant avant son accusé

Gravité : critique — Certitude : certain.

packages/didier_jeu/didier_jeu/selecteur.py:817

        if e.nom_ordre is not None and nom != e.nom_ordre:

Même fichier, ligne 1513 :

        e.accuse, e.t_etape, e.etape, e.nom_ordre = False, now, etape, None

Quand une étape vient de partir, e.nom_ordre vaut None. Le filtre de résultat n’écarte donc aucun nom jusqu’à la réception de la réponse du régisseur.

Scénario : une nouvelle approche attend l’acceptation de son pivot. Un route_goto_result retardé, portant le nom d’une ancienne manœuvre et result = "arrived", arrive avant rehearsal/chat_move_reply de la nouvelle. Ces messages proviennent de topics distincts.
Conséquence : le résultat ancien est attribué à l’étape courante. Avec une approche « tourner puis avancer », il consomme le pivot et déclenche immédiatement l’avance. Sans étape restante, il peut déclarer le nouveau geste terminé et armer une reprise.
Reproduction : avec nom_ordre = None, un résultat nommé ancien-ordre produit une sortie chat_move contenant avancer.
Plus petite correction : ne jamais appliquer une issue tant que son identifiant n’est pas apparié à l’étape courante. Mettre temporairement en attente les résultats précoces, puis les comparer au name accepté ; à défaut, les ignorer. Un résultat ne doit pas modifier l’engagement sur la seule absence d’identifiant connu.
## 5. « Ignore » et l’expiration d’un geste effacent le suivi sans arrêter le mouvement

Gravité : majeur — Certitude : certain pour l’absence d’ordre d’arrêt ; poursuite physique dépendante de l’aval.

packages/didier_jeu/didier_jeu/selecteur.py:1095

            self._annuler(now, f"David dit d'ignorer {cible or 'ça'}")

Même fichier, lignes 1673–1674 :

        self._issue_geste(corps_etat.GESTE_ABANDONNE, "annule", None, now)
        self.en_cours = None

Le même problème existe à l’échéance : _suivre_engagement appelle _finir ligne 1388 ; _finir note timeout puis efface l’engagement aux lignes 1655–1656, sans arrêt du déplacement.

Scénario : un aller_voir roule ; David dit ignore sur cette cible. Autre déclencheur : le geste atteint son plafond alors que route_state reste goto.
Conséquence : le sélecteur annonce l’annulation ou la fin et abandonne le suivi, mais ne retire pas la commande déjà confiée au régisseur. Un contrôleur aval encore vivant peut continuer jusqu’à sa propre fin ou son propre timeout.
Reproduction : ignore pendant un déplacement met en_cours à None et ne produit que journal/intention, aucun chat_move.
Plus petite correction : dans les chemins « ignore d’un déplacement actif » et « expiration sans issue », demander l’arrêt avant de terminer le suivi ; conserver un état d’annulation en attente de confirmation. Ne pas ajouter aveuglément un stop à tous les appels d’_annuler : certains servent au remplacement immédiat par un nouvel ordre.
Limite : le timeout propre de goto.py peut limiter la poursuite ; il ne transforme pas cette annulation locale en annulation effective.
## 6. Route OFF ne désarme pas la reprise lorsque la cause du pilote n’arrive pas

Gravité : majeur — Certitude : certain pour le go émis ; acceptation par le régisseur à vérifier.

packages/didier_jeu/didier_jeu/selecteur.py:755–757

    def sur_route_off(self, now: float) -> None:
        """L'ordre `route` « off » lui-même (T195) : pilote de route mort, sa cause ne viendra pas."""
        self.bugs.ordre(now)

Le traitement complet — désarmement de la reprise, suppression de l’ordre en attente et verrou de route — existe dans sur_route_cause, mais pas dans ce callback direct.

Scénario : un stop de Didier a armé une reprise. route_driver meurt ou son retour de cause est retardé. David envoie Route OFF ; le sélecteur reçoit directement cet ordre, mais ne reçoit pas route_state_cause = "cmd". Le délai de silence expire.
Conséquence : _reprise_due publie un go d’origine didier après le OFF explicite de David. La reproduction donne précisément cette sortie. Le commentaire identifie pourtant le cas « pilote mort ».
Plus petite correction : faire appliquer au callback direct OFF les effets locaux de sécurité déjà présents dans sur_route_cause("cmd") : désarmer la reprise, retirer l’ordre en attente et poser le verrou adéquat. Rendre le traitement idempotent lorsque la cause arrive ensuite.
Limite : le régisseur peut refuser ce go parce qu’il a lui-même mémorisé OFF ; son code manque. Le sélecteur émet néanmoins une relance qu’il aurait dû supprimer.
## 7. La fraîcheur des mesures est celle de leur traitement, pas celle de leur acquisition

Gravité : majeur — Certitude : certain pour les messages horodatés traités ici.

packages/didier_jeu/didier_jeu/jeu_node.py:287

                bugs.mesurer(math.hypot(v.linear.x, v.linear.y), v.angular.z, time.monotonic(), v.linear.x)

Même fichier, ligne 261 :

                    self.sel.sur_person_box(p.x, p.y, p.z, time.monotonic())

Les deux types reçus, Odometry et PointStamped, possèdent un header.stamp, qui n’est pas utilisé.

Scénario : une mesure d’odométrie indiquant zéro reste retardée dans le transport ou la file d’exécution. Elle est traitée alors que le robot avance désormais sous une autre commande, sans changement de route_state. Autre cas : une ancienne boîte de personne éloignée arrive après son rapprochement.
Conséquence : la mesure ancienne reçoit une nouvelle durée de validité complète. Pour l’odométrie, _sans_mesure dans bug.py:327 la considère récente et elle peut satisfaire l’immobilité exigée avant un bug joué. Pour la vision, la piste et sa garde de distance sont renouvelées avec une observation périmée.
Plus petite correction : vérifier l’âge d’acquisition dans le domaine d’horloge du message, puis refuser les données trop anciennes, futures au-delà d’une tolérance ou revenues en arrière. Conserver séparément l’heure monotone de réception pour détecter le silence. Ne pas soustraire directement un timestamp ROS à time.monotonic().
Limite : les producteurs doivent fournir des timestamps exploitables ; sinon cette fraîcheur n’est pas vérifiable et doit être considérée inconnue, pas neuve.
## 8. Un bug lancé manuellement après un verrouillage durable du corps sûr échappe à la coupure

Gravité : majeur — Certitude : certain pour la surveillance ; mouvement effectif sous verrou à vérifier.

packages/didier_jeu/didier_jeu/selecteur.py:1492–1494

        raison = "David l'a arrêté : son go d'abord" if self.bugs.arrete_par_david else (
            "le curseur de vitesse est à 0" if self.bugs.curseur_a_zero else
            "un stop ou un ordre est arrivé" if self.bugs.interrompu() else None)

packages/didier_jeu/didier_jeu/bug.py:253–254

        return self._en_scene is not None and self._t_coupe is not None \
            and self._t_coupe >= self._en_scene[1] - STOP_AVANT_S

sur_corps_sur enregistre le verrouillage comme un événement de coupure. Mais _suivre_bug_a_la_main ne teste pas l’état persistant du corps sûr, contrairement à la surveillance des bugs autonomes.

Scénario : corps sûr verrouillé à l’instant 0, route à l’arrêt, sans stop de David ni curseur à zéro. Un bug manuel est annoncé par animation_state à l’instant 2. L’événement de verrouillage est désormais hors de la fenêtre STOP_AVANT_S = 1.0. Avec une vitesse mesurée nulle, aucun des autres tests ne coupe le bug.
Conséquence : le sélecteur laisse active une animation à roues pendant un verrouillage connu. Il dépend entièrement de l’inhibition aval ; la levée du verrou repose ensuite sur une nouvelle réaction asynchrone pour couper l’animation.
Plus petite correction : dans _suivre_bug_a_la_main, tester en premier le corps sûr courant et couper le bug s’il est verrouillé — ou inconnu si l’autorisation exige sa connaissance. La fenêtre temporelle reste utile pour les événements croisés, mais ne remplace pas un verrou persistant.
Limite : je ne conclus pas que l’arrêt d’urgence matériel est contourné. Son câblage et l’arbitrage des commandes d’animation ne sont pas fournis.
Fichiers jugés sains dans le périmètre visible

Aucun défaut concret retenu dans :

packages/didier_jeu/setup.py ;
packages/didier_jeu/config/deplacements.yaml, pour les valeurs fournies ;
packages/didier_jeu/didier_jeu/__init__.py ;
packages/didier_jeu/didier_jeu/arbre.py, pour la construction et l’ordre des branches — le défaut nº 1 est dans leur traitement par le sélecteur ;
packages/didier_jeu/didier_jeu/offres.py, pour les offres internes construites avec les réglages fournis ;
packages/didier_jeu/didier_jeu/phrases.py ;
packages/didier_jeu/didier_jeu/pulsions.py, avec les paramètres fournis et un temps écoulé non négatif ;
packages/didier_jeu/didier_jeu/scores.py, pour son calcul local sur ces entrées.

Cette liste ne vaut pas validation des dépendances ni de tous les domaines d’entrée possibles. Les autres fichiers non cités dans les constats ne sont pas, par exclusion, certifiés sains.

Ce que je n’ai pas pu juger
Arrêt physique réel : arrêt d’urgence, watchdog moteur, homme-mort indépendant, freinage, commande résiduelle après mort de processus, mux et priorités. didier_corps_sur, les pilotes et leur configuration manquent.
Arbitrage aval : rejet des commandes périmées, annulation de goto, maintien de Route OFF et traitement des origines dans didier_rehearsal ; contrats Dates, dater côté réception et check_domain non fournis.
Animations : résolution réelle des homonymes, chargement/rechargement des séquences et arrêt des pistes roues par animation = false.
ROS : compatibilité QoS avec les producteurs absents, garanties de livraison, comportement au redémarrage DDS, paramètres use_sim_time et launch inclus. Le launch fourni ne suffit pas à établir ces propriétés.
Sécurité informatique : authentification et autorisations DDS/SROS2, accès réseau aux topics de commande, droits sur les séquences et configurations. Rien dans ce lot ne permet de conclure à leur présence ou à leur absence.
Validation expérimentale : tests du dépôt non joints ; aucune exécution sous ROS 2 Jazzy ni sur robot. Les mentions « SIM-ONLY » et l’appel à check_domain ne démontrent pas à eux seuls une isolation du matériel réel.

---

# Lot 05-web

Les quatre codes, dans l’ordre : af0eee, d0dfa4, d4d70d, f82006. Ils sont tous présents.

Je vérifie les chemins d’arrêt et d’expiration, puis les validations et les écritures. Je distinguerai les publications dangereuses démontrables ici de leurs effets sur les moteurs, dont les pilotes ne sont pas fournis.

Repères, dans l’ordre : af0eee, d0dfa4, d4d70d, f82006. Les quatre sont présents.

Relecture statique de l’ensemble reçu, avec vérification de plusieurs cas limites Python en isolation. Aucun essai ROS, moteur ou navigateur. Les conséquences sur les roues physiques restent conditionnées par les composants aval absents ; les publications et défaillances du pont décrites ci-dessous sont, elles, directement vérifiables.

Constats critiques
## 1. Le STOP de la régie laisse la manette réémettre du mouvement dès le cycle suivant

Localisation et extraits exacts

packages/didier_web/static/app.js:71-72

  envoyer({ type: "stop_all" });
  arreterPilotage(true);

packages/didier_web/static/app.js:141

  return lireManette();

packages/didier_web/static/app.js:175

  envoyer({ type: "drive", x: x, z: z });
Déclenchement : conserver le stick hors de sa zone morte et cliquer sur STOP. arreterPilotage() envoie un zéro, mais ne désarme pas la manette et ne suspend pas bouclePilotage(). Au prochain cycle de 66 ms, une nouvelle commande non nulle repart.
Conséquence : le pont republie un mouvement après le STOP, sans nouvelle action de conduite. Le STOP serveur ne verrouille pas davantage les futurs drive.
Plus petite correction : désarmer le pilotage au STOP et exiger une reprise explicite après retour au neutre. Appliquer également cette inhibition côté serveur, sinon un client continuant ses émissions annule toujours l’arrêt.
Certitude : certain pour la réémission et la publication. La reprise effective des moteurs dépend du multiplexeur et des protections aval, non fournis.
## 2. La restriction « pilotage SIM-ONLY » n’est pas appliquée

Localisation et extraits exacts

packages/didier_web/didier_web/web_bridge_node.py:176

        self.drive_enabled = bool(self.get_parameter("drive_enabled").value)

packages/didier_web/didier_web/web_bridge_node.py:281-282

        self.twist_pub = self.create_publisher(Twist, "cmd_vel_web", 10) \
            if self.drive_enabled else None
Déclenchement : lancer le pont en domaine 42 avec drive_enabled:=true, par exemple à cause d’une configuration de simulation réutilisée.
Conséquence : le publisher roues existe et les commandes web sont acceptées sur le domaine du robot. Contrairement à rehearsal_enabled, aucune garde de domaine n’intervient.
Plus petite correction : après détermination du domaine, refuser le démarrage si le pilotage est demandé hors domaine de simulation ; créer le publisher seulement après cette vérification. Si l’API permet de choisir un domaine indépendamment de l’environnement, vérifier aussi le domaine effectif du contexte ROS.
Certitude : certain. Le branchement réel de cmd_vel_web vers les moteurs n’est pas fourni.
## 3. Le lancement par défaut expose les commandes du robot sans authentification

Localisation et extraits exacts

packages/didier_web/launch/web.launch.py:33-34

        DeclareLaunchArgument("token", default_value="",
                              description="Token d'auth ; vide = accès libre (dev/sim)"),

packages/didier_web/didier_web/web_protocol.py:677

        self.token = token or None

packages/didier_web/didier_web/web_bridge_node.py:750

        web.run_app(build_app(node), host="0.0.0.0", port=node.web_port)
Déclenchement : lancement standard, sans token, sur une machine accessible depuis le réseau. Cette configuration n’est pas réservée au domaine 43.
Conséquence : un client joignable peut s’authentifier sans secret, prendre l’écriture et publier les commandes autorisées, notamment system, les actionneurs techniques et le réarmement du corps sûr. drive_enabled=false ne neutralise pas ces chemins.
Plus petite correction : refuser le mode sans authentification sur le robot et sur un domaine inconnu. Réserver explicitement l’accès libre au développement local, avec écoute sur boucle locale par défaut dans ce mode.
Certitude : certain pour le comportement du serveur, confirmé en isolation. L’exposition effective en production dépend du lancement et du filtrage réseau, absents.
## 4. Une ancienne commande de conduite est traitée comme fraîche à son arrivée

Localisation et extraits exacts

packages/didier_web/didier_web/web_protocol.py:304

    return {"type": "drive", "x": _clamp(x, -1.0, 1.0), "z": _clamp(z, -1.0, 1.0)}

packages/didier_web/didier_web/commandes_ws.py:124

    node.on_drive_received(msg["x"], msg["z"], time.monotonic())
Déclenchement : une commande non nulle reste retardée dans le transport pendant plus de 300 ms, mais moins que l’expiration de session. L’opérateur a entre-temps relâché le contrôle ; son zéro se trouve derrière cette commande dans le flux.
Conséquence : après l’arrêt par silence, l’ancienne commande peut relancer le mouvement et réarmer DriveFlow. Ni l’âge de production ni une génération de pilotage ne sont conservés.
Plus petite correction : ajouter une échéance de validité vérifiable côté serveur et rejeter les commandes expirées. Invalider la génération de pilotage après STOP ou perte de liaison. Une simple numérotation ne suffit pas contre un retard conservant l’ordre des messages.
Certitude : certain pour l’absence de contrôle de fraîcheur et l’acceptation tardive. La durée du mouvement résultant dépend des messages suivants et de l’aval.
Constats majeurs
## 5. L’expiration de l’écriture peut être évitée par un heartbeat tardif, ou suspendue par un client lent

Localisation et extraits exacts

packages/didier_web/didier_web/web_protocol.py:717

        self._sessions[client_id].last_hb_s = now_s

packages/didier_web/didier_web/web_bridge_node.py:625

        await asyncio.sleep(STATE_PERIOD_S)

packages/didier_web/didier_web/diffusion_ws.py:33-34

    for ws in list(app["clients"].values()):
        await _send_json_safe(ws, payload)
Déclenchement :
Authentification à 0,1 s, contrôle à 2 s, puis heartbeat à 3,9 s : les 3 s sont dépassées, mais heartbeat() remplace l’horodatage sans vérifier l’expiration. Le contrôle à 4 s conserve l’écriture.
Un client ne lit plus ses messages. Quand son tampon d’émission sature, _state_loop() attend dans le broadcast, sans délai applicatif borné.
Conséquence : l’écriture peut survivre au délai annoncé. Un writer continuant à envoyer drive, mais plus de heartbeat, peut rester accepté si le contrôle est bloqué. La boucle de zéro sur silence des drive ne couvre pas ce cas.
Plus petite correction : vérifier l’expiration avant tout renouvellement et toute commande d’écriture ; exécuter la révocation dans une tâche indépendante des diffusions ; borner les envois aux clients lents et les déconnecter.
Certitude : certain. Le renouvellement tardif a été reproduit en isolation. Le blocage d’émission nécessite la saturation du tampon réseau.
## 6. Des E/S synchrones peuvent bloquer la boucle qui doit envoyer le zéro à 300 ms

Localisation et extraits exacts

packages/didier_web/didier_web/api_lecture.py:37

            return web.json_response(lecture_donnees.lister(node.data_dir, kind))

packages/didier_web/didier_web/commandes_ws.py:135

        chemin = node.ecrire_ticket(msg["texte"])

packages/didier_web/didier_web/web_bridge_node.py:686-688

        await asyncio.sleep(DRIVE_TICK_S)
        if node.drive_flow.should_zero(time.monotonic()):
            node.publish_drive_zero()
Déclenchement : pendant une conduite, une lecture /api/data ou une écriture de ticket reste bloquée sur le stockage. Ces fonctions parcourent, lisent ou écrivent les fichiers directement dans le thread asyncio.
Conséquence : la réception du STOP, le contrôle des sessions et la boucle de zéro sont tous retardés. Le délai de garde applicatif n’est donc pas borné par DRIVE_TIMEOUT_S.
Plus petite correction : déplacer ces E/S dans un thread de travail, par exemple avec asyncio.to_thread, avec admission bornée. Éviter également de tenir self.lock pendant les lectures de fichiers de l’aperçu, sinon asyncio peut rester bloqué en attendant ce verrou.
Certitude : certain pour le blocage du pont. L’arrêt matériel pendant ce blocage dépend des watchdogs aval absents.
## 7. Les plafonds configurés peuvent produire des consignes non finies ou inversées

Localisation et extraits exacts

packages/didier_web/didier_web/web_bridge_node.py:177-178

        self.max_linear = float(self.get_parameter("max_linear").value)
        self.max_angular = float(self.get_parameter("max_angular").value)

packages/didier_web/didier_web/web_protocol.py:314-315

    lin = _clamp(x, -1.0, 1.0) * max_linear
    ang = _clamp(z, -1.0, 1.0) * max_angular
Déclenchement : plafond négatif, infini ou NaN dans les paramètres. Par exemple, un plafond infini multiplié par une consigne nulle produit NaN.
Conséquence : le refus des NaN dans les entrées du joystick ne protège pas le Twist final. Un plafond négatif inverse aussi le sens demandé.
Plus petite correction : refuser au démarrage tout plafond non fini, négatif ou supérieur à la limite matérielle autorisée ; vérifier également que les deux résultats sont finis avant publication.
Certitude : certain, notamment pour le résultat NaN, reproduit en isolation. Le traitement de ces valeurs par le pilote roues n’est pas fourni.
## 8. Une donnée d’aperçu mal formée peut tuer le thread ROS sans arrêter le serveur de commandes

Localisation et extraits exacts

packages/didier_web/didier_web/apercu_lumieres.py:231

        duree = float(time_ms) if time_ms else float(entree.get("duration") or 0)

packages/didier_web/didier_web/web_bridge_node.py:356

                    self.apercu_lumieres.recevoir_visage(value, msg.time, _maintenant_ms())

packages/didier_web/didier_web/web_bridge_node.py:748

        spin_thread = threading.Thread(target=rclpy.spin, args=(node,), daemon=True)
Déclenchement : expressions.json contient une entrée existante de type liste, par exemple après une retouche manuelle, puis une commande face vise cette entrée. Le chargement accepte le dictionnaire extérieur, mais recevoir_visage() ne vérifie pas le type de l’entrée.
Conséquence : AttributeError remonte hors du callback. Le thread rclpy.spin peut s’arrêter, tandis que le serveur HTTP/WebSocket continue à accepter et publier des commandes. Les abonnements et les retours d’état ne sont plus traités.
Plus petite correction : valider les entrées de l’aperçu avant emploi et contenir ses erreurs en affichant « aperçu indisponible ». Surveiller aussi la terminaison du thread ROS et désactiver les commandes si celui-ci meurt.
Certitude : certain pour l’exception non interceptée, reproduite en isolation ; la séparation des deux boucles est explicite dans main().
## 9. La validation des roues accepte un zéro ancien, ou un zéro reçu uniquement après le jeu

Localisation et extraits exacts

packages/didier_web/didier_web/validation_sim.py:274

            if self.dernier_cmd_vel is None or self.dernier_cmd_vel[0] < jeu["t"]:

packages/didier_web/didier_web/validation_sim.py:277

            if not self.dernier_cmd_vel[1]:
Déclenchement :
Séquence de 10 s : unique zéro reçu à 10 ms, puis plus aucun cmd_vel, contrôle à 11 s.
Aucun cmd_vel pendant la séquence, puis premier zéro à 10,5 s.
Conséquence : les deux cas satisfont les contrôles roues. Le tampon ne prouve ni une réception pendant le jeu dans le second cas, ni un arrêt observé après la fin dans le premier.
Plus petite correction : conserver séparément la présence de commandes pendant l’intervalle de jeu et une observation d’arrêt fraîche après la fin. Refuser si l’un des deux éléments manque ; ne pas déduire les deux du seul dernier message global.
Certitude : certain, les deux cas ont été reproduits avec les autres conditions de conclusion satisfaites. Cela ne démontre pas à lui seul le passage de toutes les barrières de déploiement, absentes.
## 10. Un journal inaccessible est assimilé à une exécution sans erreur

Localisation et extrait exact

packages/didier_web/didier_web/validation_sim.py:111-112

        except OSError:
            return []
Déclenchement : chemin de journal incorrect, montage absent, fichier supprimé ou lecture interdite pendant une validation.
Conséquence : _conclure() reçoit la même valeur que pour un journal correctement lu sans erreur. Il peut tamponner le rejeu alors que la condition « sans ERROR/CRITICAL » n’a pas été vérifiée.
Plus petite correction : distinguer « lecture réussie sans erreur » de « journal indisponible » et refuser la validation dans ce dernier cas, avec un verdict explicite.
Certitude : certain, confirmé avec un journal inexistant.
## 11. Une erreur de lecture de séquence peut arrêter entièrement le nœud d’édition

Localisation et extraits exacts

packages/didier_web/didier_web/data_edit.py:172

        actuel = _lire_octets(cible) if present else None

packages/didier_web/didier_web/data_edit.py:281

    with open(chemin, "rb") as f:

packages/didier_web/didier_web/data_edit_node.py:44

        resultat = traiter(ros_msg.msg, self.data_dir, self.enabled, datetime.datetime.now())
Déclenchement : demande de remplacement d’une séquence existante mais illisible, ou disparition du fichier entre le test d’existence et son ouverture.
Conséquence : _lire_octets() lève OSError. traiter() ne capture que Refus, et le callback ne contient pas l’exception : aucun verdict n’est publié et le spin() quitte sur erreur.
Plus petite correction : convertir les erreurs de lecture attendues en Refus au point d’accès au fichier. Ajouter une frontière de traitement des erreurs attendues au callback pour qu’une demande défectueuse ne supprime pas le service.
Certitude : certain. Le défaut intervient avant les validateurs de theatre_contrats, donc ne dépend pas de leur comportement.
## 12. L’écrivain peut annoncer un échec alors que le nouveau contenu est déjà installé

Localisation et extraits exacts

packages/didier_web/didier_web/data_edit.py:382-383

        os.replace(tmp, cible)
        _fsync_dossier(os.path.dirname(cible))

packages/didier_web/didier_web/data_edit.py:392-393

    except OSError as e:
        raise Refus("erreur_ecriture", "{} : {}".format(type(e).__name__, e))
Déclenchement : os.replace() réussit, puis le fsync du dossier échoue.
Conséquence : le verdict est erreur_ecriture, alors que la cible contient déjà la nouvelle version. Cela contredit la garantie annoncée « échec à une étape = cible intacte ». Une nouvelle tentative peut ensuite recevoir conflit ou existe_deja, tandis que le robot voit potentiellement déjà le nouveau contenu.
Plus petite correction : suivre explicitement le franchissement du remplacement. Après celui-ci, retourner un état distinct indiquant « modification appliquée, durabilité non confirmée », avec l’empreinte à relire. Ne pas présenter ce cas comme un refus laissant la cible intacte.
Certitude : certain, reproduit en injectant une erreur de synchronisation après le remplacement.
## 13. Une vidéo arrêtée peut rester affichée comme une image courante

Localisation et extraits exacts

packages/didier_web/didier_web/video.py:139-140

            if jpeg is None or (time.monotonic() - at_s) > VIDEO_STALE_S:
                break # flux tari : on ferme, le client réessaiera (bouton ⟳)

packages/didier_web/static/commun.js:457

  img.addEventListener("load", () => {

packages/didier_web/static/commun.js:462-463

    if (img.naturalWidth > 0) {
      enMarche();
Déclenchement : la caméra cesse de publier après avoir fourni une image, mais le pont et sa WebSocket restent vivants. Le serveur ferme le flux déjà établi.
Conséquence : si le navigateur termine ce chargement sans événement error, la dernière image reste décodée. Le handler load appelle enMarche(), qui masque le placeholder et arrête les minuteries. Il n’y a plus de surveillance de fraîcheur ; la reconnexion WebSocket ne survient pas pour relancer le flux.
Plus petite correction : transmettre l’âge réel de la dernière frame dans la supervision et appliquer une expiration locale de l’affichage, y compris si les messages de supervision cessent. Afficher explicitement « image périmée » et relancer le flux lorsqu’il est tari.
Certitude : probable pour la manifestation navigateur, à reproduire sur les versions utilisées ; l’absence de surveillance après la première image et le traitement de fin de chargement sont certains.
Fichiers jugés sains dans leur périmètre local

Aucun défaut retenu à la lecture statique, sous leurs contrats d’entrée, pour :

packages/didier_web/setup.py
packages/didier_web/didier_web/__init__.py
packages/didier_web/static/lumieres.js — rendu approximatif seulement, pas équivalence au matériel ;
packages/didier_web/static/scene_conversation.js
packages/didier_web/static/scene_coulisses.js
packages/didier_web/static/scene_demarrage.js
packages/didier_web/static/scene_onglets.js
Ce que je n’ai pas pu juger
L’arrêt physique réel, au démarrage, à l’arrêt du processus, après perte de liaison ou publication invalide : pilotes roues, firmware, watchdog matériel, freinage, twist_deadman, configuration de twist_mux et arrêt d’urgence non fournis.
L’efficacité du corps sûr et du réarmement : consommateur de corps_sur/rearmer, conditions de verrouillage et traitement des demandes retardées absents.
Les protections des animations à piste roues, leur arrêt effectif et l’identité entre contenu joué et contenu tamponné : chargeurs, exécuteurs et barrières aval absents.
Les contrats importés : implémentations de theatre_contrats, profils QoS, validateurs de données et composition des empreintes non fournis. Aucune garantie supplémentaire n’a été déduite de leurs seuls noms ou commentaires.
Le déploiement réel : paramètres effectifs, isolation réseau, permissions ROS, éventuel mandataire HTTPS et configurations de lancement globales absents.
L’intégration navigateur complète : CSS, tests automatisés et navigateurs cibles absents ; notamment visibilité effective du STOP et comportement exact des fins de flux MJPEG.

---

# Lot 06-vision

b452a3 → 01ea06 → 124ba1 → 625646

Les quatre repères sont présents, dans cet ordre.

Repères, dans l’ordre : b452a3 → 01ea06 → 124ba1 → 625646. Les quatre sont présents.

Relecture des 61 sections de fichiers reçues, avec reproductions locales ciblées, sans ROS, réseau ni matériel.

Limite importante : le suivi de personne alimente potentiellement les roues réelles ; les intentions de mouvement du chat sont, dans le câblage fourni, réservées à la simulation. Les consommateurs moteurs manquent : je distingue donc les défauts certains du producteur de leurs conséquences physiques conditionnelles.

Sécurité physique et validité des intentions
## 1. Majeur — Une perception ancienne reçoit un horodatage neuf après l’inférence

Chemin : packages/didier_vision/didier_vision/nodes/person_tracker_node.py:456,463

        detections = self._detector.detect(frame)
        stamp = self.get_clock().now().to_msg()
Scénario : une image contient une personne ; l’inférence est retardée de plusieurs secondes par la charge CPU. La personne se déplace ou disparaît entre-temps. Le résultat sort avec l’heure de fin du traitement. Pour Gazebo, le header.stamp de l’image reçue est également perdu lors de la conversion.
Conséquence : vision/person_box présente une observation ancienne comme fraîche. Un contrôle de fraîcheur aval fondé sur ce timestamp ne peut pas détecter ce retard.
Correction minimale : conserver l’instant d’acquisition avec l’image, le propager aux résultats et rejeter une observation trop ancienne avant publication. Pour la webcam, dater au minimum la lecture avant inférence ; cela ne résout pas, à lui seul, un tampon caméra ancien.
Certitude : certain pour le rajeunissement. Effet sur les roues à vérifier dans person_follower, absent.
## 2. Majeur — Le coefficient EMA non validé produit des valeurs hors bornes ou NaN

Chemin : packages/didier_vision/didier_vision/tracking/target_picker.py:131,327–330

        self._ema_alpha = ema_alpha
        self._ema_height = (
            height if self._ema_height is None
            else self._ema_alpha * height + (1.0 - self._ema_alpha) * self._ema_height
        )

Le paramètre ROS est converti en flottant sans contrôle dans nodes/person_tracker_node.py:134.

Scénario : lancement avec ema_alpha=2.0. Deux hauteurs brutes successives de 0.8 et 0.1 produisent une hauteur publiée de -0.6. Avec NaN, la deuxième mise à jour produit NaN.
Conséquence : violation certaine du contrat [0,1] de hauteur et, selon les mesures, de [-1,1] pour les directions. Ces valeurs sont transmises directement à PointStamped.
Correction minimale : refuser au constructeur tout coefficient non fini ou hors de l’intervalle autorisé ; pour ne pas figer une ancienne mesure, imposer 0 < ema_alpha <= 1.
Certitude : certain, reproduit. Traitement de ces valeurs par le suiveur roues non jugeable ici.
## 3. Majeur — La désignation peut reprendre sur un autre membre du public

Chemin : packages/didier_vision/didier_vision/tracking/target_picker.py:276–277,290

                azimuth_candidate = _azimuth(det.x1, det.x2, image_width)
                gap = abs(azimuth_candidate - self._last_raw_azimuth)
            azimuth, elevation, confidence, height = _components(candidate)
Scénario : l’acteur désigné quitte le champ. Après une absence, un passant apparaît au même azimut, mais à une autre distance. Le code conserve indéfiniment l’ancien azimut et accepte le passant comme cible désignée.
Conséquence : la publication reprend sans nouvelle désignation, avec la hauteur du passant. Le verrouillage annoncé ne garantit aucune continuité d’identité.
Correction minimale : après perte de la cible désignée, rester sans cible jusqu’à une nouvelle désignation explicite. Ne pas réarmer automatiquement la sélection sur une simple proximité angulaire.
Certitude : certain, reproduit. Le déplacement effectif vers le passant dépend du suiveur et de ses autorisations, absents.
## 4. Majeur — Un geste humain en cours de calcul peut être publié après chat OFF

Chemins :

packages/didier_vision/didier_vision/nodes/chat_node.py:1111

            self._enabled.clear()

packages/didier_vision/didier_vision/ai/conversation.py:768–773

        with guard.lock:
            if guard.interrupted.is_set():
                logger.warning("%s ignoré : réplique interrompue par David.", label)
                return False
            self._emit_move(intent, ORIGINE_DAVID)
            return True
Scénario : un tour humain attend le LLM pour « avance ». L’opérateur coupe le chat. Le micro est arrêté et la tâche courante fermée, mais la fermeture de l’écoute garde ne positionne pas nécessairement interrupted. Le LLM rend ensuite le geste.
Conséquence : _emit_start publie encore l’intention ; _note_gesture peut ensuite rouvrir une tâche humaine. « Finir sa phrase » autorise ici également un nouveau geste après désactivation.
Correction minimale : invalider le tour lors de OFF et vérifier cette invalidation au point de publication des mises en mouvement, avec une synchronisation commune. Conserver les stops autorisés. Appliquer la même invalidation à l’arrêt du node.
Certitude : certain pour la publication possible. Concerne le mouvement vocal du banc, dans le câblage fourni.
## 5. Majeur — Le budget de 180 secondes n’est pas contrôlé au départ d’une continuation

Chemins :

packages/didier_vision/didier_vision/ai/move_task.py:357

            elif self._steps >= TASK_MAX_STEPS or now - self._opened_at >= TASK_MAX_S:

packages/didier_vision/didier_vision/ai/conversation.py:587–589

        if (self._turn_continuation and self._move_task is not None
                and not self._move_task.is_open()):
            return reponse_corps.resultat(cmd, {"effect": "dropped", "reason": "tache_close"})
Scénario : une fin de geste arrive à 179 secondes : une continuation est rangée. Elle attend la fin d’une réplique, puis le LLM. À 201 secondes, la tâche est toujours ouverte et un nouveau geste peut partir.
Conséquence : le budget temporel n’est pas une échéance d’autorisation ; il n’est vérifié qu’à certaines réponses ou fins de geste. Une intention humaine ancienne peut encore engendrer un départ.
Correction minimale : contrôler l’échéance au dernier point d’autorisation précédant la publication, et fermer la tâche si elle est dépassée. Vérifier seulement lors de pop_suite ne suffit pas : le LLM peut ensuite attendre longtemps.
Certitude : certain, vérifié sur MoveTask isolé. La limitation temporelle du déplacement déjà lancé appartient à l’aval, absent.
## 6. Majeur — Une entrée d’outil illisible peut devenir un ordre go

Chemins :

packages/didier_vision/didier_vision/ai/llm_stream.py:102–104

    except ValueError:
        logger.warning("Entrée d'outil illisible : %r", (brut or "")[:200])
        return {}

packages/didier_vision/didier_vision/ai/outils.py:250–251

    if nom == "repartir":
        return Demande({"cmd": "go", "origine": origine})
Scénario : le fournisseur rend l’outil offert repartir, avec des arguments JSON tronqués ou malformés. La fin du flux est traitée comme une fin d’outil ; le décodage retourne {}, puis demande produit go.
Conséquence : le code ne distingue pas « objet vide valide » de « décodage échoué » pour autoriser une mise en mouvement.
Autre manifestation : outils.py:255 remplace un sens invalide de faire_le_tour par "gauche" : un argument incorrect devient une direction de mouvement choisie par défaut.
Correction minimale : retourner un résultat d’échec distinct et ne produire aucun Geste sur JSON invalide ; refuser les valeurs d’énumération absentes ou inconnues au lieu de les compléter.
Certitude : certain. La traduction des entrées invalides en intentions a été reproduite localement.
Concurrence, arrêt et disponibilité
## 7. Majeur — L’arrêt du chat peut bloquer avant même son join borné

Chemins :

packages/didier_vision/didier_vision/audio/mic.py:142

                    process.wait()

packages/didier_vision/didier_vision/audio/playback.py:184

        self._thread.join()

packages/didier_vision/didier_vision/nodes/chat_node.py:1536

            player.stop()
Scénario : arecord ne termine pas après SIGTERM, par exemple processus suspendu ; ou aplay reste bloqué et le worker attend dans proc.wait(). destroy_node attend alors sans limite. chat OFF peut aussi bloquer le thread ROS dans mic.stop().
Conséquence : la borne SHUTDOWN_JOIN_TIMEOUT_S n’est jamais atteinte. Les callbacks ROS cessent d’être traités dans le cas OFF ; le processus ne s’arrête pas proprement dans le cas destruction.
Correction minimale : borner les attentes des sous-processus, prévoir une escalade terminate puis kill avec attentes bornées, et interrompre le lecteur plutôt que vider toute la file à l’arrêt. Ne plus accepter de nouveaux sons pendant cette fermeture.
Certitude : certain.
## 8. Majeur — Une exception de lancement audio tue définitivement le worker

Chemin : packages/didier_vision/didier_vision/audio/playback.py:128,132

                        proc = self._run_cmd(["aplay", "-q", "-D", self._device, path])
                    proc.wait()

Ces appels sont protégés par un finally, mais aucun except ne maintient la boucle du worker.

Scénario : Popen lève FileNotFoundError parce que aplay est absent, ou OSError faute de ressources. Le fichier courant est nettoyé, puis le thread meurt. Une phrase suivante est néanmoins ajoutée à la file.
Conséquence : aucun worker ne consomme cette phrase ; drain() reste bloqué sur queue.join(). Le node ROS reste vivant alors que la conversation est perdue.
Correction minimale : traiter les erreurs de lancement/attente par élément, conserver task_done() dans le finally, et soit poursuivre la boucle, soit signaler explicitement un lecteur défaillant qui refuse les nouveaux éléments sans bloquer drain.
Certitude : certain, reproduit avec un faux lanceur, sans sous-processus.
## 9. Majeur — Une émotion JSON de mauvais type tue la conversation hors du traitement d’erreur

Chemins :

packages/didier_vision/didier_vision/ai/performance.py:113

    if key not in EMOTION_TO_EXPRESSION:

packages/didier_vision/didier_vision/ai/conversation.py:1579

        emotion_messages = self._perf.emotion(emotion_params)
Scénario : le fournisseur renvoie un JSON valide avec "emotion": [] ou "emotion": {}. Le décodeur d’outil accepte ce dictionnaire ; le test d’appartenance utilise ensuite une clé non hachable.
Conséquence : TypeError. L’appel à emotion() se trouve après le bloc de récupération LLM/TTS. L’exception remonte jusqu’à run_forever, qui ne la récupère pas : thread de conversation mort, état ROS potentiellement encore « speaking », écoute perdue.
Correction minimale : refuser toute émotion non chaîne avant la recherche dans le dictionnaire, en renvoyant la liste vide déjà prévue pour une émotion inconnue.
Certitude : certain, exception reproduite. La conformité demandée au fournisseur ne remplace pas cette validation locale.
## 10. Majeur — Une saturation négative du micro peut échapper au détecteur d’écrêtage

Chemin : packages/didier_vision/didier_vision/audio/mic.py:53–54

    samples = np.frombuffer(frame, dtype=np.int16)
    return float(np.max(np.abs(samples)))
Scénario : une trame de 480 échantillons contient -32768 et 479 zéros. np.abs reste en int16 : la valeur absolue de -32768 déborde et reste négative.
Conséquence : la crête calculée est 0, alors que la crête réelle vaut 32768. Le RMS vaut environ 1496, sous le seuil 2800 : les deux contrôles acoustiques laissent passer cette trame écrêtée lorsque le canal spectacle est inactif. Le filtrage de la sono et de l’écho est donc contourné par une valeur PCM parfaitement valide.
Correction minimale : convertir les échantillons en int32 avant np.abs.
Certitude : certain, reproduit.
## 11. Majeur — Un résultat de réflexion d’une ancienne personnalité peut encore publier une direction et un arrêt

Chemin : packages/didier_vision/didier_vision/nodes/reflection_node.py:520,527,544

            if inputs["persona"] == self._persona:
            text = direction or result.situation
        if result.action == reflection.ACTION_ARRET:
Scénario : une réflexion profonde part sous « bougon ». Pendant l’appel, la personnalité devient « naïf » et son contexte est purgé. L’ancienne réflexion revient avec une direction et s_arreter.
Conséquence : le contrôle de personnalité empêche seulement la mise à jour du tableau. Le reste continue : la politique accepte les réponses profondes, un chat_prompt peut partir, et la proposition d’arrêt est publiée indépendamment de speak. Le résultat supposé abandonné réintroduit donc ses effets.
Correction minimale : rejeter le résultat périmé avant toute décision de publication. Utiliser un numéro de génération du contexte plutôt que le seul nom, pour couvrir aussi un changement « bougon → naïf → bougon ».
Certitude : certain pour les publications. L’acceptation de la proposition par le sélecteur n’est pas jugeable sans son code.
Sécurité informatique
## 12. Majeur — Le diagnostic expose la transcription sur toutes les interfaces, sans contrôle d’accès

Chemins :

packages/didier_vision/didier_vision/nodes/chat_node.py:588

            web.TCPSite(runner, host="0.0.0.0", port=self._port).start())

Même fichier, ligne 550 :

            await resp.write(f"data: {json.dumps(state.snapshot())}\n\n".encode())
Scénario : diag_port est activé sur une machine dont le port est accessible depuis le réseau du spectacle. Un client réseau ouvre /events.
Conséquence : il reçoit les mesures et le dernier stt_text sans authentification. L’application construite aux lignes 557–562 n’installe aucun contrôle d’accès.
Correction minimale : écouter sur 127.0.0.1 par défaut. Si l’accès distant est nécessaire, passer par le point d’accès authentifié déjà utilisé pour la régie, plutôt qu’exposer directement ce serveur.
Certitude : certain pour l’absence de protection applicative ; exposition réseau à vérifier, car les configurations Docker et pare-feu ne sont pas fournies. Désactivé par défaut, ce serveur n’expose rien.
Banc de validation
## 13. Mineur — Le banc T202 échoue après chaque réponse réussie sur un attribut inexistant

Chemin : packages/didier_vision/tools/banc_t202.py:89

        ligne["ravise"] = tour._ravise
Scénario : un appel LLM aboutit normalement dans joue().
Conséquence : la classe Tour fournie ne définit ni ne renseigne _ravise. L’accès lève AttributeError, récupérée comme une erreur du cas. Les champs de résultat de la ligne suivante ne sont pas enregistrés ; les appels ont été payés mais les mesures sont inutilisables.
Correction minimale : exposer un indicateur initialisé à False dans Tour, positionné à True dans la branche de réexamen du silence. Un simple getattr(..., False) masquerait le défaut en faussant le compte des réexamens.
Certitude : certain avec les deux fichiers fournis.
Fichiers jugés sains dans le périmètre examiné

Sans défaut retenu dans leur logique, pour leurs entrées contractuelles :

packages/didier_vision/didier_vision/tracking/camera_source.py
packages/didier_vision/didier_vision/tracking/camera_switch.py
packages/didier_vision/didier_vision/ai/thinking_show.py
packages/didier_vision/didier_vision/ai/verificateur.py
Les six __init__.py vides : package principal, ai, audio, db, nodes, tracking.

Cette liste ne signifie pas que les autres fichiers sont tous défectueux, ni que les dépendances de ceux-ci ont été validées.

Ce que je n’ai pas pu juger
L’arrêt effectif des roues : perte de liaison, homme-mort, arrêt d’urgence matériel, watchdog du contrôleur, priorité des commandes, arrêt sur mort d’un processus, freinage au démarrage et à l’extinction. Les implémentations correspondantes ne sont pas dans cette pièce.
Les protections aval de person_follower, du sélecteur, du régisseur et d’animations_node : rejet des données anciennes/non finies, autorisations de mouvement, traitement des stops et arbitrage réel des actionneurs.
Les contrats importés de theatre_contrats, notamment qos, objets, corps_etat, reponse_corps, stringtime et domaine. Leurs garanties sont décrites dans les commentaires, pas démontrées par leur code ici.
L’interopérabilité ROS/DDS réelle : QoS des consommateurs absents, délais réseau, remappings, séparation effective simulation/robot et éventuels ponts entre domaines.
Le déploiement et le matériel : versions épinglées des SDK, dépendances installées dans les images, comportement des pilotes ALSA/V4L2, latences sous charge et distances d’arrêt. Aucun essai ROS ou physique n’a été exécuté.

---

# Lot 07-repetition-sim

216514 — 76aa74 — 47ee8b — a92154

Les quatre repères sont présents, dans cet ordre. Je vais croiser les chemins de commande et d’arrêt, en distinguant les défauts démontrables ici des protections aval non fournies.

Repères, dans l’ordre : 216514 — 76aa74 — 47ee8b — a92154. Aucun ne manque.

Le lot reçu est explicitement SIM-ONLY. Les constats ci-dessous portent sur ses décisions et ses publications de commande ; je ne suppose ni qu’il est déployé sur le domaine réel, ni que les protections aval sont absentes. Le mux, le deadman, le corps sûr et le pilote des roues ne sont pas fournis.

J’ai effectué des vérifications ciblées sur la logique extraite, avec des doublures pour certaines interfaces : pas d’exécution ROS/DDS/Gazebo. Je ne classe pas les effets volontairement injectés par freeze et delay comme des bugs en eux-mêmes.

Critiques
## 1. Une simple réémission du fader fait repartir la route sous un arrêt vocal toujours déclaré actif

Chemins et extraits :

packages/didier_rehearsal/didier_rehearsal/director.py:566

```
566| if self._hold_before is None or not fader_moved(value, self._hold_before):
567| return False
```

packages/didier_rehearsal/didier_rehearsal/director_node.py:576

```
576| self._external_speed = value
```

packages/didier_rehearsal/didier_rehearsal/route_driver_node.py:323

```
323| self.follower.set_speed(_decode(msg.msg))
```
Déclenchement : route active, fader à 0.5, puis « stop ». Le régisseur publie 0 et retient 0.5. Le boîtier réémet ensuite sa position inchangée 0.5, comportement explicitement prévu par les commentaires.
Conséquence : VoiceMove.fader() ne lève pas l’arrêt, mais route_driver applique directement 0.5. Le régisseur ne republie pas le zéro pour cette réémission. La route recommence à produire une vitesse non nulle alors que l’état publié annonce encore l’arrêt vocal. Vérification isolée : premier tick à 0.05 m/s.
Plus petite correction fiable : faire porter le verrou d’arrêt au consommateur des commandes, ou séparer le topic du fader brut du topic de vitesse arbitrée. Une republication corrective de zéro par le régisseur laisse subsister une fenêtre de mouvement entre les deux messages.
Certitude : certain.
## 2. Une odométrie NaN produit une rotation commandée au lieu d’invalider la pose

Chemins et extraits :

packages/didier_rehearsal/didier_rehearsal/route.py:375

```
375| self._pose = (float(x), float(y), float(yaw))
376| self._pose_ms = int(now_ms)
```

Même fichier, ligne 459 :

```
459| ang_target = max(-c.max_ang, min(c.max_ang, c.ang_gain * err))
```

packages/didier_rehearsal/didier_rehearsal/route_driver_node.py:187

```
187| yaw, now = yaw_from_quaternion(q.x, q.y, q.z, q.w), _now_ms()
```
Déclenchement : une orientation contenant NaN est reçue pendant le suivi actif.
Conséquence : la pose invalide est renouvelée comme fraîche. Avec l’ordre des arguments de min/max, l’erreur NaN donne ici une cible angulaire égale au plafond positif, pas un arrêt. Vérification avec les réglages par défaut : 0.15 rad/s au premier tick, puis 0.8 rad/s. Des NaN répétés empêchent toute péremption. Autre entrée invalide : le quaternion nul est converti en cap 0, y compris pour les manœuvres.
Plus petite correction : valider position finie et quaternion unitaire avant de modifier le follower, la manœuvre ou _last_pose. Sur invalidité, invalider la pose et commander zéro ; réutiliser la validation déjà présente dans cap_odometrie.
Certitude : certain.
## 3. enabled:=true est réappliqué après chaque respawn, même après un arrêt explicite

Chemins et extraits :

packages/didier_rehearsal/launch/rehearsal.launch.py:79

```
79| "enabled": ParameterValue(LaunchConfiguration("enabled"), value_type=bool),
```

Même fichier, ligne 82 :

```
82| respawn=True, respawn_delay=5.0,
```

packages/didier_rehearsal/didier_rehearsal/route_driver_node.py:129

```
129| enabled=bool(self.get_parameter("enabled").value),
```
Déclenchement : lancement avec l’option documentée enabled:=true, puis route off ou arrêt vocal ; le processus tombe et est relancé.
Conséquence : le nouveau follower démarre activé à la vitesse du launch. _off_by_david repart à False. La correction de vitesse envoyée ultérieurement par le régisseur n’est ni préalable ni acquittée ; un route off ne met d’ailleurs pas nécessairement la vitesse tenue à zéro. La reprise peut donc se produire sans nouvel ordre après l’arrêt.
Plus petite correction : imposer enabled=False à chaque construction de route_driver. Si un démarrage automatique est indispensable, l’émettre une seule fois pour la session initiale, jamais comme paramètre persistant du processus respawné.
Certitude : certain.
## 4. La cause latchée cmd n’annule pas les relances déjà armées

Chemins et extraits :

packages/didier_rehearsal/didier_rehearsal/director_node.py:486

```
486| self.reenable.note_cause(cause)
```

packages/didier_rehearsal/didier_rehearsal/relance_route.py:94

```
94| if cause in ROUTE_STATE_CAUSES:
95| self._cause = cause
```

Même fichier, ligne 192 :

```
192| if now_s >= r.not_before_s and (r.last_sent_s is None or now_s - r.last_sent_s >= self.retry_s):
193| send = True
```
Déclenchement : une relance après kill, ou une salve vocale, est armée. David envoie off. route_driver le reçoit ; le régisseur reçoit la cause latchée cmd, mais pas encore la commande sur route — ou la manque lors de la découverte d’un nouvel éditeur.
Conséquence : la preuve de l’arrêt de David est connue, mais les relances continuent. due() ne consulte pas cette cause, et _on_route_cause() n’annule pas non plus la salve de VoiceMove. Vérification isolée : après note_cause("cmd"), une relance armée renvoie encore send=True.
Plus petite correction : à réception d’une cause valide cmd, annuler immédiatement les deux mécanismes de relance. Vérifier à nouveau cette interdiction juste avant chaque publication de on.
Certitude : certain.
## 5. Un plafond linéaire négatif permet une marche arrière dépassant le plafond absolu annoncé

Chemins et extraits :

packages/didier_rehearsal/didier_rehearsal/route.py:317

```
317| max_lin=min(config.max_lin, ABS_MAX_LIN),
```

Même fichier, lignes 461 et 465 :

```
461| lin_target = c.max_lin * self._speed * heading_factor
465| return RouteOutput(self._lin, self._ang, False, "ok")
```
Déclenchement : paramètre ROS max_lin=-10.0, route activée, vitesse 1, waypoint devant et poses fraîches.
Conséquence : min(-10, 0.5) conserve -10. Le follower rampe vers une vitesse négative sans saturation finale. Vérification isolée : -1.05 m/s après 21 ticks, au-delà de ABS_MAX_LIN=0.5, et en recul malgré l’absence de capteur arrière invoquée ailleurs. L’éventuel écrêtage aval n’est pas fourni.
Plus petite correction : refuser au constructeur les plafonds non finis ou négatifs ; valider aussi les gains, seuils et délais exposés. Ajouter une vérification finale des sorties finies et des plafonds avant publication.
Certitude : certain.
Majeurs
## 6. La fraîcheur de l’odométrie est celle du traitement du callback, pas celle de la mesure

Chemins et extraits :

packages/didier_rehearsal/didier_rehearsal/route_driver_node.py:187

```
187| yaw, now = yaw_from_quaternion(q.x, q.y, q.z, q.w), _now_ms()
188| self.follower.update_pose(p.x, p.y, yaw, now)
```

packages/didier_rehearsal/didier_rehearsal/director_node.py:559

```
559| self._pose = (p.x, p.y, time.monotonic(), cap_odometrie(q.x, q.y, q.z, q.w))
```
Déclenchement : un échantillon ancien reste en attente dans DDS ou dans un transport, puis son callback s’exécute après une suspension ou une saturation. Autre cas : un producteur réémet une ancienne mesure avec le même horodatage.
Conséquence : header.stamp n’est contrôlé nulle part dans ces callbacks. L’échantillon bénéficie d’un nouveau délai complet de fraîcheur : il peut autoriser un geste et faire reprendre les sorties du follower ou de la manœuvre sur une pose périmée.
Plus petite correction : contrôler l’âge du timestamp de mesure dans son domaine d’horloge ROS simulée, les duplications et les régressions ; conserver séparément le délai monotone de silence. Gérer explicitement une remise à zéro de la simulation, sans comparer directement epoch ROS et horloge monotone.
Certitude : certain pour l’absence de contrôle ; l’ampleur des retards réels dépend du transport.
## 7. L’acceptation d’une manœuvre lève l’arrêt avant de savoir si son ordre peut partir

Chemin : packages/didier_rehearsal/didier_rehearsal/director_node.py

Extraits :

```
945| voice = self.voice.accept_goto(speed_in_effect=self._voice_context())
957| self._publish(ROUTE_SPEED_TOPIC, json.dumps(voice.speed))
958| self.goto_policy.accept(name, pivot_lubie=pivot_lubie)
959| self.pub_goto.publish(StringTime(msg=order, time=0, anim=False))
```
Déclenchement : la route est encore activée, mais retenue par un arrêt vocal à vitesse zéro. David demande une manœuvre. La publication de vitesse réussit, puis celle de route_goto lève une exception.
Conséquence : l’arrêt vocal est effacé et la vitesse restaurée, mais le follower n’a pas reçu l’ordre qui devait le suspendre. Il peut repartir sur l’itinéraire au lieu d’exécuter le geste. L’exception est journalisée par _on_chat_move, sans restauration. Vérification isolée : route_speed=0.5 publié, publication goto en échec, arrêt non conservé. Même sans exception, deux topics distincts ne garantissent pas la réception du goto avant la vitesse.
Plus petite correction fiable : transmettre atomiquement la manœuvre et sa vitesse de reprise au driver, qui suspend d’abord le follower. À défaut, attendre la confirmation de la manœuvre avant de rendre une vitesse non nulle ; conserver l’arrêt sur tout échec.
Certitude : certain.
## 8. Sous panne de vitesse, un « stop » puis « go » peut dépasser le fader courant

Chemin : packages/didier_rehearsal/didier_rehearsal/director_node.py:711

Extrait :

```
711| return fault.params["value"]
```
Déclenchement : panne speed active à 0.4. David abaisse ensuite le fader à 0.1, puis dit « stop » et « go » pendant cette panne.
Conséquence : _voice_context() fournit 0.4 au stop, puis au go, au lieu du minimum avec 0.1. La vitesse rendue vaut donc 0.4, quatre fois le facteur demandé au fader. Cela contredit le calcul plus prudent de _vitesse_tenue() dans le même fichier. L’acceptation d’un geste utilise aussi ce contexte.
Plus petite correction : sous panne active, retourner min(fault.params["value"], self._speed_in_effect(0.0)), conformément au plafond externe courant.
Certitude : certain.
## 9. Une panne de création du gardien laisse les processus arrêtés sans reprise enregistrée

Chemins et extraits :

packages/didier_rehearsal/didier_rehearsal/process_faults.py:82

```
82| pids = apply("pause", process, kill=kill, pgrep=pgrep)
```

Même fichier, ligne 89 :

```
89| runner(cmd)
```

packages/didier_rehearsal/didier_rehearsal/director_node.py:1093

```
1093| pids = pause_bounded(p["process"], f.duration_s)
```
Déclenchement : SIGSTOP réussit, puis subprocess.Popen échoue, par exemple faute de ressources.
Conséquence : aucun gardien n’existe. L’affectation de _paused à la ligne 1096 n’est jamais atteinte ; _execute() marque le démarrage en erreur et supprime son arrêt programmé. Le processus peut rester gelé indéfiniment. Une erreur après un premier PID signalé dans apply() présente aussi un problème de reprise partielle.
Plus petite correction : assurer un rollback par SIGCONT des PID effectivement arrêtés si l’armement du gardien échoue ; conserver les PID dont la reprise échoue pour réessayer. Couvrir également les échecs partiels de la boucle de signalement.
Certitude : certain. Reproduit avec signaux et création de processus remplacés par des doublures.
## 10. Un tick tardif exécute des pannes déjà périmées, y compris des kills après la fin de séance

Chemin : packages/didier_rehearsal/didier_rehearsal/director.py

Extraits :

```
173| actions = self._due_stops(rel, now_s)
178| actions.extend(self._begin(f, now_s, f.t_s))
180| if rel >= self.scenario.duration_s:
```
Déclenchement : le régisseur est suspendu ou retardé. Une pause était prévue de t=5 à t=7, mais son prochain tick arrive à t=15. Ou un kill prévu à t=5 n’est traité qu’à t=20, après une séance finissant à t=10.
Conséquence : la pause périmée démarre quand même et n’est pas arrêtée dans ce tick : la recherche des arrêts a précédé sa création. Dans le second cas, les actions sont start kill, stop kill, end ; le stop du kill n’annule évidemment pas le signal envoyé. Ces deux séquences ont été reproduites.
Plus petite correction : traiter la fin de séance avant les nouveaux démarrages ; sauter les pannes dont toute la fenêtre est passée. Pour une panne encore valable mais démarrée en retard, transmettre uniquement sa durée restante aux exécuteurs et gardiens.
Certitude : certain.
## 11. Une commande de relais JSON valide mais mal typée fait sortir le nœud

Chemin : packages/didier_rehearsal/didier_rehearsal/fault_relay_node.py:82

Extrait :

```
82| None if until is None else now + int(until))
83| except ValueError as e:
```
Déclenchement : un éditeur ayant accès à rehearsal/relay_cmd envoie une commande destinée à cmd_vel_follow avec "until_ms": {}.
Conséquence : int({}) lève TypeError, non capturée ici. Elle remonte jusqu’au main, qui quitte le spin et détruit le nœud. Le launch le redémarre après deux secondes, en mode passant. Une répétition de ces messages empêche durablement son fonctionnement et interrompt les essais. Je ne conclus pas à une accessibilité réseau non autorisée : la configuration DDS/SROS2 est absente.
Plus petite correction : vérifier explicitement le type, la finitude et les bornes de la durée, ainsi que le type dictionnaire de params, avant toute mutation ; convertir les erreurs de validation en refus local sans quitter le callback.
Certitude : certain.
Fichiers jugés sains dans le périmètre relu

« Sain » signifie ici aucun défaut identifié dans le contenu fourni, pas validation de leurs dépendances ni certification de sûreté :

packages/didier_rehearsal/setup.py
packages/didier_rehearsal/didier_rehearsal/__init__.py
packages/didier_rehearsal/didier_rehearsal/rehearsal_state.py
Les quatre scénarios sous packages/didier_rehearsal/config/scenarios/ : chantiers-conversation.yaml, chantiers.yaml, demo.yaml, jeu-a1.yaml — comme données ; le défaut d’exécution tardive reste celui de director.py.
packages/didier_sim/didier_sim_lib/__init__.py
packages/didier_sim/config/pont_lidar.yaml — déclaration du pont uniquement.
Ce que je n’ai pas pu juger
L’arrêt réel des roues : configuration et code du mux, deadman, corps sûr, pilote moteur, arrêt d’urgence matériel, homme-mort et surveillance de processus absents. Un zéro publié ou un silence ne prouve pas l’immobilisation physique.
La perte de /clock : relais_horloge.cpp affirme qu’elle équivaut à une pause sûre. Ce n’est pas établi : arrêter la publication ROS ne suspend pas en soi la physique Gazebo. Il faut les timers et watchdogs aval ainsi que le plugin moteur pour conclure.
L’arbitrage avec le suivi de personne et les animations : leur code manque ; je ne peux pas confirmer qu’ils cessent de publier sur le créneau partagé ou qu’aucun autre mouvement ne passe après le silence du follower.
Les contrats importés : theatre_contrats, notamment les codecs, dates, objets, domaines, QoS et géométrie, ainsi que les réglages effectifs de didier_corps_sur.
La correspondance géométrique et les risques de chute : SDF complets, URDF/xacro, collisions finales et tests de génération absents. Les YAML et générateurs reçus ne suffisent pas à certifier le dégagement des tours, des approches et des couloirs.
Le matériel simulé et les passants en exécution : scripts des nœuds LED, servos, partenaire et passant absents. Les modules purs ne suffisent pas à juger leurs callbacks, leur fraîcheur de pose ou leurs ressources.
Le déploiement et la sécurité informatique globale : compose, isolation réseau/PID, permissions DDS/SROS2 et bringup réel absents. Le contrôle de ROS_DOMAIN_ID seul ne démontre pas cette isolation.
Les autres fichiers ne sont pas déclarés sains par omission. Aucun test d’intégration ni aucune mesure de délai d’arrêt n’a été effectué.

---

# Lot 08-machines-deploiement

Repères, dans l’ordre : 0c9cab, 85bcce, bfaefe, 9fe6d1. Les quatre sont présents.

Repères dans l’ordre : 0c9cab, 85bcce, bfaefe, 9fe6d1. Les quatre sont présents.

Relecture statique, avec reproductions isolées des fonctions de verdict et du rapatriement. Aucun processus ROS, Docker ou matériel n’a été lancé. Le code des nœuds qui commandent effectivement les roues n’est pas fourni : je distingue ci-dessous les défauts démontrés des conséquences physiques qui restent à vérifier.

Sécurité physique et déploiement
## 1. Critique — Le robot de rue est configuré sans surveillance de présence

Emplacement : machines/robot/corps_sur.yaml:80

```
80| exige: false
```

Les lignes 78–79 indiquent explicitement que cette exigence doit être activée avant la rue.

Déclenchement : configuration déployée telle quelle ; une source autonome continue à produire des commandes après disparition du superviseur ou de sa liaison.
Conséquence : la péremption superviseur.perime_s: 1.0 ne constitue pas une condition obligatoire d’arrêt. Les autres protections ne remplacent pas cette surveillance : un lidar sain ne prouve pas qu’un opérateur supervise encore le robot.
Correction minimale : imposer exige: true dans la configuration destinée à la rue. Tant que le producteur de battement n’existe pas, conserver le refus d’armement, plutôt que désactiver cette exigence.
Certitude : certain sur la configuration. L’application effective du paramètre doit être vérifiée dans didier_corps_sur, absent. Cela ne démontre pas un défaut du délai de garde propre à la télécommande.
## 2. Critique — L’arrêt Docker du robot n’applique pas le correctif de signal présent sur les autres appareils

Emplacements : machines/robot/scripts/docker-stop.sh:3 et machines/robot/scripts/launch-ros-in-docker.sh:33

```
3|docker stop dadou-robot-container
33|exec ros2 launch didier_bringup robot_app.launch.py "$@"
```

Le service de machines/robot/docker/arm/docker-compose-arm.yml ne définit pas stop_signal. À l’inverse, la sono et la télécommande définissent SIGINT, avec un commentaire documentant un SIGTERM ignoré par leur ros2 launch en PID 1.

Déclenchement : docker stop, arrêt du service ou recréation du conteneur pendant un mouvement, si le launch du robot présente le comportement documenté pour les autres appareils.
Conséquence : la pile peut continuer à commander pendant le délai d’arrêt Docker, puis être tuée sans exécuter la remise au repos. La persistance éventuelle du PWM après cette mort dépend du pilote et de l’électronique, non fournis.
Correction minimale : appliquer stop_signal: SIGINT au conteneur robot et vérifier que l’arrêt atteint effectivement la remise à zéro des roues avant la terminaison.
Certitude : probable. L’incohérence est certaine ; le comportement de l’image robot n’a pas été reproduit.
## 3. Majeur — Une compilation échouée est acquittée, puis l’ancien programme peut démarrer

Emplacement principal : machines/robot/scripts/launch-ros-in-docker.sh:23–24

```
23| colcon build
24| rm -f "$CHANGE_FILE"
```

Même défaut dans :

machines/sono/scripts/launch-ros-in-docker.sh:14–15 ;

machines/telecommande/scripts/launch-ros-in-docker.sh:15–16 ;

machines/vision/scripts/launch-ros-in-docker.sh:17–18.

Déclenchement : une mise à jour pose la sentinelle ; colcon build échoue alors qu’un ancien install/setup.bash demeure utilisable.

Conséquence : la sentinelle est supprimée malgré l’échec, puis le script poursuit le sourcing et le lancement. Une ancienne version, ou un assemblage partiellement mis à jour, peut tourner sous le nouveau DEPLOY_SHA. La présence des noms de nœuds contrôlée par Ansible ne prouve pas la version exécutée.

Correction minimale : colcon build || exit $?, supprimer la sentinelle seulement après réussite, et refuser également un échec du sourcing de l’installation.

Certitude : certain.

## 4. Majeur — Le déploiement modifie les fichiers utilisés par la pile encore en marche

Emplacements : deploy/roles/synchronise/tasks/main.yml:107–108 et deploy/roles/conteneur/tasks/main.yml:124–126

```
107| src: "{{ donnees_dir }}/{{ item }}/"
108| dest: "{{ ros2_ws }}/src/{{ project_ros_dir }}/{{ item }}/"
124| path: "{{ ansible_env.HOME }}/{{ ros2_ws }}/{{ item }}"
125| state: absent
126| loop: [build, install]
```

La recréation du conteneur intervient seulement ensuite, ligne 155 du rôle conteneur.

Déclenchement : déploiement sur un robot actif ; les données et configurations bind-montées sont remplacées, puis install/ est éventuellement supprimé après changement d’image.
Conséquence : les processus existants peuvent lire des versions incompatibles entre elles ou perdre des ressources installées avant leur arrêt. Une édition effectuée après le contrôle initial du journal peut aussi être écrasée par le rsync. L’effet précis sur les roues dépend des lecteurs absents.
Correction minimale : arrêter la pile cible et ses écrivains avant les premières mutations, puis contrôler les éditions en attente, synchroniser et reconstruire. Ne redémarrer qu’après réussite.
Certitude : certain sur l’ordre des opérations et les montages vivants ; conséquence motrice à vérifier.
Défauts des preuves d’arrêt
## 5. Majeur — Le protocole matériel peut déclarer conforme un arrêt survenu plusieurs secondes après la panne

Emplacement : machines/robot/scripts/validate-cmdvel-protocol.sh:46

```
46|ecart = round((stops[0] - pwm[-1]).total_seconds() * 1000) if stops else -1
```

Cette valeur alimente notamment les verdicts C3b, C3c et C4.

Déclenchement : perte de liaison à
𝑡
=
0
t=0 ; des PWM continuent à être posés jusqu’à
𝑡
=
4,9
t=4,9 s ; arrêt à
𝑡
=
5
t=5 s.
Conséquence : le calcul rend 100 ms, pas 5 s. Le critère « moins d’une seconde » peut donc passer alors que la réaction à la panne est dangereusement tardive. Ce résultat a été reproduit sur des horodatages synthétiques.
Correction minimale : mesurer depuis l’instant de la coupure ou du signal effectivement envoyé, et contrôler toute la fenêtre suivante, notamment l’absence de reprise. Pour les coupures manuelles, ajouter une mesure synchronisée de cet instant : l’appui sur Entrée après le geste ne suffit pas.
Certitude : certain.
## 6. Majeur — Des consignes et vitesses NaN sont jugées nulles

Emplacements : machines/sim/bugs_verdicts.py:263,267

```
263| return abs(cmd[1]) > 1e-6 or abs(cmd[2]) > 1e-6
267| return abs(vitesse[1]) > V_NULLE_MS or abs(vitesse[2]) > W_NULLE_RADS
```
Déclenchement : cmd_vel ou les vitesses dérivées contiennent des NaN. Les comparaisons NaN > seuil valent faux.
Conséquence : roues_a_zero() peut rendre True avec des consignes et vitesses NaN, si les poses restent exploitables. Reproduit avec le code fourni : verdict « roues à zéro et immobile ».
Correction minimale : vérifier explicitement math.isfinite() sur les composantes utilisées avant toute comparaison. Une commande non finie doit faire échouer le contrôle ; une mesure non finie ne doit jamais produire un verdict vert.
Certitude : certain, reproduit. Cela concerne le banc ; le traitement des NaN par les moteurs reste inconnu.
## 7. Majeur — Un zéro tardif efface la consigne non nulle qui existait à l’échéance d’arrêt

Emplacement : machines/sim/bugs_verdicts.py:357

```
357| if avant and _non_nulle(avant[-1]) and not _entre(r.cmd, limite, jusqu):
```
Déclenchement : délai d’arrêt de 0,5 s ; dernière consigne non nulle à 0,4 s ; première consigne nulle à 1,5 s ; observation jusqu’à 2 s.
Conséquence : puisqu’un message existe après l’échéance, la condition ignore la dernière consigne antérieure. Avec des positions immobiles — par exemple des roues bloquées — roues_a_zero() rend True, sans preuve d’une consigne nulle à 0,5 s. Reproduit.
Correction minimale : reconstruire la valeur applicable à l’échéance à partir du dernier message antérieur, puis contrôler ses transitions. Un zéro reçu plus tard ne doit pas valider rétroactivement l’intervalle précédent.
Certitude : certain, reproduit.
## 8. Majeur — Une disparition des mesures peut valider les distances de sécurité

Emplacements : machines/sim/validate-corps-sur.sh:473,477

```
473| return min((d for _, d in self.distances_vraies(de, a, serie, rayon)), default=math.inf)
477| return max((math.hypot(x - p0[1], y - p0[2]) for t, x, y, _ in self.odom if t0 <= t <= a), default=0.0)
```

Les verdicts CS2b et CS2c acceptent respectivement les valeurs <= 0.15 et >= 0.30.

Déclenchement : l’odométrie a été reçue initialement, puis cesse pendant la fenêtre d’essai ; les commandes et les autres topics continuent.
Conséquence : aucune position dans la fenêtre devient « déplacement nul » ; aucune paire position/obstacle exploitable devient « distance infinie ». Les deux critères passent sans mesure.
Correction minimale : rendre une absence explicite et déclarer l’essai non mesurable ; exiger une couverture temporelle des mesures, pas seulement une valeur agrégée.
Certitude : certain.

Le même défaut de couverture existe dans machines/sim/bugs_verdicts.py:257 :

```
257| if len(poses) < 3 or poses[-1][0] < jusqu - TROU_MAX_S or poses[0][0] > depuis + TROU_MAX_S:
```

Seules les extrémités sont vérifiées. J’ai obtenu un verdict vert avec un trou intérieur de 1,4 s, une seule vitesse et aucune consigne enregistrée. La correction doit aussi borner les trous entre échantillons.

Concurrence, transactions et supervision
## 9. Majeur — Perdre la course au verrou de simulation n’arrête pas la fumée

Emplacement : machines/sim/fumee/banc.py:242–243

```
242| except FileExistsError:
243| return None # posé par quelqu'un dans la même seconde : le sien gagne
```

L’appelant, fumee/__main__.py:126–128, poursuit après ce retour.

Déclenchement : la fumée voit le verrou absent ; une séance synthétique le crée avant son open(..., "x"). Les deux programmes peuvent ensuite contrôler l’absence de conteneurs avant que l’autre ait lancé les siens.
Conséquence : la fumée continue sans posséder le verrou. Les deux programmes utilisent les mêmes noms de conteneurs ; la fumée peut recréer ou supprimer ceux de la séance concurrente. Sim.demarrer() se déclare propriétaire avant le up, et l’arrêt utilise docker rm -f.
Correction minimale : lever Refus sur FileExistsError, au lieu de retourner une valeur interprétée comme une continuation autorisée.
Certitude : certain sur l’entrelacement décrit.
## 10. Majeur — Un rapatriement refusé peut laisser des fichiers déjà modifiés

Emplacements : deploy/rapatrier_editions.py:182,214–216

```
182| _ecrire_octets(cible, octets)
214| originaux, rapatries, messages = reporter(lignes, pi_dir, data_dir)
215| if lancer is not None and lancer() != 0:
216| restaurer(originaux)
```
Déclenchement : le premier élément est écrit ; le deuxième provoque un Refus, par exemple parce que son dossier cible n’existe pas. Autre cas : le lancement de pytest lève une exception au lieu de rendre un code.
Conséquence : la restauration n’est jamais exécutée. Le premier fichier reste modifié alors que l’opération est annoncée refusée. Reproduit avec deux fichiers temporaires et le code fourni.
Correction minimale : rendre le registre des originaux accessible même si reporter() échoue, puis entourer le report et le lancement des tests d’un traitement d’échec qui restaure avant de propager l’exception.
Certitude : certain, reproduit.
## 11. Majeur — Le conteneur vision n’a pas de superviseur de redémarrage après crash

Emplacements : machines/vision/docker/arm/docker-compose-arm.yml:2 et deploy/templates/rpi/project.service:14–15

```
2| dadou-vision:
14|Type=oneshot
15|RemainAfterExit=yes
```

Le service Compose vision, relu en entier, ne contient aucune politique restart, contrairement au robot, à la sono et à la télécommande.

Déclenchement : le conteneur vision se termine après son démarrage réussi, par exemple après une erreur fatale du processus principal.
Conséquence : Docker le laisse arrêté ; systemd reste « actif » parce que son up -d s’est déjà terminé. La perception ne revient pas automatiquement. La réaction des consommateurs à cette perte n’est pas vérifiable ici.
Correction minimale : ajouter la politique de redémarrage prévue par le gabarit, restart: unless-stopped.
Certitude : certain. Cela ne résout pas la mort isolée d’un nœud si le conteneur reste vivant.
## 12. Majeur — Le script de démarrage renvoie un succès lorsque Docker échoue

Emplacement : deploy/templates/scripts/compose-up-pi.sh:29

```
29|sudo docker compose -f "$DOCKER_COMPOSE_FILE" up -d 2>&1 | sudo tee -a "$LOG_PATH/$DOCKER_LOG"
```
Déclenchement : Compose échoue — démon indisponible, configuration invalide, périphérique manquant — mais tee écrit correctement le journal.
Conséquence : sans pipefail, le pipeline renvoie le succès de tee. Le service systemd oneshot se déclare actif alors que le conteneur n’a pas démarré. Le pipeline de build ligne 25 masque également son échec et laisse poursuivre le lancement.
Correction minimale : activer pipefail, arrêter explicitement le script si le pipeline de build échoue, et laisser remonter le statut du pipeline up. Éviter un ajout aveugle de set -e : l’appel X11 facultatif du début échoue normalement sur certains hôtes sans écran.
Certitude : certain.
Sécurité informatique
## 13. Majeur — MediaMTX utilise un mot de passe public pour publier et lire tous les chemins autorisés

Emplacement : machines/vision/mediamtx/mediamtx.yml:21–23

```
21|- user: myuser
22| pass: password
23| ips: []
```

Les permissions suivantes autorisent publish, read et playback, sans restriction de chemin. Le script de démarrage utilise le réseau hôte.

Déclenchement : ce fichier est utilisé par un serveur MediaMTX accessible à un tiers.
Conséquence : les identifiants présents dans le dépôt permettent de lire les flux ou d’en publier sans posséder un secret privé. Je ne déduis pas que ces flux alimentent la conduite : ce raccordement n’est pas fourni.
Correction minimale : remplacer ces identifiants par un secret fourni au déploiement, changer le mot de passe de toute instance déjà déployée avec cette valeur, et limiter les permissions aux chemins nécessaires.
Certitude : certain sur les identifiants et permissions. L’exposition effective dépend du déploiement MediaMTX et du pare-feu, non établis par cette pièce.
Fichiers jugés sains dans le périmètre observable

Sans défaut fonctionnel identifié dans leur logique locale :

machines/sim/sono/entree.sh ;
machines/sim/telecommande/entree.sh ;
machines/sim/docker-compose.muet.yml ;
machines/robot/scripts/common/colors.sh ;
machines/robot/scripts/common/activate-i2c.sh ;
deploy/filter_plugins/cmdline.py, pour les options effectivement utilisées ici ;
deploy/templates/scripts/docker-stop.sh, pour la construction du nom et la propagation du résultat de Docker — pas pour garantir l’arrêt physique.

Les autres fichiers non cités ne sont pas pour autant déclarés exempts de défauts.

Ce que je n’ai pas pu juger
Arrêt réel des roues : code de wheels_node, pilote PWM, relais de puissance, éventuel watchdog matériel et câblage de l’arrêt d’urgence absents.
Chaîne de commande : implémentations de twist_deadman, wheels_bridge, configuration du mux et launchs absents. Impossible de conclure sur les commandes périmées, files d’attente, QoS, réarmement après redémarrage ou rejet des valeurs non finies en production.
Corps sûr : moteur, validation des réglages et géométrie réelle absents. Les cotes estimées, la portée du disque de pivot et les distances d’arrêt ne sont pas validables à partir du YAML seul.
Télécommande : logique d’armement, pilotes série/toucher et firmwares absents ; les tests fournis ne remplacent pas leur relecture.
Sécurité réseau effective : authentification du pont web, configuration DDS/SROS, filtrage réseau et images réellement déployées non fournis.
Exécution du banc : aucun essai ROS/Gazebo ni contrôle matériel. Les commentaires annonçant des tests « gravés » ou des mesures antérieures n’ont pas été considérés comme des preuves d’exécution.
