"""Routes HTTP en LECTURE SEULE du pont web : GET /api/catalog, /api/data, /api/bugs-joues.

Sorties de web_bridge_node.py le 05/12 (lot L5-7a, dette D11) sans rien changer : fonctions
déplacées telles quelles. Aucun rclpy ici : le nœud (`request.app["node"]`) n'est lu que pour ses
dossiers (json_dir, data_dir) et son journal. Rien n'y publie ; build_app les branche.
Le disque se lit hors de la boucle (`to_thread`) : elle porte aussi le zéro de la conduite web.
"""
import asyncio

from aiohttp import web

from theatre_contrats import donnees
from didier_web import lecture_donnees
from didier_web.web_catalog import build_catalog


async def catalog_handler(request: web.Request) -> web.Response:
    node = request.app["node"]
    # CORS ouvert : la console est UNE page (souvent servie par le pont de la
    # sim sur le PC) qui peut viser un AUTRE pont via son sélecteur de cible --
    # le fetch du catalogue est alors cross-origin. Les WebSocket et <img>
    # n'y sont pas soumis ; seul ce fetch l'exige. Pas de donnée sensible ici
    # (liste de noms), l'écriture reste protégée par la session WS.
    return web.json_response(await asyncio.to_thread(build_catalog, node.json_dir),
                             headers={"Access-Control-Allow-Origin": "*"})


async def data_handler(request: web.Request) -> web.Response:
    """GET /api/data?kind=<kind>[&name=<nom>] (L1d-3) : LECTURE SEULE des données
    éditables, pour l'éditeur de la page scène. Sans name : liste triée des noms avec
    leurs états de porte sim ; avec name : {name, content, sha256}. Kind hors liste ou
    nom hors forme/absent = 404. Pas de CORS : la page scène reste sur son origine."""
    node = request.app["node"]
    kind = request.query.get("kind", "")
    if kind not in donnees.KINDS:
        return web.Response(status=404, text="kind inconnu")
    try:
        if "name" not in request.query:
            return web.json_response(await asyncio.to_thread(lecture_donnees.lister, node.data_dir, kind))
        element = await asyncio.to_thread(lecture_donnees.lire, node.data_dir, kind, request.query["name"])
    except (OSError, ValueError) as e:
        node.get_logger().warning("lecture /api/data {} : {}".format(kind, e))
        return web.Response(status=500, text="lecture impossible : {}".format(e))
    if element is None:
        return web.Response(status=404, text="absent ou nom hors forme")
    return web.json_response(element)


async def bugs_joues_handler(request: web.Request) -> web.Response:
    """GET /api/bugs-joues (lot I0) : la liste des bugs joués pour les boutons de la page scène.
    Relue à chaque appel (une retouche se voit au rechargement de la page)."""
    node = request.app["node"]
    try:
        return web.json_response(await asyncio.to_thread(lecture_donnees.bugs_joues, node.data_dir))
    except (OSError, ValueError) as e:
        node.get_logger().warning("lecture /api/bugs-joues : {}".format(e))
        return web.Response(status=500, text="lecture impossible : {}".format(e))
