"""Application des messages clients du pont web : session (auth, hb, prise de main), STOP,
contenus (cmd), roues (drive, SIM-ONLY), tickets, données (data_edit, valider_roues, avis_bug).

Sorti de web_bridge_node.py le 05/12 (lot L5-7a, dette D11) sans rien changer : fonctions
déplacées telles quelles, STOP compris (_envoyer_stop, _handle_stop_all, _handle_scene_stop :
roues d'abord, puis les arrêts dans leur ordre). Aucun rclpy ici : chaque handler publie par
les méthodes du nœud (publish_cmd, publish_drive_zero, couper_pilote, on_drive_received, publier_brut). La
table de dispatch (_HANDLERS) reste dans le nœud : c'est lui qui câble type -> handler, et
le réarmement du corps sûr (message ROS Empty) y reste avec elle.
"""

import asyncio
import time

from didier_web.diffusion_ws import _send_json_safe
from didier_web.web_protocol import (TOPICS_SILENCIEUX, build_ack, build_err, build_hb_ack, scene_stop_commands,
                                     stop_all_commands)

# Raison de refus commune aux messages qui exigent l'écriture (cmd/drive/stop) :
# l'UI s'en sert telle quelle dans son journal d'erreurs.
ERR_LECTURE_SEULE = "écriture non détenue"


async def _handle_auth(node, app, client_id, ws, msg):
    if not node.sessions.authenticate(client_id, msg["token"], time.monotonic()):
        node.get_logger().warning("auth web refusée id={} (mauvais token)".format(client_id))
        await _send_json_safe(ws, build_err("token invalide"))
        return
    node.get_logger().info("auth web acceptée id={} writer={}".format(
        client_id, node.sessions.is_writer(client_id)))
    await _send_json_safe(ws, node.hello_message(client_id))


async def _handle_hb(node, app, client_id, ws, msg):
    node.sessions.heartbeat(client_id, time.monotonic())
    await _send_json_safe(ws, build_hb_ack(msg["t"]))


async def _handle_take_control(node, app, client_id, ws, msg):
    previous_writer = node.sessions.writer_id
    if not node.sessions.take_control(client_id, time.monotonic()):
        await _send_json_safe(ws, build_err("non authentifié"))
        return
    node.get_logger().info("prise de main écriture id={}".format(client_id))
    # Passation d'écriture = perte d'écriture pour l'ancien writer : on coupe
    # tout mouvement web en cours par prudence (cf. spec §3, "zéro immédiat").
    node.couper_pilote()
    await _send_json_safe(ws, node.hello_message(client_id))
    # L'ancien writer (autre onglet/opérateur) doit voir son bandeau repasser
    # en lecture seule sans attendre le prochain "state".
    if previous_writer and previous_writer != client_id and previous_writer in app["clients"]:
        await _send_json_safe(app["clients"][previous_writer], node.hello_readonly())


def _envoyer_stop(node, commands) -> list:
    """Roues d'abord (décision de David du 28/11) : le Twist nul en tout premier, puis
    `commands` dans leur ordre. Chaque envoi isolé : un envoi qui lève est journalisé et
    n'empêche pas les suivants. Rend les topics ratés (le Twist nul : `cmd_vel_web`), que l'ack
    porte à la page."""
    rates = []
    node.drive_flow.stop(time.monotonic())
    try:
        node.publish_drive_zero()
    except Exception as erreur:  # noqa: BLE001 — le STOP doit aller au bout
        node.get_logger().error("STOP : Twist nul impossible : {!r}".format(erreur))
        rates.append("cmd_vel_web")
    for topic, value in commands:
        try:
            node.publish_cmd(topic, value)
        except Exception as erreur:  # noqa: BLE001 — le STOP doit aller au bout
            node.get_logger().error("STOP : arrêt de {} impossible : {!r}".format(topic, erreur))
            rates.append(topic)
    return rates


async def _handle_stop_all(node, app, client_id, ws, msg):
    """STOP général de la régie (page `/`) : stop_all_commands, cf. sa docstring."""
    if not node.sessions.est_authentifie(client_id):     # jamais besoin de la main : une coupure réseau la fait perdre
        node.get_logger().warning("stop_all refusé (non authentifié) id={}".format(client_id))
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    rates = _envoyer_stop(node, stop_all_commands(node.rehearsal_enabled, node.whitelist))
    node.get_logger().info("STOP déclenché id={} ratés={}".format(client_id, rates))
    await _send_json_safe(ws, build_ack("stop_all", rates))


async def _handle_scene_stop(node, app, client_id, ws, msg):
    """Gros STOP du panneau « Jeu » de la page scène : scene_stop_commands, cf. sa docstring
    (pas un arrêt général : un GO console fait repartir Didier, règle S1)."""
    if not node.sessions.est_authentifie(client_id):
        node.get_logger().warning("scene_stop refusé (non authentifié) id={}".format(client_id))
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    rates = _envoyer_stop(node, scene_stop_commands(node.rehearsal_enabled))
    node.get_logger().info("STOP de la scène déclenché id={} ratés={}".format(client_id, rates))
    await _send_json_safe(ws, build_ack("scene_stop", rates))


async def _handle_cmd(node, app, client_id, ws, msg):
    if not node.sessions.is_writer(client_id):
        node.get_logger().warning("cmd web refusée (lecture seule) id={} topic={}".format(
            client_id, msg["topic"]))
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    node.publish_cmd(msg["topic"], msg["value"], msg["time"])
    if msg["topic"] in TOPICS_SILENCIEUX:
        return          # flot à 10 Hz (flèches du partenaire, T101) : ni journal ni accusé
    node.get_logger().info("cmd web id={} topic={} payload={!r}".format(
        client_id, msg["topic"], msg["value"]))
    await _send_json_safe(ws, build_ack(msg["topic"]))


async def _handle_drive(node, app, client_id, ws, msg):
    """Consigne de pilotage roues (SIM-ONLY). Refusée si non-writer (WARNING) ou
    si le pilotage est désactivé (err "pilotage désactivé"). PAS d'ack ni de log
    par message : 15 Hz de drive spammeraient le journal ET la WebSocket -- le
    node log seulement début/fin de salve (on_drive_received/publish_drive_zero),
    et l'UI affiche localement la consigne qu'elle envoie."""
    if not node.sessions.is_writer(client_id):
        node.get_logger().warning("drive web refusé (lecture seule) id={}".format(client_id))
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    if not node.drive_enabled:
        await _send_json_safe(ws, build_err("pilotage désactivé"))
        return
    node.on_drive_received(msg["x"], msg["z"], time.monotonic())


async def _handle_ticket(node, app, client_id, ws, msg):
    """Ticket de la page scène. Accepté SANS la main (lecture seule comprise) : il
    n'actionne rien. Refus d'une rafale et échec d'écriture répondent un err (le
    bouton flashe rouge) : un ticket perdu en silence serait pire que pas de bouton."""
    if not node.pare_rafale_tickets.admettre(time.monotonic()):
        await _send_json_safe(ws, build_err("ticket refusé : un autre vient d'être noté"))
        return
    try:
        chemin = await asyncio.to_thread(node.ecrire_ticket, msg["texte"])
    except OSError as e:
        node.get_logger().error("ticket NON écrit id={} : {}".format(client_id, e))
        await _send_json_safe(ws, build_err("ticket non écrit : {}".format(e)))
        return
    node.get_logger().info("ticket noté id={} : {}".format(client_id, chemin))
    await _send_json_safe(ws, build_ack("ticket"))


async def _handle_data_edit(node, app, client_id, ws, msg):
    """Retouche de données (L1d-3) : writer seul, publisher présent seulement si
    data_edit_enabled. L'ack dit « demande publiée », PAS « acceptée » : le verdict
    du robot arrive par le flux data_edit_result, corrélé par l'id. Journal : id,
    kind, nom -- jamais le contenu (même règle que data_edit_node)."""
    if not node.sessions.is_writer(client_id):
        node.get_logger().warning("data_edit refusé (lecture seule) id={}".format(client_id))
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    if node.data_edit_pub is None:
        await _send_json_safe(ws, build_err("édition des données désactivée (DATA_EDIT)"))
        return
    node.publier_brut(node.data_edit_pub, msg["brut"])
    node.get_logger().info("data_edit relayé client={} demande={} {} {}".format(
        client_id, msg["id"], msg["kind"], msg["name"]))
    await _send_json_safe(ws, build_ack("data_edit"))


async def _handle_demande_sim(node, app, client_id, ws, msg):
    """« Valider les roues pour le robot » (L1d-3) et avis sur un bug joué (B2 bis) : writer seul,
    domaine 43 seul (publisher absent ailleurs). Verdict par le flux validation_sim, même id."""
    quoi = msg["type"]
    if not node.sessions.is_writer(client_id):
        node.get_logger().warning("{} refusé (lecture seule) id={}".format(quoi, client_id))
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    if node.validation_demande_pub is None:
        await _send_json_safe(ws, build_err("{} : simulation seulement (domaine 43)".format(
            "avis sur un bug" if quoi == "avis_bug" else "validation des roues")))
        return
    node.publier_brut(node.validation_demande_pub, msg["brut"])
    node.get_logger().info("{} relayé client={} demande={} {}".format(
        quoi, client_id, msg["id"], msg["name"]))
    await _send_json_safe(ws, build_ack(quoi))
