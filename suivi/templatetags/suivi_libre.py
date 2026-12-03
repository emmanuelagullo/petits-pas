from django import template

from suivi.rubriques import groupes_suivi

register = template.Library()
register.simple_tag(groupes_suivi)
