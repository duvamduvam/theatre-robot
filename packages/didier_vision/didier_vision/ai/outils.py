"""Les OUTILS de la bouche (lot S4-a, 08/12) — la forme B du banc S4-0, « tout passe par un outil ».

POURQUOI. Jusqu'à S4-a, Didier demandait un geste en écrivant une ligne de texte (`GESTE {…}`) que
du code essayait de lire, filtrait, relançait, rattrapait (ex-geste_dabord, raccord). Étude
docs/etudes/etude-s4-regisseur-bouche.md §3.3, tranchée par le banc S4-0 (§3.4) : à chaque
réponse, le LLM remplit exactement UN formulaire fermé — un GESTE de la liste du §4.1, ou `dire`
(la réplique, lue au fil de l'eau). Ce que cela garantit par construction, sans filtre :
- un tour de geste ne parle pas avant la réponse du corps (un geste et une réplique ne tiennent
  pas dans la même réponse) ;
- un seul geste par demande : la réponse qui suit la réponse du corps n'a que `dire` ;
- aucun texte parasite n'est dit : ce qui n'est pas dans `dire.texte` n'existe pas ;
- l'émotion est un champ de `dire` (le JSON de fin de réplique est parti).

CE MODULE (PUR, stdlib) : les schémas des outils (une seule source, traduite pour OpenRouter par
`vers_openai`), les consignes du prompt, la traduction d'un appel en demande du contrat chat_move
(`demande`), la lecture au fil de l'eau du texte de `dire` (`TexteEnFlux`), et l'historique au
format de l'API (`tronque`, `vers_api`, `vers_openai_messages`).

DESCRIPTIONS : étalonnées comme l'ex-MOVE_TEMPLATE (« un peu » = 1 m, « recule » n'est pas
avancer, une question n'est pas un ordre d'y aller) — banc S4-0, note ¹ : sans cet étalonnage,
« avance un peu » donnait 3 m. Et (même banc) « regarde le tabouret » donnait la table basse : un
objet absent de la liste ne se remplace pas, il se demande tel quel et le corps dit qu'il ne le
connaît pas (theatre_contrats.objets.garde_geste).
"""
from __future__ import annotations

import base64
import json
import math
import re
from dataclasses import dataclass
from typing import Optional
from didier_vision.textes import texte

# Visages de `dire` (ai_static : la liste du personnage ; performance : leur traduction).
EMOTIONS = ("happy", "love", "surprise", "neutral", "sad", "disgust", "anger")
DIRE = "dire"
SE_TAIRE = "se_taire"
GESTES = ("aller_voir", "faire_le_tour", "tourner_vers", "tourner", "avancer", "regarder",
          "s_arreter", "repartir")
# Côtés du regard (champ `cote` de la pause, lot S4-b) : le sélecteur, seul auteur du regard
# demandé, en fait l'angle (T100). « moi » (« regarde-moi ») = la personne qu'il voit.
REGARD_COTES = {"gauche": "gauche", "droite": "droite", "devant": "devant", "moi": "personne"}
# Côtés en degrés, + = GAUCHE (convention commune des gestes chiffrés, lot M2).
# « Un peu » = 30° (séance du 14/12 : « un peu à droite » tournait de 90°).
PIVOT_DEG = {"un_peu_gauche": 30, "un_peu_droite": -30, "gauche": 90, "droite": -90, "demi_tour": 180}
AVANCER_MAX_M = 5
# Littéraux du contrat theatre_contrats.chat_move, gravés des deux côtés (didier_core,
# test_rehearsal_contract.py) : la bouche n'importe pas le contrat pour écrire une demande.
ORIGINE_DAVID = "david"
ORIGINE_DIDIER = "didier"
PAUSE_CMD = "pause"
PAUSE_OBJET = "objet"
PAUSE_COTE = "cote"
# Numéro de demande (T105) : chaque demande de la bouche porte "n", unique même d'un démarrage à
# l'autre (T108 : il part de l'horloge en ms, ConversationEngine) ; les
# réponses la répètent telle quelle (appariement par égalité sans confusion entre deux demandes
# identiques successives).
NUMERO = "n"
# Champ de la réponse du sélecteur à une pause devenue pivot (T95) : le geste parti à sa place.
REPONSE_GESTE = "geste"
# Modes d'un tour (llm_stream.StreamingBrain.tour) : ce que la réponse 1 peut faire.
HUMAIN = "humain"        # David parle : un geste ou `dire`
SUITE = "suite"          # continuation d'une tâche (lot M4) : un geste ou `dire`, modèle « après le corps »
SPONTANE = "spontane"    # tour spontané du metteur en scène : `dire` seul (lot S1 : aucun mouvement)
MODES = (HUMAIN, SUITE, SPONTANE)

_OBJET = {"type": "string", "description": (
    texte("gestes", "nom-d-un-objet"))}


def _outil(nom, description, proprietes=None, requis=()):
    return {"name": nom, "description": description,
            "input_schema": {"type": "object", "properties": proprietes or {},
                             "required": list(requis), "additionalProperties": False}}


OUTILS_GESTES = [
    _outil("aller_voir", texte("gestes", "aller_voir"),
           {"objet": _OBJET}, ("objet",)),
    _outil("faire_le_tour", texte("gestes", "faire_le_tour"),
           {"objet": _OBJET, "sens": {"type": "string", "enum": ["gauche", "droite"]}},
           ("objet", "sens")),
    _outil("tourner_vers", texte("gestes", "tourner_vers"),
           {"objet": _OBJET}, ("objet",)),
    _outil("tourner", texte("gestes", "tourner"),
           {"cote": {"type": "string", "enum": list(PIVOT_DEG)},
            "degres": {"type": "number", "description": texte("gestes", "tourner-degres")}}, ("cote",)),
    _outil("avancer", texte("gestes", "avancer"),
           {"metres": {"type": "number"}}, ("metres",)),
    _outil("regarder", texte("gestes", "regarder"),
           {"cible": {"type": "string", "description": (
               texte("gestes", "regarder-cible"))}}, ("cible",)),
    _outil("s_arreter", texte("gestes", "s_arreter")),
    _outil("repartir", texte("gestes", "repartir")),
]


def outil_dire(regisseur: bool) -> dict:
    """L'outil de la réplique. `regisseur` : le champ `demande_au_regisseur` n'existe que si la
    réflexion est branchée (revue du 23/10, I5 : sans elle, Didier promettait une réponse qui ne
    venait jamais)."""
    proprietes = {
        "emotion": {"type": "string", "enum": list(EMOTIONS)},
        "texte": {"type": "string", "description": texte("gestes", "dire-texte")}}
    if regisseur:
        proprietes["demande_au_regisseur"] = {"type": "string", "description": (
            texte("gestes", "dire-demande"))}
    return _outil(DIRE, texte("gestes", "dire"), proprietes,
                  ("emotion", "texte"))


# Deviner à qui l'on parle (T202, etude-a-qui-on-parle.md), en deux temps. `se_taire` est offert aux SEULS
# tours où quelqu'un a parlé ; mais un modèle choisit l'outil AVANT d'y raisonner (mesuré le 27/12 : « c'est un
# ordre pour moi, donc je réponds »... et il se taisait). Son silence est donc vérifié par une question à part,
# hors personnage, qui raisonne puis tranche. Se trompe-t-il ? On corrige CES TEXTES (banc_t202.py), jamais une
# liste de mots dans le code.
OUTIL_SE_TAIRE = _outil(SE_TAIRE, texte("gestes", "se_taire"),
    {"a_qui": {"type": "string", "description": texte("gestes", "se_taire-a-qui")}},
    ("a_qui",))
VERDICT = "verdict"
JUGE_CONSIGNE = (
    texte("gestes", "juge-a-qui-on-parle"))
OUTIL_VERDICT = _outil(VERDICT, "Ton verdict.", {
    "qui_repond_ou_obeit": {"type": "string", "description": "en dix mots au plus : qui, et pourquoi"},
    "pour_didier": {"type": "boolean"}}, ("qui_repond_ou_obeit", "pour_didier"))

# Consigne de la forme B (banc S4-0, CONSIGNE_B mesurée), plus les deux lignes du corps qui
# vivaient dans l'ex-MOVE_TEMPLATE (itinéraire et caméra ; tâche à plusieurs gestes, lot M4). Rejeu
# du banc de cohérence en fin de S4-a : 2 promesses sur les 30 répliques jugées (les 30 autres tours
# sont des gestes muets), toutes deux « je le cherche toujours » (E7) en réponse 1 ; d'où « tu ne dis
# jamais que tu le fais » (on change ce qu'on donne au LLM). Relecture Fable (C2) : les questions
# (« qu'est-ce que tu vois ? ») rendaient tourner_vers 6 fois sur 6 ; d'où la ligne QUESTION.
CONSIGNE_OUTILS = "\n" + texte("gestes", "consigne") + "\n"
# Sans corps branché (vrai robot : pas de mouvement à la voix) : la voix seule.
CONSIGNE_PAROLE = "\n" + texte("parler", "sans-corps") + "\n"
# Secours en PAROLE SEULE (étude §3.5, banc S4-0 conclusion 3 : le secours OpenRouter ne passe pas
# les seuils des gestes) : la phrase gravée du refus « corps_indisponible », que Didier dit en
# personnage si on lui demande un geste.
PAROLE_SEULE = texte("parler", "corps-indisponible")
# Réponse qui suit la réponse du corps (Sonnet 5.5, qui refuse l'outil forcé) : le rappel du banc
# S4-0 (variante Bb), ajouté au dernier tour, jamais historisé.
RAPPEL_DIRE = texte("parler", "apres-le-geste")
# Résultat de `se_taire` : la marque « pas pour toi » de la phrase entendue dans l'historique (T202).
PAS_POUR_TOI = "Tu t'es tu : cette phrase n'était pas pour toi."
# Résultat de `dire` quand l'historique continue (l'API veut un résultat pour chaque outil).
DIT = "Dit."


# ----------------------------------------------------------------- événements d'une réponse

@dataclass(frozen=True)
class Dire:
    """Morceau de `dire.texte`, décodé, au fil de l'eau."""
    texte: str


@dataclass(frozen=True)
class DireFini:
    """`dire` complet : {"emotion", "texte", "demande_au_regisseur"?}."""
    entree: dict


@dataclass(frozen=True)
class Geste:
    """Un geste complet (nom de l'outil, entrée)."""
    nom: str
    entree: dict


# ----------------------------------------------------------------- appel -> contrat chat_move

@dataclass(frozen=True)
class Demande:
    """Un appel de geste traduit : `payload` (contrat chat_move) à publier, ou `refus` (réponse au
    contrat chat_move_reply, source « chat ») quand l'appel ne peut pas être une demande. (Depuis
    S4-b la bouche ne tourne plus la tête elle-même : le regard est une demande au sélecteur.)"""
    payload: Optional[dict] = None
    refus: Optional[dict] = None


def _refus(raison: str) -> Demande:
    return Demande(refus={"effect": "invalid", "reason": raison, "name": None, "source": "chat"})


def demande(nom: str, entree, origine: str) -> Demande:
    """Appel de geste -> demande du contrat chat_move. `origine` : celle du tour (ORIGINE_DAVID en
    tour humain et en continuation de sa tâche) ; `s_arreter` est toujours une proposition de
    Didier (ORIGINE_DIDIER : pas de verrou, lot S1). Les schémas sont stricts côté Anthropic ; une
    valeur hors du contrat devient un refus « invalid » que la bouche lit, jamais un geste deviné."""
    e = entree if isinstance(entree, dict) else {}
    objet = e.get("objet") if isinstance(e.get("objet"), str) else ""
    objet = objet.strip()
    if nom == "s_arreter":
        return Demande({"cmd": "stop", "origine": ORIGINE_DIDIER})
    if nom == "repartir":
        return Demande({"cmd": "go", "origine": origine})
    if nom in ("aller_voir", "tourner_vers"):
        return Demande({"cmd": nom, "objet": objet, "origine": origine}) if objet else _refus("illisible")
    if nom == "faire_le_tour":
        sens = e.get("sens") if e.get("sens") in ("gauche", "droite") else "gauche"
        return (Demande({"cmd": "tour_de", "objet": objet, "sens": sens, "origine": origine})
                if objet else _refus("illisible"))
    if nom == "tourner":
        angle, degres = PIVOT_DEG.get(e.get("cote")), e.get("degres")
        if angle is None:
            return _refus("illisible")
        if degres is not None and e["cote"] != "demi_tour":      # T287 : « 45 degrés » donnait 30
            if isinstance(degres, bool) or not isinstance(degres, (int, float)) or not math.isfinite(degres) or degres <= 0:
                return _refus("illisible")
            if degres > 180:
                return _refus("hors_bornes")
            angle = degres if angle > 0 else -degres
        return Demande({"cmd": "tourner", "angle_deg": angle, "origine": origine})
    if nom == "avancer":
        m = e.get("metres")
        if isinstance(m, bool) or not isinstance(m, (int, float)) or not math.isfinite(m):
            return _refus("illisible")
        if m <= 0:
            return _refus("recul")
        if m > AVANCER_MAX_M:
            return _refus("hors_bornes")
        return Demande({"cmd": "avancer", "metres": m, "origine": origine})
    if nom == "regarder":
        cible = e.get("cible").strip() if isinstance(e.get("cible"), str) else ""
        if cible.lower() in REGARD_COTES:
            return Demande({"cmd": PAUSE_CMD, "origine": origine, PAUSE_COTE: REGARD_COTES[cible.lower()]})
        return Demande({"cmd": PAUSE_CMD, "origine": origine, PAUSE_OBJET: cible}) if cible \
            else _refus("illisible")
    return _refus("illisible")


# ----------------------------------------------------------------- `dire.texte` au fil de l'eau

_DEBUT_TEXTE = re.compile(r'"texte"\s*:\s*"')
_ECHAPPES = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f"}


class TexteEnFlux:
    """Lit le champ "texte" d'un JSON d'outil reçu par morceaux (`eager_input_streaming`) et rend,
    à chaque morceau, ce qui s'y est ajouté, DÉCODÉ (échappements JSON compris). Un échappement
    coupé entre deux morceaux attend le suivant. Le reste du JSON n'est pas lu ici (l'entrée
    complète arrive à la fin du bloc)."""

    def __init__(self):
        self._brut = ""
        self._i: Optional[int] = None
        self._fini = False

    def feed(self, morceau: str) -> str:
        self._brut += morceau or ""
        if self._fini:
            return ""
        if self._i is None:
            m = _DEBUT_TEXTE.search(self._brut)
            if m is None:
                return ""
            self._i = m.end()
        s, i, sortie = self._brut, self._i, []
        while i < len(s):
            c = s[i]
            if c == '"':
                self._fini = True
                break
            if c != "\\":
                sortie.append(c)
                i += 1
                continue
            if i + 1 >= len(s):
                break
            e = s[i + 1]
            if e != "u":
                sortie.append(_ECHAPPES.get(e, e))
                i += 2
                continue
            if i + 6 > len(s):
                break
            code = int(s[i + 2:i + 6], 16)
            if 0xD800 <= code < 0xDC00:                     # paire de substitution
                if i + 12 > len(s):
                    break
                bas = int(s[i + 8:i + 12], 16)
                sortie.append(chr(0x10000 + ((code - 0xD800) << 10) + (bas - 0xDC00)))
                i += 12
                continue
            sortie.append(chr(code))
            i += 6
        self._i = i
        return "".join(sortie)


# ----------------------------------------------------------------- historique au format de l'API

def debut_de_tour(message) -> bool:
    """Un message qui OUVRE un tour : la parole de David (ou le texte d'un tour spontané ou d'une
    continuation), rangée en chaîne. Les résultats d'outil sont rangés en blocs."""
    return message.get("role") == "user" and isinstance(message.get("content"), str)


def tronque(historique: list, limite: int) -> list:
    """Les `limite` derniers messages, coupés à un DÉBUT DE TOUR : jamais un résultat d'outil sans
    son appel, jamais une réplique de Didier en tête (l'API veut un premier tour user)."""
    fin = list(historique)[-limite:] if limite > 0 else []
    while fin and not debut_de_tour(fin[0]):
        fin.pop(0)
    return fin


def _blocs(contenu) -> list:
    return [{"type": "text", "text": contenu}] if isinstance(contenu, str) else list(contenu)


def vers_api(messages: list) -> list:
    """Messages rangés (user/assistant, chaînes ou blocs) -> tours de l'API Messages : un outil resté
    sans résultat (`dire`, dont la réplique a été dite) reçoit le résultat DIT en tête du tour user
    qui suit ; deux tours du même rôle sont fusionnés (alternance exigée)."""
    sortie: list = []
    for m in messages:
        role, blocs = m["role"], _blocs(m["content"])
        if role == "user" and sortie and sortie[-1]["role"] == "assistant":
            dernier = sortie[-1]["content"][-1] if sortie[-1]["content"] else {}
            if dernier.get("type") == "tool_use" and not (blocs and blocs[0].get("type") == "tool_result"):
                blocs = [{"type": "tool_result", "tool_use_id": dernier["id"], "content": DIT}] + blocs
        if sortie and sortie[-1]["role"] == role:
            sortie[-1]["content"] = sortie[-1]["content"] + blocs
        else:
            sortie.append({"role": role, "content": blocs})
    return sortie


def vers_openai(outils: list) -> list:
    """Outils (format Anthropic, la source) -> format Chat Completions d'OpenRouter."""
    return [{"type": "function", "function": {"name": o["name"], "description": o["description"],
                                              "parameters": o["input_schema"]}} for o in outils]


def bloc_image(jpeg: bytes) -> dict:
    """Une image JPEG au format de l'API Messages."""
    return {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                        "data": base64.b64encode(jpeg).decode("ascii")}}


def vers_openai_messages(system, tours: list) -> list:
    """Tours de l'API Messages (vers_api) -> messages Chat Completions (secours OpenRouter).
    `system` : une chaîne, ou des blocs de texte (cache)."""
    sortie = [{"role": "system", "content": system}]
    for m in tours:
        textes = [b["text"] for b in m["content"] if b.get("type") == "text"]
        if m["role"] == "assistant":
            appels = [{"id": b["id"], "type": "function", "function": {
                "name": b["name"], "arguments": json.dumps(b["input"], ensure_ascii=False)}}
                for b in m["content"] if b.get("type") == "tool_use"]
            message = {"role": "assistant", "content": "\n".join(textes) or None}
            if appels:
                message["tool_calls"] = appels
            sortie.append(message)
            continue
        for b in m["content"]:
            if b.get("type") == "tool_result":
                sortie.append({"role": "tool", "tool_call_id": b["tool_use_id"],
                               "content": b["content"]})
        images = [{"type": "image_url", "image_url": {"url": f"data:{b['source']['media_type']};base64,{b['source']['data']}"}}
                  for b in m["content"] if b.get("type") == "image"]
        if textes or images:
            texte_ = "\n".join(textes)
            sortie.append({"role": "user", "content": images + [{"type": "text", "text": texte_}] * bool(texte_)
                           if images else texte_})
    return sortie
