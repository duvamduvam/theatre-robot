"""Retour vidéo du pont web : dernière frame JPEG par flux et service MJPEG.

Sorti de web_bridge_node.py le 30/11 (lot L4c, dette D20 de la revue d'architecture n°2) sans
changer le comportement. Trois flux, tous en LECTURE SEULE : la caméra embarquée (/video), ce
que voit la perception (/perception) et Didier vu de l'extérieur (/exterior, sim seulement).
Le callback ROS (thread spin) admet puis encode ou garde la frame ; l'endpoint HTTP (thread
asyncio) la sert. Aucun import ROS ici : les messages ne sont lus que par leurs attributs.
"""

import asyncio
import io
import threading
import time

from aiohttp import web
from PIL import Image as PILImage

# Une frame vidéo plus vieille que ce délai = "flux tari" : l'endpoint /video
# répond 503 (l'UI affiche "pas de vidéo") au lieu de servir une image figée.
VIDEO_STALE_S = 2.0
# Vues de la tuile « Extérieur » (liste fermée de GET /exterior?vue=) -> topic de la caméra
# (dadou_robot_gz.urdf.xacro). « dos » suit le paramètre exterior_topic, qui active le tout.
# « public » est fixe et appartient au monde `nantes` (outils/monde_nantes/gen.py) : ailleurs, aucune image.
VUES_EXTERIEURES = {
    "dos": None,
    "face": "camera_face/image_raw",
    "visage": "camera_visage/image_raw",
    "gauche": "camera_gauche/image_raw",
    "droite": "camera_droite/image_raw",
    "large": "camera_large/image_raw",
    "dessus": "camera_dessus/image_raw",
    "public": "camera_public/image_raw",
}
# De trois quarts avant, dans son décor : de dos, on ne voit ni sa tête ni son jeu (David, 27/12).
VUE_PAR_DEFAUT = "large"
# Plafond des vues extérieures (sim seule), un peu au-dessus des 20 images/s de la caméra : à 20
# juste, la gigue ferait jeter une image sur deux. Les autres flux gardent video_fps.
EXTERIEUR_FPS_MAX = 25
ATTENTE_VUE_S = 4.0


class DerniereFrameJpeg:
    """Dernière frame JPEG d'un flux + horodatage monotone, sous lock (écrite
    par le callback ROS, lue par l'endpoint MJPEG). `admettre` est le throttle :
    à appeler AVANT tout encodage, pour ne rien encoder qui serait jeté."""

    def __init__(self, fps: int):
        self.intervalle_s = 1.0 / fps
        self._lock = threading.Lock()
        self._jpeg = None
        self._at_s = 0.0
        self._dernier_admis_s = 0.0

    def admettre(self, now_s: float) -> bool:
        if now_s - self._dernier_admis_s < self.intervalle_s:
            return False
        self._dernier_admis_s = now_s
        return True

    def poser(self, jpeg: bytes, now_s: float) -> None:
        with self._lock:
            self._jpeg = jpeg
            self._at_s = now_s

    def snapshot(self) -> tuple:
        with self._lock:
            return self._jpeg, self._at_s


def encoder_et_garder(flux: DerniereFrameJpeg, msg) -> None:
    """sensor_msgs/Image brut (caméra gz, vue extérieure) : throttle AVANT encodage -- le Pi
    ne doit pas encoder de JPEG pour des frames qui seront jetées (au plus video_fps/s)."""
    now = time.monotonic()
    if not flux.admettre(now):
        return  # frame excédentaire : jetée AVANT tout encodage
    jpeg = _encode_jpeg(msg)
    if jpeg is None:
        return
    flux.poser(jpeg, now)


def garder_jpeg(flux: DerniereFrameJpeg, msg) -> None:
    """sensor_msgs/CompressedImage DÉJÀ en JPEG (person_tracker du Pi vision) : stocké tel
    quel, aucun décodage ni ré-encodage."""
    if "jpeg" not in (msg.format or "").lower():
        return  # format inattendu : on ignore (l'UI affichera "pas de vidéo")
    now = time.monotonic()
    if flux.admettre(now):
        flux.poser(bytes(msg.data), now)


def _encode_jpeg(msg) -> bytes | None:
    """sensor_msgs/Image (rgb8 ou bgr8) -> bytes JPEG qualité 70, ou None si
    l'encodage échoue (encodage non géré, taille incohérente...) -- l'endpoint
    /video répond alors 503, l'UI affiche "pas de vidéo", rien ne plante.

    bgr8 : on s'appuie sur le décodeur brut de PIL avec le rawmode "BGR"
    (frombytes(..., "raw", "BGR")) -- il lit des octets ordonnés B,G,R dans une
    image RGB, c'est la voie la plus simple ET correcte (pas de recopie octet à
    octet). On suppose des lignes JOINTIVES (step == width*3), ce que fournit la
    caméra gz ; sinon la taille ne correspondrait pas et on renvoie None."""
    if msg.encoding == "rgb8":
        rawmode = "RGB"
    elif msg.encoding == "bgr8":
        rawmode = "BGR"
    else:
        return None
    if len(msg.data) < msg.width * msg.height * 3:
        return None
    try:
        img = PILImage.frombytes("RGB", (msg.width, msg.height),
                                 bytes(msg.data), "raw", rawmode)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=70)
        return buf.getvalue()
    except (ValueError, OSError):
        return None


async def _servir_mjpeg(request: web.Request, flux: DerniereFrameJpeg) -> web.StreamResponse:
    """Flux MJPEG (multipart/x-mixed-replace) de la dernière frame
    du flux donné, servi à la cadence du flux. Aucune frame fraîche (ou flux tari > VIDEO_STALE_S)
    -> 503, l'UI affiche "pas de vidéo". Chaque client a son propre rythme
    d'envoi ; l'encodage, lui, est mutualisé (fait une seule fois par frame dans
    le callback ROS, cf. encoder_et_garder). Partagé par /video, /perception et /exterior."""
    node = request.app["node"]
    interval = flux.intervalle_s

    jpeg, at_s = flux.snapshot()
    if jpeg is None or (time.monotonic() - at_s) > VIDEO_STALE_S:
        return web.Response(status=503, text="pas de vidéo")

    resp = web.StreamResponse(status=200, headers={
        "Content-Type": "multipart/x-mixed-replace; boundary=frame",
        "Cache-Control": "no-cache",
    })
    await resp.prepare(request)
    try:
        while True:
            jpeg, at_s = flux.snapshot()
            if jpeg is None or (time.monotonic() - at_s) > VIDEO_STALE_S:
                break  # flux tari : on ferme, le client réessaiera (bouton ⟳)
            await resp.write(
                b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
            await asyncio.sleep(interval)
    except (ConnectionResetError, asyncio.CancelledError):
        pass  # client parti en cours de flux : normal, rien à logger
    return resp


async def video_handler(request: web.Request) -> web.StreamResponse:
    """GET /video : caméra embarquée (Gazebo en sim, Pi vision sur le robot)."""
    return await _servir_mjpeg(request, request.app["node"].flux_camera)


async def perception_handler(request: web.Request) -> web.StreamResponse:
    """GET /perception : ce que voit la perception, LECTURE SEULE. 404 si le
    paramètre perception_topic est vide (flux désactivé)."""
    node = request.app["node"]
    if not node.perception_topic:
        return web.Response(status=404, text="flux perception désactivé")
    return await _servir_mjpeg(request, node.flux_perception)


async def exterior_handler(request: web.Request) -> web.StreamResponse:
    """GET /exterior : Didier vu de l'extérieur (SIM-ONLY), LECTURE SEULE. 404 si
    exterior_topic est vide (flux désactivé). `?vue=` (VUES_EXTERIEURES) choisit la caméra, pour TOUS les
    clients (le dernier gagne) ; sans `vue`, la caméra en cours est servie telle quelle."""
    node = request.app["node"]
    if not node.exterior_topic:
        return web.Response(status=404, text="flux extérieur désactivé")
    vue = request.query.get("vue")
    if vue is not None:
        if vue not in VUES_EXTERIEURES:
            return web.Response(status=400, text="vue inconnue ({})".format(", ".join(VUES_EXTERIEURES)))
        node.choisir_vue_exterieure(vue)
    # Une caméra tout juste choisie met environ 1 s à rendre : on attend sa première image, sinon
    # la page affiche « pas de vidéo » à chaque changement de vue (David, 28/12).
    fin = time.monotonic() + ATTENTE_VUE_S
    while node.flux_exterieur.snapshot()[0] is None and time.monotonic() < fin:
        await asyncio.sleep(0.05)
    return await _servir_mjpeg(request, node.flux_exterieur)


def ajouter_routes(app: web.Application) -> None:
    """Les trois endpoints vidéo du pont."""
    app.router.add_get("/video", video_handler)
    app.router.add_get("/perception", perception_handler)
    app.router.add_get("/exterior", exterior_handler)
