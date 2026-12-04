(function () {
  const initialises = new WeakSet();
  function preparer(racine) {
    for (const form of racine.querySelectorAll('form[data-presentation]')) {
      if (initialises.has(form)) continue;
      initialises.add(form);
      const mode = form.elements.mode;
      const type = form.elements.type_image;
      const fichier = form.elements.photo;
      const apercu = form.querySelector('[data-apercu-fichier]');
      let urlFichier;
      for (const element of form.parentElement.querySelectorAll('[data-image-enregistree]')) element.hidden = true;
      function afficher(selecteur, visible) {
        const element = form.querySelector(selecteur);
        if (element) element.hidden = !visible;
      }
      function actualiser() {
        const editable = mode.value === 'remplacer';
        afficher('[data-apercu-herite]', mode.value === 'heriter');
        afficher('[data-apercu-desactive]', mode.value === 'desactiver');
        afficher('[data-choix-remplacement]', editable);
        const iconeChoisie = editable && type?.value === 'icone';
        const photoChoisie = editable && (!type || type.value === 'photo');
        afficher('[data-remplacement-icone]', iconeChoisie);
        afficher('[data-remplacement-photo]', photoChoisie);
        if (type) type.disabled = !editable;
        if (form.elements.icone) form.elements.icone.disabled = !iconeChoisie;
        for (const champ of form.querySelectorAll('[name="photo"], [name="photo-clear"]')) {
          champ.disabled = !photoChoisie;
        }
        if (apercu) {
          if (urlFichier) URL.revokeObjectURL(urlFichier);
          urlFichier = photoChoisie && fichier.files?.length ? URL.createObjectURL(fichier.files[0]) : '';
          const url = urlFichier || (form.elements['photo-clear']?.checked ? '' : apercu.dataset.imageLocale);
          apercu.hidden = !photoChoisie || !url;
          if (!apercu.hidden) apercu.src = url;
          else apercu.removeAttribute('src');
        }
        const texte = form.elements.texte;
        if (texte) texte.readOnly = !editable;
        afficher('[data-aide-champs]', !editable && !fichier);
      }
      form.addEventListener('change', actualiser);
      form.addEventListener('reset', () => setTimeout(actualiser));
      actualiser();
    }
  }
  preparer(document);
  document.addEventListener('htmx:load', evenement => preparer(evenement.detail.elt.parentElement || document));
  document.addEventListener('htmx:afterSettle', evenement => {
    const cible = evenement.detail.target;
    if (cible?.querySelector('[data-illustration-enregistree]')) {
      cible.closest('li')?.querySelector('[id^="action-illustration-"]')?.focus({preventScroll: true});
    }
  });
  document.addEventListener('htmx:beforeCleanupElement', evenement => {
    for (const img of evenement.detail.elt.querySelectorAll('[data-apercu-fichier][src^="blob:"]')) {
      URL.revokeObjectURL(img.src);
    }
  });
})();
