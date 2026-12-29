"""Aucun nom de topic n'est absolu : au lot L1b chaque robot aura son
namespace, et un nom en « /… » y échapperait (il viserait TOUS les robots)."""
from theatre_contrats import topics


def _noms_de_topics():
    return {nom: valeur for nom, valeur in vars(topics).items()
            if nom.isupper() and isinstance(valeur, str)}


def test_aucun_topic_absolu():
    absolus = {n: v for n, v in _noms_de_topics().items() if v.startswith("/")}
    assert absolus == {}


def test_topics_de_la_vision_graves():
    # Valeurs DE FIL : sans namespace, elles se résolvent en /vision/... comme
    # les anciens noms absolus (calibre-distance.sh, docs, `ros2 topic pub` à la main).
    assert topics.VISION_PERSON == "vision/person"
    assert topics.VISION_PERSON_BOX == "vision/person_box"
    assert topics.VISION_STATUS == "vision/status"
    assert topics.DESIGNATE == "designate"        # L4a-2 : lu par person_tracker_node, écrit par la télécommande


def test_topics_du_jeu_graves():
    # Lot A1 (sélecteur de jeu) : valeurs DE FIL, partagées avec la page scène
    # (didier_web) et le remap du régisseur (rehearsal.launch.py, toujours depuis L5-3).
    assert topics.JEU_CONSOLE == "jeu/console"
    assert topics.JEU_INTENTION == "jeu/intention"
    assert topics.JEU_CHAT_MOVE == "jeu/chat_move"
    assert topics.JEU_JOURNAL == "jeu/journal"
    # Lot I0 (étude improvisation) : valeurs DE FIL, partagées avec la page scène (I2) et la
    # réflexion (I3).
    assert topics.JEU_IMPRO == "jeu/impro"
    assert topics.JEU_IMPRO_STATE == "jeu/impro_state"
    assert topics.JEU_PROPOSITION == "jeu/proposition"
    assert topics.JEU_REPERTOIRE == "jeu/repertoire"


def test_topics_catalogue_graves():
    # Lot L1c : valeurs DE FIL, lues par la page scène (deploy_sha), la
    # télécommande et validate-catalogue.sh.
    assert topics.CATALOGUE == "catalogue"
    assert topics.DEPLOY_SHA == "deploy_sha"


def test_topics_edition_graves():
    # Lot L1d : valeurs DE FIL, partagées avec la page scène (L1d-3), le rechargement à
    # chaud des nœuds du robot et validate-data-edit.sh.
    assert topics.DATA_EDIT == "data_edit"
    assert topics.DATA_EDIT_RESULT == "data_edit_result"


def test_topics_porte_sim_graves():
    # Lot L1d-2 : valeurs DE FIL, partagées avec la page scène (L1d-3), l'observateur
    # validation_sim_node, animations_node (refus) et machines/sim/rejouer-modifiees.sh.
    assert topics.VALIDATION_SIM == "validation_sim"
    assert topics.VALIDATION_SIM_DEMANDE == "validation_sim_demande"
    assert topics.ROUES_REFUSEES == "roues_refusees"


def test_topics_seance_et_telecommande_graves():
    # Lot L4a : valeurs DE FIL. rehearsal/* sont écrits par didier_rehearsal (égalité gravée côté
    # cœur, test_rehearsal_state.py) ; telecommande/etat par telecommande_core.
    assert topics.REHEARSAL_CMD == "rehearsal/cmd"
    assert topics.REHEARSAL_STATE == "rehearsal/state"
    # L5-2b : la voix et les points d'intérêt du régisseur (contrat seul).
    assert topics.REHEARSAL_CHAT_MOVE == "rehearsal/chat_move"
    assert topics.REHEARSAL_CHAT_MOVE_REPLY == "rehearsal/chat_move_reply"
    assert topics.REHEARSAL_POI_EVENT == "rehearsal/poi_event"
    assert topics.TELECOMMANDE_ETAT == "telecommande/etat"
    assert topics.TELECOMMANDE_SIM_TOUCHER == "telecommande/sim/toucher"
    assert topics.TELECOMMANDE_SIM_MANCHE == "telecommande/sim/manche"
    assert topics.TELECOMMANDE_SIM_FIGER == "telecommande/sim/figer"
    assert topics.TICKET == "ticket"
    assert topics.CMD_VEL_REMOTE == "cmd_vel_remote"
    assert topics.ROUES_BATTEMENT == "roues/battement"        # L4d-1a : twist_deadman -> télécommande


def test_cmd_vel_remote_est_l_entree_du_mux():
    """Valeur de fil gravée avec la configuration du mux : une entrée renommée là-bas ferait taire
    la télécommande sans qu'aucun test ne rougisse ici."""
    import pathlib
    mux = (pathlib.Path(__file__).resolve().parents[2] / "didier_drive" / "config" / "twist_mux.yaml")
    assert "topic: cmd_vel_remote" in mux.read_text(encoding="utf-8")


def test_valeurs_de_la_seance_gravees():
    from theatre_contrats import seance
    assert seance.SEANCES == ("attente", "en_cours", "terminee")
    assert (seance.ATTENTE, seance.EN_COURS, seance.TERMINEE) == ("attente", "en_cours", "terminee")


def test_nombre_de_topics_grave():
    # 10 organes + 6 StringTime hors organes + 3 perception + 4 jeu (lot A1)
    # + 2 catalogue/version (lot L1c) + 2 édition (lot L1d) + 3 porte sim (lot L1d-2)
    # + 1 scene/objets (lot O0, 18/11 ; les objets proches du sélecteur du 15/11 sont supprimés en O1)
    # + 7 corps sûr (lot A0-4, 20/11 : scan, trois sorties _sur, battement, état, réarmement)
    # + 4 improvisation (lot I0, 22/11 : impro, impro_state, proposition, repertoire)
    # + 1 corps/etat (lot S2a, 27/11 : l'état du corps écrit par le sélecteur)
    # + 3 sono (lot L3a, 28/11 : sono/audio, sono/relais, sono/etat — premier appareil du registre).
    # + 6 (lot L4a, 29/11 : rehearsal/cmd, rehearsal/state, telecommande/etat, telecommande/sim/toucher,
    # ticket, cmd_vel_remote).
    # + 1 designate (lot L4a-2, 29/11 : topic ancien de la vision, nommé pour que la télécommande l'écrive).
    # + 2 (lot L4b, 29/11 : telecommande/sim/manche, telecommande/sim/figer — sim seulement).
    # + 1 roues/battement (lot L4d-1a, 30/11 : le signal de vie de twist_deadman).
    # + 3 (lot L5-2b, 05/12 : rehearsal/chat_move, rehearsal/chat_move_reply, rehearsal/poi_event).
    # + 2 (lot T101, 15/12 : scene/partenaire, sim/partenaire_cmd — le partenaire de scène en sim).
    # + 1 bouche (T198, 26/12 : la bouche suit la voix, à part des animations).
    # + 1 e_stop (T177, 28/12 : l'arrêt d'urgence, lu aussi par animations_node et servo_node).
    # + 3 (robot suiveur, 29/12 : follow, follow_state, route_state ; seul follow_state est nouveau sur le fil).
    # + 1 (29/12, spec-suiveur-sim.md §3 bis : follow_info, ce que fait le suivi, pour la page).
    # + 1 route (T230, 29/12 : topic ancien du régisseur, nommé pour « suis-moi » dit ou tapé).
    assert len(_noms_de_topics()) == 68
