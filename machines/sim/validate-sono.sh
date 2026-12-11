#!/bin/bash
# La sono de la sim (lot L3b, spec docs/spec-L3-gabarit-sono.md §4) — preuve REJOUABLE, sans aucun
# son (pilote `sim` : durées du manifeste), DANS le conteneur `monde` (domaine 43, réseau host :
# le pont web est sur 127.0.0.1:${WEB_PORT}). Audio d'épreuve : bugs-joues/begaiement.wav
# (2,16 s au manifeste — le pilote sim ne lit que le manifeste, l'épreuve passe sans medias).
#   SO1  sono/etat latché reçu en ≤ 10 s : v 1, sono, pilote sim, audio "", cut_voice false, refus null
#   SO2  au repos : ≥ 2 états en 6 s (battement de 2 s)
#   SO3  sono/audio ← begaiement.wav : en ≤ 2 s, valeur = ce chemin, duree_ms 2160, debut_ms non nul
#   SO4  fin de lecture : retour à "" entre 1,5 et 4 s après SO3
#   SO5  rejouer puis "stop" à 0,5 s : "" en ≤ 1 s
#   SO6  nexiste/pas.mp3 puis ../x.wav : audio_inconnu puis chemin_invalide, audio resté ""
#   SO7  sono/relais ← cut_voice : true en ≤ 1 s, puis false entre 0,3 et 1,5 s après
#   SO8  sono/relais ← klaxon : relais_inconnu, cut_voice resté false
#   SO9  diagnostics : un statut `sono` de niveau OK après un ordre accepté
#   SO10 WebSocket du pont, pendant une lecture : l'état reçu par la page porte le chemin ;
#        scene.html sert la tuile (id gravé `scene-appareils`)
#   SO11 client avec la main : ordre sono/audio -> l'état change ; client sans la main : même
#        ordre refusé, l'état ne change pas
#   SO12 WebSocket stop_all pendant une lecture : audio "" en ≤ 1 s
# rclpy seulement (jamais la CLI ros2, qui perd des messages sur ce PC). Ligne finale :
# « === SONO : N OK, K KO ». Sortie 0 = OK ; 1 = KO ; 2 = banc faux. Refus hors domaine 43.
source /opt/ros/${ROS_DISTRO}/setup.sh
source /home/ros2_ws/install/setup.bash
NS="/${ROBOT_NAME:-didier}"
export NS
export WEB="http://127.0.0.1:${WEB_PORT:-8765}"
[ "${ROS_DOMAIN_ID:-}" = 43 ] || { echo "REFUS : ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-absent}, ce script ne tourne qu'en simulation (43)"; exit 2; }

echo "=== sono sous $NS/ ($WEB) $(date +%T) ==="
python3 - <<'PY'
import asyncio, json, os, sys, threading, time
import aiohttp
import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from rclpy.qos import DurabilityPolicy, QoSProfile
from theatre_interfaces.msg import StringTime

NS, WEB = os.environ["NS"], os.environ["WEB"]
AUDIO = "bugs-joues/begaiement.wav"
ok = ko = 0
def verdict(bon, texte):
    global ok, ko
    print(("  ✅ " if bon else "  ❌ ") + texte, flush=True)
    ok, ko = (ok + 1, ko) if bon else (ok, ko + 1)

rclpy.init()
node = rclpy.create_node("validate_sono", namespace=NS)
verrou = threading.Lock()
etats, diags = [], []          # (horloge monotone, enveloppe) ; (horloge, niveau) du statut « sono »
def sur_etat(m):
    with verrou:
        etats.append((time.monotonic(), json.loads(m.msg)))
def sur_diag(m):
    for s in m.status:
        if s.name == "sono":
            with verrou:
                diags.append((time.monotonic(), s.level[0] if isinstance(s.level, bytes) else int(s.level)))
node.create_subscription(StringTime, "sono/etat", sur_etat,
                         QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL))
node.create_subscription(DiagnosticArray, "diagnostics", sur_diag, 10)
pub_audio = node.create_publisher(StringTime, "sono/audio", 10)
pub_relais = node.create_publisher(StringTime, "sono/relais", 10)
arret = threading.Event()
threading.Thread(target=lambda: [rclpy.spin_once(node, timeout_sec=0.05) for _ in iter(arret.is_set, True)],
                 daemon=True).start()

def organes(e):
    return {o["nom"]: o for o in e["organes"]}
def audio(e):
    return organes(e)["audio"]["valeur"]
def cut(e):
    return organes(e)["cut_voice"]["valeur"]
def dernier():
    with verrou:
        return etats[-1] if etats else (None, None)
def attendre(cond, delai, depuis=0.0):
    """Premier état reçu après `depuis` qui satisfait `cond`, en `delai` s ; sinon (None, dernier)."""
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        with verrou:
            for t, e in etats:
                if t >= depuis and cond(e):
                    return t, e
        time.sleep(0.02)
    return None, dernier()[1]
def publier(pub, texte):
    pub.publish(StringTime(msg=texte, time=0, anim=False))
    return time.monotonic()
def abonnes(pub, delai=10.0):
    fin = time.monotonic() + delai
    while time.monotonic() < fin and pub.get_subscription_count() < 1:
        time.sleep(0.1)
    return pub.get_subscription_count() >= 1

# SO1 — état latché
t, e = attendre(lambda e: True, 10.0)
if e is None:
    print("PRÉCONDITION : aucun %s/sono/etat en 10 s (service sono de la sim ?)" % NS, flush=True)
    sys.exit(2)
bon = (e["v"], e["appareil"], e["pilote"], audio(e), cut(e), e["refus"]) == (1, "sono", "sim", "", False, None)
verdict(bon, "SO1 état latché : v=%s %s pilote=%s audio=%r cut_voice=%s refus=%s"
        % (e["v"], e["appareil"], e["pilote"], audio(e), cut(e), e["refus"]))
if not (abonnes(pub_audio) and abonnes(pub_relais)):
    print("PRÉCONDITION : le nœud sono n'écoute pas sono/audio ou sono/relais", flush=True)
    sys.exit(2)

# SO2 — battement au repos
debut = time.monotonic(); time.sleep(6.0)
with verrou:
    n = sum(1 for t, _e in etats if t >= debut)
verdict(n >= 2, "SO2 au repos : %d états en 6 s (≥ 2)" % n)

# SO3 — jouer
t0 = publier(pub_audio, AUDIO)
t, e = attendre(lambda e: audio(e) == AUDIO, 2.0, t0)
o = organes(e)["audio"]
verdict(t is not None and o["duree_ms"] == 2160 and o["debut_ms"] is not None,
        "SO3 jouer : valeur=%r duree_ms=%s debut_ms=%s en %s s"
        % (o["valeur"], o["duree_ms"], o["debut_ms"], "%.2f" % (t - t0) if t else "—"))

# SO4 — fin de lecture
t, e = attendre(lambda e: audio(e) == "", 6.0, t0 + 0.1)
verdict(t is not None and 1.5 <= t - t0 <= 4.0, "SO4 fin de lecture : \"\" %s après SO3 (1,5-4 s)"
        % ("%.2f s" % (t - t0) if t else "jamais"))

# SO5 — rejouer puis stop à 0,5 s
t0 = publier(pub_audio, AUDIO)
attendre(lambda e: audio(e) == AUDIO, 2.0, t0)
time.sleep(max(0.0, t0 + 0.5 - time.monotonic()))
ts = publier(pub_audio, "stop")
t, e = attendre(lambda e: audio(e) == "", 1.0, ts)
verdict(t is not None, "SO5 stop à 0,5 s : \"\" %s" % ("en %.2f s" % (t - ts) if t else "pas en 1 s"))

# SO6 — refus de chemin
ts = publier(pub_audio, "nexiste/pas.mp3")
t1, e1 = attendre(lambda e: (e["refus"] or {}).get("code") == "audio_inconnu", 2.0, ts)
ts = publier(pub_audio, "../x.wav")
t2, e2 = attendre(lambda e: (e["refus"] or {}).get("code") == "chemin_invalide", 2.0, ts)
verdict(t1 is not None and t2 is not None and audio(e1) == "" and audio(e2) == "",
        "SO6 refus : %s puis %s, audio %r / %r" % ((e1["refus"] or {}).get("code"), (e2["refus"] or {}).get("code"),
                                                  audio(e1), audio(e2)))

# SO7 — impulsion
t0 = publier(pub_relais, "cut_voice")
t1, e1 = attendre(lambda e: cut(e) is True, 1.0, t0)
t2, e2 = attendre(lambda e: cut(e) is False, 3.0, t1 or t0)
verdict(t1 is not None and t2 is not None and 0.3 <= t2 - t1 <= 1.5,
        "SO7 impulsion : true %s, false %s après"
        % ("en %.2f s" % (t1 - t0) if t1 else "jamais", "%.2f s" % (t2 - t1) if (t1 and t2) else "—"))

# SO8 — relais inconnu
ts = publier(pub_relais, "klaxon")
t, e = attendre(lambda e: (e["refus"] or {}).get("code") == "relais_inconnu", 2.0, ts)
verdict(t is not None and cut(e) is False, "SO8 klaxon : %s, cut_voice=%s" % ((e["refus"] or {}).get("code"), cut(e)))

# SO9 — diagnostics OK après un ordre accepté (le refus de SO8 mettait WARN)
ts = publier(pub_audio, "stop")
fin = time.monotonic() + 4.0
niveau = None
while time.monotonic() < fin:
    with verrou:
        apres = [lv for t, lv in diags if t > ts]
    if apres:
        niveau = apres[-1]
        if niveau == 0:
            break
    time.sleep(0.1)
verdict(niveau == 0, "SO9 diagnostics : statut sono niveau %s après un ordre accepté (0 = OK)" % niveau)

# SO10-SO12 — par le pont web, comme la page scène
def etat_de_la_page(m):
    v = (m.get("topics") or {}).get("sono/etat")
    v = v.get("msg") if isinstance(v, dict) and "msg" in v else v
    return json.loads(v) if isinstance(v, str) else v

async def reponse(ws):
    while True:
        m = await asyncio.wait_for(ws.receive_json(), 20)
        if m["type"] in ("ack", "err"):
            return m

async def client(s):
    ws = await s.ws_connect(WEB + "/ws")
    await asyncio.wait_for(ws.receive_json(), 10)
    await ws.send_json({"type": "auth", "token": None})
    hello = await asyncio.wait_for(ws.receive_json(), 10)
    return ws, hello

async def battre(ws):
    while True:
        await ws.send_json({"type": "hb", "t": int(time.time() * 1000)})
        await asyncio.sleep(1)

async def main():
    async with aiohttp.ClientSession() as s:
        ws, hello = await client(s)
        hb = asyncio.ensure_future(battre(ws))
        if hello.get("writer") is not True:
            # Marque lue par la fumée (T115) : verdict « invalide », pas rouge.
            print("PRÉCONDITION : CLIENT WEB EXTÉRIEUR, le 1er client n'a pas la main (une page scène est ouverte ?)",
                  flush=True)
            sys.exit(2)
        # SO10 : l'audio dure 2,16 s et l'état part à la page toutes les 2 s : rejoué jusqu'à 3 fois.
        vu = None
        for _ in range(3):
            publier(pub_audio, AUDIO)
            fin = time.monotonic() + 2.0
            while time.monotonic() < fin and vu is None:
                try:
                    m = await asyncio.wait_for(ws.receive_json(), 0.5)
                except asyncio.TimeoutError:
                    continue
                if m.get("type") == "state":
                    e = etat_de_la_page(m)
                    if e and audio(e) == AUDIO:
                        vu = e
            if vu:
                break
        async with s.get(WEB + "/scene") as r:
            page = await r.text()
        verdict(vu is not None and 'id="scene-appareils"' in page,
                "SO10 page : état sono/etat reçu %s, tuile %s" % ("avec le chemin" if vu else "SANS le chemin",
                                                                  "servie" if 'id="scene-appareils"' in page else "ABSENTE"))
        publier(pub_audio, "stop")
        attendre(lambda e: audio(e) == "", 2.0, time.monotonic())

        # SO11 : la main, puis un lecteur
        ta = time.monotonic()
        await ws.send_json({"type": "cmd", "topic": "sono/audio", "value": AUDIO})
        r1 = await reponse(ws)
        t1, _e = attendre(lambda e: audio(e) == AUDIO, 2.0, ta)
        publier(pub_audio, "stop")
        attendre(lambda e: audio(e) == "", 2.0, time.monotonic())
        lecteur, _h = await client(s)
        tl = time.monotonic()
        await lecteur.send_json({"type": "cmd", "topic": "sono/audio", "value": AUDIO})
        r2 = await reponse(lecteur)
        t2, _e = attendre(lambda e: audio(e) == AUDIO, 1.5, tl)
        await lecteur.close()
        verdict(r1 == {"type": "ack", "topic": "sono/audio"} and t1 is not None
                and r2.get("type") == "err" and t2 is None,
                "SO11 la main : %s, état %s ; sans la main : %s, état %s"
                % (r1, "changé" if t1 else "inchangé", r2, "CHANGÉ" if t2 else "inchangé"))

        # SO12 : STOP pendant une lecture
        t0 = publier(pub_audio, AUDIO)
        attendre(lambda e: audio(e) == AUDIO, 2.0, t0)
        ts = time.monotonic()
        await ws.send_json({"type": "stop_all"})
        r = await reponse(ws)
        t, _e = attendre(lambda e: audio(e) == "", 1.0, ts)
        # PR #67 (28/11) : l'ack du STOP porte `rates`, les envois ratés (vide = tout est parti).
        verdict(r == {"type": "ack", "topic": "stop_all", "rates": []} and t is not None,
                "SO12 stop_all : %s, audio \"\" %s" % (r, "en %.2f s" % (t - ts) if t else "pas en 1 s"))
        hb.cancel()
        await ws.close()

try:
    asyncio.run(main())
finally:
    arret.set()
    time.sleep(0.3)
    node.destroy_node()
    rclpy.shutdown()
print("=== SONO : %d OK, %d KO %s ===" % (ok, ko, time.strftime("%H:%M:%S")), flush=True)
sys.exit(0 if ko == 0 else 1)
PY
