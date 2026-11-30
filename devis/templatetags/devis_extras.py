from django import template

register = template.Library()
DEVIS_SESSION_KEY = 'devis_panier'


def _extrait_qte(item_data):
    if isinstance(item_data, dict):
        val = item_data.get('quantite_demander', item_data.get('quantite', 1))
        try:
            return max(0, int(val))
        except (TypeError, ValueError):
            return 1
    try:
        return max(0, int(item_data))
    except (TypeError, ValueError):
        return 1


@register.simple_tag(takes_context=True)
def devis_count(context):
    """Retourne le nombre de produits distincts dans la liste de devis."""
    request = context.get('request')
    if not request:
        return 0
    devis_panier = request.session.get(DEVIS_SESSION_KEY) or {}
    return len(devis_panier)


@register.simple_tag(takes_context=True)
def devis_total_items(context):
    """Retourne la somme totale des quantités demandées dans la liste de devis."""
    request = context.get('request')
    if not request:
        return 0
    devis_panier = request.session.get(DEVIS_SESSION_KEY) or {}
    return sum(_extrait_qte(item) for item in devis_panier.values())