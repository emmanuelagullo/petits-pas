(() => {
  const guide = document.querySelector('[data-guide-integre]');
  if (!guide) {
    document.addEventListener('click', event => {
      const lien = event.target.closest('[data-entree-guide]');
      if (!lien || event.defaultPrevented) return;
      const origine = new URL(location.href);
      const catalogue = document.querySelector('#decouvrir-referentiels details[data-panneau-principal][open]');
      if (catalogue?.id) {
        origine.searchParams.set('catalogue', catalogue.id);
        origine.hash ||= 'carte-' + catalogue.id;
      }
      const entree = new URL(lien.href);
      entree.searchParams.set('retour', origine.pathname + origine.search + origine.hash);
      lien.href = entree.href;
    });
    return;
  }

  const accueil = new URL(guide.dataset.guideIntegre, location.href);
  const dossier = new URL('../', accueil);
  const page = new URL(location.href);
  const recherche = guide.querySelector('[data-recherche-guide]');
  const zone = guide.querySelector('[data-contenu-guide]');
  const titre = guide.querySelector('#titre-guide');

  function adresseInterne(url) {
    return url.origin === dossier.origin && url.pathname.startsWith(dossier.pathname);
  }

  function lienGuide(fiche) {
    const lien = new URL(page);
    lien.hash = fiche.hash;
    lien.searchParams.delete('fiche');
    if (fiche.pathname !== accueil.pathname) {
      lien.searchParams.set('fiche', fiche.pathname.slice(dossier.pathname.length));
    }
    return lien;
  }

  async function ouvrir() {
    const fiche = new URL(page.searchParams.get('fiche') || accueil.pathname, dossier);
    if (!adresseInterne(fiche)) throw new Error();
    const réponse = await fetch(fiche, {redirect: 'error'});
    if (!réponse.ok) throw new Error();
    const doc = new DOMParser().parseFromString(await réponse.text(), 'text/html');
    const contenu = doc.querySelector('main article.prose') || doc.querySelector('main#contenu');
    const heading = contenu?.querySelector('h1');
    if (!heading) throw new Error();
    titre.textContent = heading.textContent;
    document.title = titre.textContent + ' · Petits Pas';
    heading.remove();
    contenu.querySelectorAll('script').forEach(script => script.remove());
    for (const élément of contenu.querySelectorAll('[href], [src]')) {
      for (const attribut of ['href', 'src']) {
        const valeur = élément.getAttribute(attribut);
        if (!valeur || valeur.startsWith('#')) continue;
        const url = new URL(valeur, fiche);
        const pageGuide = url.pathname.endsWith('/') || url.pathname.endsWith('.html');
        élément.setAttribute(attribut, attribut === 'href' && adresseInterne(url) && pageGuide
          ? lienGuide(url).href : url.href);
      }
    }
    const surAccueil = fiche.pathname === accueil.pathname;
    if (surAccueil) {
      const champRecherche = contenu.querySelector('[data-guide-search]');
      if (champRecherche) contenu.prepend(champRecherche);
    } else {
      recherche.querySelector('a').href = lienGuide(accueil).href;
      recherche.hidden = false;
    }
    zone.replaceChildren(...contenu.childNodes);
    const champ = zone.querySelector('[data-guide-query]');
    if (champ) {
      champ.value = page.searchParams.get('q') || '';
      champ.addEventListener('input', () => {
        if (champ.value) page.searchParams.set('q', champ.value);
        else page.searchParams.delete('q');
        history.replaceState(history.state, '', page);
      });
      const script = document.createElement('script');
      script.src = new URL('js/guide.js', dossier).href;
      script.addEventListener('load', () => champ.dispatchEvent(new Event('input')), {once: true});
      document.head.append(script);
      zone.addEventListener('click', event => {
        const ancre = event.target.closest('a[href]');
        if (!ancre) return;
        const url = new URL(ancre.href);
        if (url.origin !== page.origin || url.pathname !== page.pathname) return;
        if (champ.value) url.searchParams.set('q', champ.value);
        else url.searchParams.delete('q');
        ancre.href = url.href;
      });
    }
    if (page.hash) document.getElementById(decodeURIComponent(page.hash.slice(1)))?.scrollIntoView();
  }

  ouvrir().catch(() => {
    zone.replaceChildren();
    guide.querySelector('[data-guide-indisponible]').hidden = false;
  });
})();
