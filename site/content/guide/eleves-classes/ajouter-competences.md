+++
title = "Ajouter ou reprendre une compétence"
description = "Créer une compétence propre à l’école ou à une classe, puis la reprendre sans copier les réussites."
fiche = true
categorie = "eleves-classes"
publics = ["responsable", "direction"]
intentions = ["compétence", "ajout", "créer", "reprendre", "référentiel", "rentrée"]
prerequis = "Vous pouvez gérer les compétences de la classe ou proposer des compétences au niveau de l’école."
depart = "Classe → Compétences, ou Référentiels de l’école → Compétences proposées aux classes"
statut = "disponible"
+++

À l’ouverture de **Compétences**, la liste est centrée sur ce que la classe
utilise déjà. Recherchez un libellé ou ouvrez le filtre **Parcourir** pour
regarder un autre référentiel. Pour modifier ce que la classe utilise,
voir [Adapter les compétences]({{< relref "/guide/eleves-classes/adapter-competences" >}})
et [Organiser les rubriques]({{< relref "/guide/eleves-classes/organiser-rubriques" >}}).

## Étapes

1. Ouvrir **Compétences** dans la classe et taper quelques mots du libellé.
   Choisir la section dans le bandeau. Ouvrir **Filtres** pour préciser le domaine ou le sous-domaine.
   Dans **Parcourir**, choisissez les ajouts déjà faits à votre référentiel,
   les propositions de l’école, les ajouts des autres classes que vous
   gérez ou un référentiel disponible.
2. Sur un résultat, **Voir le suivi** ouvre la liste des élèves de cette
   compétence. **Ajouter au suivi**, quand il est proposé, permet de choisir
   les élèves concernés. **Ajouter cette compétence à la classe**, quand il
   est proposé, rend la compétence disponible à toute la classe.
3. Si une correspondance est écartée par les filtres, suivre le lien proposé
   pour la retrouver. Si la recherche ne trouve pas la compétence, ouvrir
   **+ Créer une compétence**. Dans le formulaire, choisir **Référentiel de la
   classe** pour les élèves actuels et futurs, ou **Élèves sélectionnés** pour
   les élèves choisis.
4. Vérifier le libellé, la section, le domaine et le sous-domaine si utile,
   puis enregistrer.

### Retrouver une compétence ou en créer une

Dans le formulaire, Petits Pas indique sous la description si une compétence de la
classe ou d’un autre référentiel disponible porte déjà le même libellé.
Vous pouvez retrouver son suivi, l’ajouter quand elle est disponible ou créer
une compétence distincte. Si vous avez déjà
choisi de créer une compétence distincte dans les résultats, ce choix vaut tant
que le libellé et les correspondances déjà présentées restent les mêmes.

Si le formulaire connaît la section (celle de l’élève, du filtre ou de la
classe lorsqu’elle est unique), **Repère de section** est déjà renseigné.
Si la classe est vide ou réunit plusieurs sections sans choix plus précis,
sélectionnez celle de la nouvelle compétence.

Dans **Compétences**, **Compétences mises à disposition par l’école** présente
séparément les propositions de l’école. Pour qu’une proposition entre dans
le suivi de votre classe, utilisez **Ajouter cette compétence à la classe**.

{{< capture-guide src="captures/presentation/resultats.png" alt="Résultats de la recherche de compétences sur le mot crayon" caption="La recherche garde les rubriques des compétences retrouvées." >}}

{{< capture-guide src="captures/presentation/recherche.png" alt="Recherche d’une compétence et proposition de création quand elle n’existe pas" caption="Rémi peut créer la compétence recherchée et choisir à qui elle sera proposée." >}}

### Chercher dans un autre référentiel

Dans **Filtres → Parcourir**, choisissez un référentiel disponible. Pour en découvrir d’autres, ouvrez [Parcourir les catalogues de la classe]({{< relref "/guide/eleves-classes/parcourir-catalogues" >}}).

{{< capture-guide src="captures/presentation/sources.png" alt="Filtres de la page Compétences avec le choix du référentiel" caption="Les filtres permettent de chercher dans le référentiel de la classe ou de parcourir un autre référentiel." >}}

## Résultat attendu

Créer dans une classe retient l’ajout uniquement dans cette classe annuelle.
Créer pour l’école le propose aux classes de cette année : chacune choisit de
le reprendre. La direction peut aussi **Proposer aux classes**
un ajout créé par une classe. Cette proposition conserve son identité et son
origine ; elle ne l’ajoute automatiquement à aucune autre classe.

Reprendre ne crée pas une nouvelle compétence et ne copie aucune réussite.
Les nouvelles observations sont saisies pour les élèves concernés, comme pour
les compétences de la base. Les ajouts apparaissent dans les rubriques et sous-rubriques de la classe.

Pour une compétence créée dans la classe, modifier directement **Libellé de
la compétence**. Pour décrire une autre compétence, créer une nouvelle compétence.
Le texte à la création reste conservé dans **Origine de cet ajout**.

Le bouton **Proposer cette compétence dans les prochaines saisies** indique si
elle est disponible pour les prochaines observations. Le désactiver ne retire
pas les observations déjà enregistrées dans le parcours.

Pour un ajout repris, **Garder le libellé d’origine** conserve le texte de sa
création ; **Utiliser mon libellé** permet une reformulation propre à la classe.
Si l’école a proposé un autre texte pour cette année, le choix s’appelle
**Suivre le libellé de l’école**, y compris pour un ajout créé dans la classe.

## Corriger un classement ou retrouver un doublon

Dans **Compétences**, ouvrir le menu **⋯** sur la ligne concernée.
Pour un ajout modifiable, **Modifier** donne accès au libellé et, selon les
droits, à la correction de la section et du classement. **Déplacer…** permet
de choisir la rubrique et la sous-rubrique d’affichage dans cette classe.
Les observations restent rattachées à la compétence.
Quand un ajout est partagé, la direction voit les utilisations avant d’enregistrer.
Les carnets clôturés gardent le classement conservé à la clôture.

Pour départager deux libellés identiques, vérifier la source, les élèves suivis
et les observations de chaque entrée. **Retirer du suivi** retire l’entrée des prochaines
saisies en conservant son historique. Pour la retrouver, ouvrir **Filtres**,
cocher **Inclure les compétences retirées du suivi**, puis choisir **Remettre dans le suivi** sur
la compétence. **Inclure les rubriques masquées** sert à afficher les rubriques
masquées dans leur ensemble.

## Changement de base et rentrée

Un ajout retenu reste présent lors d’un changement de base dans l’année.
L’aperçu du changement le compte séparément des compétences de la base.
À la nouvelle année, choisir explicitement les ajouts à reprendre. Les réglages
de libellé et de masquage de l’année précédente ne sont pas recopiés.

Masquer retire l’ajout des prochaines saisies, en conservant ses observations
antérieures. Il peut être montré à nouveau. À la clôture, le carnet conserve
le dernier état de la classe ; les changements ultérieurs des propositions
de l’école ne modifient plus ce carnet.

## Limites et refus

- Les [rubriques personnalisées de la classe]({{< relref "/guide/eleves-classes/organiser-rubriques" >}})
  servent au classement local. Les textes de la source restent consultables.
- Un texte identique n’assimile jamais deux compétences. [Relier deux compétences]({{< relref "/guide/eleves-classes/relier-competences" >}})
  permet d’expliquer un rapprochement sans copier de réussite.
- Une classe close reste consultable. Une classe peut démarrer avec des catégories seules. Si la base ou les choix
  ont changé, reconsulter la page avant d’enregistrer.
- Pour proposer un ancien ajout de l’école à la rentrée, la direction consulte
  la nouvelle année et clique sur **Proposer aux classes**.
  Les responsables peuvent aussi reprendre leurs ajouts précédents lorsqu’ils
  gèrent encore le référentiel de la classe qui les utilisait.

Voir aussi [adapter les libellés et masquer]({{< relref "/guide/eleves-classes/adapter-competences" >}})
et [choisir une base]({{< relref "/guide/eleves-classes/choisir-referentiel" >}}).

## Ajouter seulement pour certains élèves

Pour commencer depuis la fiche d’un élève ou dans **Saisir pour toute la classe**, utiliser **+ Ajouter une compétence** quand le bouton est proposé dans la rubrique.

Dans l’école fictive, connectez-vous avec le compte **Enseignant** pour ouvrir
**Les Cerfs-volants**. Cette classe a commencé avec des rubriques sans compétences
prédéfinies. Dans **Saisir pour toute la classe**, ouvrez **+ Ajouter une
compétence** dans une rubrique et essayez le parcours ciblé avec des élèves
fictifs. Avec **Les Mésanges**, qui utilisent une base, retrouvez la recherche
et le classement en sous-domaines.

{{< capture-guide src="captures/guide/observer/ajouter-reussite.png" alt="Formulaire de création d’une compétence pour des élèves fictifs" caption="Le suivi porte sur les élèves choisis. La saisie d’une réussite reste facultative." >}}

Voir [le suivi libre et ses règles]({{< relref "/guide/observer/ajouter-reussite" >}}).

Dans le référentiel de la classe, **+ Ajouter une compétence** ouvre le
formulaire avec la rubrique ou la sous-rubrique déjà renseignée. Les
emplacements vides sont accessibles hors recherche, si le référentiel
est ouvert à la modification.

Dans **Compétences**, la recherche conserve l’ordre des domaines et sous-domaines.
Les rubriques qui contiennent des résultats s’ouvrent pendant la recherche.
Dans le filtre **Parcourir**, les référentiels des autres classes actives de
l’école montrent leurs compétences communes visibles. Leurs suivis d’élèves
restent accessibles selon les autorisations habituelles.

Depuis **Compétences → Catalogues et partage**, ouvrez le catalogue concerné
pour retrouver ses référentiels et les réglages de mise à jour. **Voir les changements** détaille les écarts. **Marquer comme vu**
enregistre l’état examiné par l’équipe. Une nouvelle édition peut être choisie
depuis le résumé de mise à jour quand elle appartient au référentiel de la classe.
