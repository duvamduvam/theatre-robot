"""Le RÉPERTOIRE de Didier : ce qu'il peut jouer (spec A1 §2, §8.4).

- Séquences : json/sequences/**.json qui ont une clé `types`, SAUF celles de
  `bugs/` (séquences du spectacle à roues, pas du jeu), SAUF les BUGS JOUÉS
  (`bugs-joues/` et tout type "bug-joue" : lot I0, ils passent par `bugs_joues()`
  et ses garanties, jamais par un emploi ordinaire) et SAUF toute séquence qui a une
  piste `wheels` NON VIDE : A1 n'a pas de corps sûr, rien ne doit bouger les
  roues hors des verrous du sélecteur (une piste roues de séquence passe en
  prio 10 du twist_mux, sans fatigue, sans superviseur, sans « stop »).
- Nom d'une séquence = nom du fichier sans .json : c'est la clé que
  animations_node résout (robot/actions/abstract_json_actions.py).
- Nom porté aussi par une séquence écartée : refusée (`ambigues`).
- Emploi d'une séquence = premier type de reglages `emplois` (dans l'ordre du
  réglage : bonjour -> accueil, random -> spontanee…) qu'elle porte ; aucun =
  « sans emploi ».
- Vocabulaire de déplacements (config/deplacements.yaml) -> payload régisseur.
"""
import json
import os
import pathlib
from dataclasses import dataclass
from typing import Any, Dict, FrozenSet, Iterable, List, Optional, Tuple

import yaml
# Le nom de la piste roues d'une séquence = l'organe WHEELS du contrat commun
# (revue A1, point 14 : pas de littéral local).
from theatre_contrats import bugs_joues as contrat_bugs
from theatre_contrats import donnees, impro
from theatre_contrats.organs import WHEELS

# Dossiers jamais lus comme du jeu ordinaire : `bugs/` (séquences du spectacle, toutes à
# roues) et `bugs-joues/` (lot I0 : le sélecteur ne les jouera que par l'emploi `bug` du lot
# I1, sous les garanties de theatre_contrats.bugs_joues).
DOSSIER_EXCLU = "bugs"
DOSSIERS_EXCLUS = (DOSSIER_EXCLU, contrat_bugs.DOSSIER)
# Commandes que le régisseur accepte sur chat_move (theatre_contrats.chat_move :
# CHAT_MOVE_GOTO_CMD, CHAT_MOVE_TOUR_CMD, CHAT_MOVE_TURN_CMD,
# CHAT_MOVE_FORWARD_CMD, CHAT_MOVE_TURN_TO_CMD) ; égalité gravée par test_repertoire.py.
COMMANDES_REGISSEUR = ("aller_voir", "tour_de", "tourner", "avancer", "tourner_vers")


class RepertoireError(ValueError):
    """Répertoire invalide — le message dit quoi."""


@dataclass(frozen=True)
class Sequence:
    nom: str
    types: Tuple[str, ...]
    duree_s: Optional[float]   # clé `duration` (ms) -> s ; None si absente
    chemin: str                # relatif au dossier des séquences
    roues: bool                # piste `wheels` non vide
    a_types: bool              # clé `types` présente (même vide)


def _a_des_roues(data: dict) -> bool:
    return bool(data.get(WHEELS))


def lire_sequences(dossier) -> List[Sequence]:
    """Toutes les séquences du dossier (récursif), triées par chemin."""
    racine = pathlib.Path(dossier)
    sequences = []
    for f in sorted(racine.rglob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise RepertoireError(f"séquence illisible {f}: {e}") from e
        if not isinstance(data, dict):
            continue
        types = data.get("types")
        duree = data.get("duration")
        sequences.append(Sequence(
            nom=f.stem,
            types=tuple(types) if isinstance(types, list) else (),
            duree_s=float(duree) / 1000.0 if isinstance(duree, (int, float)) and duree > 0 else None,
            chemin=str(f.relative_to(racine)),
            roues=_a_des_roues(data),
            a_types="types" in data,
        ))
    return sequences


def _jouable(s: Sequence) -> bool:
    return (s.a_types and pathlib.PurePath(s.chemin).parts[0] not in DOSSIERS_EXCLUS
            and contrat_bugs.TYPE not in s.types and not s.roues)


def candidates(dossier) -> List[Sequence]:
    """Séquences JOUABLES par le sélecteur (filtre gravé en test) : clé
    `types` présente, hors bugs/ et bugs-joues/, sans type bug-joue, sans piste roues, et sans
    homonyme parmi les séquences que ce filtre écarte (`ambigues`)."""
    refusees = ambigues(dossier)
    return [s for s in lire_sequences(dossier) if _jouable(s) and s.nom not in refusees]


def ambigues(dossier) -> Dict[str, List[str]]:
    """{nom: chemins} des séquences jouables refusées parce qu'une séquence ÉCARTÉE porte le même nom :
    animations_node, qui les connaît toutes par leur nom, pourrait jouer l'autre, roues comprises. Deux
    homonymes jouables : `par_emploi`."""
    par_nom: Dict[str, List[Sequence]] = {}
    for s in lire_sequences(dossier):
        par_nom.setdefault(s.nom, []).append(s)
    return {nom: [s.chemin for s in seqs] for nom, seqs in par_nom.items() if len({_jouable(s) for s in seqs}) == 2}


def bugs_joues(dossier: "str | os.PathLike[str]",
               dossier_audios: "str | os.PathLike[str] | None" = None) -> contrat_bugs.Inventaire:
    """Inventaire des BUGS JOUÉS (lot I0) : acceptés et refusés, jugés par le contrat commun
    (theatre_contrats.bugs_joues : pivots sur place bornés, aucun relais, 30 s,
    sons de 4 s d'affilée, 45 s et 43 s pour une danse, jamais un bras seul tenu levé, repos rétabli).
    `dossier` = le dossier des séquences (json/sequences) ; les références (expressions,
    lumières, manifeste des audios) se lisent deux niveaux au-dessus, à la racine des données.
    Un fichier refusé ne fait jamais tomber les autres : le refus se journalise.
    `dossier_audios` : comme donnees.charger_references (défaut <racine>/medias/audios ; absent,
    seule l'inscription au manifeste est jugée — cas du conteneur `monde` de la sim)."""
    racine = pathlib.Path(dossier).resolve().parent.parent
    return contrat_bugs.lire(racine, dossier_audios)


def fichiers_bugs(dossier: "str | os.PathLike[str]") -> Dict[str, tuple]:
    """{nom: signature} des fichiers de bugs-joues/, aucun JSON lu (theatre_contrats.bugs_joues.fichiers)."""
    return contrat_bugs.fichiers(pathlib.Path(dossier).resolve().parent.parent)


def references(dossier: "str | os.PathLike[str]") -> Dict[str, Any]:
    """Ce que le geste composé peut nommer (expressions, lumières, manifeste des sons ; donnees.charger_references),
    relu du disque ; `dossier` comme bugs_joues. Lève OSError ou ValueError si un fichier est illisible."""
    return donnees.charger_references(pathlib.Path(dossier).resolve().parent.parent)


def palette(dossier: "str | os.PathLike[str]") -> str:
    """Le payload de jeu/repertoire (lot L3) : json/palette-geste.json, jugé par son contrat ; `dossier` comme
    bugs_joues. Lève OSError ou ValueError si le fichier est absent ou illisible."""
    return impro.encoder_palette(json.loads((pathlib.Path(dossier).resolve().parent / "palette-geste.json")
                                            .read_text(encoding="utf-8")))


def bugs_a_refaire(dossier: "str | os.PathLike[str]", ids: Iterable[str]) -> FrozenSet[str]:
    """Ceux des bugs `ids` que David a marqués « à refaire » (B2 bis), relus du disque ; `dossier` comme
    bugs_joues. Lève OSError ou ValueError si le registre des validations est illisible."""
    avis = contrat_bugs.lire_avis(pathlib.Path(dossier).resolve().parent.parent, ids)
    return frozenset(id_ for id_, a in avis.items() if a is not None and a["valeur"] == contrat_bugs.AVIS_A_REFAIRE)


def par_emploi(sequences, emplois: Dict[str, str]):
    """-> ({emploi: [séquences]}, [noms sans emploi], [noms en double sans emploi]).

    DOUBLON (revue A1, point 14) : animations_node résout une séquence par son
    NOM de fichier et n'en garde qu'une — deux fichiers du même nom dont l'un
    est JOUABLE (a un emploi) = RepertoireError au chargement (jamais deviner
    laquelle jouera). Deux homonymes SANS emploi ne seront jamais joués : ils
    sont seulement listés (cas réel au 02/11, levé le 13/11 par renommage : appel-eternel-life, dans
    eternel-short/ et eternel-show/, types [])."""
    pools: Dict[str, List[Sequence]] = {}
    sans_emploi: List[str] = []
    doublons: List[str] = []
    vus: Dict[str, Sequence] = {}

    def emploi_de(seq):
        # Ordre des `emplois` du RÉGLAGE (bonjour d'abord) : une séquence
        # ["random", "bonjour"] est un accueil, pas une expression spontanée.
        return next((e for t, e in emplois.items() if t in seq.types), None)

    for s in sequences:
        emploi = emploi_de(s)
        if s.nom in vus:
            premier = vus[s.nom]
            if emploi is not None or emploi_de(premier) is not None:
                raise RepertoireError(f"séquence « {s.nom} » en double ({premier.chemin}, {s.chemin}) : "
                                      "animations_node n'en jouerait qu'une — renommer l'une des deux")
            doublons.append(s.nom)
            continue
        vus[s.nom] = s
        if emploi is None:
            sans_emploi.append(s.nom)
        else:
            pools.setdefault(emploi, []).append(s)
    return pools, sans_emploi, doublons


def charger_deplacements(chemin) -> Dict[str, dict]:
    with open(chemin, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return valider_deplacements(data)


def valider_deplacements(data) -> Dict[str, dict]:
    """Chaque verbe -> {cmd: commande du régisseur, ...paramètres fixes}."""
    if not isinstance(data, dict) or not data:
        raise RepertoireError("deplacements : dictionnaire non vide attendu")
    for verbe, modele in data.items():
        if not isinstance(modele, dict) or modele.get("cmd") not in COMMANDES_REGISSEUR:
            raise RepertoireError(f"deplacements.{verbe} : cmd attendue parmi {COMMANDES_REGISSEUR}")
        if modele["cmd"] == "avancer":
            metres = modele.get("metres")
            # Le régisseur refuse un avancer négatif ou < 0,1 m (FORWARD_MIN_M) :
            # un tel verbe ne ferait que des refus.
            if not isinstance(metres, (int, float)) or metres < 0.1:
                raise RepertoireError(f"deplacements.{verbe} : metres >= 0,1 attendu (pas de recul)")
    return data


def commande(deplacements: Dict[str, dict], verbe: str, **params) -> dict:
    """Payload de chat_move pour un verbe du vocabulaire (+ paramètres du moment)."""
    if verbe not in deplacements:
        raise RepertoireError(f"verbe de déplacement inconnu : {verbe}")
    payload = dict(deplacements[verbe])
    payload.update(params)
    return payload


def payload_animation(seq: Sequence) -> str:
    """msg du StringTime `animation` : le NOM en JSON chaîne (guillemets)."""
    return json.dumps(seq.nom)
