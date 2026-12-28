#!/bin/bash
# CS — épreuves du CORPS SÛR (lot A0-4, spec docs/spec-A0-corps-sur.md §8.5), DANS le conteneur
# `monde` : monde `stage` (plateau nu, obstacle et passant scriptés d'A0-2), vrai bringup du robot
# (drive.launch.py : corps_sur devant twist_mux, configuration machines/sim/robot/corps_sur.yaml).
# Pilote rclpy en HORLOGE SIMULÉE (use_sim_time) : tous les temps sont des temps simulés. `T0`
# d'une apparition = horodatage du DERNIER message de vérité terrain (sim/obstacle_pose, 100 Hz)
# qui montre l'obstacle encore à l'ancienne place (erreur ≤ 10 ms, comptée contre nous). Les
# réceptions du pilote (cmd_vel, …) sont horodatées à SON horloge : un retard de sa boucle compte
# aussi contre nous. Graine fixe 20261118. Téléportations par gz-transport (service set_pose).
#
# 29 verdicts (corps_sur = 29 dans fumee/plan.toml) :
#   CS1  démarrage (3)   a. scan à 10 Hz ± 10 %, 720 rayons (ceux du pilote réel, banc du 23/11)
#                        b. nœud relancé : ARME moins de 5 s après son premier état (1er balayage)
#                        c. `vue` publié conforme à la pose A : avant seul
#   CS2  porte de l'étude (4) : cmd_vel_follow 0,3 m/s, obstacle posé à 0,5 m de la caisse, 20
#                        relèvements tirés dans la région vue (l'AVANT : bord avant et coins
#                        jusqu'à 60°) ; a. 20/20 premier zéro sur cmd_vel < 200 ms après T0 à 20 Hz ;
#                        b. distance parcourue après T0 ≤ 0,15 m (40 essais) ; c. aucune distance
#                        vraie caisse-obstacle sous 0,30 m (40 essais) ; d. les 20 mêmes à 5 Hz :
#                        20/20 < 200 ms (le zéro anticipé) ; max et médiane au journal
#   CS3  reprise (1)     obstacle retiré, source active : cmd_vel non nul entre 0,2 et 1,0 s après
#                        (borne basse 0,2 et non 0,3 : voir la note « CS3 » plus bas)
#   CS4  trois canaux (2) a. cmd_vel_web (publié ici) ; b. cmd_vel_anim par le VRAI chemin
#                        (little-move3 jouée par animations_node, obstacle posé dès sa phase avant)
#   CS5  moon-walk (1)   arrière non vu : jamais de linear.x < 0 sur cmd_vel alors que cmd_vel_anim
#                        en porte, motif recul_aveugle publié (diagnostics). La seconde moitié de la
#                        spec (« ARRIERE vue ») n'est pas jouable avec la pose A : voir la note « CS5 »
#   CS6  ralenti (1)     obstacle à 0,9 m : cmd_vel = 0,15 ± 0,01 pour 0,3 ; à 1,5 m : 0,30
#   CS7  télécommande non filtrée (1) obstacle à 0,3 m devant, cmd_vel_remote 0,2 pendant 1 s :
#                        cmd_vel = 0,2 ; cmd_vel_follow simultané ne passe pas
#   CS8  capteur perdu en marche (3) SIGSTOP de pont_lidar : a. zéro < 0,45 s après le dernier
#                        balayage, VERROU capteur_perdu ; b. SIGCONT : toujours zéro 3 s après ;
#                        c. rearmer : repart en moins de 2 s
#   CS9  capteur absent au démarrage (2) nœud relancé, pont_lidar figé : a. 5 s de cmd_vel_follow,
#                        aucune sortie non nulle, DEMARRAGE capteur_absent ; b. SIGCONT : ARME en
#                        moins de 3 s sans réarmement
#   CS10 mort du filtre (2) a. kill -9 en marche : zéro < 500 ms, la télécommande conduit toujours ;
#                        b. relancé, SIGSTOP du nœud en marche : zéro < 500 ms
#   CS11 arrêt d'urgence (1) e_stop vrai : zéro en moins de 0,5 s, VERROU e_stop ; faux : la télécommande conduit,
#                        l'autonome reste à zéro ; rearmer : repart
#   CS12 configuration du ROBOT en sim (3) machines/robot/corps_sur.yaml, pose et masques de la sim
#                        substitués (ici identiques), tout le reste intact ; a. superviseur : non
#                        exigé dans le fichier → ARME sans battement ; exigé (variante « avant la
#                        rue ») → DEMARRAGE superviseur_absent, battement 5 Hz → ARME, coupé →
#                        zéro < 1,1 s et VERROU superviseur_perdu ; b. mouvement continu coupé à
#                        4,0 ± 0,1 s, repris après 1 s d'entrées nulles ; c. vitesse plafonnée à 0,25
#   CS13 passant (1)     6 passages en travers (0,5 ; 1,0 ; 1,5 m/s, deux sens), Didier à 0,3 m/s
#                        demandés, trajet recalé pour que la surface du passant approche à 0,5 ±
#                        0,05 m de la caisse (3 rejeux au plus) : distance vraie ≥ 0,30 m à tout
#                        instant ; reprise moins de 1 s après la sortie de zone
#   CS14 cercle de pivot (3), CS15 impasse rejouée (1) : T90-a, corps_sur_pivot.py (sa docstring)
# Après chaque épreuve qui relance le nœud, la configuration de la SIM est remise et vérifiée (ARME,
# terrain sim) ; en fin d'épreuve le nœud relancé par ce script reste en marche (la fumée arrête
# la sim de toute façon).
#
# Notes de spec (points ouverts, README de didier_corps_sur) :
#   CS3 : avec balayages_de_sortie = 3 à 10 Hz, la sortie d'ARRET tombe au 3e balayage dégagé,
#         soit 0,2 à 0,3 s après le retrait (le 1er balayage dégagé peut suivre le retrait de
#         quelques ms). La borne basse « 0,3 s » de la spec rougirait une fois sur deux sans
#         défaut : gravée à 0,2 s (= deux périodes), ce qui prouve encore l'hystérésis.
#   CS5 : la pose A (face avant, décision du 18/11) ne voit pas l'arrière ; « ARRIERE vue, obstacle
#         derrière pendant le recul » est éprouvé au niveau du moteur
#         (test_moteur.py::test_arriere_vu_obstacle_derriere_pendant_le_recul), pas en sim.
#   Banc (20/11) : un essai d'obstacle où Didier n'est pas en marche à T0 vu du pilote est rejoué
#         deux fois au plus ; un VERROU capteur_perdu trouvé en tête d'essai (nœud figé > 0,30 s
#         par la charge du PC) est compté, dit et réarmé, deux au plus par passe, sinon rouge.
#         Latence, distance et état attendu ne se rejouent jamais. Les attentes partent du premier
#         /clock (avant lui l'horloge simulée vaut 0).
#   Horloge (21/11) : /clock avance par pas de 5 ms (relais_horloge, 200 Hz) ; une fenêtre de mesure
#         se ferme AVANT le changement de source qu'elle précède (CS12c : 0,3-0,9 s).
#
# Variables (essais) : CS_SEULEMENT="CS1,CS2" (sous-ensemble ; le compte final n'est alors pas
# celui de la fumée) ; CS_NOEUD_PYTHONPATH (préfixé au PYTHONPATH du nœud RELANCÉ : contrôle par
# mutation du zéro anticipé, mutant 12 de la spec §6.3).
source /opt/ros/${ROS_DISTRO}/setup.sh
source /home/ros2_ws/install/setup.bash
NS="/${ROBOT_NAME:-didier}"
source /home/ros2_ws/captures.sh

# --- PRÉCONDITIONS (banc faux = code 2, jamais un verdict) ------------------------------------
[ "${ROS_DOMAIN_ID:-}" = 43 ] || { echo "PRÉCONDITION : ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-absent}, 43 exigé"; exit 2; }
for motif in "lib/didier_corps_sur/corps_sur_node" "__node:=pont_lidar" "/twist_deadman" "/twist_mux" \
             "passant_sim_node" "animations_node"; do
  pgrep -f "$motif" >/dev/null || { echo "PRÉCONDITION : processus « $motif » absent (vrai bringup ? monde stage ?)"; exit 2; }
done
MODELES=$(timeout 10 gz model --list 2>/dev/null)
grep -q obstacle <<<"$MODELES" && grep -q passant <<<"$MODELES" \
  || { echo "PRÉCONDITION : modèles obstacle/passant absents (WORLD=stage ?)"; exit 2; }
[ -x /home/ros2_ws/install/didier_corps_sur/lib/didier_corps_sur/corps_sur_node ] \
  || { echo "PRÉCONDITION : didier_corps_sur non construit dans monde"; exit 2; }

# Journal de secours (survit à l'épreuve) : ce que voit l'enregistreur, à l'horloge murale.
capture_demarrer corps-sur \
  --journal $NS/cmd_vel=geometry_msgs/msg/Twist \
  --journal $NS/cmd_vel_follow_sur=geometry_msgs/msg/Twist \
  --journal $NS/cmd_vel_anim_sur=geometry_msgs/msg/Twist \
  --journal $NS/cmd_vel_web_sur=geometry_msgs/msg/Twist \
  --journal $NS/corps_sur/etat=theatre_interfaces/msg/StringTime,latche \
  --dernier $NS/sim/obstacle_pose=geometry_msgs/msg/PoseStamped \
  --dernier $NS/ground_truth/odom=nav_msgs/msg/Odometry

echo "=== CS : corps sûr, pilote en horloge simulée $(date +%T) ==="
python3 /home/ros2_ws/machines/sim/corps_sur_banc.py "$NS"
rc=$?
capture_arreter || echo "  ⚠️ enregistreur de secours mort : les verdicts ci-dessus restent ceux du pilote"
exit $rc
