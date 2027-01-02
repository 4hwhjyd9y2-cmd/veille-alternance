# -*- coding: utf-8 -*-
"""Controle des filtres sur des cas reels rencontres depuis septembre."""
import json
from datetime import datetime, timedelta
import veille

IL_Y_A_3_JOURS = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d")

def fiche(titre, employeur, commune, description="", date=None, contrat="Alternance"):
    date = date or IL_Y_A_3_JOURS
    jp = {"@context": "https://schema.org", "@type": "JobPosting", "title": titre,
          "hiringOrganization": {"@type": "Organization", "name": employeur},
          "jobLocation": {"@type": "Place", "address": {"@type": "PostalAddress",
                          "addressLocality": commune, "postalCode": "44000"}},
          "datePosted": date, "employmentType": contrat,
          "description": "<p>" + description + "</p>"}
    html = ("<html><head><title>%s</title>"
            "<script type=\"application/ld+json\">%s</script></head>"
            "<body>%s SNCF Veolia mentions legales</body></html>"
            % (titre, json.dumps(jp, ensure_ascii=False), description))
    return veille.analyser_fiche(html, "https://exemple.test/annonce")

CAS = [
    # (attendu retenu ?, famille attendue, fiche)
    (True,  "projet",    fiche("Alternance Ingenieur d'affaires HTB H/F", "SPIE Thepault", "Saint-Herblain",
                               "Vous preparez un diplome d'ingenieur. Chiffrage et suivi d'affaires postes HTB.")),
    (True,  "qse",       fiche("Alternance Master 2 QSE", "SNCF Reseau", "Nantes",
                               "Master 2 QSE, animation de la politique sante securite.")),
    (True,  "energie",   fiche("Alternant efficacite energetique H/F", "Dalkia", "Orvault",
                               "Ecole d'ingenieur. Audit energetique et pilotage GTB des sites tertiaires.")),
    (True,  "technique", fiche("Alternance ingenieur methodes maintenance", "SPIE Industrie", "Nantes",
                               "Cycle ingenieur, methodes et maintenance industrielle.")),
    (False, None,        fiche("Alternance BTS ATI", "GRDF", "Nantes", "Preparation d'un BTS.")),
    (False, None,        fiche("Alternance chargee de clientele", "BNP Paribas Portzamparc", "Nantes",
                               "Master banque. SNCF n'a rien a voir ici.")),
    (False, None,        fiche("Alternance ingenieur travaux", "Chantiers de l'Atlantique", "Saint-Nazaire",
                               "Ecole d'ingenieur.")),
    (False, None,        fiche("Alternance ingenieur electrique", "Naval Group", "Lorient",
                               "Ecole d'ingenieur.")),
    (True,  "projet",    fiche("Alternance Conducteur de travaux H/F", "Eiffage Energie Systemes", "Reze",
                               "Ecole d'ingenieur ou master, pilotage de chantiers electriques.")),
    (False, None,        fiche("PFE Conducteur de Travaux", "Eiffage Route", "Carquefou",
                               "Stage de fin d'etudes de six mois.")),
    (False, None,        fiche("Alternance electricien d'equipement", "SPIE", "Saint-Herblain",
                               "Preparation d'un CAP electricien.")),
    (False, None,        fiche("Alternance assistant RH", "Engie Solutions", "Nantes",
                               "Master ressources humaines.")),
    (False, None,        fiche("Alternance ingenieur genie civil", "Sup De Vinci", "Nantes",
                               "Ecole d'ingenieur.")),
    (False, None,        fiche("Alternance ingenieur reseaux", "RTE", "Nantes",
                               "Ecole d'ingenieur.", date="2026-06-01")),
    (True,  "technique", fiche("Alternance ingenieur reseaux electriques", "RTE", "Nantes",
                               "Ecole d'ingenieur, etudes de raccordement.")),
    (False, None,        fiche("Alternance monteur cableur", "Enedis", "Carquefou",
                               "Titre professionnel monteur.")),
]

ok = 0
for attendu, famille, f in CAS:
    g, r = veille.verifier(f)
    retenu = g is not None
    juste = (retenu == attendu) and (not attendu or r == famille)
    ok += juste
    print("%-4s %-46s -> %s" % ("OK" if juste else "RATE", f["titre"][:46],
                                ("retenue %s/%s" % (g, r)) if retenu else "ecartee : " + str(r)))
print("\n%d/%d conformes" % (ok, len(CAS)))

# --- cas issus du premier passage reel du 29 septembre ---------------------
print("\nCas du premier passage reel :")
REELS = [
    (False, fiche("Technicien specialise / Technicienne specialisee CVC (H/F)", "SPIE", "Saint-Herblain",
                  "L'installateur chauffage et climatisation installe et entretient les systemes CVC.")),
    (False, fiche("ALTERNANCE - Assistant(e) Gestionnaire d'actifs clients tertiaires", "SNCF", "Nantes",
                  "Gestion des actifs clients tertiaires.")),
    (True,  fiche("Ingenieur d'affaires (H/F)", "SPIE THEPAULT", "Saint-Herblain",
                  "Dans le cadre de notre developpement, ecole d'ingenieur, affaires industrielles.")),
]
for attendu, f in REELS:
    g, r = veille.verifier(f)
    juste = (g is not None) == attendu
    print("%-4s %-52s -> %s" % ("OK" if juste else "RATE", f["titre"][:52],
                                ("retenue %s/%s" % (g, r)) if g else "ecartee : " + str(r)))

# titre de repli pollue : celui remonte par la page Engie sans JSON-LD
brut = ("Alternance : alternant charge de missions sante securite (h/f) details du poste "
        "| engie - Saint-Etienne-de-Montluc - Offre d&#039;emploi Septembre 2026 - Jobijoba")
print("\nTitre nettoye : " + veille.nettoyer_titre(brut))
html_sans_jsonld = "<html><head><title>%s</title></head><body>Saint-Etienne-de-Montluc</body></html>" % brut
f = veille.analyser_fiche(html_sans_jsonld, "https://exemple.test/x")
g, r = veille.verifier(f)
print("Offre Engie sans donnees structurees -> %s" % (("retenue %s/%s" % (g, r)) if g else "ecartee : " + str(r)))

# --- dates lues dans le texte, quand la fiche n'a pas de JobPosting -------
print("\nLecture de la date dans le texte :")
def page(titre, corps):
    return veille.analyser_fiche(
        "<html><head><title>%s</title></head><body>%s</body></html>" % (titre, corps),
        "https://exemple.test/x")

CAS_DATE = [
    ("Engie 2024", False,
     page("Alternance : alternant charge de missions sante securite (h/f) | engie - Saint-Etienne-de-Montluc",
          "Engie Solutions Saint-Etienne-de-Montluc Publiee le 11/11/2024 sante securite alternance ecole d'ingenieur")),
    ("Engie datee d'hier", True,
     page("Alternance : alternant charge de missions sante securite (h/f) | engie - Saint-Etienne-de-Montluc",
          "Engie Solutions Saint-Etienne-de-Montluc il y a 1 jour sante securite alternance ecole d'ingenieur")),
    ("SNCF 11 novembre 2025", False,
     page("Alternance ingenieur energie | SNCF - Nantes",
          "SNCF Nantes publiee le 11 novembre 2025 alternance ecole d'ingenieur energie")),
    ("Sans aucune date", False,
     page("Alternance ingenieur energie | SPIE - Nantes",
          "SPIE Nantes alternance ecole d'ingenieur energie electrotechnique")),
]
for nom, attendu, f in CAS_DATE:
    g, r = veille.verifier(f)
    juste = (g is not None) == attendu
    print("%-4s %-24s date lue %-12s -> %s" % ("OK" if juste else "RATE", nom, f["date"] or "aucune",
          ("retenue %s/%s" % (g, r)) if g else "ecartee : " + str(r)))


# --- pages de liste : reconnaitre une page generique de Jobijoba ------------
print("\nDetection des pages generiques :")
PAGES = [
    ("Actemium inconnu", True,  "<h1>Alternance en Loire-Atlantique</h1>", "Actemium"),
    ("Enedis connu",     False, "<h1>Alternance Enedis en Loire-Atlantique</h1>", "Enedis"),
    ("Airbus Group",     False, "<h1 class='x'>Alternance Airbus Group en Loire-Atlantique</h1>", "Airbus+Group"),
    ("SNCF Reseau",      False, "<h1>Alternance SNCF R&eacute;seau en Loire-Atlantique</h1>", "SNCF+Reseau"),
    ("GTM Ouest inconnu",True,  "<h1>Alternance en Loire-Atlantique</h1>", "GTM+Ouest"),
    ("page sans H1",     False, "<title>x</title>", "Omexom"),
]
for nom, attendu, html, slug in PAGES:
    r = veille.page_generique(html, slug)
    print("%-4s %-18s -> %s" % ("OK" if r == attendu else "RATE", nom, "generique, ignoree" if r else "lue"))


# --- horaire : un seul passage par jour, a 8h de Paris, ete comme hiver -----
print("\nHoraire du passage quotidien :")
from datetime import timezone as _tz
def utc(j, h, m=0):
    return datetime(2026, j[1], j[0], h, m, tzinfo=_tz.utc)
CAS_HEURE = [
    # (nom, instant UTC du declenchement GitHub, dernier passage, doit passer ?)
    ("ete, 06:00 UTC = 8h",           utc((15, 7), 6),      "",           True),
    ("ete, 07:00 UTC, deja passe",    utc((15, 7), 7),      "2026-07-15", False),
    ("ete, 06:00 UTC en retard 07:40",utc((15, 7), 7, 40),  "",           True),
    ("hiver, 06:00 UTC = 7h",         utc((15, 12), 6),     "",           False),
    ("hiver, cron de 7h17",           utc((15, 12), 6, 17), "",           False),
    ("hiver, tache Claude de 7h37",   utc((15, 12), 6, 37), "2026-12-14", True),
    ("ete, tache Claude de 7h37",     utc((15, 7), 5, 37),  "2026-07-14", True),
    ("hiver, cron apres la tache",    utc((15, 12), 7, 17), "2026-12-15", False),
    ("hiver, 07:00 UTC = 8h",         utc((15, 12), 7),     "",           True),
    ("hiver, 07:00 UTC en retard",    utc((15, 12), 7, 55), "",           True),
    ("lendemain d'un passage",        utc((16, 12), 7),     "2026-12-15", True),
]
for nom, instant, dernier, attendu in CAS_HEURE:
    ok, motif = veille.heure_de_passer({"dernier_passage": dernier}, instant)
    print("%-4s %-32s -> %s" % ("OK" if ok == attendu else "RATE", nom, "passe" if ok else "attend : " + motif))


# --- HelloWork : l'offre Veolia trouvee le 29 octobre, absente de Jobijoba ---
print("\nOffres HelloWork :")
CAS_HW = [
    (True, "technique", fiche("Alternant Ingenieur Methode & Support Maintenance - Outils de Pesage H/F",
          "Veolia Recyclage et Valorisation des Dechets", "Nantes", "Formation ingenieur.")),
    (False, None, fiche("Alternance Chef de Projet CRM & Acquisition Digitale - Bac+5 H/F",
          "Cesacom Nantes", "Nantes", "Ecole de commerce.")),
    (False, None, fiche("Alternant Technicien Projet Chiffrage CVC H/F", "Equans France", "Orleans",
          "BTS fluides energies.")),
]
for attendu, famille, f in CAS_HW:
    g, r = veille.verifier(f)
    juste = (g is not None) == attendu and (not attendu or r == famille)
    print("%-4s %-52s -> %s" % ("OK" if juste else "RATE", f["titre"][:52],
          ("retenue %s/%s" % (g, r)) if g else "ecartee : " + str(r)))

# --- passage de test du 29 octobre : faux positifs et doublon --------------
print("\nCas du passage de test du 29 octobre :")
CAS_OCT = [
    (False, fiche("Alternance : Appui a la gestion des contrats d'alternance F/H (2026-184204)",
                  "Enedis", "Nantes", "Master ressources humaines, suivi administratif et qualite.")),
    (False, fiche("Apprenti Ambulancier F/H", "Keolis Sante", "Nantes",
                  "Formation au diplome d'Etat, securite et qualite des transports.")),
    (False, fiche("Alternance ingenieur QSE", "Keolis", "Saint-Philbert-de-Grand-Lieu",
                  "Ecole d'ingenieur, sante securite.")),
]
for attendu, f in CAS_OCT:
    g, r = veille.verifier(f)
    juste = (g is not None) == attendu
    print("%-4s %-52s -> %s" % ("OK" if juste else "RATE", f["titre"][:52],
          ("retenue %s/%s" % (g, r)) if g else "ecartee : " + str(r)))

print("\nEmpreintes de doublons :")
CAS_SIG = [
    (True,  "Alternance : Appui a la gestion des contrats d'alternance F/H (2026-184204)",
            "Appui a la gestion des contrats d'alternance F/H"),
    (True,  "Alternant controleur de gestion h/f - Nantes", "Alternant controleur de gestion H/F"),
    (False, "Alternance Master 1 QSE", "Alternance Master 2 QSE"),
    (False, "Chef de projet - Eolien", "Chef de projet - Solaire"),
]
for attendu, a, b in CAS_SIG:
    pareil = veille.signature({"titre": a}, "EDF") == veille.signature({"titre": b}, "EDF")
    print("%-4s %-40s / %-34s -> %s" % ("OK" if pareil == attendu else "RATE", a[:40], b[:34],
          "meme offre" if pareil else "offres distinctes"))

# --- robots.txt : HelloWork refuse l'agent Python-urllib, pas le notre ----
print("\nLecture de robots.txt :")
import urllib.robotparser
rp = urllib.robotparser.RobotFileParser()
rp.parse(["User-Agent: *", "Disallow: /*?", "Disallow: /fr-fr/candidat/", "",
          "User-Agent: Python-urllib", "User-Agent: Wget", "Disallow: /"])
UA = veille.ENTETES["User-Agent"]
CAS_ROBOTS = [
    (True,  "/fr-fr/alternance/ville_nantes-44000.html"),
    (True,  "/fr-fr/entreprises/equans-1338/ville_nantes-44000.html"),
    (False, "/fr-fr/candidat/compte.html"),
]
for attendu, chemin in CAS_ROBOTS:
    r = rp.can_fetch(UA, "https://www.hellowork.com" + chemin)
    print("%-4s %-56s -> %s" % ("OK" if r == attendu else "RATE", chemin, "autorise" if r else "interdit"))

print("\nTitres HelloWork de repli :")
brut = "Offre Emploi Alternance Ingénieur Travaux Télécom Saint-Herblain (44) - Recrutement par Axians | HelloWork"
t = veille.nettoyer_titre(brut)
print("%-4s %s" % ("OK" if "recrutement" not in veille.sans_accents(t) else "RATE", t))

# --- API : reponses simulees, pour tester la lecture sans cle --------------
print("\nLecture des API (reponses simulees) :")

class Reponse:
    def __init__(self, code, donnees):
        self.status_code, self._d = code, donnees
    def json(self):
        return self._d

HIER = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%dT08:00:00.000Z")
LBA = {"jobs": [
    {"identifier": {"id": "6721abc", "partner_label": "La bonne alternance", "partner_job_id": "x"},
     "workplace": {"name": "ENEDIS", "brand": None, "legal_name": "ENEDIS",
                   "location": {"address": "12 rue X 44000 Nantes"}},
     "apply": {"url": "https://labonnealternance.apprentissage.beta.gouv.fr/emploi/6721abc"},
     "contract": {"type": ["Apprentissage"]},
     "offer": {"title": "Alternance ingenieur poste source H/F", "publication": {"creation": HIER},
               "description": "<p>Ecole d'ingenieur, etudes de raccordement HTA.</p>"}},
    {"identifier": {"id": None, "partner_label": "Hellowork", "partner_job_id": "84/65"},
     "workplace": {"name": "Boulangerie Dupont", "location": {"address": "Reze"}},
     "apply": {"url": "https://exemple.test/2"}, "contract": {"type": ["Apprentissage"]},
     "offer": {"title": "Apprenti vendeur", "publication": {"creation": HIER}, "description": "CAP"}},
], "recruiters": [], "warnings": []}

FT = {"resultats": [
    {"id": "190XYZK", "intitule": "Alternant(e) chef de projet efficacite energetique",
     "description": "Master 2 energie, audit energetique des sites.",
     "dateCreation": HIER, "lieuTravail": {"libelle": "44 - SAINT HERBLAIN", "codePostal": "44800"},
     "entreprise": {"nom": "DALKIA"}, "natureContrat": "Contrat apprentissage",
     "typeContratLibelle": "Contrat a duree determinee - 24 Mois",
     "origineOffre": {"urlOrigine": "https://candidat.francetravail.fr/offres/recherche/detail/190XYZK"}},
]}

vrai_get, vrai_post, vrai_delai = veille.requests.get, veille.requests.post, veille.DELAI_ENTRE_REQUETES
veille.DELAI_ENTRE_REQUETES = 0
def faux_get(url, **kw):
    if "apprentissage.beta" in url:
        return Reponse(200, LBA)
    nature = kw["params"]["natureContrat"]
    return Reponse(200, FT) if nature == "E2" else Reponse(204, None)
veille.requests.get = faux_get
veille.requests.post = lambda url, **kw: Reponse(200, {"access_token": "jeton"})
try:
    lus = veille.offres_lba("cle") + veille.offres_france_travail("id", "secret")
finally:
    veille.requests.get, veille.requests.post = vrai_get, vrai_post
    veille.DELAI_ENTRE_REQUETES = vrai_delai

CAS_API = [  # (reference attendue, retenue attendue, famille attendue)
    ("6721abc", True, "technique"),
    ("Hellowork:84_65", False, None),
    ("190XYZK", True, "projet"),
]
for (ref_att, attendu, famille), (ref, f) in zip(CAS_API, lus):
    g, r = veille.verifier(f)
    juste = ref == ref_att and (g is not None) == attendu and (not attendu or r == famille)
    print("%-4s %-16s %-48s -> %s" % ("OK" if juste else "RATE", ref, f["titre"][:48],
          ("retenue %s/%s" % (g, r)) if g else "ecartee : " + str(r)))
print("%-4s %d offres lues sur 3 attendues" % ("OK" if len(lus) == 3 else "RATE", len(lus)))

print("\nSecrets colles avec des espaces :")
import os
for brut, attendu in [("abc123\n", "abc123"), ("  abc123 \r\n", "abc123"), ("Bearer abc123", "abc123"), ("", "")]:
    os.environ["SECRET_ESSAI"] = brut
    r = veille.secret("SECRET_ESSAI")
    print("%-4s %-22r -> %r" % ("OK" if r == attendu else "RATE", brut, r))
del os.environ["SECRET_ESSAI"]

print("\nRaisons sociales des groupes :")
for nom, attendu in [("ELECTRICITE DE FRANCE", "EDF"), ("GAZ RESEAU DISTRIBUTION FRANCE", "GRDF"),
                     ("RESEAU DE TRANSPORT D'ELECTRICITE", "RTE"), ("DCNS - BU PROPULSION", "Naval Group"),
                     ("SPIE BATIGNOLLES PAYSAGE", None), ("IDEX ENERGIES", "Idex")]:
    g = veille.trouver_groupe({"employeur_declare": nom, "titre": "Alternance", "description": ""})
    print("%-4s %-36s -> %s" % ("OK" if g == attendu else "RATE", nom, g or "hors perimetre"))

print("\nMail et resume des missions :")
r = veille.resume("mot " * 100)
print("%-4s resume coupe au mot (%d car.) -> ...%s" % ("OK" if len(r) <= 281 and r.endswith("mot…") else "RATE", len(r), r[-12:].encode("ascii", "replace").decode()))
print("%-4s texte court intact" % ("OK" if veille.resume("Audit energetique.") == "Audit energetique." else "RATE"))
o = {"id": "lba-6ac", "titre": "R&D <ingenieur>", "employeur": "EDF", "commune": "Nantes", "publiee": "2026-10-28",
     "niveau": "ingenieur", "missions": "a & b", "lien": "https://x.test/?a=1&b=2", "famille": "technique"}
o["groupe"] = "EDF"
STATS = {"ouvertes": 1, "reportees": 0, "pages": 3, "sources": {"La bonne alternance": 80, "Jobijoba": 1}}
SUIVI = "https://exemple.github.io/veille/"
_, texte, html_mail = veille.rediger([o], [], STATS, SUIVI, {}, "2027-01-04")
print("%-4s HTML echappe" % ("OK" if "R&amp;D &lt;ingenieur&gt;" in html_mail and "<ingenieur>" not in html_mail else "RATE"))
print("%-4s lien vers la carte du suivi" % ("OK" if "https://exemple.github.io/veille/#offre-lba-6ac" in texte else "RATE"))

# --- boite des alertes : mails simules, sans reseau ------------------------
print("\nAlertes mail (mails simules) :")
import re
from email.message import EmailMessage as _Mail

def mail_alerte(expediteur, sujet, html):
    m = _Mail()
    m["From"], m["Subject"] = expediteur, sujet
    m["Date"] = datetime.now().strftime("%a, %d %b %Y 08:00:00 +0100")
    m.set_content("version texte")
    m.add_alternative(html, subtype="html")
    return m

ALERTE_EDF = mail_alerte("EDF Recrute <alertes@edf.fr>", "Votre alerte : alternance Nantes", """
<html><body><p>Bonjour, 2 nouvelles offres correspondent a votre alerte alternance.</p>
<a href="https://www.edf.fr/edf-recrute/offre/123">Alternant ingenieur poste source HTB H/F</a>
<p>Enedis - Nantes (44) - Ecole d'ingenieur, etudes de raccordement HTA</p>
<a href="https://www.edf.fr/edf-recrute/offre/124">Alternant assistant RH H/F</a>
<p>EDF - Saint-Herblain (44)</p>
<a href="https://www.edf.fr/edf-recrute/offre/123">Voir l'offre</a>
<a href="https://www.edf.fr/edf-recrute/alertes">Gerer mes alertes</a>
<a href="https://www.edf.fr/unsubscribe?u=1">Se desabonner</a>
<a href="https://www.facebook.com/edf">Facebook EDF</a>
</body></html>""")

liens = veille.liens_du_mail(ALERTE_EDF)
print("%-4s %d liens d'offres gardes sur 6 (attendu 2)" % ("OK" if len(liens) == 2 else "RATE", len(liens)))

texte_mail = "Votre alerte : alternance Nantes " + veille._texte_html(veille._parties(ALERTE_EDF)[0])
date_mail = veille._date_mail(ALERTE_EDF)
CAS_ALERTE = [(True, "technique"), (False, None)]
for (attendu, famille), (url, titre, contexte) in zip(CAS_ALERTE, liens):
    f = veille.fiche_alerte(url, titre, contexte, "EDF Recrute <alertes@edf.fr>", date_mail, texte_mail)
    g, r = veille.verifier(f)
    juste = (g is not None) == attendu and (not attendu or r == famille)
    print("%-4s %-44s -> %s" % ("OK" if juste else "RATE", titre[:44],
          ("retenue %s/%s" % (g, r)) if g else "ecartee : " + str(r)))

# ville absente du mail : celle de l'alerte ; ville citee : elle fait foi
f = veille.fiche_alerte("https://x.test/1", "Alternance ingenieur QSE", "SNCF Reseau, Saint-Nazaire",
                        "SNCF", date_mail, "alternance")
print("%-4s ville citee dans le mail -> %s" % ("OK" if "trop loin" in str(veille.verifier(f)[1]) else "RATE",
                                                veille.verifier(f)[1]))
f = veille.fiche_alerte("https://x.test/2", "Alternance ingenieur QSE", "SNCF Reseau", "SNCF", date_mail, "alternance")
print("%-4s pas de ville -> %s" % ("OK" if f["commune"] == "Nantes (zone de l'alerte)" else "RATE", f["commune"]))

# texte brut seul : l'intitule est la ligne au-dessus du lien
brut = _Mail()
brut["From"], brut["Subject"], brut["Date"] = "Veolia <jobs@veolia.com>", "Alerte alternance", "Thu, 12 Nov 2026 08:00:00 +0100"
brut.set_content("Nouvelles offres :\n\nAlternant ingenieur methodes maintenance\nhttps://jobs.veolia.com/offre/9\nNantes\n\nSe desabonner\nhttps://jobs.veolia.com/unsubscribe\n")
lb = veille.liens_du_mail(brut)
print("%-4s mail en texte brut -> %s" % ("OK" if len(lb) == 1 and lb[0][1].startswith("Alternant ingenieur") else "RATE",
                                          lb[0][1] if lb else "aucun lien"))

# lecture IMAP simulee : lecture seule, et rien n'est marque lu
class FausseBoite:
    ordres = []
    def __init__(self, *a, **k): pass
    def login(self, u, p): FausseBoite.ordres.append(("login", p))
    def select(self, boite, readonly=False): FausseBoite.ordres.append(("select", readonly))
    def search(self, *a): FausseBoite.ordres.append(("search",) + a); return "OK", [b"1"]
    def fetch(self, num, quoi): FausseBoite.ordres.append(("fetch", quoi)); return "OK", [(b"1", ALERTE_EDF.as_bytes())]
    def logout(self): pass

vrai_imap, vrai_tel = veille.imaplib.IMAP4_SSL, veille.telecharger
veille.imaplib.IMAP4_SSL, veille.telecharger = FausseBoite, lambda url: None
try:
    lues = veille.offres_alertes("alertes@exemple.test", "abcd efgh ijkl mnop", {})
    deja_vues = {"MAIL|" + lues[0][0]: {}}
    relues = veille.offres_alertes("alertes@exemple.test", "abcd efgh ijkl mnop", deja_vues)
finally:
    veille.imaplib.IMAP4_SSL, veille.telecharger = vrai_imap, vrai_tel
o = FausseBoite.ordres
print("%-4s mot de passe sans espaces, boite en lecture seule, BODY.PEEK" % (
      "OK" if ("login", "abcdefghijklmnop") in o and ("select", True) in o
      and all(x[1] == "(BODY.PEEK[])" for x in o if x[0] == "fetch") else "RATE"))
print("%-4s SINCE en anglais quelle que soit la langue du systeme -> %s" % (
      "OK" if re.match(r"\d\d-[A-Z][a-z]{2}-\d{4}$", [x for x in o if x[0] == "search"][0][3]) else "RATE",
      [x for x in o if x[0] == "search"][0][3]))
print("%-4s %d offres lues, puis %d apres memorisation (attendu 2 puis 1)" % (
      "OK" if len(lues) == 2 and len(relues) == 1 else "RATE", len(lues), len(relues)))

# --- sources en panne ------------------------------------------------------
print("\nSources en panne :")
objet_p, _, _ = veille.rediger([], [], STATS, "", dict.fromkeys(veille.NOMS_SITES.values(), "aucune annonce lue"), "2027-01-04")
print("%-4s deux grands sites muets -> %s" % ("OK" if objet_p.endswith(": sources principales en panne") else "RATE", objet_p))
objet_p, texte_p, html_p = veille.rediger([], [], STATS, "", {"HelloWork": "aucune annonce lue"}, "2027-01-04")
print("%-4s un seul site en panne -> %s" % ("OK" if objet_p.endswith(": rien de neuf") and "Sans réponse aujourd'hui : HelloWork" in texte_p else "RATE", objet_p))
print("%-4s panne citee dans les sources" % (
      "OK" if "Sans réponse : HelloWork (aucune annonce lue)" in texte_p and "HelloWork" in html_p else "RATE"))

# --- correctifs alertes ----------------------------------------------------
print("\nCorrectifs alertes :")
NAV = _Mail()
NAV["From"], NAV["Subject"], NAV["Date"] = "RH <rh@exemple.test>", "Bienvenue", "Thu, 12 Nov 2026 08:00:00 +0100"
NAV.set_content("x")
NAV.add_alternative("""<html><body>
<a href="https://carrieres.exemple.test/a">Trouver mon futur emploi</a>
<a href="https://carrieres.exemple.test/b">Acceder a l'espace emploi &amp; carriere Veolia</a>
<a href="https://carrieres.exemple.test/c">Site NAVAL GROUP Recrutement externe</a>
<a href="https://carrieres.exemple.test/d">Autre site</a>
<a href="https://carrieres.exemple.test/e">Alternant ingenieur poste source HTB H/F</a>
<a href="https://jobs.engie.com/f">Planning Engineer Job Details</a>
</body></html>""", subtype="html")
titres_nav = [t for _, t, _ in veille.liens_du_mail(NAV)]
print("%-4s liens de navigation ecartes, vrai intitule garde -> %s" % (
      "OK" if titres_nav[:1] == ["Alternant ingenieur poste source HTB H/F"] and len(titres_nav) == 2 else "RATE",
      titres_nav))
print("%-4s suffixe Job Details retire -> %s" % (
      "OK" if titres_nav[-1:] == ["Planning Engineer"] else "RATE", titres_nav[-1:]))

SUJET_GRDF = "Nouvelles offres d'emploi publiees par jobs.engie.com/grdf"
f = veille.fiche_alerte("https://jobs.engie.com/g", "ALTERNANCE - Ingenieur reseau gaz (H/F)", "",
                        "jobs.engie@noreply55.jobs2web.com", date_mail, "alternance " + SUJET_GRDF, SUJET_GRDF)
print("%-4s alerte GRDF classee GRDF -> %s" % ("OK" if veille.trouver_groupe(f) == "GRDF" else "RATE",
                                                veille.trouver_groupe(f)))
f = veille.fiche_alerte("https://jobs.engie.com/h", "ALTERNANCE - Ingenieur projets (H/F)", "Engie Solutions, Nantes",
                        "jobs.engie@noreply55.jobs2web.com", date_mail, "alternance",
                        "Nouvelles offres d'emploi publiees par jobs.engie.com")
print("%-4s alerte Engie Solutions classee Engie -> %s" % ("OK" if veille.trouver_groupe(f) == "Engie" else "RATE",
                                                            veille.trouver_groupe(f)))

f = veille.fiche_alerte("https://x.test/3", "Alternance ingenieur QSE", "Nantes", "EDF <alertes@exemple.test>",
                        date_mail, "alternance", "Alerte alternance Nantes")
tag, suite = veille.trace_source("MAIL", f)
ligne = "  ecartee %s : %s%s" % (tag, f["titre"], suite)
print("%-4s ligne de journal MAIL avec origine, sans l'adresse -> %s" % (
      "OK" if "[MAIL]" in ligne and "exemple.test" in ligne and "Alerte alternance" in ligne
      and "alertes@exemple.test" not in ligne else "RATE", ligne))

# --- audit des faux negatifs du 13 novembre ---------------------------------
print("\nAudit des faux negatifs :")
auj = datetime.now()
passe = (auj - timedelta(days=3))
futur = (auj + timedelta(days=40))
MOIS_FR = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout",
           "septembre", "octobre", "novembre", "decembre"]
def mois_fr(d): return "%d %s" % (d.day, MOIS_FR[d.month - 1])
CAS_DATE2 = [
    ("Publiee le " + mois_fr(passe), passe.strftime("%Y-%m-%d")),
    ("Publiée le " + mois_fr(futur), futur.replace(year=futur.year - 1).strftime("%Y-%m-%d")),
    ("Debut du contrat le " + mois_fr(passe), ""),
    ("Postule des aujourd'hui. Publiee le " + mois_fr(futur), futur.replace(year=futur.year - 1).strftime("%Y-%m-%d")),
    ("Aujourd'hui leader. Publiee le 17/05/2026", "2026-05-17"),
    ("Publiee aujourd'hui", auj.strftime("%Y-%m-%d")),
]
for texte, attendu in CAS_DATE2:
    r = veille.date_dans_texte(texte)
    print("%-4s %-40s -> %s" % ("OK" if r == attendu else "RATE", texte.encode("ascii", "replace").decode(), r or "aucune"))

# Jobijoba declare « Stage » comme employeur d'une offre Veolia
jp = {"@context": "https://schema.org", "@type": "JobPosting",
      "title": "Alternance : Chef de Projet - Support Outils Direction Technique",
      "hiringOrganization": {"@type": "Organization", "name": "Stage"},
      "jobLocation": {"@type": "Place", "address": {"@type": "PostalAddress", "addressLocality": "Nantes",
                      "postalCode": "44000"}},
      "datePosted": IL_Y_A_3_JOURS, "employmentType": "Alternance",
      "description": "<p>Veolia Recyclage et Valorisation recrute en alternance, cycle ingenieur, chef de projet.</p>"}
f = veille.analyser_fiche("<html><script type=\"application/ld+json\">%s</script></html>" % json.dumps(jp), "https://x.test/stage")
g, r = veille.verifier(f)
print("%-4s employeur declare Stage -> %s" % ("OK" if g == "Veolia" and f["employeur_declare"] == "" else "RATE",
      ("retenue %s/%s" % (g, r)) if g else "ecartee : " + str(r)))

# --- mail du 14 novembre : stage retenu, HTML brut, lien de suivi ----------
print("\nCorrectifs du 14 novembre :")

# 1. l'identite de la boite ne compte pas pour le contrat
ADR = "ma.boite.alternance@exemple.test"
print("%-4s identite retiree du sujet -> %r" % (
    "OK" if "alternance" not in veille.sans_identite("Ma.Boite.Alternance : votre nouvelle alerte", ADR).lower() else "RATE",
    veille.sans_identite("Ma.Boite.Alternance : votre nouvelle alerte", ADR).strip()))
print("%-4s mot alternance du texte conserve" % (
    "OK" if "alternance" in veille.sans_identite("Offres alternance Nantes, ma.boite.alternance", ADR) else "RATE"))

# 2. stage refuse dans l'intitule, « stage ou alternance » conserve
for titre, attendu in [("Stagiaire Ingenieur d'Etudes CVC (F/H)", True), ("Stage TFE Ingenieur travaux", True),
                       ("Stage ou alternance ingenieur methodes maintenance", False),
                       ("Alternant ingenieur methodes maintenance", False)]:
    f = fiche(titre, "SPIE Industrie", "Nantes", "Cycle ingenieur, methodes et maintenance industrielle.")
    g, r = veille.verifier(f)
    ecarte_stage = g is None and "stage" in str(r).lower() or g is None and "stagiaire" in str(r).lower()
    print("%-4s %-52s -> %s" % ("OK" if ecarte_stage == attendu else "RATE", titre[:52],
          ("retenue %s/%s" % (g, r)) if g else "ecartee : " + str(r)))

# le mail Bouygues : sujet avec le nom de la boite, aucun mot alternance dans le corps
m = mail_alerte("Bouygues Talent <noreply@talent.bouygues.com>", "Ma.Boite.Alternance : votre nouvelle alerte emploi",
                """<html><body><p>Bonjour, voici vos nouvelles offres.</p>
<a href="https://emploi.bouygues.test/offre/1">Stagiaire Ingenieur d'Etudes CVC (F/H)</a><p>Bouygues, Nantes (44)</p>
<a href="https://emploi.bouygues.test/offre/2">Ingenieur d'etudes CVC en contrat d'apprentissage (F/H)</a><p>Bouygues, Nantes (44)</p>
</body></html>""")
sujet_b = veille.sans_identite(veille._entete(m["Subject"]), ADR)
texte_b = veille.sans_identite(sujet_b + " " + veille._texte_html(veille._parties(m)[0]), ADR)
resultats = []
for url, titre, contexte in veille.liens_du_mail(m):
    fb = veille.fiche_alerte(url, titre, contexte, "Bouygues Talent <noreply@talent.bouygues.com>",
                             veille._date_mail(m), texte_b, sujet_b)
    resultats.append(veille.verifier(fb))
print("%-4s mail Bouygues : le stage est ecarte -> %s" % ("OK" if resultats[0][0] is None else "RATE", resultats[0][1]))
print("%-4s mail Bouygues : l'apprentissage est retenu -> %s" % (
    "OK" if resultats[1][0] == "Bouygues" else "RATE", resultats[1]))

# 3. HTML echappe dans une description
joli = veille.texte_brut("&lt;p style=&quot;margin: 0px;&quot;&gt;&lt;span&gt;Ingenieur &amp;amp; chef de projet&lt;/span&gt;&lt;/p&gt;")
print("%-4s HTML echappe nettoye -> %r" % ("OK" if "<" not in joli and "&lt;" not in joli and "chef de projet" in joli else "RATE", joli))
print("%-4s resume sans balises" % ("OK" if "<" not in veille.resume("&lt;p&gt;" + "mot " * 100 + "&lt;/p&gt;") else "RATE"))
jp2 = {"@context": "https://schema.org", "@type": "JobPosting", "title": "Alternance ingenieur QSE",
       "hiringOrganization": {"@type": "Organization", "name": "Veolia"}, "datePosted": IL_Y_A_3_JOURS,
       "description": "&lt;p style=&quot;margin: 0px;&quot;&gt;Missions QSE&lt;/p&gt;"}
fj = veille.analyser_fiche("<html><script type=\"application/ld+json\">%s</script></html>" % json.dumps(jp2), "https://x.test/q")
print("%-4s description JobPosting echappee nettoyee -> %r" % (
    "OK" if "<" not in fj["description"] and "&lt;" not in fj["description"] else "RATE", fj["description"]))

# 4. liens de suivi
LIEN = "https://u50163696.ct.sendgrid.net/ls/click?upn=u001.ABCDEF-2Fxyz"
print("%-4s lien SendGrid reconnu comme lien de suivi" % ("OK" if veille.est_lien_suivi(LIEN) else "RATE"))
print("%-4s lien d'offre direct non suivi" % ("OK" if not veille.est_lien_suivi("https://www.edf.fr/edf-recrute/offre/123") else "RATE"))
p = veille.nettoyer_params("https://talent.bouygues.test/job/5?jobId=77&utm_source=mail&email=a%40b.fr&token=zz#x")
print("%-4s parametres de suivi retires, jobId garde -> %s" % ("OK" if p == "https://talent.bouygues.test/job/5?jobId=77" else "RATE", p))

class Redir:
    def __init__(self, final): self.url = final
    def close(self): pass
vrai_get, vrai_delai = veille.requests.get, veille.DELAI_ENTRE_REQUETES
veille.DELAI_ENTRE_REQUETES = 0
try:
    veille.requests.get = lambda u, **k: Redir("https://talent.bouygues.test/job/5?jobId=77&utm_medium=email")
    ok_ = veille.resoudre_lien(LIEN)
    veille.requests.get = lambda u, **k: Redir(LIEN)
    reste = veille.resoudre_lien(LIEN)
    def boum(u, **k): raise OSError("hors ligne")
    veille.requests.get = boum
    panne = veille.resoudre_lien(LIEN)
finally:
    veille.requests.get, veille.DELAI_ENTRE_REQUETES = vrai_get, vrai_delai
print("%-4s redirection resolue, adresse propre -> %s" % ("OK" if ok_ == "https://talent.bouygues.test/job/5?jobId=77" else "RATE", ok_))
print("%-4s redirection sans fin -> lien vide" % ("OK" if reste == "" else "RATE"))
print("%-4s requete en echec -> lien vide" % ("OK" if panne == "" else "RATE"))

# boite simulee avec un lien de suivi : resolu, ou offre ecartee sans publier le lien
MAIL_SUIVI = mail_alerte("Bouygues Talent <noreply@talent.bouygues.com>", "Votre alerte emploi",
                         "<html><body><p>Offres en alternance.</p><a href=\"%s\">Alternant ingenieur poste source HTB H/F</a>"
                         "<p>Enedis, Nantes (44)</p></body></html>" % LIEN)
class BoiteSuivi(FausseBoite):
    def fetch(self, num, quoi): return "OK", [(b"1", MAIL_SUIVI.as_bytes())]
vrai_imap, vrai_tel, vrai_get, vrai_delai = veille.imaplib.IMAP4_SSL, veille.telecharger, veille.requests.get, veille.DELAI_ENTRE_REQUETES
veille.imaplib.IMAP4_SSL, veille.telecharger, veille.DELAI_ENTRE_REQUETES = BoiteSuivi, (lambda u: None), 0
try:
    veille.requests.get = lambda u, **k: Redir("https://talent.bouygues.test/job/9?utm_source=x")
    resolue = veille.offres_alertes("alertes@exemple.test", "abcd efgh ijkl mnop", {})
    veille.requests.get = boum
    echouee = veille.offres_alertes("alertes@exemple.test", "abcd efgh ijkl mnop", {})
finally:
    veille.imaplib.IMAP4_SSL, veille.telecharger, veille.requests.get, veille.DELAI_ENTRE_REQUETES = vrai_imap, vrai_tel, vrai_get, vrai_delai
print("%-4s lien de suivi resolu : adresse finale dans la fiche -> %s" % (
    "OK" if resolue[0][1]["url"] == "https://talent.bouygues.test/job/9" else "RATE", resolue[0][1]["url"]))
g, r = veille.verifier(echouee[0][1])
print("%-4s redirection en echec : offre ecartee, aucun lien publie -> %s | url=%r" % (
    "OK" if g is None and r == "lien de suivi non resolu" and echouee[0][1]["url"] == "" else "RATE", r, echouee[0][1]["url"]))

# --- quatre groupes ajoutes en novembre 2026 --------------------------------
print("\nGroupes ajoutes :")
CAS_AJOUT = [
    (True,  "Idex",          fiche("Alternance ingenieur efficacite energetique reseau de chaleur H/F", "IDEX ENERGIES",
                                   "Nantes", "Cycle ingenieur, audit energetique et pilotage des reseaux de chaleur.")),
    (True,  "Saunier Duval", fiche("Alternant ingenieur methodes industrialisation H/F", "Saunier Duval Eau Chaude Chauffage",
                                   "Nantes", "Ecole d'ingenieur, methodes et industrialisation des pompes a chaleur.")),
    (True,  "ArcelorMittal", fiche("Alternance ingenieur maintenance fiabilite H/F", "ArcelorMittal France",
                                   "Indre", "Cycle ingenieur, maintenance industrielle du site de Basse-Indre.")),
    (True,  "GE Vernova",    fiche("Alternance ingenieur electrique eolien en mer H/F", "GE Vernova",
                                   "Nantes", "Ecole d'ingenieur, etudes de raccordement HTA des eoliennes.")),
    (True,  "Autre employeur", fiche("Alternance ingenieur maintenance H/F", "Index Medical", "Nantes",
                                   "Ecole d'ingenieur, maintenance industrielle.")),
    (False, None,            fiche("Alternance ingenieur electrique eolien H/F", "GE Vernova", "Saint-Nazaire",
                                   "Ecole d'ingenieur, etudes electriques.")),
]
for attendu, groupe_att, f in CAS_AJOUT:
    g, r = veille.verifier(f)
    juste = (g is not None) == attendu and (not attendu or g == groupe_att)
    print("%-4s %-30s %-48s -> %s" % ("OK" if juste else "RATE", f["employeur_declare"][:30], f["titre"][:48],
          ("retenue %s/%s" % (g, r)) if g else "ecartee : " + str(r)))

# --- 3 decembre : CDI Idex retenu via La bonne alternance, jours sautes -----
print("\nCorrectifs du 3 decembre :")
LBA2 = {"jobs": [
    {"identifier": {"id": "idex1", "partner_label": "RH Alternance", "partner_job_id": "x"},
     "workplace": {"name": "IDEX ENERGIES", "location": {"address": "Rue des Pays de la Loire 44300 Nantes"}},
     "apply": {"url": "https://www.aplitrak.test/?adid=abc"}, "contract": {"type": ["Apprentissage"]},
     "offer": {"title": "Responsable Automatisation F/H", "publication": {"creation": HIER},
               "description": "<p>Premier groupe independant de services a l'energie. Bac+5, automatismes et GTB.</p>"}},
    {"identifier": {"id": "idex2", "partner_label": "Hellowork", "partner_job_id": "y"},
     "workplace": {"name": "IDEX ENERGIES", "location": {"address": "44300 Nantes"}},
     "apply": {"url": "https://x.test/2"}, "contract": {"type": ["Apprentissage"]},
     "offer": {"title": "Ingenieur automatisme GTB H/F", "publication": {"creation": HIER},
               "description": "Contrat en alternance de 24 mois, ecole d'ingenieur, automatismes et GTB."}},
    {"identifier": {"id": "lba3", "partner_label": "La bonne alternance", "partner_job_id": "z"},
     "workplace": {"name": "ENEDIS", "location": {"address": "44000 Nantes"}},
     "apply": {"url": "https://x.test/3"}, "contract": {"type": ["Apprentissage"]},
     "offer": {"title": "Ingenieur poste source H/F", "publication": {"creation": HIER},
               "description": "Ecole d'ingenieur, raccordement HTA."}},
]}
vrai_get, vrai_delai = veille.requests.get, veille.DELAI_ENTRE_REQUETES
veille.DELAI_ENTRE_REQUETES = 0
veille.requests.get = lambda url, **kw: Reponse(200, LBA2)
try:
    lus2 = dict(veille.offres_lba("cle"))
finally:
    veille.requests.get, veille.DELAI_ENTRE_REQUETES = vrai_get, vrai_delai
for ref, attendu, raison in [("idex1", False, "CDI d'un partenaire, aucun mot d'alternance"),
                             ("idex2", True, "partenaire, mais le texte parle d'alternance"),
                             ("lba3", True, "depose sur La bonne alternance")]:
    g, r = veille.verifier(lus2[ref])
    print("%-4s %-46s -> %s" % ("OK" if (g is not None) == attendu else "RATE", raison,
          ("retenue %s/%s" % (g, r)) if g else "ecartee : " + str(r)))
print("%-4s origine notee -> %s" % ("OK" if lus2["idex1"].get("origine") == "via RH Alternance" else "RATE",
                                     lus2["idex1"].get("origine")))

# rattrapage : un jour entier sans passage
CAS_RATTRAPAGE = [
    ("2 dec 3h, dernier passage le 30/11", utc((2, 12), 2),  "2026-11-30", False),
    ("3 dec 3h, dernier passage le 30/11", utc((3, 12), 2),  "2026-11-30", True),
    ("2 dec 3h, dernier passage le 1/12",  utc((2, 12), 2),  "2026-12-01", False),
    ("2 dec 9h, deja passe en rattrapage", utc((2, 12), 8),  "2026-12-02", False),
    ("premier passage, 6h",                utc((2, 12), 5),  "",           False),
]
for nom, instant, dernier, attendu in CAS_RATTRAPAGE:
    ok, motif = veille.heure_de_passer({"dernier_passage": dernier}, instant)
    print("%-4s %-36s -> %s" % ("OK" if ok == attendu else "RATE", nom, "passe" if ok else "attend : " + motif))

print("\nJour du recap enregistre :")
for nom, instant, attendu in [("passage de 7h37",                  utc((4, 1), 6, 37),  "2026-01-04"),
                              ("parti a 23h55, fini apres minuit", utc((4, 1), 22, 55), "2026-01-04"),
                              ("a la main a 0h30",                 utc((3, 1), 23, 30), "2026-01-03")]:
    j = veille.jour_du_recap(instant.astimezone(veille.PARIS))
    print("%-4s %-34s -> %s" % ("OK" if j == attendu else "RATE", nom, j))

print("\nIntitules des alertes :")
for t, attendu in [("Ingénieur électricité en alternance", True), ("Alternance ingénieur management de projet", True),
                   ("Cliquez ici pour voir", False), ("Gérer mes alertes", False), ("Manage your alerts", False),
                   ("Manage job alerts", False)]:
    r = veille._lien_offre("https://x.test/job/1", t)
    print("%-4s %-42s -> %s" % ("OK" if r == attendu else "RATE", t, r))

print("\nBoutons des alertes :")
def titres(corps):
    m = veille.email.message.EmailMessage()
    m.set_content(corps, subtype="html")
    return [t for _, t, _ in veille.liens_du_mail(m)]
BOUTON = '<a href="https://suez.test/job/%d">Afficher le poste</a>'
for nom, corps, attendu in [
        ("intitule au-dessus", "<p>Bonjour Prenom, tes alternances</p><table><tr><td>Alternance Ing&eacute;nieur travaux</td></tr>"
                               "<tr><td>Nantes, France</td></tr><tr><td>" + BOUTON % 1 + "</td></tr>"
                               "<tr><td>Alternance HSE</td></tr><tr><td>" + BOUTON % 2 + "</td></tr></table>",
         ["Alternance Ingénieur travaux", "Alternance HSE"]),
        ("intitule sans alternance", "<p>Prenom NOM, vos offres en alternance a Nantes</p><p>Charge de projets H/F</p>" + BOUTON % 4,
         ["Charge de projets H/F"]),
        ("salutation jamais reprise", "<p>Bonjour Prenom, tes alternances</p>" + BOUTON % 3, ["Afficher le poste"]),
        ("salutation sans bonjour", "<p>Prenom NOM, vos offres en alternance a Nantes</p>" + BOUTON % 5, ["Afficher le poste"]),
        ("formule en anglais", "<p>Dear Prenom NOM, new jobs match your alternance</p>" + BOUTON % 6, ["Afficher le poste"]),
        ("profil du lecteur", "<p>Prenom NOM, eleve ingenieur</p>" + BOUTON % 7, ["Afficher le poste"])]:
    r = titres(corps)
    print("%-4s %-26s -> %s" % ("OK" if r == attendu else "RATE", nom, r))

# --- recap quotidien de 8h -------------------------------------------------
print("\nMode de lancement :")
CAS_MODE = [
    ("cron GitHub",                   {"GITHUB_EVENT_NAME": "schedule"},                                     True),
    ("tache Claude (planifie=true)",  {"GITHUB_EVENT_NAME": "workflow_dispatch", "VEILLE_PLANIFIE": "true"},  True),
    ("Run workflow a la main",        {"GITHUB_EVENT_NAME": "workflow_dispatch", "VEILLE_PLANIFIE": "false"}, False),
    ("Run workflow, entree absente",  {"GITHUB_EVENT_NAME": "workflow_dispatch"},                            False),
    ("en local",                      {},                                                                    False),
]
for nom, env, attendu in CAS_MODE:
    r = veille.lancement_planifie(env)
    print("%-4s %-30s -> planifie=%s" % ("OK" if r == attendu else "RATE", nom, r))

print("\nAttente de 8h :")
CAS_ATTENTE = [
    ("hiver, collecte finie a 7h42", utc((15, 12), 6, 42), 18 * 60),
    ("ete, collecte finie a 7h42",   utc((15, 7), 5, 42),  18 * 60),
    ("collecte finie a 8h01",        utc((15, 12), 7, 1),  0),
    ("secours de l'apres-midi",      utc((15, 12), 14),    0),
    ("rattrapage a 3h du matin",     utc((15, 12), 2),     0),
]
for nom, instant, attendu in CAS_ATTENTE:
    r = veille.secondes_avant_envoi(instant)
    print("%-4s %-30s -> %d min" % ("OK" if r == attendu else "RATE", nom, r / 60))

print("\nSection « A regarder » (autres employeurs) :")
ECOLE = "Ecole d'ingenieur ou master."
CAS_AUTRES = [
    # (attendu, famille, fiche) : intitules lus dans veille.log fin 2026
    (True,  "energie",   fiche("Alternance Ingenieur Etudes Methanisation", "KEON", "Bouguenais", ECOLE)),
    (True,  "projet",    fiche("Alternance Charge d'Affaires Energie", "Delta Thermie", "Nantes", ECOLE)),
    (True,  "qse",       fiche("Apprenti Ingenieur Amelioration continue", "Mondelez", "Nantes", ECOLE)),
    (True,  "qse",       fiche("Alternant QSE TP H/F", "Spie Batignolles", "Nantes", "Master QSE.")),
    (False, None, fiche("Chef De Projet It H/F - Alternance", "CFA Sup de Vinci", "Nantes", "Bac+5.")),
    (False, None, fiche("Alternance Chef de projet digital", "Agence Ouest", "Nantes", "Bac+5.")),
    (False, None, fiche("Alternance Charge d'affaires energie", "Campus Energie", "Nantes", ECOLE)),
    (False, None, fiche("Ingenieur de Production F/H en alternance", "EXPERIS FRANCE", "Nantes", ECOLE)),
    (False, None, fiche("Alternance Charge d'affaires CVC", "Climatherm", "Nantes", "Preparation d'un BTS.")),
    (True,  "projet", fiche("Alternance Charge d'affaires CVC", "Climatherm", "Nantes", "De Bac +3 a Bac +5.")),
    (False, None, fiche("Alternance Charge d'affaires CVC", "Climatherm", "Nantes",
                        "De formation Bac +2, vous assistez l'ingenieur.")),
    (True,  "projet", fiche("Alternance Charge d'affaires CVC", "Climatherm", "Nantes", "Vous pr\u00e9parez une \u00e9cole d\u2019ing\u00e9nieurs.")),
    (False, None, fiche("Alternance Conducteur de travaux", "Fauche", "Nantes", "BTS ou DUT. Chantiers de 5000 m2 de bureaux.")),
    (False, None, fiche("Alternance Ingenieur Systemes et Reseaux", "Ouest Conseil", "Nantes", ECOLE)),
    (False, None, fiche("Ingenieur d'affaires CVC H/F", "Climatherm", "Nantes", contrat="",
                        description="Diplome d'ingenieur, premiere experience (stage ou alternance) reussie.")),
    (True,  "projet", fiche("Ingenieur d'affaires CVC H/F", "Climatherm", "Nantes", contrat="",
                            description="Contrat en alternance de 12 mois, diplome d'ingenieur.")),
    (False, None, fiche("Alternance Charge de missions", "Climatherm", "Nantes", "Bac+5, suivi de la maintenance.")),
    (False, None, fiche("Alternance ingenieur energie", "KEON", "Saint-Nazaire", ECOLE)),
    (False, None, fiche("Ingenieur energie H/F", "KEON", "Nantes", "Bac+5, CDI.", contrat="CDI")),
]
for attendu, famille, f in CAS_AUTRES:
    g, r = veille.verifier(f)
    juste = g == veille.AUTRE_EMPLOYEUR and r == famille if attendu else g is None
    print("%-4s %-46s -> %s" % ("OK" if juste else "RATE", f["titre"][:46],
          ("retenue %s/%s" % (g, r)) if g else "ecartee : " + str(r)))

for titre, desc, attendu in [("Alternance Ingenieur d'affaires SPIE Facilities H/F", ECOLE, "SPIE"),
                             ("Alternance ingenieur maintenance", "SPIE Facilities recrute. " + ECOLE, "SPIE")]:
    g, _ = veille.verifier(fiche(titre, "Meteojob", "Nantes", desc))
    print("%-4s relais Meteojob, employeur lu dans l'annonce -> %s" % ("OK" if g == attendu else "RATE", g))
g, r = veille.verifier(fiche("Alternance ingenieur maintenance", "SPIE", "Nantes", "Dans le but de suivre les sites."))
print("%-4s « dans le but de » n'est pas un BUT -> %s" % ("OK" if g == "SPIE" else "RATE", r))
def page_hw(titre, corps):
    return veille.analyser_fiche("<html><head><title>%s | HelloWork</title></head><body>Publiee il y a 2 jours. %s</body></html>"
                                 % (titre, corps), "https://x.test/hw")
f = page_hw("Offre d'Alternance Ingenieur Etudes Methanisation Bouguenais (44) - Recrutement par KEON", "Alternance Bac +5")
g, r = veille.verifier(f)
print("%-4s fiche HelloWork : recruteur et niveau lus -> %s/%s, %s" % (
      "OK" if (g, r) == (veille.AUTRE_EMPLOYEUR, "energie") and veille.nom_employeur(f) == "KEON" else "RATE", g, r, veille.nom_employeur(f)))
g, r = veille.verifier(page_hw("Offre Emploi Alternance Chef de Projet Energie Nantes (44) - Recrutement par Campus Academy", "Alternance Bac +5"))
print("%-4s fiche HelloWork d'une ecole -> %s" % ("OK" if g is None else "RATE", r))
for titre, desc, attendu in [
        ("Alternance Charge d'affaires CVC", "Diplome Bac +3/5 en genie climatique", True),
        ("Alternance Charge d'affaires CVC", "Formation Bac +3 \u00e0 +5", True),
        ("Alternance Charge d'affaires CVC", "Bac +2/3 \u00e0 5", True),
        ("Alternance Charge d'affaires energie Bac +3 a Bac +5", "", True),
        ("Alternance Charge d'affaires CVC", "Bac +3 et 5 ans d'experience", False),
        ("Alternance Charge d'affaires Bac +3", "", False),
        ("Alternance Charge d'affaires", "Vous preparez le BUT Genie electrique.", False)]:
    g, r = veille.verifier(fiche(titre, "SPIE", "Nantes", desc))
    print("%-4s niveau « %s » -> %s" % ("OK" if bool(g) == attendu else "RATE", desc or titre, r))
cours = [veille.signature({"titre": t}, veille.employeur_court(n)) for t, n in
         [("Offre d'Alternance Ingenieur Etudes Methanisation", "KEON"), ("Ingenieur Etudes Methanisation H/F", "Keon / KEON SAS")]]
print("%-4s meme offre sur deux sites -> %s" % ("OK" if cours[0] == cours[1] else "RATE", cours))

print("\nRecap :")
def offre(id_, groupe, titre, publiee="2027-01-03"):
    return {"id": id_, "titre": titre, "employeur": groupe, "groupe": groupe, "commune": "Nantes 44000 Pays de la Loire",
            "publiee": publiee, "niveau": "ingenieur", "missions": "", "lien": "https://x.test/" + id_, "famille": "projet"}
SPIE, KEON = offre("a", "SPIE", "Ingenieur d'affaires"), offre("b", "Autre employeur", "Ingenieur methanisation")
for lot, attendu in [([SPIE], "Veille alternance du 4 janvier : 1 nouvelle offre"),
                     ([SPIE, SPIE], "Veille alternance du 4 janvier : 2 nouvelles offres"),
                     ([SPIE, KEON], "Veille alternance du 4 janvier : 1 nouvelle offre, 1 à regarder"),
                     ([KEON], "Veille alternance du 4 janvier : 1 à regarder"),
                     ([], "Veille alternance du 4 janvier : rien de neuf")]:
    objet, texte, _ = veille.rediger(lot, [], STATS, SUIVI, {}, "2027-01-04")
    print("%-4s objet -> %s" % ("OK" if objet == attendu else "RATE", objet))
print("%-4s jour sans nouveaute ecrit en clair" % ("OK" if "Rien de neuf aujourd'hui chez tes 18 employeurs." in texte else "RATE"))
objet, texte, page_mail = veille.rediger([SPIE, KEON], [offre("c", "EDF", "Ingenieur HTB")], STATS, SUIVI, {}, "2027-01-04")
ordre = [texte.find(t) for t in ("NOUVELLES OFFRES", "Ingenieur d'affaires", "À REGARDER", "Ingenieur methanisation",
                                 "DÉJÀ SIGNALÉES", "Ingenieur HTB", "SOURCES", "Jobijoba : 1 annonce lue")]
print("%-4s sections dans l'ordre -> %s" % ("OK" if ordre == sorted(ordre) and min(ordre) >= 0 else "RATE", ordre))
print("%-4s ligne de l'offre" % ("OK" if "SPIE, Nantes 44000, publiée le 3 janvier, niveau ingénieur" in texte else "RATE"))
objet, texte, _ = veille.rediger([offre(str(i), "Autre employeur", "Offre %d" % i) for i in range(13)], [], STATS, SUIVI, {}, "2027-01-04")
print("%-4s liste « A regarder » plafonnee" % ("OK" if texte.count("* Offre") == 10 and "Et 3 autres dans la page de suivi." in texte else "RATE"))
print("%-4s aucun tiret long" % ("OK" if "\u2014" not in texte + page_mail else "RATE"))

print("\nRappel des offres deja signalees :")
def il_y_a(j): return (datetime.now() - timedelta(days=j)).strftime("%Y-%m-%d")
DONNEES = {"offres": [dict(offre("recente", "SPIE", "x"), ajoutee=il_y_a(10)), dict(offre("vieille", "SPIE", "x"), ajoutee=il_y_a(40)),
                      dict(offre("autre", "Autre employeur", "x"), ajoutee=il_y_a(1)), dict(offre("retiree", "EDF", "x"), ajoutee=il_y_a(2)),
                      dict(offre("expiree", "EDF", "x"), ajoutee=il_y_a(2)), dict(offre("refusee", "EDF", "x"), ajoutee=il_y_a(2))]}
class Page:
    def __init__(self, code, texte): self.status_code, self.text = code, texte
PAGES_RAPPEL = {"recente": Page(200, "<p>Ingenieur</p>"), "retiree": Page(404, ""), "refusee": Page(403, ""),
                "expiree": Page(200, "<p>Cette offre d&#039;emploi n&rsquo;est plus disponible</p>")}
vrai_get, vrai_delai, vrai_autorise = veille.requests.get, veille.DELAI_ENTRE_REQUETES, veille.autorise
veille.requests.get, veille.DELAI_ENTRE_REQUETES = (lambda u, **k: PAGES_RAPPEL[u.split("/")[-1]]), 0
veille.autorise = lambda u: True
try:
    gardees = [o["id"] for o in veille.offres_a_rappeler(DONNEES)]
finally:
    veille.requests.get, veille.DELAI_ENTRE_REQUETES, veille.autorise = vrai_get, vrai_delai, vrai_autorise
print("%-4s recentes et pas retirees -> %s" % ("OK" if gardees == ["recente", "refusee"] else "RATE", gardees))

print("\nEnvoi du mail :")
CFG = {"expediteur": "moi@exemple.test", "destinataire": "moi@exemple.test", "mot_de_passe": "x", "serveur": "s", "port": 465}
class FauxSMTP:
    """echecs : connexions refusees ; quitte_mal : erreur apres l'envoi ;
    pendant : erreur levee par send_message, mail recu ou non."""
    echecs, quitte_mal, envoyes, pendant = 0, False, 0, None
    def __init__(self, *a, **k): pass
    def __enter__(self):
        if FauxSMTP.echecs:
            FauxSMTP.echecs -= 1
            raise OSError("refus de moi@exemple.test")
        return self
    def __exit__(self, *a):
        if FauxSMTP.quitte_mal:
            raise OSError("coupure")
    def login(self, *a): pass
    def send_message(self, m):
        FauxSMTP.envoyes += 1
        if FauxSMTP.pendant:
            raise FauxSMTP.pendant
vrai_smtp, vraie_pause = veille.smtplib.SMTP_SSL, veille.MAIL_PAUSE
veille.smtplib.SMTP_SSL, veille.MAIL_PAUSE = FauxSMTP, 0
try:
    for nom, echecs, quitte_mal, attendu in [("du premier coup", 0, False, (True, 1)), ("au troisieme essai", 2, False, (True, 1)),
                                             ("serveur injoignable", 3, False, (False, 0)), ("coupure apres l'envoi", 0, True, (True, 1))]:
        FauxSMTP.echecs, FauxSMTP.quitte_mal, FauxSMTP.envoyes = echecs, quitte_mal, 0
        r = (veille.envoyer(CFG, "objet", "texte", "html", False), FauxSMTP.envoyes)
        print("%-4s %-24s -> parti=%s, %d mail" % (("OK" if r == attendu else "RATE", nom) + r))
    for nom, erreur, attendu in [("coupure pendant l'envoi", veille.smtplib.SMTPServerDisconnected("x"), (veille.INCERTAIN, 1)),
                                 ("refus explicite", veille.smtplib.SMTPDataError(550, b"non"), (False, 3))]:
        FauxSMTP.echecs, FauxSMTP.quitte_mal, FauxSMTP.envoyes, FauxSMTP.pendant = 0, False, 0, erreur
        r = (veille.envoyer(CFG, "objet", "texte", "html", False), FauxSMTP.envoyes)
        print("%-4s %-24s -> parti=%s, %d essai" % (("OK" if r == attendu else "RATE", nom) + r))
finally:
    veille.smtplib.SMTP_SSL, veille.MAIL_PAUSE = vrai_smtp, vraie_pause
print("%-4s aucune adresse dans le journal" % ("OK" if "@" not in "".join(veille._journal) else "RATE"))

print("\nLa bonne alternance, reponse illisible :")
class Illisible:
    status_code, headers, content, text = 200, {"Content-Type": "text/html"}, b"<html>", "<title>Erreur</title>"
    def json(self): raise ValueError("Expecting value")
suite = []
vrai_get, vrais_delais = veille.requests.get, (veille.DELAI_ENTRE_REQUETES, veille.LBA_PAUSE)
veille.DELAI_ENTRE_REQUETES = veille.LBA_PAUSE = 0
veille.requests.get = lambda url, **kw: suite.pop(0)
try:
    suite[:] = [Illisible(), Reponse(200, LBA)]
    r1 = veille.offres_lba("cle")
    suite[:] = [Illisible(), Reponse(200, None), Reponse(200, [])]
    r2 = veille.offres_lba("cle")
    suite[:] = [Reponse(200, {"jobs": [None] + LBA["jobs"]})]
    r3 = veille.offres_lba("cle")
finally:
    veille.requests.get, (veille.DELAI_ENTRE_REQUETES, veille.LBA_PAUSE) = vrai_get, vrais_delais
print("%-4s deuxieme essai lu, puis panne apres trois echecs" % ("OK" if r1 and len(r1) == 2 and r2 is None else "RATE"))
class Maintenance(Illisible):
    text = "<title>La bonne alternance, maintenance technique</title>"
appels = []
vrai = veille.requests.get
veille.requests.get = lambda *a, **k: appels.append(1) or Maintenance()
try:
    veille.offres_lba("cle")
finally:
    veille.requests.get = vrai
print("%-4s maintenance reconnue au premier essai" % (
      "OK" if len(appels) == 1 and veille._raisons.pop("La bonne alternance", "") == "site en maintenance" else "RATE"))
print("%-4s une entree vide ne fait pas perdre les autres" % ("OK" if r3 and len(r3) == 2 else "RATE"))

print("\nAnnonce publiee par erreur :")
for nom, lien, t, emp, jour, attendu in [
        ("HelloWork, republiee",      "https://x.test/emplois/85880176.html", "Offre d'Alternance Ingénieur d'Affaires Saint-Herblain (44)", "", "2027-01-03", True),
        ("autre source",              "https://x.test/1", "Ingénieur d'affaires (H/F)", "SPIE THEPAULT", "2027-01-03", True),
        ("autre offre Thepault",      "https://x.test/2", "Alternance Ingénieur études HTB", "SPIE THEPAULT", "2027-01-03", False),
        ("meme titre, autre filiale", "https://x.test/3", "Ingénieur d'affaires (H/F)", "SPIE Facilities", "2027-01-03", False),
        ("apres la date de fin",      "https://x.test/1", "Ingénieur d'affaires (H/F)", "SPIE THEPAULT", "2027-09-01", False)]:
    r = veille.annonce_ecartee(lien, t, emp, jour)
    print("%-4s %-26s -> %s" % ("OK" if r == attendu else "RATE", nom, "ecartee" if r else "gardee"))

print("\nConfidentialite :")
p = veille.nettoyer_params("https://www.linkedin.com/comm/jobs/view/4100?trackingId=a&midToken=b&otpToken=c")
print("%-4s lien LinkedIn sans jeton -> %s" % ("OK" if p == "https://www.linkedin.com/comm/jobs/view/4100" else "RATE", p))
p = veille.nettoyer_params("https://x.test/job?id=5&midSig=b&userToken=c")
print("%-4s jetons retires, id garde -> %s" % ("OK" if p == "https://x.test/job?id=5" else "RATE", p))
p = veille.nettoyer_params("https://x.test/job?id=5&emailAddress=a%40b.test&user_email=c&login=a@b.test&sfmc_sub=1&candidateId=7")
print("%-4s adresses et identifiants retires du lien -> %s" % ("OK" if p == "https://x.test/job?id=5" else "RATE", p))
p = veille.publiable("envoye a prenom.nom+x@exemple.test \ud83d fin")
print("%-4s adresse et demi-emoji retires -> %r" % ("OK" if p == "envoye a (adresse)  fin" else "RATE", p))
f = veille.fiche_alerte("https://x.test/9", "Alternant ingenieur CVC", "SPIE, Nantes", "Prenom Nom <prenom@exemple.test>",
                        date_mail, "alternance", "Tr : alerte")
print("%-4s rien du mail dans le resume publie -> %r" % ("OK" if f["missions"] == "" else "RATE", f["missions"]))
f = veille.fiche_alerte("https://x.test/9", "Alternant ingenieur CVC", "SPIE, Saint-Herblain. E-mail destine a Prenom NOM", "a@exemple.test",
                        date_mail, "alternance", "Vos alertes emploi pour prenom.nomsecret@exemple.test")
print("%-4s commune seule, adresse coupee retiree -> %s, %s" % (
      "OK" if f["commune_affichee"] == "Saint-Herblain" and "nomsecret" not in f["origine"] else "RATE", f["commune_affichee"], f["origine"]))
m = veille.email.message.EmailMessage()
m.set_content('<a href="https://x.test/1">Alternance ingenieur CVC</a> ENGIE, Nantes' + "<i> </i>" * 850 + '<a href="https://x.test/u?upn=JETON' + "J" * 400 + '">ici</a>', subtype="html")
c = veille.liens_du_mail(m)[0][2]
print("%-4s lien coupe absent du contexte -> %s" % ("OK" if "JETON" not in c and "Nantes" in c else "RATE", c[:60]))

print("\nSite qui refuse l'acces :")
vrai_get, vrai_delai, vrai_autorise = veille.requests.get, veille.DELAI_ENTRE_REQUETES, veille.autorise
veille.DELAI_ENTRE_REQUETES, veille.autorise = 0, lambda u: True
CODES = iter([403, 403, 404, 403, 403, 403])
veille.requests.get = lambda u, **k: Page(next(CODES), "")
try:
    compte = []
    for _ in range(6):
        veille.telecharger("https://refus.test/a?jeton=1")
        compte.append(veille._refus.get("refus.test", 0))
finally:
    veille.requests.get, veille.DELAI_ENTRE_REQUETES, veille.autorise = vrai_get, vrai_delai, vrai_autorise
print("%-4s seuls les refus de suite comptent -> %s" % ("OK" if compte == [1, 2, 0, 1, 2, 3] else "RATE", compte))
print("%-4s parametres absents du journal" % ("OK" if "jeton=1" not in "".join(veille._journal) else "RATE"))

print("\nPassage complet simule :")
import tempfile
def passage_simule(envoi_reussi):
    """Un passage sans reseau, dans un dossier jetable ; renvoie (etat, offres, objet, code de sortie)."""
    dossier = tempfile.mkdtemp()
    noms = ("FICHIER_ETAT", "FICHIER_OFFRES", "FICHIER_LOG", "sources_api", "SOURCES", "envoyer", "retiree")
    vrais = {n: getattr(veille, n) for n in noms}
    objets, code = [], 0
    veille.FICHIER_ETAT, veille.FICHIER_OFFRES, veille.FICHIER_LOG = [os.path.join(dossier, n) for n in ("e.json", "o.json", "v.log")]
    with open(veille.FICHIER_ETAT, "w", encoding="utf-8") as f:
        json.dump({"dernier_mail": "2026-12-31", "pannes": {"Hellowork": "2026-12-31"}, "signatures": {"SPIE|offre d ingenieur d affaires htb": "2026-12-31"},
                   "vues": {"LBA|k": {"le": "2026-12-27", "motif": "employeur hors perimetre (KEON)"},
                            "LBA|v": {"le": "2026-12-27", "motif": "commune hors Nantes"}}}, f)
    fk = fiche("Alternance Ingenieur Etudes Methanisation", "KEON", "Bouguenais", ECOLE)
    fs = fiche("Alternance Ingenieur d'affaires HTB", "SPIE", "Nantes", ECOLE)
    casse = dict(fs, titre=None)     # une fiche mal formee ne doit pas bloquer le recap
    # l'employeur n'est ecrit que dans l'adresse de l'expediteur
    fa = veille.fiche_alerte("https://x.test/z", "Alternance Ingenieur maintenance", "Nantes, e-mail destine a Prenom NOMSECRET, rh@exemple.test",
                             "noreply@hris-suez.exemple.test", fs["date"], "alternance", "Mon alerte")
    veille.sources_api = lambda deja: [("La bonne alternance", "LBA", [("x", casse), ("k", fk), ("s", fs), ("v", fs)]),
                                       ("Alertes mail", "MAIL", [("z", fa)]),
                                       ("France Travail", "FT", None)]
    veille.SOURCES, veille.retiree = [], lambda u: False
    veille.envoyer = lambda cfg, objet, texte, html, test: objets.append(objet) or envoi_reussi
    try:
        veille.passage()
    except SystemExit as e:
        code = e.code
    finally:
        with open(veille.FICHIER_ETAT, encoding="utf-8") as f:
            etat = json.load(f)
        offres = veille.charger_offres()["offres"]
        for n in noms:
            setattr(veille, n, vrais[n])
    return etat, offres, objets, code
etat, offres, objets, code = passage_simule(True)
print("%-4s un seul mail, offre KEON reexaminee -> %s" % (
      "OK" if len(objets) == 1 and objets[0].endswith("2 nouvelles offres, 1 à regarder") and code == 0 else "RATE", objets))
print("%-4s etat et offres enregistres" % (
      "OK" if etat.get("dernier_passage") and "pannes" not in etat and sorted(o["groupe"] for o in offres) == ["Autre employeur", "SPIE", "Suez"] else "RATE"))
print("%-4s alerte Suez rattachee, aucune adresse publiee" % (
      "OK" if not re.search("@|NOMSECRET", json.dumps([offres, etat]) + "".join(veille._journal)) else "RATE"))
etat, offres, objets, code = passage_simule(veille.INCERTAIN)
print("%-4s envoi incertain : tout est enregistre, passage en rouge" % (
      "OK" if code and etat.get("dernier_passage") and len(offres) == 3 else "RATE"))
etat, offres, objets, code = passage_simule(False)
print("%-4s envoi en echec : rien d'enregistre, code 1" % (
      "OK" if code == 1 and "dernier_passage" not in etat and not offres else "RATE"))

# --- sites carrieres ---------------------------------------------------------
print("\nSites carrieres :")
import carrieres
def panne_de(lecteur, page):
    try:
        lecteur(lambda u, corps=None: page)
    except carrieres.Panne as e:
        return str(e)
LIGNE_SPIE = ('<li class="ts-offer-list-item offerlist-item "><a class="ts-offer-list-item__title-link " '
              'href="/offre-de-emploi/emploi-x_%d.aspx">%s</a><ul class="ts-offer-list-item__description"><li>R&#233;f. : 1</li>'
              '<li>%s</li><li>Contrat d&#39;alternance</li><li>Pays de la Loire</li><li>SAINT HERBLAIN</li></ul></li>')
TETE_SPIE = ("<div>Nombre de résultats</div><b>%d offre(s)</b><p>Contrat d&#39;alternance</p><p>Pays de la Loire</p>")
auj_fr = datetime.now().strftime("%d/%m/%Y")
PAGE_SPIE = "Critères sélectionnés" + TETE_SPIE % 2 + LIGNE_SPIE % (7, "Alternance Ingénieur d&#39;affaires CVC H/F", auj_fr) \
            + LIGNE_SPIE % (8, "ALTERNANCE - Ingénieur Travaux H/F", "11/09/2019")
ouvertes = []
vrai = veille.telecharger
def faux_spie(u):
    if "liste-offres" in u:
        return PAGE_SPIE
    ouvertes.append(u)
    return "<h1>Poste</h1><p>Votre mission : chantiers. Diplome d'ingenieur.</p><p>Des offres pourraient vous intéresser : BTS</p>"
veille.telecharger = faux_spie
try:
    lues = veille.offres_carrieres(*carrieres.SITES[0], {})
    deja_vues = veille.offres_carrieres(*carrieres.SITES[0], {"SPIE-SITE|7": {}})
finally:
    veille.telecharger = vrai
r = [veille.verifier(f) for _, f in lues]
print("%-4s SPIE : offre du jour retenue, annonce de 2019 ecartee -> %s" % (
      "OK" if r[0] == ("SPIE", "projet") and r[1][0] is None and "BTS" not in lues[0][1]["description"] else "RATE", r))
print("%-4s SPIE : une seule fiche ouverte, aucune si deja vue" % ("OK" if len(ouvertes) == 1 and len(deja_vues) == 2 else "RATE"))
for nom, page, attendu in [("offre illisible", PAGE_SPIE.replace("title-link", "titre"), "0 offres lues sur 2"),
                           ("filtre ignore", PAGE_SPIE.replace("Pays de la Loire", "France"), "filtre du site modifié"),
                           ("aucune reponse", None, "page illisible")]:
    r = panne_de(carrieres.SITES[0][3], page)
    print("%-4s SPIE, %-16s -> %s" % ("OK" if r == attendu else "RATE", nom, r))

def reponses(*pages):
    """Un faux `lire` qui rend ces pages dans l'ordre, puis plus rien."""
    suite = [json.dumps(p) if isinstance(p, dict) else p for p in pages]
    return lambda u, corps=None: suite.pop(0) if suite else None
SITE = {s[0][5:]: s for s in carrieres.SITES}

CARTE = '<a class="x" href="/fr/emploi/nantes/x/1/%d" data-job-id="%d"><h2>%s</h2><span class="job-location">Nantes, France</span>%s</a>'
def page_radancy(total, alternances, *cartes):
    return ('<input data-field-name="job_type" data-display="Contrat d&#39;alternance" data-count="%d">'
            '<input data-count="%d" data-field-name="job_type" data-display="CDI">'
            '<section id="search-results" data-total-results="%d" data-total-pages="1"></section>'
            '<div id="search-results-list">%s</div>' % (alternances, total - alternances, total, "".join(cartes)))
TYPE = '<span class="link-job-type">%s</span>'
c1, c2, c3 = (CARTE % (1, 1, "Charge d'affaires", TYPE % "Contrat d'alternance"), CARTE % (2, 2, "Chef de chantier", TYPE % "CDI"),
              CARTE % (3, 3, "Charge d'etudes", ""))
for nom, page, attendu in [("contrat lu sur la carte", page_radancy(2, 1, c1, c2), ["1"]),
                           ("aucune alternance", page_radancy(1, 0, c2), []),
                           ("contrat absent, fiche a ouvrir", page_radancy(3, 2, c1, c2, c3), ["1", "3"])]:
    r = [o["ref"] for o in SITE["VINCI"][3](reponses(page))]
    print("%-4s VINCI, %-31s -> %s" % ("OK" if r == attendu else "RATE", nom, r))
for nom, page, attendu in [("offres manquantes", page_radancy(5, 1, c1), "1 offres lues sur 5"),
                           ("page changee", "<html></html>", "compteur du site introuvable"),
                           ("region inconnue", page_radancy(0, 0), "aucune offre dans la région"),
                           ("contrats absents", page_radancy(1, 0, c2).replace("job_type", "x"), "compteur des contrats introuvable")]:
    r = panne_de(SITE["Veolia"][3], page)
    print("%-4s Veolia, %-18s -> %s" % ("OK" if r == attendu else "RATE", nom, r))

JOB = {"jobSeqNo": "B1", "title": "Alternance Charge d'affaires", "type": "Apprenticeship (Apprenti)", "city": "Nantes",
       "businessSegment": "EQUANS", "postedDate": "2026-12-30T00:00:00"}
def phenom(job): return {"refineSearch": {"status": 200, "totalHits": 1, "data": {"jobs": [job]}}}
r = SITE["Bouygues"][3](reponses(phenom(JOB)))[0]
print("%-4s Bouygues -> %s, %s, %s" % ("OK" if (r["entite"], r["date"], r["commune"]) == ("EQUANS", "2026-12-30", "Nantes") else "RATE",
                                       r["entite"], r["date"], r["commune"]))
r = panne_de(SITE["Bouygues"][3], json.dumps(phenom(dict(JOB, type="Permanent"))))
print("%-4s Bouygues, filtre ignore -> %s" % ("OK" if r == "filtre du site modifié" else "RATE", r))
r = panne_de(SITE["Bouygues"][3], json.dumps({"refineSearch": {"status": 200, "totalHits": 0, "data": {"jobs": []}}}))
print("%-4s Bouygues, contrat renomme -> %s" % ("OK" if r == "aucune alternance en France" else "RATE", r))

OFFRE_RTE = {"id": 7, "title": "Alternance - Ing&eacute;nieur r&eacute;seaux", "url": "https://x.test/rte", "contrat": "Alternance",
             "departement": "Loire-Atlantique (44)", "region": "Pays de la Loire", "date": "1767312000"}
r = SITE["RTE"][3](reponses({"offres": {"count": 1, "items": [{"type": "push_communiquant", "id": 1}, OFFRE_RTE]}}))
print("%-4s RTE, encart ignore -> %s" % ("OK" if [(o["ref"], o["titre"], o["date"]) for o in r] == [("7", "Alternance - Ingénieur réseaux", "2026-01-02")] else "RATE", r[0]["date"]))

def offre_sncf(i, contrat="ALTERNANCE"):
    return {"id": i, "title": "Alternance genie civil", "company": "SNCF RESEAU", "location": "Nantes, Loire Atlantique (44)",
            "publicationDate": "2026-12-20", "lastChangeDate": "2027-01-02", "customTags": [{"id": "187", "value": contrat}]}
def page_sncf(total, *offres): return {"jobs": {"totalCount": total, "offers": list(offres)}}
r = SITE["SNCF"][3](reponses(page_sncf(2, offre_sncf(1)), page_sncf(2, offre_sncf(2))))
print("%-4s SNCF, deux pages -> %s" % ("OK" if [(o["ref"], o["date"]) for o in r] == [("1", "2026-12-20"), ("2", "2026-12-20")] else "RATE", len(r)))
r = panne_de(SITE["SNCF"][3], json.dumps(page_sncf(1, offre_sncf(1, "CDI"))))
print("%-4s SNCF, filtre ignore -> %s" % ("OK" if r == "filtre du site modifié" else "RATE", r))
r = panne_de(SITE["SNCF"][3], json.dumps(page_sncf(0)))
print("%-4s SNCF, contrat renomme -> %s" % ("OK" if r == "aucune alternance en France" else "RATE", r))
r = [panne_de(SITE["SNCF"][3], json.dumps(page_sncf(total, *map(offre_sncf, range(8))))) for total in (9, 11)]
print("%-4s SNCF, une offre comptee sans etre servie -> %s" % ("OK" if r == [None, "8 offres lues sur 11"] else "RATE", r))

def article(titre, lieu, lien, texte=""):
    return "<item><title>%s</title><link>%s</link><g:location>%s</g:location><description>%s</description></item>" % (titre, lien, lieu, texte)
FLUX = '<?xml version="1.0"?><rss xmlns:g="http://base.google.com/ns/1.0"><channel>%s</channel></rss>' % "".join([
    article("Alternance - Ingenieur maintenance gaz H/F (Nantes, FR, 44000)", "Nantes, FR, 44000", "https://x.test/grdf/job/Nantes-x/11/"),
    article("Alternance - Charge d'affaires (Rennes, FR, 35000)", "Rennes, FR, 35000", "https://x.test/job/Rennes-x/12/", "Poste a Nantes"),
    article("Ingenieur (Nantes, FR, 44000)", "Nantes, FR, 44000", "https://x.test/job/Nantes-y/13/"),
    article("Alternance (Berlin, DE, 10115)", "Berlin, DE, 10115", "https://x.test/job/Berlin/14/")])
r = [(o["ref"], o["titre"], o["entite"], o["commune"]) for o in SITE["ENGIE"][3](reponses(FLUX))]
print("%-4s ENGIE et GRDF -> %s" % ("OK" if r == [("11", "Alternance - Ingenieur maintenance gaz H/F", "GRDF", "Nantes, FR, 44000"),
                                                  ("12", "Alternance - Charge d'affaires", "ENGIE", "44")] else "RATE", r))

# la fiche complete ce que la liste ne dit pas
FICHES = {"https://x.test/rte": "<title>x</title><p>Menu BTS</p><p>Loire-Atlantique (44) Alternance</p>"
                                "<a href='https://www.google.com/maps/search/?api=1&query=47.271,-1.552'>Voir</a><p>Vos missions</p>"
                                "<p>Bac+5, maintenance des postes electriques</p><p>Ces offres pourraient aussi : BTS</p>",
          "https://x.test/grdf/job/Nantes-x/11/": "<title>x</title><p>Mission gaz, ingenieur</p><p>Base salariale Mastere</p>",
          "https://x.test/job/Rennes-x/12/": "<title>x</title><p>Publié le: 17/05/2026</p><p>Nantes</p>"}
vrai = veille.telecharger
OFFRE_RTE["date"] = str(int(datetime.now().timestamp()))
try:
    veille.telecharger = lambda u, corps=None: FICHES.get(u) or json.dumps({"offres": {"count": 1, "items": [OFFRE_RTE]}})
    f = veille.offres_carrieres(*SITE["RTE"], {})[0][1]
    r = veille.verifier(f)
    print("%-4s RTE, position et niveau lus sur la fiche -> %s, %s" % (
          "OK" if r[0] == "RTE" and "BTS" not in f["description"] else "RATE", f["commune"], r))
    FICHES["https://x.test/rte"] = FICHES["https://x.test/rte"].replace("47.271,-1.552", "47.283,-2.201")
    r = veille.verifier(veille.offres_carrieres(*SITE["RTE"], {})[0][1])
    print("%-4s RTE a Saint-Nazaire ecartee -> %s" % ("OK" if r[0] is None and r[1].startswith("commune") else "RATE", r))
    veille.telecharger = lambda u, corps=None: FICHES.get(u) or FLUX
    gaz, affaires = [f for _, f in veille.offres_carrieres(*SITE["ENGIE"], {})]
    r = (veille.verifier(gaz)[0], gaz["date"] == datetime.now().strftime("%Y-%m-%d"), affaires["date"])
    print("%-4s GRDF datee du jour, ENGIE datee par la fiche -> %s" % ("OK" if r == ("GRDF", True, "2026-05-17") else "RATE", r))
    veille.telecharger = lambda u, corps=None: None
    r = veille.offres_carrieres(*SITE["SNCF"], {})
    print("%-4s site muet signale -> %s" % ("OK" if r is None and veille._raisons.pop("Site SNCF") == "page illisible" else "RATE", r))

    # une fiche refusee : le mail le dit, et l'offre n'est pas memorisee
    veille.telecharger = lambda u, corps=None: json.dumps(page_sncf(1, dict(offre_sncf(1), publicationDate=datetime.now().strftime("%Y-%m-%d")))) if corps else None
    r = veille.offres_carrieres(*SITE["SNCF"], {}), veille._raisons.pop("Site SNCF", None)
    print("%-4s fiche refusee signalee -> %s" % ("OK" if r == ([], "1 offre près de Nantes impossible à ouvrir") else "RATE", r))

    # Talentsoft, vraies formes de fiche : Enedis ecrit « Ville NANTES », NaTran « ST HERBLAIN »
    def page_ts(libelles, *champs):
        return ("Critères sélectionnés<div>Nombre de résultats</div><b>1 offre(s)</b><p>%s</p><li class=\"ts-offer-list-item offerlist-item \">"
                '<a class="ts-offer-list-item__title-link " href="/offre-de-emploi/emploi-x_5.aspx">%s</a>'
                '<ul class="ts-offer-list-item__description">%s</ul></li>' % (" ".join(libelles), champs[0], "".join("<li>%s</li>" % c for c in champs[1:])))
    FICHE_TS = ("<p>Informations générales Date de début de diffusion %s Date de modification " + auj_fr + "</p><p>Nos parties prenantes, postes HTA</p>"
                "<p>Loire Atlantique (44) Ville %s Langue de l'offre Français Niveau de formation %s</p><p>Ces offres pourraient vous intéresser Ingénieur</p>")
    vieux = (datetime.now() - timedelta(days=60)).strftime("%d/%m/%Y")
    for titre, debut, ville, niveau, attendu in [
            ("Alternance - Ingénieur réseaux électriques F/H", auj_fr, "NANTES", "BAC +5", "EDF"),
            ("Alternance - Ingénieur réseaux électriques F/H", auj_fr, "SAINT HERBLAIN", "BAC +5", "EDF"),
            ("Alternance - Ingénieur réseaux électriques F/H", auj_fr, "SAINT NAZAIRE", "BAC +5", "commune trop loin (saint nazaire)"),
            ("Alternance - Ingénieur réseaux électriques F/H", auj_fr, "ANGERS", "BAC +5", "commune hors Nantes (ANGERS)"),
            ("Alternance - Ingénieur réseaux électriques F/H", vieux, "NANTES", "BAC +5", "annonce de plus de 30 jours"),
            ("Alternance - Chargé de projets raccordement F/H", auj_fr, "NANTES", "BAC +2 / BTS", "niveau")]:
        liste = page_ts(["Alternance", "Pays de Loire"], titre, "Réf. : 1", auj_fr, "DR", "Loire Atlantique (44)")
        veille.telecharger = lambda u, corps=None: liste if "liste-" in u else FICHE_TS % (debut, ville, niveau)
        r = veille.verifier(veille.offres_carrieres(*SITE["Enedis"], {})[0][1])
        print("%-4s Enedis, %-14s %-12s -> %s" % ("OK" if (r[0] or r[1]).startswith(attendu) else "RATE", ville, niveau, r))
    for lieu, attendu in [("ST HERBLAIN (44)", "NaTran"), ("ST HERBLAIN", "NaTran"), ("ST NAZAIRE (44)", None), ("ST JEAN DE BRAYE (45)", None)]:
        liste = page_ts(["Apprentissage / Professionnalisation", "Contrat d'apprentissage", "Contrat de professionnalisation"],
                        "Alternance Ingénieur Corrosion et Protection Cathodique F/H", "Réf. : 1", auj_fr, "Contrat d'apprentissage", lieu)
        veille.telecharger = lambda u, corps=None: liste if "liste-" in u else "<p>Informations générales BAC +5, maintenance des réseaux d'énergie</p>"
        r = veille.verifier(veille.offres_carrieres(*SITE["NaTran"], {})[0][1])
        print("%-4s NaTran, %-22s -> %s" % ("OK" if r[0] == attendu else "RATE", lieu, r))
finally:
    veille.telecharger = vrai
_, t, _ = veille.rediger([], [], {"ouvertes": 0, "reportees": 0, "pages": 3, "sources": {"Jobijoba": 72, "Site SPIE": 3, "Site RTE": 0}}, "",
                         {"Site SNCF": "page illisible"}, "2027-01-04")
print("%-4s sites regroupes sur une ligne du mail" % (
      "OK" if "Alternances lues sur les sites des employeurs : SPIE 3, RTE 0" in t and "Sans réponse : Site SNCF (page illisible)" in t else "RATE"))
