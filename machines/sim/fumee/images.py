"""Images de la sim (F1, 25/11, spec §5) : une image n'est reconstruite que si les fichiers qui la
composent ont changé. Empreinte = sha256 de ces fichiers, posée en étiquette `didier.empreinte` au
build (surcouche compose écrite dans le dossier temporaire, le compose du dépôt reste intact).
Fini « aucune fumée verte de référence, on reconstruit tout ».
"""
import hashlib
import os
import re
import shlex
from pathlib import Path

from .banc import COMPOSE, lire_compose

# Les listes de dépendances du contexte `conf`, copiées AVANT tout par le Dockerfile d'une machine
# (machines/README.md § Les images Docker) : elles changent l'image, le reste de conf est monté.
LISTES_CONF = ("packages-docker.txt", "requirements.txt")
RACINE = COMPOSE.parents[2]


def images_du_compose(chemin=COMPOSE, racine=RACINE):
    """{service: chemins qui composent son image}, dans l'ordre du compose (bilan L3d, 28/11 : la
    liste était écrite à la main ici, dans fumee.sh et dans les tests).

    Par défaut : le contexte du build, et les deux listes de son contexte nommé `conf` s'il en a
    un (le Dockerfile d'un Pi : robot, vision, sono, tout appareil). Un service dont l'image
    dépend d'autre chose le dit dans le compose par `x-empreinte` (monde : tout machines/sim/ ;
    télécommande : le Dockerfile legacy dans son conf/)."""
    def relatif(c):   # chemin d'un build (relatif au compose) -> chemin relatif au dépôt
        return os.path.relpath(os.path.normpath(Path(chemin).parent / c), racine)
    images = {}
    for nom, service in (lire_compose(chemin).get("services") or {}).items():
        service = service or {}
        if service.get("x-empreinte"):
            images[nom] = tuple(service["x-empreinte"])
            continue
        build = service.get("build") or {}
        conf = (build.get("additional_contexts") or {}).get("conf")
        images[nom] = (relatif(build.get("context", ".")),) + tuple(
            relatif(os.path.join(conf, f)) for f in (LISTES_CONF if conf else ()))
    return images


# Même liste que CHEMINS_IMAGES de fumee.sh (gravé par test ; fumee.sh, voué à disparaître en F3,
# reste aligné à la main), répartie par image, plus le compose qui les décrit toutes.
PAR_IMAGE = images_du_compose()
COMMUN = ("machines/sim/docker-compose.yml",)
CHEMINS_IMAGES = tuple(c for chemins in PAR_IMAGE.values() for c in chemins)
ETIQUETTE = "didier.empreinte"
# Échec du build venu du RÉSEAU (registre ou DNS), pas du Dockerfile (vécu le 18/11) : fumee.sh.
PANNE_RESEAU = re.compile(r"lookup [^ ]+ on [^ ]+: .*(i/o timeout|no such host|server misbehaving)|dial tcp: .*"
                          r"(i/o timeout|connection refused|network is unreachable)|TLS handshake timeout|temporary "
                          r"failure in name resolution|failed to do request: (Head|Get) \"https://[^\"]*(docker\.io|"
                          r"docker\.com)", re.IGNORECASE)


def empreinte(arbre: Path, chemins) -> str:
    """sha256 des chemins (relatifs) ET des contenus, dans un ordre stable ; caches Python exclus."""
    h = hashlib.sha256()
    for chemin in sorted(chemins):
        p = arbre / chemin
        fichiers = sorted(x for x in p.rglob("*") if x.is_file()) if p.is_dir() else [p] if p.is_file() else []
        for x in fichiers:
            if "__pycache__" in x.parts or x.suffix == ".pyc":
                continue
            h.update(str(x.relative_to(arbre)).encode() + b"\0" + hashlib.sha256(x.read_bytes()).digest())
    return h.hexdigest()


def phase(f, ident="image") -> dict:
    """Épreuve « image » : réutilisées, reconstruites (en ligne), ou invalide hors ligne."""
    voulues = {s: empreinte(f.arbre, COMMUN + c) for s, c in PAR_IMAGE.items()}
    a_faire = []
    for service, voulue in voulues.items():
        rc, lue = f.sy.sortie(["docker", "image", "inspect", "-f",
                               '{{ index .Config.Labels "%s" }}' % ETIQUETTE, "didier-sim/%s:local" % service])
        if rc != 0 or lue.strip() != voulue:
            a_faire.append(service)
    r = {"id": ident, "journal": "image.log"}
    if not a_faire:
        return {**r, "statut": "vert", "detail": "les {} images portent l'empreinte de cette révision : réutilisées".format(
            len(voulues))}
    if f.hors_ligne:
        # Une image d'une autre révision ne teste pas celle-ci : absente comme manquante.
        return {**r, "statut": "invalide", "detail": "invalide : hors ligne, image(s) à reconstruire : " + ", ".join(a_faire)}
    surcouche = f.tmp / "docker-compose.empreinte.yml"
    surcouche.write_text("services:\n" + "".join('  {}:\n    build:\n      labels:\n        {}: "{}"\n'.format(
        s, ETIQUETTE, voulues[s]) for s in a_faire), encoding="utf-8")
    cmd = ["docker", "compose", "-f", "docker-compose.yml", "-f", str(surcouche), "build",
           *shlex.split(f.sy.env.get("FUMEE_BUILD_ARGS", "")), *a_faire]
    texte = ""
    for essai in (1, 2):   # une coupure DNS de quelques secondes ne doit pas compter
        rc, sortie = f.sy.sortie(cmd, cwd=f.arbre / "machines" / "sim")
        texte += "=== essai {}\n{}\n".format(essai, sortie)
        if rc == 0 or not PANNE_RESEAU.search(sortie) or essai == 2:
            break
        f.pause(int(f.sy.env.get("FUMEE_ATTENTE_RESEAU", "60")))
    (f.tmp / "image.log").write_text(texte, encoding="utf-8")
    if rc == 0:
        f.image_reconstruite = True
        return {**r, "statut": "vert", "detail": "reconstruite(s) : " + ", ".join(a_faire)}
    if PANNE_RESEAU.search(sortie):
        return {**r, "statut": "invalide", "detail": "invalide : panne réseau, registre Docker injoignable pendant "
                                                     "la reconstruction — défaut de l'environnement, pas de Didier"}
    return {**r, "statut": "rouge", "detail": "la reconstruction a échoué (" + ", ".join(a_faire) + ")"}
