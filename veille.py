#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Veille d'offres d'alternance niveau ingenieur, Nantes et proche peripherie.

Fonctionnement
  1. telecharge les pages de liste "alternance <employeur> en Loire-Atlantique"
  2. en extrait les references d'annonces, par la forme des URLs
  3. ouvre chaque annonce jamais vue et lit son bloc de donnees structurees
     JobPosting (le meme que celui lu par Google), ce qui rend le script
     insensible aux changements de mise en page
  4. applique les filtres : employeur, contrat, commune, niveau, domaine
  5. envoie le recap du jour a 8h, meme sans nouveaute, et met a jour
     etat.json et offres.json

Usage
  python veille.py            passage normal
  python veille.py --test     aucun mail envoye, le mail est affiche
  python veille.py --reset    oublie toutes les annonces deja vues
"""

import configparser
import email
import hashlib
import html as _html
import imaplib
import json
import math
import os
import re
import smtplib
import sys
import time
import unicodedata
import urllib.robotparser
from datetime import datetime, timedelta, timezone
try:
    from zoneinfo import ZoneInfo
    PARIS = ZoneInfo("Europe/Paris")
except Exception:          # Python trop ancien : on retombe sur l'UTC
    PARIS = timezone.utc
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import requests

import carrieres

# --------------------------------------------------------------------------
# Reglages
# --------------------------------------------------------------------------

DELAI_ENTRE_REQUETES = 1.0        # secondes, par politesse pour les sites
TIMEOUT = 30
MAX_FICHES_PAR_PASSAGE = 200      # plafond de securite
BUDGET_SECONDES = 20 * 60         # le vrai garde-fou : on s'arrete au temps
AGE_MAX_JOURS = 30                # une annonce plus vieille est ignoree
HEURE_ENVOI = 8                   # heure de Paris du recap quotidien
DEBUT_COLLECTE = (7, 30)          # un lancement planifie plus tot attend le suivant
RAPPEL_JOURS = 30                 # duree de rappel d'une offre deja signalee
MAIL_ESSAIS = 3
MAIL_PAUSE = 60                   # secondes entre deux essais d'envoi
AUTRES_MAX_MAIL = 10              # offres « A regarder » detaillees dans le mail

DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER_ETAT = os.path.join(DOSSIER, "etat.json")
FICHIER_OFFRES = os.path.join(DOSSIER, "offres.json")
FICHIER_LOG = os.path.join(DOSSIER, "veille.log")
FICHIER_CONFIG = os.path.join(DOSSIER, "config.ini")

ENTETES = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "fr-FR,fr;q=0.9",
}

# --------------------------------------------------------------------------
# Employeurs suivis. Cle = nom du groupe, valeurs = noms acceptes dans la
# fiche. Les noms de moins de six caracteres sont compares mot a mot, pour
# eviter que "rte" attrape "porte".
# --------------------------------------------------------------------------

EMPLOYEURS = {
    "SPIE":        ["spie", "spie industrie", "spie tertiaire", "spie thepault",
                    "spie facilities", "spie building solutions", "spie citynetworks",
                    "spie nucleaire", "spie ouest centre"],
    "VINCI":       ["vinci", "vinci energies", "vinci construction", "omexom",
                    "citeos", "sogea", "sdel", "cegelec", "eurovia", "axians",
                    "actemium", "botte fondations", "gtie", "gtm ouest",
                    "europeenne de travaux ferroviaires"],
    # les raisons sociales comptent aussi : La bonne alternance donne
    # « ELECTRICITE DE FRANCE », jamais « EDF »
    "EDF":         ["edf", "electricite de france", "enedis", "dalkia", "edf renouvelables", "framatome",
                    "jeumont electric", "citelum"],
    # GRDF et NaTran avant Engie : leurs alertes arrivent de jobs.engie@...
    # et trouver_groupe prend le premier groupe dont un nom apparait
    "GRDF":        ["grdf", "gaz reseau distribution france"],
    "NaTran":      ["natran", "grtgaz", "grt gaz"],
    "Engie":       ["engie", "engie solutions", "engie green", "endel", "storengy",
                    "cofely"],
    "Eiffage":     ["eiffage", "clemessy", "eiffage energie systemes", "eiffage route"],
    "Bouygues":    ["bouygues", "equans", "colas", "aximum", "bouygues construction",
                    "bouygues batiment", "axima", "ineo"],
    "Airbus":      ["airbus", "airbus atlantic", "testia", "stelia"],
    "SNCF":        ["sncf", "keolis", "geodis", "sncf reseau", "sncf voyageurs"],
    "RTE":         ["rte", "reseau de transport d'electricite",
                    "reseau de transport d electricite"],
    "Naval Group": ["naval group", "dcns"],
    "Veolia":      ["veolia"],
    "Suez":        ["suez"],
    # ajoutes en novembre 2026 : grands employeurs installes a Nantes ou en
    # proche peripherie, avec des postes d'ingenieur dans les memes domaines
    "ArcelorMittal": ["arcelormittal", "arcelor mittal", "arcelor"],
    "Saunier Duval": ["saunier duval", "vaillant"],
    # « ge » seul attraperait n'importe quoi : seulement les noms complets
    "GE Vernova":  ["ge vernova", "ge renewable energy", "ge renewable", "general electric",
                    "ge grid solutions", "ge energy"],
    "Idex":        ["idex", "idex energies", "idex services"],
}

# Ceux-la portent un nom proche mais ne font pas partie des groupes suivis.
EMPLOYEURS_KO = [
    "spie batignolles", "sup de vinci", "ecofac", "ihecf", "formaposte", "afpa",
    "adecco", "manpower", "randstad", "proman", "synergie", "daher", "temporis",
    "portzamparc", "bnp paribas", "actual", "start people", "supplay", "crit",
    "iscod", "studi", "walt", "openclassrooms", "cesi", "cci formation",
]

# Les autres employeurs de Nantes : leurs offres passent les memes filtres, en
# plus severe (voir verifier), et vont dans la section « A regarder » du mail.
AUTRE_EMPLOYEUR = "Autre employeur"
# dans EMPLOYEURS_KO pour leur nom proche d'un groupe suivi, mais ce sont de
# vrais employeurs : acceptes dans « A regarder »
HOMONYMES = ["spie batignolles", "daher"]
# agences et ecoles a ecarter de cette section, en plus d'EMPLOYEURS_KO
EMPLOYEURS_KO_AUTRES = ["experis", "expectra", "page personnel", "michael page", "igefi"]
# mots d'un nom d'employeur qui trahissent une ecole ou une agence
MOTS_EMPLOYEUR_KO = {"cfa", "ecole", "ecoles", "formation", "formations", "campus", "school",
                     "academy", "institut", "greta", "interim", "recrutement", "recruitment"}

# Noms d'employeur qui n'en sont pas : Jobijoba declare parfois « Stage »
# comme employeur d'une offre Veolia. Le nom est alors oublie, et l'employeur
# cherche dans la description, comme pour une fiche sans employeur declare.
EMPLOYEURS_GENERIQUES = ["stage", "alternance", "apprentissage", "alternant", "emploi",
                         "confidentiel", "entreprise confidentielle", "non communique",
                         "non precise", "recrutement", "entreprise", "meteojob"]

# --------------------------------------------------------------------------
# Lieu : Nantes et sa proche peripherie uniquement
# --------------------------------------------------------------------------

COMMUNES_OK = [
    "nantes", "saint-herblain", "saint herblain", "reze", "orvault", "carquefou",
    "bouguenais", "vertou", "coueron", "saint-sebastien-sur-loire",
    "saint sebastien sur loire", "la chapelle-sur-erdre", "la chapelle sur erdre",
    "sainte-luce-sur-loire", "sainte luce sur loire", "basse-goulaine",
    "basse goulaine", "thouare-sur-loire", "thouare sur loire", "sautron",
    "treillieres", "bouaye", "saint-aignan-grandlieu", "saint aignan de grand lieu",
    "le pellerin", "indre", "indret", "saint-etienne-de-montluc",
    "saint etienne de montluc", "heric", "la montagne", "saint-jean-de-boiseau",
    "les sorinieres", "sainte-luce", "carquefou cedex", "nantes cedex",
]

# Ecartees meme si elles sont en Loire-Atlantique : trop loin.
COMMUNES_KO = [
    "saint-nazaire", "saint nazaire", "montoir", "donges", "la baule", "pornic",
    "ancenis", "chateaubriant", "guerande", "savenay", "pontchateau", "clisson",
    "blain", "nort-sur-erdre", "machecoul", "saint-brevin", "paimboeuf",
    "saint-philbert-de-grand-lieu", "saint philbert de grand lieu", "st philbert",
]

# --------------------------------------------------------------------------
# Contrat, niveau, domaines
# --------------------------------------------------------------------------

MOTS_ALTERNANCE = ["alternance", "alternant", "apprentissage", "apprenti",
                   "contrat pro", "professionnalisation"]

CONTRAT_KO = ["stage de fin d'etudes", "stage conventionne", "convention de stage",
              "pfe", "projet de fin d'etudes", "vie ", "volontariat international",
              "interim", "mission interimaire"]

NIVEAU_OK = ["bac+4", "bac + 4", "bac+5", "bac + 5", "master 1", "master 2",
             "master ii", "master i ", "mastere", "ingenieur", "ecole d'ingenieur",
             "cycle ingenieur", "niveau 7", "m1 ", "m2 ", "diplome d'ingenieur"]

NIVEAU_KO = ["cap ", "bep ", "bac pro", "baccalaureat professionnel", "cqp",
             "cqpm", "bts", "but ", "b.u.t", "dut", "licence pro",
             "licence professionnelle", "bac+2", "bac + 2", "bac+3", "bac + 3",
             "bachelor", "niveau 5", "niveau 6", "titre professionnel", "mention complementaire"]

# pour un autre employeur, ce qui prouve le niveau dans la description :
# « vous assistez l'ingenieur » n'est pas un niveau demande
NIVEAU_PROUVE = ["bac+4", "bac+5", "master", "mastere", "ecole d'ingenieur", "ecoles d'ingenieur",
                 "ecole ingenieur", "diplome d'ingenieur", "formation d'ingenieur",
                 "formation ingenieur", "cycle ingenieur", "eleve ingenieur", "niveau 7", "m1", "m2"]

DOMAINES = {
    "technique": [
        "energie", "electrotechnique", "electricite", "electrique", "reseaux",
        "thermique", "cvc", "genie climatique", "automatisme", "automaticien",
        "instrumentation", "bureau d'etudes", "methodes", "methode", "essais", "embarque",
        "maintenance", "fiabilite",
        "maintenance industrielle", "industrialisation", "mecanique", "hydraulique",
        "courant faible", "courants forts", "htb", "hta", "poste source",
        "controle commande", "supervision", "robotique", "conception",
    ],
    "energie": [
        "efficacite energetique", "performance energetique", "audit energetique",
        "renovation energetique", "gtb", "gtc", "pilotage energetique",
        "reseau de chaleur", "reseaux de chaleur", "photovoltaique", "solaire",
        "eolien", "hydrogene", "stockage d'energie", "raccordement", "decarbonation",
        "bilan carbone", "cee", "transition energetique", "energies renouvelables",
        "enr", "biomasse", "geothermie", "methanisation", "sobriete energetique",
    ],
    "projet": [
        "charge d'affaires", "chargee d'affaires", "ingenieur d'affaires",
        "chef de projet", "conducteur de travaux", "conductrice de travaux",
        "contract manager", "etudes de prix", "chiffrage", "planification",
        "planificateur", "gestion de projet", "maitrise d'oeuvre", "pilotage de projet",
        "responsable d'affaires", "developpement de projets",
    ],
    "qse": [
        "qse", "hse", "qhse", "sse", "hsse", "qualite securite environnement",
        "sante securite", "prevention des risques", "amelioration continue",
        "performance industrielle", "lean", "excellence operationnelle",
        "environnement", "surete", "qualite",
    ],
}

ORDRE_FAMILLES = ("projet", "energie", "qse", "technique")

NOMS_DOMAINES = {
    "technique": "Technique",
    "energie": "Performance énergétique et EnR",
    "projet": "Conduite de projet et d'affaires",
    "qse": "QSE et amélioration continue",
}

DOMAINE_KO = [
    "ressources humaines", "rh ", "paie", "recrutement", "achats", "acheteur",
    "logistique", "supply chain", "communication", "marketing", "juridique",
    "comptabilite", "comptable", "controle de gestion", "controleur de gestion",
    "commercial", "vente", "sirh", "administrateur systeme", "developpeur",
    "data analyst", "gestionnaire de donnees", "assistant de gestion",
    "secretaire", "assistanat", "finance", "audit interne", "formation",
    "assistant", "assistante", "gestionnaire d'actifs", "gestion d'actifs",
    "chargee de clientele", "charge de clientele", "relation client", "back office",
    "gestion des contrats", "appui a la gestion", "gestion administrative",
    "administration du personnel",
]

# en plus de DOMAINE_KO, pour les seuls autres employeurs : « chef de projet »
# y designe le plus souvent un poste d'informatique ou de communication
DOMAINE_KO_AUTRES = [
    "it", "si", "crm", "erp", "web", "data", "ux", "ui", "digital", "informatique", "logiciel",
    "software", "cybersecurite", "devops", "cloud", "evenementiel", "bancaire", "banque",
    "immobilier", "e-commerce", "tourisme", "pedagogique", "editorial", "social", "seo",
    "moa", "amoa", "salesforce", "systemes et reseaux", "reseaux et securite",
]

METIERS_KO = [
    "coffreur", "macon", "menuisier", "soudeur", "tuyauteur", "chaudronnier",
    "monteur", "cableur", "terrassier", "poseur", "ouvrier", "operateur",
    "agent d'exploitation", "aide chef d'equipe", "conducteur d'engins",
    "peintre", "ajusteur", "outilleur", "bobinier", "mecanicien",
    "electricien", "electromecanicien", "technicien de maintenance",
    "negociateur", "conducteur de train", "conducteur de tram", "agent de maintenance",
    "plombier", "serrurier", "canalisateur", "manoeuvre", "magasinier",
    "technicien", "technicienne", "installateur", "installatrice", "frigoriste",
    "agent technique", "agent de proprete", "preparateur", "monteuse",
    "ambulancier", "ambulanciere", "chauffeur", "conducteur de bus",
    "conducteur de car",
]

# --------------------------------------------------------------------------
# Sources. Pages de liste par employeur, deja filtrees sur l'alternance et le
# departement. La reference capturee par le motif sert d'identifiant.
# --------------------------------------------------------------------------

# Pages Jobijoba a interroger, groupe par groupe. La page d'un groupe ne
# remonte PAS toujours les annonces de ses filiales : en octobre 2026, la page
# EDF ne montrait aucune des cinq annonces Enedis. Chaque filiale qui publie
# sous son propre nom a donc sa propre page. Le slug est le nom tel que
# Jobijoba l'attend dans l'URL, espaces remplaces par des +.
# Ajouter une filiale ici est sans risque : si Jobijoba ne connait pas le nom,
# la page est detectee comme generique et ignoree (voir page_generique).
SLUGS = {
    "SPIE":        ["SPIE", "SPIE+Thepault", "SPIE+Industrie", "SPIE+Facilities",
                    "SPIE+Citynetworks", "SPIE+Building+Solutions"],
    "VINCI":       ["VINCI", "VINCI+Energies", "VINCI+Construction", "Omexom", "Citeos",
                    "Cegelec", "Actemium", "Axians", "Sogea", "SDEL", "Eurovia",
                    "Botte+Fondations", "GTM+Ouest"],
    "EDF":         ["EDF", "Enedis", "Dalkia", "EDF+Renouvelables", "Framatome"],
    "Engie":       ["ENGIE", "Engie+Solutions", "Engie+Green", "Endel", "Storengy"],
    "Eiffage":     ["Eiffage", "Eiffage+Energie+Systemes", "Clemessy"],
    # Equans n'a pas de page propre sur Jobijoba (nom inconnu), mais la page
    # Axima remonte toutes ses annonces : 15 en octobre 2026, contre 4 sur la
    # page Bouygues. C'est de loin la page filiale la plus utile.
    "Bouygues":    ["Bouygues", "Bouygues+Construction", "Axima", "Equans", "Ineo",
                    "Colas", "Aximum"],
    "Airbus":      ["Airbus+Group", "Airbus", "Airbus+Atlantic"],
    "SNCF":        ["SNCF", "SNCF+Reseau", "SNCF+Voyageurs", "Keolis"],
    "GRDF":        ["GRDF"],
    "NaTran":      ["Grtgaz", "NaTran"],
    "RTE":         ["RTE"],
    "Naval Group": ["Naval+Group"],
    "Veolia":      ["Veolia"],
    "Suez":        ["Suez"],
    "ArcelorMittal": ["ArcelorMittal", "ArcelorMittal+France"],
    "Saunier Duval": ["Saunier+Duval"],
    "GE Vernova":  ["GE+Vernova", "General+Electric"],
    # Idex et Vaillant Group sont inconnus de Jobijoba (novembre 2026) :
    # Idex passe par HelloWork et La bonne alternance
}

def sources_jobijoba():
    sources = []
    for groupe, slugs in SLUGS.items():
        for n, slug in enumerate(slugs):
            # le departement pour tout le monde, la ville en plus pour la page
            # principale du groupe, qui ne renvoie pas exactement le meme lot
            zones = ("Loire-atlantique", "Nantes") if n == 0 else ("Loire-atlantique",)
            for zone in zones:
                sources.append({
                    "nom": "JOBIJOBA_" + groupe.upper().replace(" ", ""),
                    "site": "jobijoba",
                    "groupe": groupe,
                    "slug": slug,
                    "url": "https://www.jobijoba.com/fr/alternance/%s/%s" % (slug, zone),
                    "motif": r'/fr/annonce/(\d+/[0-9a-f]{32})',
                    "fiche": "https://www.jobijoba.com/fr/annonce/%s",
                })
    return sources


def page_generique(html, slug):
    """Quand Jobijoba ne connait pas un nom d'entreprise, il ne renvoie pas une
    page vide : il renvoie TOUTES les alternances du departement (1376 en
    octobre 2026), sous le titre 'Alternance en Loire-Atlantique'. Les lire
    viderait le budget de temps sur des offres de vendeur et de commercial.
    On reconnait le cas au titre H1, qui ne contient alors pas le nom cherche."""
    m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S | re.I)
    if not m:
        return False
    titre = sans_accents(re.sub(r"<[^>]+>", " ", m.group(1)))
    nom = sans_accents(slug.replace("+", " "))
    mots = [w for w in re.split(r"[^a-z0-9]+", nom) if len(w) >= 3]
    return bool(mots) and not any(w in titre for w in mots)

# Second site : HelloWork. Il couvre des employeurs que Jobijoba ne connait pas
# ou relaie mal. En octobre 2026, sa page Equans a Nantes comptait 47 offres
# contre 15 sur Jobijoba, et sa page « alternance master Nantes » remontait une
# offre Veolia d'ingenieur methodes absente de Jobijoba.
# Son robots.txt interdit toute URL avec un « ? », donc pas de pagination :
# on ne lit que la premiere page de chaque liste, triee de la plus recente a
# la plus ancienne. Avec un passage par jour, c'est ce qu'il faut.
# Une adresse qui n'existe pas renvoie une erreur 404, simplement journalisee.
HELLOWORK = [
    # (groupe pour le bilan, chemin apres /fr-fr/)
    # listes thematiques, tous employeurs : le filtre employeur trie ensuite
    ("HelloWork", "alternance/mot-cle_master-ville_nantes-44000.html"),
    ("HelloWork", "alternance/ville_nantes-44000.html"),
    ("HelloWork", "alternance/ville_saint-herblain-44800.html"),
    ("HelloWork", "alternance/ville_carquefou-44470.html"),
    ("HelloWork", "alternance/ville_reze-44400.html"),
    ("HelloWork", "alternance/ville_bouguenais-44340.html"),
    ("HelloWork", "alternance/ville_orvault-44700.html"),
    # pages entreprise a Nantes, tous contrats confondus : le filtre contrat trie
    ("Bouygues", "entreprises/equans-1338/ville_nantes-44000.html"),
    ("VINCI",    "entreprises/actemium-loire-ocean-117258.html"),
    ("SPIE",     "entreprises/spie-industrie-et-tertiaire-division-industrie-75834/ville_nantes-44000.html"),
    # pages entreprise « alternance », toute la France : la page « ville de
    # Nantes » ignore la peripherie (Saint-Herblain, Carquefou...) et etait vide
    # pour EDF, Veolia, RTE et NaTran en octobre 2026. Ces listes nationales sont
    # courtes (1 a 20 offres), et le filtre commune trie ensuite.
    ("Bouygues", "entreprises/equans-1338/contrat_alternance.html"),
    ("EDF",      "entreprises/edf-5489/contrat_alternance.html"),
    ("EDF",      "entreprises/enedis-219004/contrat_alternance.html"),
    ("EDF",      "entreprises/dalkia-474/contrat_alternance.html"),
    ("Veolia",   "entreprises/veolia-103310/contrat_alternance.html"),
    ("RTE",      "entreprises/rte-7029/contrat_alternance.html"),
    ("NaTran",   "entreprises/natran-33461/contrat_alternance.html"),
    ("Naval Group", "entreprises/naval-group-1209/contrat_alternance.html"),
    ("Idex",     "entreprises/idex-10570/contrat_alternance.html"),
    ("ArcelorMittal", "entreprises/arcelormittal-france-108979/contrat_alternance.html"),
]

def sources_hellowork():
    return [{
        "nom": "HELLOWORK",
        "site": "hellowork",
        "groupe": groupe,
        "slug": None,
        "url": "https://www.hellowork.com/fr-fr/" + chemin,
        "motif": r'/fr-fr/emplois/(\d{6,9})\.html',
        "fiche": "https://www.hellowork.com/fr-fr/emplois/%s.html",
    } for groupe, chemin in HELLOWORK]

# Jobijoba d'abord : ses fiches passent en premier si le temps vient a manquer.
SOURCES = sources_jobijoba() + sources_hellowork()

# --------------------------------------------------------------------------
# Troisieme source : les API publiques de l'alternance. Les offres arrivent
# deja structurees, sans fiche a ouvrir : on construit directement le
# dictionnaire que produirait analyser_fiche, et les memes filtres trient.
# Chaque API ne tourne que si ses identifiants sont dans les secrets du depot.
# --------------------------------------------------------------------------

NANTES_GPS = (47.2184, -1.5536)
RAYON_KM = 25                     # Nantes et sa peripherie ; le filtre commune affine

# La bonne alternance (beta.gouv) : cle gratuite sur api.apprentissage.beta.gouv.fr,
# secret LBA_CLE. Niveau 7 = bac+5 ; l'API y ajoute les offres sans niveau precise.
LBA_URL = "https://api.apprentissage.beta.gouv.fr/api/job/v1/search"
# partenaires dont le type de contrat est fiable (voir offres_lba) : seulement
# les offres deposees sur La bonne alternance. Celles de France Travail, Hellowork,
# RH Alternance, etc. doivent prouver l'alternance par leur texte. Le partenaire
# est note dans le journal (« via ... ») pour verifier ce choix.
LBA_PARTENAIRES_FIABLES = ("bonne alternance",)
LBA_ESSAIS = 3
LBA_PAUSE = 20                    # secondes entre deux essais

# France Travail, API Offres d'emploi v2 : application declaree sur
# francetravail.io, secrets FT_CLIENT_ID et FT_CLIENT_SECRET.
# E2 = contrat d'apprentissage, FS = contrat de professionnalisation.
FT_JETON = ("https://entreprise.francetravail.fr/connexion/oauth2/access_token"
            "?realm=%2Fpartenaire")
FT_RECHERCHE = "https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search"
FT_COMMUNE_NANTES = "44109"       # code INSEE
FT_PAR_PAGE = 150                 # maximum autorise par requete

NOMS_SITES = {"jobijoba": "Jobijoba", "hellowork": "HelloWork"}
REFUS_MAX = 3                     # acces refuses de suite avant d'abandonner un site

def texte_brut(valeur):
    """Texte sans balises, meme quand le HTML arrive echappe (&lt;p&gt;) une ou
    deux fois : certaines fiches d'employeur le publient ainsi, et le resume du
    mail montrait alors les balises en toutes lettres."""
    t = str(valeur or "")
    for _ in range(3):
        suivant = re.sub(r"<[^>]+>", " ", _html.unescape(t))
        if suivant == t:
            break
        t = suivant
    return re.sub(r"\s+", " ", t).strip()

def fiche_api(url, titre, employeurs, commune, date, contrat, description):
    """Meme forme que le resultat d'analyser_fiche, a partir de champs d'API."""
    noms = []
    for n in employeurs:
        n = (n or "").strip()
        if n and n.lower() not in [x.lower() for x in noms]:
            noms.append(n)
    texte = texte_brut(description)
    employeur = " / ".join(noms)
    return {"url": url, "titre": nettoyer_titre(titre or ""), "titre_brut": "",
            "employeur": employeur, "employeur_declare": employeur,
            "commune": commune or "", "date": (date or "")[:10],
            "contrat": contrat or "", "description": texte[:6000], "texte": ""}

ADRESSE_MAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

def ecrivable(texte):
    """Sans demi-emoji : un seul, impossible a ecrire, bloquait tout l'envoi."""
    return str(texte).encode("utf-8", "ignore").decode("utf-8")

def publiable(texte):
    """Sans adresse mail : le journal et offres.json sont publics. A appliquer
    apres verifier(), qui lit l'employeur dans l'adresse de l'expediteur."""
    return ADRESSE_MAIL.sub("(adresse)", ecrivable(texte))

def _ref_api(valeur):
    return re.sub(r"[^A-Za-z0-9_.:-]", "_", str(valeur))

_raisons = {}                     # source -> pourquoi elle n'a rien donne

def lire_lba(cle):
    """La reponse de l'API, ou None. Fin decembre 2026, elle a renvoye quatre
    fois un contenu illisible avec un code 200 : on reessaie, et le journal dit
    ce qui est arrive, sans jamais citer la cle."""
    for essai in range(LBA_ESSAIS):
        if essai:
            time.sleep(LBA_PAUSE)
        try:
            r = requests.get(LBA_URL, timeout=TIMEOUT, headers={
                "Authorization": "Bearer " + cle, "Accept": "application/json"}, params={
                "latitude": NANTES_GPS[0], "longitude": NANTES_GPS[1], "radius": RAYON_KM,
                "target_diploma_level": "7"})
        except requests.RequestException as e:
            log("  La bonne alternance : echec (%s)" % type(e).__name__)
            continue
        time.sleep(DELAI_ENTRE_REQUETES)
        if r.status_code != 200:
            log("  La bonne alternance : code %s" % r.status_code)
            if r.status_code in (401, 403):
                return None
            continue
        try:
            donnees = r.json()
        except ValueError:
            # une page web a la place des offres : son titre dit souvent pourquoi
            titre = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.S | re.I)
            log("  La bonne alternance : reponse illisible (%s, %d octets, titre : %s)"
                % (r.headers.get("Content-Type"), len(r.content),
                   texte_brut(titre.group(1))[:80] if titre else "aucun"))
            if titre and "maintenance" in sans_accents(titre.group(1)):
                _raisons["La bonne alternance"] = "site en maintenance"
                return None          # inutile d'insister
            continue
        if isinstance(donnees, dict) and isinstance(donnees.get("jobs"), list):
            return donnees
        log("  La bonne alternance : reponse sans liste d'offres (%s)" % type(donnees).__name__)
    return None

def offres_lba(cle):
    """Renvoie [(reference, fiche)] depuis La bonne alternance."""
    donnees = lire_lba(cle)
    if donnees is None:
        return None
    offres = []
    for job in donnees["jobs"]:
        if not isinstance(job, dict):
            continue
        ident = job.get("identifier") or {}
        ref = ident.get("id") or "%s:%s" % (ident.get("partner_label", ""),
                                             ident.get("partner_job_id", ""))
        lieu = job.get("workplace") or {}
        offre = job.get("offer") or {}
        contrat = job.get("contract") or {}
        # L'API ne connait que deux types, Apprentissage et Professionnalisation :
        # une offre importee d'un partenaire porte l'un des deux meme quand c'est
        # un CDI (« Responsable Automatisation » Idex, novembre 2026). Le type ne
        # compte que pour les offres deposees sur La bonne alternance ; sinon,
        # l'intitule ou la description doit parler d'alternance, comme pour les
        # autres sources.
        partenaire = ident.get("partner_label") or ""
        texte = (offre.get("title") or "") + " " + texte_brut(offre.get("description"))
        fiable = any(m in sans_accents(partenaire) for m in LBA_PARTENAIRES_FIABLES)
        types = " ".join(contrat.get("type") or [])
        fiche = fiche_api(
            (job.get("apply") or {}).get("url") or "",
            offre.get("title"),
            [lieu.get("brand"), lieu.get("name"), lieu.get("legal_name")],
            (lieu.get("location") or {}).get("address", ""),
            (offre.get("publication") or {}).get("creation"),
            types if (fiable or contient_mot(texte, MOTS_ALTERNANCE)) else "",
            offre.get("description"))
        fiche["origine"] = "via %s" % (partenaire or "partenaire inconnu")
        fiche["contrat_sur"] = fiable
        offres.append((_ref_api(ref), fiche))
    return offres

def offres_france_travail(client_id, secret):
    """Renvoie [(reference, fiche)] depuis l'API Offres d'emploi de France Travail."""
    r = requests.post(FT_JETON, timeout=TIMEOUT, data={
        "grant_type": "client_credentials", "client_id": client_id,
        "client_secret": secret, "scope": "api_offresdemploiv2 o2dsoffre"})
    if r.status_code != 200:
        log("  France Travail : jeton refuse, code %s" % r.status_code)
        return None
    entetes = {"Authorization": "Bearer " + r.json()["access_token"],
               "Accept": "application/json"}
    offres = []
    for nature in ("E2", "FS"):
        debut = 0
        while debut < 1150:           # au-dela, l'API refuse la pagination
            r = requests.get(FT_RECHERCHE, headers=entetes, timeout=TIMEOUT, params={
                "commune": FT_COMMUNE_NANTES, "distance": RAYON_KM,
                "natureContrat": nature, "publieeDepuis": 31,
                "range": "%d-%d" % (debut, debut + FT_PAR_PAGE - 1)})
            time.sleep(DELAI_ENTRE_REQUETES)
            if r.status_code == 204:
                break
            if r.status_code not in (200, 206):
                log("  France Travail %s : code %s" % (nature, r.status_code))
                break
            lot = r.json().get("resultats") or []
            for o in lot:
                lieu = o.get("lieuTravail") or {}
                origine = (o.get("origineOffre") or {}).get("urlOrigine")
                offres.append((_ref_api(o.get("id")), fiche_api(
                    origine or "https://candidat.francetravail.fr/offres/recherche/detail/%s" % o.get("id"),
                    o.get("intitule"),
                    [(o.get("entreprise") or {}).get("nom")],
                    "%s %s" % (lieu.get("libelle", ""), lieu.get("codePostal", "")),
                    o.get("dateCreation"),
                    "%s %s" % (o.get("natureContrat", ""), o.get("typeContratLibelle", "")),
                    o.get("description"))))
            if r.status_code == 200 or len(lot) < FT_PAR_PAGE:
                break
            debut += FT_PAR_PAGE
    return offres

def secret(nom):
    """Un secret colle dans GitHub garde souvent un retour a la ligne final,
    que requests refuse dans un en-tete (InvalidHeader). On le retire, ainsi
    qu'un « Bearer » colle avec la cle."""
    valeur = os.environ.get(nom, "").strip()
    if valeur.lower().startswith("bearer "):
        valeur = valeur[7:].strip()
    return valeur

def distance_km(a, b):
    """Entre deux (latitude, longitude) proches."""
    return math.hypot(a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians(b[0]))) * 111.2

def offres_carrieres(nom, code, employeur, lecteur, reperes, deja):
    """Alternances du site carrieres d'un employeur suivi. La fiche n'est ouverte
    que pour une annonce jamais vue, recente et proche de Nantes : la liste
    suffit pour ecarter les autres. Une fiche illisible n'est pas memorisee : elle
    sera relue au passage suivant, et le mail le dit."""
    try:
        annonces = lecteur(telecharger)
    except carrieres.Panne as e:
        _raisons[nom] = str(e)
        return None
    offres, illisibles = [], 0
    for a in annonces:
        commune, date, description = a.get("commune", ""), a.get("date", ""), ""
        contrat, age = a.get("contrat", ""), _age_jours(date)
        proche = (not commune or commune_citee(commune, COMMUNES_OK)
                  or re.search(r"\b44(?:\d{3})?\b|loire", sans_accents(commune)))
        if code + "|" + a["ref"] not in deja and proche and (age is None or age <= AGE_MAX_JOURS):
            html = telecharger(a["url"])
            if html is None:
                illisibles += 1
                continue
            fiche = analyser_fiche(html, a["url"])
            texte = texte_brut(re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S | re.I))
            utile = carrieres.entre(texte, reperes) if reperes else texte
            description = fiche["description"] or utile
            contrat = contrat or fiche["contrat"]
            if reperes:
                lieu = carrieres.commune_de(texte)
                connue = commune_citee(lieu, COMMUNES_OK)    # sans les mots qui suivent la ville
                commune = connue.title() if connue else lieu or commune
                position = carrieres.position_de(html)
                if not lieu and position and distance_km(position, NANTES_GPS) <= RAYON_KM:
                    commune = "Nantes ou proche, %s" % commune
            elif not commune_citee(commune, COMMUNES_OK):
                commune = fiche["commune"] or commune
            if a.get("sans_date"):
                m = re.search(r"Publiée? le ?:? ?(\d\d/\d\d/\d{4})", texte)
                date = carrieres.date_jma(m.group(1)) if m else datetime.now(PARIS).strftime("%Y-%m-%d")
            m = re.search(r"Date de début de diffusion (\d\d/\d\d/\d{4})", texte)
            if m:                    # la liste d'Enedis donne la derniere modification
                date = carrieres.date_jma(m.group(1))
            date = date or fiche["date"]
        offres.append((a["ref"], fiche_api(a["url"], a["titre"], [employeur, a.get("entite")],
                                           commune, date, contrat, description)))
    if illisibles:
        _raisons[nom] = pluriel(illisibles, "offre") + " près de Nantes impossible%s à ouvrir" % ("s" if illisibles > 1 else "")
    return offres

def sources_api(deja=None):
    """Renvoie [(groupe du bilan, site, offres)] pour chaque API configuree, pour
    la boite des alertes et pour les sites carrieres ; offres vaut None si la
    source n'a pas repondu."""
    deja = deja if deja is not None else {}
    appels = []
    if secret("LBA_CLE"):
        appels.append(("La bonne alternance", "LBA", offres_lba, (secret("LBA_CLE"),)))
    if secret("FT_CLIENT_ID") and secret("FT_CLIENT_SECRET"):
        appels.append(("France Travail", "FT", offres_france_travail,
                       (secret("FT_CLIENT_ID"), secret("FT_CLIENT_SECRET"))))
    if secret("ALERTES_ADRESSE") and secret("ALERTES_MOT_DE_PASSE"):
        appels.append(("Alertes mail", "MAIL", offres_alertes,
                       (secret("ALERTES_ADRESSE"), secret("ALERTES_MOT_DE_PASSE"), deja)))
    for site in carrieres.SITES:
        appels.append((site[0], site[1], offres_carrieres, site + (deja,)))
    sortie = []
    for groupe, site, fonction, args in appels:
        try:
            offres = fonction(*args)
        except Exception as e:
            # le type seulement : le message pourrait contenir un identifiant
            log("  %s : echec (%s)" % (groupe, type(e).__name__))
            offres = None
        sortie.append((groupe, site, offres))
    return sortie

# --------------------------------------------------------------------------
# Quatrieme source : la boite des alertes. Les sites carrieres et LinkedIn
# envoient leurs alertes a une adresse dediee ; on la lit en IMAP, en lecture
# seule : rien n'est marque lu, deplace ni supprime. Secrets ALERTES_ADRESSE
# et ALERTES_MOT_DE_PASSE (mot de passe d'application Gmail). Chaque lien
# d'offre devient une fiche : la page de l'offre si elle publie ses donnees
# structurees et que robots.txt permet de la lire, sinon ce que dit le mail.
# --------------------------------------------------------------------------

IMAP_SERVEUR = "imap.gmail.com"
ALERTES_JOURS = 10                # fenetre relue a chaque passage
ALERTES_MAX_PAGES = 60            # pages d'offres ouvertes au plus par passage
CONTEXTE_LIEN = 400               # caracteres de texte gardes apres chaque lien

# un texte de lien qui n'est pas un intitule d'offre
LIENS_TEXTE_KO = ["desabonn", "unsubscribe", "desinscri", "preference", "parametre",
                  "settings", "gerer", "manage your", "manage my", "manage alert",
                  "manage job", "manage notif", "manage pref", "manage subs", "job alert", "modifier", "confidentialite", "privacy",
                  "politique", "cookie", "mentions legales", "aide", "help", "contact",
                  "voir l'offre", "voir l offre", "voir toutes", "toutes les offres", "voir plus",
                  "see all", "view all", "postuler", "apply", "en savoir plus", "decouvrir",
                  "consulter", "telecharger", "application", "facebook", "twitter",
                  "instagram", "youtube", "linkedin", "se connecter", "connexion", "sign in",
                  "mon compte", "mon espace", "cliquez ici", "click here", "ici",
                  "futur emploi", "espace emploi", "espace carriere", "recrutement externe",
                  "autre site", "site carriere", "nos offres"]
# une adresse de lien qui n'est jamais une offre
LIENS_URL_KO = ["unsubscribe", "desabonn", "desinscri", "mailto:", "/settings",
                "/preferences", "apps.apple.com", "play.google.com", "facebook.com",
                "twitter.com", "instagram.com", "youtube.com", "linkedin.com/company"]
MOIS_IMAP = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
             "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# Parametres qui portent un identifiant propre a la boite ou a la campagne :
# jamais dans offres.json ni dans le journal, qui sont publics.
PARAMS_SUIVI = {"mkt_tok", "trk", "trkid", "trkemail", "fbclid", "gclid", "msclkid",
                "email", "e", "mail", "token", "tok", "uid", "userid", "user", "recipient",
                "candidateid", "subscriberid", "contactid",
                "mid", "cid", "eid", "sid", "upn", "ref_id", "sg_uid", "_hsenc", "_hsmi"}
# lien de suivi : l'adresse de l'offre est cachee derriere une redirection
HOTES_SUIVI = ("click.", "links.", "link.", "trk.", "track.", "tracking.", "url.", "email.",
               "go.", "r.", "ct.", "e.", "t.", "mailer.")

def nettoyer_params(url):
    """L'adresse sans les parametres de suivi (utm_*, identifiants de boite)."""
    try:
        p = urlparse(url)
        garde = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
                 if not k.lower().startswith(("utm_", "sg_", "mc_", "pk_", "trk", "track"))
                 and not k.lower().startswith(("sfmc", "user")) and "mail" not in k.lower()
                 and not k.lower().endswith(("token", "sig")) and k.lower() not in PARAMS_SUIVI
                 and "@" not in v]
        if (p.hostname or "").lower().endswith("linkedin.com"):
            garde = []               # l'offre est dans le chemin, le reste suit le lecteur
        return urlunparse(p._replace(query=urlencode(garde), fragment=""))
    except Exception:
        return url

def est_lien_suivi(url):
    p = urlparse(url)
    hote = (p.hostname or "").lower()
    return (hote.endswith(("sendgrid.net", "list-manage.com", "mailchi.mp"))
            or hote.startswith(HOTES_SUIVI) or "/ls/click" in p.path or p.path.startswith("/click"))

def resoudre_lien(url):
    """Adresse finale d'un lien de suivi, comme si on cliquait dessus (la
    requete enregistre un clic sur la boite des alertes). Renvoie "" si la
    redirection n'aboutit pas : on ne publie jamais un lien de suivi."""
    try:
        r = requests.get(url, headers=ENTETES, timeout=TIMEOUT, allow_redirects=True, stream=True)
        final = r.url
        r.close()
    except Exception:
        return ""
    time.sleep(DELAI_ENTRE_REQUETES)
    if not final or est_lien_suivi(final) or not final.lower().startswith(("http://", "https://")):
        return ""
    return nettoyer_params(final)

def sans_identite(texte, adresse):
    """Le texte sans l'adresse de la boite ni son nom : le sujet des alertes
    Bouygues commence par le nom de la boite (qui contient « alternance »),
    donc ce mot y etait toujours trouve, stage compris."""
    texte = texte or ""
    for morceau in (adresse, adresse.split("@")[0]):
        if morceau:
            texte = re.sub(re.escape(morceau), " ", texte, flags=re.I)
    return texte

def _entete(valeur):
    try:
        return str(make_header(decode_header(valeur or "")))
    except Exception:
        return str(valeur or "")

def _parties(msg):
    """Le HTML et le texte brut d'un mail, decodes."""
    html = texte = ""
    for part in msg.walk():
        if part.get_content_maintype() == "multipart":
            continue
        type_ = part.get_content_type()
        if type_ not in ("text/html", "text/plain"):
            continue
        try:
            contenu = part.get_payload(decode=True).decode(
                part.get_content_charset() or "utf-8", "replace")
        except Exception:
            continue
        if type_ == "text/html" and not html:
            html = contenu
        elif type_ == "text/plain" and not texte:
            texte = contenu
    return html, texte

def _lien_offre(url, titre):
    url_basse = url.lower()
    if not url_basse.startswith(("http://", "https://")):
        return False
    if any(m in url_basse for m in LIENS_URL_KO):
        return False
    t = sans_accents(titre)
    if len(t) < 8 or len(t) > 160 or len(t.split()) < 2:
        return False
    return not contient_mot(t, LIENS_TEXTE_KO)

# un bouton ne dit pas l'intitule : il est ecrit au-dessus (alertes Suez)
BOUTONS = ["afficher le poste", "afficher l'offre", "voir le poste", "voir l'annonce", "view job"]

# une ligne qui s'adresse au lecteur, parfois par son nom, ne doit pas etre publiee
SALUTATIONS = ["bonjour", "salut", "hello", "dear", "cher", "chere", "madame", "monsieur", "vous", "vos",
               "votre", "nos", "notre", "mes", "alerte", "alertes", "alert", "alerts", "offres", "jobs",
               "eleve", "etudiant", "etudiante", "student"]

def intitule_avant(avant):
    """L'intitule d'offre le plus proche au-dessus d'un bouton, ou ""."""
    avant = re.sub(r"^[^<>]*>", " ", re.split(r"</a>", avant, flags=re.I)[-1])
    avant = re.sub(r"<br\b[^>]*>|</(?:p|td|th|tr|div|li|h\d|span|table)>", "\n", avant, flags=re.I)
    lignes = [re.sub(r"\s+", " ", l).strip()
              for l in _html.unescape(re.sub(r"<[^>]*>", " ", avant)).split("\n")]
    for ligne in [l for l in reversed(lignes) if l][:8]:
        if (contient_mot(ligne, MOTS_ALTERNANCE + ["ingenieur", "h/f", "f/h"]) and _lien_offre("https://x", ligne)
                and not any(re.search(r"\b%s\b" % m, sans_accents(ligne)) for m in SALUTATIONS)):
            return ligne
    return ""

def liens_du_mail(msg):
    """[(url, intitule, texte autour du lien)] pour chaque lien d'offre du mail."""
    html, texte = _parties(msg)
    liens, vus = [], set()
    if html:
        corps = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
        for m in re.finditer(r"<a\b[^>]*?href\s*=\s*[\"']([^\"']+)[\"'][^>]*>(.*?)</a>",
                             corps, re.S | re.I):
            url = _html.unescape(m.group(1)).strip()
            titre = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", m.group(2)))).strip()
            titre = re.sub(r"\s*\bjob details\s*$", "", titre, flags=re.I).strip()
            if sans_accents(titre).replace("\u2019", "'") in BOUTONS:
                titre = intitule_avant(corps[max(0, m.start() - 6000):m.start()]) or titre
            if url in vus or not _lien_offre(url, titre):
                continue
            vus.add(url)
            # sans la balise coupee en fin de tranche, dont le lien porte un jeton
            suite = re.sub(r"<[^<>]*$", " ", corps[m.end():m.end() + 6000])
            contexte = re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", suite))).strip()
            liens.append((url, titre, contexte[:CONTEXTE_LIEN]))
    else:
        # texte brut : l'intitule est la ligne non vide qui precede l'adresse
        lignes = [l.strip() for l in texte.splitlines()]
        for i, ligne in enumerate(lignes):
            for url in re.findall(r"https?://\S+", ligne):
                url = url.rstrip(").,>]")
                avant = [l for l in lignes[max(0, i - 3):i] if l and "http" not in l]
                titre = avant[-1] if avant else ""
                if url in vus or not _lien_offre(url, titre):
                    continue
                vus.add(url)
                contexte = " ".join(l for l in lignes[i + 1:i + 6] if l)
                liens.append((url, titre, contexte[:CONTEXTE_LIEN]))
    return liens

def _date_mail(msg):
    try:
        return parsedate_to_datetime(msg.get("Date")).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

def fiche_alerte(url, titre, contexte, expediteur, date, texte_mail, sujet=""):
    """Fiche construite avec ce que dit le mail. L'employeur n'est pas declare :
    trouver_groupe le cherche dans l'expediteur et le texte autour du lien.
    Le contrat est accepte si le mail parle d'alternance (le nom de l'alerte
    suffit), la ville est celle de l'alerte si le mail n'en cite aucune.
    Le sujet du mail compte pour l'employeur (« jobs.engie.com/grdf »), et
    fiche["origine"] garde le domaine de l'expediteur et le debut du sujet
    pour le journal, jamais l'adresse de la boite."""
    contrat = "alternance" if contient_mot(texte_mail + " " + titre, MOTS_ALTERNANCE) else ""
    lieu = contexte if (contient_mot(contexte, COMMUNES_OK) or
                        contient_mot(contexte, COMMUNES_KO)) else "Nantes (zone de l'alerte)"
    fiche = fiche_api(url, titre, [], lieu, date, contrat, expediteur + " " + sujet + " " + contexte)
    domaine = expediteur.rsplit("@", 1)[-1].strip(" <>\"") if "@" in expediteur else "inconnu"
    fiche["origine"] = "de %s, sujet \"%s\"" % (domaine, publiable(sujet)[:40])
    # Le texte autour du lien peut contenir le nom du destinataire (« cet e-mail
    # est destine a ... ») : il sert aux filtres, seule la commune est publiee.
    fiche["missions"] = ""
    fiche["commune_affichee"] = (contient_mot(contexte, COMMUNES_OK) or "Nantes").strip().title()
    return fiche

def offres_alertes(adresse, mot_de_passe, deja):
    """Renvoie [(reference, fiche)] depuis la boite des alertes."""
    boite = imaplib.IMAP4_SSL(IMAP_SERVEUR, timeout=TIMEOUT)
    try:
        # Gmail affiche le mot de passe d'application par groupes de 4 lettres
        boite.login(adresse, mot_de_passe.replace(" ", ""))
        boite.select("INBOX", readonly=True)
        jour = datetime.now(timezone.utc) - timedelta(days=ALERTES_JOURS)
        depuis = "%02d-%s-%d" % (jour.day, MOIS_IMAP[jour.month - 1], jour.year)
        _, donnees = boite.search(None, "SINCE", depuis)
        mails = []
        for num in (donnees[0] or b"").split():
            # BODY.PEEK : lire sans marquer le mail comme lu
            _, contenu = boite.fetch(num, "(BODY.PEEK[])")
            if contenu and isinstance(contenu[0], tuple):
                mails.append(email.message_from_bytes(contenu[0][1]))
    finally:
        try:
            boite.logout()
        except Exception:
            pass
    offres, ouvertes = [], 0
    for msg in mails:
        expediteur = _entete(msg.get("From"))
        sujet = _entete(msg.get("Subject"))
        date = _date_mail(msg)
        html, texte = _parties(msg)
        sujet = sans_identite(sujet, adresse)
        texte_mail = sans_identite(sujet + " " + (_texte_html(html) if html else texte), adresse)
        for url, titre, contexte in liens_du_mail(msg):
            ref = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]
            if "MAIL|" + ref in deja:
                continue
            fiche = fiche_alerte(url, titre, sans_identite(contexte, adresse), expediteur, date,
                                 texte_mail, sujet)
            if est_lien_suivi(url):
                # la redirection compte dans le plafond de requetes ; au dela,
                # le lien est repris au prochain passage
                if ouvertes >= ALERTES_MAX_PAGES:
                    continue
                ouvertes += 1
                url = resoudre_lien(url)
                if not url:
                    fiche["lien_ko"] = True
                    fiche["url"] = ""
                    offres.append((ref, fiche))
                    continue
            else:
                url = nettoyer_params(url)
            fiche["url"] = url
            if ouvertes < ALERTES_MAX_PAGES:
                ouvertes += 1
                page = telecharger(url)
                if page and "JobPosting" in page:
                    complete = analyser_fiche(page, url)
                    # titre_brut : la page n'a pas donne d'intitule d'offre, seulement
                    # le titre de la page (« Afficher le poste » chez Suez) ; le mail dit mieux
                    if complete["titre"] and not complete["titre_brut"]:
                        if not complete["commune"]:
                            complete["commune"] = fiche["commune"]
                            complete["commune_affichee"] = fiche["commune_affichee"]
                        complete["contrat"] = (complete["contrat"] + " " + fiche["contrat"]).strip()
                        complete["date"] = complete["date"] or date
                        complete["origine"] = fiche["origine"]
                        fiche = complete
            offres.append((ref, fiche))
    return offres

# --------------------------------------------------------------------------
# Petits outils
# --------------------------------------------------------------------------

_journal = []

def log(message):
    ligne = "%s  %s" % (datetime.now().strftime("%d/%m %H:%M:%S"), publiable(message))
    print(ligne, flush=True)
    _journal.append(ligne)

def trace_source(source, fiche):
    """Debut de ligne de journal : la source, et pour un mail son origine.
    Le journal est public : le lien perd ses parametres, qui peuvent porter
    un identifiant de suivi propre a la boite des alertes."""
    if not fiche.get("origine"):
        return "[%s]" % source, ""
    return "[%s]" % source, " | %s | %s" % (fiche["origine"], fiche["url"].split("?")[0])

def sans_accents(texte):
    texte = unicodedata.normalize("NFD", texte or "")
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    # l'apostrophe des traitements de texte : « ecole d'ingenieurs » s'ecrit des deux facons
    return texte.lower().replace("\u2019", "'")

def contient_mot(texte, mots):
    """Cherche chaque mot dans le texte. Les mots courts sont compares avec
    des frontieres de mot, pour que 'rte' n'attrape pas 'porte'."""
    t = sans_accents(texte)
    for m in mots:
        m = sans_accents(m)
        if len(m.strip()) <= 5:
            if re.search(r"(?<![a-z0-9])" + re.escape(m.strip()) + r"(?![a-z0-9])", t):
                return m
        elif m in t:
            return m
    return None

def commune_citee(texte, communes):
    """contient_mot pour une commune : « ST HERBLAIN » est Saint-Herblain, et
    « parties prenantes » ne cite pas Nantes."""
    t = re.sub(r"(?<=[a-z])nantes", "", sans_accents(texte))
    return contient_mot(t, communes) or contient_mot(re.sub(r"\bst(e?)\b\.?[ -]+", r"saint\1 ", t), communes)

class Chrono:
    def __init__(self, budget):
        self.debut = time.time()
        self.budget = budget
    def depasse(self):
        return (time.time() - self.debut) > self.budget
    def reste(self):
        return max(0, int(self.budget - (time.time() - self.debut)))

# --------------------------------------------------------------------------
# Reseau, avec respect de robots.txt
# --------------------------------------------------------------------------

_robots = {}

def autorise(url):
    try:
        p = urlparse(url)
        racine = "%s://%s" % (p.scheme, p.netloc)
        if racine not in _robots:
            # robots.txt est lu avec nos propres entetes : rp.read() enverrait
            # l'agent Python-urllib, que HelloWork refuse (403), et robotparser
            # en deduirait que tout est interdit.
            rp = urllib.robotparser.RobotFileParser()
            try:
                r = requests.get(racine + "/robots.txt", headers=ENTETES, timeout=TIMEOUT)
                if r.status_code in (401, 403):
                    rp.disallow_all = True
                elif r.status_code >= 400:
                    rp.allow_all = True
                else:
                    rp.parse(r.text.splitlines())
            except Exception:
                rp = None
            _robots[racine] = rp
        rp = _robots[racine]
        if rp is None:
            return True
        return rp.can_fetch(ENTETES["User-Agent"], url)
    except Exception:
        return True

_refus = {}                       # site -> acces refuses de suite

def site_de(url):
    return (urlparse(url).hostname or "").lower()

def telecharger(url, corps=None):
    """Le texte de la page, ou None. Avec `corps`, une requete JSON, comme celles
    que les pages de resultats de certains sites carrieres envoient elles-memes."""
    affiche = url.split("?")[0]      # sans parametres : le journal est public
    if not autorise(url):
        log("  robots.txt interdit : %s" % affiche)
        return None
    try:
        if corps:
            r = requests.post(url, json=corps, timeout=TIMEOUT,
                              headers=dict(ENTETES, **{"X-Requested-With": "XMLHttpRequest"}))
        else:
            r = requests.get(url, headers=ENTETES, timeout=TIMEOUT)
        time.sleep(DELAI_ENTRE_REQUETES)
        if r.status_code in (401, 403, 429):
            _refus[site_de(url)] = _refus.get(site_de(url), 0) + 1
        else:
            _refus.pop(site_de(url), None)
        if r.status_code == 200:
            return r.text
        log("  code %s : %s" % (r.status_code, affiche))
        return None
    except Exception as e:
        log("  echec : %s (%s)" % (affiche, type(e).__name__))
        return None

# --------------------------------------------------------------------------
# Lecture d'une fiche : bloc JobPosting
# --------------------------------------------------------------------------

def _textes_jsonld(html):
    blocs = []
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>',
                         html, re.S | re.I):
        brut = m.group(1).strip()
        try:
            blocs.append(json.loads(brut))
        except Exception:
            try:
                blocs.append(json.loads(re.sub(r",\s*([}\]])", r"\1", brut)))
            except Exception:
                pass
    return blocs

def _aplatir(obj, sortie):
    if isinstance(obj, dict):
        if obj.get("@type") in ("JobPosting", ["JobPosting"]):
            sortie.append(obj)
        for v in obj.values():
            _aplatir(v, sortie)
    elif isinstance(obj, list):
        for v in obj:
            _aplatir(v, sortie)

def _texte_html(html):
    t = re.sub(r"<script.*?</script>", " ", html, flags=re.S | re.I)
    t = re.sub(r"<style.*?</style>", " ", t, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"&nbsp;?", " ", t)
    t = re.sub(r"&[a-z]+;", " ", t)
    return re.sub(r"\s+", " ", t)

MOIS = {"janvier":1,"fevrier":2,"mars":3,"avril":4,"mai":5,"juin":6,"juillet":7,
        "aout":8,"septembre":9,"octobre":10,"novembre":11,"decembre":12}

def date_dans_texte(texte):
    """Beaucoup de fiches n'ont pas de bloc JobPosting et affichent leur date
    en clair : 'Publiee le 11/11/2024', '11 novembre 2024', 'il y a 3 jours'.
    Sans cette lecture, une annonce de 2024 passait pour une annonce du jour."""
    t = sans_accents(texte)[:6000]

    # La date annoncee comme celle de publication l'emporte : le mot
    # « aujourd'hui », ailleurs dans la page, datait du jour une annonce de mai.
    # Jobijoba ecrit « Publiee le 13 novembre », sans annee : une date encore a
    # venir est alors celle de l'an dernier.
    publiee = r"(?:publiee?|mise? en ligne) (?:le )?:? ?"
    m = re.search(publiee + r"(\d{1,2})[/.](\d{1,2})[/.](20\d{2})", t)
    if m:
        return "%s-%02d-%02d" % (m.group(3), int(m.group(2)), int(m.group(1)))
    m = re.search(publiee + r"(\d{1,2})(?:er)?\s+(" + "|".join(MOIS) + r")\b(?:\s+(20\d{2}))?", t)
    if m:
        auj = datetime.now(timezone.utc)
        try:
            d = datetime(int(m.group(3) or auj.year), MOIS[m.group(2)], int(m.group(1)), tzinfo=timezone.utc)
            if not m.group(3) and d > auj + timedelta(days=2):
                d = d.replace(year=auj.year - 1)
        except ValueError:
            return ""
        return d.strftime("%Y-%m-%d")

    m = re.search(r"il y a (\d{1,3}) jour", t)
    if m:
        d = datetime.now(timezone.utc) - timedelta(days=int(m.group(1)))
        return d.strftime("%Y-%m-%d")
    if "aujourd" in t[:2000] or "il y a quelques heures" in t[:2000]:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")

    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", t)
    if m:
        return m.group(0)
    m = re.search(r"(\d{1,2})[/.](\d{1,2})[/.](20\d{2})", t)
    if m:
        return "%s-%02d-%02d" % (m.group(3), int(m.group(2)), int(m.group(1)))
    m = re.search(r"(\d{1,2})\s+(" + "|".join(MOIS) + r")\s+(20\d{2})", t)
    if m:
        return "%s-%02d-%02d" % (m.group(3), MOIS[m.group(2)], int(m.group(1)))
    return ""


def nettoyer_titre(brut):
    """Un titre de repli vient de la balise title de la page et traine tout le
    habillage du site : ' | engie - Nantes - Offre d'emploi Septembre 2026 -
    Jobijoba'. On coupe au premier separateur et on decode les entites."""
    t = _html.unescape(re.sub(r"<[^>]+>", "", brut or ""))
    t = re.sub(r"\s+", " ", t).strip()
    # " - Recrutement par" : suffixe des titres HelloWork, qui sinon declenche
    # le filtre des fonctions support sur le mot recrutement
    for sep in (" | ", " - Offre d", " - Emploi ", " details du poste", " | Jobijoba",
                " - Recrutement par"):
        i = sans_accents(t).find(sans_accents(sep))
        if i > 10:
            t = t[:i]
    return t.strip(" -|")


def analyser_fiche(html, url):
    """Renvoie un dictionnaire decrivant l'annonce."""
    fiche = {"url": url, "titre": "", "titre_brut": "", "employeur": "", "employeur_declare": "",
             "commune": "", "date": "", "contrat": "", "description": "",
             "texte": _texte_html(html)[:12000]}

    postings = []
    for bloc in _textes_jsonld(html):
        _aplatir(bloc, postings)

    if postings:
        p = postings[0]
        fiche["titre"] = (p.get("title") or "").strip()
        org = p.get("hiringOrganization") or {}
        if isinstance(org, dict):
            fiche["employeur_declare"] = texte_brut(org.get("name"))
        elif isinstance(org, str):
            fiche["employeur_declare"] = texte_brut(org)
        lieu = p.get("jobLocation")
        if isinstance(lieu, list) and lieu:
            lieu = lieu[0]
        if isinstance(lieu, dict):
            adr = lieu.get("address") or {}
            if isinstance(adr, dict):
                fiche["commune"] = " ".join(str(adr.get(k) or "") for k in
                                            ("addressLocality", "postalCode", "addressRegion"))
        fiche["date"] = (p.get("datePosted") or "")[:10]
        emp = p.get("employmentType")
        if isinstance(emp, list):
            emp = " ".join(str(x) for x in emp)
        fiche["contrat"] = str(emp or "")
        desc = p.get("description") or ""
        fiche["description"] = texte_brut(desc)[:6000]

    if not fiche["titre"]:
        m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
        if m:
            fiche["titre_brut"] = _html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))
            fiche["titre"] = nettoyer_titre(m.group(1))
            # HelloWork : « ... - Recrutement par KEON | HelloWork »
            m = re.search(r"Recrutement par\s+([^|]+)", fiche["titre_brut"])
            fiche["recruteur"] = m.group(1).strip() if m else ""
    else:
        fiche["titre"] = nettoyer_titre(fiche["titre"])
    if not fiche["date"]:
        m = re.search(r'"datePosted"\s*:\s*"(\d{4}-\d{2}-\d{2})', html)
        if m:
            fiche["date"] = m.group(1)
    if not fiche["date"]:
        # la date affichee en clair sur la page, en dernier recours
        fiche["date"] = date_dans_texte(fiche["description"] + " " + fiche["texte"])

    if sans_accents(fiche["employeur_declare"]).strip(" .") in EMPLOYEURS_GENERIQUES:
        fiche["employeur_declare"] = ""
    fiche["employeur"] = fiche["employeur_declare"] or ""
    return fiche

# --------------------------------------------------------------------------
# Filtres. Chaque fonction renvoie None si l'offre passe, sinon le motif de
# rejet, en clair, pour le journal.
# --------------------------------------------------------------------------

def _age_jours(date_iso):
    try:
        d = datetime.strptime(date_iso, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - d).days
    except Exception:
        return None

def trouver_groupe(fiche):
    """Cherche l'employeur dans le champ declare et le titre, jamais dans le
    bas de page : c'est ce qui evitait de prendre Portzamparc pour la SNCF."""
    base = (fiche["employeur_declare"] + " " + fiche["titre"])
    if not fiche["employeur_declare"]:
        base += " " + fiche.get("titre_brut", "") + " " + fiche["description"][:1500]
        base += " " + fiche.get("texte", "")[:800]
    if contient_mot(base, EMPLOYEURS_KO):
        return None
    for groupe, noms in EMPLOYEURS.items():
        if contient_mot(base, noms):
            return groupe
    return None

def nom_employeur(fiche):
    return fiche["employeur_declare"] or fiche.get("recruteur", "")

def alternance_prouvee(fiche):
    """Plus severe que MOTS_ALTERNANCE, pour les autres employeurs : « CDI,
    premiere experience (stage ou alternance) » n'est pas une alternance."""
    if contient_mot(fiche["titre"], MOTS_ALTERNANCE):
        return True
    if fiche.get("contrat_sur", True) and contient_mot(fiche["contrat"], MOTS_ALTERNANCE):
        return True
    t = sans_accents(fiche["description"] or fiche.get("texte", ""))
    if contient_mot(t, ["cdi", "duree indeterminee"]):
        return False
    t = re.sub(r"stages?\s*(?:ou|et|/|,)\s*(?:en )?(?:alternances?|apprentissages?)"
               r"|(?:alternances?|apprentissages?)\s*(?:ou|et|/|,)\s*(?:en )?stages?"
               r"|experiences? (?:en|d')\s*(?:alternance|apprentissage)"
               r"|(?:alternances?|apprentissages?) (?:compris|inclus)e?s?", " ", t)
    return bool(contient_mot(t, MOTS_ALTERNANCE))

def texte_de_niveau(texte):
    """Le texte pret pour NIVEAU_OK et NIVEAU_KO : « Bac +3 a 5 » devient
    « bac+3 bac+5 », « 5000 m2 » n'est pas un master 2, et le but de « dans le
    but de » n'est pas un diplome."""
    t = re.sub(r"bac\s*\+\s*(\d)", r"bac+\1", sans_accents(texte))
    t = re.sub(r"(bac\+\d(?:\s*/\s*\d)?)\s*(?:/|-|a|ou|et)\s*\+?\s*([45])\b(?!\s*ans)", r"\1 bac+\2", t)
    t = re.sub(r"\d\s*m2\b", " ", t)
    return re.sub(r"\bdans le but d[e']|\b(?:a|ont|ayant|avec) pour but\b|\ble but est\b", " ", t)

def autre_employeur(fiche):
    """Vrai si un employeur hors des groupes suivis peut aller dans « A
    regarder » : ni agence, ni organisme de formation."""
    nom = sans_accents(nom_employeur(fiche))
    if contient_mot(nom, HOMONYMES):
        return True
    if MOTS_EMPLOYEUR_KO & set(re.findall(r"[a-z0-9]+", nom)):
        return False
    base = nom + " " + fiche["titre"]
    if not nom:
        base += " " + fiche.get("titre_brut", "") + " " + fiche["description"][:1500]
        base += " " + fiche.get("texte", "")[:800]
    return not contient_mot(base, EMPLOYEURS_KO + EMPLOYEURS_KO_AUTRES)

def verifier(fiche):
    """Renvoie (groupe, famille) si l'offre est retenue, sinon (None, motif).
    Le groupe vaut AUTRE_EMPLOYEUR pour une offre de la section « A regarder »."""
    titre = fiche["titre"]
    tout = " ".join([fiche["employeur_declare"], titre, fiche.get("titre_brut", ""),
                     fiche["contrat"], fiche["description"]])

    if fiche.get("lien_ko"):
        return None, "lien de suivi non resolu"
    groupe = trouver_groupe(fiche)
    autre = not groupe
    if autre:
        if not autre_employeur(fiche):
            return None, "employeur ecarte (%s)" % (nom_employeur(fiche) or "inconnu")
        groupe = AUTRE_EMPLOYEUR

    struct = sans_accents(fiche["contrat"])
    if "intern" in struct and "apprentice" not in struct:
        pass  # certains sites classent l'alternance en INTERN, on ne tranche pas la
    if not contient_mot(tout, MOTS_ALTERNANCE) or (autre and not alternance_prouvee(fiche)):
        return None, "contrat non alternance"
    faux = contient_mot(titre, CONTRAT_KO)
    if faux:
        return None, "contrat ecarte (%s)" % faux
    # « Stagiaire Ingenieur d'Etudes CVC » est un stage, mais « Stage ou
    # alternance » en est peut-etre un aussi : seul le titre sans alternance est ecarte
    stage = contient_mot(titre, ["stage", "stages", "stagiaire", "stagiaires"])
    if stage and not contient_mot(titre, MOTS_ALTERNANCE):
        return None, "contrat ecarte (%s)" % stage

    lieu = fiche["commune"] or ""
    hors = commune_citee(lieu, COMMUNES_KO) or commune_citee(titre, COMMUNES_KO)
    if hors:
        return None, "commune trop loin (%s)" % hors
    ici = commune_citee(lieu, COMMUNES_OK) or commune_citee(titre, COMMUNES_OK)
    if not ici:
        ici = commune_citee(fiche["description"][:1500], COMMUNES_OK)
    if not ici:
        ici = commune_citee(fiche.get("texte", "")[:3000], COMMUNES_OK)
    if not ici:
        return None, "commune hors Nantes (%s)" % (lieu.strip() or "non precisee")

    age = _age_jours(fiche["date"])
    if age is None:
        # aucune date lisible : c'est exactement ainsi qu'une annonce Engie de
        # 2024 s'etait glissee dans le suivi. Dans le doute, on ecarte.
        return None, "date introuvable"
    if age > AGE_MAX_JOURS:
        return None, "annonce de plus de %d jours (%s)" % (AGE_MAX_JOURS, fiche["date"])
    if age < -2:
        return None, "date incoherente (%s)" % fiche["date"]

    metier = contient_mot(titre, METIERS_KO)
    if metier:
        # conducteur de travaux est un poste d'ingenieur, il doit passer
        if "conducteur de travaux" not in sans_accents(titre):
            return None, "metier d'execution (%s)" % metier

    # Niveau : un refus dans le titre est sans appel, sinon on lit la fiche.
    niveau_titre = texte_de_niveau(titre)
    mauvais_titre = contient_mot(niveau_titre, NIVEAU_KO)
    if mauvais_titre and not contient_mot(niveau_titre, ["bac+4", "bac+5"]):
        return None, "niveau %s dans l'intitule" % mauvais_titre
    texte_niveau = texte_de_niveau(titre + " " + fiche["description"])
    bon = contient_mot(texte_niveau, NIVEAU_OK)
    mauvais = contient_mot(texte_niveau, NIVEAU_KO)
    if mauvais and not bon:
        return None, "niveau %s" % mauvais
    # hors des groupes suivis, le niveau doit etre ecrit noir sur blanc ; une
    # fiche HelloWork n'a pas de description, seulement le texte de la page
    if autre and not contient_mot(titre, ["ingenieur"]):
        if not fiche["description"]:
            texte_niveau = texte_de_niveau(titre + " " + fiche.get("texte", ""))
        bon = contient_mot(texte_niveau, NIVEAU_PROUVE)
        if not bon:
            return None, "niveau non prouve, autre employeur"

    support = contient_mot(titre, DOMAINE_KO + (DOMAINE_KO_AUTRES if autre else []))
    if support:
        return None, "fonction support (%s)" % support

    # Ordre volontaire : un intitule de conduite d'affaires prime sur la
    # technique, sinon "ingenieur d'affaires HTB" serait classe en technique.
    famille = None
    for cle in ORDRE_FAMILLES:
        if contient_mot(titre, DOMAINES[cle]):
            famille = cle
            break
    if not famille and not autre:    # un autre employeur doit le dire dans le titre
        for cle in ORDRE_FAMILLES:
            if contient_mot(fiche["description"][:3000], DOMAINES[cle]):
                famille = cle
                break
    if not famille:
        return None, "domaine hors cible"

    fiche["niveau"] = "non precise" if not bon else bon
    return groupe, famille

# --------------------------------------------------------------------------
# Etat et fichier d'offres
# --------------------------------------------------------------------------

def charger_etat():
    if os.path.exists(FICHIER_ETAT):
        try:
            with open(FICHIER_ETAT, encoding="utf-8") as f:
                e = json.load(f)
            e.setdefault("vues", {})
            e.setdefault("signatures", {})
            e.pop("pannes", None)        # rappel des pannes : a chaque mail depuis janvier 2027
            e.pop("dernier_mail", None)  # regle des sept jours, supprimee elle aussi
            # les offres ecartees pour leur seul employeur, avant la section
            # « A regarder », meritent un nouvel examen
            e["vues"] = {k: v for k, v in e["vues"].items()
                         if not v.get("motif", "").startswith("employeur hors perimetre")}
            return e
        except Exception:
            pass
    return {"vues": {}, "signatures": {}}

def jour_du_recap(maintenant):
    """Jour dont ce passage est le recap. Avant DEBUT_COLLECTE, c'est la veille :
    un mail parti dans la nuit ne remplace pas le recap de 8h."""
    if (maintenant.hour, maintenant.minute) < DEBUT_COLLECTE:
        maintenant -= timedelta(days=1)
    return maintenant.strftime("%Y-%m-%d")

def ecrire_etat(etat, jour):
    etat["dernier_passage"] = jour
    limite = (datetime.now(timezone.utc) - timedelta(days=60)).strftime("%Y-%m-%d")
    etat["signatures"] = {k: v for k, v in etat["signatures"].items() if v >= limite}
    # on garde les 1500 references les plus recentes
    vues = etat["vues"]
    if len(vues) > 1500:
        gardees = sorted(vues.items(), key=lambda kv: kv[1].get("le", ""), reverse=True)[:1500]
        etat["vues"] = dict(gardees)
    with open(FICHIER_ETAT, "w", encoding="utf-8") as f:
        json.dump(etat, f, ensure_ascii=False, indent=1, sort_keys=True)

def charger_offres():
    if os.path.exists(FICHIER_OFFRES):
        try:
            with open(FICHIER_OFFRES, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("offres"), list):
                return d
        except Exception:
            pass
    return {"maj": "", "offres": []}

def ecrire_offres(donnees, nouvelles):
    """Ajoute les nouvelles offres sans jamais toucher aux anciennes : la page
    de suivi se sert de ce fichier, et l'identifiant fait foi."""
    connus = {o.get("id") for o in donnees["offres"]}
    for o in nouvelles:
        if o["id"] not in connus:
            donnees["offres"].append(o)
    donnees["offres"] = donnees["offres"][-400:]
    donnees["maj"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    with open(FICHIER_OFFRES, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=1)

def employeur_court(nom):
    """« Climatherm / CLIMATHERM SAS » et « Climatherm » : meme employeur."""
    nom = re.sub(r"[^a-z0-9]+", " ", sans_accents(nom.split(" / ")[0]))
    return re.sub(r"\b(?:sa|sas|sasu|sarl|france|groupe)\b", " ", nom).strip()

def signature(fiche, groupe):
    """Empreinte d'une offre, pour reperer la meme annonce arrivee deux fois."""
    t = re.sub(r"^offre (?:d'|d.emploi |emploi )", " ", sans_accents(fiche["titre"]))
    t = re.sub(r"\b(h/?f|f/?h|alternance|alternant|apprenti|apprentissage)\b", " ", t)
    # la reference entre parentheses et la commune ajoutees par certains
    # sites ne doivent pas distinguer deux copies de la meme annonce
    t = re.sub(r"\([^)]*\d[^)]*\)", " ", t)
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    for commune in COMMUNES_OK:
        c = re.sub(r"[^a-z0-9]+", " ", commune).strip()
        if t.endswith(" " + c):
            t = t[:-len(c)].strip()
            break
    return (groupe + "|" + t[:40]).strip()

# Annonces publiees par erreur, que les sites republient. « fin » : passe cette
# date, une vraie offre au meme intitule est de nouveau signalee.
ANNONCES_ECARTEES = [
    {"refs": ["85880176", "79c5a8837df976bfa8580d8e346ee06f"], "employeur": "thepault",
     "titres": ["ingenieur d affaires", "ingenieur d affaires htb"], "fin": "2027-04-01"},
]

def annonce_ecartee(lien, titre, employeur, jour):
    for a in ANNONCES_ECARTEES:
        if jour < a["fin"] and (any(r in (lien or "") for r in a["refs"]) or (
                contient_mot(employeur, [a["employeur"]])
                and signature({"titre": titre}, "").lstrip("|") in a["titres"])):
            return True
    return False

OFFRE_RETIREE = re.compile(r"(?:offre|annonce)(?: d'emploi)? (?:n'est plus (?:disponible|en ligne|active)"
                           r"|a expire|est expiree|expiree|a ete pourvue|est pourvue|pourvue)\b")

def retiree(url):
    """Vrai si la page dit que l'offre n'est plus en ligne. Dans le doute
    (acces refuse, panne), l'offre est gardee."""
    if not url or not autorise(url):
        return False
    try:
        r = requests.get(url, headers=ENTETES, timeout=TIMEOUT)
        time.sleep(DELAI_ENTRE_REQUETES)
    except Exception:
        return False
    if r.status_code in (404, 410):
        return True
    if r.status_code != 200:
        return False
    page = re.sub(r"<(script|style)\b.*?</\1>", " ", r.text, flags=re.S | re.I)
    return bool(OFFRE_RETIREE.search(sans_accents(texte_brut(page)[:6000].replace("\u2019", "'"))))

def offres_a_rappeler(donnees):
    """Offres des groupes suivis signalees depuis moins de RAPPEL_JOURS."""
    lot = []
    for o in donnees["offres"]:
        age = _age_jours(o.get("ajoutee"))
        if o.get("groupe") != AUTRE_EMPLOYEUR and age is not None and age < RAPPEL_JOURS \
                and not annonce_ecartee(o.get("lien"), o["titre"], o["employeur"],
                                        datetime.now(PARIS).strftime("%Y-%m-%d")) \
                and not retiree(o.get("lien")):
            lot.append(o)
    return lot

# --------------------------------------------------------------------------
# Mail
# --------------------------------------------------------------------------

def charger_config():
    cfg = {
        "expediteur": os.environ.get("MAIL_EXPEDITEUR", ""),
        "destinataire": os.environ.get("MAIL_DESTINATAIRE", ""),
        "mot_de_passe": os.environ.get("MAIL_MOT_DE_PASSE", ""),
        "serveur": os.environ.get("MAIL_SERVEUR", "smtp.gmail.com"),
        "port": int(os.environ.get("MAIL_PORT", "465")),
        "suivi": os.environ.get("URL_SUIVI", ""),
    }
    if not cfg["expediteur"] and os.path.exists(FICHIER_CONFIG):
        p = configparser.ConfigParser()
        p.read(FICHIER_CONFIG, encoding="utf-8")
        if p.has_section("mail"):
            cfg["expediteur"] = p.get("mail", "expediteur", fallback="")
            cfg["destinataire"] = p.get("mail", "destinataire", fallback="")
            cfg["mot_de_passe"] = p.get("mail", "mot_de_passe", fallback="")
            cfg["serveur"] = p.get("mail", "serveur", fallback="smtp.gmail.com")
            cfg["port"] = p.getint("mail", "port", fallback=465)
        if p.has_section("suivi"):
            cfg["suivi"] = p.get("suivi", "url", fallback="")
    return cfg

def resume(texte, longueur=280):
    """Debut de la description, coupe au dernier mot entier."""
    texte = texte_brut(texte)
    if len(texte) <= longueur:
        return texte
    coupe = texte[:longueur].rsplit(" ", 1)[0].rstrip(" ,;:.-")
    return coupe + "\u2026"

def lien_suivi(url_suivi, offre):
    """Adresse de la page de suivi, ouverte directement sur la carte de l'offre."""
    return "%s#offre-%s" % (url_suivi, offre["id"]) if url_suivi else ""

MOIS_MAIL = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
             "septembre", "octobre", "novembre", "décembre"]

def jour_fr(date_iso):
    """« 2027-01-04 » devient « 4 janvier »."""
    try:
        d = datetime.strptime(date_iso, "%Y-%m-%d")
    except (TypeError, ValueError):
        return ""
    return "%s %s" % ("1er" if d.day == 1 else d.day, MOIS_MAIL[d.month - 1])

def pluriel(n, mot):
    return "%d %s" % (n, " ".join(m + "s" for m in mot.split()) if n > 1 else mot)

def details(o):
    """Ligne « employeur, commune, publiee le..., niveau... » d'une offre."""
    morceaux = [texte_brut(o["employeur"]), re.sub(r" Pays de la Loire$", "", o["commune"])]
    if jour_fr(o["publiee"]):
        morceaux.append("publiée le " + jour_fr(o["publiee"]))
    if o["niveau"] and o["niveau"] != "non precise":
        niveau = o["niveau"].strip().replace("ingenieur", "ingénieur").replace("ecole", "école")
        morceaux.append(("" if niveau.startswith("niveau") else "niveau ") + niveau.replace("diplome", "diplôme"))
    return ", ".join(str(m) for m in morceaux if m)

def rediger(offres, rappels, stats, url_suivi, pannes, jour):
    """(objet, texte, html) du recap. offres : les nouvelles, groupes suivis et
    autres employeurs ; rappels : celles des groupes suivis deja signalees."""
    nouvelles = [o for o in offres if o["groupe"] != AUTRE_EMPLOYEUR]
    autres = sorted((o for o in offres if o["groupe"] == AUTRE_EMPLOYEUR),
                    key=lambda o: o["publiee"] or "", reverse=True)
    lignes, html = [], []
    e = lambda v: _html.escape(str(v or ""), quote=True)   # un titre peut contenir < ou &

    def titre(t):
        lignes.extend([""] * bool(lignes) + [t.upper()])
        html.append("<h3>%s</h3>" % e(t))

    def phrase(t):
        lignes.append(t)
        html.append("<p>%s</p>" % e(t))

    def liste(lot, complet):
        html.append("<ul>")
        for o in lot:
            suivi = lien_suivi(url_suivi, o)
            lignes.extend(["", "* " + o["titre"], "  " + details(o)])
            corps = "<b>%s</b><br>%s" % (e(o["titre"]), e(details(o)))
            if complet:
                lignes.append("  " + NOMS_DOMAINES[o["famille"]])
                corps += "<br>%s" % e(NOMS_DOMAINES[o["famille"]])
                if o["missions"]:
                    lignes.append("  " + o["missions"])
                    corps += "<br>%s" % e(o["missions"])
            lignes.append("  " + o["lien"])
            corps += "<br><a href=\"%s\">Voir l'annonce</a>" % e(o["lien"])
            if suivi:
                lignes.append("  Dans le suivi : " + suivi)
                corps += " &middot; <a href=\"%s\">Ouvrir dans le suivi</a>" % e(suivi)
            html.append("<li>%s</li>" % corps)
        html.append("</ul>")

    titre("Nouvelles offres")
    if nouvelles:
        liste(nouvelles, True)
    elif pannes:
        phrase("Rien de neuf dans les sources lues. Sans réponse aujourd'hui : %s." % ", ".join(sorted(pannes)))
    else:
        phrase("Rien de neuf aujourd'hui chez tes %d employeurs." % len(EMPLOYEURS))
    if autres:
        titre("À regarder, chez d'autres employeurs")
        liste(autres[:AUTRES_MAX_MAIL], True)
        reste = len(autres) - AUTRES_MAX_MAIL
        if reste > 0:
            phrase("Et %s dans la page de suivi." % pluriel(reste, "autre"))
    if rappels:
        titre("Déjà signalées depuis moins de %d jours" % RAPPEL_JOURS)
        liste(rappels, False)

    titre("Sources")
    lues = [(nom, n) for nom, n in stats["sources"].items() if nom not in pannes]
    for nom, n in lues:
        if not nom.startswith("Site "):
            phrase("%s : %s" % (nom, pluriel(n, "annonce lue")))
    sites = ["%s %d" % (nom[5:], n) for nom, n in lues if nom.startswith("Site ")]
    if sites:
        phrase("Alternances lues sur les sites des employeurs : %s" % ", ".join(sites))
    for nom in sorted(pannes):
        phrase("Sans réponse : %s (%s)" % (nom, pannes[nom]))
    if stats["reportees"]:
        phrase("%s au prochain passage, faute de temps." % pluriel(stats["reportees"], "annonce reportée"))
    if url_suivi:
        lignes.extend(["", "Suivi des candidatures : " + url_suivi])
        html.append("<p><a href=\"%s\">Suivi des candidatures</a></p>" % e(url_suivi))

    bilan = []
    if nouvelles:
        bilan.append(pluriel(len(nouvelles), "nouvelle offre"))
    if autres:
        bilan.append("%d à regarder" % len(autres))
    if not bilan:
        # HelloWork refuse souvent l'acces : l'objet n'en parle que si les deux
        # grands sites sont muets, car « rien de neuf » serait alors faux
        muets = all(nom in pannes for nom in NOMS_SITES.values())
        bilan.append("sources principales en panne" if muets else "rien de neuf")
    objet = "Veille alternance du %s : %s" % (jour_fr(jour), ", ".join(bilan))
    return objet, "\n".join(lignes), "".join(html)

INCERTAIN = "incertain"

def envoyer(cfg, objet, texte, html, test):
    """Vrai si le mail est parti, faux sinon, INCERTAIN si la connexion a coupe
    pendant l'envoi. On ne reessaie que si le serveur n'a surement rien accepte :
    connexion ou identification en echec, ou refus explicite. Apres une coupure,
    mieux vaut un recap manque qu'un doublon : ses offres sont dans la page de
    suivi, celles des groupes suivis reviennent le lendemain dans les rappels, et
    le passage finit en rouge pour etre verifie."""
    if test:
        log("--- MAIL (mode test, rien n'est envoye) ---")
        log("Objet : " + objet)
        print(texte)
        return True
    if not (cfg["expediteur"] and cfg["destinataire"] and cfg["mot_de_passe"]):
        log("Configuration mail incomplete, aucun envoi.")
        return False
    msg = EmailMessage()
    msg["Subject"] = objet
    msg["From"] = cfg["expediteur"]
    msg["To"] = cfg["destinataire"]
    msg["Date"] = formatdate()
    msg["Message-ID"] = make_msgid(domain="veille.local")
    msg.set_content(texte)
    msg.add_alternative("<html><body>%s</body></html>" % html, subtype="html")
    for essai in range(MAIL_ESSAIS):
        if essai:
            time.sleep(MAIL_PAUSE)
        commence = accepte = False
        try:
            with smtplib.SMTP_SSL(cfg["serveur"], cfg["port"], timeout=60) as s:
                s.login(cfg["expediteur"], cfg["mot_de_passe"])
                commence = True
                s.send_message(msg)
                accepte = True
                log("Mail envoye.")
                return True
        except Exception as e:
            # le type seulement : le message d'erreur peut citer l'adresse
            if accepte:
                return True          # seule la fermeture de la connexion a echoue
            nom = type(e).__name__
            refuse = isinstance(e, (smtplib.SMTPResponseException, smtplib.SMTPRecipientsRefused,
                                    smtplib.SMTPNotSupportedError))
            if commence and isinstance(e, OSError) and not refuse:
                log("Coupure pendant l'envoi (%s) : aucun nouvel essai, pour eviter un doublon." % nom)
                return INCERTAIN
            log("Envoi impossible (%s)" % nom)
    return False

# --------------------------------------------------------------------------
# Passage
# --------------------------------------------------------------------------

def extraire_refs(html, motif):
    vues, ordre = set(), []
    for m in re.finditer(motif, html):
        ref = m.group(1)
        if ref not in vues:
            vues.add(ref)
            ordre.append(ref)
    return ordre

def passage(test=False, attendre=False):
    """Un passage complet. attendre : le mail part a HEURE_ENVOI, pas avant."""
    chrono = Chrono(BUDGET_SECONDES)
    etat = charger_etat()
    cfg = charger_config()
    deja = etat["vues"]
    # l'heure du debut fait foi : une collecte peut se finir apres minuit
    debut = datetime.now(PARIS)
    aujourdhui = debut.strftime("%Y-%m-%d")

    stats = {"ouvertes": 0, "reportees": 0, "pages": 0, "sources": {}}

    a_examiner = []   # (groupe, source, ref, url, fiche deja construite ou None)
    connus = set()
    vues_groupe = {}                 # groupe -> annonces vues, pour le journal

    # Les API d'abord : leurs offres ne coutent aucune requete, elles passent
    # donc toujours, meme quand le plafond de fiches est atteint ensuite.
    # source en panne -> {nom : explication}, signalee en tete du mail
    pannes = {}
    for groupe, site, offres in sources_api(deja):
        if offres is None:
            pannes[groupe] = _raisons.get(groupe, "pas de réponse lisible")
            continue
        if not offres and site in ("LBA", "FT"):
            # une boite d'alertes vide est un jour sans alerte, pas une panne, et
            # les sites carrieres verifient eux-memes le compteur affiche
            pannes[groupe] = "aucune annonce reçue"
        elif groupe in _raisons:     # liste lue, mais des fiches n'ont pas repondu
            pannes[groupe] = _raisons[groupe]
        stats["pages"] += 1
        refs = [ref for ref, _ in offres]
        stats["sources"][groupe] = len(refs)
        log("  %-12s %-26s %3d annonces" % ("API", groupe, len(refs)))
        for ref, fiche in offres:
            cle = site + "|" + ref
            if cle in deja or cle in connus:
                continue
            connus.add(cle)
            a_examiner.append((groupe, site, ref, fiche["url"], fiche))

    log("Lecture des pages de liste")
    annonces_site = {}               # site -> annonces vues sur toutes ses pages
    interrompus = set()              # sites qui refusent l'acces
    for src in SOURCES:
        if chrono.depasse():
            log("Budget atteint pendant la collecte.")
            break
        annonces_site.setdefault(src["site"], set())
        if src["site"] in interrompus:
            continue
        html = telecharger(src["url"])
        if _refus.get(site_de(src["url"]), 0) >= REFUS_MAX:
            interrompus.add(src["site"])      # le site refuse : on n'insiste pas
            log("  %s : %d acces refuses de suite, les pages suivantes sont sautees"
                % (NOMS_SITES[src["site"]], REFUS_MAX))
        if html is None:
            continue
        if src["slug"] and page_generique(html, src["slug"]):
            log("  %-12s %-26s page inconnue de Jobijoba, ignoree" % (src["groupe"], src["slug"]))
            continue
        stats["pages"] += 1
        refs = extraire_refs(html, src["motif"])
        annonces_site[src["site"]].update(refs)
        vues_ici = vues_groupe.setdefault(src["groupe"], set())
        nouvelles_ici = [r for r in refs if r not in vues_ici]
        vues_ici.update(refs)
        log("  %-12s %-26s %3d annonces dont %d nouvelles pour le groupe  (%s)"
            % (src["groupe"], src["slug"] or src["site"], len(refs), len(nouvelles_ici),
               src["url"].split("/")[-1]))
        for ref in refs:
            # cle par site et par reference : la meme annonce vue sur la page
            # du groupe et sur celle de la filiale n'est ouverte qu'une fois.
            # L'ancienne cle, par groupe, est encore reconnue pour ne pas
            # rouvrir ce qui a deja ete traite avant ce changement.
            site = src["site"].upper()
            cle = site + "|" + ref
            ancienne = src["nom"] + "|" + ref
            if cle in deja or ancienne in deja or cle in connus:
                continue
            connus.add(cle)
            a_examiner.append((src["groupe"], site, ref, src["fiche"] % ref, None))

    # un site dont aucune page ne donne la moindre annonce a change ses
    # adresses ou bloque la lecture : le blocage HelloWork d'octobre 2026
    # etait passe inapercu faute de ce controle
    for site, refs in annonces_site.items():
        stats["sources"][NOMS_SITES[site]] = len(refs)
        if site in interrompus:
            pannes[NOMS_SITES[site]] = "accès refusé par le site"
        elif not refs:
            pannes[NOMS_SITES[site]] = "aucune annonce lue"
    for nom, raison in pannes.items():
        log("SOURCE EN PANNE : %s, %s" % (nom, raison))

    log("%d annonces jamais vues" % len(a_examiner))

    retenues, signatures = [], set()
    telechargees = 0
    for i, (groupe, source, ref, url, fiche) in enumerate(a_examiner):
        cle = source + "|" + ref
        if fiche is None:
            if chrono.depasse() or telechargees >= MAX_FICHES_PAR_PASSAGE:
                stats["reportees"] = len(a_examiner) - i
                log("Arret : %d annonces reportees au prochain passage." % stats["reportees"])
                break
            html = telecharger(url)
            telechargees += 1
            if html is None:
                continue
        stats["ouvertes"] += 1
        try:
            fiche = fiche or analyser_fiche(html, url)
            fiche = {k: ecrivable(v) if isinstance(v, str) else v for k, v in fiche.items()}
            g, famille_ou_motif = verifier(fiche)
            if g and annonce_ecartee(url, fiche["titre"], " ".join(
                    [fiche["employeur_declare"], fiche.get("titre_brut", ""),
                     fiche["description"][:1500], fiche.get("texte", "")[:800]]), aujourdhui):
                g, famille_ou_motif = None, "annonce publiee par erreur"
        except Exception as e:
            # une annonce mal formee ne doit pas priver du recap
            log("  fiche illisible [%s] %s (%s)" % (source, ref, type(e).__name__))
            deja[cle] = {"le": aujourdhui, "motif": "fiche illisible"}
            continue
        if not g:
            deja[cle] = {"le": aujourdhui, "motif": famille_ou_motif}
            tag, suite = trace_source(source, fiche)
            log("  ecartee %s : %-55s %s%s" % (tag, fiche["titre"][:55], famille_ou_motif, suite))
            continue
        # la meme offre publiee sur les deux sites : on ne la signale qu'une
        # fois, ni dans ce passage, ni dans les soixante jours qui suivent
        # un employeur inconnu n'a pas d'empreinte commune : sa reference en tient lieu
        sig = signature(fiche, g if g != AUTRE_EMPLOYEUR
                        else employeur_court(nom_employeur(fiche)) or ref)
        if sig in signatures or sig in etat["signatures"]:
            deja[cle] = {"le": aujourdhui, "motif": "doublon d'une offre deja signalee"}
            continue
        signatures.add(sig)
        etat["signatures"][sig] = aujourdhui
        offre = {
            "id": (source.lower() + "-" + ref.split("/")[-1]).lower(),
            "titre": fiche["titre"],
            "employeur": nom_employeur(fiche) or
                         ("Employeur non précisé" if g == AUTRE_EMPLOYEUR else g),
            "groupe": g,
            "commune": re.sub(r"\s+", " ", fiche.get("commune_affichee") or fiche["commune"]).strip(),
            "famille": famille_ou_motif,
            "niveau": fiche.get("niveau", "non precise"),
            "publiee": fiche["date"],
            "lien": url,
            "missions": resume(fiche.get("missions", fiche["description"])),
            "source": "veille",
            "ajoutee": aujourdhui,
        }
        offre = {k: v if k == "lien" else publiable(v) for k, v in offre.items()}
        retenues.append(offre)
        deja[cle] = {"le": aujourdhui, "motif": "retenue"}
        tag, suite = trace_source(source, fiche)
        log("  RETENUE %s : %s (%s, %s)%s" % (tag, offre["titre"], offre["employeur"], offre["commune"], suite))

    # Mail : un par passage, meme sans nouveaute
    donnees = charger_offres()
    if stats["pages"] == 0:
        # aucune source lue : ce n'est pas "rien de neuf", c'est une panne
        objet = "Veille alternance du %s : sources injoignables" % jour_fr(aujourdhui)
        texte = ("Aucune source n'a pu être lue ce matin, donc rien n'a été examiné. "
                 "Le détail est dans le journal du dépôt.")
        html_mail = "<p>%s</p>" % texte
        log("Toutes les sources sont injoignables.")
    else:
        objet, texte, html_mail = rediger(retenues, offres_a_rappeler(donnees), stats,
                                          cfg["suivi"], pannes, aujourdhui)
    if attendre and not test:
        pause = secondes_avant_envoi()
        if pause:
            log("Mail pret, envoi a %dh." % HEURE_ENVOI)
            time.sleep(pause)
    parti = envoyer(cfg, objet, texte, html_mail, test)
    if not parti:
        # rien n'est enregistre : le passage suivant reprend les memes offres,
        # et l'echec se voit dans l'onglet Actions
        log("MAIL NON ENVOYE : le prochain passage reprendra tout.")
        sys.exit(1)

    if not test:
        ecrire_etat(etat, jour_du_recap(debut))
        ecrire_offres(donnees, retenues)
        try:
            with open(FICHIER_LOG, "a", encoding="utf-8") as f:
                f.write("\n".join(_journal) + "\n\n")
        except Exception:
            pass

    log("Termine : %d retenues, %d fiches ouvertes, %d reportees, %ds restantes."
        % (len(retenues), stats["ouvertes"], stats["reportees"], chrono.reste()))
    if parti == INCERTAIN:
        # tout est enregistre, donc pas de doublon a la relance, mais un passage
        # vert voudrait dire que le mail est bien parti
        sys.exit("ENVOI INCERTAIN : le recap du jour a pu ne pas arriver.")
    return retenues

def heure_de_passer(etat, maintenant=None):
    """Un lancement planifie ne fait le passage qu'une fois par jour, a partir
    de DEBUT_COLLECTE, heure de Paris. Le lancement normal est celui de la tache
    Claude de 7h37 ; les crons GitHub, souvent en retard de plusieurs heures,
    sont des secours. Un cron de la veille qui arrive en pleine nuit ne doit pas
    prendre la place du recap de 8h : il ne passe que si deux jours entiers ont
    ete manques, signe que la tache Claude ne tourne plus."""
    maintenant = (maintenant or datetime.now(timezone.utc)).astimezone(PARIS)
    if etat.get("dernier_passage") == maintenant.strftime("%Y-%m-%d"):
        return False, "passage deja fait aujourd'hui"
    try:
        dernier = datetime.strptime(etat.get("dernier_passage", ""), "%Y-%m-%d").date()
        if (maintenant.date() - dernier).days >= 3:
            return True, ""
    except ValueError:
        pass
    if (maintenant.hour, maintenant.minute) < DEBUT_COLLECTE:
        return False, "il n'est que %dh%02d a Paris" % (maintenant.hour, maintenant.minute)
    return True, ""

def secondes_avant_envoi(maintenant=None):
    """Temps a attendre pour que le recap parte a HEURE_ENVOI. Zero passe cette
    heure, et zero pour un rattrapage de nuit, qui part tout de suite."""
    maintenant = (maintenant or datetime.now(timezone.utc)).astimezone(PARIS)
    if (maintenant.hour, maintenant.minute) < DEBUT_COLLECTE:
        return 0
    envoi = maintenant.replace(hour=HEURE_ENVOI, minute=0, second=0, microsecond=0)
    return max(0, (envoi - maintenant).total_seconds())

def lancement_planifie(env):
    """Vrai pour un cron GitHub et pour la tache Claude, qui lance le workflow a
    la demande avec planifie=true. Un lancement a la main passe toujours."""
    return (env.get("GITHUB_EVENT_NAME", "") == "schedule"
            or env.get("VEILLE_PLANIFIE", "").strip().lower() == "true")

def main():
    if "--reset" in sys.argv:
        for f in (FICHIER_ETAT,):
            if os.path.exists(f):
                os.remove(f)
        log("Etat efface.")
        return
    planifie = lancement_planifie(os.environ)
    if planifie:
        ok, motif = heure_de_passer(charger_etat())
        if not ok:
            log("Pas de passage maintenant : %s." % motif)
            return
    passage(test="--test" in sys.argv, attendre=planifie)

if __name__ == "__main__":
    main()
