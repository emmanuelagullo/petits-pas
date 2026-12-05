from urllib.parse import urlencode

from django.conf import settings
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import SimpleLazyObject
from comptes.models import AffectationClasse
from comptes.phrases_de_passe import proposer_phrase

from .services.catalogues_externes import partage_grist_disponible
from .autorisations import ADMINISTRER_ECOLE, VOIR_CLASSE, autorise, classes_accessibles
from .contexte_ecole import ecole_courante
from .models import PropositionReferentiel


def session_ecole(request):
    utilisateur = request.user if request.user.is_authenticated else None
    ecole = ecole_courante(request) if utilisateur else None
    direction = bool(
        utilisateur
        and ecole
        and autorise(utilisateur, ADMINISTRER_ECOLE, ecole=ecole)
    )
    affectations_recentes = []
    affectations_passees = []
    if utilisateur and ecole:
        aujourd_hui = timezone.localdate()
        accessibles = set(
            classes_accessibles(utilisateur, VOIR_CLASSE, ecole).values_list(
                "pk", flat=True
            )
        )
        affectations = (
            AffectationClasse.objects.filter(
                appartenance__utilisateur=utilisateur,
                classe__ecole=ecole,
            )
            .select_related("classe")
            .order_by("-classe__annee_scolaire", "classe__ordre", "classe__nom")
        )
        for affectation in affectations:
            affectation.classe_accessible = affectation.classe_id in accessibles
            affectation.est_future = (
                affectation.etat == AffectationClasse.ACTIVE
                and affectation.date_debut > aujourd_hui
            )
            est_presente_ou_future = (
                affectation.etat == AffectationClasse.ACTIVE
                and (affectation.date_fin is None or affectation.date_fin >= aujourd_hui)
            )
            if est_presente_ou_future:
                affectations_recentes.append(affectation)
            else:
                affectations_passees.append(affectation)
    from .views_guide import adresse_guide

    adresse, integre = adresse_guide()
    if integre:
        cible_retour = request.get_full_path()
        if request.resolver_match and request.resolver_match.url_name == "guide_pratique":
            cible_retour = request.GET.get("retour", reverse("accueil"))
        adresse = reverse("guide_pratique") + "?" + urlencode({"retour": cible_retour})
    from .exports_ecole import autorise_export
    return {
        "ecole": ecole,
        "url_guide": adresse,
        "guide_integre": integre,
        "role": "direction" if direction else ("enseignant" if ecole else None),
        "est_direction": direction,
        "propositions_referentiel_en_attente": SimpleLazyObject(lambda: PropositionReferentiel.objects.filter(
            classe__ecole=ecole, etat=PropositionReferentiel.ATTENTE).count()) if direction else 0,
        "utilisateur_courant": utilisateur,
        "environnement_atelier": settings.ENVIRONNEMENT_ATELIER,
        "environnement_ephemere": settings.ENVIRONNEMENT_EPHEMERE,
        "version_application": settings.VERSION_APPLICATION,
        "email_disponible": settings.EMAIL_DISPONIBLE,
        "mode_local": settings.MODE_LOCAL,
        "partage_grist_disponible": partage_grist_disponible(),
        "acces_local_disponible": settings.ACCES_LOCAL_AUTONOME,
        "longueur_min_mot_de_passe": settings.LONGUEUR_MIN_MOT_DE_PASSE,
        "phrase_de_passe_proposee": SimpleLazyObject(proposer_phrase) if settings.MODE_LOCAL else "",
        "export_ecole_autorise": direction and autorise_export(utilisateur, ecole),
        "double_facteur_disponible": settings.DOUBLE_FACTEUR_DISPONIBLE,
        "espace_essai": settings.ESPACE_ESSAI,
        "espace_apercu": settings.ESPACE_APERCU,
        "double_facteur_jours_restants": getattr(request, "double_facteur_jours_restants", None),
        "affectations_utilisateur_recentes": affectations_recentes,
        "affectations_utilisateur_passees": affectations_passees,
    }
