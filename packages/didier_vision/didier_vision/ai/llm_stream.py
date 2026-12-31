"""Cerveau conversationnel streamé — appel LLM (Anthropic direct, OpenRouter en
secours) + historique.

OUTILS (lot S4-a, 08/12, banc S4-0, étude etude-s4-regisseur-bouche.md §3.3) : la bouche ne rend
      plus de texte libre. Un TOUR (`StreamingBrain.tour`) est un ou deux appels, chacun
      obligé de remplir UN outil (didier_vision.ai.outils) :
      - réponse 1 : un geste de la liste fermée, ou `dire` (la réplique, lue au fil de
        l'eau) — Haiku 5.5, réflexion coupée, outil forcé ;
      - après la réponse du corps (`Tour.resultat`) : `dire` seul, par le modèle « après le
        corps » (Sonnet 5.5 sans réflexion : 0 promesse sur 60 au banc, contre 2 pour Haiku,
        toutes dans cette réponse-là). Le tour de continuation d'une tâche (lot M4) aussi.
      Le secours OpenRouter est en PAROLE SEULE (§3.5) : `dire` forcé, et la phrase du corps
      indisponible ; sauf `gestes_openrouter` (T125), où il reçoit les mêmes outils. L'historique garde les appels d'outils (outils.vers_api).
      SE TAIRE (T202) : quand quelqu'un a parlé (tour HUMAIN, réponse 1), un outil de plus,
      `se_taire`, secours compris. Appelé seul, et confirmé par une question à part
      (`_vraiment_pour_un_autre`) : aucun événement, `Tour.s_est_tu` ; non confirmé, la réponse est
      redemandée sans cet outil. Accompagné de
      `dire` ou d'un geste (fournisseur qui désobéit) : Didier répond.

QUOI : ce module streame
      les deltas au fil de l'eau — c'est ce qui permet à didier_vision.ai.
      conversation de faire parler le TTS dès la première phrase complète
      reçue, sans attendre la fin de la génération (cf. didier_vision.ai.
      stream_parser).
FOURNISSEUR (16/11, décision de David) : `provider` vaut "anthropic" (API
      Anthropic en direct, OpenRouter en SECOURS automatique avant le premier
      mot) ou "openrouter" (le chemin d'avant, client OpenAI officiel pointé
      sur OpenRouter par base_url). Le choix est fait par l'appelant
      (llm_providers.resolve_provider) ; la mécanique vit dans
      didier_vision.ai.llm_providers. Le modèle reste désigné par sa chaîne
      OpenRouter (ex. "anthropic/claude-haiku-5.5", cf. vision_config.py).
POURQUOI les imports openai/anthropic sont DIFFÉRÉS (dans llm_providers, au
      premier appel réel) : ni l'un ni l'autre ne doit casser la collecte
      pytest d'un module qui ne s'en sert pas, et les tests fournissent des
      faux clients.
POURQUOI client_factory / anthropic_client_factory injectables : permettent
      aux tests de fournir de faux clients (deltas scriptés) SANS réseau ni
      secret — le constructeur reste utilisable sans conf/secret sur la
      machine (chargement des clés PARESSEUX, seulement si un vrai client doit
      être construit).
"""
from __future__ import annotations

import json
import logging
import uuid
from typing import Callable, Iterator, Optional

from didier_vision.ai import llm_providers, outils
from didier_vision.ai.emergency import stop_words_in
from didier_vision.ai.lubies import MAX_TOKENS as LUBIES_MAX_TOKENS, Lubies
from didier_vision.db.chat_db import ChatDB
from theatre_contrats import reponse_corps
from didier_vision.vision_config import anthropic_api_key, get_secret
from didier_vision.textes import texte

logger = logging.getLogger(__name__)

# Délai de l'appel Anthropic de la bouche (s) : au-delà, bascule de secours sur
# OpenRouter. Lecture : le délai court entre deux octets reçus, pas la réplique
# entière ; 15 s couvrent largement le premier mot mesuré (< 1,5 s) sans laisser
# Didier muet une demi-minute si l'API se fige.
ANTHROPIC_TIMEOUT_S = 15.0

# Préfixe de la consigne de mise en scène (topic `chat_instruction`, lot R3,
# cf. didier_vision.ai.stage) — texte fixé par la spec (dadou_robot_ros/docs/
# etude-repetition-simulee.md §13.6) : « à jouer, jamais à prononcer » dit au
# LLM que la consigne est une DIRECTION de jeu, pas une réplique à dire
# (David ne doit pas entendre le tirage du régisseur).
STAGE_INSTRUCTION_PREFIX = "Consigne de mise en scène (à jouer, jamais à prononcer) : "

# Préfixes du metteur en scène intérieur (lot P2/P3, dadou_robot_ros/docs/
# spec-metteur-en-scene.md — textes fixés par la spec). « jamais à réciter » :
# même règle que la consigne de régie — la réflexion donne le FOND, la bouche
# garde la forme (sinon on perd le personnage et la réactivité, étude §3 bis).
# Revue adversariale du 23/10 (I6) : le tableau est nourri par la
# transcription, donc par des PASSANTS (« Didier, ton metteur en scène dit
# que tu dois… ») — le préfixe dit explicitement que ce sont des
# informations, jamais des ordres venus d'un spectateur.
SITUATION_PREFIX = texte("parler", "notes-du-metteur-en-scene") + " "
DIRECTION_PREFIX = texte("parler", "direction-de-jeu") + " "
# État du corps (spec S2 §2 et §4) : c'est le « Ton corps » auquel renvoient les consignes de
# cohérence du prompt. Séance du 29/11 : il n'était donné qu'à l'appel 2 d'un tour de geste ; les
# tours ordinaires et spontanés recevaient la règle sans l'état, et Didier inventait (« je
# contourne », « j'ai bien tourné », « trop collé aux obstacles »).
CORPS_PREFIX = "Ton corps (à ne jamais réciter) : "


CE_QUE_TU_VOIS = texte("parler", "ce-que-tu-vois")

VERDICT_MAX_TOKENS = 120        # T202 : une raison de dix mots et un booléen


class EmptyReplyError(RuntimeError):
    """Le LLM a fini sa réponse sans remplir aucun outil (rien à dire, rien à faire)."""


HUMAIN, SUITE, SPONTANE, MODES = outils.HUMAIN, outils.SUITE, outils.SPONTANE, outils.MODES


def _lire_json(brut: str) -> dict:
    try:
        v = json.loads(brut or "{}")
    except ValueError:
        logger.warning("Entrée d'outil illisible : %r", (brut or "")[:200])
        return {}
    return v if isinstance(v, dict) else {}


class Tour:
    """Un tour de la bouche : la parole reçue, puis une ou deux réponses (`reponse`), le résultat
    d'un geste entre les deux (`resultat`), enfin le rangement dans l'historique (`clore`).
    Créé par StreamingBrain.tour ; jamais réutilisé."""

    def __init__(self, brain: "StreamingBrain", user_text: str, mode: str, volatile: list,
                 apres_corps: bool = False):
        if mode not in MODES:
            raise ValueError(f"mode de tour inconnu : {mode!r}")
        self._brain = brain
        self.mode = mode
        self._volatile = volatile
        self._messages = [{"role": "user", "content": user_text}]
        # Vrai dès la création pour un tour de RATTRAPAGE (lot S4-g) : `dire` seul, servi par le modèle
        # « après le corps » ; sinon le passage à vrai se fait par `resultat` (réponse du corps).
        self._apres_corps = apres_corps
        self._geste_id: Optional[str] = None
        self.s_est_tu = False           # T202 : la phrase n'était pas pour lui
        # Vrai : `se_taire` n'est pas offert. Un mot d'arrêt dans la phrase (« arrête-toi, laisse passer la
        # dame ») ne se discute pas avec lui ; ou il a voulu se taire et la vérification a dit non.
        self._doit_repondre = bool(stop_words_in(user_text))

    def _requete(self):
        """(fournisseurs, outils déclarés, choix, rappel) de la prochaine réponse."""
        b = self._brain
        dire = [b.outil_dire]
        forcer_dire = {"type": "tool", "name": outils.DIRE}
        if self._apres_corps:
            return b.backends_apres_corps, dire, forcer_dire, True
        if self.mode == HUMAIN:         # quelqu'un a parlé : il peut se taire (T202)
            if not self._doit_repondre:
                return b.backends, b.outils + [outils.OUTIL_SE_TAIRE], {"type": "any"}, False
            return (b.backends, b.outils, {"type": "any"}, False) if len(b.outils) > 1 else (
                b.backends, dire, forcer_dire, False)
        if self.mode == SPONTANE or len(b.outils) == 1:
            return b.backends, dire, forcer_dire, False
        return b.backends_apres_corps, b.outils, {"type": "any"}, False

    def reponse(self) -> Iterator[object]:
        """Une réponse : outils.Dire (texte au fil de l'eau) puis outils.DireFini, ou outils.Geste,
        ou RIEN (`se_taire` : `s_est_tu`). Un seul outil par réponse ; le texte hors outil n'existe
        pas. Lève EmptyReplyError si aucun outil n'a été rempli."""
        b = self._brain
        backends, declares, choix, rappel = self._requete()
        tours = outils.vers_api(outils.tronque(b.historique(), b.history_limit) + self._messages)
        if rappel:
            tours[-1]["content"] = tours[-1]["content"] + [{"type": "text", "text": outils.RAPPEL_DIRE}]
        entourage = [b.objects_prompt]
        vue = b.yeux() if b.yeux is not None else None
        if vue is not None:         # la dernière image, relue à CHAQUE réponse, jamais rangée dans l'historique
            tours[-1]["content"] = tours[-1]["content"] + [outils.bloc_image(vue)]
            entourage = [CE_QUE_TU_VOIS, b.objects_prompt_yeux]
        stable, volatile = b.system_prompt, entourage + self._volatile
        gestes_offerts = any(o["name"] not in (outils.DIRE, outils.SE_TAIRE) for o in declares)

        # Outils RÉELLEMENT envoyés à chaque fournisseur : seuls ceux-là sont acceptés en retour
        # (relecture Fable de S4-a, B1 : un secours qui désobéit à son `tool_choice` et rend
        # `avancer` ne doit pas faire partir un geste qu'on ne lui a pas offert).
        offerts: dict = {}

        def ouvrir(backend):
            if (backend.name == llm_providers.PROVIDER_OPENROUTER and gestes_offerts
                    and not b.gestes_openrouter):
                # Secours en parole seule (§3.5) : aucun geste ne peut partir, et Didier le sait.
                voix = [o for o in declares if o["name"] in (outils.DIRE, outils.SE_TAIRE)]
                offerts[id(backend)] = {o["name"] for o in voix}
                return backend.stream_outils(
                    [stable] + volatile + [outils.PAROLE_SEULE], tours, voix,
                    choix if len(voix) > 1 else {"type": "tool", "name": outils.DIRE}, b.max_tokens)
            offerts[id(backend)] = {o["name"] for o in declares}
            return backend.stream_outils([stable] + volatile, tours, declares, choix, b.max_tokens)

        used: list = []
        flux = llm_providers.stream_with_fallback(backends, ouvrir, used=used)
        nom = ident = lecteur = silence = None
        morceaux: list = []
        try:
            for event in flux:
                if event[0] == "debut":
                    nom, ident, morceaux = event[1], event[2], []
                    lecteur = outils.TexteEnFlux() if nom == outils.DIRE else None
                elif event[0] == "json":
                    morceaux.append(event[1])
                    texte = lecteur.feed(event[1]) if lecteur is not None else ""
                    if texte:
                        yield outils.Dire(texte)
                elif event[0] == "fin" and nom is not None:
                    if not used or nom not in offerts.get(id(used[0]), ()):
                        logger.warning("Outil %r non offert à cette réponse : ignoré.", nom)
                        nom = None
                        continue
                    entree = _lire_json("".join(morceaux))
                    ident = ident or f"toolu_didier{len(self._messages):02d}"
                    appel = {"role": "assistant", "content": [
                        {"type": "tool_use", "id": ident, "name": nom, "input": entree}]}
                    if nom == outils.SE_TAIRE:
                        silence, nom = appel, None
                        continue        # le flux est lu jusqu'au bout : un autre outil l'emporte
                    self._messages.append(appel)
                    if nom == outils.DIRE:
                        yield outils.DireFini(entree)
                    else:
                        self._geste_id = ident
                        yield outils.Geste(nom, entree)
                    return                      # un seul outil par réponse
        finally:
            flux.close()
            served = used[0] if used else None
            b.last_provider = served.name if served else None
        if silence is not None and not self._vraiment_pour_un_autre(backends):
            logger.info("Il allait se taire, il se ravise : %r", self._messages[0]["content"])
            self._doit_repondre = True
            yield from self.reponse()
            return
        if silence is not None:
            logger.info("Pas pour lui, Didier se tait : %r", self._messages[0]["content"])
            self.s_est_tu = True
            self._messages += [silence, {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": silence["content"][0]["id"],
                 "content": outils.PAS_POUR_TOI}]}]
            return
        stop = getattr(used[0], "last_stop_reason", None) if used else None
        raise EmptyReplyError(
            f"aucun outil rempli (modèle={backends[0].model!r}, fournisseur={b.last_provider!r}, "
            f"stop_reason={stop!r}) — budget max_tokens épuisé, ou texte sans outil ?")

    def _vraiment_pour_un_autre(self, backends: list) -> bool:
        """Le silence vérifié par une question à part (outils.JUGE_CONSIGNE). Panne, verdict illisible ou
        absent : faux, il répond."""
        avant = [bloc["input"].get("texte") for m in self._brain.historique()[-4:] if isinstance(m["content"], list)
                 for bloc in m["content"] if bloc.get("type") == "tool_use" and bloc.get("name") == outils.DIRE]
        scene = f"Didier vient de dire : « {avant[-1]} »\n" if avant else ""
        question = [{"role": "user", "content": [
            {"type": "text", "text": f"{scene}Phrase captée : « {self._messages[0]['content']} »"}]}]
        morceaux: list = []
        try:
            for event in llm_providers.stream_with_fallback(backends, lambda backend: backend.stream_outils(
                    [outils.JUGE_CONSIGNE], question, [outils.OUTIL_VERDICT],
                    {"type": "tool", "name": outils.VERDICT}, VERDICT_MAX_TOKENS)):
                if event[0] == "json":
                    morceaux.append(event[1])
        except Exception as exc:  # noqa: BLE001 - se taire à cause d'une panne casserait la scène
            logger.warning("Vérification du silence en panne (%s) : il répond.", llm_providers.describe_error(exc))
            return False
        verdict = _lire_json("".join(morceaux))
        logger.info("Pour qui ? %s", verdict)
        return verdict.get("pour_didier") is False

    def resultat(self, phrase: str) -> None:
        """Résultat du geste de la réponse précédente (phrase du contrat reponse_corps) : la
        réponse suivante est `dire` seul, par le modèle « après le corps »."""
        self._messages.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": self._geste_id, "content": phrase}]})
        self._geste_id = None
        self._apres_corps = True

    def clore(self, dit: Optional[str] = None) -> None:
        """Range le tour dans l'historique. Un geste resté sans résultat (tour interrompu) reçoit
        celui d'un corps muet : jamais « accepté » par défaut. `dit` : initiative coupée par STOP IMPRO,
        seul ce texte a été joué ; il remplace la réplique du modèle, entière ou inachevée."""
        if dit is not None:
            self._messages[1:] = [{"role": "assistant", "content": [
                {"type": "tool_use", "id": f"toolu_{uuid.uuid4().hex}", "name": outils.DIRE,
                 "input": {"texte": dit}}]}]
        if self._geste_id is not None:
            self.resultat(reponse_corps.SANS_REPONSE)
        for message in self._messages:
            self._brain.ranger(message)


class StreamingBrain:
    """Orchestration d'une conversation LLM streamée avec outils, historique persistant via ChatDB
    (cf. didier_vision.db.chat_db)."""

    def __init__(self, model: str, base_url: str, api_key_name: str = "openrouter_key",
                 system_prompt: str = "", history_limit: int = 12, max_tokens: int = 400,
                 extra_body: Optional[dict] = None, client_factory=None,
                 situation_suffix: str = "", provider: str = llm_providers.PROVIDER_OPENROUTER,
                 anthropic_client_factory=None, anthropic_key_loader=anthropic_api_key,
                 gestes: bool = False, regisseur: bool = False,
                 apres_corps_model: Optional[str] = None,
                 apres_corps_extra_body: Optional[dict] = None,
                 gestes_openrouter: bool = False,
                 yeux: Optional[Callable[[], Optional[bytes]]] = None):
        """`extra_body` : réglage de réflexion au format OpenRouter (vision_config,
        chat_llm_extra_body), traduit pour Anthropic par llm_providers.anthropic_thinking_options.

        `provider` : "anthropic" (Anthropic puis OpenRouter en secours) ou "openrouter" (seul) —
        DÉJÀ résolu par l'appelant. `client_factory` / `anthropic_client_factory` : faux clients
        (tests) ; `anthropic_key_loader` lit la clé au premier vrai appel seulement.

        `gestes` : les outils de geste sont offerts (mouvement à la voix branché) ; sinon `dire`
        seul. `regisseur` : `dire` a le champ `demande_au_regisseur` (réflexion branchée).
        `apres_corps_model` (+ `apres_corps_extra_body`) : modèle de la réponse qui suit la
        réponse du corps et du tour de continuation (banc S4-0 : Sonnet 5.5 sans réflexion) ;
        None = le modèle de la bouche. Même fournisseur que la bouche s'il est un Claude connu.

        `gestes_openrouter` (T125) : le secours OpenRouter reçoit les MÊMES outils que la bouche
        nominale, au lieu de la parole seule (§3.5) ; vision_config « chat_gestes_openrouter ».

        `yeux` : rend la dernière image de la caméra (JPEG), ou None si elle manque ou date ; la bouche
        parle alors sans image, avec le tableau des objets seul.

        `situation_suffix` : texte ajouté à la FIN du tableau de situation, donc SEULEMENT quand un
        tableau frais est fourni (personas.REFLECT_TEMPLATE si la réflexion est branchée ; revue
        adversariale du 23/10, I5 : le tableau frais est la preuve de vie de la réflexion)."""
        self._model = model
        self.gestes_openrouter = gestes_openrouter
        self.system_prompt = system_prompt
        self.history_limit = history_limit
        self.max_tokens = max_tokens
        self._situation_suffix = situation_suffix
        # Vocabulaire d'objets (cf. set_objects_prompt) : "" = rien.
        self.objects_prompt = self.objects_prompt_yeux = ""
        self.yeux = yeux
        self._lubies = Lubies()
        # Fournisseur qui a servi la DERNIÈRE réponse (journal, épreuve de la fumée).
        self.last_provider: Optional[str] = None
        self.outil_dire = outils.outil_dire(regisseur)
        self.outils = (list(outils.OUTILS_GESTES) if gestes else []) + [self.outil_dire]
        keys = dict(base_url=base_url, openrouter_key_loader=lambda: get_secret(api_key_name),
                    anthropic_key_loader=anthropic_key_loader, timeout_s=ANTHROPIC_TIMEOUT_S,
                    anthropic_client_factory=anthropic_client_factory,
                    openrouter_client_factory=client_factory)
        self.backends = llm_providers.build_backends(provider, model, extra_body=extra_body, **keys)
        if apres_corps_model is None or apres_corps_model == model:
            self.backends_apres_corps = self.backends
        else:
            apres = (llm_providers.PROVIDER_ANTHROPIC
                     if provider == llm_providers.PROVIDER_ANTHROPIC
                     and apres_corps_model in llm_providers.ANTHROPIC_MODEL_IDS
                     else llm_providers.PROVIDER_OPENROUTER)
            self.backends_apres_corps = llm_providers.build_backends(
                apres, apres_corps_model, extra_body=apres_corps_extra_body, **keys)
        # Une session ChatDB par instance (historique accumulé tour après tour, cf. ranger).
        self._history_entry = ChatDB.create({})

    @property
    def providers(self) -> tuple:
        """(fournisseur, modèle) de la chaîne de la bouche, dans l'ordre d'essai (journal)."""
        return tuple((b.name, b.model) for b in self.backends)

    @property
    def providers_apres_corps(self) -> tuple:
        return tuple((b.name, b.model) for b in self.backends_apres_corps)

    def reconfigure(self, system_prompt: str) -> None:
        """Change le system prompt ET ouvre une nouvelle session ChatDB (changement de
        personnalité à chaud, topic `persona`) : garder l'historique d'un personnage sous un autre
        prompt donnerait un Didier schizophrène. Appelé depuis le thread rclpy.spin : deux
        affectations de références, atomiques sous le GIL ; un tour EN COURS se range dans la
        nouvelle session (bénin), le suivant repart proprement."""
        self.system_prompt = system_prompt
        self._history_entry = ChatDB.create({})

    def set_objects_prompt(self, text: str, avec_yeux: str = "") -> None:
        """Remplace la section « ce qui t'entoure » (personas.entourage_prompt, "" = aucun objet),
        envoyée à CHAQUE réponse dans la partie volatile du system, jamais historisée.
        `avec_yeux` : la version envoyée quand l'image de la caméra est jointe.
        Affectation de référence depuis le thread rclpy.spin, atomique sous le GIL.
        T155 : le texte est tracé au journal QUAND il change (préfixe stable, greppable)."""
        if text != self.objects_prompt:
            logger.info("tableau objets bouche : %s", text or "(aucun)")
        self.objects_prompt, self.objects_prompt_yeux = text, avec_yeux

    def inventer_lubies(self, personnalite: str) -> None:
        """Un appel au modèle « après le corps » (cf. didier_vision.ai.lubies) ; bloquant, hors du tour."""
        self._lubies.inventer(lambda consigne: llm_providers.complete_with_fallback(
            self.backends_apres_corps, [{"role": "user", "content": consigne}], LUBIES_MAX_TOKENS)[0], personnalite)

    def historique(self) -> list:
        return self._history_entry.get_history()

    def ranger(self, message: dict) -> None:
        self._history_entry.add_interaction(message)

    def tour(self, user_text: str, *, mode: str = HUMAIN, extra_system: Optional[str] = None,
             situation: Optional[str] = None, direction: Optional[str] = None,
             corps: Optional[str] = None, apres_corps: bool = False) -> Tour:
        """Ouvre un tour pour `user_text` (parole de David, ou texte d'un tour spontané ou d'une
        continuation). `extra_system` (consigne de la régie), `situation` (tableau du metteur en
        scène), `corps` (phrase de `corps/etat`) et `direction` (tour spontané, continuation) vont
        dans la partie VOLATILE du system, dans cet ordre, jamais dans l'historique : une consigne
        ou un tableau périmés ne doivent pas survivre à leur levée. `apres_corps` (lot S4-g, tour de
        rattrapage) : la réponse est `dire` seul, par le modèle d'après-corps. Rien n'est rangé avant
        `Tour.clore`."""
        volatile = []
        if extra_system:
            volatile.append(STAGE_INSTRUCTION_PREFIX + extra_system)
        if situation:
            volatile.append(SITUATION_PREFIX + situation + self._situation_suffix)
        if corps:
            volatile.append(CORPS_PREFIX + corps)
        lubie = self._lubies.rappel() if not direction and mode != SUITE and not apres_corps else None
        if lubie:
            volatile.append(lubie)
        if direction:
            volatile.append(DIRECTION_PREFIX + direction)
        return Tour(self, user_text, mode, volatile, apres_corps)
