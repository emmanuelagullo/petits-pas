"""Ressources statiques pour les pages rendues par Django."""
from urllib.parse import urlencode

from django import template
from django.conf import settings
from django.templatetags.static import static


register = template.Library()


@register.simple_tag
def statique_versionne(chemin):
    url = static(chemin)
    if settings.DEBUG:
        return f"{url}?{urlencode({'v': settings.VERSION_APPLICATION})}"
    return url
