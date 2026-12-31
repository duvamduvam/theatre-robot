"""Envoi vers les WebSockets du pont web : à un client, à tous, et le flux (thread spin -> asyncio).

Sorti de web_bridge_node.py le 05/12 (lot L5-7a, dette D11) sans rien changer : fonctions déplacées
telles quelles. Aucun rclpy ici : le nœud n'est vu qu'à travers `get_logger()` (journal d'un
message jeté). Le pourquoi de la file + consommateur unique est en tête de web_bridge_node.py.
"""

import asyncio

from aiohttp import web

# Profondeur de la file de flux (thread spin -> boucle asyncio). Une conversation
# produit quelques messages par minute : 256 ne sature que si la boucle asyncio
# est bloquée ; on jette alors (avec un WARNING) plutôt que de grossir sans fin.
FEED_QUEUE_MAX = 256
ENVOI_MAX_S = 1.0       # au-delà, le client ne lit plus : on le coupe


async def _send_json_safe(ws: web.WebSocketResponse, payload: dict) -> None:
    """Best-effort : un client qui a fermé sa socket entre-temps ne doit pas
    faire planter le diffuseur d'état ni un handler de commande."""
    if ws.closed:
        return
    try:
        await asyncio.wait_for(ws.send_json(payload), ENVOI_MAX_S)
    except ConnectionResetError:
        pass
    except asyncio.TimeoutError:
        # Il ne lit plus : le garder bloquerait la boucle d'état, qui porte « perte d'écriture -> Twist
        # nul ». Coupé net (sa page se reconnecte) ; ws.close() attendrait encore sa réponse.
        if ws._req is not None and ws._req.transport is not None:
            ws._req.transport.abort()


async def _broadcast(app: web.Application, payload: dict) -> None:
    # list() volontaire (pas une scorie) : chaque send est un point d'await où
    # un client peut se (dé)connecter et muter app["clients"] -- itérer le
    # dict vivant lèverait RuntimeError, on fige donc un instantané.
    for ws in list(app["clients"].values()):
        await _send_json_safe(ws, payload)


def _enqueue_feed(node, queue: asyncio.Queue, payload: dict) -> None:
    """Dépose un message de flux dans la file. Tourne DANS la boucle asyncio
    (appelé via call_soon_threadsafe) : la file n'est donc jamais touchée
    depuis deux threads. File pleine = boucle asyncio bloquée : on jette."""
    try:
        queue.put_nowait(payload)
    except asyncio.QueueFull:
        node.get_logger().warning("flux web saturé : message {} jeté".format(payload["topic"]))


def _make_feed_sink(node, loop: asyncio.AbstractEventLoop, queue: asyncio.Queue):
    """Puits thread-safe appelé par les callbacks d'abonnement (thread SPIN).
    PIÈGE : asyncio.Queue n'est PAS thread-safe -- put_nowait depuis le thread
    rclpy ne réveillerait pas la boucle (et corromprait la file). Seul
    loop.call_soon_threadsafe passe d'un thread à l'autre : il planifie
    _enqueue_feed dans la boucle ET la réveille, d'où une diffusion immédiate."""
    def _sink(payload: dict) -> None:
        try:
            loop.call_soon_threadsafe(_enqueue_feed, node, queue, payload)
        except RuntimeError:
            pass  # boucle déjà fermée (arrêt du process) : plus personne à servir
    return _sink


async def _feed_loop(app: web.Application, queue: asyncio.Queue) -> None:
    """Consommateur UNIQUE de la file de flux : diffuse chaque message à tous
    les clients, dans l'ordre d'arrivée. Une erreur d'envoi ne doit pas tuer la
    boucle (les répliques suivantes seraient perdues en silence) : loggée, puis
    on continue."""
    node = app["node"]
    while True:
        payload = await queue.get()
        try:
            await _broadcast(app, payload)
        except Exception as e:  # noqa: BLE001 -- la boucle de flux doit survivre
            node.get_logger().warning("diffusion du flux {} échouée : {}".format(
                payload["topic"], e))
