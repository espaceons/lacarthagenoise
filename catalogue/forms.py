# catalogue/forms.py
from django import forms
from django.forms import inlineformset_factory
from .models import Produit, Categorie, Catalogue, ImageProduit


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """Permet de sélectionner plusieurs fichiers images en une seule fois."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault(
            "widget",
            MultipleFileInput(
                attrs={
                    "multiple": True,
                    "accept": "image/*",
                }
            ),
        )
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_clean = super().clean
        if isinstance(data, (list, tuple)):
            return [single_clean(d, initial) for d in data]
        return single_clean(data, initial)


class ProduitChoiceField(forms.ModelMultipleChoiceField):
    """Affiche la référence, le nom et la catégorie de chaque produit."""

    def label_from_instance(self, obj):
        cat = f" [{obj.categorie.nom}]" if obj.categorie else ""
        return f"{obj.reference} — {obj.nom}{cat}"


class CatalogueForm(forms.ModelForm):
    produits = ProduitChoiceField(
        queryset=Produit.objects.select_related('categorie').order_by(
            'categorie__nom', 'nom'
        ),
        required=False,
        widget=forms.CheckboxSelectMultiple(
            attrs={'class': 'form-check-input'}),
        label="Articles associés à ce catalogue",
        help_text="Cochez les produits que vous souhaitez rassembler dans ce catalogue.",
    )

    class Meta:
        model = Catalogue
        fields = ['nom', 'description', 'actif', 'produits']
        widgets = {
            'nom': forms.TextInput(attrs={
                'placeholder': 'Ex. : Catalogue Général, Collection Été...',
            }),
            'description': forms.Textarea(attrs={
                'rows': 3,
                'placeholder': 'Description courte du catalogue...',
            }),
            'actif': forms.CheckboxInput(),
        }
        labels = {
            'nom': 'Nom du catalogue',
            'description': 'Description',
            'actif': 'Afficher dans la vitrine',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Pré-cocher les produits déjà liés en mode modification
        if self.instance and self.instance.pk:
            self.fields['produits'].initial = self.instance.produits.all()

        for field_name, field in self.fields.items():
            if field_name == 'produits':
                continue
            existing = field.widget.attrs.get('class', '')
            css = 'form-check-input' if field_name == 'actif' else 'form-control'
            field.widget.attrs['class'] = f"{existing} {css}".strip()

    def save(self, commit=True):
        catalogue = super().save(commit=commit)
        if commit:
            catalogue.produits.set(self.cleaned_data['produits'])
        else:
            old_save_m2m = self.save_m2m

            def save_m2m():
                old_save_m2m()
                catalogue.produits.set(self.cleaned_data['produits'])

            self.save_m2m = save_m2m
        return catalogue


class CategorieForm(forms.ModelForm):
    class Meta:
        model = Categorie
        fields = ['nom']
        widgets = {
            'nom': forms.TextInput(attrs={
                'placeholder': 'Ex. : Poterie, Céramique, Cuivre...',
            }),
        }
        labels = {
            'nom': 'Nom de la catégorie',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            existing = field.widget.attrs.get('class', '')
            field.widget.attrs['class'] = f"{existing} form-control".strip()


class ProduitForm(forms.ModelForm):
    nouvelles_images = MultipleFileField(
        required=False,
        label="Ajouter plusieurs photos",
        help_text="Vous pouvez sélectionner une ou plusieurs images à ajouter à la collection du produit.",
    )

    class Meta:
        model = Produit
        # quantite_restante est une @property calculée dynamiquement ;
        # date_creation est automatique.
        # quantite_vendue et quantite_annulee sont gérées par les statuts des devis,
        # mais restent modifiables en cas de correction manuelle par le staff.
        fields = [
            'reference',
            'nom',
            'categorie',
            'catalogues',
            'description',
            'prix',
            'quantite_totale',
            'quantite_vendue',
            'quantite_annulee',
            'image',
            'nouvelles_images',
            'disponible',
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'catalogues': forms.SelectMultiple(attrs={'size': 4}),
            'prix': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
            'quantite_totale': forms.NumberInput(attrs={'min': 0}),
            'quantite_vendue': forms.NumberInput(attrs={'min': 0}),
            'quantite_annulee': forms.NumberInput(attrs={'min': 0}),
        }
        labels = {
            'catalogues': 'Catalogues associés',
            'image': 'Photo principale (aperçu / repli)',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name, field in self.fields.items():
            existing_class = field.widget.attrs.get('class', '')
            if field_name == 'disponible':
                bootstrap_class = 'form-check-input'
            elif field_name in ('categorie', 'catalogues'):
                bootstrap_class = 'form-select'
            else:
                bootstrap_class = 'form-control'
            field.widget.attrs['class'] = f"{existing_class} {bootstrap_class}".strip()

    def clean(self):
        cleaned_data = super().clean()
        totale = cleaned_data.get('quantite_totale')
        vendue = cleaned_data.get('quantite_vendue')

        if totale is None:
            totale = 0
        if vendue is None:
            vendue = 0

        if totale > 0 and vendue > totale:
            self.add_error(
                'quantite_vendue',
                "La quantité vendue ne peut pas dépasser la quantité totale."
            )

        restante = max(totale - vendue, 0)
        if totale > 0 and restante == 0:
            cleaned_data['disponible'] = False

        return cleaned_data


ImageProduitFormSet = inlineformset_factory(
    Produit,
    ImageProduit,
    fields=('image', 'est_principale', 'ordre'),
    extra=1,
    can_delete=True,
    widgets={
        'image': forms.ClearableFileInput(
            attrs={'class': 'form-control form-control-sm', 'accept': 'image/*'}
        ),
        'est_principale': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        'ordre': forms.NumberInput(attrs={'class': 'form-control form-control-sm', 'min': 0}),
    },
)