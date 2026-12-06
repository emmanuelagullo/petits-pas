+++
title = "Mettre à jour l’acquisition d’un élève"
description = "Faire passer une compétence de « pas encore observée » à « réussie », « en cours », puis revenir à l’état initial."
fiche = true
categorie = "observer"
publics = ["responsable", "associe"]
intentions = ["acquisition", "compétence", "réussie", "en cours", "observation", "élève"]
prerequis = "L’élève est actif dans une classe à laquelle vous êtes affecté. Seul le responsable peut changer l’état."
depart = "Accueil → classe → élève"
statut = "disponible"
+++

Depuis la classe, cliquez sur le nom de l’élève. Ses compétences sont
rangées par domaine. Pour documenter une situation précise, vous pouvez
[ajouter un commentaire ou une photo]({{< relref "/guide/observer/ajouter-trace-photo" >}}).

{{< capture-guide src="captures/acquisitions.png" alt="Page d’un élève des Coccinelles avec ses compétences classées par rubrique" caption="Le suivi individuel réunit les compétences travaillées par l’élève, leurs états et les accès aux traces." >}}

## Étapes

1. Ouvrir la classe, puis choisir l’élève.
2. Dans le bandeau, garder **Section de l’élève**, ou choisir une autre
   section ou **Tout le cycle**. Ce choix se retrouve dans les écrans de la
   classe jusqu’à la fin de la session.
3. Sélectionner une compétence une première fois pour la marquer **réussie**.
4. La sélectionner une deuxième fois pour la marquer **en cours**.
5. La sélectionner une troisième fois pour revenir à **pas encore observée**.

Ouvrez **Rechercher une compétence**, replié à la première ouverture après
la connexion, puis tapez quelques mots du libellé. Si la
compétence existe déjà pour d’autres élèves, la recherche permet
d’**Activer le suivi pour cet élève** dans la rubrique concernée. Si la classe
ne dispose d’aucune correspondance, elle peut proposer une compétence d’un
autre référentiel. **Ajouter au suivi** présélectionne l’élève ouvert.

Si vous décidez d’en créer une, **+ Ajouter une compétence** dans la rubrique
ouvre le formulaire avec l’élève déjà sélectionné. Vous pouvez élargir le
suivi à d’autres élèves ou choisir **Référentiel de la classe** si vous pouvez
le modifier. Voir [Ajouter ou reprendre une compétence]({{< relref "/guide/eleves-classes/ajouter-competences" >}}).

Le clic rapide utilise la date du jour pour le nouvel état. La dernière date de
réussite est conservée séparément lorsque l’état change.

## Choisir ou corriger la date de réussite

Ouvrir **Réussi · date**, ou **Date de la réussite**, dans la ligne de suivi :

- **Aujourd’hui** convient pour un nouveau constat ;
- **Conserver la précédente réussite** corrige une dévalidation accidentelle ;
- **Choisir une date** permet de saisir un constat fait un autre jour de l’année scolaire.

Après une revalidation, le panneau s’ouvre pour permettre ce choix sans imposer
une confirmation à chaque clic. Cliquer sur **Enregistrer la réussite** place
la compétence à l’état **Réussi** avec la date choisie. Cela ne modifie aucune
date de trace, de commentaire ou de photo. Les années closes restent en lecture seule.


## Résultat attendu

Le symbole et le libellé accessibles de la ligne reflètent immédiatement le
nouvel état, sans recharger toute la page. Le carnet et les grilles utilisent
ensuite cet état.

## Limites et refus

- Un enseignant associé peut consulter cet écran mais ne peut pas changer
  l’état. Une tentative directe est refusée, même si la ligne reste visible.
- Un contributeur n’ouvre pas le suivi complet : il utilise la page de
  contribution ciblée pour ajouter ses propres traces.
- Une affectation terminée ne donne plus accès à l’élève actif.

Voir les [règles détaillées des rôles]({{< relref "/roles/" >}}) et les
[situations de cumul ou de fin d’affectation]({{< relref "/roles/situations/" >}}).

## Réussite datée et état courant

Une réussite saisie librement place initialement l’état sur **Réussi**. Le changer ensuite conserve l’événement daté ; une trace ordinaire ne change toujours pas cet état.

Voir [le suivi libre et ses règles]({{< relref "/guide/observer/ajouter-reussite" >}}).
