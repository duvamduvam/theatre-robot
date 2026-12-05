"""Onglet « Audio » de la page scène (22/11, SIM-ONLY) : relais de la veille audio du banc PC.

Sorti de web_bridge_node.py le 05/12 (lot L5-7a, dette D11) sans rien changer : fonctions
déplacées telles quelles ; seule retouche, l'annotation `node: WebBridgeNode` de
_rouvrir_micro_apres_redetection est retirée (elle aurait fait importer le nœud, donc un cycle).
Aucun rclpy ici : le micro de la tête se rouvre par node.publish_cmd("chat", ...) ; hors
domaine 43 (node.audio_banc faux) la veille n'est jamais contactée.
"""

import asyncio
import time

import aiohttp
from aiohttp import web

from didier_web import panneau_audio
from didier_web.commandes_ws import ERR_LECTURE_SEULE
from didier_web.diffusion_ws import _send_json_safe
from didier_web.web_protocol import build_ack, build_err

# Onglet « Audio » (22/11) : la veille audio du banc PC (machines/sim/banc-vision/audio_veille.py)
# répond en local ; au-delà de ce délai elle est déclarée injoignable (la page le dit en rouge).
AUDIO_BANC_TIMEOUT_S = 0.8
AUDIO_BANC_ACTION_TIMEOUT_S = 12.0   # > délai du bip côté veille (10 s)
# Re-détection : `audio_banc.py choisir auto` essaie chaque casque (~8 s) et écoute chaque micro
# (2 s) ; le pont attend sa fin (sondage 1 s) au plus ce temps avant de rouvrir le micro.
AUDIO_BANC_REDETECTION_MAX_S = 200.0
AUDIO_BANC_SONDE_S = 1.0
# Parole OFF -> ON : le temps que le arecord de la tête meure avant d'en relancer un.
AUDIO_BANC_PAUSE_MICRO_S = 0.5


async def _veille_audio(app: web.Application, methode: str, chemin: str,
                        delai_s: float = AUDIO_BANC_TIMEOUT_S) -> dict | None:
    """Appel à la veille audio de l'hôte ; None si elle est injoignable ou répond mal."""
    node = app["node"]
    try:
        async with app["audio_http"].request(methode, node.audio_banc_url + chemin,
                                             timeout=aiohttp.ClientTimeout(total=delai_s)) as rep:
            corps = await rep.json(content_type=None)
            return corps if isinstance(corps, dict) else None
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
        return None


async def audio_handler(request: web.Request) -> web.Response:
    """GET /api/audio : le verdict de l'onglet « Audio » (panneau_audio.synthese). 404 hors
    simulation. Lecture seule : la page l'interroge ~4 fois/s, onglet ouvert."""
    node = request.app["node"]
    if not node.audio_banc:
        return web.Response(status=404, text="onglet audio : banc PC en simulation seulement")
    hote = await _veille_audio(request.app, "GET", "/etat")
    chat_state, entendu, age = node.tete_audio()
    return web.json_response(panneau_audio.synthese(hote, chat_state, entendu, age))


async def _rouvrir_micro_apres_redetection(node, app: web.Application) -> None:
    """Attend la fin de `choisir auto`, puis coupe et rouvre le micro de la tête (Parole OFF ->
    ON) : son arecord suivant relit asound.conf, sans redémarrer la tête (personnalité,
    conversation et vision gardées). Rien si la parole était coupée. Le drapeau
    redetection_en_cours est levé par le handler, baissé ici."""
    try:
        debut = time.monotonic()
        while time.monotonic() - debut < AUDIO_BANC_REDETECTION_MAX_S:
            await asyncio.sleep(AUDIO_BANC_SONDE_S)
            etat = await _veille_audio(app, "GET", "/etat")
            if etat is not None and not (etat.get("redetection") or {}).get("en_cours"):
                break
        else:
            node.get_logger().warning("re-détection audio : pas finie après {:.0f} s".format(
                AUDIO_BANC_REDETECTION_MAX_S))
            return
        chat_state, _entendu, _age = node.tete_audio()
        if not panneau_audio.faut_rouvrir_micro(chat_state):
            node.get_logger().info("re-détection audio finie ; micro non rouvert (parole {})".format(chat_state))
            return
        node.publish_cmd("chat", "off")
        await asyncio.sleep(AUDIO_BANC_PAUSE_MICRO_S)
        node.publish_cmd("chat", "on")
        node.get_logger().info("re-détection audio finie : micro de la tête rouvert (Parole OFF -> ON)")
    finally:
        node.redetection_en_cours = False


async def _handle_audio_banc(node, app, client_id, ws, msg):
    """« Tester le son » / « Re-détecter » : writer seul, simulation seule. Relayé dans une
    TÂCHE à part : la boucle de réception du writer ne doit jamais attendre la veille (le bip
    passe par `docker exec`, jusqu'à 10 s), sinon ses battements de cœur prendraient du retard
    et l'écriture serait libérée (WRITE_TIMEOUT_S = 3 s)."""
    if not node.sessions.is_writer(client_id):
        await _send_json_safe(ws, build_err(ERR_LECTURE_SEULE))
        return
    if not node.audio_banc:
        await _send_json_safe(ws, build_err("onglet audio : simulation seulement (domaine 43)"))
        return
    if msg["action"] == "redetecter":
        if node.redetection_en_cours:
            await _send_json_safe(ws, build_err("re-détection déjà en cours"))
            return
        node.redetection_en_cours = True   # levé ICI (synchrone) : un double clic est refusé
    tache = asyncio.ensure_future(_relayer_audio_banc(node, app, ws, msg["action"]))
    app["audio_taches"].add(tache)
    tache.add_done_callback(app["audio_taches"].discard)


async def _relayer_audio_banc(node, app, ws, action: str) -> None:
    """Relaie l'action à la veille ; ack = bip joué / re-détection lancée, err sinon. Le
    résultat détaillé arrive par /api/audio. Re-détection lancée : attend sa fin et rouvre
    le micro de la tête (_rouvrir_micro_apres_redetection baisse le drapeau)."""
    rep = await _veille_audio(app, "POST", "/" + action, delai_s=AUDIO_BANC_ACTION_TIMEOUT_S)
    if rep is None or not rep.get("ok"):
        if action == "redetecter":
            node.redetection_en_cours = False
        raison = (rep or {}).get("message") or "veille audio du banc injoignable"
        node.get_logger().warning("audio_banc {} refusé : {}".format(action, raison))
        await _send_json_safe(ws, build_err("audio : {}".format(raison)))
        return
    node.get_logger().info("audio_banc {} : {}".format(action, rep.get("message")))
    await _send_json_safe(ws, build_ack("audio_banc"))
    if action == "redetecter":
        await _rouvrir_micro_apres_redetection(node, app)


async def _audio_http_ctx(app: web.Application):
    """Client HTTP de la veille audio (une session pour toutes les requêtes, délai court)."""
    app["audio_http"] = aiohttp.ClientSession()
    app["audio_taches"] = set()
    yield
    for task in list(app["audio_taches"]):
        task.cancel()
    await app["audio_http"].close()
