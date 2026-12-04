"""Suggestions à partir des référentiels autorisés et déjà disponibles."""
from suivi.consultation_referentiels import cle_recherche_libelle, rechercher_apprentissages
from suivi.identites_referentiels import est_uuid_portable, references_suivi
from suivi.models import CompetenceLocale
from suivi.navigation import lien
from suivi.referentiels import contenu_adoption
from suivi.sections_competences import SECTIONS

from .sources_catalogue import cle_source_ajout, lignes_source, sources_catalogue


def identites_exactes_externes(propositions):
    return {ligne["identite_distinction"] for ligne in propositions if ligne["exacte"]}


def suggestions_externes(request, classe, adoption, q, *, retour, niveaux=(), eleve=None, sources=None, exacte_locale=False):
    """Réutiliser les sources déjà disponibles, sans actualiser les catalogues."""
    if exacte_locale or not cle_recherche_libelle(q):
        return []
    sources = sources if sources is not None else sources_catalogue(request.user, classe, adoption)
    locales = {c["id"] for c in contenu_adoption(adoption)["competences"]}
    index, references = [], {}
    for source, (nom, version, autre) in sources.items():
        if cle_source_ajout(version, autre) in classe.sources_ajout_ecartees:
            continue
        for reference, competence, _, _ in lignes_source(version, autre, utilisateur=request.user, classe=classe):
            if niveaux and competence["niveau"] not in niveaux:
                continue
            index.append({
                "libelle": competence["libelle"], "section": SECTIONS.get(competence["niveau"], competence["niveau"]),
                "nom_source": nom, "source": source, "version": version, "reference": reference,
                "competence": competence,
            })
    ajouts_locaux = set(CompetenceLocale.objects.filter(ecole=classe.ecole).values_list("competence_id", flat=True))
    propositions = {}
    exactes_trouvees = False
    cle = cle_recherche_libelle(q)
    for ligne in rechercher_apprentissages(index, q):
        exacte = cle_recherche_libelle(ligne["libelle"]) == cle
        if not exacte and (exactes_trouvees or len(propositions) == 5):
            break
        source, reference = ligne["source"], ligne["reference"]
        version = ligne["version"]
        if version and version.contenu.get("origine") == "source_declaree":
            if source not in references:
                references[source] = references_suivi(classe.ecole, version)
            cid = references[source].get(reference)
        else:
            cid = ligne["competence"]["id"]
        if cid in locales or cid in ajouts_locaux:
            continue
        identite = cid or (reference if est_uuid_portable(reference) else (source, reference))
        if identite in propositions:
            continue
        contexte = {"eleve": eleve.pk, "retour_eleve": retour} if eleve else {"depuis_saisie": 1}
        propositions[identite] = {
            **ligne, "identite_distinction": f"externe:{identite!r}", "exacte": exacte,
            "url": lien("catalogue_competences", classe.pk, source=source, selection=reference,
                        reprise_externe=1, retour=retour, **contexte),
        }
        exactes_trouvees |= exacte
    return list(propositions.values())
