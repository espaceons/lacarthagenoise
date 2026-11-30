# utilisateurs/urls.py
from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

app_name = 'utilisateur'

urlpatterns = [
    # Inscription
    path('inscription/', views.inscription, name='inscription'),

    # Connexion (utilise le template par défaut ou un template personnalisé)
    path('connexion/', auth_views.LoginView.as_view(
        template_name='utilisateur/connexion.html'), name='login'),

    # Déconnexion
    path('deconnexion/', auth_views.LogoutView.as_view(
        next_page='catalogue:liste_produits'), name='logout'),

    # Profil utilisateur
    path('profil/', views.profil, name='profil'),
    
    # --- Gestion des utilisateurs par le Staff ---
    path('administration/utilisateurs/', views.liste_utilisateurs_admin, name='admin_utilisateurs'),
    path('administration/utilisateurs/<int:user_id>/modifier/', views.modifier_utilisateur_admin, name='modifier_utilisateur_admin'),

    # dashboard pour le staff (optionnel)
    path('administration/dashboard/',
         views.admin_dashboard, name='admin_dashboard'),
]
