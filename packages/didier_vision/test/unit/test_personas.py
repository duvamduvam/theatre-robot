"""Tests du module personas (lot D3, atelier du 2026-07-13) — vérifie que
chaque variante embarque le contrat TECHNIQUE complet (c'est la contrepartie
du choix « textes versionnés au repo » : la CI garantit qu'aucune itération
d'écriture ne casse le pilotage du corps, cf. docstring de didier_vision.ai.personas)."""
import re

import pytest

from didier_vision.ai import personas
from didier_vision.ai.outils import CONSIGNE_OUTILS, CONSIGNE_PAROLE
from didier_vision.vision_config import config


def test_persona_par_defaut_de_la_config_est_une_variante_connue():
    # La personnalité de démarrage vit dans la config (source unique des
    # défauts, cf. _chat_wiring) — ce test garantit qu'elle pointe toujours
    # vers une variante réellement écrite dans ce module.
    assert config["chat_persona"] in personas.PERSONAS


def test_persona_names_trie_et_complet():
    # Liste GRAVÉE (et triée) : "mauvaisefoi" ajoutée au lot R3 « Chantiers »
    # (2026-10-14, dadou_robot_ros/docs/etude-repetition-simulee.md §13.6) —
    # c'est aussi la liste des boutons de la page « scène » côté robot.
    assert personas.persona_names() == ["bougon", "mauvaisefoi", "naif", "vantard"]


@pytest.mark.parametrize("name", ["bougon", "naif", "vantard", "mauvaisefoi"])
def test_chaque_variante_embarque_le_contrat_technique(name):
    # Le contrat qui pilote le corps doit survivre à TOUTE itération d'écriture : la voix par
    # l'outil `dire` (lot S4-a : plus de JSON d'émotion de fin), didascalies (gestes),
    # interdiction d'emoji (TTS). Des MARQUEURS, pas le texte exact.
    prompt = personas.compose_system_prompt(name)
    assert "JSON" not in prompt            # S4-a : l'émotion est un champ de `dire`
    assert "outil `dire`" in prompt
    assert "*sourit*" in prompt            # vocabulaire didascalies (ai_static)
    assert "emoji" in prompt               # interdiction emoji = prononçabilité TTS
    assert "Didier" in prompt


@pytest.mark.parametrize("name", ["bougon", "naif", "vantard", "mauvaisefoi"])
def test_chaque_variante_embarque_socle_et_personnalite(name):
    prompt = personas.compose_system_prompt(name)
    # Socle : robot assumé + interdiction de sortir du personnage.
    assert personas.PERSONA_SOCLE in prompt
    assert "Tu es un robot" in personas.PERSONA_SOCLE
    assert "tu restes Didier : ni une intelligence artificielle, ni un assistant" in personas.PERSONA_SOCLE
    # La personnalité du jour est bien la bonne : le texte INTÉGRAL de la
    # variante figure dans le prompt composé (pas un jeu sur la casse du
    # titre — « naif » vs « NAÏF » a déjà piégé une première version de ce
    # test, la clé ASCII ne matche pas le titre accentué).
    assert personas.PERSONAS[name] in prompt


@pytest.mark.parametrize("name", ["bougon", "naif", "vantard", "mauvaisefoi"])
def test_chaque_variante_embarque_la_consigne_d_oubli(name):
    # T136 (option C) : la bouche ne reçoit que les 12 derniers messages ; sans cette consigne
    # elle invente un souvenir ancien au lieu d'avouer qu'elle ne sait plus.
    for prompt in (personas.compose_system_prompt(name),
                   personas.compose_system_prompt(name, "David", move=True)):
        assert "Ta mémoire, c'est la conversation" in prompt
        assert "tu l'as oublié, et tu le dis" in prompt


def test_les_quatre_variantes_sont_distinctes():
    prompts = {name: personas.compose_system_prompt(name) for name in personas.PERSONAS}
    assert len(set(prompts.values())) == 4


def test_mauvaisefoi_porte_le_texte_de_la_spec():
    # Marqueurs GRAVÉS du texte du §13.6 (titre, ressort de jeu, règle
    # d'écriture qui remplace l'effet audio) : une réécriture d'atelier peut
    # reformuler, mais pas perdre ces trois piliers sans que ça se voie.
    prompt = personas.compose_system_prompt("mauvaisefoi")
    assert "Ta personnalité du jour : DIDIER DE MAUVAISE FOI." in prompt
    assert "chaque panne est une fonctionnalité" in prompt
    assert "un texte qui bafouille sonne décalé sans aucun effet audio." in prompt


def test_nom_inconnu_leve_valueerror_avec_la_liste():
    with pytest.raises(ValueError) as excinfo:
        personas.compose_system_prompt("grincheux")
    # Le message doit lister les variantes disponibles : c'est lui que le
    # node logge quand la console envoie un nom inconnu (diagnostic direct).
    assert "bougon" in str(excinfo.value)


# --- Partenaire connu (répétition, 22/10) -------------------------------------

def test_sans_partenaire_le_prompt_est_inchange():
    # Le Pi ne pose pas CHAT_PARTENAIRE : son prompt doit rester EXACTEMENT
    # celui d'avant (aucun bloc de répétition qui fuirait en rue).
    assert personas.compose_system_prompt("bougon") == personas.compose_system_prompt("bougon", None)
    assert "t'a construit" not in personas.compose_system_prompt("bougon", "")


def test_partenaire_connu_ajoute_apres_la_personnalite_avec_son_prenom():
    prompt = personas.compose_system_prompt("mauvaisefoi", "David")
    bloc = personas.PARTNER_TEMPLATE.format(name="David")
    assert "David qui t'a construit" in bloc and "son prénom" in bloc and "{name}" not in bloc
    # Après la personnalité : il prime sur « tu demandes le prénom » (ai_static) ;
    # seule la consigne des outils vient après (lot S4-a).
    assert prompt.index(bloc) > prompt.index(personas.PERSONAS["mauvaisefoi"])
    assert prompt.endswith(bloc + CONSIGNE_PAROLE)


# --- Mouvement à la voix (lot I1, 22/10) ----------------------------------------

def test_sans_mouvement_la_voix_seule():
    # Le Pi ne pose pas CHAT_MOUVEMENT : pas un mot des gestes, la voix par `dire` seul.
    assert personas.compose_system_prompt("bougon") == personas.compose_system_prompt("bougon", move=False)
    prompt = personas.compose_system_prompt("naif", "David")
    assert prompt.endswith(CONSIGNE_PAROLE)
    assert "aller_voir" not in prompt


def test_mouvement_consigne_des_outils_en_dernier_apres_le_partenaire():
    prompt = personas.compose_system_prompt("mauvaisefoi", "David", move=True)
    assert prompt.endswith(personas.PARTNER_TEMPLATE.format(name="David") + CONSIGNE_OUTILS)
    assert "UN SEUL outil" in CONSIGNE_OUTILS


def test_mouvement_sans_partenaire_suit_la_personnalite():
    prompt = personas.compose_system_prompt("bougon", move=True)
    assert "t'a construit" not in prompt
    assert prompt.endswith(personas.PERSONAS["bougon"] + personas.GRAIN_DE_FOLIE + CONSIGNE_OUTILS)


# --- Demande de réflexion (lot P4 du metteur en scène, 23/10) -------------------
# Revue adversariale du 23/10 (I5) : REFLECT_TEMPLATE ne vit plus dans le
# system prompt (Didier promettait une réponse même réflexion morte) — il est
# accroché au tableau de situation frais par StreamingBrain(situation_suffix),
# cf. test_llm_stream.py.

def test_le_prompt_systeme_ne_promet_jamais_de_reflexion():
    for name in personas.persona_names():
        for partner in (None, "David"):
            for move in (False, True):
                prompt = personas.compose_system_prompt(name, partner, move=move)
                assert "Réflexion :" not in prompt
                assert "reflechir" not in prompt
    with pytest.raises(TypeError):
        personas.compose_system_prompt("bougon", reflect=True)


def test_texte_de_reflexion_grave():
    template = personas.REFLECT_TEMPLATE
    # Texte GRAVÉ (spec P4, champ de `dire` depuis S4-a).
    assert ("remplis `demande_au_regisseur` de ton outil `dire` avec la demande, en une phrase. "
            "Tu reprendras la parole de toi-même quand tu auras la réponse.") in template
    assert template.startswith("\nRéflexion : un metteur en scène intérieur t'aide à "
                               "faire avancer l'histoire.")
    assert template.endswith("Sinon, ne remplis pas `demande_au_regisseur`.\n")


# --- « Aller voir » (lot M1, 31/10, dadou_robot_ros/docs/spec-aller-voir.md) ---

# --- « Ce qui t'entoure » (lot O1, 18/11) : la section écrite depuis le tableau des objets ---
from theatre_contrats.objets import Objet, Tableau  # noqa: E402

# La séance du 15/11, Didier à x = 14 cap +x : tableau écrit par didier_perception (valeurs
# gravées dans packages/didier_perception/test/test_tableau.py).
TABLE = Objet(id="carte/table_basse", nom="table_basse", desc="table très basse", x=17.8, y=2.1, distance_m=4.3,
              azimut_deg=28.9, cote="devant", en_vue=True, tour=True, atteignable=True)
POSTER = Objet(id="carte/poster_bizarre", nom="poster_bizarre", desc="poster_bizarre", x=22.4, y=-2.7,
               distance_m=8.8, azimut_deg=-17.8, cote="devant", en_vue=True, tour=True, atteignable=True)
POUBELLE = Objet(id="carte/poubelle_tri", nom="poubelle_tri", x=27.0, y=2.4, distance_m=13.2, azimut_deg=10.5,
                 cote="devant", en_vue=True, tour=True, atteignable=False, par_etapes=True)
CARROUSEL = Objet(id="carte/carrousel", nom="carrousel", desc="manège", x=13.2, y=-2.0, distance_m=2.2,
                  azimut_deg=-111.8, cote="droite", atteignable=True)
ELEPHANT = Objet(id="carte/elephant", nom="elephant", x=8.6, y=-1.4, distance_m=5.6, azimut_deg=-165.5,
                 cote="derriere", atteignable=True)
NEFS = Objet(id="carte/nefs", nom="nefs", x=4.0, y=2.0, distance_m=10.2, azimut_deg=168.7, cote="derriere")
BANC = Objet(id="carte/banc", nom="banc", desc="banc en bois", x=36.2, y=2.5, distance_m=22.3, azimut_deg=6.4,
             cote="devant", tour=True, par_etapes=True)
X14 = Tableau((CARROUSEL, TABLE, ELEPHANT, POSTER, NEFS, POUBELLE, BANC))


def test_entourage_seance_15_11_texte_grave():
    assert personas.entourage_prompt(X14) == (
        "Ce que tu vois de tes yeux en ce moment : rien de reconnu. "
        "Devant toi, mais PAS vu de tes yeux (tu ne le vois pas, tu sais seulement qu'il y a ; à « tu le vois ? », "
        "tu réponds que non ; jamais « je le vois » ni qu'on se regarde) : table_basse (table très basse) à 4 m, un peu à gauche; "
        "poster_bizarre à 9 m, un peu à droite; poubelle_tri à 13 m, un peu à gauche, loin : si on te le demande, "
        "tu y vas par étapes. "
        "Autour de toi, hors de ta vue : carrousel (manège) à 2 m sur ta droite; elephant à 6 m derrière toi. "
        "Tu peux faire le tour de : table_basse, poster_bizarre. "
        "Tu ne peux PAS faire le tour de : carrousel, elephant (eau, mur ou obstacle tout près) : si on te le "
        "demande, dis en personnage que c'est impossible. "
        "Plus loin, tu ne les vois pas d'ici : nefs (à 10 m derrière toi); banc (à 22 m devant toi).")
    # Le banc n'est JAMAIS dit « là » : seulement dans le résumé lointain.
    assert "banc (banc en bois)" not in personas.entourage_prompt(X14)
    # Position pas sûre (ni atteignable ni par étapes) : encore « trop loin pour y aller ».
    incertaine = Objet(id="vu/1", nom="sac", sources=("vu",), repere="odom", x=27.0, y=2.4, distance_m=13.2,
                       azimut_deg=10.5, cote="devant", en_vue=True, sigma_m=1.5, vu_il_y_a_s=0.5)
    assert personas.entourage_prompt(Tableau((incertaine,))) == (
        "Ce que tu vois de tes yeux en ce moment : sac à 13 m, un peu à gauche, trop loin pour y aller. "
        "Tu ne peux PAS faire le tour de : sac (eau, mur ou obstacle tout près) : si on te le demande, "
        "dis en personnage que c'est impossible.")


def test_entourage_droit_devant_et_moins_d_un_metre():
    o = Objet(id="a", nom="plot", distance_m=0.6, azimut_deg=-4.9, cote="devant", en_vue=True, atteignable=True)
    assert personas.entourage_prompt(Tableau((o,))) == (
        "Ce que tu vois de tes yeux en ce moment : rien de reconnu. "
        "Devant toi, mais PAS vu de tes yeux (tu ne le vois pas, tu sais seulement qu'il y a ; à « tu le vois ? », "
        "tu réponds que non ; jamais « je le vois » ni qu'on se regarde) : plot à moins d'un mètre, droit devant. "
        "Tu ne peux PAS faire le tour de : plot" + personas.TOURS_REFUS)


def test_entourage_je_vois_seulement_ce_que_la_camera_a_reconnu():
    """Lot S4-c (T93, étude S4 §5) : « tu vois » = reconnu par la caméra il y a moins de 3 s ;
    un objet de carte dans le champ se dit « pas vu de tes yeux » (09/12 : sans le mot « carte »). Avant, la flaque connue par la
    seule carte était écrite « Ce que tu vois devant toi » (séance du 06/12)."""
    flaque = Objet(id="carte/flaque", nom="flaque", desc="flaque d'eau au sol", distance_m=9.0, azimut_deg=0.0,
                   cote="devant", en_vue=True, tour=True, atteignable=True)
    plot = Objet(id="vu/plot", nom="plot", sources=("vu",), repere="odom", distance_m=3.2, azimut_deg=-12.0,
                 cote="devant", en_vue=True, vu_il_y_a_s=0.4, atteignable=True)
    assert personas.entourage_prompt(Tableau((plot, flaque))) == (
        "Ce que tu vois de tes yeux en ce moment : plot à 3 m, un peu à droite. "
        "Devant toi, mais PAS vu de tes yeux (tu ne le vois pas, tu sais seulement qu'il y a ; à « tu le vois ? », "
        "tu réponds que non ; jamais « je le vois » ni qu'on se regarde) : flaque (flaque d'eau au sol) à 9 m, droit devant. "
        "Tu peux faire le tour de : flaque. "
        "Tu ne peux PAS faire le tour de : plot" + personas.TOURS_REFUS)
    # Vu par la caméra il y a 3 s ou plus : plus « de tes yeux ».
    vieux = Objet(id="vu/plot", nom="plot", sources=("vu",), repere="odom", distance_m=3.2, azimut_deg=-12.0,
                  cote="devant", en_vue=True, vu_il_y_a_s=3.0, atteignable=True)
    assert personas.entourage_prompt(Tableau((vieux,))).startswith(
        "Ce que tu vois de tes yeux en ce moment : rien de reconnu. Devant toi, mais PAS vu de tes yeux")


def test_un_passant_est_vu_et_rien_n_est_dit_d_en_faire_le_tour():
    """T282 : « tu ne peux PAS faire le tour de : passant (eau, mur ou obstacle tout près) » était faux."""
    quelqu_un = Objet(id="passant/1", nom="passant", desc="quelqu'un que tu vois", sources=("vu",), distance_m=4.2,
                      azimut_deg=0.0, cote="devant", en_vue=True, vu_il_y_a_s=0.4, atteignable=True)
    assert personas.entourage_prompt(Tableau((quelqu_un,))) == (
        "Ce que tu vois de tes yeux en ce moment : passant (quelqu'un que tu vois) à 4 m, droit devant.")


def test_entourage_vide_ou_rien_autour():
    assert personas.entourage_prompt(Tableau()) == "" and personas.entourage_prompt(None) == ""
    assert personas.entourage_prompt(Tableau((BANC,))) == (
        "Aucun objet autour de toi en ce moment. Plus loin, tu ne les vois pas d'ici : banc (à 22 m devant toi).")


def test_entourage_plafonne_sans_couper_un_nom():
    # 40 objets en vue aux noms longs : plafond tenu, chaque nom cité ENTIER.
    vus = tuple(Objet(id=f"v{i}", nom=f"objet_au_nom_tres_long_numero_{i:02d}", desc="x" * 50,
                      distance_m=1.0 + i / 10, azimut_deg=0.0, cote="devant", en_vue=True, atteignable=True,
                      tour=True) for i in range(40))
    loin = tuple(Objet(id=f"l{i}", nom=f"lointain_{i:02d}", distance_m=30.0 + i, azimut_deg=0.0, cote="devant")
                 for i in range(20))
    texte = personas.entourage_prompt(Tableau(vus + loin))
    assert len(texte) <= personas.ENTOURAGE_MAX_CHARS == 1200
    cites = re.findall(r"objet_au_nom_tres_long_numero_\d*", texte) + re.findall(r"lointain_\d*", texte)
    assert len(cites) >= 4 and all(re.fullmatch(r"\D+_\d\d", c) for c in cites)
    assert texte.endswith(".")
    assert (personas.ENTOURAGE_VUE_MAX, personas.ENTOURAGE_AUTOUR_MAX, personas.ENTOURAGE_LOIN_MAX) == (6, 4, 6)


def test_le_banc_lointain_reste_cite_dans_une_scene_chargee():
    # Scène de la conversation ratée du 28/12 (T214) : « il y a une lettre sur le banc », banc à 17 m.
    def o(nom, desc, d, a, cote, en_vue=False, tour=False):
        return Objet(id="carte/" + nom, nom=nom, desc=desc, distance_m=d, azimut_deg=a, cote=cote, en_vue=en_vue,
                     tour=tour, atteignable=d <= 10.0, par_etapes=d > 10.0)
    texte = personas.entourage_prompt(Tableau((
        o("table_basse", "table très basse", 2.0, 90.0, "gauche", tour=True),
        o("poster_bizarre", "panneau violet et vert", 3.0, -90.0, "droite", tour=True),
        o("carrousel", "manège rayé au toit pointu", 6.0, 180.0, "derriere"),
        o("poubelle_tri", "trois bacs jaune, vert, gris", 6.0, 15.0, "devant", en_vue=True, tour=True),
        o("nefs", "long hangar au toit bleu", 7.0, 90.0, "gauche"),
        o("pigeon", "petite boule grise sur pied", 12.0, -15.0, "devant", en_vue=True),
        o("banc", "banc en bois", 17.0, 5.0, "devant"))))
    assert texte.endswith(" Plus loin, tu ne les vois pas d'ici : banc (à 17 m devant toi).")


# --- Gestes chiffrés (lot M2, 31/10, spec-aller-voir.md §7) ---

# --- « Faire le tour » (lot M3, 01/11, spec-aller-voir.md §8.2) ---

# --- Tâche en cours (lot M4, 01/11, spec-aller-voir.md §9.4) ---

def test_aucune_expression_toute_faite():
    # 15/11, David : plus aucune formule fétiche. Les listes de tics sont
    # retirées de TOUTES les personnalités, qui demandent des mots neufs.
    for name in personas.PERSONAS:
        prompt = personas.compose_system_prompt(name)
        assert "fétiche" not in prompt.replace("pas de formule fétiche", "")
        assert "bon sang de boulon" not in prompt
        assert "des mots trouvés sur l'instant" in prompt


def test_colere_rare_et_emotions_positives_en_tete():
    """22/11, David : « pas très fan qu'il soit en colère si facilement […] les gens ont déjà
    assez de colère et de peur ». La consigne d'émotion met les émotions positives en tête,
    déclare la colère RARE et brève, et ne donne plus « anger » en exemple ; le bougon râle
    sans vraie colère."""
    from didier_vision.ai.ai_static import AI_PERSONNAGE
    from didier_vision.ai.outils import EMOTIONS
    from didier_vision.ai.personas import PERSONAS
    assert EMOTIONS == ("happy", "love", "surprise", "neutral", "sad", "disgust", "anger")
    assert "La colère (\"anger\") est rare" in AI_PERSONNAGE
    assert "jamais une vraie colère" in PERSONAS["bougon"]


def test_personnalite_de_demarrage_est_le_naif():
    """22/11, David : « naïf par défaut » (Didier émerveillé plutôt que râleur)."""
    from didier_vision.vision_config import config
    assert config["chat_persona"] == "naif"


# --- Réglages de parole, cohérence (28/11) : un seul protocole pour les gestes ---------

def _exemples_json(texte):
    """Les objets JSON écrits en exemple dans le texte (accolades d'un seul niveau) ; les
    gabarits illisibles ({"<clé>": <valeur>}) sont sautés."""
    import json
    out = []
    for m in re.findall(r"\{[^{}]*\}", texte):
        try:
            out.append(json.loads(m))
        except ValueError:
            pass
    return [e for e in out if isinstance(e, dict)]




def test_seance_09_12_didier_n_a_pas_de_carte():
    """Séance du 09/12 : Didier disait « sur ma carte » (repris de « d'après ta carte »). La rue
    n'aura pas de carte : le mot n'apparaît nulle part dans ce que lit la bouche."""
    flaque = Objet(id="carte/flaque", nom="flaque", desc="flaque d'eau au sol", distance_m=9.0, azimut_deg=0.0,
                   cote="devant", en_vue=True, tour=True, atteignable=True)
    for t in (X14, Tableau((flaque,))):
        assert "carte" not in personas.entourage_prompt(t).lower()
    for nom in personas.persona_names():
        for move in (False, True):
            assert "carte" not in personas.compose_system_prompt(nom, "David", move=move).lower(), nom


def test_seance_09_12_ni_roulements_ni_boulons_dans_le_socle_et_le_naif():
    """Séance du 09/12 : 14 répliques sur 71 sur sa mécanique (« boulons », entendu « boutons »).
    La source est retirée du socle (roulements, comparaison à sa mécanique) et du naïf (visser des
    boulons) ; aucun filtre de sortie."""
    for texte in (personas.PERSONA_SOCLE, personas.PERSONAS["naif"]):
        assert "roulement" not in texte and "boulon" not in texte and "ta mécanique" not in texte


def test_t113_opinions_du_socle_sur_des_sujets_qu_on_ne_voit_pas():
    """T113 (banc S4-d, 09/12) : en tour spontané, « je vois surtout du gravier et des pigeons »,
    absents du monde — les exemples d'opinions du socle. Les exemples deviennent des sujets qu'on ne
    voit pas ; aucun filtre de sortie. Le contrat est l'absence des sujets visibles du monde, pas la
    phrase exacte (plafond des comparaisons de texte, D25)."""
    for nom in personas.persona_names():
        prompt = personas.compose_system_prompt(nom).lower()
        assert "pigeon" not in prompt and "gravier" not in prompt, nom
