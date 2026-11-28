"""Lecture et choix du plan d'épreuves (F1, 25/11) : plan.toml → liste d'Epreuve, dans l'ordre.

Un plan invalide est refusé AVANT toute sim, avec un message qui dit quelle entrée et quel champ.
"""
import tomllib
from dataclasses import dataclass, field, replace
from pathlib import Path

PLAN = Path(__file__).with_name("plan.toml")
INTERNES = ("image", "demarrage", "rtf", "parle")   # codées dans le programme (spec §3)
SOCLE = ("image", "demarrage", "rtf")               # ajoutées seules à toute sélection
CLES_SIM = {"monde", "regie", "jeu", "tete", "neuve"}
PROFIL_DEFAUT = {"chaud_c": 78.0, "frais_c": 70.0}  # [profil] absent (plan d'une révision ancienne)
# F2 (28/11) : famille « logique » = épreuve qui ne dépend ni de l'horloge simulée ni de la conduite
# (graphe, contrats, pont web, animations en temps mural). `--famille logique` la joue SANS la porte
# rtf : c'est ce qui rend un verdict sur un runner GitHub (RTF 0,68-0,76, sous le seuil de 0,8).
FAMILLES = ("logique",)


class PlanInvalide(ValueError):
    pass


@dataclass(frozen=True)
class Epreuve:
    id: str
    type: str = "script"
    script: str | None = None
    attendu: int | None = None
    motif: str | None = None
    delai_s: int | None = None
    sim: dict | None = None
    corps_sur_arme: bool = False
    facultative: bool = False
    famille: str | None = None
    chemins: tuple = ()
    bloque: tuple = ()
    # Clé de partage de la sim : deux épreuves de même clé partagent la même sim (`neuve` à part).
    cle_sim: tuple = field(init=False, default=())

    def __post_init__(self):
        s = self.sim or {}
        object.__setattr__(self, "cle_sim", (s.get("monde", "chantiers"), s.get("regie"),
                                             bool(s.get("jeu")), bool(s.get("tete"))))


def _verifier(n: int, e: dict) -> Epreuve:
    def refus(msg):
        raise PlanInvalide("plan, épreuve n°{} ({}) : {}".format(n, e.get("id", "sans id"), msg))
    connus = {"id", "type", "script", "attendu", "motif", "delai_s", "sim", "corps_sur_arme",
              "facultative", "famille", "chemins", "bloque"}
    if set(e) - connus:
        refus("champ(s) inconnu(s) : " + ", ".join(sorted(set(e) - connus)))
    if not isinstance(e.get("id"), str) or not e["id"]:
        refus("« id » manquant")
    type_ = e.get("type", "script")
    if type_ not in ("script", "interne"):
        refus("type « {} » (script | interne)".format(type_))
    if type_ == "interne" and e["id"] not in INTERNES:
        refus("épreuve interne inconnue (internes : {})".format(", ".join(INTERNES)))
    obligatoires = ("script", "attendu", "motif", "delai_s", "sim") if type_ == "script" else ()
    for cle in obligatoires:
        if cle not in e:
            refus("champ obligatoire « {} » manquant".format(cle))
    for cle in ("attendu", "delai_s"):
        if cle in e and (not isinstance(e[cle], int) or e[cle] <= 0):
            refus("« {} » doit être un entier positif".format(cle))
    if "sim" in e and (not isinstance(e["sim"], dict) or set(e["sim"]) - CLES_SIM):
        refus("« sim » : clés permises {}".format(", ".join(sorted(CLES_SIM))))
    if "famille" in e:
        if e["famille"] not in FAMILLES:
            refus("famille « {} » (familles : {})".format(e["famille"], ", ".join(FAMILLES)))
        if e["id"] in SOCLE:
            refus("le socle n'a pas de famille")
        # Corps sûr armé ou régisseur = la chaîne roues, en horloge simulée : jamais sans la porte rtf.
        if e.get("corps_sur_arme") or (e.get("sim") or {}).get("regie"):
            refus("famille logique incompatible avec corps_sur_arme ou un régisseur (horloge simulée)")
    return Epreuve(**{**e, "chemins": tuple(e.get("chemins", ())), "bloque": tuple(e.get("bloque", ()))})


def lire(chemin=None) -> list:
    """Le plan, vérifié : ordre du fichier, ids uniques, `bloque` ne cite que des ids connus."""
    chemin = chemin or PLAN
    try:
        brut = tomllib.loads(Path(chemin).read_text(encoding="utf-8")).get("epreuve")
    except (OSError, tomllib.TOMLDecodeError) as erreur:
        raise PlanInvalide("plan illisible ({}) : {}".format(chemin, erreur)) from None
    if not isinstance(brut, list) or not brut:
        raise PlanInvalide("plan sans aucune [[epreuve]] ({})".format(chemin))
    plan = [_verifier(n, e) for n, e in enumerate(brut, 1)]
    ids = [e.id for e in plan]
    if len(set(ids)) != len(ids):
        raise PlanInvalide("plan : id en double ({})".format(", ".join(sorted({i for i in ids if ids.count(i) > 1}))))
    for e in plan:
        if set(e.bloque) - set(ids) - {"*"}:
            raise PlanInvalide("plan, {} : « bloque » cite un id inconnu".format(e.id))
    return plan


def profil(chemin=None) -> tuple:
    """(chaud_c, frais_c) du profil d'énergie « auto » ([profil] du plan) ; défauts 78 / 70 si la
    table manque. Refusé si un champ est inconnu, non numérique, ou si frais_c ≥ chaud_c."""
    chemin = chemin or PLAN
    try:
        table = tomllib.loads(Path(chemin).read_text(encoding="utf-8")).get("profil", {})
    except (OSError, tomllib.TOMLDecodeError) as erreur:
        raise PlanInvalide("plan illisible ({}) : {}".format(chemin, erreur)) from None
    if not isinstance(table, dict) or set(table) - {"chaud_c", "frais_c"}:
        raise PlanInvalide("plan, [profil] : champs permis chaud_c, frais_c")
    valeurs = {**PROFIL_DEFAUT, **table}
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in valeurs.values()):
        raise PlanInvalide("plan, [profil] : chaud_c et frais_c sont des nombres (°C)")
    if valeurs["frais_c"] >= valeurs["chaud_c"]:
        raise PlanInvalide("plan, [profil] : frais_c ({}) doit être sous chaud_c ({})".format(
            valeurs["frais_c"], valeurs["chaud_c"]))
    return float(valeurs["chaud_c"]), float(valeurs["frais_c"])


def selection(chemin=None) -> tuple:
    """[selection] du plan (F2, 28/11) : (neutres, tout). `neutres` : touchés, ils ne demandent aucune
    épreuve (doc, consignes, CI). `tout` : le banc lui-même (compose, images, programme de fumée),
    touché, il fait jouer tout le plan. Table absente (plan d'une révision ancienne) : ni l'un ni
    l'autre, donc tout fichier hors des `chemins` des épreuves fait jouer tout le plan."""
    chemin = chemin or PLAN
    try:
        table = tomllib.loads(Path(chemin).read_text(encoding="utf-8")).get("selection", {})
    except (OSError, tomllib.TOMLDecodeError) as erreur:
        raise PlanInvalide("plan illisible ({}) : {}".format(chemin, erreur)) from None
    if not isinstance(table, dict) or set(table) - {"neutres", "tout"} or not all(
            isinstance(v, list) and all(isinstance(c, str) and c for c in v) for v in table.values()):
        raise PlanInvalide("plan, [selection] : neutres et tout, des listes de chemins")
    return tuple(table.get("neutres", ())), tuple(table.get("tout", ()))


def _couvre(chemin: str, fichier: str) -> bool:
    """« dossier/ » couvre tout ce qu'il contient ; sinon le fichier exact."""
    return fichier.startswith(chemin) if chemin.endswith("/") else fichier == chemin


def par_chemins(plan: list, fichiers, neutres=(), tout=()) -> tuple:
    """F2 (28/11) : (ids, note) des épreuves que demandent les fichiers touchés, dans l'ordre du plan.
    Pour chaque fichier, dans cet ordre : script d'une épreuve (machines/sim/<script>) → elle seule ;
    couvert par `tout` → tout le plan ; couvert par les `chemins` d'une épreuve HORS socle → elles
    (ceux du socle, « packages/ », « machines/ », couvriraient tout) ; neutre → rien ; sinon inconnu →
    tout le plan. Aucun fichier : tout le plan. ids = None veut dire tout le plan (sens le plus sûr)."""
    fichiers = [f for f in fichiers if f]
    if not fichiers:
        return None, "aucun fichier touché depuis origin/main : tout le plan"
    ids = []
    for fichier in fichiers:
        touchees = [e.id for e in plan if e.script and fichier == "machines/sim/" + e.script]
        if not touchees and any(_couvre(c, fichier) for c in tout):
            return None, "banc touché ({}) : tout le plan".format(fichier)
        touchees = touchees or [e.id for e in plan if e.id not in SOCLE and any(_couvre(c, fichier) for c in e.chemins)]
        if not touchees and not any(_couvre(n, fichier) for n in neutres):
            return None, "chemin hors du plan ({}) : tout le plan".format(fichier)
        ids += [i for i in touchees if i not in ids]
    ordre = [e.id for e in plan if e.id in ids]
    return ordre, "choix par chemins ({} fichier(s) touché(s) depuis origin/main) : {}".format(
        len(fichiers), ", ".join(ordre) if ordre else "aucune épreuve")


def choisir(plan: list, ids=None) -> list:
    """Sous-ensemble du plan, dans l'ordre du plan ; le socle (image, demarrage, rtf) est ajouté
    seul. Le démarrage et la sonde prennent la sim de la première épreuve choisie : une sélection
    « a1 » ne démarre qu'une sim, pas deux. Un id inconnu est refusé avec la liste des ids valides."""
    if ids is None:
        return list(plan)
    valides = [e.id for e in plan]
    inconnus = [i for i in ids if i not in valides]
    if inconnus:
        raise PlanInvalide("épreuve(s) inconnue(s) : {} ; ids valides : {}".format(
            ", ".join(inconnus), ", ".join(valides)))
    garde = [e for e in plan if e.id in ids or e.id in SOCLE]
    premiere = next((e for e in garde if e.id not in SOCLE), None)
    if premiere is None or premiere.sim is None:
        return garde
    sim = {k: v for k, v in premiere.sim.items() if k != "neuve"}
    return [replace(e, sim=sim) if e.id in ("demarrage", "rtf") else e for e in garde]


def choisir_famille(plan: list, nom: str) -> list:
    """Les épreuves de la famille, dans l'ordre du plan, précédées de image et demarrage SEULS :
    rtf n'est pas joué (ni exigé ni bloquant, F2). Famille inconnue ou vide : refus."""
    if nom not in FAMILLES:
        raise PlanInvalide("famille inconnue : {} ; familles : {}".format(nom, ", ".join(FAMILLES)))
    ids = [e.id for e in plan if e.famille == nom]
    if not ids:
        raise PlanInvalide("famille {} : aucune épreuve du plan n'en porte le champ".format(nom))
    return [e for e in choisir(plan, ids) if e.id != "rtf"]
