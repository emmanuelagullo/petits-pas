+++
title = "Ajouter ou reprendre une compétence"
description = "Créer ou reprendre une compétence depuis la saisie collective, la fiche d’un élève ou Compétences, puis choisir qui la suivra."
fiche = true
categorie = "eleves-classes"
publics = ["responsable", "direction"]
intentions = ["compétence", "ajout", "créer", "reprendre", "référentiel", "rentrée"]
prerequis = "Vous pouvez gérer les compétences de la classe ou proposer des compétences au niveau de l’école."
depart = "Classe → Saisir pour toute la classe, fiche d’un élève, ou Compétences"
statut = "disponible"
+++

## Choisir d’où partir

Depuis **Saisir pour toute la classe**, ajoutez une compétence au moment où
vous vous apprêtez à l’observer. Depuis la fiche d’un élève, partez de son suivi.
Ouvrez **Compétences** pour préparer le référentiel, parcourir explicitement
d’autres référentiels ou modifier une compétence existante.

| Depuis | Pour commencer | Choix proposé pour une création |
| --- | --- | --- |
| **Saisir pour toute la classe** | Ouvrez la rubrique travaillée ou cherchez quelques mots. | **Référentiel de la classe**. Si vous choisissez **Élèves sélectionnés**, les élèves de la classe sont déjà cochés : ajustez la liste. |
| **Fiche d’un élève** | Ouvrez la rubrique concernée ou **Rechercher une compétence**. | **Élèves sélectionnés**, avec cet élève coché. |
| **Compétences** | Cherchez un libellé ou ouvrez le référentiel éditable de la classe. | **Référentiel de la classe**. Pour un ajout ciblé, choisissez les élèves concernés. |

Les deux choix sont proposés depuis les trois écrans si vous avez le droit
de modifier le référentiel. **Référentiel de la classe** concerne les élèves
actuels et futurs. **Élèves sélectionnés** concerne les inscriptions actuelles,
même si vous cochez toute la classe.

{{< capture-guide src="captures/presentation/saisie-classe.png" alt="Liste des compétences en saisie collective chez Les Mésanges" caption="En saisie collective, partez de la rubrique travaillée ou de la recherche." >}}

## Rechercher, reprendre ou créer

1. Si vous connaissez la rubrique ou sous-rubrique, cliquez sur **+ Ajouter
   une compétence** à cet endroit. Le classement est déjà renseigné. Vous
   pouvez aussi rechercher le libellé puis utiliser **+ Créer** à côté de la
   recherche. Le texte déjà saisi est repris dans le formulaire.
2. Si une compétence convient déjà, ouvrez son suivi. Sur la fiche élève,
   **Activer le suivi pour cet élève** permet d’utiliser une compétence déjà
   suivie pour d’autres élèves. Pour un résultat venu d’un autre référentiel,
   **Ajouter au suivi** permet de vérifier qui suivra la compétence. Depuis
   la saisie collective, cette reprise propose les élèves de la classe et
   vous pouvez choisir la portée avant de valider. Une reprise ne copie
   aucune réussite.
3. Pour créer, vérifiez la **Description de la compétence**, le classement
   et le **Repère de section**. La section peut être préremplie par le filtre,
   la fiche de l’élève ou le niveau d’une classe à section unique.
   Sous **Choisir qui suivra cette compétence**, vérifiez la portée puis
   cliquez sur **Créer la compétence**.

Si le formulaire retrouve une compétence au même libellé, il permet de
consulter son suivi ou de la reprendre. Utilisez **Créer une compétence
distincte** quand il s’agit bien d’un autre apprentissage. Une éventuelle
réussite ou trace à la création se règle dans les
[compléments d’un suivi ciblé]({{< relref "/guide/observer/ajouter-reussite" >}}).

{{< capture-guide src="captures/guide/observer/ajouter-reussite.png" alt="Formulaire de création ouvert depuis la saisie collective, avec le suivi ciblé sélectionné" caption="Chez Les Cerfs-volants, Rémi a choisi Élèves sélectionnés pour limiter le suivi à un groupe." >}}

Après création ou reprise depuis **Saisir pour toute la classe**, Petits Pas
ouvre la saisie de la compétence. En revenant à la liste collective, vous
retrouvez la compétence mise en évidence et le champ de recherche vide.
Depuis la fiche élève, le formulaire de création revient à cette fiche.
Depuis **Compétences**, retrouvez l’ajout dans la liste.

## Parcourir les référentiels et gérer les ajouts depuis Compétences

Ouvrez **Filtres → Parcourir** pour choisir explicitement un référentiel.
Vous y trouvez notamment les **Compétences mises à disposition par l’école**
et les référentiels disponibles à la reprise. **Ajouter cette compétence à
la classe**, lorsqu’il est proposé, l’ajoute au suivi de la classe.
Si vous souhaitez explorer d’autres sources, consultez
[les catalogues de la classe]({{< relref "/guide/eleves-classes/parcourir-catalogues" >}}).

{{< capture-guide src="captures/presentation/resultats.png" alt="Résultats de la recherche de compétences sur le mot crayon" caption="Les résultats de la recherche restent classés par rubrique." >}}

{{< capture-guide src="captures/presentation/recherche.png" alt="Recherche d’une compétence et proposition de création quand elle n’existe pas" caption="Depuis Compétences aussi, la recherche peut préparer une création." >}}

{{< capture-guide src="captures/presentation/sources.png" alt="Filtres de la page Compétences avec le choix du référentiel" caption="Le filtre Parcourir permet de choisir dans quel référentiel chercher." >}}

Pour reformuler, déplacer ou retirer une compétence du suivi, voir
[Adapter les compétences]({{< relref "/guide/eleves-classes/adapter-competences" >}}).
Pour modifier les noms, l’ordre ou la visibilité des rubriques, voir
[Organiser les rubriques]({{< relref "/guide/eleves-classes/organiser-rubriques" >}}).

## Proposer à l’école ou reprendre à la rentrée

La direction peut créer un ajout depuis **Référentiels de l’école** ou
proposer aux classes un ajout déjà créé dans une classe. Chaque classe
choisit de le reprendre. La proposition conserve son identité et son origine.

Un ajout retenu reste présent si la classe change de base pendant l’année.
À la rentrée, choisissez explicitement les ajouts à reprendre. Une classe
close reste consultable et son carnet conserve l’état de la clôture.
Pour les droits et les choix annuels, voir
[Les référentiels de l’école]({{< relref "/guide/eleves-classes/referentiels-ecole" >}})
et [Préparer la rentrée]({{< relref "/guide/eleves-classes/preparer-rentree" >}}).
