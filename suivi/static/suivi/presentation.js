for (const form of document.querySelectorAll('form[data-presentation]')) {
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
