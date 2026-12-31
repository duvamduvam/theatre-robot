"""Porte sim (lot L1d-2) : l'observateur qui pose les tampons du registre des validations.

Spec : docs/spec-L1-contrats-donnees.md, « L1d », décisions 7 bis et 7 ter. Rien de modifié
n'atteint le vrai robot sans avoir été joué en sim ; la porte ne doit pas être une corvée :
automatique pour tout, à l'œil pour les roues seulement.

L'observateur REGARDE ce qui se joue, quel que soit le déclencheur (page, régisseur, script),
et tamponne `rejeu` quand l'élément a été joué jusqu'au bout sans incident :
- séquence : `animation_state` passe au nom puis revient à "" entre 0,95 × `duration` et
  `duration` + 5 s ; aucune ligne ERROR/CRITICAL nouvelle dans le journal du robot (lu depuis le
  repère noté au départ), journal illisible, tourné ou raccourci = refus ; les nœuds présents au départ
  toujours là ; piste roues : `cmd_vel` reçu pendant le jeu, chaque consigne demandée sur
  `cmd_vel_anim` ressortie du corps sûr sur `cmd_vel_anim_sur`, comptée par SENS de marche (T302), corps
  sûr jamais verrouillé, et au moins un `cmd_vel` non nul si l'une est sortie (`cmd_vel` mêle les autres
  sources : il ne prouve pas la piste, mais resté nul il dit qu'elle n'est pas arrivée aux roues) ; de 1 à 2,5 s après la fin le dernier `cmd_vel` nul, arrivé APRÈS elle (le
  deadman en publie à 20 Hz au repos : son absence dit que la chaîne s'est tue). Seule exception : des
  RECULS retenus parce que l'arrière n'est pas vu (corps sûr armé tout le jeu) laissent tamponner, avec
  l'avertissement `recul_jamais_vu` dans le verdict et dans le tampon ;
- expression : nom reçu sur `face`, `face_sim_node` vivant et sans erreur pendant
  min(`duration`, 10 s), sans autre commande sur `face` ;
- lumière : idem sur `robot_lights` avec `leds_sim_node`. Ce nœud journalise par ROS (/rosout),
  pas dans robot.log ; /rosout n'est pas écouté (règle gravée : aucun abonnement à un nom
  absolu, test_namespace_contract) — ses deux erreurs possibles (JSON invalide, séquence
  inconnue) dépendent du message, que l'observateur vérifie lui-même contre le disque.
Empreinte déjà au registre, mêmes avertissements → aucune écriture (la fumée ne salit rien).

Validation à l'œil des roues (`valider_roues`) : acceptée seulement si le tampon `rejeu` de la
séquence égale son empreinte actuelle — on ne valide pas une trajectoire qu'on n'a pas vue.

Avis de David sur un bug joué (`donner_avis`, lot B2 bis) : même demande avec `avis` et `note` en
plus. Il se pose À CÔTÉ des tampons, attaché à l'empreinte du fichier ; ce n'en est pas un (jamais
exigé par la porte, et il n'exige pas de rejeu : « à refaire » se dit d'un bug coupé en route).

Le registre ne s'écrit qu'en sim : `Observateur` refuse de se construire hors domaine 43.
Logique pure (horloge injectée, en millisecondes) ; le nœud ROS (validation_sim_node) ne fait
que brancher les topics. Testé sans ROS : packages/didier_web/test/test_validation_sim.py.
"""
import json
import math
import os
import re
from collections import Counter

from theatre_contrats import bugs_joues, donnees
from theatre_contrats.domaine import DOMAINE_SIM, est_sim

# Fenêtre d'un jeu complet (décision 7 bis).
FRACTION_MIN = 0.95
MARGE_FIN_MS = 5_000
ATTENTE_ARRET_ROUES_MS = 1_000
# Sans arrêt observé à 1 s, attendre encore : le deadman compte 0,4 s de SIM, et la sim descend à 0,45 du
# temps réel (1 s de sim = 2,2 s d'ici).
ATTENTE_ARRET_ROUES_MAX_MS = 2_500
# Consignes d'un même sens qui peuvent manquer à la sortie du corps sûr : ses files n'en gardent qu'une (T307), une
# sim chargée en perd une sans que rien n'ait été retenu. Jamais la seule d'un sens, ni la majorité.
SORTIES_PERDUES_MAX = 1
TENUE_MAX_MS = 10_000  # expression et lumière : min(duration, 10 s)

# Nœuds dont l'absence en fin de jeu empêche le tampon (s'ils étaient là au départ).
# L2b : `animations_node` = le nom donné par robot_app.launch.py (le vrai bringup tourne en sim).
NOEUDS_SURVEILLES = ("animations_node", "face_sim_node", "leds_sim_node", "servos_sim_node",
                     "catalogue_node", "data_edit_node", "twist_deadman", "twist_mux", "wheels_bridge")
NOEUD_VISAGE = "face_sim_node"
NOEUD_LUMIERES = "leds_sim_node"

# Codes de verdict, GRAVÉS (test_validation_sim.py) ; ok = tamponnee, deja_tamponnee,
# roues_validees, deja_validees, avis_note.
CODES_REJEU = ("tamponnee", "deja_tamponnee", "interrompue", "trop_longue", "erreur_journal",
               "noeud_absent", "roues_sans_cmd_vel", "roues_non_arretees", "absente", "homonyme",
               "erreur_ecriture")
CODES_ROUES = ("roues_validees", "deja_validees", "non_rejouee", "version_changee", "sans_roues",
               "absente", "nom_invalide", "payload_invalide", "erreur_ecriture")
CODES_AVIS = ("avis_note", "avis_invalide", "pas_un_bug", "absente", "nom_invalide", "payload_invalide",
              "erreur_ecriture")
CODES_OK = ("tamponnee", "deja_tamponnee", "roues_validees", "deja_validees", "avis_note")
# Avertissement d'un tampon posé quand même (GRAVÉ) : la page et le registre le gardent.
RECUL_JAMAIS_VU = "recul_jamais_vu"
DETAILS_MAX = 20
DETAIL_LONGUEUR_MAX = 300

# Ligne de niveau ERROR ou CRITICAL du journal du robot (format de LoggingConf :
# « … |<numéro de ligne>: ERROR<couleur> message »).
MOTIF_ERREUR = re.compile(r"\|\d+: (ERROR|CRITICAL)")

# Journal du robot : config[LOGGING_FILE_NAME] de didier_core (égalité gravée par test).
JOURNAL_ROBOT = "/home/ros2_ws/log/robot.log"


def domaine_autorise(environ):
    """Vrai seulement si ROS_DOMAIN_ID vaut 43 (simulation, lu par le contrat, D12). Absent ou
    illisible = refusé."""
    return est_sim(environ.get("ROS_DOMAIN_ID"))


def verdict(kind, name, code, detail=(), id_demande=None, empreinte=None, avertissements=()):
    """Message publié sur `validation_sim` : {kind, name, ok, code, detail} (+ id d'une demande,
    + empreinte de la version jouée pour un tampon : la page la rend avec sa validation, T296 ;
    + avertissements s'il y en a)."""
    v = {"kind": kind, "name": name, "ok": code in CODES_OK, "code": code,
         "detail": [str(d)[:DETAIL_LONGUEUR_MAX] for d in list(detail)[:DETAILS_MAX]]}
    if id_demande is not None:
        v["id"] = id_demande
    if empreinte is not None:
        v["empreinte"] = empreinte
    if avertissements:
        v["avertissements"] = list(avertissements)
    return v


# ================================================================ journal du robot
class Journal:
    """Lecture du journal du robot à partir d'un repère (inode, taille en OCTETS : il porte des accents)."""

    def __init__(self, chemin):
        self.chemin = chemin

    def repere(self):
        try:
            infos = os.stat(self.chemin)
        except OSError:
            return None
        return infos.st_ino, infos.st_size

    def erreurs_depuis(self, repere, filtre=None):
        """Lignes ERROR/CRITICAL écrites depuis `repere` (contenant `filtre` s'il est donné). Journal
        illisible, absent au départ, tourné ou raccourci depuis : une ligne qui le dit, jamais une liste
        vide (« pas lu » n'est pas « sans erreur »)."""
        try:
            with open(self.chemin, "rb") as f:
                infos = os.fstat(f.fileno())
                if repere is None or infos.st_ino != repere[0] or infos.st_size < repere[1]:
                    return ["journal absent au départ, tourné ou raccourci pendant le jeu : erreurs non lues"]
                f.seek(repere[1])
                texte = f.read().decode("utf-8", errors="replace")
        except OSError as e:
            return ["journal illisible : {} : {}".format(type(e).__name__, e)]
        return [ligne for ligne in texte.splitlines()
                if MOTIF_ERREUR.search(ligne) and (filtre is None or filtre in ligne)]


def demande_mouvement(piste):
    """Vrai si la piste `wheels` ([[instant, [gauche, droite]], …]) porte une consigne non nulle."""
    return any(image[1] not in ([0, 0], "stop") for image in piste or [])


ARRET = (0, 0)


def sens(v, w):
    """Sens de marche d'une consigne : (signe de l'avance, signe de la rotation), ou None si non finie. Le
    corps sûr garde la courbure : ce qu'il laisse passer garde son sens."""
    if not (math.isfinite(v) and math.isfinite(w)):
        return None
    return tuple(0 if abs(x) < 1e-6 else (1 if x > 0 else -1) for x in (v, w))


def sens_ecrits(piste):
    """Les sens demandés par la piste `wheels`. L'image posée à 100 % de la durée ne compte pas : la fin de la
    séquence passe avant elle (T178), elle n'est jamais demandée."""
    return {sens(image[1][0] + image[1][1], image[1][1] - image[1][0]) for image in piste or []
            if image[0] < 1 and isinstance(image[1], list)} - {ARRET}


def dire_sens(plusieurs):
    avance, rotation = {1: "avance", -1: "recul"}, {1: "rotation à gauche", -1: "rotation à droite"}
    return ", ".join(" + ".join(filter(None, (avance.get(v), rotation.get(w)))) for v, w in sorted(plusieurs))


# ================================================================ registre (écriture, sim seulement)
def resoudre_sequence(data_dir, nom_nu):
    """Chemins `<dossier>/<nom>` des fichiers de séquence dont le nom nu est `nom_nu` : le
    chargeur du robot indexe par nom nu, `animation_state` ne porte que lui."""
    racine = os.path.join(str(data_dir), donnees.DOSSIER_SEQUENCES)
    return sorted(nom for kind, nom in donnees.elements(data_dir)
                  if kind == "sequence" and nom.split("/")[-1] == nom_nu
                  and os.path.isfile(os.path.join(racine, nom + ".json")))


def sans_orphelines(registre, data_dir):
    """Nouveau registre sans les entrées dont l'élément n'existe plus (effacé ou renommé par
    git) : retirer un tampon ne valide rien. Appliqué à chaque écriture de l'observateur."""
    orphelines = set(donnees.orphelines(data_dir, registre))
    resultat = json.loads(json.dumps(registre))
    for kind, nom in orphelines:
        del resultat[kind][nom]
    return resultat


def poser_rejeu(registre, kind, nom, empreinte, avertissements=()):
    """Nouveau registre : tampon `rejeu` posé avec ses avertissements (ceux de l'ancien tombent), les
    autres champs de l'entrée (roues) gardés."""
    resultat = json.loads(json.dumps(registre))
    entree = dict(resultat.setdefault(kind, {}).get(nom, {}))
    entree["rejeu"] = empreinte
    entree.pop("avertissements", None)
    if avertissements:
        entree["avertissements"] = list(avertissements)
    resultat[kind][nom] = entree
    return resultat


def poser_roues(registre, nom, empreinte_roues, origine):
    """Nouveau registre : tampon `roues` et son origine (`sim` ou `heritee`) posés."""
    resultat = json.loads(json.dumps(registre))
    entree = dict(resultat.setdefault("sequence", {}).get(nom, {}))
    entree["roues"] = empreinte_roues
    entree["origine_roues"] = origine
    resultat["sequence"][nom] = entree
    return resultat


def poser_avis(registre, nom, valeur, note, empreinte):
    """Nouveau registre : avis de David posé (il remplace le précédent), tampons gardés."""
    resultat = json.loads(json.dumps(registre))
    entree = dict(resultat.setdefault("sequence", {}).get(nom, {}))
    entree["avis"] = {"valeur": valeur, "note": note, "empreinte": empreinte}
    resultat["sequence"][nom] = entree
    return resultat


def ecrire_registre(data_dir, registre):
    """Écriture atomique du registre (décision 7 bis) : temporaire sous json/backup/.tmp/
    (jamais à côté des fichiers lus par les chargeurs), fsync, os.replace, fsync du dossier,
    propriétaire de json/ (rien n'appartient à root dans l'arbre du PC)."""
    d = str(data_dir)
    cible = os.path.join(d, donnees.FICHIER_REGISTRE)
    json_dir = os.path.join(d, "json")
    tmp_dir = os.path.join(d, "json", "backup", ".tmp")
    proprietaire = os.stat(json_dir)
    crees = [p for p in (os.path.join(d, "json", "backup"), tmp_dir) if not os.path.isdir(p)]
    os.makedirs(tmp_dir, exist_ok=True)
    tmp = os.path.join(tmp_dir, "validations-sim.{}".format(os.getpid()))
    try:
        with open(tmp, "wb") as f:
            f.write(donnees.serialiser_registre(registre))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, cible)
        fd = os.open(json_dir, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    for chemin in crees + [cible]:
        try:
            os.chown(chemin, proprietaire.st_uid, proprietaire.st_gid)
        except (PermissionError, FileNotFoundError):
            pass


# ================================================================ l'observateur
class Observateur:
    """Suit ce qui se joue et rend des verdicts. Chaque méthode d'événement reçoit `t` (ms,
    horloge monotone du nœud) et rend la liste des verdicts produits (souvent vide).

    `journal` : un Journal ; `noeuds` : fonction sans argument rendant les noms (nus) des
    nœuds vivants ; `environ` : l'environnement du processus (garde du domaine)."""

    def __init__(self, data_dir, journal, noeuds, environ):
        if not domaine_autorise(environ):
            raise RuntimeError("validation_sim refuse de démarrer : ROS_DOMAIN_ID={!r}, le registre ne "
                               "s'écrit qu'en simulation ({})".format(environ.get("ROS_DOMAIN_ID"), DOMAINE_SIM))
        self.data_dir = str(data_dir)
        self.journal = journal
        self.noeuds = noeuds
        self.sequence = None     # jeu de séquence en cours
        self.fin_roues = None    # séquence à roues terminée, en attente du cmd_vel nul
        self.affichages = {}     # "face" / "robot_lights" -> affichage en cours
        self.dernier_cmd_vel = None  # (t, nul)
        self.etat_corps_sur = None   # dernier corps_sur/etat (latché : connu avant le jeu)

    # ------------------------------------------------------------ entrées brutes
    def cmd_vel(self, t, nul):
        """`nul` : True, False, ou None pour un Twist non fini (ni mouvement, ni arrêt)."""
        self.dernier_cmd_vel = (t, nul)
        if self.sequence is not None:
            self.sequence["cmd_vel"].add(nul)
        return []

    def roues_anim(self, cote, v, w):
        """`cote` : "demande" (cmd_vel_anim) ou "sortie" (cmd_vel_anim_sur) du corps sûr."""
        if self.sequence is not None:
            self.sequence[cote][sens(v, w)] += 1
        return []

    def corps_sur(self, etat):
        """`corps_sur/etat` : l'objet JSON décodé."""
        self.etat_corps_sur = etat
        if self.sequence is not None:
            self.sequence["corps_sur"].append(etat)
        return []

    # ------------------------------------------------------------ séquences
    def etat_animation(self, t, nom):
        verdicts = []
        if self.sequence is not None:
            jeu, self.sequence = self.sequence, None
            ecoule = t - jeu["t"]
            if nom:  # un autre départ (ou le même nom republié) coupe le jeu en cours
                verdicts.append(self._refus(jeu, "interrompue", "relancée ou remplacée par {!r} après {} ms"
                                            .format(nom, ecoule)))
            elif ecoule < FRACTION_MIN * jeu["duree"]:
                verdicts.append(self._refus(jeu, "interrompue", "arrêtée après {} ms sur {} ms".format(
                    ecoule, jeu["duree"])))
            elif ecoule > jeu["duree"] + MARGE_FIN_MS:
                verdicts.append(self._refus(jeu, "trop_longue", "finie après {} ms pour {} ms".format(
                    ecoule, jeu["duree"])))
            elif jeu["roues"]:
                jeu["fin"] = t
                self.fin_roues = jeu
            else:
                verdicts.append(self._conclure(jeu, t))
        if nom:
            verdicts += self._debut_sequence(t, nom)
        return verdicts

    def _debut_sequence(self, t, nom):
        if nom == donnees.SEQUENCE_GESTE_LIBRE:
            return []       # geste composé (T251) : pas de fichier, rien à tamponner
        chemins = resoudre_sequence(self.data_dir, nom)
        if not chemins:
            return [verdict("sequence", nom, "absente", ["aucun fichier json/sequences/*/{}.json".format(nom)])]
        if len(chemins) > 1:
            # Le chargeur n'en garde qu'un (ordre du système de fichiers) et animation_state ne dit
            # pas lequel : on ne tamponne pas ce qu'on ne sait pas avoir vu.
            return [verdict("sequence", nom, "homonyme", ["même nom dans {}".format(", ".join(chemins))])]
        chemin = chemins[0]
        with open(os.path.join(self.data_dir, donnees.DOSSIER_SEQUENCES, chemin + ".json"), encoding="utf-8") as f:
            sequence = json.load(f)
        self.sequence = {"kind": "sequence", "name": chemin, "t": t,
                         "duree": sequence.get("duration"),
                         "roues": bool(sequence.get("wheels")),
                         "mouvement": demande_mouvement(sequence.get("wheels")),
                         "ecrits": sens_ecrits(sequence.get("wheels")),
                         "cmd_vel": set(),   # les `nul` reçus pendant le jeu
                         "demande": Counter(), "sortie": Counter(),   # consignes par sens, autour du corps sûr
                         "corps_sur": [self.etat_corps_sur],
                         "empreinte": donnees.empreinte_contenu("sequence", chemin, self.data_dir),
                         "repere": self.journal.repere(),
                         "noeuds": self._noeuds_surveilles()}
        return []

    def _conclure(self, jeu, t):
        erreurs = self.journal.erreurs_depuis(jeu["repere"])
        if erreurs:
            return self._refus(jeu, "erreur_journal", erreurs)
        absents = sorted(set(jeu["noeuds"]) - set(self._noeuds_surveilles()))
        if absents:
            return self._refus(jeu, "noeud_absent", absents)
        avertissements = []
        if jeu["roues"]:
            refus = self._refus_roues(jeu, t)
            if refus:
                return self._refus(jeu, *refus)
            if self._retenus(jeu):
                avertissements.append(RECUL_JAMAIS_VU)
        return self._tamponner(jeu, avertissements)

    def _arret_vu(self, jeu):
        return self.dernier_cmd_vel is not None and self.dernier_cmd_vel[1] is True \
            and self.dernier_cmd_vel[0] >= jeu["fin"]

    @staticmethod
    def _retenus(jeu):
        """Les sens demandés au corps sûr et jamais ressortis, ou trop peu (il rend une sortie par entrée)."""
        return {s for s, n in jeu["demande"].items() if s != ARRET
                and (not jeu["sortie"][s] or n - jeu["sortie"][s] > SORTIES_PERDUES_MAX)}

    def _refus_roues(self, jeu, t):
        """(code, détail) si rien ne prouve le mouvement pendant le jeu, ou l'arrêt après (T302, T305)."""
        if not jeu["cmd_vel"]:
            return "roues_sans_cmd_vel", "aucun cmd_vel reçu pendant le jeu (chaîne roues lancée ?)"
        if not self.dernier_cmd_vel[1]:
            return "roues_non_arretees", ("dernier cmd_vel non nul {} ms après la fin ; route ON : il a pu "
                                          "reprendre sa route, rejouer route OFF").format(t - jeu["fin"])
        if None in jeu["cmd_vel"] | set(jeu["demande"]) | set(jeu["sortie"]):
            return "roues_sans_cmd_vel", "consigne non finie (NaN ou infini) pendant le jeu"
        demandes = set(jeu["demande"]) - {ARRET}
        absents = jeu["ecrits"] - demandes
        if absents or (jeu["mouvement"] and not demandes):
            return "roues_sans_cmd_vel", "écrit dans la piste, jamais demandé sur cmd_vel_anim : {}".format(
                dire_sens(absents) or "aucun mouvement")
        if demandes and any(isinstance(e, dict) and e.get("etat") != "ARME" for e in jeu["corps_sur"]):
            return "roues_sans_cmd_vel", "corps sûr verrouillé ou pas armé pendant le jeu"
        retenus = self._retenus(jeu)
        if retenus and not self._reculs_aveugles(jeu, retenus):
            return "roues_sans_cmd_vel", ("demandé sur cmd_vel_anim, pas ou trop peu vu sur cmd_vel_anim_sur : {} "
                                          "(corps sûr absent, obstacle ?)").format(dire_sens(retenus))
        if set(jeu["sortie"]) - {ARRET} and False not in jeu["cmd_vel"]:
            return "roues_sans_cmd_vel", ("sorti du corps sûr, jamais arrivé sur cmd_vel (télécommande armée, "
                                          "plus prioritaire ?)")
        if not self._arret_vu(jeu):
            return "roues_non_arretees", "aucun cmd_vel reçu après la fin : arrêt non observé"
        return None

    @staticmethod
    def _reculs_aveugles(jeu, retenus):
        """Vrai si seuls des reculs ont été retenus, par un corps sûr qui répondait, armé pendant TOUT le jeu
        et qui ne voit pas derrière."""
        return all(v < 0 for v, _ in retenus) and bool(jeu["sortie"]) and all(
            isinstance(e, dict) and e.get("etat") == "ARME" and isinstance(e.get("vue"), dict)
            and e["vue"].get("arriere") is False for e in jeu["corps_sur"])

    # ------------------------------------------------------------ expressions et lumières
    def commande(self, t, topic, valeur):
        """Message reçu sur `face` ou `robot_lights` (valeur JSON décodée)."""
        verdicts = []
        en_cours = self.affichages.pop(topic, None)
        if en_cours is not None:
            verdicts.append(self._refus(en_cours, "interrompue", "autre commande {!r} après {} ms".format(
                valeur, t - en_cours["t"])))
        kind = "expression" if topic == "face" else "lumiere"
        if isinstance(valeur, str):
            fichier = donnees.FICHIERS_A_ENTREES[kind]
            with open(os.path.join(self.data_dir, fichier), encoding="utf-8") as f:
                entree = json.load(f).get(valeur)
            if isinstance(entree, dict):
                duree = entree.get("duration")
                tenue = min(duree, TENUE_MAX_MS) if donnees.est_nombre(duree) and duree > 0 else TENUE_MAX_MS
                noeud = NOEUD_VISAGE if kind == "expression" else NOEUD_LUMIERES
                self.affichages[topic] = {"kind": kind, "name": valeur, "t": t, "tenue": tenue, "noeud": noeud,
                                          "empreinte": donnees.empreinte_contenu(kind, valeur, self.data_dir),
                                          "repere": self.journal.repere()}
        return verdicts

    def _conclure_affichage(self, jeu, t):
        if jeu["noeud"] not in self.noeuds():
            return self._refus(jeu, "noeud_absent", [jeu["noeud"]])
        erreurs = self.journal.erreurs_depuis(jeu["repere"], filtre=jeu["noeud"])
        if erreurs:
            return self._refus(jeu, "erreur_journal", erreurs)
        return self._tamponner(jeu, [])

    # ------------------------------------------------------------ horloge
    def tic(self, t):
        """Appelé périodiquement : conclut ce qui a assez duré."""
        verdicts = []
        attente = None if self.fin_roues is None else t - self.fin_roues["fin"]
        if attente is not None and (attente >= ATTENTE_ARRET_ROUES_MAX_MS or (
                attente >= ATTENTE_ARRET_ROUES_MS and self._arret_vu(self.fin_roues))):
            jeu, self.fin_roues = self.fin_roues, None
            verdicts.append(self._conclure(jeu, t))
        for topic in list(self.affichages):
            jeu = self.affichages[topic]
            if t - jeu["t"] >= jeu["tenue"]:
                del self.affichages[topic]
                verdicts.append(self._conclure_affichage(jeu, t))
        return verdicts

    # ------------------------------------------------------------ demandes de la page
    def demande(self, brut):
        """Demande reçue sur `validation_sim_demande` : avis sur un bug si elle porte `avis`,
        validation des roues sinon."""
        try:
            demande = json.loads(brut)
        except (TypeError, ValueError):
            demande = None
        if isinstance(demande, dict) and "avis" in demande:
            return self.donner_avis(demande)
        return self.valider_roues(brut)

    # ------------------------------------------------------------ avis de David sur un bug joué
    def donner_avis(self, demande):
        """Demande `{id, name, avis, note}` (boutons « Garder » et « À refaire »)."""
        id_demande, nom = demande.get("id"), demande.get("name")
        if not isinstance(id_demande, str):
            return verdict("sequence", None, "payload_invalide", ["objet JSON {id, name, avis, note} attendu"])
        if not donnees.nom_valide("sequence", nom):
            return verdict("sequence", nom, "nom_invalide", ["<dossier>/<nom> attendu"], id_demande)
        valeur, note = demande["avis"], demande.get("note")
        if not bugs_joues.avis_valide(valeur, note):
            return verdict("sequence", nom, "avis_invalide", ["avis parmi {} et note de {} caractères au plus".format(
                ", ".join(bugs_joues.AVIS), bugs_joues.NOTE_MAX_CHARS)], id_demande)
        chemin = os.path.join(self.data_dir, donnees.DOSSIER_SEQUENCES, nom + ".json")
        if not os.path.isfile(chemin):
            return verdict("sequence", nom, "absente", [], id_demande)
        with open(chemin, encoding="utf-8") as f:
            sequence = json.load(f)
        if not bugs_joues.est_bug_joue(sequence):
            return verdict("sequence", nom, "pas_un_bug", [], id_demande)
        try:
            registre = poser_avis(donnees.lire_registre(self.data_dir), nom, valeur, note, donnees.empreinte(sequence))
            ecrire_registre(self.data_dir, sans_orphelines(registre, self.data_dir))
        except (OSError, ValueError) as e:
            return verdict("sequence", nom, "erreur_ecriture", ["{} : {}".format(type(e).__name__, e)], id_demande)
        return verdict("sequence", nom, "avis_note", [valeur], id_demande)

    # ------------------------------------------------------------ validation à l'œil des roues
    def valider_roues(self, brut):
        """Demande `{id, name}` reçue sur `validation_sim_demande` (bouton « Valider les roues
        pour le robot ») ; rend le verdict, avec l'id recopié. `empreinte` (facultative) = la version
        que David a vue : si le fichier a changé depuis, refus, même si la nouvelle a été jouée."""
        try:
            demande = json.loads(brut)
        except (TypeError, ValueError):
            demande = None
        if not isinstance(demande, dict) or not isinstance(demande.get("id"), str):
            return verdict("sequence", None, "payload_invalide", ["objet JSON {id, name} attendu"])
        id_demande, nom = demande["id"], demande.get("name")
        if not donnees.nom_valide("sequence", nom):
            return verdict("sequence", nom, "nom_invalide", ["<dossier>/<nom> attendu"], id_demande)
        chemin = os.path.join(self.data_dir, donnees.DOSSIER_SEQUENCES, nom + ".json")
        if not os.path.isfile(chemin):
            return verdict("sequence", nom, "absente", [], id_demande)
        with open(chemin, encoding="utf-8") as f:
            sequence = json.load(f)
        roues = donnees.empreinte_roues(sequence)
        if roues is None:
            return verdict("sequence", nom, "sans_roues", ["piste wheels vide ou absente"], id_demande)
        registre = donnees.lire_registre(self.data_dir)
        entree = registre["sequence"].get(nom, {})
        actuelle = donnees.empreinte_contenu("sequence", nom, self.data_dir)
        if "empreinte" in demande and demande["empreinte"] != actuelle:
            return verdict("sequence", nom, "version_changee",
                           ["le fichier a changé depuis que tu l'as vue : rejoue-la"], id_demande)
        if entree.get("rejeu") != actuelle:
            return verdict("sequence", nom, "non_rejouee",
                           ["la version actuelle n'a pas été jouée jusqu'au bout en sim"], id_demande)
        avertissements = entree.get("avertissements", ())   # David valide en sachant ce qu'il n'a pas vu
        if entree.get("roues") == roues and entree.get("origine_roues") == "sim":
            return verdict("sequence", nom, "deja_validees", [], id_demande, avertissements=avertissements)
        try:
            ecrire_registre(self.data_dir, sans_orphelines(poser_roues(registre, nom, roues, "sim"), self.data_dir))
        except OSError as e:
            return verdict("sequence", nom, "erreur_ecriture", ["{} : {}".format(type(e).__name__, e)], id_demande)
        return verdict("sequence", nom, "roues_validees", [], id_demande, avertissements=avertissements)

    # ------------------------------------------------------------ outils
    def _noeuds_surveilles(self):
        presents = set(self.noeuds())
        return [n for n in NOEUDS_SURVEILLES if n in presents]

    def _refus(self, jeu, code, detail):
        if isinstance(detail, str):
            detail = [detail]
        return verdict(jeu["kind"], jeu["name"], code, detail)

    def _tamponner(self, jeu, avertissements):
        """Tampon posé si l'empreinte du jeu n'y est pas déjà avec les mêmes avertissements (registre relu :
        jamais d'écrasement d'une écriture faite entre-temps)."""
        registre = donnees.lire_registre(self.data_dir)
        entree = registre[jeu["kind"]].get(jeu["name"], {})
        if entree.get("rejeu") == jeu["empreinte"] and entree.get("avertissements", []) == avertissements:
            return verdict(jeu["kind"], jeu["name"], "deja_tamponnee", empreinte=jeu["empreinte"],
                           avertissements=avertissements)
        try:
            ecrire_registre(self.data_dir, sans_orphelines(
                poser_rejeu(registre, jeu["kind"], jeu["name"], jeu["empreinte"], avertissements), self.data_dir))
        except OSError as e:
            return self._refus(jeu, "erreur_ecriture", "{} : {}".format(type(e).__name__, e))
        return verdict(jeu["kind"], jeu["name"], "tamponnee", empreinte=jeu["empreinte"], avertissements=avertissements)
