# catalogue/models.py
from django.db import models
from django.db.models.aggregates import Sum
from django.utils.text import slugify


class Catalogue(models.Model):
    nom = models.CharField(max_length=150, verbose_name="Nom du catalogue")
    slug = models.SlugField(unique=True, max_length=150, blank=True)
    description = models.TextField(blank=True, verbose_name="Description")
    actif = models.BooleanField(default=True, verbose_name="Actif")
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Catalogue"
        verbose_name_plural = "Catalogues"
        ordering = ['-date_creation']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.nom)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nom


class Categorie(models.Model):
    nom = models.CharField(max_length=100)
    slug = models.SlugField(unique=True, max_length=100, blank=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.nom)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nom


class Produit(models.Model):
    categorie = models.ForeignKey(
        Categorie,
        on_delete=models.CASCADE,
        related_name='produits',
        verbose_name="Catégorie",
    )
    catalogues = models.ManyToManyField(
        Catalogue,
        blank=True,
        related_name='produits',
        verbose_name="Catalogues",
    )
    reference = models.CharField(max_length=50, unique=True, verbose_name="Référence")
    nom = models.CharField(max_length=200, verbose_name="Nom du produit")
    description = models.TextField(verbose_name="Description")
    prix = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Prix unitaire",
    )
    image = models.ImageField(
        upload_to='produits/',
        null=True,
        blank=True,
        verbose_name="Image principale",
    )

    # --- Gestion des quantités / stock ---
    quantite_totale = models.PositiveIntegerField(
        default=0, verbose_name="Quantité totale")
    quantite_vendue = models.PositiveIntegerField(
        default=0, verbose_name="Quantité vendue")
    quantite_annulee = models.PositiveIntegerField(
        default=0, verbose_name="Quantité annulée")

    disponible = models.BooleanField(default=True, verbose_name="Disponible")
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Produit"
        verbose_name_plural = "Produits"
        ordering = ['-date_creation']

    def _quantite_par_statut(self, statut):
        """Somme des quantités demandées pour ce produit selon le statut du devis."""
        annotation_map = {
            'attente': 'qte_attente',
            'valide': 'qte_valide',
            'Livraison': 'qte_livraison',
            'termine': 'qte_termine',
            'annule': 'qte_annule',
        }
        attr_name = annotation_map.get(statut)
        if attr_name and hasattr(self, attr_name):
            valeur_annotee = getattr(self, attr_name)
            if valeur_annotee is not None:
                return valeur_annotee

        from devis.models import LigneDevis
        total = LigneDevis.objects.filter(
            produit=self,
            devis__statut=statut,
        ).aggregate(total=Sum('quantite'))['total']
        return total or 0

    @property
    def quantite_en_attente(self):
        """En Attente de Validation ('attente')."""
        return self._quantite_par_statut('attente')

    @property
    def quantite_validee(self):
        """Validé ('valide')."""
        return self._quantite_par_statut('valide')

    @property
    def quantite_en_livraison(self):
        """En Cour de Livraison ('Livraison')."""
        return self._quantite_par_statut('Livraison')

    @property
    def quantite_livree(self):
        """Livré / Prêt ('termine')."""
        return self._quantite_par_statut('termine')

    @property
    def quantite_statut_annule(self):
        """Annulé ('annule')."""
        return self._quantite_par_statut('annule')

    @property
    def quantite_restante(self):
        """Calcule le stock disponible restant sans descendre sous 0."""
        totale = self.quantite_totale or 0
        vendue = self.quantite_vendue or 0
        return max(totale - vendue, 0)

    @property
    def images_ordonnees(self):
        """Retourne la collection d'images avec la photo principale en premier."""
        return self.images.order_by('-est_principale', 'ordre', 'id')

    def save(self, *args, **kwargs):
        totale = self.quantite_totale or 0
        vendue = self.quantite_vendue or 0
        restante = max(totale - vendue, 0)

        if totale > 0 and restante == 0:
            self.disponible = False

        super().save(*args, **kwargs)

    def __str__(self):
        return self.nom


class ImageProduit(models.Model):
    produit = models.ForeignKey(
        Produit,
        on_delete=models.CASCADE,
        related_name='images',
        verbose_name="Produit",
    )
    image = models.ImageField(
        upload_to='produits/collection/',
        verbose_name="Photo",
    )
    est_principale = models.BooleanField(
        default=False,
        verbose_name="Photo principale",
    )
    ordre = models.PositiveIntegerField(
        default=0,
        verbose_name="Ordre d'affichage",
    )
    date_ajout = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Photo de collection"
        verbose_name_plural = "Collection de photos"
        ordering = ['-est_principale', 'ordre', 'id']

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)

        if self.est_principale:
            # Une seule photo principale par produit
            ImageProduit.objects.filter(produit=self.produit).exclude(
                pk=self.pk).update(est_principale=False)
            if self.image and self.produit.image != self.image:
                self.produit.image = self.image
                self.produit.save(update_fields=['image'])
        elif not self.produit.images.filter(est_principale=True).exists():
            # Si aucune photo n'est marquée principale, la première devient principale
            premiere = self.produit.images.order_by('ordre', 'id').first()
            if premiere:
                ImageProduit.objects.filter(
                    pk=premiere.pk).update(est_principale=True)
                if premiere.image and self.produit.image != premiere.image:
                    self.produit.image = premiere.image
                    self.produit.save(update_fields=['image'])

    def __str__(self):
        return f"{self.produit.nom} — Photo #{self.pk}"
