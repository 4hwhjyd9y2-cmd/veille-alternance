# CLAUDE.md

## Le projet

Veille d'offres d'alternance ingenieur a Nantes pour Marin, eleve ingenieur au
Cnam. Trois pieces, sans serveur ni IA a l'execution :

- `veille.py` : execute chaque jour par GitHub Actions
  (`.github/workflows/veille.yml`). Une tache planifiee Claude lance le workflow
  a la demande a 7h37, heure de Paris, et le script attend 8h pour envoyer le
  recap, meme sans nouveaute ; les crons GitHub, tres en retard, ne sont que des
  secours (`heure_de_passer()`, `secondes_avant_envoi()`). Il lit les pages de liste Jobijoba et HelloWork des dix-huit
  employeurs suivis et de leurs filiales, ouvre chaque fiche jamais vue, lit son bloc
  JSON-LD `JobPosting`, filtre (employeur, contrat, lieu, date, metier, niveau,
  domaine), envoie un mail via SMTP Gmail, puis ecrit `etat.json` et `offres.json`.
  Les offres d'autres employeurs, filtrees plus severement, vont dans la section
  « A regarder ».
- `carrieres.py` : un lecteur par site carrieres d'employeur, appele par
  `offres_carrieres`. Un lecteur compare le nombre d'offres lues au compteur du
  site et leve `Panne` si la page a change, jamais une liste vide par defaut.
- `index.html` : page de suivi des candidatures servie par GitHub Pages. Elle lit
  `offres.json` et garde statuts et notes dans le `localStorage` du navigateur.

Deux API facultatives completent les sites : La bonne alternance (secret
`LBA_CLE`) et France Travail (`FT_CLIENT_ID`, `FT_CLIENT_SECRET`). Sans
secret, elles sont sautees ; leurs offres passent par `fiche_api` puis les
memes filtres. Ne jamais journaliser ni committer ces identifiants.

La boite des alertes des sites carrieres (`ALERTES_ADRESSE`,
`ALERTES_MOT_DE_PASSE`) est lue en IMAP en lecture seule par
`offres_alertes` ; ne jamais y ajouter d'ecriture (marquer lu, supprimer).
Les sources muettes sont signalees en fin de mail (`pannes`).

Marin veut un outil sans gestion manuelle : il lit le mail et postule, rien
d'autre. Ne jamais proposer de modifier le code sans son feu vert explicite :
expliquer d'abord le fonctionnement prevu, puis attendre un oui.

Une seule dependance : `requests`. `README.md` est la description complete et
fait reference ; sa section 6 liste les faux positifs deja corriges, a ne pas
reintroduire.

## Commandes

```
python test_filtres.py          rejoue les cas de test des filtres
python veille.py --test         passage complet sans mail ni ecriture de fichier
```

Sous Windows, installer aussi `tzdata` (`pip install tzdata`) : sans lui,
`ZoneInfo("Europe/Paris")` echoue, le script retombe sur l'UTC et les tests
d'horaire echouent. Sur GitHub Actions (Ubuntu), rien a faire.

`test_filtres.py` affiche `RATE` pour un cas en echec mais sort toujours avec
le code 0 : lire la sortie, pas seulement le code de retour.

## Regles de travail

- Apres toute modification des filtres, lancer `python test_filtres.py`, et
  ajouter un cas de test pour chaque nouveau faux positif.
- Ne jamais committer de `config.ini` ni de mot de passe : le depot est public,
  les identifiants vivent dans les secrets GitHub.
- `etat.json`, `offres.json` et `veille.log` sont reecrits par le commit
  automatique de fin de passage : eviter de les modifier a la main.

## Preferences de Marin

- Repondre en francais.
- Ne jamais utiliser de tiret long (cadratin), ni dans les reponses, ni dans le
  code, les mails ou la documentation. Utiliser virgules, deux-points ou
  parentheses.
- Un seul mail propre par passage : jamais de second mail correctif ou de
  doublon. Le mail doit etre juste du premier coup (texte via `set_content`,
  HTML via `add_alternative`).
