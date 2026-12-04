(function () {
  const initialises = new WeakSet();
  function preparer(racine) {
    for (const form of racine.querySelectorAll('form[data-presentation]')) {
      if (initialises.has(form)) continue;
      initialises.add(form);
      const mode = form.elements.mode;
      function actualiser() {
        const editable = mode.value === 'remplacer';
        for (const champ of form.querySelectorAll('[name="icone"], [name="photo"], [name="photo-clear"]')) {
          champ.disabled = !editable;
        }
        const texte = form.elements.texte;
        if (texte) texte.readOnly = !editable;
        const aide = form.querySelector('[data-aide-champs]');
        if (aide) aide.hidden = editable;
      }
      mode.addEventListener('change', actualiser);
      form.addEventListener('reset', () => setTimeout(actualiser));
      actualiser();
    }
  }
  preparer(document);
  document.addEventListener('htmx:load', evenement => preparer(evenement.detail.elt.parentElement || document));
})();
