from django import template

register = template.Library()

@register.filter
def split(value, delimiter=','):
    """Divise une chaîne sur un délimiteur."""
    return [v.strip() for v in str(value).split(delimiter) if v.strip()]

@register.filter
def strip(value):
    """Retire les espaces en début/fin."""
    return str(value).strip()

@register.filter
def first_upper(value):
    """Première lettre en majuscule."""
    return str(value)[0].upper() if value else ''
