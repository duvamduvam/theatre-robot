"""CS14 et CS15 de l'épreuve corps_sur (T90-a, étude docs/etudes/etude-t90-impasse-arret.md §9).

Appelé par validate-corps-sur.sh (`jouer(n, o)` : n = son Pilote, o = ses globales : verdict,
journal, faire, valeurs, pres, vers_robot, mesures, CAISSE, R_OBSTACLE, ZERO, Echec, CONF_SIM, CONF_ROBOT,
distance_caisse). Sorti du script pour le cliquet de taille (tests/architecture, seuil 1 000).

  CS14 cercle de pivot (3) : a. obstacle à 0,55 m devant, pivot pur demandé 3 s : cmd_vel angulaire
       entre 0,25 et 0,30, linéaire nul ; b. obstacle à 0,40 m (dans le cercle) : cmd_vel nul ;
       c. configuration du ROBOT (pivots fermés) : nul dans les deux cas.
  CS15 impasse de la table basse rejouée (1), sans voix : Didier avance sur l'obstacle jusqu'à
       l'arrêt du corps sûr, puis pivot pur demandé jusqu'au demi-tour : cap tourné de 180° ± 15°
       en moins de 25 s, distance vraie de l'obstacle au disque balayé (essieu + rayon_balayage)
       FINIE et jamais sous 0,05 m ; puis il avance et s'éloigne d'au moins 1 m. Le rejeu À LA VOIX
       (« approche-toi », « fais demi-tour ») est celui de la phase conversation de l'étude §9,
       pas écrit ici.
"""
import math
import time

import yaml


def jouer(n, o):
    faire, verdict, journal, valeurs, pres, vers_robot = o.faire, o.verdict, o.journal, o.valeurs, o.pres, o.vers_robot
    CAISSE, R_OBSTACLE, ZERO, Echec = o.CAISSE, o.R_OBSTACLE, o.ZERO, o.Echec
    CONF_SIM, CONF_ROBOT, distance_caisse, mesures = o.CONF_SIM, o.CONF_ROBOT, o.distance_caisse, o.mesures

    # ================================================================ CS14 cercle de pivot (T90-a)
    if faire("CS14"):
        print(f"--- CS14 cercle de pivot {time.strftime('%T')}", flush=True)

        def pivot_devant(d_surface, duree=3.0):
            """Didier replacé, obstacle pile devant à d_surface de la caisse, zone ARRET, puis pivot
            pur demandé (cmd_vel_follow ω = 0,5) pendant `duree` → cmd_vel reçus dans la fenêtre
            [0,5 s ; duree] (le premier balayage et le mux ont passé) ; vide si cmd_vel n'y est pas mesuré
            de bout en bout (T305 : une seule consigne nulle suffisait à « nul »)."""
            n.obstacle_loin()
            n.placer_didier()
            n.attendre(lambda: n.etat().get("etat") == "ARME", 4, "ARME")
            n.poser_obstacle(CAISSE.x_avant + d_surface + R_OBSTACLE, 0.0)
            n.attendre(lambda: n.etat().get("zone") == "ARRET", 2, f"zone ARRET (obstacle à {d_surface} m)")
            n.dormir(0.5)                 # trois balayages : le cercle a le temps de se juger
            t_p = n.t()
            n.source("cmd_vel_follow", 0.0, 0.5, 20.0)
            n.dormir(duree)
            n.silence()
            fenetre = [(v, w) for t, v, w in n.cmd if t_p + 0.5 <= t <= t_p + duree]
            mesure = mesures.cmd_mesure(n.cmd, t_p + 0.5, t_p + duree)
            n.obstacle_loin()
            return fenetre if mesure else []

        n.remettre_sim()
        a = pivot_devant(0.55)
        verdict(a and all(abs(v) < ZERO and 0.25 <= w <= 0.30 + 0.005 for v, w in a),
                f"CS14a obstacle à 0,55 m, pivot pur demandé 3 s : cmd_vel linéaire {valeurs(v for v, _ in a)}, "
                f"angulaire {valeurs(w for _, w in a)} ({len(a)} msgs ; attendu 0,25-0,30, linéaire nul)")
        b = pivot_devant(0.40)
        verdict(b and all(abs(v) < ZERO and abs(w) < ZERO for v, w in b),
                f"CS14b obstacle à 0,40 m (dans le cercle) : cmd_vel {valeurs(w for _, w in b)} ({len(b)} msgs, nul)")
        # c. le fichier du ROBOT (pose et masques de la sim substitués, comme CS12) : pivots fermés.
        with open(CONF_SIM, encoding="utf-8") as f:
            sim = yaml.safe_load(f)
        with open(CONF_ROBOT, encoding="utf-8") as f:
            robot = yaml.safe_load(f)
        for cle in ("x", "y", "lacet_rad", "masques_deg"):
            robot["lidar"][cle] = sim["lidar"][cle]
        conf_robot = "/tmp/cs14-robot.yaml"
        with open(conf_robot, "w", encoding="utf-8") as f:
            yaml.safe_dump(robot, f)
        journal(f"fichier du robot : angulaire_aveugle_autorise {robot['couverture']['angulaire_aveugle_autorise']}")
        n.relancer(conf_robot)
        c55, c40 = pivot_devant(0.55), pivot_devant(0.40)
        verdict(c55 and c40 and all(abs(v) < ZERO and abs(w) < ZERO for v, w in c55 + c40),
                f"CS14c configuration du robot : à 0,55 m cmd_vel {valeurs(w for _, w in c55)} ({len(c55)} msgs), "
                f"à 0,40 m {valeurs(w for _, w in c40)} ({len(c40)} msgs), nul les deux fois")
        n.relancer(CONF_SIM)
        n.remettre_sim()

    # ================================================================ CS15 impasse de la table basse
    if faire("CS15"):
        print(f"--- CS15 impasse de la table basse rejouée {time.strftime('%T')}", flush=True)

        def centre_vu(t):
            """Centre de l'obstacle dans le repère de Didier à l'instant t (vérité terrain)."""
            p, o = pres(n.odom, t), pres(n.obstacle, t)
            return vers_robot(p[1:], o[1], o[2])

        def marge_au_disque(de, a):
            """Plus petite distance vraie de la surface de l'obstacle au disque balayé par un pivot
            (centre l'essieu, rayon rayon_balayage) : le corps réel tient dans ce disque, pas le
            rectangle majorant, dont les coins arrière (0,78 m de l'essieu) ne sont pas la caisse."""
            res = []
            for t, x, y, lacet in n.odom:
                o = pres(n.obstacle, t)
                if de <= t <= a and o is not None and abs(o[0] - t) < 0.05:
                    cx, cy = vers_robot((x, y, lacet), o[1], o[2])
                    res.append((t, math.hypot(cx - CAISSE.x_essieu, cy) - R_OBSTACLE - CAISSE.rayon_balayage))
            return mesures.dmin(res, de, a)

        def tourne(de, a):
            """Rotation INTÉGRÉE (somme des Δlacet ramenés dans ]−π, π]) entre de et a."""
            lacets = [l for t, _, _, l in n.odom if de <= t <= a]
            return sum(math.atan2(math.sin(b - c), math.cos(b - c)) for c, b in zip(lacets, lacets[1:]))

        n.remettre_sim()
        n.obstacle_loin()
        n.placer_didier(-2.0, 0.0, 0.0)
        n.armer_zone_libre()
        n.poser_obstacle(CAISSE.x_avant + 1.5 + R_OBSTACLE, 0.0)
        # 1. Il avance sur la « table » jusqu'à ce que le corps sûr l'arrête (l'impasse du 06/12).
        n.source("cmd_vel_follow", 0.3, 0.0, 20.0)
        n.attendre(lambda: n.etat().get("zone") == "ARRET", 15, "arrêt du corps sûr devant l'obstacle")
        n.dormir(1.0)
        n.silence()
        n.dormir(0.5)
        cx, cy = centre_vu(n.t())
        d_arret = distance_caisse(CAISSE, cx, cy) - R_OBSTACLE
        journal(f"arrêté à {d_arret:.3f} m de l'obstacle (caisse), {math.hypot(cx - CAISSE.x_essieu, cy) - R_OBSTACLE:.3f} m "
                f"de l'essieu ; état {n.etat()}")
        # 2. Demi-tour sur place : pivot pur demandé jusqu'à 180° intégrés (25 s au plus).
        t_piv = n.t()
        n.source("cmd_vel_follow", 0.0, 0.6, 20.0)
        try:
            n.attendre(lambda: tourne(t_piv, n.t()) >= math.pi - 0.05, 25, "demi-tour")
        except Echec as ex:
            journal(f"CS15 : {ex}")
        n.silence()
        n.dormir(1.0)
        t_fin_piv = n.t()
        angle = math.degrees(tourne(t_piv, t_fin_piv))
        marge = marge_au_disque(t_piv, t_fin_piv)
        # 3. Il repart droit devant lui et s'éloigne.
        cx0, cy0 = centre_vu(t_fin_piv)
        n.source("cmd_vel_follow", 0.3, 0.0, 20.0)
        n.dormir(5.0)
        n.silence()
        n.dormir(0.5)
        cx1, cy1 = centre_vu(n.t())
        eloigne = math.hypot(cx1 - CAISSE.x_essieu, cy1) - math.hypot(cx0 - CAISSE.x_essieu, cy0)
        n.obstacle_loin()
        # math.isfinite : sans paires (pose, obstacle) sur toute la fenêtre, la marge vaut nan (revue Fable C3, T305).
        verdict(abs(angle - 180.0) <= 15.0 and math.isfinite(marge) and marge >= 0.05 and eloigne >= 1.0,
                f"CS15 impasse rejouée : arrêté à {d_arret:.2f} m, demi-tour {angle:.0f}° en {t_fin_piv - t_piv - 1.0:.1f} s "
                f"(180 ± 15), marge vraie au disque balayé {marge:.3f} m (≥ 0,05), puis éloigné de {eloigne:.2f} m (≥ 1)")
