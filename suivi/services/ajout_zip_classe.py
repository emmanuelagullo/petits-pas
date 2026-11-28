"""Préparer et appliquer une reprise en lot dans la base ouverte d’une classe."""
from hashlib import sha256
import json

from django.core.exceptions import ValidationError
from django.db import transaction

from suivi.audit import journaliser
from suivi.models import AdaptationCompetence, Domaine, RubriqueClasse, SousDomaine
from suivi.referentiels import adoption_courante, contenu_adoption
from .ajouts_referentiels import _verrouiller
from .import_sources_referentiels import importer_source
from .sources_catalogue import extrait
from .versions_sources_ecoles import definir_version_ecole


def empreinte_classe(adoption):
    contenu = contenu_adoption(adoption, avec_heritage=False)
    return sha256(json.dumps([adoption.pk, contenu, adoption.classe.classements_zip], sort_keys=True).encode()).hexdigest()


def proposer_rubrique(entree, choix, identites, rapprochement):
    identite = rapprochement or str(identites.get(entree["id"]))
    meme_identite = [r for r in choix if identite and str(identites.get(r["id"])) == identite]
    if len(meme_identite) == 1:
        return meme_identite[0]
    memes_noms = [r for r in choix if r["nom"].strip().casefold() == entree["nom"].strip().casefold()]
    return memes_noms[0] if len(memes_noms) == 1 else None


def planifier(adoption, version, choix):
    classe = adoption.classe
    entrant = definir_version_ecole(classe.ecole, version)
    courant = contenu_adoption(adoption, avec_heritage=False)
    presents = {c["id"] for c in courant["competences"]}
    ajouts = [c for c in entrant["competences"] if c["id"] not in presents]
    plans = {}
    domaines = version.contenu["domaines"]
    origines = {
        "domaines": [(d["code"], d) for d in domaines],
        "sous_domaines": [(f'{d["code"]}/{s["code"]}', s) for d in domaines for s in d["sous_domaines"]],
    }
    listes = {
        "domaines": (Domaine, {c["domaine_id"] for c in ajouts}),
        "sous_domaines": (SousDomaine, {c["sous_domaine_id"] for c in ajouts}),
    }
    for genre, (modele, utiles) in listes.items():
        locales = courant[genre]
        identites = dict(modele.objects.filter(pk__in=[
            r["id"] for r in locales + entrant[genre]
        ]).values_list("pk", "identite"))
        for index, rubrique in enumerate(entrant[genre]):
            if rubrique["id"] not in utiles:
                continue
            parente = plans.get(rubrique.get("domaine_id"))
            parent_local = parente["destination"]["id"] if parente and parente["destination"] else None
            destinations = [r for r in locales if not parente or r["domaine_id"] == parent_local
                            or identites.get(r["id"]) == identites.get(rubrique["id"])]
            code, origine = origines[genre][index]
            reference = origine.get("identite") or f'{version.source.identifiant_diffusion}/{genre}/{code}'
            rapprochement = classe.classements_zip.get(reference)
            cle = f"rubrique_{genre}_{index}"
            if cle in choix:
                valeur = choix[cle]
                destination = next((r for r in destinations if str(r["id"]) == valeur), None)
                if valeur and not destination:
                    # Le parent a changé dans le même formulaire. Recalculer le sous-classement.
                    destination = proposer_rubrique(rubrique, destinations, identites, rapprochement)
            else:
                destination = proposer_rubrique(rubrique, destinations, identites, rapprochement)
            plans[rubrique["id"] if not parente else ("sous", rubrique["id"])] = {
                "cle": cle, "rubrique": rubrique, "parente": parente, "destination": destination,
                "destinations": destinations, "reference": reference, "modele": modele,
            }
    return entrant, courant, ajouts, plans


@transaction.atomic
def examiner(utilisateur, classe, document):
    adoption = adoption_courante(classe)
    if not adoption or adoption.clos:
        return None
    adoption = _verrouiller(utilisateur, classe.ecole, classe.annee_scolaire, classe, adoption.pk)
    empreinte = empreinte_classe(adoption)
    # Réutiliser exactement la résolution des identités de l’import, sans publication ni écriture durable.
    with transaction.atomic():
        version, _, _ = importer_source(document, ecole=classe.ecole, classe=classe)
        entrant, courant, ajouts, plans = planifier(adoption, version, {})
        definitions = {c["id"]: c for c in courant["competences"]}
        variantes = [c["libelle"] for c in entrant["competences"] if c["id"] in definitions and any(
            c[champ] != definitions[c["id"]][champ] for champ in ("libelle", "niveau")
        )]
        resultat = {
            "empreinte": empreinte, "rubriques": list(plans.values()), "ajouts": len(ajouts),
            "existantes": len(entrant["competences"]) - len(ajouts),
            "creations": sum(not p["destination"] for p in plans.values()), "variantes": variantes,
        }
        transaction.set_rollback(True)
    return resultat


@transaction.atomic
def appliquer(utilisateur, classe, version, empreinte, choix):
    adoption = adoption_courante(classe)
    if not adoption:
        raise ValidationError("La classe doit d’abord choisir son référentiel.")
    adoption = _verrouiller(utilisateur, classe.ecole, classe.annee_scolaire, classe, adoption.pk)
    if empreinte != empreinte_classe(adoption):
        raise ValidationError("Le référentiel a changé. Examinez de nouveau le fichier avant de confirmer.")
    entrant, courant, ajouts, plans = planifier(adoption, version, choix)
    ordres = {}
    for r in courant["domaines"] + courant["sous_domaines"]:
        parent = r.get("domaine_id")
        ordres[parent] = max(r["ordre"], ordres.get(parent, -1))
    for plan in plans.values():
        rubrique = plan["rubrique"]
        parente = plan["parente"]
        parent = parente["cible"]["id"] if parente else None
        cible = plan["destination"]
        if cible is None:
            cible = dict(rubrique)
            if parente and rubrique["domaine_id"] != parent:
                originale = SousDomaine.objects.get(pk=rubrique["id"])
                nouvelle, _ = SousDomaine.objects.get_or_create(
                    domaine_id=parent, code=f"zip-{originale.identite.hex[:16]}",
                    defaults={"nom": originale.nom, "identite": originale.identite},
                )
                cible.update(id=nouvelle.pk, domaine_id=parent, code=nouvelle.code)
            ordre = min(32767, ordres.get(parent, -1) + 1)
            ordres[parent] = ordre
            cible["ordre"] = ordre
            RubriqueClasse.objects.update_or_create(
                classe=classe, domaine_id=parent if parente else cible["id"],
                sous_domaine_id=cible["id"] if parente else None,
                defaults={"ordre": ordre, "nom": cible["nom"]},
            )
        plan["cible"] = cible

    classe = adoption.classe
    correspondances = dict(classe.classements_zip)
    for plan in plans.values():
        cible = plan["modele"].objects.get(pk=plan["cible"]["id"])
        correspondances[plan["reference"]] = str(cible.identite)
    if correspondances != classe.classements_zip:
        classe.classements_zip = correspondances
        classe.save(update_fields=["classements_zip"])

    for c in ajouts:
        domaine = plans[c["domaine_id"]]["cible"]
        groupe = plans.get(("sous", c["sous_domaine_id"]))
        sous = groupe["cible"] if groupe else None
        if sous:
            # Une sous-rubrique reconnue peut avoir été déplacée dans la classe.
            domaine = next((r for r in courant["domaines"] if r["id"] == sous["domaine_id"]), domaine)
        definition = extrait(entrant, c)
        definition["domaines"] = [domaine]
        definition["sous_domaines"] = [sous] if sous else []
        definition["competences"] = [{**c, "domaine_id": domaine["id"],
                                       "sous_domaine_id": sous["id"] if sous else None}]
        regle, _ = AdaptationCompetence.objects.get_or_create(
            classe=classe, competence_id=c["id"],
            defaults={"ecole": classe.ecole, "annee_scolaire": classe.annee_scolaire},
        )
        regle.ajout = definition
        # Une règle locale préexistante (par exemple un masquage) reste prioritaire.
        if regle.visible is None:
            regle.visible = True
        regle.revision += 1
        regle.full_clean()
        regle.save()
        journaliser(utilisateur, "referentiel.competence_reprise", regle,
                    nouvelles={"version": version.pk})
    return len(ajouts), len(entrant["competences"]) - len(ajouts)
