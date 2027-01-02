"""Sites carrieres des employeurs suivis.

Chaque lecteur recoit `lire`, la fonction qui telecharge une page (robots.txt,
delai et refus sont geres par veille.py), et renvoie la liste des alternances
affichees par le site. Il leve Panne des que la page ne ressemble plus a ce
qu'il connait : mieux vaut une panne signalee dans le mail qu'un faux « rien ».
"""

import html as _html
import re

class Panne(Exception):
    """Le site ne se lit plus. Le message est affiche dans le mail."""

def net(t):
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()

def date_jma(t):
    """« 23/11/2026 » devient « 2026-11-23 »."""
    m = re.search(r"(\d\d)/(\d\d)/(\d{4})", t or "")
    return "%s-%s-%s" % (m.group(3), m.group(2), m.group(1)) if m else ""

def entre(texte, debut, fin):
    """Le morceau de texte entre deux reperes, ou tout le texte si le premier
    a disparu : les filtres ont besoin de quelque chose a lire."""
    i = texte.find(debut)
    if i < 0:
        return texte
    j = texte.find(fin, i) if fin else -1
    return texte[i:j] if j > 0 else texte[i:]

# --------------------------------------------------------------------------
# SPIE (Talentsoft)
# --------------------------------------------------------------------------

SPIE = "https://www.join.spie-job.com"

def spie(lire):
    """Alternances en Pays de la Loire. Le site garde des annonces de 2019 : la
    date de la liste fait foi, et le filtre des trente jours les ecarte."""
    offres, total, page = {}, None, 1
    while True:
        h = lire(SPIE + "/offre-de-emploi/liste-offres.aspx?mode=list&lcid=1036"
                 "&facet_Contract=4445&facet_Region=214" + ("&page=%d" % page if page > 1 else ""))
        if h is None:
            raise Panne("page illisible")
        i = h.find("Critères sélectionnés")
        criteres = net(h[i:i + 9000]) if i >= 0 else ""
        if "Contrat d'alternance" not in criteres or "Pays de la Loire" not in criteres:
            raise Panne("filtre du site modifié")
        if total is None:
            m = re.search(r"(\d[\d\s]*)offre\(s\)", net(h[i:]).split("Nombre de résultats", 1)[-1])
            if not m and "Aucun résultat" not in h:
                raise Panne("compteur du site introuvable")
            total = int(re.sub(r"\D", "", m.group(1))) if m else 0
        avant = len(offres)
        for bloc in h.split('class="ts-offer-list-item offerlist-item')[1:]:
            a = re.search(r'title-link[^>]*?href="([^"]+_(\d+)\.aspx)"[^>]*>(.*?)</a>', bloc, re.S)
            d = re.search(r'item__description[^>]*>(.*?)</ul>', bloc, re.S)
            if not a or not d:
                continue
            # reference, date, contrat, region, lieu
            champs = [net(x) for x in re.split(r"<li[^>]*>", d.group(1))[1:]] + [""] * 5
            offres[a.group(2)] = {"ref": a.group(2), "titre": net(a.group(3)), "date": date_jma(champs[1]),
                                  "contrat": champs[2], "commune": champs[4], "url": SPIE + _html.unescape(a.group(1))}
        if len(offres) >= total or len(offres) == avant or page >= 30:
            break
        page += 1
    if len(offres) != total:
        raise Panne("%d offres lues sur %d" % (len(offres), total))
    return list(offres.values())

# (nom dans le mail, code des references, employeur, lecteur,
#  reperes du texte utile dans la fiche)
SITES = [
    ("Site SPIE", "SPIE-SITE", "SPIE", spie, ("Votre mission", "Des offres pourraient vous intéresser")),
]
