"""Forme des FILS du catalogue : la clé `playlists` du topic `catalogue` (lot L4c, dette D27).

Écrivain : didier_web.web_catalog._build_playlists (catalogue_node) ; lecteur : la télécommande. Rien
ne liait les deux : une réplique sans `label` levait dans le rendu de la télécommande, donc dans son
tic, et faisait sortir le nœud qui porte le STOP (revue d'architecture n°2).

Un fil : {"nom": texte, "repliques": liste NON VIDE de répliques}.
Une réplique : {"label": texte, "audio"?: texte non vide, "animation"?: texte non vide,
"duration"?: entier de 0 à DUREE_MAX_MS}, avec au moins `audio` ou `animation`. Les autres clés sont ignorées.

`decoder` ne lève jamais : une réplique mal formée est écartée, un fil qui n'en garde aucune aussi ;
il rend le compte de ce qu'il a écarté, pour que le lecteur le DISE.
"""


DUREE_MAX_MS = 86_400_000      # un jour ; au-delà de l'int64 de StringTime.time, l'envoi lèverait dans le tic du STOP


def _texte(v, vide_permis=True) -> bool:
    return isinstance(v, str) and (vide_permis or v != "")


def replique_valide(r) -> bool:
    if not isinstance(r, dict) or not _texte(r.get("label")):
        return False
    medias = [c for c in ("audio", "animation") if c in r]
    if not medias or not all(_texte(r[c], vide_permis=False) for c in medias):
        return False
    d = r.get("duration", 0)
    return isinstance(d, int) and not isinstance(d, bool) and 0 <= d <= DUREE_MAX_MS


def decoder(fils) -> tuple:
    """`fils` (la valeur de `playlists`) -> (fils valides, nombre de fils ou répliques écartés).
    Un fil valide ne garde que ses répliques valides, dans leur ordre."""
    if not isinstance(fils, list):
        return [], 1
    valides, ecartes = [], 0
    for f in fils:
        if not isinstance(f, dict) or not _texte(f.get("nom")) or not isinstance(f.get("repliques"), list):
            ecartes += 1
            continue
        repliques = [r for r in f["repliques"] if replique_valide(r)]
        ecartes += len(f["repliques"]) - len(repliques)
        if repliques:
            valides.append({"nom": f["nom"], "repliques": repliques})
        else:
            ecartes += 1
    return valides, ecartes
