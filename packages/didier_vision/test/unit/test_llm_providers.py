"""Tests de didier_vision/ai/llm_providers.py et du branchement fournisseur (16/11).

Valeurs ATTENDUES GRAVÉES (jamais recalculées avec la fonction testée) : choix du
fournisseur, identifiants de modèle de l'API Anthropic, forme exacte de la requête,
erreurs qui basculent ou non sur OpenRouter. Aucun appel réseau sortant : faux
clients, ou VRAI client anthropic pointé sur un port local fermé (connexion refusée
en quelques ms) pour prouver qu'aucune ligne de journal, à aucun niveau, ne porte la
clé.
"""
import logging

import anthropic
import httpx2
import pytest

from didier_vision.ai import llm_providers as lp
from didier_vision.ai.llm_stream import StreamingBrain
from didier_vision.ai.reflection import Reflector
from didier_vision.db.chat_db import ChatDB
from didier_vision.vision_config import anthropic_api_key, anthropic_key_present

# Clé FACTICE (sans le préfixe d'une vraie : rien à signaler aux scanners de secrets) : ne doit
# apparaître dans AUCUN journal.
FAUSSE_CLE = "cle-anthropic-FACTICE-de-test-qui-ne-doit-jamais-etre-journalisee-0123456789"
HAIKU = "anthropic/claude-haiku-5.5"
SONNET = "anthropic/claude-sonnet-5.5"


# --- choix du fournisseur -------------------------------------------------------------

@pytest.mark.parametrize("reglage, modele, cle, attendu", [
    ("auto", HAIKU, True, "anthropic"),
    ("auto", HAIKU, False, "openrouter"),          # sans clé : comportement d'avant
    ("auto", SONNET, True, "anthropic"),
    ("auto", "openai/gpt-6.1-sol", True, "openrouter"),   # pas un Claude : OpenRouter
    ("openrouter", HAIKU, True, "openrouter"),
    ("anthropic", HAIKU, True, "anthropic"),
    ("anthropic", "openai/gpt-6.1-sol", True, "openrouter"),
])
def test_choix_du_fournisseur(reglage, modele, cle, attendu):
    assert lp.resolve_provider(reglage, modele, cle) == attendu


def test_anthropic_force_sans_cle_est_un_echec_explicite():
    with pytest.raises(lp.ProviderConfigError, match="ANTHROPIC_API_KEY absente"):
        lp.resolve_provider("anthropic", HAIKU, False)


def test_reglage_inconnu_refuse():
    with pytest.raises(lp.ProviderConfigError, match="inconnu"):
        lp.resolve_provider("openai", HAIKU, True)


def test_identifiants_api_anthropic_graves():
    # Doc officielle + models.retrieve vérifiés le 16/11 : sans suffixe de date.
    assert lp.ANTHROPIC_MODEL_IDS == {HAIKU: "claude-haiku-5-5", SONNET: "claude-sonnet-5-5"}


# --- réflexion coupée / effort ----------------------------------------------------------

def test_reflexion_coupee_haiku_bouche():
    # config["chat_llm_extra_body"] : panne « Didier muet » du 22/10 si la réflexion tourne.
    assert lp.anthropic_thinking_options("claude-haiku-5-5", {"reasoning": {"enabled": False}}) \
        == {"thinking": {"type": "disabled"}}


def test_reflexion_minimale_sonnet_coupee_sous_sa_forme_propre():
    # Sonnet 5.5 refuse `disabled` (400) : `between_tools`, effort low.
    assert lp.anthropic_thinking_options("claude-sonnet-5-5", {"reasoning": {"effort": "minimal"}}) \
        == {"thinking": {"type": "between_tools"}, "output_config": {"effort": "low"}}


def test_reflexion_effort_medium_metteur_en_scene():
    assert lp.anthropic_thinking_options("claude-haiku-5-5", {"reasoning": {"effort": "medium"}}) \
        == {"thinking": {"type": "adaptive"}, "output_config": {"effort": "medium"}}


def test_sans_reasoning_aucun_champ():
    assert lp.anthropic_thinking_options("claude-haiku-5-5", None) == {}


# --- traduction de la requête -------------------------------------------------------------

def test_traduction_systemes_joints_historique_alterne():
    system, turns = lp.to_anthropic_request([
        {"role": "system", "content": "P"},
        {"role": "system", "content": "OBJ"},
        {"role": "assistant", "content": "réplique tronquée"},   # tête d'historique coupé
        {"role": "user", "content": "a"},
        {"role": "user", "content": "b"},
        {"role": "assistant", "content": "c"},
        {"role": "user", "content": "d"},
    ])
    assert system == "P\n\nOBJ"
    assert turns == [
        {"role": "user", "content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]},
        {"role": "assistant", "content": "c"},
        {"role": "user", "content": "d"},
    ]


def test_traduction_image_data_url():
    _, turns = lp.to_anthropic_request([{"role": "user", "content": [
        {"type": "text", "text": "T"},
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,QUJD"}},
    ]}])
    assert turns == [{"role": "user", "content": [
        {"type": "text", "text": "T"},
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "QUJD"}},
    ]}]


# --- erreurs qui basculent ----------------------------------------------------------------

_REQ = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def _status(cls, code, message="erreur"):
    return cls(message, response=httpx2.Response(code, request=_REQ), body=None)


@pytest.mark.parametrize("exc, attendu", [
    (anthropic.APIConnectionError(request=_REQ), True),
    (anthropic.APITimeoutError(request=_REQ), True),
    (_status(anthropic.RateLimitError, 429), True),
    (_status(anthropic.InternalServerError, 500), True),
    (_status(anthropic.APIStatusError, 529), True),            # surcharge
    (_status(anthropic.AuthenticationError, 401), True),       # clé refusée
    (_status(anthropic.PermissionDeniedError, 403), True),
    (_status(anthropic.BadRequestError, 400, "Your credit balance is too low"), True),
    (_status(anthropic.BadRequestError, 400, "messages: field required"), False),
    (_status(anthropic.NotFoundError, 404), False),
    (ValueError("bug"), False),
])
def test_erreurs_qui_basculent(exc, attendu):
    assert lp.is_fallback_error(exc) is attendu


def test_description_d_erreur_sans_contenu():
    exc = _status(anthropic.RateLimitError, 429, "corps de réponse " + FAUSSE_CLE)
    assert lp.describe_error(exc) == "RateLimitError (HTTP 429)"


@pytest.fixture(autouse=True)
def _credit_du_processus_vierge(monkeypatch):
    """La mémoire de crédit du processus (T140) ne fuit pas d'un test à l'autre."""
    monkeypatch.setattr(lp, "credit", lp.MemoireCredit())


# --- faux fournisseurs -------------------------------------------------------------------

class _Fournisseur:
    def __init__(self, name, events=(), echec=None, echec_apres=None):
        self.name, self.model = name, name + "-m"
        self._events, self._echec, self._echec_apres = list(events), echec, echec_apres
        self.appels = 0

    def stream_outils(self, system, tours, declares, choix, max_tokens):
        self.appels += 1
        if self._echec is not None:
            raise self._echec
        for i, e in enumerate(self._events):
            if self._echec_apres is not None and i == self._echec_apres:
                raise anthropic.APIConnectionError(request=_REQ)
            yield e

    def complete(self, messages, max_tokens):
        self.appels += 1
        if self._echec is not None:
            raise self._echec
        return "".join(self._events), "end_turn"


def _ouvrir(backend):
    return backend.stream_outils(["S"], [], [], {"type": "any"}, 10)


DIRE_EVENTS = [("debut", "dire", "t1"), ("json", '{"texte": "Bonjour"}'), ("fin",)]


def test_bascule_avant_le_premier_evenement_journalisee(caplog):
    a = _Fournisseur("anthropic", echec=anthropic.APIConnectionError(request=_REQ))
    o = _Fournisseur("openrouter", DIRE_EVENTS)
    used = []
    with caplog.at_level(logging.WARNING, logger="didier_vision.ai.llm_providers"):
        assert list(lp.stream_with_fallback([a, o], _ouvrir, used=used)) == DIRE_EVENTS
    assert used == [o]
    assert ("LLM anthropic (anthropic-m) en échec : APIConnectionError — bascule de secours "
            "sur openrouter (openrouter-m)") in caplog.text


def test_pas_de_bascule_apres_le_premier_evenement():
    """Après le premier événement, un geste peut être parti ou des mots dits : on ne recommence
    pas la réponse chez le secours."""
    a = _Fournisseur("anthropic", DIRE_EVENTS, echec_apres=1)
    o = _Fournisseur("openrouter", DIRE_EVENTS)
    recu = []
    with pytest.raises(anthropic.APIConnectionError):
        for e in lp.stream_with_fallback([a, o], _ouvrir):
            recu.append(e)
    assert recu == [("debut", "dire", "t1")] and o.appels == 0


def test_pas_de_bascule_sur_requete_fausse():
    a = _Fournisseur("anthropic", echec=_status(anthropic.BadRequestError, 400, "messages: bad"))
    o = _Fournisseur("openrouter", DIRE_EVENTS)
    with pytest.raises(anthropic.BadRequestError):
        list(lp.stream_with_fallback([a, o], _ouvrir))
    assert o.appels == 0


@pytest.mark.parametrize("modele, choix, attendu", [
    (HAIKU, {"type": "any"}, {"type": "any"}),
    (HAIKU, {"type": "tool", "name": "dire"}, {"type": "tool", "name": "dire"}),
    # Sonnet 5.5 refuse l'outil forcé (doc Anthropic, banc S4-0) : `auto`.
    (SONNET, {"type": "any"}, {"type": "auto"}),
    (SONNET, {"type": "tool", "name": "dire"}, {"type": "auto"}),
])
def test_outil_force_refuse_par_sonnet(modele, choix, attendu):
    assert lp._choix(modele, choix) == attendu


def test_bascule_non_streamee_reflexion():
    a = _Fournisseur("anthropic", echec=_status(anthropic.InternalServerError, 503))
    o = _Fournisseur("openrouter", ['{"situation": "s"}'])
    assert lp.complete_with_fallback([a, o], [], 10) == ('{"situation": "s"}', "end_turn", "openrouter")


# --- T140 : mémoire « crédit Anthropic épuisé » -----------------------------------------------

class _Horloge:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def _credit_epuise():
    return _status(anthropic.BadRequestError, 400, "Your credit balance is too low")


def _appel_stream(a, o, memoire):
    return list(lp.stream_with_fallback([a, o], _ouvrir, memoire=memoire))


def test_credit_epuise_secours_et_un_seul_avertissement(caplog):
    memoire = lp.MemoireCredit(_Horloge())
    a = _Fournisseur("anthropic", echec=_credit_epuise())
    o = _Fournisseur("openrouter", DIRE_EVENTS)
    with caplog.at_level(logging.INFO, logger="didier_vision.ai.llm_providers"):
        assert _appel_stream(a, o, memoire) == DIRE_EVENTS
        assert _appel_stream(a, o, memoire) == DIRE_EVENTS
    avertissements = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(avertissements) == 1
    assert "crédit Anthropic épuisé" in avertissements[0].getMessage()
    assert "credit balance" not in caplog.text      # jamais le contenu de la réponse


def test_credit_epuise_anthropic_non_appele_dans_le_delai():
    h = _Horloge()
    memoire = lp.MemoireCredit(h)
    a = _Fournisseur("anthropic", echec=_credit_epuise())
    o = _Fournisseur("openrouter", DIRE_EVENTS)
    _appel_stream(a, o, memoire)
    h.t += lp.DELAI_CREDIT_EPUISE_S - 1
    _appel_stream(a, o, memoire)
    assert a.appels == 1 and o.appels == 2


def test_credit_epuise_reessai_apres_le_delai_puis_retour_normal(caplog):
    h = _Horloge()
    memoire = lp.MemoireCredit(h)
    a = _Fournisseur("anthropic", echec=_credit_epuise())
    o = _Fournisseur("openrouter", DIRE_EVENTS)
    _appel_stream(a, o, memoire)
    h.t += lp.DELAI_CREDIT_EPUISE_S + 1
    _appel_stream(a, o, memoire)            # un essai, échoue encore : nouveau délai
    assert a.appels == 2
    _appel_stream(a, o, memoire)
    assert a.appels == 2
    h.t += lp.DELAI_CREDIT_EPUISE_S + 1
    a._echec = None                          # crédit rechargé
    a._events = DIRE_EVENTS
    with caplog.at_level(logging.INFO, logger="didier_vision.ai.llm_providers"):
        assert _appel_stream(a, o, memoire) == DIRE_EVENTS
        _appel_stream(a, o, memoire)
    assert a.appels == 4 and not memoire.epuise()
    assert sum("de nouveau disponible" in r.getMessage() for r in caplog.records) == 1


def test_credit_epuise_meme_memoire_pour_la_reflexion():
    memoire = lp.MemoireCredit(_Horloge())
    a = _Fournisseur("anthropic", echec=_credit_epuise())
    o = _Fournisseur("openrouter", ['{"situation": "s"}'])
    assert lp.complete_with_fallback([a, o], [], 10, memoire=memoire)[2] == "openrouter"
    assert lp.complete_with_fallback([a, o], [], 10, memoire=memoire)[2] == "openrouter"
    assert a.appels == 1


def test_429_ne_pose_pas_la_memoire(caplog):
    memoire = lp.MemoireCredit(_Horloge())
    a = _Fournisseur("anthropic", echec=_status(anthropic.RateLimitError, 429))
    o = _Fournisseur("openrouter", DIRE_EVENTS)
    with caplog.at_level(logging.WARNING, logger="didier_vision.ai.llm_providers"):
        _appel_stream(a, o, memoire)
        _appel_stream(a, o, memoire)
    assert a.appels == 2 and not memoire.epuise()
    assert caplog.text.count("bascule de secours") == 2


def test_credit_epuise_sans_secours_comportement_inchange():
    memoire = lp.MemoireCredit(_Horloge())
    a = _Fournisseur("anthropic", echec=_credit_epuise())
    for _ in range(2):
        with pytest.raises(anthropic.BadRequestError):
            list(lp.stream_with_fallback([a], _ouvrir, memoire=memoire))
    assert a.appels == 2 and not memoire.epuise()


# --- StreamingBrain / Reflector branchés sur Anthropic (faux client SDK) --------------------

def _ev(type_, **champs):
    return type("E", (), dict(champs, type=type_))()


class _FauxFlux:
    """Flux d'événements bruts du SDK anthropic (messages.stream) : un bloc de texte (jamais lu),
    puis l'outil `dire` en deux morceaux de JSON."""

    def __init__(self, evenements):
        self._evenements = evenements

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __iter__(self):
        return iter(self._evenements)

    def get_final_message(self):
        return type("M", (), {"stop_reason": "tool_use"})()


FLUX_DIRE = [
    _ev("content_block_start", content_block=_ev("text")),
    _ev("content_block_delta", delta=_ev("text_delta", text="David me demande…")),
    _ev("content_block_stop"),
    _ev("content_block_start", content_block=_ev("tool_use", name="dire", id="toolu_01")),
    _ev("content_block_delta", delta=_ev("input_json_delta", partial_json='{"emotion": "happy", "te')),
    _ev("content_block_delta", delta=_ev("input_json_delta", partial_json='xte": "Salut David."}')),
    _ev("content_block_stop"),
]


class _FauxMessages:
    def __init__(self, evenements):
        self._evenements, self.appels = evenements, []

    def stream(self, **kwargs):
        self.appels.append(kwargs)
        return _FauxFlux(self._evenements)

    def create(self, **kwargs):
        self.appels.append(kwargs)
        blocs = [type("B", (), {"type": "thinking"})(),
                 type("B", (), {"type": "text", "text": '{"situation": "rue calme"}'})()]
        return type("R", (), {"content": blocs, "stop_reason": "end_turn"})()


class _FauxAnthropic:
    def __init__(self, evenements=FLUX_DIRE):
        self.messages = _FauxMessages(list(evenements))


def test_bouche_sur_anthropic_requete_gravee():
    """La requête de la bouche, gravée : outils stricts et lus au fil de l'eau, un seul par
    réponse, préfixe stable mis en cache, partie volatile à part ; le texte hors outil n'est
    jamais rendu (« David me demande… » ne sort pas)."""
    client = _FauxAnthropic()
    a = lp.AnthropicBackend(HAIKU, {"reasoning": {"enabled": False}}, lambda: "k", 15.0,
                            client_factory=lambda: client)
    outil = {"name": "dire", "description": "D", "input_schema": {"type": "object"}}
    events = list(a.stream_outils(["PERSONA", "OBJETS", "CORPS"], [{"role": "user", "content": [
        {"type": "text", "text": "Bonjour"}]}], [outil], {"type": "any"}, 400))
    assert events == [("debut", "dire", "toolu_01"), ("json", '{"emotion": "happy", "te'),
                      ("json", 'xte": "Salut David."}'), ("fin",)]
    assert a.last_stop_reason == "tool_use"
    assert client.messages.appels == [{
        "model": "claude-haiku-5-5", "max_tokens": 400,
        "messages": [{"role": "user", "content": [{"type": "text", "text": "Bonjour"}]}],
        "system": [{"type": "text", "text": "PERSONA", "cache_control": {"type": "ephemeral"}},
                   {"type": "text", "text": "OBJETS\n\nCORPS"}],
        "tools": [{"name": "dire", "description": "D", "input_schema": {"type": "object"},
                   "strict": True, "eager_input_streaming": True}],
        "tool_choice": {"type": "any", "disable_parallel_tool_use": True},
        "thinking": {"type": "disabled"},
    }]


def _morceau_openai(appels=(), texte=None, fin=None):
    delta = type("D", (), {"content": texte, "tool_calls": [
        type("T", (), {"index": i, "id": ident, "function": type("F", (), {
            "name": nom, "arguments": args})()})() for i, ident, nom, args in appels]})()
    return type("K", (), {"choices": [type("C", (), {"delta": delta, "finish_reason": fin})()]})()


class _FauxOpenRouter:
    def __init__(self, morceaux):
        self.requetes = []

        def create(**kw):
            self.requetes.append(kw)
            return list(morceaux)
        self.chat = type("Ch", (), {"completions": type("Co", (), {"create": staticmethod(create)})()})()


def test_secours_openrouter_requete_et_evenements_graves():
    """Même contrat d'événements chez OpenRouter : outils et tours traduits, outil forcé nommé,
    un seul appel ; le texte hors outil n'est pas lu ; l'outil finit avec le flux."""
    client = _FauxOpenRouter([
        _morceau_openai(texte="Je réfléchis"),
        _morceau_openai([(0, "call_1", "dire", '{"emotion": "sad", ')]),
        _morceau_openai([(0, None, None, '"texte": "Non."}')], fin="tool_calls"),
        type("K", (), {"choices": []})()])
    o = lp.OpenRouterBackend(HAIKU, "https://or", {"reasoning": {"enabled": False}}, lambda: "k",
                             client_factory=lambda: client)
    outil = {"name": "dire", "description": "D", "input_schema": {"type": "object"}}
    events = list(o.stream_outils(["PERSONA", "", "CORPS"], [{"role": "user", "content": [
        {"type": "text", "text": "Bonjour"}]}], [outil], {"type": "tool", "name": "dire"}, 400))
    assert events == [("debut", "dire", "call_1"), ("json", '{"emotion": "sad", '),
                      ("json", '"texte": "Non."}'), ("fin",)]
    assert o.last_stop_reason == "tool_calls"
    assert client.requetes == [{
        "model": HAIKU, "max_tokens": 400, "stream": True,
        "messages": [{"role": "system", "content": [
            {"type": "text", "text": "PERSONA", "cache_control": {"type": "ephemeral"}},
            {"type": "text", "text": "CORPS"}]},
                     {"role": "user", "content": "Bonjour"}],
        "tools": [{"type": "function", "function": {"name": "dire", "description": "D",
                                                    "parameters": {"type": "object"}}}],
        "tool_choice": {"type": "function", "function": {"name": "dire"}},
        "parallel_tool_calls": False,
        "extra_body": {"reasoning": {"enabled": False}},
    }]


def test_reflexion_sur_anthropic_lit_les_blocs_par_type():
    client = _FauxAnthropic()
    r = Reflector(HAIKU, "https://or", {"reasoning": {"effort": "medium"}}, 3000,
                  provider="anthropic", anthropic_client_factory=lambda: client,
                  client_factory=lambda: pytest.fail("OpenRouter appelé"))
    assert r.reflect([{"role": "system", "content": "S"}, {"role": "user", "content": "U"}]).situation \
        == "rue calme"
    assert r.last_provider == "anthropic"
    assert client.messages.appels[0]["thinking"] == {"type": "adaptive"}
    assert client.messages.appels[0]["output_config"] == {"effort": "medium"}


def test_reflexion_profonde_non_claude_reste_chez_openrouter():
    r = Reflector(HAIKU, "https://or", None, 3000, provider="anthropic",
                  anthropic_client_factory=lambda: pytest.fail("Anthropic appelé"))
    assert [b.name for b in r._backends("openai/gpt-6.1-sol", None)] == ["openrouter"]


# --- clé : lecture, et JAMAIS dans un journal ----------------------------------------------

def test_lecture_de_la_cle_formats_shell(tmp_path):
    f = tmp_path / "secrets.env"
    f.write_text("# commentaire\nAUTRE=x\nexport ANTHROPIC_API_KEY='" + FAUSSE_CLE + "'\n")
    env = {"DIDIER_SECRETS_ENV": str(f)}
    assert anthropic_api_key(env) == FAUSSE_CLE
    assert anthropic_key_present(env) is True


def test_cle_absente_message_sans_valeur(tmp_path):
    f = tmp_path / "secrets.env"
    f.write_text("AUTRE=" + FAUSSE_CLE + "\nANTHROPIC_API_KEY=\n")
    env = {"DIDIER_SECRETS_ENV": str(f)}
    with pytest.raises(KeyError) as err:
        anthropic_api_key(env)
    assert FAUSSE_CLE not in str(err.value)
    assert anthropic_key_present(env) is False
    assert anthropic_key_present({"DIDIER_SECRETS_ENV": str(tmp_path / "absent")}) is False


def test_aucun_journal_ne_porte_la_cle(tmp_path, caplog, monkeypatch):
    """VRAI client anthropic, VRAIE clé factice, serveur injoignable (port local fermé) :
    échec réseau -> bascule sur un faux OpenRouter. Journal capturé à TOUS les niveaux
    (SDK et transport compris) : la clé n'y est jamais."""
    ChatDB.configure(str(tmp_path / "chat.db"))
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("ANTHROPIC_LOG", "debug")

    morceaux = [_morceau_openai([(0, "call_1", "dire", '{"emotion": "happy", "texte": "Je parle."}')])]
    brain = StreamingBrain(model=HAIKU, base_url="https://or", system_prompt="P",
                           extra_body={"reasoning": {"enabled": False}}, provider="anthropic",
                           anthropic_key_loader=lambda: FAUSSE_CLE,
                           client_factory=lambda: _FauxOpenRouter(morceaux))
    with caplog.at_level(logging.DEBUG):
        tour = brain.tour("Bonjour")
        texte = "".join(e.texte for e in tour.reponse() if hasattr(e, "texte"))
    assert texte == "Je parle."
    assert brain.last_provider == "openrouter"
    assert "bascule de secours sur openrouter" in caplog.text
    # Le journal capturé contient bien le DÉBOGAGE du SDK (requête, en-têtes compris) :
    # sinon l'absence de la clé ne prouverait rien.
    assert any(r.name.startswith("anthropic") and r.levelno == logging.DEBUG for r in caplog.records)
    assert FAUSSE_CLE not in caplog.text
    assert FAUSSE_CLE[-20:] not in caplog.text
