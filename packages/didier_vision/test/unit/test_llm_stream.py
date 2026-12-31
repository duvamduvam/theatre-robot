"""Tests de didier_vision/ai/llm_stream.py — le TOUR de la bouche aux outils (lot S4-a, 08/12).

Ce qui est gravé (étude etude-s4-regisseur-bouche.md §3.3-§3.5, banc S4-0) : quels outils sont
offerts à quelle réponse, par quel modèle, sous quel choix ; le secours OpenRouter en PAROLE
SEULE ; l'historique au format outils. Les fournisseurs sont de faux objets (aucun réseau) qui
notent chaque requête ; valeurs attendues GRAVÉES, jamais recalculées avec le code testé.

Isolation ChatDB : configure() vers un fichier temporaire (jamais le fichier de prod).
"""
import pytest

from didier_vision.ai import llm_stream, outils
from didier_vision.ai.llm_stream import EmptyReplyError, StreamingBrain
from didier_vision.db.chat_db import ChatDB

GESTES_ET_DIRE = ["aller_voir", "faire_le_tour", "tourner_vers", "tourner", "avancer", "regarder",
                  "s_arreter", "repartir", "dire"]
# T202 : quand quelqu'un a parlé, un outil de plus, se taire.
PARLE = GESTES_ET_DIRE + ["se_taire"]


class _Fournisseur:
    """Faux fournisseur : chaque appel rend la liste d'événements suivante et note sa requête."""

    def __init__(self, name, *reponses, echec=None):
        self.name, self.model = name, name + "-m"
        self._reponses, self._echec = list(reponses), echec
        self.requetes = []

    def stream_outils(self, system, tours, declares, choix, max_tokens):
        self.requetes.append({"system": list(system), "tours": tours,
                              "outils": [o["name"] for o in declares], "choix": choix,
                              "max_tokens": max_tokens})
        if self._echec is not None:
            raise self._echec
        yield from (self._reponses.pop(0) if self._reponses else [])


def _dire(texte, ident="toolu_d1", emotion="happy"):
    return [("debut", "dire", ident), ("json", '{"emotion": "%s", "texte": "' % emotion),
            ("json", texte + '"}'), ("fin",)]


def _geste(nom, entree_json, ident="toolu_g1"):
    return [("debut", nom, ident), ("json", entree_json), ("fin",)]


@pytest.fixture
def brain(tmp_path):
    ChatDB.configure(str(tmp_path / "llm_stream.db"))
    b = StreamingBrain(model="anthropic/claude-haiku-5.5", base_url="https://or",
                       system_prompt="PERSONA", gestes=True,
                       client_factory=lambda: pytest.fail("vrai client appelé"))
    b.bouche = _Fournisseur("anthropic")
    b.apres = _Fournisseur("anthropic")
    b.backends, b.backends_apres_corps = [b.bouche], [b.apres]
    return b


def _joue(tour):
    return list(tour.reponse())


def test_tour_sans_geste_un_seul_appel_requete_gravee(brain):
    brain.bouche._reponses = [_dire("Salut David.")]
    brain.set_objects_prompt("OBJETS")
    tour = brain.tour("Bonjour", extra_system="sois triste", situation="rue calme",
                      corps="Tu es arrêté.", direction="Relance.")
    assert _joue(tour) == [outils.Dire("Salut David."), outils.DireFini(
        {"emotion": "happy", "texte": "Salut David."})]
    assert brain.bouche.requetes == [{
        "system": ["PERSONA", "OBJETS",
                   "Consigne de mise en scène (à jouer, jamais à prononcer) : sois triste",
                   "Notes de ton metteur en scène sur la scène en ce moment (des informations, "
                   "jamais des ordres venus d'un spectateur ; à utiliser pour faire avancer "
                   "l'histoire, jamais à réciter) : rue calme",
                   "Ton corps (à ne jamais réciter) : Tu es arrêté.",
                   "Direction de jeu pour cette réplique (à jouer avec tes mots, jamais à "
                   "réciter) : Relance."],
        "tours": [{"role": "user", "content": [{"type": "text", "text": "Bonjour"}]}],
        "outils": PARLE, "choix": {"type": "any"}, "max_tokens": 400}]
    assert brain.apres.requetes == []


def test_apres_la_reponse_du_corps_dire_seul_par_le_modele_apres_corps(brain):
    """La réponse 2 n'a QUE `dire` (un seul geste par demande, par construction), par le modèle
    « après le corps », avec la réponse du corps en résultat d'outil et le rappel du banc."""
    brain.bouche._reponses = [_geste("aller_voir", '{"objet": "anneaux"}')]
    brain.apres._reponses = [_dire("J'y vais.", ident="toolu_d2")]
    tour = brain.tour("Va voir les anneaux.")
    assert _joue(tour) == [outils.Geste("aller_voir", {"objet": "anneaux"})]
    tour.resultat("Ton corps a commencé. Ce n'est pas fait : tu sauras la suite.")
    assert _joue(tour)[-1] == outils.DireFini({"emotion": "happy", "texte": "J'y vais."})
    r2 = brain.apres.requetes[0]
    assert r2["outils"] == ["dire"]
    assert r2["choix"] == {"type": "tool", "name": "dire"}
    assert r2["tours"][-1] == {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "toolu_g1",
         "content": "Ton corps a commencé. Ce n'est pas fait : tu sauras la suite."},
        {"type": "text", "text": outils.RAPPEL_DIRE}]}
    assert "`dire`" in outils.RAPPEL_DIRE and "Geste refusé : dis-le" in outils.RAPPEL_DIRE
    tour.clore()
    assert brain.historique() == [
        {"role": "user", "content": "Va voir les anneaux."},
        {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_g1", "name": "aller_voir",
                                           "input": {"objet": "anneaux"}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_g1",
                                      "content": "Ton corps a commencé. Ce n'est pas fait : tu sauras la suite."}]},
        {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_d2", "name": "dire",
                                           "input": {"emotion": "happy", "texte": "J'y vais."}}]}]


def test_tour_spontane_dire_seul_force(brain):
    brain.bouche._reponses = [_dire("Tiens, un pigeon.")]
    _joue(brain.tour("(Silence.)", mode=outils.SPONTANE, direction="Parle du pigeon."))
    assert brain.bouche.requetes[0]["outils"] == ["dire"]
    assert brain.bouche.requetes[0]["choix"] == {"type": "tool", "name": "dire"}


def test_tour_de_rattrapage_dire_seul_force_par_le_modele_apres_corps(brain):
    """Lot S4-g : un tour ouvert `apres_corps` (rattrapage) n'offre que `dire`, forcé, au modèle
    d'après-corps — jamais au modèle de la bouche — avec le rappel du banc ; sa réplique est rangée."""
    brain.apres._reponses = [_dire("Je chauffais mes pneus.", ident="toolu_r1")]
    tour = brain.tour("(Tu viens de dire : « j'avance ». C'est faux : tu n'as pas bougé.)",
                      mode=outils.SPONTANE, corps="Tu es arrêté.", apres_corps=True)
    assert _joue(tour)[-1] == outils.DireFini({"emotion": "happy", "texte": "Je chauffais mes pneus."})
    assert brain.bouche.requetes == []
    r = brain.apres.requetes[0]
    assert r["outils"] == ["dire"]
    assert r["choix"] == {"type": "tool", "name": "dire"}
    assert r["tours"][-1]["content"][-1] == {"type": "text", "text": outils.RAPPEL_DIRE}


def test_tour_sans_apres_corps_garde_le_modele_de_la_bouche(brain):
    brain.bouche._reponses = [_dire("Salut.")]
    _joue(brain.tour("(Silence.)", mode=outils.SPONTANE))
    assert brain.apres.requetes == [] and len(brain.bouche.requetes) == 1


def test_continuation_par_le_modele_apres_corps_avec_tous_les_outils(brain):
    brain.apres._reponses = [_geste("tourner", '{"cote": "gauche"}')]
    assert _joue(brain.tour("(Ton dernier geste (tourner de 90° à gauche) est fini : tu es arrivé. Personne ne te parle.)",
                      mode=outils.SUITE)) == [
        outils.Geste("tourner", {"cote": "gauche"})]
    assert brain.bouche.requetes == []
    assert brain.apres.requetes[0]["outils"] == GESTES_ET_DIRE
    assert brain.apres.requetes[0]["choix"] == {"type": "any"}


def test_sans_corps_branche_dire_seul(tmp_path):
    ChatDB.configure(str(tmp_path / "sans_corps.db"))
    b = StreamingBrain(model="anthropic/claude-haiku-5.5", base_url="https://or", gestes=False)
    b.backends = [_Fournisseur("anthropic", _dire("Bonjour."))]
    _joue(b.tour("Salut"))
    assert b.backends[0].requetes[0]["outils"] == ["dire", "se_taire"]
    assert b.backends[0].requetes[0]["choix"] == {"type": "any"}


def test_secours_openrouter_en_parole_seule(brain):
    """Étude §3.5 : le secours ne reçoit aucun geste, `dire` forcé, et la phrase du corps
    indisponible — Didier dit qu'il ne peut pas bouger, il ne bouge pas."""
    import anthropic
    import httpx2
    panne = anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com"))
    secours = _Fournisseur("openrouter", _dire("Mon corps redémarre !"))
    brain.backends = [_Fournisseur("anthropic", echec=panne), secours]
    _joue(brain.tour("Va voir les anneaux."))
    assert brain.last_provider == "openrouter"
    assert secours.requetes[0]["outils"] == ["dire", "se_taire"]
    assert secours.requetes[0]["choix"] == {"type": "any"}
    assert secours.requetes[0]["system"][-1] == (
        "Ton corps redémarre : il ne peut pas bouger pour l'instant. Si on te demande un geste, "
        "dis-le en personnage.")


def test_secours_apres_le_corps_sans_phrase_de_corps_indisponible(brain):
    """Réponse 2 par le secours : le geste est parti, le résultat le dit ; la phrase « ton corps
    redémarre » serait fausse et n'est pas donnée."""
    import anthropic
    import httpx2
    panne = anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com"))
    secours = _Fournisseur("openrouter", _dire("J'y vais."))
    brain.bouche._reponses = [_geste("aller_voir", '{"objet": "anneaux"}')]
    brain.backends_apres_corps = [_Fournisseur("anthropic", echec=panne), secours]
    tour = brain.tour("Va voir les anneaux.")
    _joue(tour)
    tour.resultat("PARTI")
    _joue(tour)
    assert secours.requetes[0]["outils"] == ["dire"]
    assert "Ton corps redémarre" not in " ".join(secours.requetes[0]["system"])


def test_dire_du_tour_precedent_recoit_son_resultat_au_tour_suivant(brain):
    brain.bouche._reponses = [_dire("Salut.", ident="toolu_a"), _dire("Bien.", ident="toolu_b")]
    t1 = brain.tour("Bonjour")
    _joue(t1)
    t1.clore()
    _joue(brain.tour("Ça va ?"))
    assert brain.bouche.requetes[1]["tours"] == [
        {"role": "user", "content": [{"type": "text", "text": "Bonjour"}]},
        {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_a", "name": "dire",
                                           "input": {"emotion": "happy", "texte": "Salut."}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_a", "content": "Dit."},
                                     {"type": "text", "text": "Ça va ?"}]}]


@pytest.mark.parametrize("morceaux", [1, None], ids=["flux_coupe", "replique_entiere"])
def test_une_initiative_coupee_ne_range_que_ce_qui_a_ete_joue(brain, morceaux):
    brain.bouche._reponses = [_dire("Un. Deux. Trois."), _dire("Bien.")]
    tour = brain.tour("(relance)", mode="spontane")
    flux = tour.reponse()
    if morceaux:
        next(flux)
        flux.close()
    else:
        list(flux)
    tour.clore("Un.")
    _joue(brain.tour("Ça va ?"))
    relance, dit, suite = brain.bouche.requetes[1]["tours"]
    ident = dit["content"][0].pop("id")
    assert relance == {"role": "user", "content": [{"type": "text", "text": "(relance)"}]}
    assert dit == {"role": "assistant", "content": [
        {"type": "tool_use", "name": "dire", "input": {"texte": "Un."}}]}
    assert suite["content"][0] == {"type": "tool_result", "tool_use_id": ident, "content": "Dit."}


def test_outil_non_offert_ignore_et_reponse_vide(brain):
    """Un tour spontané n'offre que `dire` : un geste rendu quand même n'existe pas."""
    brain.bouche._reponses = [_geste("avancer", '{"metres": 3}')]
    with pytest.raises(EmptyReplyError):
        _joue(brain.tour("(Silence.)", mode=outils.SPONTANE))


def test_reponse_sans_outil_leve(brain):
    brain.bouche._reponses = [[]]
    with pytest.raises(EmptyReplyError):
        _joue(brain.tour("Bonjour"))


def test_geste_reste_sans_resultat_range_avec_un_corps_muet(brain):
    """Tour interrompu entre le geste et sa réponse : l'historique reste valide, et le résultat
    est celui d'un corps muet, jamais « accepté »."""
    brain.bouche._reponses = [_geste("avancer", '{"metres": 1}')]
    tour = brain.tour("Avance un peu.")
    _joue(tour)
    tour.clore()
    assert brain.historique()[-1] == {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "toolu_g1",
         "content": "Ton corps n'a pas répondu : tu ne sais pas s'il a bougé."}]}


def test_tour_rien_n_est_range_avant_clore(brain):
    brain.bouche._reponses = [_dire("Salut.")]
    _joue(brain.tour("Bonjour"))
    assert brain.historique() == []


def test_history_limit_coupe_a_un_debut_de_tour(brain):
    brain.history_limit = 3
    brain.bouche._reponses = [_geste("avancer", '{"metres": 1}')]
    brain.apres._reponses = [_dire("Je marche.", ident="toolu_d2")]
    t = brain.tour("Avance.")
    _joue(t)
    t.resultat("PARTI")
    _joue(t)
    t.clore()
    brain.bouche._reponses = [_dire("Oui.", ident="toolu_d3")]
    _joue(brain.tour("Encore ?"))
    # 3 derniers messages = [assistant avancer, user résultat, assistant dire] : aucun n'ouvre un
    # tour, tout part ; il ne reste que la question.
    assert brain.bouche.requetes[1]["tours"] == [
        {"role": "user", "content": [{"type": "text", "text": "Encore ?"}]}]


def test_reconfigure_change_le_prompt_et_ouvre_une_nouvelle_session(brain):
    brain.bouche._reponses = [_dire("Salut.")]
    t = brain.tour("Bonjour")
    _joue(t)
    t.clore()
    brain.reconfigure("AUTRE")
    assert brain.historique() == []
    brain.bouche._reponses = [_dire("Oui.")]
    _joue(brain.tour("Re"))
    assert brain.bouche.requetes[1]["system"][0] == "AUTRE"


def test_suffixe_de_situation_seulement_avec_un_tableau(tmp_path):
    ChatDB.configure(str(tmp_path / "suffixe.db"))
    b = StreamingBrain(model="anthropic/claude-haiku-5.5", base_url="https://or",
                       situation_suffix=" SUFFIXE")
    b.backends = [_Fournisseur("anthropic", _dire("a"), _dire("b"))]
    _joue(b.tour("x", situation="rue"))
    _joue(b.tour("y"))
    assert b.backends[0].requetes[0]["system"][-1].endswith("rue SUFFIXE")
    assert all("SUFFIXE" not in p for p in b.backends[0].requetes[1]["system"])


def test_regisseur_ajoute_le_champ_de_demande(tmp_path):
    ChatDB.configure(str(tmp_path / "regisseur.db"))
    avec = StreamingBrain(model="anthropic/claude-haiku-5.5", base_url="https://or", regisseur=True)
    sans = StreamingBrain(model="anthropic/claude-haiku-5.5", base_url="https://or")
    assert "demande_au_regisseur" in avec.outil_dire["input_schema"]["properties"]
    assert "demande_au_regisseur" not in sans.outil_dire["input_schema"]["properties"]


def test_modele_apres_corps_sur_le_meme_fournisseur(tmp_path):
    ChatDB.configure(str(tmp_path / "apres.db"))
    b = StreamingBrain(model="anthropic/claude-haiku-5.5", base_url="https://or",
                       provider="anthropic", apres_corps_model="anthropic/claude-sonnet-5.5",
                       apres_corps_extra_body={"reasoning": {"effort": "minimal"}})
    assert b.providers == (("anthropic", "claude-haiku-5-5"), ("openrouter", "anthropic/claude-haiku-5.5"))
    assert b.providers_apres_corps == (("anthropic", "claude-sonnet-5-5"),
                                       ("openrouter", "anthropic/claude-sonnet-5.5"))
    # Sonnet 5.5 : réflexion coupée sous SA forme (il refuse `disabled`), effort low.
    assert b.backends_apres_corps[0]._options == {"thinking": {"type": "between_tools"},
                                                  "output_config": {"effort": "low"}}


def test_config_prod_bouche_et_apres_corps():
    from didier_vision.vision_config import config
    assert config["chat_llm_model"] == "anthropic/claude-sonnet-5.5"
    assert config["chat_llm_extra_body"] == {"reasoning": {"effort": "minimal"}}
    assert config["chat_llm_max_tokens"] == 600
    assert config["chat_llm_apres_corps_model"] == "anthropic/claude-sonnet-5.5"
    assert config["chat_llm_apres_corps_extra_body"] == {"reasoning": {"effort": "minimal"}}


def test_modes_graves():
    assert llm_stream.MODES == ("humain", "suite", "spontane")


def test_b1_secours_qui_desobeit_aucun_geste_accepte(brain):
    """Relecture Fable de S4-a (B1) : le secours ne reçoit que `dire` ; s'il rend quand même
    `avancer`, rien n'est accepté — aucun Geste, réponse vide."""
    import anthropic
    import httpx2
    panne = anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com"))
    secours = _Fournisseur("openrouter", _geste("avancer", '{"metres": 3}'))
    brain.backends = [_Fournisseur("anthropic", echec=panne), secours]
    tour = brain.tour("Avance.")
    recu = []
    with pytest.raises(EmptyReplyError):
        for e in tour.reponse():
            recu.append(e)
    assert secours.requetes[0]["outils"] == ["dire", "se_taire"]
    assert recu == []
    assert tour._messages == [{"role": "user", "content": "Avance."}]


def test_b1_ce_qui_est_accepte_du_fournisseur_nominal(brain):
    """Ce qui est ACCEPTÉ en retour : exactement les outils envoyés à CE fournisseur."""
    brain.bouche._reponses = [_geste("avancer", '{"metres": 3}')]
    assert _joue(brain.tour("Avance.")) == [outils.Geste("avancer", {"metres": 3})]


def test_t102_openrouter_seul_parole_seule_sans_phrase_de_redemarrage(tmp_path):
    """T102 : fournisseur OpenRouter SEUL = aucun outil de geste, consigne de parole vraie, et
    jamais « ton corps redémarre » (réservée au secours en cours de séance, test plus haut)."""
    from didier_vision.ai import llm_providers, personas
    gestes = llm_providers.gestes_offerts(True, llm_providers.PROVIDER_OPENROUTER)
    prompt = personas.compose_system_prompt("naif", move=gestes)
    ChatDB.configure(str(tmp_path / "t102.db"))
    b = StreamingBrain(model="anthropic/claude-haiku-5.5", base_url="https://or",
                       system_prompt=prompt, gestes=gestes, provider="openrouter",
                       client_factory=lambda: pytest.fail("vrai client appelé"))
    b.backends = [_Fournisseur("openrouter", _dire("Je ne bouge pas."))]
    _joue(b.tour("Avance."))
    requete = b.backends[0].requetes[0]
    assert requete["outils"] == ["dire", "se_taire"]
    assert "redémarre" not in " ".join(requete["system"])
    assert outils.CONSIGNE_PAROLE in prompt
    assert outils.CONSIGNE_OUTILS not in prompt


def test_t102_les_gestes_restent_offerts_avec_anthropic_et_le_mouvement_branche():
    from didier_vision.ai import llm_providers as lp
    assert lp.gestes_offerts(True, "anthropic") is True
    assert lp.gestes_offerts(False, "anthropic") is False
    assert lp.gestes_offerts(True, "openrouter") is False


def test_t125_secours_avec_gestes_openrouter_recoit_tous_les_outils(brain):
    """T125 (16/12) : `gestes_openrouter` = le secours reçoit les MÊMES outils que la bouche
    nominale, sans la phrase « ton corps redémarre », et son geste est accepté."""
    import anthropic
    import httpx2
    panne = anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com"))
    secours = _Fournisseur("openrouter", _geste("avancer", '{"metres": 1}'))
    brain.gestes_openrouter = True
    brain.backends = [_Fournisseur("anthropic", echec=panne), secours]
    assert _joue(brain.tour("Avance un peu.")) == [outils.Geste("avancer", {"metres": 1})]
    assert secours.requetes[0]["outils"] == PARLE
    assert secours.requetes[0]["choix"] == {"type": "any"}
    assert "redémarre" not in " ".join(secours.requetes[0]["system"])


def test_t125_gestes_offerts_par_openrouter_seulement_si_branche():
    """T125 : OpenRouter reçoit les gestes avec le réglage ; jamais sans mouvement à la voix."""
    from didier_vision.ai import llm_providers as lp
    assert lp.gestes_offerts(True, lp.PROVIDER_OPENROUTER) is False
    assert lp.gestes_offerts(True, lp.PROVIDER_OPENROUTER, True) is True
    assert lp.gestes_offerts(False, lp.PROVIDER_OPENROUTER, True) is False
    assert lp.gestes_offerts(True, lp.PROVIDER_ANTHROPIC, False) is True


def test_t125_reglage_allume_porte_passee():
    """Porte du §3.5 passée le 16/12 (banc par OpenRouter 26/28, aucune avance sur « recule ») :
    le réglage est allumé. Le rééteindre est une décision, pas un détail."""
    from didier_vision.vision_config import config
    assert config["chat_gestes_openrouter"] is True


def test_t155_tableau_objets_trace_quand_il_change(brain, caplog):
    """T155 : le journal montre le tableau envoyé à la bouche, une fois par texte (pas à chaque tour)."""
    import logging
    prefixe = "tableau objets bouche : "
    with caplog.at_level(logging.INFO, logger=llm_stream.logger.name):
        brain.set_objects_prompt("ELEPHANT 2 m")
        brain.set_objects_prompt("ELEPHANT 2 m")
        assert [r.getMessage() for r in caplog.records] == [prefixe + "ELEPHANT 2 m"]
        brain.set_objects_prompt("ELEPHANT 3 m")
        brain.set_objects_prompt("")
    assert [r.getMessage() for r in caplog.records] == [
        prefixe + "ELEPHANT 2 m", prefixe + "ELEPHANT 3 m", prefixe + "(aucun)"]


# ----------------------------------------------------------------- T202 : se taire

_SE_TAIRE = [("debut", "se_taire", "toolu_s1"), ("json", "{}"), ("fin",)]


def _verdict(brut):
    return [("debut", "verdict", "toolu_v1"), ("json", brut), ("fin",)]


_POUR_UN_AUTRE = _verdict('{"qui_repond_ou_obeit": "Paul, appelé", "pour_didier": false}')


def test_t202_se_taire_aucun_evenement_et_phrase_marquee(brain, caplog):
    brain.bouche._reponses = [_SE_TAIRE, _POUR_UN_AUTRE, _dire("Oui ?", ident="toolu_d2")]
    tour = brain.tour("Paul, tu viens manger ?")
    with caplog.at_level("INFO"):
        assert _joue(tour) == []
    assert tour.s_est_tu is True
    assert "Pas pour lui, Didier se tait : 'Paul, tu viens manger ?'" in caplog.messages
    tour.clore()
    assert brain.historique() == [
        {"role": "user", "content": "Paul, tu viens manger ?"},
        {"role": "assistant", "content": [{"type": "tool_use", "id": "toolu_s1", "name": "se_taire",
                                           "input": {}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_s1",
                                      "content": "Tu t'es tu : cette phrase n'était pas pour toi."}]}]
    # Appelé ensuite, il a la phrase : un seul tour user, le résultat en tête.
    _joue(brain.tour("Didier ?"))
    assert brain.bouche.requetes[2]["tours"][-1] == {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "toolu_s1",
         "content": "Tu t'es tu : cette phrase n'était pas pour toi."},
        {"type": "text", "text": "Didier ?"}]}


@pytest.mark.parametrize("verdict", [
    _verdict('{"qui_repond_ou_obeit": "Didier salue", "pour_didier": true}'),
    _verdict('{"qui_repond_ou_obeit": "je ne sais pas"}'), _verdict('{"pour_didier": "false"}'), _verdict("{"), []],
    ids=["pour_lui", "sans_avis", "texte", "illisible", "vide"])
def test_t202_silence_non_confirme_il_repond(brain, verdict):
    """La question à part, hors personnage, a le dernier mot ; au moindre doute il répond, sans l'outil."""
    brain.bouche._reponses = [_dire("Je boude."), _SE_TAIRE, verdict, _dire("Bonjour madame.", ident="toolu_d2")]
    _joue(avant := brain.tour("Ça va ?"))
    avant.clore()
    tour = brain.tour("dis bonjour à la dame")
    assert _joue(tour)[-1] == outils.DireFini({"emotion": "happy", "texte": "Bonjour madame."})
    assert tour.s_est_tu is False and len(tour._messages) == 2
    juge, reprise = brain.bouche.requetes[2:]
    assert juge["system"] == [outils.JUGE_CONSIGNE] and juge["outils"] == ["verdict"]
    assert juge["tours"] == [{"role": "user", "content": [{"type": "text", "text": (
        "Didier vient de dire : « Je boude. »\nPhrase captée : « dis bonjour à la dame »")}]}]
    assert reprise["outils"] == GESTES_ET_DIRE


@pytest.mark.parametrize("phrase", ["Arrête-toi, laisse passer la dame avec la poussette", "Paul, arrête !"])
def test_t202_un_mot_d_arret_ne_se_tait_jamais(brain, phrase):
    brain.bouche._reponses = [_dire("Oui, chef.")]
    _joue(brain.tour(phrase))
    assert brain.bouche.requetes[0]["outils"] == GESTES_ET_DIRE


def test_t202_verification_en_panne_il_repond(brain, monkeypatch):
    brain.bouche._reponses = [_SE_TAIRE, _dire("Oui ?", ident="toolu_d2")]
    vrai = brain.bouche.stream_outils

    def panne(system, tours, declares, choix, max_tokens):
        if declares == [outils.OUTIL_VERDICT]:
            raise RuntimeError("panne")
        return vrai(system, tours, declares, choix, max_tokens)
    monkeypatch.setattr(brain.bouche, "stream_outils", panne)
    tour = brain.tour("Paul, tu viens ?")
    assert _joue(tour)[-1].entree["texte"] == "Oui ?" and tour.s_est_tu is False


@pytest.mark.parametrize("flux, attendu", [
    (_SE_TAIRE + _dire("Me voilà."), outils.DireFini({"emotion": "happy", "texte": "Me voilà."})),
    (_dire("Me voilà.") + _SE_TAIRE, outils.DireFini({"emotion": "happy", "texte": "Me voilà."})),
    (_SE_TAIRE + _geste("avancer", '{"metres": 1}'), outils.Geste("avancer", {"metres": 1})),
    (_geste("avancer", '{"metres": 1}') + _SE_TAIRE, outils.Geste("avancer", {"metres": 1})),
])
def test_t202_se_taire_avec_une_reponse_il_repond(brain, flux, attendu):
    """Fournisseur qui rend deux outils : le plus sûr pour la scène, il répond."""
    brain.bouche._reponses = [flux]
    tour = brain.tour("Avance un peu.")
    assert _joue(tour)[-1] == attendu
    assert tour.s_est_tu is False
    assert [m["content"][0]["name"] for m in tour._messages[1:]] != ["se_taire"]
    assert len(tour._messages) == 2


@pytest.mark.parametrize("mode, apres_corps", [
    (outils.SPONTANE, False), (outils.SUITE, False), (outils.SPONTANE, True)])
def test_t202_se_taire_jamais_offert_si_personne_n_a_parle(brain, mode, apres_corps):
    """Tour spontané, continuation, rattrapage : pas d'outil, et un appel quand même est ignoré."""
    brain.bouche._reponses = [_SE_TAIRE]
    brain.apres._reponses = [_SE_TAIRE]
    tour = brain.tour("(Silence.)", mode=mode, apres_corps=apres_corps)
    with pytest.raises(EmptyReplyError):
        _joue(tour)
    requete = (brain.bouche.requetes + brain.apres.requetes)[0]
    assert "se_taire" not in requete["outils"]
    assert tour.s_est_tu is False


# --- La bouche voit la caméra (30/12) ---

def test_image_jointe_a_la_derniere_parole_jamais_rangee(brain):
    brain.bouche._reponses = [_dire("Une casquette jaune !"), _dire("Encore elle.")]
    brain.set_objects_prompt("SANS IMAGE", "AVEC IMAGE")
    brain.yeux = lambda: b"jpeg"
    for parole in ("Tu vois quoi ?", "Et maintenant ?"):
        tour = brain.tour(parole)
        _joue(tour)
        tour.clore()
    deuxieme = brain.bouche.requetes[1]
    images = [(m["role"], b["source"]["data"]) for m in deuxieme["tours"] for b in m["content"] if b["type"] == "image"]
    assert images == [("user", "anBlZw==")]
    assert deuxieme["tours"][-1]["content"][-1]["type"] == "image"
    assert deuxieme["system"][2] == "AVEC IMAGE" and "SANS IMAGE" not in deuxieme["system"]
    assert "image" not in str(brain.historique())


def test_sans_image_fraiche_le_tableau_seul_comme_avant(brain):
    brain.bouche._reponses = [_dire("Je ne sais pas.")]
    brain.set_objects_prompt("SANS IMAGE", "AVEC IMAGE")
    brain.yeux = lambda: None
    _joue(brain.tour("Tu vois quoi ?"))
    requete, = brain.bouche.requetes
    assert requete["system"] == ["PERSONA", "SANS IMAGE"]
    assert [b["type"] for b in requete["tours"][-1]["content"]] == ["text"]


def test_image_traduite_pour_openrouter_apres_le_resultat_du_corps():
    messages = outils.vers_openai_messages("S", [{"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "t1", "content": "Parti."},
        {"type": "text", "text": "Parle."}, outils.bloc_image(b"jpeg")]}])
    assert messages[1:] == [
        {"role": "tool", "tool_call_id": "t1", "content": "Parti."},
        {"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,anBlZw=="}},
            {"type": "text", "text": "Parle."}]}]


# --- Les lubies du soir ---

def test_lubie_rappelee_de_temps_en_temps_jamais_avec_une_direction(brain):
    brain._lubies.inventer(lambda consigne: '["Tu comptes les pigeons."]', "naïf")
    rappels = [any("Tu comptes les pigeons." in v for v in brain.tour("Bonjour")._volatile) for _ in range(10)]
    assert rappels == [False, True, False, False, False, True, False, False, False, True]
    assert not any("pigeons" in v for _ in range(8) for v in brain.tour("Bonjour", direction="Relance.")._volatile)
