from django import forms
from .models import ReglagePresentation
from .presentation import catalogue_icones


class AffichageIllustrationForm(forms.Form):
    choix = forms.ChoiceField(label="Quand une photo est affichée pour la compétence…")

    def __init__(self, *args, classe=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["choix"].choices = (
            [("heriter", "Garder le choix de l'école")] if classe else []
        ) + [("sans_photo", "Cacher l'image proposée"),
             ("avec_photos", "Garder aussi l'image proposée")]


class ImagePriveeInput(forms.ClearableFileInput):
    template_name = "suivi/widgets/image_privee.html"


class IllustrationForm(forms.ModelForm):
    icone = forms.ChoiceField(label="Icône pédagogique", required=False)
    type_image = forms.ChoiceField(label="Image de remplacement", required=False, choices=[
        ("icone", "Choisir une icône"), ("photo", "Importer une image privée"),
    ])

    class Meta:
        model = ReglagePresentation
        fields = ["mode", "icone", "photo"]
        widgets = {"photo": ImagePriveeInput}
        labels = {"mode": "Quelle image utiliser ?", "photo": "Image importée"}
        help_texts = {"photo": "JPEG, PNG ou WebP, 25 Mio maximum. L’image sera allégée et restera privée."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["icone"].choices = [("", "Aucune image fournie")]
        self.fields["icone"].choices += [(cle, valeur["nom"]) for cle, valeur in catalogue_icones().items()]
        if self.instance.competence_id:
            from .icones_partagees import PREFIXE
            from .models import IconeRecueEcole

            self.fields["icone"].choices += [
                (PREFIXE + cle, f"Icône reçue · {cle[:12]}")
                for cle in IconeRecueEcole.objects.filter(ecole_id=self.instance.ecole_id)
                .order_by("icone__empreinte").values_list("icone__empreinte", flat=True)
            ]
        if self.instance.competence_id is None:
            self.fields.pop("icone")
            self.fields.pop("type_image")
        else:
            self.initial["type_image"] = "photo" if self.instance.photo else "icone"
        self.fields["mode"].widget.attrs["title"] = "Utiliser l'image proposée, choisir votre image ou ne pas afficher d'image."
        self.fields["photo"].widget.attrs.update({
            "accept": "image/jpeg,image/png,image/webp",
            "data-image-privee": "trace" if self.instance.competence_id else "couverture",
        })
        # Les contrôles sont pilotés en JavaScript ; côté serveur, ignorer
        # également les modifications d'image hors du mode Remplacer.
        if self.is_bound and self.data.get("mode") != ReglagePresentation.REMPLACER:
            for nom in ("icone", "photo", "type_image"):
                if nom in self.fields:
                    self.fields[nom].disabled = True

    def clean(self):
        donnees = super().clean()
        if donnees.get("mode") == ReglagePresentation.REMPLACER:
            if donnees.get("type_image") == "icone":
                donnees["photo"] = False
            elif donnees.get("type_image") == "photo":
                donnees["icone"] = ""
        return donnees

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        if photo and hasattr(photo, "content_type"):
            if getattr(photo.image, "format", "") not in {"JPEG", "PNG", "WEBP"}:
                raise forms.ValidationError("Choisissez une image JPEG, PNG ou WebP.")
        return photo
