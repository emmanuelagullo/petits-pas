+++
title = "Saisir une compétence pour toute la classe"
description = "Afficher tous les élèves pour mettre à jour rapidement une même compétence."
fiche = true
categorie = "observer"
publics = ["responsable", "associe"]
intentions = ["classe", "compétence", "saisie groupée", "élèves", "acquisition"]
prerequis = "La classe est active et comporte des élèves. Seul le responsable peut changer les états."
depart = "Accueil → classe → Saisir pour toute la classe"
statut = "disponible"
+++

## Étapes

1. Ouvrir la classe et choisir **Saisir pour toute la classe**.
2. Parcourir les rubriques ou ouvrir **Rechercher une compétence** et taper
   quelques mots. La recherche est repliée à la première ouverture après la
   connexion. Au-dessus des rubriques, **Sections de la classe** affiche
   les compétences des sections présentes. Vous pouvez choisir une autre
   section ou **Tout le cycle**. Ouvrir ensuite la compétence.
3. Pour chaque élève concerné, sélectionner sa ligne : **réussi**, **en cours**,
   puis **pas encore observé** se succèdent.
4. Utiliser **Saisir pour toute la classe** dans le fil d’Ariane pour retrouver
   la liste des compétences avec la section choisie.

{{< capture-guide src="captures/presentation/saisie-classe.png" alt="Compétences proposées pour la saisie collective chez Les Mésanges" caption="En saisie collective, Rémi commence par choisir la compétence travaillée." >}}

Pour partir d’un élève et retrouver ses compétences, ouvrez plutôt
[son suivi individuel]({{< relref "/guide/observer/mettre-a-jour-acquisition" >}}).
Après avoir choisi une compétence pour la classe, vous pouvez aussi
[ajouter une même trace à plusieurs élèves]({{< relref "/guide/observer/traces-communes" >}}).

### Ajouter une compétence pendant la saisie

Utilisez **+ Ajouter une compétence** dans la rubrique ou sous-rubrique
concernée. Depuis **Rechercher une compétence**, vous pouvez aussi reprendre
une compétence existante ou créer celle que vous cherchez. Pour une création,
le **Référentiel de la classe** est proposé si vous pouvez le modifier.
Vous pouvez sélectionner des élèves à la place. Après validation, la page de
saisie de la compétence s’ouvre. Voir les
[gestes d’ajout et de reprise]({{< relref "/guide/eleves-classes/ajouter-competences" >}}).

### Ajouter des traces individuelles

Ouvrir le **+** de l’élève dans la liste de la compétence. **Enregistrer la trace**
revient à sa ligne. **Enregistrer et passer à [prénom]** enregistre la trace
et ouvre la fiche de l’élève suivant sur la même compétence. Au-dessus du
formulaire, **Élève précédent** et **Élève suivant** suivent l’ordre de la liste
collective. Pour une compétence ciblée, ils passent seulement par les élèves
suivis. Le fil d’Ariane ramène à la ligne de l’élève.

{{< capture-guide src="captures/guide/observer/traces-par-eleve.png" alt="Trace individuelle ouverte depuis la liste collective" caption="La navigation nomme les élèves voisins et le fil d’Ariane ramène à la compétence." >}}

{{< capture-guide src="captures/guide/observer/filtres-competences.png" alt="Choix de la section au-dessus de la recherche et filtres de classement ouverts" caption="La recherche et les filtres permettent de retrouver une compétence dans le suivi collectif." >}}

## Résultat attendu

Dans le choix d'une compétence, une petite barre indique la répartition des
observations : réussites en vert, apprentissages en cours en orange, compétences
pas encore observées en gris. Le nombre de réussites est affiché sous la barre ;
les autres nombres apparaissent au survol ou lorsque le lien est sélectionné
au clavier. Les lecteurs d'écran disposent également des trois nombres.

Le total comprend les élèves non archivés inscrits dans cette classe pour son
année scolaire. Les états actuels sont les mêmes que dans la saisie : une
réussite conservée d'une année précédente compte aussi. Une absence
d'observation ne signifie pas que l'enfant ne maîtrise pas la compétence.

La page conserve la compétence en titre et présente une ligne par élève actif.
Chaque changement est enregistré immédiatement et apparaît aussi dans la fiche
individuelle de l’élève.

## Limites et refus

- L’enseignant associé peut consulter la saisie par classe et la grille, mais
  le changement d’état est réservé au responsable.
- La page signale explicitement une classe sans élève ; elle ne permet pas d’en
  inscrire un.
- Le responsable peut choisir **Ajouter une trace commune** pour
  partager un commentaire et une photo avec les enfants sélectionnés. Un
  enseignant associé accède aux traces existantes via **Voir les traces communes**. Voir [Ajouter une trace commune]({{< relref "/guide/observer/traces-communes/" >}}).

La [matrice des autorisations]({{< relref "/conception/documents/matrice-autorisations.org" >}}) distingue la
consultation du suivi de la modification des états.

## Compétences de certains élèves

Si la recherche ne donne rien dans la classe, elle peut proposer une compétence
d’un autre référentiel disponible. Choisissez **Ajouter au suivi** et vérifiez
les élèves concernés. Pour créer votre propre compétence, **+ Ajouter une
compétence** ouvre le formulaire depuis la rubrique. Après avoir créé ou ajouté la compétence, Petits Pas
ouvre sa page de saisie. Dans le fil d’Ariane, **Saisir pour toute la classe**
revient à sa ligne avec la recherche vide. Une compétence ciblée indique le nombre d’élèves suivis ; les autres restent **Hors du suivi**. Sa répartition porte seulement sur les élèves encore concernés.

Voir [Ajouter ou reprendre une compétence]({{< relref "/guide/eleves-classes/ajouter-competences" >}})
pour choisir entre créer une compétence, en reprendre une et la proposer à
toute la classe ou à certains élèves.

**Sélectionner toute la classe** coche toutes les cases proposées. Vérifiez le
nombre d’élèves sélectionnés et l’option **Enregistrer une réussite** avant de
valider.

Voir [le suivi libre et ses règles]({{< relref "/guide/observer/ajouter-reussite" >}}).

## Date du constat

Le clic rapide utilise aujourd’hui. La commande **Réussi · date** ou **Date de
la réussite**, sur chaque ligne d’élève, permet de conserver la précédente
réussite ou de choisir une date de l’année scolaire. Les dates des traces
restent indépendantes. Voir [corriger une date de réussite]({{< relref "/guide/observer/mettre-a-jour-acquisition" >}}).
