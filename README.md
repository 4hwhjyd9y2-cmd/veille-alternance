# Veille alternance ingenieur, Nantes

Deux outils qui marchent ensemble, heberges sur ce depot :

1. **une veille** : un script Python que GitHub Actions execute tous les matins.
   Il parcourt les offres d'alternance de dix-huit grands employeurs a Nantes,
   ajoute celles d'autres employeurs proches du profil, filtre, et envoie un
   recap par mail a 8h, heure de Paris, meme sans nouveaute ;
2. **un suivi de candidatures** : une page web publiee par GitHub Pages, ou
   les offres retenues arrivent toutes seules et ou l'on gere leurs statuts.

Aucun serveur, aucune IA dans le tri des offres : une tache planifiee Claude sert
seulement d'horloge, parce que celle de GitHub est en retard. GitHub Actions est
gratuit et sans limite de minutes pour un depot public ; un passage dure
quelques minutes.

---

## 1. A quoi ca sert, et pour qui

Marin, 23 ans, eleve ingenieur au Cnam, actuellement en alternance chez SPIE
Industrie Ouest, cherche une alternance pour la suite de son cycle ingenieur.
Tout le parametrage decoule de ses contraintes, et c'est ce qui explique la
severite des filtres.

**Ce qu'il cherche**

| Critere | Valeur |
|---|---|
| Contrat | alternance, apprentissage, professionnalisation |
| Niveau | Bac+4 ou Bac+5 uniquement : cycle ingenieur, master |
| Zone | Nantes et sa proche peripherie |
| Employeurs | dix-huit grands employeurs, filiales comprises ; les autres employeurs de Nantes dans une section a part, « A regarder » |
| Domaines | technique, performance energetique et EnR, conduite de projet et d'affaires, QSE |

**Ce qu'il ne veut pas**, et qui a motive chaque exclusion : les niveaux BTS,
BUT, licence pro et inferieurs ; les metiers d'execution, meme etiquetes
alternance ; les fonctions support, RH, achats, communication, commercial,
informatique de gestion ; les agences d'interim et les organismes de formation
qui republient les offres des autres ; les communes eloignees de Loire-
Atlantique, Saint-Nazaire et Donges comprises ; les stages deguises en
alternance ; les entreprises dont les avantages sociaux seraient en retrait de
ceux des grands groupes.

**Les dix-huit employeurs suivis** : EDF, VINCI, NaTran, GRDF, Airbus, SPIE,
Bouygues, Eiffage, Engie, Naval Group, RTE, Veolia, Suez, SNCF, et depuis
novembre 2026 ArcelorMittal (usine de Basse-Indre), Saunier Duval (groupe
Vaillant, usine de Nantes), GE Vernova (bureau d'ingenierie eolien en mer a
Nantes) et Idex (services energetiques, reseaux de chaleur). Ces quatre-la ont
ete choisis en partant de Nantes : grands employeurs installes dans la zone,
avec des postes d'ingenieur dans les memes domaines et des avantages proches.
Idex est plus petit que les autres (5 000 a 10 000 salaries) mais affiche
13e mois et prime de vacances. Idex et Vaillant Group sont inconnus de Jobijoba :
Idex est lu sur HelloWork et La bonne alternance, Saunier Duval sur Jobijoba et sur son site. Les filiales
sont declarees nommement dans le code, parce que les annonces sortent presque
toujours au nom de la filiale : Omexom, Citeos, Cegelec et Actemium pour VINCI,
Dalkia, Enedis et EDF Renouvelables pour EDF, Equans, Axima, Ineo et Colas pour Bouygues,
Engie Solutions et Engie Green pour Engie, Clemessy pour Eiffage, et ainsi de
suite.

---

## 2. Architecture

```
Tache planifiee Claude, 7h37 a Paris (crons GitHub en secours)
        |
        v
GitHub Actions (un seul passage par jour)
        |
        v
    veille.py
        |-- lit  etat.json       (annonces deja vues, pour ne rien signaler deux fois)
        |-- lit  75 pages de liste Jobijoba (18 employeurs et leurs filiales)
        |-- lit  20 pages de liste HelloWork (listes Nantes et pages entreprise)
        |-- interroge les API La bonne alternance et France Travail, si leurs secrets existent
        |-- lit les sites carrieres de dix employeurs (carrieres.py)
        |-- lit la boite des alertes mail, en lecture seule, si ses secrets existent
        |-- lit  chaque fiche jamais vue, et son bloc JSON-LD JobPosting
        |-- filtre : employeur, contrat, lieu, date, metier, niveau, domaine
        |-- attend 8h et envoie le mail (SMTP Gmail, mot de passe d'application)
        |-- ecrit etat.json et offres.json, seulement si le mail est parti
        v
  commit automatique de etat.json, offres.json et veille.log
        |
        v
GitHub Pages sert index.html
        |
        v
  index.html lit offres.json, fusionne les nouveautes dans le
  stockage du navigateur, et affiche le suivi
```

**Le point de conception le plus important** : le script ne lit pas la mise en
page des sites. Il repere les annonces a la forme de leurs URLs, puis lit dans
chaque fiche le bloc de donnees structurees `JobPosting` au format schema.org,
celui que les sites emploi publient pour Google. Ce bloc donne le titre,
l'employeur, le lieu, la date, le type de contrat et la description. Un site
peut donc refaire tout son design sans rien casser.

**La source** est Jobijoba, parce qu'il propose une page deja filtree
« alternance chez tel employeur dans tel departement », ce qui evite de
parcourir des milliers d'annonces. Compter un jour de decalage possible avec
le site de l'employeur.

**Une page par filiale, pas seulement par groupe.** La page d'un groupe ne
remonte pas toujours les annonces de ses filiales : en octobre 2026, la page
EDF ne montrait aucune des cinq annonces publiees par Enedis, alors qu'elle
montrait bien celles de Dalkia et de Framatome. Le dictionnaire `SLUGS`
liste donc, pour chaque groupe, toutes les filiales qui publient sous leur
propre nom. La page principale du groupe est lue pour le departement et pour
la ville de Nantes, les filiales pour le departement seulement. Exemple le
plus parlant : Jobijoba ne connait pas le nom Equans, mais sa page Axima
remonte toutes les annonces Equans, quinze en octobre 2026 contre quatre sur
la page Bouygues. Axima et Ineo sont ranges sous Bouygues, puisqu'ils
appartiennent a Equans depuis 2022.

**Un second site : HelloWork.** Jobijoba relaie mal certains employeurs.
HelloWork comble une partie du trou : en octobre 2026, sa page Equans a
Nantes comptait 47 offres contre 15 sur Jobijoba, et sa liste « alternance
master Nantes » remontait une offre Veolia d'ingenieur methodes et
maintenance absente de Jobijoba. Le script lit deux sortes de pages HelloWork,
listees dans `HELLOWORK` : des listes d'alternance par commune (Nantes,
Saint-Herblain, Carquefou, Reze, Bouguenais, Orvault) et la liste « master
Nantes », tous employeurs confondus, puis des pages entreprise a Nantes,
tous contrats confondus. Les filtres employeur et contrat font le tri ensuite.
Le `robots.txt` de HelloWork interdit toute adresse contenant un « ? », donc
toute pagination : seule la premiere page de chaque liste est lue, soit les
vingt offres les plus recentes. Avec un passage quotidien, c'est suffisant.
Une meme offre publiee sur les deux sites n'est signalee qu'une fois : son
empreinte est gardee soixante jours dans `etat.json`, cle `signatures`.

**Deux API publiques, facultatives.** Si leurs secrets sont presents, le
script interroge aussi La bonne alternance (beta.gouv, offres d'apprentissage
de niveau bac+5 ou sans niveau precise, dans un rayon de 25 km autour de
Nantes) et l'API Offres d'emploi de France Travail (contrats d'apprentissage
et de professionnalisation, meme rayon, publies depuis 31 jours). Les offres
arrivent deja structurees : `fiche_api` en fait le meme dictionnaire
qu'`analyser_fiche`, sans aucune page a ouvrir, et les memes filtres trient.
Elles passent avant les fiches des sites, donc le plafond de fiches ne les
touche pas. Sans secret, l'API est simplement sautee ; en cas d'erreur, le
journal le dit et le passage continue avec les autres sources. La bonne
alternance est interrogee jusqu'a trois fois quand sa reponse est illisible.

**La section « A regarder ».** Une offre d'un employeur hors des dix-huit
groupes passe les memes filtres, avec des exigences de plus : le niveau Bac+4
ou Bac+5 est ecrit (`NIVEAU_PROUVE`), l'alternance est bien le contrat propose
(`alternance_prouvee`), le domaine est dans le titre, et l'employeur n'est ni
une ecole ni une agence (`EMPLOYEURS_KO`, `EMPLOYEURS_KO_AUTRES`,
`MOTS_EMPLOYEUR_KO`). `DOMAINE_KO_AUTRES` ecarte l'informatique et le digital. Ces offres portent le groupe
`AUTRE_EMPLOYEUR` dans `offres.json` et une etiquette sur la page de suivi.

**Les sites carrieres.** `carrieres.py` contient un lecteur par site : SPIE,
VINCI, Veolia, Bouygues (avec Equans et Colas), Enedis, NaTran, RTE, SNCF, ENGIE
(avec GRDF) et Saunier Duval. Chacun lit la liste des alternances, de la region
quand le site sait filtrer, sinon de toute la France, et compare le nombre lu au
compteur affiche. Un ecart, un filtre ignore ou une page changee leve `Panne` :
le mail dit « Sans reponse » plutot que « rien de neuf ». `offres_carrieres`
n'ouvre ensuite la fiche que des annonces jamais vues, recentes et proches de
Nantes, puis les memes filtres et le meme anti-doublon s'appliquent. Une fiche
qui ne s'ouvre pas est signalee dans le mail et relue au passage suivant. Ces sites
sont lus avant Jobijoba : le lien du mail mene donc d'abord au site officiel.
Les adresses choisies sont permises par les `robots.txt`. Pour ajouter un site,
ecrire un lecteur et une ligne dans `SITES`.

**La boite des alertes.** Les alertes mail des sites carrieres des groupes,
et celles de LinkedIn par transfert, arrivent a une adresse Gmail dediee.
Le script la lit en IMAP, en lecture seule (`BODY.PEEK`, boite ouverte en
`readonly` : rien n'est marque lu, deplace ni supprime), sur les dix derniers
jours. `liens_du_mail` garde les liens dont le texte ressemble a un intitule
d'offre et ecarte desabonnement, reglages, reseaux sociaux et boutons
generiques (`LIENS_TEXTE_KO`, `LIENS_URL_KO`). Chaque lien devient une fiche :
la page de l'offre si elle publie ses donnees `JobPosting` et que robots.txt
permet de la lire (60 pages au plus par passage), sinon `fiche_alerte`, qui
prend l'intitule du lien, le texte qui le suit et l'expediteur. Le contrat
est accepte si le mail parle d'alternance ; sans ville citee, la ville est
celle de l'alerte, Nantes. Les memes filtres et le meme anti-doublon
s'appliquent ensuite. Un lien de suivi (SendGrid, `click.`, etc.) est resolu
avant tout : on suit la redirection, on garde l'adresse finale sans parametres
de suivi, et la page est lue a cette adresse, robots.txt compris. Le journal et
`offres.json` sont publics : ni l'adresse de la boite, ni son nom, ni un lien
de suivi n'y figurent. Secrets `ALERTES_ADRESSE` et `ALERTES_MOT_DE_PASSE`.

**Sources en panne.** Chaque mail finit par la liste des sources lues, avec leur
nombre d'annonces, et de celles en panne : Jobijoba ou HelloWork sans aucune
annonce sur toutes leurs pages, une API sans reponse ou a zero annonce, une
boite d'alertes injoignable (une boite sans alerte du jour n'est pas une
panne). Un site qui refuse l'acces trois fois de suite (401, 403, 429) n'est plus
interroge pendant ce passage.

**Le piege des noms inconnus.** Quand Jobijoba ne connait pas un nom
d'entreprise, il ne renvoie pas une page vide : il renvoie toutes les
alternances du departement, plus de 1300 offres de vendeur, de commercial ou
de magasinier, sous le titre « Alternance en Loire-Atlantique ». C'etait le cas
d'Actemium et d'Equans en octobre 2026. La fonction `page_generique` reconnait
ce cas au titre de la page, qui ne contient alors pas le nom cherche, et
ignore la page. Ajouter une filiale a `SLUGS` est donc sans risque.

**La separation des roles entre les deux fichiers de donnees** :
`etat.json` est la memoire du script, `offres.json` est le pont vers la page.
Le script n'ecrase jamais une offre deja presente dans `offres.json`, et la
page n'ecrit jamais dans `offres.json`. Les statuts et les notes vivent
uniquement dans le navigateur.

---

## 3. Les fichiers

| Fichier | Role |
|---|---|
| `veille.py` | tout le scan et l'envoi du mail, une seule dependance : `requests` |
| `carrieres.py` | les lecteurs des sites carrieres, un par site |
| `.github/workflows/veille.yml` | la planification, les secrets, le commit automatique |
| `index.html` | la page de suivi, autonome, sans dependance a part deux polices Google |
| `offres.json` | les offres retenues, ecrit par le script, lu par la page |
| `etat.json` | les references deja traitees, avec la date et le motif de rejet |
| `veille.log` | le journal cumulatif de tous les passages |
| `test_filtres.py` | les cas de test des filtres, de l'horaire et du mail, a lancer en local |
| `config.exemple.ini` | modele de configuration, utile seulement hors GitHub |
| `MISE-A-JOUR.md` | la procedure d'installation depuis une tablette |

---

## 4. Le script en detail

### Reglages en haut de fichier

| Constante | Valeur | Role |
|---|---|---|
| `DELAI_ENTRE_REQUETES` | 1.0 s | politesse envers les sites interroges |
| `TIMEOUT` | 30 s | abandon d'une requete trop lente |
| `MAX_FICHES_PAR_PASSAGE` | 200 | plafond de securite |
| `BUDGET_SECONDES` | 20 min | le vrai garde-fou : le passage s'arrete au temps, pas au nombre |
| `AGE_MAX_JOURS` | 30 | au-dela, l'annonce est consideree comme perimee |

### Listes de filtrage

| Liste | Contenu |
|---|---|
| `EMPLOYEURS` | dictionnaire groupe vers noms acceptes, filiales comprises |
| `EMPLOYEURS_KO` | interim, organismes de formation, homonymes (Spie Batignolles, Sup De Vinci) |
| `COMMUNES_OK` | Nantes et sa proche peripherie, une vingtaine de communes |
| `COMMUNES_KO` | Loire-Atlantique mais trop loin : Saint-Nazaire, Montoir, Donges, Ancenis… |
| `MOTS_ALTERNANCE` | ce qui prouve le contrat |
| `CONTRAT_KO` | stage, PFE, VIE, interim |
| `NIVEAU_OK` / `NIVEAU_KO` | Bac+4 et Bac+5 contre tout le reste |
| `DOMAINES` | quatre familles de mots-cles, cles `technique`, `energie`, `projet`, `qse` |
| `ORDRE_FAMILLES` | ordre d'essai des familles, volontairement `projet` avant `technique` |
| `DOMAINE_KO` | fonctions support |
| `METIERS_KO` | metiers d'execution reperables au titre |

### Fonctions principales

- `sources_jobijoba()` construit les 75 pages de liste a interroger a partir de `SLUGS`.
- `sources_hellowork()` construit les 20 pages HelloWork a partir de `HELLOWORK`.
- `page_generique(html, slug)` detecte une page que Jobijoba a remplacee par la liste
  generique du departement, et la fait ignorer.
- `telecharger(url)` respecte `robots.txt` avant chaque requete, via
  `urllib.robotparser`, et attend une seconde apres chaque appel.
- `extraire_refs(html, motif)` sort les references d'annonces d'une page de
  liste, par expression reguliere sur la forme des URLs.
- `analyser_fiche(html, url)` lit le bloc `JobPosting`, et retombe sur la
  balise `title` et le texte brut de la page quand ce bloc manque.
- `nettoyer_titre(brut)` coupe l'habillage du site dans un titre de repli et
  decode les entites HTML.
- `date_dans_texte(texte)` lit une date affichee en clair : `2026-09-24`,
  `11/11/2024`, `11 novembre 2024`, « il y a 3 jours ».
- `contient_mot(texte, mots)` cherche un mot dans un texte, avec frontieres de
  mot pour les mots de cinq caracteres ou moins.
- `trouver_groupe(fiche)` identifie l'employeur.
- `verifier(fiche)` applique tous les filtres et renvoie soit
  `(groupe, famille)`, soit `(None, motif de rejet en clair)`.
- `signature(fiche, groupe)` calcule une empreinte pour fusionner la meme
  annonce arrivee par deux chemins.
- `passage(test, force_mail)` orchestre le tout.

### Ordre des filtres, et pourquoi

L'ordre n'est pas anodin, chaque etape a ete placee apres un vrai faux positif.

1. **Employeur**, juge sur le champ employeur declare et le titre, jamais sur
   le bas de page.
2. **Contrat**, cherche dans le titre, la description et le champ
   `employmentType` des donnees structurees.
3. **Lieu**, la commune de la fiche fait foi, pas celle affichee par
   l'agregateur.
4. **Date**, moins de trente jours, et une annonce sans date lisible est
   ecartee.
5. **Metier**, ecarte les intitules d'execution.
6. **Niveau**, un refus dans le titre est sans appel, sinon le titre et la
   description sont lus ensemble.
7. **Domaine**, quatre familles, essayees d'abord sur le titre puis sur la
   description.

### Horaire

GitHub execute ses crons avec des heures de retard, mais demarre un lancement a
la demande en quelques secondes. Une tache planifiee Claude, chaque jour a 7h37
heure de Paris, lance donc le workflow a la demande :

```
gh api -X POST repos/4hwhjyd9y2-cmd/veille-alternance/actions/workflows/veille.yml/dispatches -f ref=main -f 'inputs[planifie]=true'
```

Le script collecte, puis `secondes_avant_envoi` lui fait attendre 8h pour
envoyer le mail. La tache relance a 8h37 dans tous les cas : si le premier
passage a reussi, `heure_de_passer` refuse le second, d'apres la cle
`dernier_passage` de `etat.json`. C'est pourquoi l'etape finale du workflow
essaie cinq fois de pousser cet etat : sans lui, un second mail partirait.

Les deux crons du workflow (06:17 et 07:17 UTC, soit 8h17 a Paris l'ete puis
l'hiver) restent en secours : le jour ou la tache Claude ne part pas, le recap
arrive en retard, mais il arrive. Un cron de la veille execute en pleine nuit
n'envoie rien, sauf si deux jours entiers ont ete manques. Un mail parti avant
`DEBUT_COLLECTE` compte pour la veille (`jour_du_recap`) : celui de 8h part quand
meme.

Un lancement a la main, bouton **Run workflow**, passe toujours et envoie son
mail tout de suite. Avec la case `essai`, le mail est seulement affiche dans le
journal : rien n'est envoye ni enregistre.

### Envoi du mail

Un mail par passage, meme sans nouveaute :

- **Nouvelles offres** chez les dix-huit employeurs, ou « Rien de neuf » ;
- **A regarder, chez d'autres employeurs** : dix offres au plus, le reste est
  dans la page de suivi ;
- **Deja signalees** : les offres des dix-huit signalees depuis moins de trente
  jours, sauf celles dont la page dit qu'elles sont retirees (`retiree`) ;
- **Sources** : annonces lues par source, et sources en panne.

Si aucune source ne repond, l'objet devient « sources injoignables » : une panne
ne doit jamais ressembler a un resultat.

L'envoi est tente trois fois, seulement quand le serveur n'a surement rien
accepte. S'il echoue, rien n'est enregistre, le passage finit en rouge, et le
suivant reprend les memes offres. Une coupure pendant l'envoi n'est
pas retentee, pour ne jamais creer de doublon : tout est enregistre, mais le
passage finit en rouge, car le mail a pu ne pas arriver.

Un passage vert veut donc dire que le recap du jour est parti, ou que le passage
a ete saute : son journal dit alors « Pas de passage maintenant ».

Une annonce publiee par erreur et republiee par les sites s'ecarte dans
`ANNONCES_ECARTEES`, avec une date de fin.

### Options en ligne de commande

```
python veille.py                passage complet, le mail part tout de suite
python veille.py --test         aucun mail envoye, le mail est affiche
python veille.py --reset        oublie toutes les annonces deja vues
python test_filtres.py          rejoue les cas de test
```

---

## 5. La page de suivi

Une seule page, `index.html`, sans framework. Les donnees vivent dans le
`localStorage` du navigateur, sous la cle `suivi-alternance-v1`.

**Statuts** : a etudier, a postuler, postule, relance, entretien, accepte,
refus, archive. Passer une offre a « postule » enregistre la date du jour.
Dix jours plus tard sans changement, un bandeau signale la relance.

**Fusion** : au chargement, la page lit `offres.json` et ajoute les offres dont
l'identifiant est inconnu. Elle ne touche jamais a une offre deja presente,
donc les statuts et les notes survivent a tous les passages de la veille. Les
offres supprimees a la main sont memorisees sous la cle
`suivi-alternance-supprimes` et ne reviennent pas.

**Sauvegarde** : boutons d'export et d'import en JSON. Indispensable, puisque
le stockage navigateur ne survit ni a un effacement des donnees de navigation,
ni a un changement d'appareil. Le fichier contient les offres et la liste des
offres supprimees (`{"format": "suivi-alternance", "version": 2, "offres":
[...], "supprimes": [...]}`) ; l'ancien format, une simple liste, reste lisible.
A l'import, la sauvegarde l'emporte : une offre deja presente est remise dans
l'etat de la sauvegarde. Sinon, sur un nouvel appareil, la page ayant deja
ajoute les offres de la veille au statut « a etudier », l'import perdait tous
les statuts et les notes.

**Recherche** : un champ filtre les cartes sur l'intitule, l'employeur, le
groupe, la commune et les notes, sans tenir compte des accents.

**Lien direct** : `index.html#offre-<identifiant>` ouvre la page sur la carte
de l'offre et la met en evidence. Chaque offre du mail porte ce lien.

**Liens surs** : seuls les liens `http` et `https` sont affiches, puisqu'une
partie d'entre eux vient desormais d'une API exterieure.

**Limite connue** : la page doit etre servie par une adresse `https`. Chrome
refuse le stockage local a une page ouverte depuis un fichier telecharge.

---

## 6. Ce qui a deja ete corrige, et pourquoi

Cette section est la plus utile en cas de modification : chaque regle du code
vient d'un vrai faux positif. Les reintroduire serait refaire les memes
erreurs.

| Symptome observe | Cause | Correctif en place |
|---|---|---|
| Une offre BNP Portzamparc classee SNCF | l'employeur etait cherche dans toute la page, or « SNCF » apparait dans le pied de page de l'agregateur | l'employeur n'est juge que sur le champ declare et le titre |
| « RTE » attrapait porte, carte, ouverte | recherche par sous-chaine | `contient_mot` impose des frontieres de mot sous six caracteres |
| « Alternance BTS ATI » retenue | le niveau acceptable etait teste avant le niveau refuse | un refus de niveau dans le titre est sans appel |
| Conducteur de travaux ecarte | le mot « conducteur » figurait parmi les metiers d'execution | exception explicite, conducteur de travaux est un poste d'ingenieur |
| PFE Eiffage annonce a Carquefou, en realite a Tours | lieu lu sur l'agregateur | la fiche fait foi, et « PFE » est un motif de rejet du contrat |
| Une offre SPIE de 2019 remontee | pas de date dans les donnees structurees | lecture de la date dans le texte, et rejet si elle reste introuvable |
| Une offre Engie du 11/11/2024 remontee | date absente, donc filtre des trente jours inapplique | idem, et une date incoherente dans le futur est aussi rejetee |
| La meme offre deux fois dans le suivi | l'identifiant contenait le nom du groupe, donc deux pages donnaient deux identifiants | l'identifiant est `jobijoba-<reference>`, independant du chemin |
| Technicien CVC retenu | la liste ne contenait que « technicien de maintenance » | « technicien » seul, plus installateur et frigoriste |
| Assistant gestionnaire d'actifs SNCF retenu | la liste ne contenait que « assistant de gestion » | « assistant » seul, plus gestionnaire d'actifs |
| Titre illisible avec l'habillage du site | fiche sans donnees structurees, titre pris dans la balise `title` | `nettoyer_titre` coupe au premier separateur et decode les entites |
| « Ingenieur d'affaires HTB » classe en technique | le mot HTB est dans la famille technique | `ORDRE_FAMILLES` place `projet` avant `technique` |
| Les annonces Enedis n'apparaissaient jamais | la page Jobijoba EDF ne regroupe pas toutes les filiales | une page par filiale dans `SLUGS` |
| Une page filiale renvoyait 1376 offres de vendeur | Jobijoba remplace un nom inconnu par la liste generique du departement | `page_generique` ignore ces pages |
| Equans, Veolia et les marques VINCI Energies largement absents | une seule source, Jobijoba, qui relaie mal ces employeurs | HelloWork en second site |
| La meme offre signalee deux fois, une fois par site | identifiant different sur chaque site | empreinte gardee soixante jours |
| Lancement manuel sans reponse | la regle des sept jours s'appliquait aussi aux lancements manuels | un mail a chaque passage, la regle a disparu |
| Un mail au HTML casse suivi d'un correctif | le HTML etait place dans le corps texte | deux versions distinctes, `set_content` en texte et `add_alternative` en HTML |
| HelloWork entierement « interdit par robots.txt » | `rp.read()` lit robots.txt avec l'agent Python-urllib, que HelloWork refuse (403), et robotparser conclut alors que tout est interdit | `autorise` lit robots.txt avec nos propres entetes, puis l'analyse |
| « Appui a la gestion des contrats d'alternance » Enedis retenu | fonction support RH non reconnue | « gestion des contrats », « appui a la gestion », « gestion administrative » dans `DOMAINE_KO` |
| La meme offre Enedis retenue deux fois | un titre portait la reference « (2026-184204) », l'autre non, donc deux empreintes | `signature` ignore la reference entre parentheses et la commune en fin de titre |
| « Alternance Ingenieur Travaux Telecom » HelloWork ecartee en « fonction support » | le titre de repli HelloWork finit par « - Recrutement par … », et « recrutement » est dans `DOMAINE_KO` | `nettoyer_titre` coupe aussi a « - Recrutement par » |
| « Apprenti ambulancier » Keolis retenu | metier absent de `METIERS_KO`, et Saint-Philbert-de-Grand-Lieu absent de `COMMUNES_KO` | ambulancier, chauffeur, conducteur de bus ajoutes ; Saint-Philbert ecarte |
| « Trouver mon futur emploi », « Autre site » pris pour des offres | liens de navigation des mails de bienvenue | fragments ajoutes a `LIENS_TEXTE_KO` |
| Intitules « Planning Engineer Job Details » | texte des liens des mails jobs2web (Engie) | suffixe retire dans `liens_du_mail` |
| Alertes GRDF classees Engie | elles partent de jobs.engie@..., et Engie etait cherche avant GRDF | GRDF et NaTran avant Engie dans `EMPLOYEURS`, sujet du mail lu |
| Offre Veolia ecartee comme « employeur hors perimetre (Stage) » | Jobijoba declare parfois « Stage » comme employeur, et la description n'etait lue que sans employeur declare | `EMPLOYEURS_GENERIQUES` : un tel nom est oublie, l'employeur est cherche dans la description |
| Dates « Publiee le 13 novembre » ignorees | `date_dans_texte` exigeait une annee | date de publication sans annee lue, l'an dernier si elle tombe dans le futur ; une date de debut de contrat n'est pas prise |
| Stage « Stagiaire Ingenieur d'Etudes CVC » retenu (mail Bouygues du 14 novembre) | le sujet des mails Bouygues commence par le nom de la boite, qui contient « alternance » : le contrat etait toujours juge bon, et « stage » seul n'etait pas refuse | `sans_identite` retire adresse et nom de la boite avant de chercher le contrat ; un titre avec « stage » ou « stagiaire » et sans « alternance » est ecarte |
| Balises HTML en toutes lettres dans le resume du mail | description publiee avec son HTML echappe (`&lt;p&gt;`) | `texte_brut` defait l'echappement, jusqu'a trois fois, avant de retirer les balises |
| Lien de suivi SendGrid publie dans `offres.json` | le lien du mail est une redirection propre a la boite | `resoudre_lien` suit la redirection ; si elle echoue, offre ecartee (« lien de suivi non resolu ») ; `nettoyer_params` retire utm_*, email, token et autres parametres de suivi |
| Nom de la boite d'alertes lisible dans le journal public | le sujet des mails, trace dans le journal, le contenait | le sujet est nettoye avant d'etre garde |
| « Responsable Automatisation » Idex (un CDI) retenu via La bonne alternance | l'API ne connait que deux types de contrat, Apprentissage et Professionnalisation, et les donne aussi aux offres importees de partenaires ; le script ajoutait en plus « apprentissage » d'office | le type n'est cru que pour les offres deposees sur La bonne alternance (`LBA_PARTENAIRES_FIABLES`) ; sinon le texte doit parler d'alternance. Le partenaire est note dans le journal (« via ... ») |
| Aucun passage les 1er et 2 decembre 2026 | les deux declenchements GitHub sont partis le lendemain a 3h et 5h de Paris, avant 8h | le passage est lance par la tache Claude ; un cron de nuit ne rattrape qu'apres deux jours entiers manques, pour ne pas prendre la place du recap de 8h |
| Recap recu l'apres-midi ou le soir au lieu de 8h | GitHub execute ses crons avec des heures de retard (premier depart a 15h48 en mediane fin 2026) | lancement a la demande a 7h37, et attente de 8h dans le script |
| Un passage reste en file pouvait envoyer un second mail | il travaillait sur la version du depot au moment du declenchement, donc sans l'etat ecrit par le passage precedent | `ref` dans l'etape checkout de `veille.yml` |
| La bonne alternance « en panne » quatre fois fin decembre 2026 | reponse illisible avec un code 200 | `lire_lba` reessaie, et le mail dit « site en maintenance » quand la page recue l'annonce |
| Adresse mail en clair dans le journal public | `envoyer` l'ecrivait a chaque envoi | « Mail envoye. », et seulement le type des erreurs SMTP |
| Alertes Suez toutes ecartees, sous le titre « Afficher le poste » | le lien est un bouton, l'intitule est ecrit au-dessus | `intitule_avant` prend la ligne la plus proche qui parle d'alternance ou d'ingenieur |
| Alertes « electricite » et « management » perdues sans trace | « ici » et « manage », cherches n'importe ou dans l'intitule, ecartaient ces mots | `contient_mot` dans `_lien_offre` |
| « dans le but de » pris pour un BUT, « Bac +5 » non reconnu | mots compares sans tenir compte de la tournure ni des espaces | `texte_de_niveau` |
| Alternances d'ingenieur ecartees pour leur seul employeur (methanisation a Bouguenais, charge d'affaires energie a Nantes) | les dix-huit groupes etaient le seul perimetre | section « A regarder » |
| Impossible de savoir d'ou venait une offre ecartee | le journal ne nommait pas la source | `[SOURCE]` sur chaque ligne, et pour une alerte l'expediteur, le sujet et le lien sans parametres |
| Commune jugee nantaise a cause de « parties prenantes » | « nantes » etait cherche n'importe ou dans la description | `commune_citee`, qui lit aussi « ST HERBLAIN » |
| Un site carrieres qui renomme un contrat ou une region aurait affiche zero offre sans alerte | ces sites repondent « 0 » a un filtre inconnu | zero offre sur toute la France ou toute la region leve `Panne` |

---

## 7. Modifier les criteres

Tout est en clair en haut de `veille.py`. Depuis un navigateur : ouvrir le
fichier dans le depot, icone crayon, modifier, **Commit changes**.

| Objectif | Ou toucher |
|---|---|
| Elargir a Bac+3 | retirer `bac+3`, `licence pro`, `bachelor` de `NIVEAU_KO` |
| Accepter Saint-Nazaire | deplacer les communes de `COMMUNES_KO` vers `COMMUNES_OK` |
| Ajouter un employeur | une entree dans `EMPLOYEURS` (noms acceptes) et une dans `SLUGS` (pages a lire) |
| Ajouter une filiale | son nom dans la liste du groupe, dans `EMPLOYEURS` et dans `SLUGS` |
| Ajouter une page HelloWork | une ligne dans `HELLOWORK`, avec le chemin tel qu'il apparait apres `/fr-fr/` dans l'adresse de la page ; une page entreprise a la forme `entreprises/<nom>-<numero>/ville_nantes-44000.html` |
| Accepter les stages | ajouter `stage` dans `MOTS_ALTERNANCE` et vider `CONTRAT_KO` |
| Rouvrir les fonctions support | vider `DOMAINE_KO` |
| Remonter des annonces plus anciennes | augmenter `AGE_MAX_JOURS` |
| Accepter les offres sans date | dans `verifier`, retirer le rejet `date introuvable` |
| Changer l'heure du mail | `HEURE_ENVOI` et `DEBUT_COLLECTE` dans `veille.py`, en heure de Paris, l'heure de la tache Claude, et les deux lignes `cron` de secours de `veille.yml`, en UTC |
| Supprimer la section « A regarder » | dans `verifier`, rejeter l'offre quand `groupe` est vide |
| Changer l'adresse du mail | les secrets du depot, pas le code |

**Apres toute modification des filtres, lancer `python test_filtres.py`.** Les
cas de test rejouent les faux positifs du tableau precedent. Ajouter un cas quand
un nouveau probleme apparait : c'est ce qui evite les regressions.

---

## 8. Reglages GitHub

**Secrets** (Settings, Secrets and variables, Actions) :

| Nom | Contenu |
|---|---|
| `MAIL_EXPEDITEUR` | l'adresse Gmail d'envoi |
| `MAIL_DESTINATAIRE` | l'adresse qui recoit |
| `MAIL_MOT_DE_PASSE` | les 16 lettres d'un mot de passe d'application Google, pas le mot de passe du compte |
| `URL_SUIVI` | l'adresse de la page Pages, ajoutee en bas des mails |
| `LBA_CLE` | facultatif : la cle API de production La bonne alternance |
| `FT_CLIENT_ID` | facultatif : l'identifiant de l'application France Travail |
| `FT_CLIENT_SECRET` | facultatif : la cle secrete de cette application |
| `ALERTES_ADRESSE` | facultatif : l'adresse Gmail qui recoit les alertes des sites carrieres |
| `ALERTES_MOT_DE_PASSE` | facultatif : le mot de passe d'application de cette adresse (validation en deux etapes requise) |

**Permissions** : Settings, Actions, General, Workflow permissions doit etre
sur **Read and write**, sans quoi le commit de fin de passage echoue.

**Pages** : Settings, Pages, Deploy from a branch, `main`, dossier `/ (root)`.
Le depot doit etre public, Pages n'etant gratuit que dans ce cas. Les secrets
restent chiffres, et les statuts de candidature ne quittent jamais le
navigateur.

**Depot endormi** : GitHub desactive les taches planifiees des depots sans
activite depuis soixante jours. Le commit automatique de fin de passage suffit
a l'eviter.

---

## 9. Diagnostic

Le journal est la premiere chose a lire : onglet **Actions**, dernier passage,
etape **Lancer la veille**. Il donne, ligne par ligne, chaque page interrogee,
chaque annonce retenue, et chaque annonce ecartee avec son motif en clair.

| Symptome | Piste |
|---|---|
| Coche rouge | l'erreur est en rouge dans l'etape qui a echoue |
| Echec au commit final | permissions du workflow en lecture seule |
| `Configuration mail incomplete` | un secret manque ou est mal nomme |
| `Envoi impossible (SMTPAuthenticationError)` et coche rouge | le secret contient le mot de passe Gmail au lieu du mot de passe d'application ; rien n'est enregistre, le passage suivant reprend les memes offres |
| Mail « sources injoignables » | aucune page n'a repondu, souvent passager ; si cela dure, les URLs du site ont change |
| Un groupe remonte toujours zero | sa page de liste a change de nom, corriger son slug dans `SLUGS` |
| « page inconnue de Jobijoba, ignoree » dans le journal | normal pour les filiales que Jobijoba ne repertorie pas ; si c'est la page principale d'un groupe, son slug est faux |
| Trop de faux positifs | le journal donne le motif de chaque rejet, c'est la que se regle le filtre en cause |
| La page de suivi reste vide | verifier qu'elle est ouverte en `https`, pas depuis un fichier local |

---

## 10. Limites assumees

- **Peu de sources.** Sans les API, si Jobijoba et HelloWork tombent ou
  changent leurs adresses, la veille s'arrete. Le mail « sources
  injoignables » sert d'alarme.
- **API ecrites d'apres leur documentation, pas encore essayees en vrai.**
  Elles ont ete branchees avant l'obtention des cles. Au premier passage avec
  les secrets, lire les lignes `API` du journal : un code d'erreur ou
  « 0 annonces » signale un parametre a corriger.
- **API France Travail indisponible.** En octobre 2026, l'API Offres d'emploi
  v2 a quitte le catalogue francetravail.io, le temps d'une analyse de ses
  conditions de diffusion ; l'acces se demande par le formulaire de contact.
  Le code reste en place mais ne tourne pas sans secrets. La bonne alternance
  reprend de toute facon les offres d'alternance diffusees par France Travail.
- **HelloWork, premiere page seulement.** Le `robots.txt` interdit la
  pagination. Un jour ou plus de vingt offres sortent sur une meme liste, les
  plus anciennes de la journee peuvent echapper au passage.
- **Cinq employeurs sans site lisible.** Airbus, Naval Group, GE Vernova et le
  site propre d'Equans refusent les lectures automatiques, et le site d'EDF
  oublie les alternances d'EDF SA. Ils restent suivis par Jobijoba, La bonne
  alternance et leurs alertes mail ; les offres d'Equans sont aussi sur le site
  de Bouygues. Eiffage, Idex, Suez et ArcelorMittal n'ont pas de lecteur.
- **Un jour de decalage possible** avec les sites employeurs.
- **Les offres sans date sont perdues.** Choix delibere apres l'incident de
  l'annonce de 2024.
- **Les statuts ne sont pas sauvegardes ailleurs que dans le navigateur.**
  C'est le prix d'un suivi sans compte ni serveur. D'ou l'export.
- **Pas de detection des offres retirees.** Une annonce fermee reste dans le
  suivi jusqu'a ce qu'elle soit archivee a la main.
