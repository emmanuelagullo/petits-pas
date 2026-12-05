"""Rendu autonome de la structure utilisée dans les notes de publication."""

from html import escape
from pathlib import Path
import re
from string import Template
from urllib.parse import urlsplit


def _texte_html(texte):
    """Prendre en charge les liens et termes techniques issus du journal."""
    morceaux = []
    position = 0
    for motif in re.finditer(r"`([^`\n]+)`|\[([^\]\n]+)\]\(([^\s)]+)\)", texte):
        morceaux.append(escape(texte[position:motif.start()]))
        code, libelle, url = motif.groups()
        if code is not None:
            morceaux.append(f"<code>{escape(code)}</code>")
        else:
            adresse = urlsplit(url)
            if adresse.scheme == "https" and adresse.netloc:
                morceaux.append(f'<a href="{escape(url)}">{escape(libelle)}</a>')
            else:
                morceaux.append(escape(libelle))
        position = motif.end()
    morceaux.append(escape(texte[position:]))
    return "".join(morceaux)


def rendre_notes(notes):
    """Transformer titres, paragraphes et listes sans accepter de HTML brut."""
    blocs = []
    courant = []
    type_bloc = None

    def terminer_bloc():
        if type_bloc == "liste":
            blocs.append("<ul>\n" + "\n".join(f"<li>{_texte_html(item)}</li>" for item in courant) + "\n</ul>")
        elif type_bloc == "paragraphe":
            blocs.append(f"<p>{_texte_html(' '.join(courant))}</p>")
        courant.clear()

    for ligne in notes.splitlines():
        titre = re.fullmatch(r"(#{2,6}) (.+)", ligne)
        if titre:
            terminer_bloc()
            niveau = len(titre[1])
            blocs.append(f"<h{niveau}>{_texte_html(titre[2])}</h{niveau}>")
            type_bloc = None
        elif ligne.startswith("- "):
            if type_bloc != "liste":
                terminer_bloc()
                type_bloc = "liste"
            courant.append(ligne[2:])
        elif not ligne.strip():
            terminer_bloc()
            type_bloc = None
        elif type_bloc == "liste" and ligne.startswith("  "):
            courant[-1] += " " + ligne.strip()
        else:
            if type_bloc != "paragraphe":
                terminer_bloc()
                type_bloc = "paragraphe"
            courant.append(ligne.strip())
    terminer_bloc()
    return "\n".join(blocs)


def page_nouveautes(notes, version):
    modele = Path(__file__).resolve().parents[1] / "pwa/nouveautes.html"
    return Template(modele.read_text(encoding="utf-8")).substitute(
        version=escape(version), notes=rendre_notes(notes),
    )
