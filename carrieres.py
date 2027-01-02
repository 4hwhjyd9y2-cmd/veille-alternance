"""Sites carrieres des employeurs suivis.

Chaque lecteur recoit `lire(url, corps=None)`, qui telecharge une page ou envoie
une requete JSON (robots.txt, delai et refus sont geres par veille.py). Il
renvoie une liste d'annonces : ref, titre, url, et si le site les donne dans sa
liste, contrat, commune, date, entite. Ce qui manque est lu ensuite sur la fiche.

Un lecteur leve Panne des que le site ne ressemble plus a ce qu'il connait :
mieux vaut une source « sans reponse » dans le mail qu'un faux « rien de neuf ».
"""

import html as _html
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

ALTERNANCE = re.compile(r"alternan|apprenti|professionnalisation", re.I)
PAGES_MAX = 30

class Panne(Exception):
    """Le site ne se lit plus. Le message est affiche dans le mail."""

def net(t):
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()

def date_jma(t):
    """« 23/11/2026 » devient « 2026-11-23 »."""
    m = re.search(r"(\d\d)/(\d\d)/(\d{4})", t or "")
    return "%s-%s-%s" % (m.group(3), m.group(2), m.group(1)) if m else ""

def entre(texte, reperes):
    """Le texte de l'annonce, sans les menus ni les offres voisines, dont les
    mots (« BTS », « stage ») fausseraient les filtres."""
    debut, fin = reperes
    texte = texte[max(0, texte.find(debut)):]
    j = texte.find(fin) if fin else -1
    return texte[:j] if j > 0 else texte

def commune_de(texte):
    """« Lieu de travail 31 Rue Bobby Sands, 44800 Saint-Herblain » (SPIE) ou
    « Loire Atlantique (44) Ville NANTES Langue de l'offre » (Enedis) ; la liste
    du site donne parfois la ville du recruteur, ou seulement le departement."""
    m = re.search(r"\bVille ([A-ZÀ-Ý][A-Za-zÀ-ÿ' -]{1,40}?) Langue de l", texte)
    if m:
        return m.group(1)
    m = re.search(r"Lieu(?: d[eu] [^:]{3,25}?)? ?:? [^:]{0,120}?\b(\d{5}) ([A-ZÉÈ][A-Za-zÀ-ÿ' -]{2,40})", texte)
    return "%s %s" % (m.group(2).strip(), m.group(1)) if m else ""

def position_de(html):
    """(latitude, longitude) du lien Google Maps d'une fiche RTE, qui n'ecrit
    que le departement, sinon None."""
    m = re.search(r"maps/search/\?[^\"']*query=(-?\d+\.\d+)(?:,|%2C)\s*(-?\d+\.\d+)", html or "")
    return (float(m.group(1)), float(m.group(2))) if m else None

def controler(lues, annoncees, ecart=0):
    """Le nombre lu doit coller au compteur du site. Une offre peut etre retiree
    pendant la lecture : on tolere un dixieme, et `ecart` offres si le site en
    compte qu'il ne sert pas (SNCF)."""
    if lues < annoncees * 0.9 and (not lues or annoncees - lues > ecart):
        raise Panne("%d offres lues sur %d" % (lues, annoncees))

def page(lire, url, corps=None):
    texte = lire(url, corps) if corps else lire(url)
    if texte is None:
        raise Panne("page illisible")
    return texte

def reponse_json(lire, url, corps):
    try:
        return json.loads(page(lire, url, corps))
    except ValueError:
        raise Panne("réponse illisible")

def jour(horodatage):
    return datetime.fromtimestamp(int(horodatage), timezone.utc).strftime("%Y-%m-%d") \
        if str(horodatage or "").isdigit() else ""

# --------------------------------------------------------------------------
# Talentsoft : SPIE, Enedis, NaTran
# --------------------------------------------------------------------------

def talentsoft(hote, liste, contrats, region, colonnes):
    """contrats et region : {code du filtre: libelle que le site doit afficher}.
    colonnes : ce que la liste ecrit apres la reference et la date. Ne pas
    garder de cookie entre deux pages : il conserve les filtres precedents."""
    filtres = "".join("&facet_Contract=" + c for c in contrats) + "".join("&facet_Region=" + c for c in region)
    def lecteur(lire):
        offres, total, n = {}, None, 1
        while True:
            h = page(lire, "%s/offre-de-emploi/%s?mode=list&lcid=1036%s%s"
                     % (hote, liste, filtres, "&page=%d" % n if n > 1 else ""))
            i = h.find("Critères sélectionnés")
            criteres = net(h[i:i + 9000]) if i >= 0 else ""
            if not all(libelle in criteres for libelle in list(contrats.values()) + list(region.values())):
                raise Panne("filtre du site modifié")
            if total is None:
                m = re.search(r"(\d[\d\s]*)offre\(s\)", net(h[i:]).split("Nombre de résultats", 1)[-1])
                if "Aucun résultat" in h:
                    return []
                if not m:
                    raise Panne("compteur du site introuvable")
                total = int(re.sub(r"\D", "", m.group(1)))
            avant = len(offres)
            for bloc in h.split('class="ts-offer-list-item offerlist-item')[1:]:
                a = re.search(r'title-link[^>]*?href="([^"]+_(\d+)\.aspx)"[^>]*>(.*?)</a>', bloc, re.S)
                d = re.search(r'item__description[^>]*>(.*?)</ul>', bloc, re.S)
                if not a or not d:
                    continue
                champs = [net(x) for x in re.split(r"<li[^>]*>", d.group(1))[1:]]
                col = dict(zip(("reference", "date") + colonnes, champs))
                offres[a.group(2)] = {"ref": a.group(2), "titre": net(a.group(3)), "date": date_jma(col.get("date")),
                                      "contrat": col.get("contrat") or "alternance",
                                      "commune": ", ".join([col.get("lieu", "")] + list(region.values())),
                                      "url": hote + _html.unescape(a.group(1))}
            if len(offres) >= total or len(offres) == avant or n >= PAGES_MAX:
                break
            n += 1
        controler(len(offres), total)
        return list(offres.values())
    return lecteur

# --------------------------------------------------------------------------
# Radancy : VINCI, Veolia
# --------------------------------------------------------------------------

def radancy(hote, region):
    """Aucune adresse filtree sur le contrat : on lit toute la region. La carte
    de VINCI donne le contrat, pas celle de Veolia : on trie alors sur le titre,
    et si le compteur du site annonce davantage d'alternances, les autres cartes
    sont rendues aussi, pour que leur fiche tranche. Les pages
    /fr/entreprise/job_type/ repondent toujours zero, ne pas s'en servir."""
    def compteur(nom, h):
        m = re.search(r'id="search-results"[^>]*\b%s="(\d+)"' % nom, h)
        if not m:
            raise Panne("compteur du site introuvable")
        return int(m.group(1))
    def lecteur(lire):
        h = page(lire, hote + region)
        total, pages = compteur("data-total-results", h), compteur("data-total-pages", h)
        if not total:                # tous contrats confondus : jamais vrai pour une region
            raise Panne("aucune offre dans la région")
        attendues = tous = 0
        for m in re.findall(r'<input[^>]*data-field-name="job_type"[^>]*>', h):
            attributs = dict(re.findall(r'([\w-]+)="([^"]*)"', m))
            nombre = int(attributs.get("data-count") or 0)
            tous += nombre
            if ALTERNANCE.search(_html.unescape(attributs.get("data-display", ""))):
                attendues += nombre
        if tous < total * 0.9:       # sans ce filtre, zero alternance ne prouverait rien
            raise Panne("compteur des contrats introuvable")
        cartes = {}
        for n in range(1, min(pages, PAGES_MAX) + 1):
            if n > 1:
                h = page(lire, "%s%s/%d" % (hote, region, n))
            for href, ref, corps in re.findall(r'<a\b[^>]*href="([^"]*/emploi/[^"]*)"[^>]*data-job-id="(\d+)"[^>]*>(.*?)</a>',
                                               h[h.find('id="search-results-list"'):], re.S):
                t = re.search(r'jobtitle">(.*?)</span>|<h2[^>]*>(.*?)</h2>', corps, re.S)
                if not t or ref in cartes:
                    continue
                lieu = re.search(r'class="job-location[^"]*">(.*?)</span>', corps, re.S)
                contrat = re.search(r'link-job-type">(.*?)</span>', corps, re.S)
                cartes[ref] = {"ref": ref, "titre": net(t.group(1) or t.group(2)), "url": hote + _html.unescape(href),
                               "commune": net(lieu.group(1)).split(",")[0] if lieu else "",
                               "contrat": net(contrat.group(1)) if contrat else ""}
        controler(len(cartes), total)
        sures = [c for c in cartes.values() if ALTERNANCE.search(c["contrat"] + " " + c["titre"])]
        if len(sures) < attendues:
            sures += [c for c in cartes.values() if not c["contrat"] and c not in sures]
            controler(len(sures), attendues)
        return sures
    return lecteur

# --------------------------------------------------------------------------
# Sites dont la page de resultats interroge une adresse JSON
# --------------------------------------------------------------------------

def bouygues(lire):
    """Bouygues, Equans et Colas, France entiere. Ne pas chercher le mot
    « alternance » : le site n'en rend alors que les deux tiers."""
    contrat, offres, total = "Apprenticeship (Apprenti)", {}, None
    while total is None or len(offres) < total:
        d = reponse_json(lire, "https://joining.bouygues.com/widgets", {
            "lang": "fr_global", "deviceType": "desktop", "country": "global", "pageName": "search-results",
            "ddoKey": "refineSearch", "sortBy": "", "subsearch": "", "from": len(offres), "jobs": True, "counts": True,
            "all_fields": ["country", "city", "businessSegment", "type", "levelOfExperience", "category"],
            "size": 100, "clearAll": False, "jdsource": "", "isSliderEnable": False, "pageId": "page5",
            "siteType": "external", "keywords": "", "global": True, "locationData": {},
            "selected_fields": {"country": ["France"], "type": [contrat]}}).get("refineSearch") or {}
        if d.get("status") != 200 or "totalHits" not in d:
            raise Panne("réponse inattendue")
        total, avant = d["totalHits"], len(offres)
        if not total:                # un nom de contrat change donne zero, pas une erreur
            raise Panne("aucune alternance en France")
        for j in d["data"]["jobs"]:
            if j.get("type") != contrat:
                raise Panne("filtre du site modifié")
            offres[j["jobSeqNo"]] = {"ref": j["jobSeqNo"], "titre": net(j.get("title")), "contrat": "alternance",
                                     "entite": j.get("businessSegment") or "", "commune": j.get("city") or "",
                                     "date": (j.get("postedDate") or "")[:10],
                                     "url": "https://joining.bouygues.com/global/fr/job/" + j["jobSeqNo"]}
        if len(offres) == avant:
            break
    controler(len(offres), total)
    return list(offres.values())

def rte(lire):
    """La liste et la fiche ne donnent que le departement ; la fiche a un lien
    Google Maps, lu par position_de. Un contrat inconnu rend toutes les offres."""
    offres, n = {}, 1
    while True:
        d = reponse_json(lire, "https://www.rte-france.com/espace-carriere/filter", {
            "ieg": False, "length": 100, "sort": "date", "distance": 5, "page": n, "contrat": ["Alternance"]}).get("offres")
        if not isinstance(d, dict) or "count" not in d:
            raise Panne("réponse inattendue")
        avant = len(offres)
        for x in d["items"]:
            if x.get("url") and x.get("type") != "push_communiquant":     # encarts publicitaires
                offres[str(x["id"])] = {"ref": str(x["id"]), "titre": net(x.get("title")), "url": x["url"],
                                        "commune": x.get("departement") or x.get("region") or "",
                                        "contrat": x.get("contrat") or "", "date": jour(x.get("date"))}
        if len(offres) >= d["count"] or len(offres) == avant or n >= PAGES_MAX:
            break
        n += 1
    controler(len(offres), d["count"])
    return list(offres.values())

def sncf(lire):
    """Groupe SNCF, France entiere. Ne pas lire /nos-offres?page=2 : le site
    renvoie la premiere page. publicationDate, et non lastChangeDate."""
    offres, n = {}, 1
    while True:
        jobs = reponse_json(lire, "https://emploi.sncf.com/internal-gw/search", {
            "facets": {"187": ["2230"]}, "currentPage": n, "loadOffers": True}).get("jobs")
        if not isinstance(jobs, dict) or "totalCount" not in jobs:
            raise Panne("réponse inattendue")
        if not jobs["totalCount"]:   # un code de contrat change donne zero, pas une erreur
            raise Panne("aucune alternance en France")
        avant = len(offres)
        for o in jobs["offers"]:
            contrat = " ".join(t.get("value", "") for t in o.get("customTags", []) if t.get("id") == "187")
            if not ALTERNANCE.search(contrat):
                raise Panne("filtre du site modifié")
            offres[str(o["id"])] = {"ref": str(o["id"]), "titre": net(o.get("title")), "contrat": "alternance",
                                    "entite": o.get("company") or "", "commune": (o.get("location") or "").split(",")[0],
                                    "date": (o.get("publicationDate") or "")[:10],
                                    "url": "https://emploi.sncf.com/nos-offres/%s" % o["id"]}
        if len(offres) >= jobs["totalCount"] or len(offres) == avant or n >= 15:
            break
        n += 1
    controler(len(offres), jobs["totalCount"], ecart=1)
    return list(offres.values())

# --------------------------------------------------------------------------
# SuccessFactors : ENGIE et GRDF, Saunier Duval
# --------------------------------------------------------------------------

def flux(hote, groupe):
    """Le flux complet des offres, le seul que robots.txt autorise (l'adresse
    /sitemal.xml est bien ecrite ainsi). Il n'a ni contrat ni date : l'alternance
    se lit dans le titre, la date sur la fiche. GRDF et Saunier Duval n'en
    affichent pas : leurs offres sont datees du jour ou elles apparaissent."""
    espace = "{http://base.google.com/ns/1.0}"
    def lecteur(lire):
        try:
            articles = ET.fromstring(page(lire, "https://%s/sitemal.xml" % hote).encode("utf-8")).findall(".//item")
        except ET.ParseError:
            raise Panne("flux illisible")
        france = [a for a in articles if re.search(r"\bFR\b", a.findtext(espace + "location") or "")]
        if not france:
            raise Panne("aucune offre en France dans le flux")
        offres = []
        for a in france:
            # le flux ajoute « (Nantes, FR, 44000) » au titre
            titre = re.sub(r"\s*\([^()]*\bFR\b[^()]*\)\s*$", "", net(a.findtext("title")))
            url, lieu = (a.findtext("link") or "").strip(), a.findtext(espace + "location") or ""
            if not url or not ALTERNANCE.search(titre):
                continue
            # un poste a plusieurs lieux n'en montre qu'un : le texte cite les autres
            if not re.search(r"\b44\d{3}\b", lieu) and re.search(r"\b44\d{3}\b|\bNantes\b", net(net(a.findtext("description")))):
                lieu = "44"
            offres.append({"ref": url.rstrip("/").split("/")[-1].split("?")[0], "titre": titre, "url": url,
                           "contrat": "alternance", "commune": lieu, "sans_date": True,
                           "entite": "GRDF" if "/grdf/" in url else groupe})
        return offres
    return lecteur

# (nom dans le mail, code des references, employeur, lecteur, reperes du texte utile de la fiche)
SITES = [
    ("Site SPIE", "SPIE-SITE", "SPIE", talentsoft(
        "https://www.join.spie-job.com", "liste-offres.aspx", {"4445": "Contrat d'alternance"},
        {"214": "Pays de la Loire"}, ("contrat", "region", "lieu")),
     ("Votre mission", "Des offres pourraient vous intéresser")),
    ("Site VINCI", "VINCI-SITE", "VINCI", radancy(
        "https://jobs.vinci.com", "/fr/lieu/pays-de-la-loire-jobs/1440/3017382-2988289/3"), None),
    ("Site Veolia", "VEOLIA-SITE", "Veolia", radancy(
        "https://jobs.veolia.com", "/fr/lieu/pays-de-la-loire-jobs/2702/3017382-2988289/3"), None),
    ("Site Bouygues", "BOUYGUES-SITE", "Bouygues", bouygues, None),
    ("Site Enedis", "ENEDIS-SITE", "Enedis", talentsoft(
        "https://agregateur-recrutement.enedis.fr", "liste-toutes-offres.aspx", {"34948": "Alternance"},
        {"214": "Pays de Loire"}, ("entite", "lieu")), ("Informations générales", "Ces offres pourraient")),
    ("Site NaTran", "NATRAN-SITE", "NaTran", talentsoft(
        "https://natran-recrute.talent-soft.com", "liste-toutes-offres.aspx",
        {"4357": "Apprentissage / Professionnalisation", "4162": "Contrat d'apprentissage",
         "4163": "Contrat de professionnalisation"}, {}, ("contrat", "lieu")), ("Informations générales", "Ces offres pourraient")),
    ("Site RTE", "RTE-SITE", "RTE", rte, ("Vos missions", "Ces offres pourraient")),
    ("Site SNCF", "SNCF-SITE", "SNCF", sncf, None),
    ("Site ENGIE", "ENGIE-SITE", "", flux("jobs.engie.com", "ENGIE"), ("Publié le", "Base salariale")),
    ("Site Saunier Duval", "VAILLANT-SITE", "Saunier Duval", flux("jobs.vaillant-group.com", "Vaillant"),
     ("Publié le", "Base salariale")),
]
