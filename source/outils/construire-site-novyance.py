#!/usr/bin/env python3
"""Novyance · construit le site statique novyance.fr (hors Shopify) pour GitHub Pages.

Usage : python3 outils/construire-site-novyance.py <dossier de sortie> [--tout]

Sources : theme-v18/templates (accueil, sites, apporteurs, recommandé, exemple), puis theme/ pour le reste
(outils métier, démos, blog, extraits). Les articles viennent de seo/articles (*.json + *.html).
Sans --tout, seuls les articles dont la date de parution est passée sont publiés (reconstruire chaque jour).
Rien n'est envoyé nulle part : le script ne fait qu'écrire des fichiers dans le dossier de sortie.
"""
import datetime, html, json, re, shutil, sys
import urllib.parse
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SITE = "https://novyance.fr"
CONTACT_URL = "https://sqxlavinbiryvmblmtse.supabase.co/functions/v1/contact"
# Mesure d'audience GoatCounter (sans cookies, sans bandeau) : code du site créé sur goatcounter.com. Vide = rien n'est ajouté.
GOATCOUNTER = "novyance"
# Clé IndexNow (publique par principe) : prouve à Bing que les adresses signalées viennent bien du site.
INDEXNOW = "7c1e94b0d2f64a3f9b58e0a6c3d7125e"
PARIS = datetime.timezone(datetime.timedelta(hours=1))

# gabarit -> adresse (mêmes adresses que sur Shopify, pour ne rien casser)
PAGES = {
    "theme-v18/templates/index.liquid": "/",
    "theme-v18/templates/page.sites.liquid": "/pages/site-internet",
    "theme-v18/templates/page.apporteurs.liquid": "/pages/apporteurs-affaires",
    "theme-v18/templates/page.recommande.liquid": "/pages/recommande",
    "theme-v18/templates/page.exemple.liquid": "/pages/exemple",
    "theme/templates/page.outils-metier.liquid": "/pages/outils-metier",
    "theme/templates/page.demo-atelier.liquid": "/pages/demo-atelier",
    "theme/templates/page.demo-commercial.liquid": "/pages/demo-commercial",
    "theme/templates/page.demo-pilotage.liquid": "/pages/demo-pilotage",
}
# pages dont le texte vit dans Shopify : copie du site en ligne (seo/live), nettoyée des scripts Shopify
LIVE = {
    "seo/live/pages_site-internet-artisan.html": "/pages/site-internet-artisan",
    "seo/live/pages_automatisation-ia-entreprise.html": "/pages/automatisation-ia-entreprise",
    "seo/live/pages_application-pilotage-sur-mesure.html": "/pages/application-pilotage-sur-mesure",
    "seo/live/pages_crm-sur-mesure.html": "/pages/crm-sur-mesure",
    "seo/live/pages_prospection-automatisee.html": "/pages/prospection-automatisee",
    "seo/live/pages_mentions-legales.html": "/pages/mentions-legales",
}
# adresses courtes -> vraie page (GitHub Pages ne fait pas de redirection : page qui renvoie aussitôt, hors plan du site)
REDIRECTIONS = {
    "/pages/contact": "/#appel",
}
ASSETS = ["theme/assets", "theme-v18/assets"]  # le second écrase le premier
# gardés dans les sources (anciens accueils) mais appelés par aucune page : jamais publiés
NON_PUBLIES = {"nv-bot.js", "nv-resto-duo.jpg", "nv-resto-sweat.jpg", "novyance-ref-gota-2.jpg",
               "novyance-ref-gota-2.webp", "novyance-ref-vangart-2.jpg", "novyance-ref-vangart-2.webp"}
ENTETE_FORM = ' method="post" action="%s" data-nv-contact' % CONTACT_URL


def lire(chemin):
    return (RACINE / chemin).read_text(encoding="utf-8")


def liquid(t, url, snippets=True):
    """Traduit les quelques balises Liquid utilisées par les gabarits en HTML fixe."""
    t = re.sub(r"\{%-?\s*comment\s*-?%\}.*?\{%-?\s*endcomment\s*-?%\}", "", t, flags=re.S)
    t = re.sub(r"\{%-?\s*(layout none|raw|endraw)\s*-?%\}", "", t)
    t = re.sub(r"\{%-?\s*assign [^%]*?-?%\}", "", t)
    if snippets:
        t = re.sub(r"\{%-?\s*render 'nv-parrainage-styles'\s*-?%\}", lambda m: liquid(lire("theme/snippets/nv-parrainage-styles.liquid"), url, False), t)
        t = re.sub(r"\{%-?\s*render 'nv-mnav'\s*-?%\}", lambda m: liquid(lire("theme/snippets/nv-mnav.liquid"), url, False), t)
    t = t.replace("{{ content_for_header }}", "")
    # gabarit « outils métier » : titre, description et adresse viennent de la page Shopify, on garde les valeurs par défaut
    t = re.sub(r"\{\{\s*page\.metafields\.[a-z_.]+\s*\|\s*default:\s*'((?:[^'\\]|\\.)*)'\s*\}\}", r"\1", t)
    t = t.replace("{{ shop.url | append: page.url | json }}", json.dumps(SITE + url)).replace("{{ shop.url }}{{ page.url }}", SITE + url)
    t = re.sub(r"\{%\s*if form\.posted_successfully\s*%\}.*?\{%\s*endif\s*%\}", "", t, flags=re.S)
    t = t.replace("{{ canonical_url }}", SITE + url)
    t = re.sub(r"\{\{\s*'([^']+)'\s*\|\s*asset_url\s*\|\s*prepend:\s*'https?:'\s*\|\s*json\s*\}\}", lambda m: json.dumps(SITE + "/assets/" + m.group(1)), t)
    t = re.sub(r"\{\{\s*'([^']+)'\s*\|\s*asset_url(?:\s*\|\s*prepend:\s*'https?:')?\s*\}\}", r"/assets/\1", t)
    t = t.replace("{{ shop.url | append: blog.url | json }}", json.dumps(SITE + "/blogs/blog"))
    # formulaires de contact Shopify -> formulaire envoyé à Supabase (voir assets/nv-contact.js)
    t = re.sub(r"\{%-?\s*form 'contact',\s*id:\s*'([^']+)'(?:,\s*class:\s*'([^']+)')?\s*-?%\}",
               lambda m: '<form id="%s"%s%s>' % (m.group(1), ' class="%s"' % m.group(2) if m.group(2) else "", ENTETE_FORM), t)
    t = re.sub(r"\{%-?\s*endform\s*-?%\}", "</form>", t)
    t = re.sub(r"\{%-?\s*if form\.posted_successfully\?\s*-?%\}.*?\{%-?\s*endif\s*-?%\}", "", t, flags=re.S)
    t = re.sub(r"\{%-?\s*if form\.errors\s*-?%\}(.*?)\{%-?\s*endif\s*-?%\}", r'<span hidden data-err>\1</span>', t, flags=re.S)
    # accueil : lien blog et mentions légales (la page « mentions-legales » Shopify n'existe pas : fenêtre intégrée)
    t = re.sub(r"\{%\s*if nvblog\.articles_count > 0\s*%\}(.*?)\{%\s*endif\s*%\}", lambda m: m.group(1).replace("{{ nvblog.url }}", "/blogs/blog"), t, flags=re.S)
    t = re.sub(r"\{%\s*if ml\.published_at.*?%\}.*?\{%\s*else\s*%\}(.*?)\{%\s*endif\s*%\}", r"\1", t, flags=re.S)
    t = re.sub(r"\{%\s*if ml\.published_at[^%]*%\}.*?\{%\s*endif\s*%\}", "", t, flags=re.S)
    t = t.replace("Shopify International Ltd, Victoria Buildings, 1-2 Haddington Road, Dublin 4, D04 XN32, Irlande.",
                  "GitHub, Inc., 88 Colin P. Kelly Jr. Street, San Francisco, CA 94107, États-Unis.")
    return t


def nettoyer(t, url):
    """Page rendue par Shopify -> HTML propre : sans scripts, métas et liens Shopify, formulaires vers Supabase."""
    def script(m):
        attrs, corps = m.group(1), m.group(2)
        return m.group(0) if ("ld+json" in attrs or "nvb" in corps or "nv-exemple" in corps) else ""
    t = re.sub(r"<script([^>]*)>(.*?)</script>", script, t, flags=re.S)
    t = re.sub(r'<link rel="ucp"[^>]*>', "", t)
    t = re.sub(r"<(?:link|meta)[^>]*(?:shopify|shopifysvc|/cdn/shopifycloud)[^>]*>", "", t)
    t = re.sub(r"<shopify-[a-z-]+[^>]*>.*?</shopify-[a-z-]+>|<shopify-[a-z-]+[^>]*/?>", "", t, flags=re.S)
    t = re.sub(r"(?:https?:)?//novyance\.fr/cdn/shop/t/\d+/assets/([^\"'?\s]+)(?:\?[^\"'\s]*)?", r"/assets/\1", t)
    t = re.sub(r'<form method="post" action="/contact[^"]*"([^>]*)>', lambda m: "<form" + m.group(1).replace(' accept-charset="UTF-8"', "") + ENTETE_FORM + ">", t)
    t = re.sub(r'<input type="hidden" name="(?:form_type|utf8)"[^>]*>', "", t)
    t = t.replace("Shopify International Ltd, Victoria Buildings, 1-2 Haddington Road, Dublin 4, D04 XN32, Irlande.",
                  "GitHub, Inc., 88 Colin P. Kelly Jr. Street, San Francisco, CA 94107, États-Unis.")
    if "</body>" in t:
        t = t.replace("</body>", '<script src="/assets/nv-contact.js" defer></script>\n</body>', 1)
    return t


MENU = """<nav class="nvm" id="nvm" aria-label="Menu">
  <a href="/">Accueil</a>
  <a href="/pages/prospection-automatisee">Prospection<small>On cherche vos clients professionnels</small></a>
  <a href="/pages/gestion-e-commerce">E-commerce<small>On crée et on gère votre boutique en ligne</small></a>
  <a href="/pages/site-internet">Sites internet<small>À partir de 400 €, en ligne en 10 jours ouvrés</small></a>
  <a href="/pages/outils-metier">Outils sur mesure<small>À partir de 590 €, puis 89 € par mois</small></a>
  <a href="/pages/automatisation-ia-entreprise">Automatisation et IA<small>Ce qui se répète, on l'automatise</small></a>
  <a href="/pages/nos-services">Tous nos services<small>La liste complète, avec les prix</small></a>
  <a href="/blogs/blog">Blog</a>
  <div class="nvm-ct">
    <a href="tel:+33786523681" class="nvm-tel">07 86 52 36 81</a>
    <a href="/#appel" class="nvm-go">Parlons-en</a>
  </div>
</nav>"""
# pied de page commun : les deux axes d'abord, puis le reste (mêmes liens sur toutes les pages)
PIED = [("/pages/prospection-automatisee", "Agence de prospection B2B"), ("/pages/agence-prospection-b2b-lyon", "Prospection à Lyon"),
        ("/pages/commercial-externalise", "Commercial externalisé"), ("/pages/trouver-des-revendeurs", "Trouver des revendeurs"),
        ("/pages/trouver-clients-climatisation", "Clients en climatisation"), ("/pages/trouver-clients-entreprise-nettoyage", "Contrats de nettoyage"),
        ("/pages/trouver-clients-production-video", "Clients en vidéo"),
        ("/pages/gestion-e-commerce", "Gestion e-commerce"), ("/pages/agence-e-commerce-lyon", "Agence e-commerce à Lyon"),
        ("/pages/agence-shopify-lyon", "Agence Shopify à Lyon"), ("/pages/creation-site-e-commerce", "Création de site e-commerce"),
        ("/pages/referencement-shopify", "Référencement Shopify"), ("/pages/vendre-sur-amazon", "Vendre sur Amazon"),
        ("/pages/a-propos", "Qui est Novyance"), ("/pages/logiciel-traiteur", "Logiciel pour traiteur"),
        ("/pages/nos-services", "Tous nos services"), ("/pages/standard-telephonique-ia", "Standard téléphonique IA"),
        ("/pages/avis-google-et-relance-clients", "Avis Google et relance clients"), ("/pages/formation-ia-entreprise-lyon", "Formation IA à Lyon"),
        ("/pages/prospection-marque-blanche", "Prospection pour les agences"), ("/pages/fiches-produits-shopify", "Fiches produits Shopify"),
        ("/pages/logiciel-relance-devis", "Relance de devis"), ("/pages/gestion-revendeurs", "Gestion des revendeurs"),
        ("/pages/sav-externalise", "SAV externalisé"), ("/pages/reponse-appels-offres", "Réponse aux appels d'offres"),
        ("/pages/facture-electronique-tpe", "Facture électronique"),
        ("/pages/dossier-rge", "Dossier RGE"), ("/pages/travailler-avec-les-syndics", "Travailler avec les syndics"),
        ("/pages/artisans-mairies", "Travailler avec les mairies"), ("/pages/commerces-repris", "Commerces repris"),
        ("/pages/gestion-reseaux-sociaux", "Gestion des réseaux sociaux"), ("/pages/boutique-en-ligne-commercant", "Boutique en ligne pour commerçant"), ("/pages/site-internet", "Sites internet")]
# pages écrites mais pas encore proposées (« attente » dans seo/axes) : construites seulement avec --tout, sans aucun lien vers elles sinon
ATTENTE = set() if "--tout" in sys.argv else {d["url"] for d in (json.loads(f.read_text(encoding="utf-8")) for f in (RACINE / "seo/axes").glob("*.json")) if d.get("attente")}
PIED = [x for x in PIED if x[0] not in ATTENTE]


def deux_axes(t):
    """Menu téléphone, en-tête et pied de page communs : la prospection et l'e-commerce visibles partout."""
    t = re.sub(r'<nav class="nvm".*?</nav>', lambda m: MENU, t, count=1, flags=re.S)
    haut = '<a href="/pages/prospection-automatisee">Prospection</a>\n      <a href="/pages/gestion-e-commerce">E-commerce</a>'
    def entete(m):
        h = m.group(0)
        if "/pages/gestion-e-commerce" in h.split('<nav class="nvm"')[0]:
            return h
        h = re.sub(r'<a href="/">(?:Accueil|Prospection)</a>', haut, h, count=1) if re.search(r'<div class="rt">\s*<a href="/">', h) else h.replace('<div class="rt">', '<div class="rt">\n      ' + haut, 1)
        return h
    t = re.sub(r'<header>.*?</header>', entete, t, count=1, flags=re.S)
    # le même menu du haut partout : quatre liens, puis le bouton de la page
    menu_haut = ('<a href="/pages/prospection-automatisee">Prospection</a>\n      <a href="/pages/gestion-e-commerce">E-commerce</a>\n      '
                 '<a href="/pages/site-internet">Sites</a>\n      <a href="/pages/nos-services">Tous nos services</a>\n      ')
    t = re.sub(r'(<header>.*?<div class="rt">\s*)((?:<a (?![^>]*class="btn")[^>]*>[^<]*</a>\s*)+)(?=<a [^>]*class="btn")',
               lambda m: m.group(1) + menu_haut if "/pages/prospection-automatisee" in m.group(2) else m.group(0), t, count=1, flags=re.S)
    return re.sub(r'<footer.*?</footer>', lambda m: pied_de_page(), t, count=1, flags=re.S)


# pied de page rangé par besoin, le même partout (accueil compris)
COLONNES = [
    ("Trouver des clients", ["prospection-automatisee", "agence-prospection-b2b-lyon", "commercial-externalise", "trouver-des-revendeurs", "reponse-appels-offres", "prospection-marque-blanche",
                             "travailler-avec-les-syndics", "artisans-mairies", "commerces-repris",
                             "trouver-clients-climatisation", "trouver-clients-entreprise-nettoyage", "trouver-clients-production-video"]),
    ("Vendre en ligne", ["gestion-e-commerce", "creation-site-e-commerce", "agence-e-commerce-lyon", "agence-shopify-lyon", "referencement-shopify", "fiches-produits-shopify", "vendre-sur-amazon"]),
    ("Gagner du temps", ["gestion-revendeurs", "sav-externalise", "logiciel-relance-devis", "facture-electronique-tpe", "dossier-rge", "formation-ia-entreprise-lyon", "logiciel-traiteur", "standard-telephonique-ia"]),
    ("Être visible près de chez vous", ["site-internet", "avis-google-et-relance-clients", "gestion-reseaux-sociaux", "boutique-en-ligne-commercant"]),
]


def pied_de_page():
    noms = dict(PIED)
    lien = lambda u, l: '<li><a href="%s">%s</a></li>' % (u, l)
    cols = [(titre, [("/pages/" + s, noms["/pages/" + s]) for s in slugs if "/pages/" + s in noms]) for titre, slugs in COLONNES]
    cols[2][1].extend([("/pages/outils-metier", "Outils sur mesure"), ("/pages/automatisation-ia-entreprise", "Automatisation et IA")])
    cols.append(("Novyance", [("/pages/nos-services", "Tous nos services"), ("/pages/a-propos", "Qui est Novyance"), ("/blogs/blog", "Blog"),
                              ("/pages/apporteurs-affaires", "Devenir apporteur d'affaires"), ("mailto:contact@novyance.fr", "contact@novyance.fr"), ("tel:+33786523681", "07 86 52 36 81")]))
    return ('<footer class="pied"><style>'
            '.pied{padding:48px 0 32px;font-size:14px}.pied .wrap{display:block;border-top:0}.pied nav{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:32px 24px}'
            '.pied b{display:block;font-size:15px;margin-bottom:8px}.pied ul{list-style:none;margin:0;padding:0}.pied li{margin:0;padding:0}'
            '.pied a{color:inherit;text-decoration:none;display:inline-flex;align-items:center;min-height:32px;line-height:1.3}.pied a:hover{text-decoration:underline;color:inherit}'
            '.pied .bas{margin:32px 0 0;padding-top:18px;border-top:1px solid color-mix(in srgb,currentColor 25%%,transparent);font-size:13px;line-height:2}'
            '@media (max-width:1100px){.pied nav{grid-template-columns:repeat(3,minmax(0,1fr))}}@media (max-width:860px){.pied nav{grid-template-columns:repeat(2,minmax(0,1fr))}.pied a{min-height:40px}}</style>'
            '<div class="wrap"><nav aria-label="Toutes les pages">%s</nav>'
            '<p class="bas">Novyance, Lyon 7e · SIRET 940 553 043 00032 · TVA non applicable, art. 293 B du CGI · <a href="/pages/mentions-legales">Mentions légales</a> · <a href="/pages/cgv">CGV</a> · <a href="/pages/confidentialite">Confidentialité</a></p></div></footer>'
            % "".join('<div><b>%s</b><ul>%s</ul></div>' % (x, "".join(lien(u, l) for u, l in y)) for x, y in cols))


# WhatsApp : lien direct vers Aurélien avec un début de message. Aucun script WhatsApp sur le site, juste un lien.
WA_URL = "https://wa.me/33786523681?text=" + urllib.parse.quote("Bonjour Aurélien, je vous écris depuis novyance.fr. Mon besoin : ")
WA_LIEN = 'href="%s" target="_blank" rel="noopener" data-goatcounter-click="clic-whatsapp"' % WA_URL
WA_ICONE = '<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden="true"><path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413Z"/></svg>'
TEL_ICONE = '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/></svg>'


def whatsapp(t):
    """WhatsApp à côté du téléphone : barre du bas sur téléphone, menu, bloc « C'est Aurélien qui vous répond » et pied de page."""
    tel = '<a href="tel:+33786523681"'
    t = re.sub(r'(<div class="mbar"[^>]*>)<a href="tel:\+33786523681" class="t">Appeler</a>', lambda m: '<style>@media (max-width:760px){.mbar{grid-template-columns:48px 48px 1fr!important}.mbar .g{white-space:nowrap}}@media (max-width:359px){.mbar .g{font-size:14px}}</style>' + m.group(1)
               + tel + ' class="t" aria-label="Appeler Aurélien">' + TEL_ICONE + '</a><a ' + WA_LIEN + ' class="t" aria-label="Écrire sur WhatsApp">' + WA_ICONE + '</a>', t, count=1)
    t = t.replace(tel + ' class="nvm-tel">07 86 52 36 81</a>', tel + ' class="nvm-tel">07 86 52 36 81</a>\n    <a ' + WA_LIEN + ' class="nvm-tel">WhatsApp</a>', 1)
    t = t.replace("Ou appelez-le : " + tel + ">07 86 52 36 81</a>", tel + ">07 86 52 36 81</a> ou <a " + WA_LIEN + ">WhatsApp</a>")
    t = t.replace("Une question ? " + tel + ">07 86 52 36 81</a>", "Une question ? " + tel + ">07 86 52 36 81</a> ou <a " + WA_LIEN + ">WhatsApp</a>")
    t = t.replace(tel + ' class="ph">07 86 52 36 81</a>', tel + ' class="ph">07 86 52 36 81</a><a ' + WA_LIEN + ' class="ph">WhatsApp</a><style>.f-sub .btn{font-family:inherit}</style>')
    t = t.replace('<a class="tel" href="tel:+33786523681">07 86 52 36 81</a>', '<a class="tel" href="tel:+33786523681">07 86 52 36 81</a><a ' + WA_LIEN + ' style="display:flex;width:max-content;align-items:center;gap:8px;min-height:44px;margin:2px 0 6px;font-weight:600;color:inherit">' + WA_ICONE + 'Écrire sur WhatsApp</a>')
    return t.replace("<li>" + tel + ">07 86 52 36 81</a></li>", "<li>" + tel + ">07 86 52 36 81</a></li><li><a " + WA_LIEN + ">WhatsApp</a></li>", 1)


def insecables(t):
    """Espace insécable avant ? ! : ; » € % et après « : ces signes ne passent jamais seuls à la ligne. Le code et les attributs ne bougent pas."""
    bouts, brut = re.split(r"(<[^>]*>)", t), 0
    for i, b in enumerate(bouts):
        if i % 2:
            brut += 1 if re.match(r"<(script|style|textarea|pre)\b", b) else -1 if re.match(r"</(script|style|textarea|pre)>", b) else 0
        elif not brut:
            bouts[i] = re.sub(r"« ", "«\u00a0", re.sub(r" (?=[?!:;»€%])", "\u00a0", b))
    return "".join(bouts)


def ecrire(sortie, url, contenu):
    contenu = insecables(contenu)
    # iPhone : Safari zoome dans un champ écrit en moins de 16 px, et les anciens Safari veulent le préfixe du flou
    if "ios-16" not in contenu:
        contenu = contenu.replace("</head>", '<style id="ios-16">@media (max-width:760px){input:not([type=checkbox]):not([type=radio]),textarea,select{font-size:16px!important}}</style></head>', 1)
    contenu = re.sub(r"-webkit-backdrop-filter:[^;}]*;", "", contenu)
    contenu = re.sub(r"(?<!-webkit-)backdrop-filter:(blur\([^)]*\)(?: saturate\([^)]*\))?)", r"-webkit-backdrop-filter:\1;backdrop-filter:\1", contenu)
    for u in ATTENTE:  # aucun lien vers une page en attente
        contenu = re.sub(r'<li><a href="%s">.*?</a></li>\s*' % re.escape(u), '', contenu, flags=re.S)
    if url != "/":  # l'accueil a son propre menu et son propre pied de page
        contenu = deux_axes(contenu)
    else:
        contenu = re.sub(r'<footer.*?</footer>', lambda m: pied_de_page(), contenu, count=1, flags=re.S)
    # textes secondaires assez foncés pour être lus (les pages reprises de Shopify gardaient un brun trop pâle)
    contenu = re.sub(r"(--(?:muted|soft)\s*:\s*rgba\(72,\s*39,\s*25,\s*)\.\d+\)", r"\1.78)", contenu)
    if not re.search(r"site-internet|boutique-en-ligne", url):
        contenu = contenu.replace('id="f-site"', 'id="f-page"').replace("#f-site", "#f-page").replace("getElementById('f-site')", "getElementById('f-page')")
    dest = sortie / url.strip("/") / "index.html" if url != "/" else sortie / "index.html"
    # anti-spam : chaque formulaire de contact reçoit le champ piège « _gotcha » s'il n'en a pas (la fonction contact l'ignore si rempli)
    piege = '<div style="position:absolute;left:-9999px" aria-hidden="true"><label>Ne pas remplir<input type="text" name="_gotcha" tabindex="-1" autocomplete="off"></label></div>'
    contenu = re.sub(r"(<form\b[^>]*data-nv-contact[^>]*>)(.*?)(</form>)",
                     lambda m: m.group(0) if "_gotcha" in m.group(2) else m.group(1) + m.group(2) + piege + m.group(3), contenu, flags=re.S)
    # image de partage : adresse complète (LinkedIn, WhatsApp et iMessage refusent une adresse relative)
    contenu = contenu.replace('content="https:/assets/', 'content="%s/assets/' % SITE).replace('content="/assets/', 'content="%s/assets/' % SITE)
    dest.parent.mkdir(parents=True, exist_ok=True)
    # x.html sert l'adresse officielle /pages/x ; /pages/x/ renvoie vers elle (Google comptait les deux adresses séparément)
    if url != "/":
        (dest.parent.parent / (dest.parent.name + ".html")).write_text(contenu, encoding="utf-8")
        contenu = renvoi(url)
    dest.write_text(contenu, encoding="utf-8")


def renvoi(cible):
    return ('<!doctype html><html lang="fr"><meta charset="utf-8"><title>Novyance</title>'
            '<link rel="canonical" href="%s%s"><script>location.replace("%s" + location.search + location.hash)</script>'
            '<meta http-equiv="refresh" content="0; url=%s"><p><a href="%s">Continuer vers la page</a></p></html>' % (SITE, cible, cible, cible, cible))


MESURE = [("On part de vous", "Votre métier, vos clients, vos mots. Pas un modèle qu'on recopie."), ("Le prix est écrit avant", "Vous recevez ce qu'on ferait, le prix et le délai. Vous dites oui ou non."),
          ("Vous validez tout", "Rien ne part et rien n'est publié sans votre accord."), ("Une seule personne", "Aurélien Ruotte suit votre dossier du début à la fin.")]
GALERIES = {
    "pages": ("Ce que reçoit chaque prospect", "Pas un lien vers votre site. Une page faite pour lui", "À vos couleurs, à son nom, avec ce que vous lui proposez. Et vous savez quand il la regarde.",
              [("nv-ex-traiteur-0.jpg", "maison-verdier.fr/cabinet-arvel", "Votre séminaire de mars, côté table.", "Préparé pour Julie", "#16261D", "#E2B04A", 1),
               ("nv-ex-lum-0.jpg", "atelier-brune.fr/hotel-des-cimes", "Des luminaires pour vos vingt-quatre chambres.", "Préparé pour Marc", "#0D3136", "#F0A35B", 0),
               ("nv-ex-agenc-0.jpg", "atelier-cassin.fr/brasserie-du-quai", "La Brasserie du Quai, refaite pour le printemps.", "Préparé pour Hélène", "#10151C", "#C9A063", 1)],
              ('/pages/prospection-automatisee#pages', "Voir la séquence complète")),
    "sites": ("Des sites qui vous ressemblent", "Pas un modèle recopié. Un site dessiné pour votre métier", "Vos couleurs, vos photos, vos mots. Lisible sur téléphone, fait pour être trouvé sur Google et dans les réponses des IA.",
              [("nv-ex-traiteur-0.jpg", "maison-verdier.fr", "Traiteur à Lyon, pour vos équipes.", "Maison Verdier", "#16261D", "#E2B04A", 1),
               ("nv-ex-lum-0.jpg", "atelier-brune.fr", "Luminaires faits à la main, à vos dimensions.", "Atelier Brune", "#0D3136", "#F0A35B", 0),
               ("nv-ex-agenc-0.jpg", "atelier-cassin.fr", "Restaurants et commerces, agencés sur mesure.", "Atelier Cassin", "#10151C", "#C9A063", 1)], None),
    "boutique": ("Une boutique qui donne envie", "Vos produits bien montrés, la commande en trois gestes", "Des fiches claires, de belles photos, le paiement en ligne. Vous êtes prévenu à chaque commande.",
                 [("nv-ex-lum-1.jpg", "Liseuse Refuge", "Laiton brossé", "à partir de 89 €"), ("nv-ex-agenc-2.jpg", "Bureau Arête", "Chêne massif", "à partir de 420 €"), ("nv-ex-agenc-3.jpg", "Horloge Cime", "Hêtre clair", "à partir de 64 €")], None),
    "posts": ("Vos réseaux, tenus chaque mois", "Un plan, vos photos, des publications qui partent à l'heure", "Vous envoyez vos photos par message. On écrit, vous validez, on publie.",
              [("nv-ex-traiteur-1.jpg", "Mardi 9 h", "Le menu du marché de la semaine."), ("nv-ex-traiteur-2.jpg", "Jeudi 12 h", "Un buffet pour quarante, installé en vingt minutes."), ("nv-ex-traiteur-3.jpg", "Samedi 18 h", "La grande table de vendredi soir.")], None)}


def galerie(nom):
    e = html.escape
    sur, h2, lead, items, lien = GALERIES[nom]
    if nom in ("pages", "sites"):
        corps = "".join('<figure class="gx-f%s" style="--c1:%s;--c2:%s"><p class="gx-b"><i></i><i></i><i></i><span>%s</span></p><div class="gx-h"><img src="/assets/%s" alt="" loading="lazy" width="750" height="450"><div><em>%s</em><b>%s</b></div></div></figure>'
                        % (" serif" if sf else "", c1, c2, e(u), img, e(k), e(t)) for img, u, t, k, c1, c2, sf in items)
    elif nom == "boutique":
        corps = "".join('<figure class="gx-pr"><img src="/assets/%s" alt="%s" loading="lazy" width="640" height="480"><figcaption><b>%s</b><span>%s</span><em>%s</em></figcaption><i>Ajouter au panier</i></figure>' % (img, e(n), e(n), e(x), e(p)) for img, n, x, p in items)
        corps += '<p class="gx-t" aria-hidden="true"><em>✓</em><span><b>Nouvelle commande</b><small>2 articles, payée en ligne</small></span></p>'
    else:
        corps = "".join('<figure class="gx-po"><img src="/assets/%s" alt="" loading="lazy" width="640" height="480"><figcaption><em>%s</em><span>%s</span></figcaption></figure>' % (img, e(q), e(t)) for img, q, t in items)
    return ('<section class="gx gx-%s"><div class="wrap"><p class="gx-s">%s</p><h2>%s<span class="dot">.</span></h2><p class="gx-l">%s</p><div class="gx-g">%s</div><p class="gx-m"><b>Exemples fictifs</b> Noms et prix inventés. %s</p></div></section>'
            % (nom, e(sur), e(h2), e(lead), corps, '<a href="%s">%s</a>' % lien if lien else "Le vôtre est dessiné pour vous."))


def bande_mesure(points=MESURE):
    e = html.escape
    return ('<section class="mes mes-n"><div class="wrap"><h2>Toujours sur mesure<span class="dot">.</span></h2><ul>%s</ul></div></section>' % "".join("<li><b>%s</b>%s</li>" % (e(x), e(y)) for x, y in points))


def galerie_pour(url, axe):
    if url == "/pages/gestion-reseaux-sociaux":
        return "posts"
    if axe == "ecommerce" or url in ("/pages/fiches-produits-shopify", "/pages/gestion-revendeurs"):
        return "boutique"
    if axe == "prospection" or url in ("/pages/prospection-marque-blanche", "/pages/travailler-avec-les-syndics", "/pages/artisans-mairies", "/pages/commerces-repris"):
        return "pages"
    return None

CSS_GX = r"""
.gx{padding:clamp(44px,6vw,84px) 0 0}.gx-s{font-size:13px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--accent-d);margin:0 0 10px}.gx-l{max-width:60ch;margin:14px 0 0;color:var(--muted);font-size:clamp(16px,1.4vw,19px);line-height:1.5}
.gx-g{position:relative;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:clamp(12px,1.8vw,24px);margin-top:clamp(24px,3vw,40px)}.gx figure{margin:0}
.gx-f{border-radius:18px;overflow:hidden;background:#fff;box-shadow:0 40px 70px -44px rgba(72,39,25,.6);transition:transform .35s cubic-bezier(.2,1.3,.4,1)}.gx-f:hover{transform:translateY(-8px) rotate(-.6deg)}
.gx-f:nth-child(2){transform:translateY(22px)}.gx-f:nth-child(2):hover{transform:translateY(12px) rotate(.6deg)}
.gx-b{display:flex;align-items:center;gap:5px;margin:0;padding:9px 12px;background:#F1EAE4}.gx-b i{width:8px;height:8px;border-radius:50%;background:#D8CCC3}.gx-b i:first-child{background:var(--accent)}
.gx-b span{flex:1;margin-left:8px;padding:5px 12px;border-radius:99px;background:#fff;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.gx-h{position:relative;aspect-ratio:4/3.4;overflow:hidden;background:var(--c1)}.gx-h img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transition:transform 1.2s}.gx-f:hover img{transform:scale(1.08)}
.gx-h::after{content:"";position:absolute;inset:0;background:linear-gradient(0deg,color-mix(in srgb,var(--c1) 94%,transparent) 8%,color-mix(in srgb,var(--c1) 30%,transparent) 70%)}
.gx-h div{position:absolute;z-index:1;left:0;right:0;bottom:0;padding:clamp(14px,1.8vw,22px);display:grid;gap:8px;color:#fff}
.gx-h em{font-style:normal;font-size:11px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--c2)}.gx-h b{font:700 clamp(18px,1.9vw,25px)/1.1 var(--f-display);letter-spacing:-.02em}.gx-f.serif b{font-family:Georgia,"Times New Roman",serif;font-weight:500}
.gx-pr,.gx-po{position:relative;border-radius:20px;overflow:hidden;background:#fff;box-shadow:0 30px 60px -44px rgba(72,39,25,.6);transition:transform .35s cubic-bezier(.2,1.3,.4,1)}.gx-pr:hover,.gx-po:hover{transform:translateY(-8px)}
.gx-pr img,.gx-po img{width:100%;height:auto;aspect-ratio:4/3;object-fit:cover;display:block}
.gx-pr figcaption{display:grid;grid-template-columns:1fr auto;gap:2px 10px;padding:16px 18px 8px}.gx-pr b{font:700 18px/1.2 var(--f-display)}.gx-pr span{grid-row:2;color:var(--muted);font-size:14px}.gx-pr em{grid-row:1/3;align-self:center;font-style:normal;font-weight:700;font-size:15px}
.gx-pr i{display:block;margin:8px 18px 18px;padding:12px;border-radius:99px;background:var(--ink);color:#fff;font-style:normal;font-weight:700;font-size:14.5px;text-align:center}
.gx-t{position:absolute;right:-6px;top:-18px;display:flex;align-items:center;gap:12px;margin:0;padding:12px 18px 12px 12px;border-radius:18px;background:#fff;box-shadow:0 24px 50px -20px rgba(72,39,25,.6);animation:gx-t 4.5s cubic-bezier(.2,1.5,.35,1) infinite}
.gx-t em{display:grid;place-items:center;width:38px;height:38px;border-radius:50%;background:#2F8F5B;color:#fff;font-style:normal;font-weight:800}.gx-t span{display:grid;gap:2px;font-size:14px}.gx-t small{color:var(--muted);font-size:12.5px}
@keyframes gx-t{0%,12%{opacity:0;transform:translateY(-16px) scale(.9)}20%,86%{opacity:1;transform:none}94%,100%{opacity:0;transform:translateY(-10px)}}
.gx-po figcaption{display:grid;gap:8px;padding:14px 18px 18px;font-size:15px;line-height:1.4}.gx-po em{justify-self:start;font-style:normal;font-size:12px;font-weight:700;padding:6px 11px;border-radius:99px;background:#EAF5EE;color:#2F8F5B}.gx-po em::before{content:"Programmé · "}
.gx-m{margin:clamp(34px,4vw,48px) 0 0;font-size:13.5px;color:var(--muted)}.gx-m b{color:var(--ink2,var(--ink));margin-right:8px}.gx-m a{color:inherit;font-weight:700}
.mes-n{padding-top:clamp(44px,6vw,84px)}
@media (max-width:860px){.gx-g{grid-template-columns:minmax(0,1fr)}.gx-f:nth-child(2){transform:none}.gx-t{right:8px;top:-22px}.gx-h{aspect-ratio:16/10}}
@media (prefers-reduced-motion:reduce){.gx-t{animation:none}}
"""


CSS_MES = r""".mes{padding:clamp(48px,6vw,88px) 0 0}.mes ul{list-style:none;margin:clamp(22px,3vw,36px) 0 0;padding:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0 clamp(18px,3vw,40px);border-top:2px solid var(--ink2)}
.mes li{padding:22px 0;color:var(--muted);line-height:1.5}.mes li b{display:block;font:700 19px/1.2 var(--f-display);color:var(--ink2);margin-bottom:8px}
@media (max-width:960px){.mes ul{grid-template-columns:repeat(2,minmax(0,1fr))}}@media (max-width:640px){.mes ul{grid-template-columns:minmax(0,1fr)}}
"""

def prospection_v2(t):
    """Page prospection : la méthode et la vitrine des pages de l'accueil, insérées sous l'en-tête."""
    acc = lire("theme-v18/templates/index.liquid")
    def bout(debut, fin):
        i = acc.index(debut); return acc[i:acc.index(fin, i)]
    def section(debut):
        i = acc.index(debut); return acc[i:acc.index("</section>", i) + 10]
    meth = section('<section class="meth" id="methode"')
    vit = section('<section class="vit" id="pages"').replace("01 · Le plus demandé : trouver des clients", "La page que reçoit votre prospect")
    css = bout("/* v4 : la méthode */", "/* v4 : le catalogue */") + bout("/* v5 : la vitrine des pages */", "</style>")
    js = bout('<script id="nv-vitrine">', '<script id="nv-labo">')
    sections = (vit + meth).replace('class="wrap"', 'class="nvw"')
    base = (":root{--accent:#FF681F;--accent-d:#C2470F;--good:#2F8F5B;--card:#fff;--r:20px;--f-display:'Space Grotesk','Helvetica Neue',Arial,sans-serif;--f-body:'DM Sans','Helvetica Neue',Arial,sans-serif}"
            "html{overflow-x:clip}.nvw{max-width:1180px;margin:0 auto;padding:0 28px}.nv2 h2{font:700 clamp(30px,4.4vw,52px)/1.04 var(--f-display);letter-spacing:-.03em;margin:0}.nv2 h3{margin:0}.nv2 p{margin:0}"
            ".nv2 .dot{color:var(--accent)}.sec-head{display:grid;gap:18px;max-width:820px;margin-bottom:clamp(28px,4vw,48px)}.nv2 .sur{font-size:13px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--accent-d)}"
            ".nv2 .lead{font-size:clamp(17px,1.5vw,20px);line-height:1.5;max-width:60ch}.nv2 .mini{font-size:13.5px;color:var(--muted)}.nv2 section{margin:0}.hd{padding-bottom:44px}"
            ".hd h1{font-size:clamp(30px,4.2vw,48px);line-height:1.06;letter-spacing:-.03em}.hd-p{list-style:none;margin:22px 0 0;padding:0;display:flex;flex-wrap:wrap;gap:8px}"
            ".hd-p li{padding:9px 15px;border-radius:99px;background:#fff;font-size:14.5px;font-weight:600;box-shadow:inset 0 0 0 1.5px var(--hair)}.hd-p li::before{content:'✓ ';color:var(--accent-d)}.devis-m b{color:var(--ink)}"
            "@media (max-width:640px){.nvw{padding:0 20px}}")
    css, js = liquid(css, "/pages/prospection-automatisee"), liquid(js, "/pages/prospection-automatisee")
    t = t.replace("</style>", base + css + "</style>", 1)
    t = t.replace('<main class="wrap">', '<main><div class="wrap">', 1)
    assert t.count('<div class="rte">') == 1 and t.count("</main>") == 1
    t = t.replace('<div class="rte">', '</div><div class="nv2">' + sections + '</div><div class="wrap"><div class="rte">', 1).replace("</main>", "</div></main>", 1)
    for a, b in (
        ("Prospection commerciale à la commission : on cherche, vous rencontrez les intéressés", "Prospection commerciale à la commission. On cherche vos clients un par un, vous rencontrez les intéressés"),
        ("Vous n'avez ni commercial ni soirées à y passer. Novyance fait de la prospection automatisée pour les TPE et PME qui vendent aux pros : nos agents IA cherchent et écrivent en votre nom, Aurélien répond aux intéressés. À la commission, vous payez 490 € au lancement, puis 15 % des ventes signées. Ou un prix fixe, dès 390 € par mois.",
         "Pas un mail envoyé à mille adresses. On choisit chaque entreprise, on lui écrit en votre nom, et elle reçoit une page faite pour elle, à vos couleurs. Vous savez qui l'a ouverte. On relance au bon moment, et vous rencontrez les intéressés.</p><ul class=\"hd-p\"><li>Une recherche entreprise par entreprise</li><li>Une page à son nom pour chaque prospect</li><li>Vous savez qui l'a ouverte</li><li>Payé en partie sur vos ventes signées</li></ul><p hidden>"),
        ('<h2 id="prix">Le prix</h2>', '<h2 id="prix">Le prix</h2><p><strong>Toujours sur mesure.</strong> Ce sont des prix de départ. Le vôtre dépend de ce que vous vendez et à qui : il est écrit avant de commencer.</p>'),
        ("<h2>Qui fait le travail : des agents, et une personne qui répond</h2>", "<h2>Qui fait le travail</h2>"),
        ("<strong>Les agents.</strong> Chacun a une tâche précise. L'un cherche des entreprises, un autre vérifie les informations, un autre écrit.", "<strong>Nos outils.</strong> Ils lisent l'actualité et le site de chaque entreprise, vérifient les informations et préparent le message et la page."),
    ):
        assert t.count(a) == 1, a[:50]
        t = t.replace(a, b, 1)
    t = t.replace("Un agent IA prépare et envoie les messages.", "Nos outils préparent et envoient les messages, à partir de ce qu'on a lu sur chaque entreprise.")
    return t.replace("</body>", js + "</body>", 1)


def date_fr(d):
    return d.strftime("%d/%m/%Y")


def articles(tout):
    liste = []
    maintenant = datetime.datetime.now(PARIS)
    for j in sorted((RACINE / "seo/articles").glob("*.json")):
        meta = json.loads(j.read_text(encoding="utf-8"))
        corps = j.with_suffix(".html")
        if not corps.exists() or not meta.get("publishDate"):
            continue  # pas encore programmé
        d = datetime.datetime.fromisoformat(meta["publishDate"])
        if d > maintenant and not tout:
            continue
        champs = {m["key"]: m["value"] for m in meta.get("metafields", [])}
        liste.append({"handle": meta["handle"], "titre": meta["title"], "date": d, "resume": meta.get("summary", ""),
                      "maj": datetime.datetime.fromisoformat(meta["maj"] + "T09:00:00").replace(tzinfo=PARIS) if meta.get("maj") else d,
                      "titre_seo": champs.get("title_tag", meta["title"]), "desc": champs.get("description_tag", ""),
                      "corps": corps.read_text(encoding="utf-8")})
    return sorted(liste, key=lambda a: a["date"], reverse=True)


def texte(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def snippet(nom, url, **v):
    t = lire("theme/snippets/%s.liquid" % nom)
    if nom == "nv-blog-chrome":
        part = v["part"]
        t = re.sub(r"\{%\s*if part == 'header'\s*%\}(.*?)\{%\s*else\s*%\}(.*?)\{%\s*endif\s*%\}\s*$", lambda m: m.group(1) if part == "header" else m.group(2), t, flags=re.S)
        t = re.sub(r"\{%-?\s*assign ml.*?\{%\s*endif\s*%\}", "", t, flags=re.S)
    if nom == "nv-blog-head":
        t = re.sub(r"\{%-?\s*if current_page > 1\s*-?%\}.*?\{%-?\s*endif\s*-?%\}", "", t, flags=re.S)
    return liquid(t, url)


def page_article(a, tous):
    # articles « logiciel » : la demande se fait sur place ; les articles de prospection gardent l'exemple de l'accueil
    formulaire = '"/#haut"' in a["corps"] and "prospection" not in a["handle"]
    if formulaire:
        a = a | {"corps": a["corps"].replace('"/#haut"', '"#demande"').replace(" en trois questions</a>", " en deux lignes</a>")}
    t = lire("theme/templates/article.nv.liquid")
    url = "/blogs/blog/" + a["handle"]
    desc = a["desc"] or texte(a["resume"])[:158]
    ttl = a["titre_seo"]
    ld = lambda s: json.dumps(s, ensure_ascii=False)
    t = re.sub(r"\{%-?\s*assign (desc|ttl).*?-?%\}\n?", "", t)
    t = re.sub(r"\{% render 'nv-blog-head' %\}", lambda m: snippet("nv-blog-head", url), t)
    t = re.sub(r"\{% render 'nv-blog-chrome', part: '(\w+)' %\}", lambda m: snippet("nv-blog-chrome", url, part=m.group(1)), t)
    # image de couverture : aucune dans les sources, on retombe sur l'image de partage
    t = re.sub(r"\{% if article\.image %\}(.*?)\{% else %\}(.*?)\{% endif %\}", r"\2", t, flags=re.S, count=2)
    t = re.sub(r"\{% if article\.image %\}.*?\{% endif %\}", "", t, flags=re.S)
    t = re.sub(r"\{%-? assign rel = 0 -%\}.*?(?=\{% render 'nv-blog-chrome', part: 'footer' %\}|<footer|$)", lambda m: autres(a, tous), t, count=1, flags=re.S)
    iso = a["date"].strftime("%Y-%m-%dT%H:%M:%S%z")
    iso = iso[:-2] + ":" + iso[-2:]
    rempl = {"{{ ttl }}": html.escape(ttl), "{{ ttl | escape }}": html.escape(ttl), "{{ desc | escape }}": html.escape(desc),
             "{{ shop.url }}{{ article.url }}": SITE + url, "{{ article.title }}": html.escape(a["titre"]), "{{ article.title | json }}": ld(a["titre"]),
             "{{ desc | json }}": ld(desc), "{{ blog.url }}": "/blogs/blog", "{{ article.content }}": a["corps"],
             "{{ shop.url | append: article.url | json }}": ld(SITE + url)}
    for k, v in rempl.items():
        t = t.replace(k, v)
    t = re.sub(r"\{\{\s*article\.published_at \| date: '%Y-%m-%dT%H:%M:%S%z' \| json\s*\}\}", ld(iso), t)
    t = re.sub(r"\{\{\s*article\.updated_at \| date: '%Y-%m-%dT%H:%M:%S%z' \| json\s*\}\}", ld(max(a["maj"], a["date"]).isoformat()), t)
    t = re.sub(r"\{\{\s*article\.published_at \| date: '%d/%m/%Y'\s*\}\}", date_fr(a["date"]) + (" · mis à jour le " + date_fr(a["maj"]) if a["maj"].date() > a["date"].date() else ""), t)
    minutes = max(1, len(texte(a["corps"]).split()) // 220)
    t = re.sub(r"\{\{\s*article\.content \| strip_html.*?\}\}", str(minutes), t)
    t = re.sub(r"\{% if article\.excerpt != blank %\}(.*?)\{% endif %\}", lambda m: m.group(1).replace("{{ article.excerpt | strip_html }}", html.escape(texte(a["resume"]))), t, flags=re.S)
    if formulaire:
        t = t.replace('<div class="aut">', formulaire_article(a) + '\n  <div class="aut">', 1)
        t = t.replace("</body>", '<script src="/assets/nv-contact.js" defer></script>\n</body>', 1)
    faq = faq_article(a["corps"])
    if faq:
        bloc = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in faq]}
        t = t.replace("</head>", '<script type="application/ld+json">%s</script>\n</head>' % json.dumps(bloc, ensure_ascii=False), 1)
    # Google coupe vers 60 caractères : le nom de la marque ne s'ajoute que s'il tient
    if len(ttl) > 49:
        t = t.replace("<title>%s · Novyance</title>" % html.escape(ttl), "<title>%s</title>" % html.escape(ttl))
    t = t.replace("Il cherche des clients pour les petites entreprises, gère des boutiques en ligne", '<a href="/pages/prospection-automatisee">Il cherche des clients pour les petites entreprises</a>, <a href="/pages/gestion-e-commerce">gère des boutiques en ligne</a>')
    return liquid(t, url)


def formulaire_article(a):
    """Le lecteur décrit son besoin sans quitter l'article. id « cf » : le QG range la demande dans « outil sur mesure »."""
    return ('<section class="dem" id="demande"><h2>Et chez vous, ça se passe comment<span class="dot"> ?</span></h2>'
            '<p>Décrivez votre problème en deux lignes. Aurélien vous répond par mail sous 24 h ouvrées : ce qu\'on ferait, et à quel prix.</p>'
            '<form id="cf"%s data-merci="C\'est noté. Votre réponse arrive par mail sous 24 h ouvrées. Pensez à regarder dans vos indésirables.">'
            '<input type="hidden" name="contact[Demande]" value="Article : %s">'
            '<label for="d-txt">Votre problème</label><textarea id="d-txt" name="contact[body]" placeholder="Exemple : je refais tout à la main quand un client change d\'avis." required maxlength="900"></textarea>'
            '<label for="d-mail">Votre email</label><input id="d-mail" type="email" name="contact[email]" autocomplete="email" required>'
            '<button class="btn" type="submit">Envoyer ma demande</button><p class="mini">Vos coordonnées servent seulement à vous répondre.</p></form></section>'
            '<style>.dem{background:var(--white);border:1px solid var(--hair);border-radius:22px;padding:28px;margin:34px 0 10px;scroll-margin-top:90px}.dem h2{margin:0 0 8px;font-size:26px;line-height:1.2}.dem p{margin:0 0 16px;font-size:16px}'
            '.dem form{display:grid;gap:8px}.dem label{font-weight:600;font-size:15px}.dem textarea,.dem input[type=email]{width:100%%;box-sizing:border-box;font:inherit;font-size:16px;color:var(--ink);background:var(--bg);border:1px solid rgba(72,39,25,.5);border-radius:14px;padding:13px 15px;margin-bottom:8px}'
            '.dem textarea{min-height:110px;resize:vertical}.dem .btn{justify-self:start;font-family:inherit;font-size:16px;padding:14px 24px;min-height:48px}.dem .mini{font-size:13px;margin:4px 0 0;color:var(--muted)}.dem .ok-msg{font-weight:600;padding:12px 0}@media(max-width:600px){.dem{padding:22px 18px}.dem .btn{justify-self:stretch;justify-content:center}}</style>'
            % (ENTETE_FORM, html.escape(a["titre"][:70])))


def faq_article(corps):
    """Questions et réponses de la partie « Questions fréquentes » ou « FAQ » d'un article (h3 = question, paragraphes = réponse)."""
    m = re.search(r"<h2[^>]*>\s*(?:Questions fréquentes|FAQ)\s*</h2>(.*?)(?=<h2|$)", corps, flags=re.S)
    if not m:
        return []
    paires = re.findall(r"<h3[^>]*>(.*?)</h3>(.*?)(?=<h3|$)", m.group(1), flags=re.S)
    return [(texte(q), texte(r)) for q, r in paires if texte(q) and texte(r)]


def autres(a, tous):
    # les plus proches par les mots du titre et de l'adresse, puis les plus récents
    mots = lambda b: {m[:7] for m in re.findall(r"\w{5,}", (b["titre"] + " " + b["handle"].replace("-", " ")).lower())}
    ici = mots(a)
    reste = sorted((b for b in tous if b["handle"] != a["handle"]), key=lambda b: -len(ici & mots(b)))[:3]
    if not reste:
        return ""
    cartes = "".join('<a class="post" href="/blogs/blog/%s"><small>%s</small><b>%s</b><span>%s</span><em>Lire l\'article →</em></a>'
                     % (b["handle"], date_fr(b["date"]), html.escape(b["titre"]), html.escape(" ".join(texte(b["resume"]).split()[:26]))) for b in reste)
    return '<section class="wrap wide more"><h2>À lire aussi<span class="dot">.</span></h2><div class="posts">%s</div></section>\n' % cartes


def page_blog(tous):
    t = lire("theme/templates/blog.nv.liquid")
    url = "/blogs/blog"
    t = re.sub(r"\{% render 'nv-blog-head' %\}", lambda m: snippet("nv-blog-head", url), t)
    t = re.sub(r"\{% render 'nv-blog-chrome', part: '(\w+)' %\}", lambda m: snippet("nv-blog-chrome", url, part=m.group(1)), t)
    t = re.sub(r"\{% if current_page > 1 %\}.*?\{% endif %\}", "", t, flags=re.S)
    cartes = "".join('<a class="post" href="/blogs/blog/%s"><small>%s</small><b>%s</b><span>%s</span><em>Lire l\'article →</em></a>\n'
                     % (b["handle"], date_fr(b["date"]), html.escape(b["titre"]), html.escape(" ".join(texte(b["resume"]).split()[:26]))) for b in tous)
    liste = '<div class="posts">\n%s</div>' % cartes if tous else '<p class="lead">Les premiers articles arrivent.</p>'
    t = re.sub(r"\{% paginate .*?%\}.*?\{% endpaginate %\}", lambda m: liste, t, flags=re.S)
    t = t.replace("{{ shop.url | append: blog.url | json }}", json.dumps(SITE + url)).replace("{{ shop.url }}{{ blog.url }}", SITE + url).replace("{{ blog.url }}", url).replace("{{ shop.url }}", SITE)
    return liquid(t, url)


def pages_sites(sortie):
    """Pages « site internet » par métier et par ville : gabarit page.sites + textes de seo/sites/*.json."""
    fichiers = sorted((RACINE / "seo/sites").glob("*.json"))
    donnees = [json.loads(f.read_text(encoding="utf-8")) for f in fichiers]
    e = html.escape
    def liens(d):
        def groupe(titre, type_):
            autres = [x for x in donnees if x["type"] == type_ and x["url"] != d["url"]]
            if not autres:
                return ""
            return '<div><h3>%s</h3><ul>%s</ul></div>' % (titre, "".join('<li><a href="%s">%s</a></li>' % (x["url"], e(x["lien"])) for x in autres))
        return ('<section class="voisins"><div class="wrap"><h2>Les autres pages<span class="dot">.</span></h2><div class="voisins-g">%s%s'
                '<div><h3>L\'offre complète</h3><ul>%s<li><a href="/pages/refonte-site-internet">Refonte d\'un site existant</a></li><li><a href="/">Prospection commerciale</a></li></ul></div>'
                '</div></div></section>') % (groupe("Par métier", "metier"), groupe("Par ville", "ville"),
                                             '' if d["url"] == "/pages/site-internet" else '<li><a href="/pages/site-internet">Sites internet dès 400 €</a></li>')
    urls = []
    for d in donnees:
        url = d["url"]
        t = liquid(lire("theme-v18/templates/page.sites.liquid"), url)
        sec = lambda c: re.search(r'<section class="%s".*?</section>' % c, t, flags=re.S).group(0)
        devis = re.search(r'<div class="devis".*?</p>\s*</div>', t, flags=re.S).group(0)
        x = d["exemple"]
        top = ('<section class="top"><div class="wrap"><div><h1><span class="kick">%s</span> %s<span class="dot">.</span></h1>'
               '<p class="lead">%s</p><div class="acts"><a href="#devis" class="btn">Demander un devis sous 24 h</a>'
               '<a href="tel:+33786523681" class="btn ghost">07 86 52 36 81</a></div><p class="pour">%s</p></div>%s</div></section>'
               % (e(d["kick"]), e(d["h1"]), e(d["lead"]), d["pour"], devis))
        bas = "".join('<div><b>%s%s</b>%s</div>' % (e(a), ' <span class="pin">4</span>' if i == 2 else "", e(b)) for i, (a, b) in enumerate(x["bas"]))
        ex = ('<section class="ex" id="exemple"><div class="wrap"><h2>%s<span class="dot">.</span></h2><p class="lead">%s</p><div class="ex-grid"><div>'
              '<div class="nav-b" aria-hidden="true"><div class="barre"><i></i><i></i><i></i><span class="url">%s</span></div><div class="site">'
              '<div class="site-h"><b>%s</b><span><span class="pin">2</span><span class="site-tel">%s</span></span></div>'
              '<div class="site-hero"><div class="txt"><h4><span class="pin" style="margin-left:0">1</span>%s</h4><p>%s</p>'
              '<p class="zone"><span class="pin" style="margin-left:0">3</span>%s</p><span class="cta">%s</span></div><div class="bois"></div></div>'
              '<div class="site-bas">%s</div></div></div><p class="fictif">Exemple fictif : %s n\'existe pas.</p></div><ol class="notes">%s</ol></div></div></section>'
              % (e(d["exemple_h2"]), e(d["exemple_lead"]), e(x["url"]), e(x["nom"]), e(x["bouton"]), e(x["h"]), e(x["p"]), e(x["zone"]), e(x["cta"]),
                 bas, e(x["nom"]), "".join('<li><b>%s</b>%s</li>' % (e(a), e(b)) for a, b in d["notes"])))
        b = d["bloc"]
        bloc = ('<section class="metier"><div class="wrap"><h2>%s<span class="dot">.</span></h2><div class="metier-g"><div class="metier-i">%s</div><ul>%s</ul></div>%s</div></section>'
                % (e(b["h2"]), "".join("<p>%s</p>" % p for p in b["intro"]), "".join('<li><b>%s</b>%s</li>' % (e(a), e(c)) for a, c in b["points"]),
                   ('<p class="sources">Sources : %s</p>' % " · ".join('<a href="%s" rel="noopener" target="_blank">%s</a>' % (e(u), e(l)) for l, u in d["sources"])) if d.get("sources") else ""))
        faq = ('<section class="faq"><div class="wrap"><h2>Les questions qu\'on nous pose<span class="dot">.</span></h2><div class="faq-l">%s</div></div></section>'
               % "".join("<details><summary>%s</summary><p>%s</p></details>" % (e(q), e(r)) for q, r in d["faq"]))
        main = top + ex + bloc + sec("jours") + sec("perim") + sec("real") + faq + liens(d)
        t = re.sub(r'<section class="top">.*(?=<section class="end")', lambda m: main + "\n  ", t, count=1, flags=re.S)
        t = t.replace('value="Site internet"', 'value="%s"' % e(d["demande"]))
        t = re.sub(r"<title>.*?</title>", "<title>%s</title>" % e(d["title"]), t, count=1, flags=re.S)
        for nom, val in (('name="description"', d["description"]), ('property="og:title"', d["h1"]), ('property="og:description"', d["description"])):
            t = re.sub(r'<meta %s content="[^"]*">' % re.escape(nom), '<meta %s content="%s">' % (nom, e(val)), t, count=1)
        ld = [{"@context": "https://schema.org", "@type": "Service", "name": d["kick"], "url": SITE + url, "serviceType": "Création de site internet",
               "areaServed": d.get("zone_ld", "FR"), "provider": {"@id": SITE + "/#novyance"},
               "offers": {"@type": "Offer", "price": "400", "priceCurrency": "EUR"}},
              {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in d["faq"]]},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": "Accueil", "item": SITE + "/"},
                  {"@type": "ListItem", "position": 2, "name": "Sites internet", "item": SITE + "/pages/site-internet"},
                  {"@type": "ListItem", "position": 3, "name": d["lien"], "item": SITE + url}]}]
        t = re.sub(r'<script type="application/ld\+json">.*?</script>', lambda m: "\n".join('<script type="application/ld+json">%s</script>' % json.dumps(o, ensure_ascii=False) for o in ld), t, count=1, flags=re.S)
        t = t.replace("</style>", CSS_SITES + "</style>", 1)
        t = t.replace("</body>", '<script src="/assets/nv-contact.js" defer></script>\n</body>', 1)
        ecrire(sortie, url, t)
        urls.append(url)
    # la page générale « Sites internet » liste aussi les pages métier et ville
    general = sortie / "pages/site-internet.html"
    if general.exists() and donnees:
        g = general.read_text(encoding="utf-8")
        g = g.replace('<section class="end"', liens({"url": "/pages/site-internet"}) + '\n  <section class="end"', 1).replace("</style>", CSS_SITES + "</style>", 1)
        general.write_text(g, encoding="utf-8")
        (sortie / "pages/site-internet.html").write_text(g, encoding="utf-8")
    return urls


ACTES = '<div class="acts"><a href="#devis" class="btn">Parler de mon projet</a><a href="tel:+33786523681" class="btn ghost">07 86 52 36 81</a></div>'


def formulaire_exemple(x, url):
    """Demande d'exemple en haut de page. mode « exemple » : même circuit que l'accueil (prospection) ; sinon fonction contact."""
    e = html.escape
    return ('<form id="f-exemple" class="exf"%s%s data-merci="C\'est noté. Votre réponse arrive par mail sous 24 h ouvrées. Pensez à regarder dans vos indésirables."><p class="exf-t">%s</p>'
            '<input type="hidden" name="contact[Demande]" value="%s">'
            '<div class="exf-c"><label for="x-c" class="sr">%s</label>%s'
            '<label for="x-m" class="sr">Votre email</label><input id="x-m" type="email" name="contact[email]" placeholder="Votre email" autocomplete="email" required></div>'
            '<button class="btn" type="submit">%s</button><p class="mini">%s</p>'
            '<div class="hp" aria-hidden="true"><label for="x-hp">Ne pas remplir</label><input id="x-hp" name="_gotcha" tabindex="-1" autocomplete="off"></div></form>'
            '<p class="exf-tel"><img src="/assets/nv-aurelien-portrait.jpg" alt="Aurélien Ruotte" width="60" height="60" style="border-radius:50%%;object-fit:cover"><span><b>Aurélien Ruotte, fondateur</b>Ou appelez-le : <a href="tel:+33786523681">07 86 52 36 81</a></span></p>'
            % (ENTETE_FORM, ' data-exemple="%s"' % url.split("/")[-1][:40] if x.get("mode") == "exemple" else "", e(x["titre"]), e(x["titre"]), e(x["place"]),
               '<textarea id="x-c" name="contact[%s]" placeholder="%s" required maxlength="900"></textarea>' % (e(x["champ"]), e(x["place"])) if x.get("long") else
               '<input id="x-c" name="contact[%s]" placeholder="%s" required maxlength="300"%s>' % (e(x["champ"]), e(x["place"]), ' inputmode="url"' if x["champ"] == "Site" else ""), e(x["bouton"]), e(x["promesse"])))


def montre(m):
    """Exemple de ce que le client reçoit, en onglets (tout reste lisible sans JavaScript)."""
    if not m:
        return ""
    e = html.escape
    def carte(c, k):
        return '<div class="mo-%s"><h3>%s</h3>%s</div>' % (k, e(c[0]), "".join("<p>%s</p>" % e(p) for p in c[1]))
    return ('<section class="mo"><div class="wrap"><h2>%s<span class="dot">.</span></h2><p class="lead">%s</p><div class="mo-b" hidden>%s</div>%s<p class="fictif">%s</p></div></section>'
            % (e(m["h2"]), e(m["lead"]), "".join('<button type="button" aria-pressed="%s" aria-controls="mo-%d">%s</button>' % ("false" if i else "true", i, e(o[0])) for i, o in enumerate(m["onglets"])),
               "".join('<div class="mo-g" id="mo-%d">%s%s</div>' % (i, carte(o[1], "a"), carte(o[2], "z")) for i, o in enumerate(m["onglets"])), e(m["fictif"])))


def repere(c):
    if not c:
        return ""
    e = html.escape
    return ('<section class="rep"><div class="wrap"><h2>%s<span class="dot">.</span></h2><table><thead><tr><td></td>%s</tr></thead><tbody>%s</tbody></table>%s</div></section>'
            % (e(c["h2"]), "".join('<th scope="col">%s</th>' % e(x) for x in c["tetes"]),
               "".join('<tr><th scope="row">%s</th>%s</tr>' % (e(l[0]), "".join('<td data-l="%s">%s</td>' % (e(h), e(v)) for h, v in zip(c["tetes"], l[1:]))) for l in c["lignes"]),
               '<p class="fictif">%s</p>' % e(c["note"]) if c.get("note") else ""))


CSS_ESSAI = """
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.exf{margin-top:30px;padding:24px;max-width:620px}
.exf-t{font:700 21px/1.2 var(--f-display);color:var(--ink2);margin:0}
.exf-c{display:grid;grid-template-columns:minmax(0,1fr);gap:12px}
.exf .mini{margin:0}.exf-tel{display:flex;align-items:center;gap:14px;margin:18px 0 0;font-size:16px;line-height:1.35;color:var(--muted)}.exf-tel img{flex:none;width:60px;height:60px;border-radius:50%;object-fit:cover;object-position:50% 22%;background:#FF9EBC}.exf-tel b{display:block;color:var(--ink2)}
.exf-tel a{white-space:nowrap}
.top .pour{margin-top:18px}
.fictif{margin-top:16px;font-size:14px;color:var(--muted)}
.mo{padding:clamp(56px,8vw,104px) 0 0}.mo .lead{margin-top:18px}
.mo-b{display:flex;flex-wrap:wrap;gap:10px;margin-top:28px}.mo-b[hidden],.mo-g[hidden]{display:none}
.mo-b button{min-height:46px;padding:0 20px;border-radius:999px;border:1.5px solid var(--ink2);background:none;color:var(--ink2);font:600 16px/1 var(--f-body);cursor:pointer}
.mo-b button[aria-pressed=true]{background:var(--ink2);color:#fff}
.mo-g{display:grid;grid-template-columns:.85fr 1.15fr;margin-top:24px;border-radius:20px;overflow:hidden;border:1px solid var(--line)}
.mo-g>div{padding:clamp(22px,3vw,36px)}.mo-a{background:var(--bg2)}.mo-z{background:#fff}
.mo-g h3{font-size:18px;margin-bottom:14px}.mo-g p{margin:0 0 11px}.mo-a p{color:var(--muted)}.mo-z p{color:var(--ink2)}
.rep{padding:clamp(64px,9vw,120px) 0 0}
.rep table{width:100%;border-collapse:collapse;margin-top:32px;table-layout:fixed}
@media (max-width:520px){.rep th,.rep td{overflow-wrap:anywhere;hyphens:auto}}
.rep th,.rep td{text-align:left;padding:16px 18px 16px 0;border-bottom:1px solid var(--line);vertical-align:top}
.rep thead th,.rep thead td{border-bottom:2px solid var(--ink2);font-family:var(--f-display);color:var(--ink2)}
.rep tbody th{font-weight:600;color:var(--ink2)}.rep td{color:var(--muted)}
.rep tr>:last-child{color:var(--ink2);font-weight:600;background:#fff;padding-left:18px}
.calc-g{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(20px,4vw,44px)}.calc-g.deux{grid-template-columns:1fr 1fr}
.calc label{display:flex;flex-direction:column;font-weight:600;color:var(--ink2)}.calc label output{font:700 32px/1.2 var(--f-display);margin-top:auto;padding-top:6px}
.fiche.calc input{margin:6px 0 0;padding:0;border:0;background:none;min-height:44px}
.fiche.calc input:focus-visible,.mo-b button:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
.calc-r{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(16px,4vw,44px);border-top:2px solid var(--ink2);margin-top:24px;padding-top:22px}
.calc-r p{margin:0;color:var(--muted)}.calc-r b{display:block;font:700 clamp(22px,2.4vw,30px)/1.2 var(--f-display);color:var(--accent-d);margin-top:4px}
@media (max-width:860px){.mo-g,.calc-g,.calc-g.deux,.calc-r{grid-template-columns:minmax(0,1fr)}
.rep table,.rep tbody,.rep tr,.rep tbody th,.rep tbody td{display:block}.rep thead{display:none}.rep tr{border-top:2px solid var(--ink2);padding:12px 0 18px}
.rep tbody th{border:0;padding:4px 0 6px;font-size:18px}.rep tbody td{padding:9px 0;border-bottom:1px solid var(--line)}.rep tbody td:before{content:attr(data-l);display:block;font-size:13px;font-weight:400;color:var(--muted)}.rep tbody td:last-child{padding:10px 12px;border:0}}
@media (max-width:520px){.exf-c{grid-template-columns:1fr}.exf{padding:20px}}
"""


PROCHES = {a: ["/pages/" + s for s in l] for a, l in {
    "prospection": ["prospection-automatisee", "trouver-des-revendeurs", "reponse-appels-offres", "commercial-externalise", "prospection-marque-blanche", "nos-services", "agence-prospection-b2b-lyon"],
    "ecommerce": ["gestion-e-commerce", "sav-externalise", "fiches-produits-shopify", "referencement-shopify", "trouver-des-revendeurs", "nos-services", "creation-site-e-commerce"],
    "outils": ["logiciel-relance-devis", "facture-electronique-tpe", "avis-google-et-relance-clients", "formation-ia-entreprise-lyon", "prospection-automatisee", "nos-services"],
    "services": ["nos-services", "prospection-automatisee", "gestion-revendeurs", "sav-externalise", "reponse-appels-offres", "logiciel-relance-devis", "facture-electronique-tpe"]}.items()}


def pages_axes(sortie):
    """Pages des deux axes (prospection, e-commerce) : gabarit page.sites + textes de seo/axes/*.json."""
    ordre = [u for u, _ in PIED]
    donnees = sorted((json.loads(f.read_text(encoding="utf-8")) for f in (RACINE / "seo/axes").glob("*.json")), key=lambda d: ordre.index(d["url"]) if d["url"] in ordre else 999)
    donnees = [d for d in donnees if d["url"] not in ATTENTE]
    e = html.escape
    tetes = {"prospection": ("Prospection", "/pages/prospection-automatisee"), "ecommerce": ("E-commerce", "/pages/gestion-e-commerce"), "outils": ("Outils sur mesure", "/pages/outils-metier"), "services": ("Nos services", "/pages/nos-services")}
    urls = []
    for d in donnees:
        url, c, b = d["url"], d["carte"], d.get("bloc")
        axe, tete = tetes[d["axe"]]
        t = liquid(lire("theme-v18/templates/page.sites.liquid"), url)
        carte = ('<div class="devis" aria-label="%s"><div class="devis-h"><b>%s</b><span>%s</span></div>%s<div class="total"><span>%s</span><div><b>%s</b><small>%s</small></div></div><p class="devis-p">%s</p><p class="devis-p devis-m"><b>Toujours sur mesure.</b> C\'est un prix de départ : le vôtre est calculé pour vous et écrit avant de commencer.</p></div>'
                 % (e(c["titre"]), e(c["titre"]), e(c["sous"]), "".join('<div class="ligne inc"><span>%s</span><span>%s</span></div>' % (e(x), e(y)) for x, y in c["lignes"]),
                    e(c["total"]), e(c["prix"]), e(c["suite"]), e(c["note"])))
        fil = '<p class="fil"><a href="/">Accueil</a> · %s%s</p>' % ('' if url == tete else '<a href="%s">%s</a> · ' % (tete, e(axe)), e(d["lien"]))
        top = ('<section class="top"><div class="wrap"><div>%s<h1><span class="kick">%s</span> %s<span class="dot">.</span></h1><p class="lead">%s</p>'
               '%s<p class="pour">%s</p></div>%s</div></section>'
               % (fil, e(d["kick"]), e(d["h1"]), e(d["lead"]), formulaire_exemple(d["essai"], url) if d.get("essai") else ACTES, d["pour"], carte))
        bloc = ('<section class="metier"><div class="wrap"><h2>%s<span class="dot">.</span></h2><div class="metier-g"><div class="metier-i">%s</div><ul>%s</ul></div></div></section>'
                % (e(b["h2"]), "".join("<p>%s</p>" % e(p) for p in b["intro"]), "".join("<li><b>%s</b>%s</li>" % (e(x), e(y)) for x, y in b["points"]))) if b else ""
        etapes = ('<section class="pas"><div class="wrap"><h2>Comment ça se passe<span class="dot">.</span></h2><ol>%s</ol></div></section>'
                  % "".join("<li><b>%s</b>%s</li>" % (e(x), e(y)) for x, y in d["etapes"]))
        perim = ('<section class="perim"><div class="wrap"><h2>Qui fait quoi<span class="dot">.</span></h2><div class="perim-g"><div><h3>On s\'en occupe</h3><ul>%s</ul></div><div class="non"><h3>%s</h3><ul>%s</ul></div></div></div></section>'
                 % ("".join("<li>%s</li>" % e(x) for x in d["oui"]), "Ça reste chez vous" if d["axe"] == "prospection" else "À part ou chez vous", "".join("<li>%s</li>" % e(x) for x in d["non"]))) if d.get("oui") else ""
        faq = ('<section class="faq"><div class="wrap"><h2>Les questions qu\'on nous pose<span class="dot">.</span></h2><div class="faq-l">%s</div></div></section>'
               % "".join("<details><summary>%s</summary><p>%s</p></details>" % (e(q), e(r)) for q, r in d["faq"]))
        proches = [u for u in d.get("proches") or PROCHES[d["axe"]] if u != url and u not in ATTENTE][:6]
        voisins = "" if url == "/pages/nos-services" else ('<section class="voisins"><div class="wrap"><h2>À voir aussi<span class="dot">.</span></h2><ul class="voisins-l">%s</ul></div></section>'
                   % "".join('<li><a href="%s">%s</a></li>' % (u, e(dict(PIED).get(u, "Tous nos services"))) for u in proches))
        demo = lire(d["demo"]) if d.get("demo") else ""
        sommaire = ('<section class="somm"><div class="wrap"><h2>Tous les services et leurs prix<span class="dot">.</span></h2><div class="somm-l">%s</div></div></section>'
                    % "".join('<details><summary>%s</summary><ul>%s</ul></details>' % (e(g), "".join('<li><a href="%s"><b>%s</b></a><span>%s</span><em>%s</em></li>' % (u, e(n), e(x), e(p)) for n, u, x, p in [(n, "#devis", x, p) if u in ATTENTE else (n, u, x, p) for n, u, x, p in [i[:4] for i in l if not (len(i) > 4 and i[1] in ATTENTE)]])) for g, l in d["sommaire"])) if d.get("sommaire") else ""
        cas = ('<section class="cas"><div class="wrap"><h2>Vous vous reconnaissez ?</h2><ul>%s</ul></div></section>'
               % "".join('<li><h3>%s</h3><p>%s</p><p class="cas-p">%s</p><p class="cas-a"><a class="btn" href="#f-exemple" data-besoin="%s">%s</a>%s</p></li>'
                         % (e(q), e(r), e(p), e(m), e(b), '<a href="%s">En savoir plus<span class="sr"> : %s</span></a>' % (u, e(q)) if u else "") for q, r, p, u, m, b in d["cas"] if u not in ATTENTE)) if d.get("cas") else ""
        familles = ('<section class="fam"><div class="wrap"><p class="fam-s">Ce qu\'on fait</p><h2>Du plus demandé au plus pointu<span class="dot">.</span></h2><ol>%s</ol></div></section>'
                    % "".join('<li>%s<h3>%s</h3><p>%s</p>%s<ul class="fam-l">%s</ul><p class="fam-a"><a class="btn" href="#f-exemple" data-besoin="%s">C\'est mon besoin</a></p></li>'
                              % ('<em>%s</em>' % e(k) if k else "", e(n), e(x), '<ul class="fam-p">%s</ul>' % "".join("<li>%s</li>" % e(p) for p in pts) if pts else "",
                                 "".join('<li><a href="%s">%s</a></li>' % (u, e(t)) for t, u in liens if u not in ATTENTE), e(m))
                              for n, k, x, liens, m, pts in d["familles"])) if d.get("familles") else ""
        mesure = ('<section class="mes"><div class="wrap"><h2>Toujours sur mesure<span class="dot">.</span></h2><ul>%s</ul></div></section>'
                  % "".join("<li><b>%s</b>%s</li>" % (e(x), e(y)) for x, y in d["mesure"])) if d.get("mesure") else ""
        if familles:
            sommaire = sommaire.replace("Tous les services et leurs prix", "Un ordre d'idée des prix de départ")
        gx = galerie_pour(url, d["axe"])
        if not mesure:
            mesure = bande_mesure()
        main = top + cas + familles + (galerie(gx) if gx else "") + mesure + sommaire + demo + montre(d.get("montre")) + repere(d.get("repere")) + bloc + etapes + perim + faq + voisins
        t = re.sub(r'<section class="top">.*(?=<section class="end")', lambda m: main + "\n  ", t, count=1, flags=re.S)
        t = re.sub(r'<h2>Votre devis, demain.*?</p>', lambda m: '<h2>Parlons-en<span class="dot">.</span></h2><p class="lead">Dites-nous en deux lignes ce que vous vendez et ce qui vous manque. Aurélien vous répond sous 24 h ouvrées.</p>', t, count=1, flags=re.S)
        t = t.replace("Recevoir mon devis sous 24 h", "Envoyer ma demande").replace('class="g">Devis sous 24 h', 'class="g">Écrire').replace("Votre devis arrive sous 24 h, par mail.", "Aurélien vous répond sous 24 h ouvrées.")
        t = t.replace('placeholder="Votre métier"', 'placeholder="Ce que vous vendez"').replace("En deux lignes : ce que vous faites, où, et ce que le site doit vous apporter.", "En deux lignes : votre situation, et ce que vous voulez obtenir.")
        t = t.replace('value="Site internet"', 'value="%s"' % e(d["lien"]))
        t = re.sub(r'<a href="#exemple">.*?</a>\s*<a href="#prix">.*?</a>', '<a href="/pages/site-internet">Sites</a>\n      <a href="/blogs/blog">Blog</a>', t, count=1, flags=re.S)
        t = t.replace('class="btn">Demander un devis</a>', 'class="btn">Parlons-en</a>', 1)
        t = re.sub(r"<title>.*?</title>", "<title>%s</title>" % e(d["title"]), t, count=1, flags=re.S)
        for nom, val in (('name="description"', d["description"]), ('property="og:title"', d["title"]), ('property="og:description"', d["description"])):
            t = re.sub(r'<meta %s content="[^"]*">' % re.escape(nom), lambda m: '<meta %s content="%s">' % (nom, e(val)), t, count=1)
        service = {"@context": "https://schema.org", "@type": "Service", "name": d["kick"], "description": d["description"], "url": SITE + url, "serviceType": d["service"], "areaServed": d["zone_ld"],
                   "provider": {"@type": "ProfessionalService", "@id": SITE + "/#novyance", "name": "Novyance", "url": SITE + "/", "telephone": "+33786523681",
                                "address": {"@type": "PostalAddress", "streetAddress": "304 avenue Jean Jaurès", "addressLocality": "Lyon", "postalCode": "69007", "addressCountry": "FR"}}}
        if d.get("offre"):
            service["offers"] = {"@type": "Offer", "priceSpecification": {"@type": "PriceSpecification", "minPrice": d["offre"], "priceCurrency": "EUR"}}
        chemin = [("Accueil", "/")] + ([] if url == tete else [(axe, tete)]) + [(d["lien"], url)]
        ld = [service, {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in d["faq"]]},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": SITE + u} for i, (n, u) in enumerate(chemin, 1)]}]
        t = re.sub(r'<script type="application/ld\+json">.*?</script>', lambda m: "\n".join('<script type="application/ld+json">%s</script>' % json.dumps(o, ensure_ascii=False) for o in ld), t, count=1, flags=re.S)
        t = t.replace("</style>", CSS_SITES + CSS_AXES + CSS_GX + (CSS_ESSAI if d.get("essai") or d.get("montre") or d.get("repere") else "") + (CSS_DEMO if demo else "") + "</style>", 1)
        t = t.replace("</body>", '<script src="/assets/nv-contact.js" defer></script>\n</body>', 1)
        ecrire(sortie, url, t)
        urls.append(url)
    return urls


CSS_DEMO = """
.essai{padding:clamp(56px,8vw,104px) 0 0}
.essai .lead{margin-top:18px}
.fiche{margin-top:32px;background:#fff;border:1px solid var(--line);border-radius:20px;padding:clamp(20px,3vw,36px)}
.fiche-h{display:flex;justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap}
.fiche-h b{display:block;font:700 22px/1.25 var(--f-display);color:var(--ink2)}
.fiche-h span{color:var(--muted);font-size:15px}
.couv{display:flex;align-items:center;gap:16px}
.couv p{margin:0;text-align:center;min-width:96px}
.couv output{display:block;font:700 48px/1 var(--f-display);color:var(--ink2);font-variant-numeric:tabular-nums}
.couv button{width:48px;height:48px;border-radius:50%;border:1.5px solid var(--ink2);background:none;color:var(--ink2);font-size:24px;line-height:1;cursor:pointer}
.couv button:hover{background:var(--ink2);color:#fff}
.fiche input{width:100%;margin:26px 0 30px;accent-color:var(--accent-d);height:28px}
.fiche-g{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(24px,4vw,48px)}
.fiche h3{font-size:17px;margin-bottom:8px}
.fiche dl{display:grid;grid-template-columns:1fr auto;margin:0;border-top:2px solid var(--ink2)}
.fiche dt,.fiche dd{margin:0;padding:11px 0;border-bottom:1px solid var(--line)}
.fiche dt{color:var(--muted)}
.fiche dd{text-align:right;font-weight:600;color:var(--ink2);font-variant-numeric:tabular-nums}
.fiche dd.bouge{color:var(--accent-d)}
.fiche-e{margin:24px 0 0;font-weight:600;color:var(--ink2)}
.essai .fictif{margin-top:14px;font-size:14px;color:var(--muted)}
@media (max-width:860px){.fiche-g{grid-template-columns:1fr}}
"""


CSS_AXES = """
.somm{padding:clamp(48px,6vw,80px) 0 clamp(20px,3vw,40px)}
.somm-l{margin-top:32px;border-top:2px solid var(--ink2)}.somm details{border-bottom:1px solid var(--line)}
.somm summary{display:flex;justify-content:space-between;align-items:center;gap:20px;padding:20px 0;cursor:pointer;list-style:none;font:700 23px/1.2 var(--f-display);color:var(--ink2)}.somm summary::-webkit-details-marker{display:none}
.somm summary:after{content:"+";font-weight:500;font-size:30px;line-height:1;color:var(--accent-d)}.somm details[open] summary:after{content:"\\2212"}.somm summary:hover{color:var(--accent-d)}
.somm ul{list-style:none;margin:0;padding:0 0 20px;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 clamp(28px,5vw,64px)}
.fam{padding:clamp(40px,6vw,88px) 0 0}.fam-s{font-size:13px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--accent-d);margin:0 0 10px}
.fam ol{list-style:none;margin:clamp(24px,3vw,40px) 0 0;padding:0;display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:clamp(12px,1.6vw,20px);counter-reset:f}
.fam ol>li{counter-increment:f;grid-column:span 2;position:relative;display:flex;flex-direction:column;gap:12px;padding:clamp(22px,2.6vw,34px);border-radius:24px;background:var(--card);box-shadow:0 1px 0 rgba(72,39,25,.05),0 24px 50px -36px rgba(72,39,25,.45);transition:transform .25s}
.fam ol>li:hover{transform:translateY(-4px)}.fam ol>li::before{content:"0" counter(f);font:700 14px/1 var(--f-display);color:var(--accent-d);letter-spacing:.06em}
.fam ol>li:nth-child(2),.fam ol>li:nth-child(3){grid-column:span 3}
.fam ol>li:first-child{grid-column:1/-1;background:var(--ink);color:#fff;padding:clamp(28px,4.4vw,64px);overflow:hidden;gap:16px}
.fam ol>li:first-child::after{content:"";position:absolute;right:-8%;top:-40%;width:55%;aspect-ratio:1;border-radius:50%;background:radial-gradient(closest-side,var(--accent),transparent);opacity:.55;pointer-events:none}
.fam ol>li:first-child::before{color:var(--rose)}.fam ol>li>*{position:relative}
.fam h3{font:700 clamp(22px,2.3vw,28px)/1.1 var(--f-display);letter-spacing:-.02em;color:var(--ink2);margin:0}.fam ol>li>p{margin:0;color:var(--muted);line-height:1.5}
.fam ol>li:first-child h3{font-size:clamp(34px,5.4vw,68px);color:#fff;letter-spacing:-.035em;max-width:14ch}.fam ol>li:first-child>p{color:rgba(255,255,255,.86);font-size:clamp(16px,1.5vw,19px);max-width:58ch}
.fam em{position:absolute!important;top:clamp(22px,2.6vw,34px);right:clamp(22px,2.6vw,34px);font-style:normal;font-size:12.5px;font-weight:700;padding:7px 14px;border-radius:99px;background:var(--accent);color:#fff}
.fam-p,.fam-l{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:8px}
.fam-p li{padding:10px 16px;border-radius:14px;background:rgba(255,255,255,.1);font-size:14.5px;font-weight:600}.fam-p li::before{content:"✓ ";color:var(--rose)}
.fam-l a{display:inline-flex;align-items:center;min-height:40px;padding:0 15px;border-radius:99px;box-shadow:inset 0 0 0 1.5px var(--line);font-size:14.5px;font-weight:600;color:var(--ink2);text-decoration:none;transition:background .2s,color .2s}
.fam-l a:hover{background:var(--ink);color:#fff;box-shadow:none}.fam ol>li:first-child .fam-l a{color:#fff;box-shadow:inset 0 0 0 1.5px rgba(255,255,255,.35)}.fam ol>li:first-child .fam-l a:hover{background:#fff;color:var(--ink)}
.fam-a{margin-top:auto!important;padding-top:8px}.fam ol>li:not(:first-child) .fam-a .btn{background:none;color:var(--ink2);box-shadow:inset 0 0 0 1.5px var(--ink2)}.fam ol>li:not(:first-child) .fam-a .btn:hover{background:var(--ink2);color:#fff}
.mes{padding:clamp(48px,6vw,88px) 0 0}.mes ul{list-style:none;margin:clamp(22px,3vw,36px) 0 0;padding:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0 clamp(18px,3vw,40px);border-top:2px solid var(--ink2)}
.mes li{padding:22px 0;color:var(--muted);line-height:1.5}.mes li b{display:block;font:700 19px/1.2 var(--f-display);color:var(--ink2);margin-bottom:8px}
@media (max-width:960px){.fam ol>li,.fam ol>li:nth-child(2),.fam ol>li:nth-child(3){grid-column:span 3}.mes ul{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:640px){.fam ol>li,.fam ol>li:nth-child(2),.fam ol>li:nth-child(3){grid-column:1/-1}.fam em{position:static!important;align-self:flex-start}.mes ul{grid-template-columns:minmax(0,1fr)}}
.top{padding-block:clamp(28px,4.5vw,60px) clamp(20px,2.5vw,36px)}.cas{padding:clamp(20px,2.5vw,36px) 0 0}.cas ul{list-style:none;margin:36px 0 0;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 clamp(28px,5vw,64px);border-top:2px solid var(--ink2)}
.cas li{display:flex;flex-direction:column;padding:26px 0;border-bottom:1px solid var(--line)}.cas h3{font-size:clamp(22px,2.4vw,27px);color:var(--ink2)}.cas li p{margin:8px 0 0;color:var(--muted)}
.cas li .cas-p{font-weight:600;color:var(--accent-d)}.cas li .cas-a{display:flex;flex-wrap:wrap;align-items:center;gap:8px 22px;margin-top:auto;padding-top:18px}.cas-a a:not(.btn){color:var(--ink2);padding:10px 0}
.exf textarea{min-height:120px}
.somm li{padding:16px 0;border-bottom:1px solid var(--line);color:var(--muted)}
.somm li a{color:var(--ink2);font-size:18px}
.somm li a:hover{color:var(--accent-d)}
.somm li span,.somm li em{display:block;margin-top:3px}
.somm li em{font-style:normal;font-weight:600;color:var(--accent-d)}
@media (max-width:860px){.somm ul,.cas ul{grid-template-columns:minmax(0,1fr)}}
.top h1{font-size:clamp(38px,5.2vw,68px)}
.fil{font-size:14px;color:var(--muted);margin-bottom:26px}
.fil a{text-decoration:none}
.fil a:hover{color:var(--accent-d)}
.pas{padding:clamp(64px,9vw,120px) 0}
.pas ol{list-style:none;counter-reset:p;margin:40px 0 0;padding:0;display:grid;grid-template-columns:repeat(4,1fr);gap:28px}
.pas li{counter-increment:p;color:var(--muted);font-size:16px}
.pas li:before{content:counter(p);display:block;font:700 40px/1 var(--f-display);color:var(--accent-d);margin-bottom:14px}
.pas li b{display:block;color:var(--ink2);margin-bottom:4px}
@media (max-width:860px){.pas ol{grid-template-columns:1fr;gap:22px}.pas li{display:grid;grid-template-columns:44px 1fr}.pas li:before{grid-row:1/3;font-size:30px;margin:0}}
"""


LEGALES = {
    "/pages/a-propos": ("seo/legal/a-propos.html", "Qui est derrière Novyance, à Lyon · Aurélien Ruotte",
                        "Novyance, c'est Aurélien Ruotte, à Lyon 7e : prospection commerciale et e-commerce pour les petites entreprises. Qui fait quoi, et comment nous joindre."),
    "/pages/cgv": ("seo/legal/cgv.html", "Conditions générales de vente · Novyance",
                   "Conditions générales de vente de Novyance : prospection commerciale, sites internet, outils sur mesure. Prix, paiement, engagement, données."),
    "/pages/confidentialite": ("seo/legal/confidentialite.html", "Politique de confidentialité · Novyance",
                               "Quelles données Novyance collecte, pourquoi, combien de temps, qui y a accès, et comment exercer vos droits."),
}


LD_APROPOS = {"@context": "https://schema.org", "@type": "AboutPage", "url": SITE + "/pages/a-propos", "inLanguage": "fr-FR",
              "mainEntity": {"@type": "Person", "name": "Aurélien Ruotte", "jobTitle": "Fondateur de Novyance", "url": SITE + "/pages/a-propos",
                             "worksFor": {"@type": "ProfessionalService", "@id": SITE + "/#novyance", "name": "Novyance", "url": SITE + "/"}}}


def pages_legales(sortie):
    """CGV et confidentialité : textes de seo/legal, habillés comme la page « Sites internet »."""
    urls = []
    for url, (src, titre, desc) in LEGALES.items():
        t = liquid(lire("theme-v18/templates/page.sites.liquid"), url)
        t = re.sub(r"<main>.*</main>", lambda m: '<main><section class="legal"><div class="wrap">%s</div></section></main>' % lire(src), t, count=1, flags=re.S)
        t = re.sub(r"<title>.*?</title>", "<title>%s</title>" % html.escape(titre), t, count=1, flags=re.S)
        for nom, val in (('name="description"', desc), ('property="og:title"', titre), ('property="og:description"', desc)):
            t = re.sub(r'<meta %s content="[^"]*">' % re.escape(nom), '<meta %s content="%s">' % (nom, html.escape(val)), t, count=1)
        ld = '<script type="application/ld+json">%s</script>' % json.dumps(LD_APROPOS, ensure_ascii=False) if url == "/pages/a-propos" else ""
        t = re.sub(r'<script type="application/ld\+json">.*?</script>', lambda m: ld, t, count=1, flags=re.S)
        t = re.sub(r'<div class="mbar".*?</script>', "", t, count=1, flags=re.S)
        t = re.sub(r'href="#(exemple|prix|devis)"', r'href="/pages/site-internet#\1"', t)
        t = t.replace("</style>", CSS_LEGAL + "</style>", 1)
        ecrire(sortie, url, t)
        urls.append(url)
    return urls


CSS_LEGAL = """
.legal{padding:clamp(48px,7vw,96px) 0 clamp(64px,8vw,112px)}
.legal .wrap{max-width:820px}
.legal h1{font-size:clamp(36px,5vw,60px)}
.legal .maj{color:var(--muted);margin-top:14px;font-size:15px}
.legal h2{font-size:clamp(22px,2.4vw,28px);margin:44px 0 12px}
.legal h3{font-size:18px;margin:26px 0 8px}
.legal p,.legal li{color:var(--ink);max-width:70ch}
.legal p+p{margin-top:12px}
.legal ul{padding-left:20px;margin:10px 0 0}
.legal li{margin-bottom:8px}
"""


CSS_SITES = """
.metier{padding:clamp(64px,9vw,120px) 0 0}
.metier-g{display:grid;grid-template-columns:.9fr 1.1fr;gap:clamp(28px,5vw,64px);margin-top:36px;align-items:start}
.metier-i p{color:var(--muted);margin-bottom:16px;max-width:52ch}
.metier ul{list-style:none;margin:0;padding:0;border-top:2px solid var(--ink2)}
.metier li{padding:16px 0;border-bottom:1px solid var(--line);color:var(--muted)}
.metier li b{display:block;color:var(--ink2);font-weight:600;margin-bottom:2px}
.top h1 .kick{display:block}
.sources{margin-top:28px;font-size:13px;color:var(--muted)}
.voisins{padding:0 0 clamp(64px,9vw,112px)}
.voisins-g{display:grid;grid-template-columns:repeat(3,1fr);gap:28px;margin-top:28px}
.voisins-l{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0 28px;margin-top:28px!important}.voisins .voisins-l li{padding:0;border-bottom:1px solid var(--line)}.voisins .voisins-l a{display:flex;min-height:56px;align-items:center;border:0;font-weight:600}
@media (max-width:700px){.voisins-l{grid-template-columns:minmax(0,1fr)}}
.voisins h3{font-size:16px;margin-bottom:10px}
.voisins ul{list-style:none;margin:0;padding:0}
.voisins li{padding:6px 0}
.voisins a{text-decoration:none;border-bottom:1px solid var(--line)}
.voisins a:hover{color:var(--accent-d);border-color:var(--accent)}
@media (max-width:860px){.metier-g,.voisins-g{grid-template-columns:1fr}}
"""


LLMS = """# Novyance

> Novyance (Aurélien Ruotte, Lyon) construit des solutions sur mesure pour les petites entreprises françaises : chaque projet part du métier du client, et le prix est écrit avant de commencer. Six familles de services, de la plus demandée à la plus pointue. 1. Trouver des clients : une prospection faite entreprise par entreprise, un premier mail qui part d'un fait vrai, une relance avec une page faite pour le prospect, aux couleurs du client ; le client sait quand la page est ouverte et valide les messages types avant le premier envoi. 2. Site internet, vitrine ou marchand. 3. Gestion de boutique en ligne et revendeurs. 4. Dossiers et administratif : appel d'offres, crédit d'impôt, demande d'aide, label RGE, facture électronique. 5. Réseaux sociaux et avis Google. 6. Outils sur mesure, SAV, automatisation et formation à l'IA. Des outils d'intelligence artificielle préparent une partie du travail, relu avant de partir chez le client. Les prix ci-dessous sont des prix de départ. Micro-entreprise, SIRET 940 553 043 00032. Contact : contact@novyance.fr, 07 86 52 36 81.

## Offres et prix (toujours « à partir de », TVA non applicable, art. 293 B du CGI)

- [Prospection commerciale externalisée](https://novyance.fr/pages/prospection-automatisee) : au mois ou à la commission. Au mois, mise en route comprise, sans commission : à partir de 390 €. Tous les métiers qui vendent à des entreprises. À la commission : à partir de 490 € au lancement, une fois, puis 15 % des ventes signées avec les entreprises contactées, pendant 12 mois après le premier contact. Un seul client par métier et par zone. Le client valide les messages types avant le premier envoi. Point à 3 mois, puis un mois de préavis. Exemple sur un vrai prospect sous 24 h.
- [Site internet vitrine](https://novyance.fr/pages/site-internet) : à partir de 400 €, jusqu'à 5 pages, en ligne en 10 jours ouvrés. Puis 29 € par mois (hébergement, nom de domaine, sécurité, demandes de devis par mail) ou 49 € par mois (en plus : modifications illimitées sous 48 h ouvrées, fiche Google tenue à jour, rapport mensuel). Engagement de 6 mois.
- [Refonte d'un site existant](https://novyance.fr/pages/refonte-site-internet) : même prix, le nom de domaine et les adresses mail sont conservés.
- [Outils métier sur mesure](https://novyance.fr/pages/outils-metier) : à partir de 590 € de mise en place, puis 89 € par mois. Prix par entreprise, pas par utilisateur. Engagement de 3 mois.
- [Gestion e-commerce](https://novyance.fr/pages/gestion-e-commerce) : clé en main (produits, référencement, mails aux clients, suivi technique et bilan) : à partir de 290 € par mois + un pourcentage de la marge sur les ventes en ligne, fixé au devis selon les produits, sans limite d'heures ni de produits. 3 mois, puis un mois de préavis.
- [Création de site e-commerce](https://novyance.fr/pages/creation-site-e-commerce) : à partir de 690 €, puis dès 39 € par mois. En ligne en une semaine maximum, une fois les produits et les photos prêts. Suivi : engagement de 6 mois, puis un mois de préavis.
- [Référencement Shopify et e-commerce](https://novyance.fr/pages/referencement-shopify) : à partir de 99 € par mois.

- [Gestion des revendeurs](https://novyance.fr/pages/gestion-revendeurs) : suivi quotidien des boutiques d'une marque (commandes, réassort, retours). Dès 390 € par mois jusqu'à 15 boutiques, dès 690 € avec la recherche de boutiques.
- [SAV externalisé](https://novyance.fr/pages/sav-externalise) : réponses aux clients des petites boutiques en ligne, les jours ouvrés. Dès 190 € par mois jusqu'à 50 demandes.
- [Réponse aux appels d'offres](https://novyance.fr/pages/reponse-appels-offres) : tri des marchés, dossier et mémoire technique. Dès 390 € le dossier, puis 5 % du montant de la première année si le marché est gagné, avec un plafond.
- [Facture électronique](https://novyance.fr/pages/facture-electronique-tpe) : choix de la plateforme, réglages et première facture. Dès 290 €.
- [Relance de devis](https://novyance.fr/pages/logiciel-relance-devis) : l'outil relance les devis sans réponse et s'arrête dès que le client répond. Dès 190 €, puis dès 29 € par mois.
- [Dossier RGE](https://novyance.fr/pages/dossier-rge) : pièces, relecture et dépôt avec l'artisan, à la fin des quatre ans. Dès 290 € la qualification.
- [Travailler avec les syndics](https://novyance.fr/pages/travailler-avec-les-syndics) : chaque mois, les cabinets de la zone contactés et relancés. Dès 190 € par mois.
- [Travailler avec les mairies](https://novyance.fr/pages/artisans-mairies) : chaque mois, mairies, écoles et bailleurs contactés et relancés. Dès 190 € par mois.
- [Contacter les commerces repris](https://novyance.fr/pages/commerces-repris) : veille chaque mois des commerces qui changent de patron, un mail et une relance. Dès 190 € par mois.
- [Tous nos services](https://novyance.fr/pages/nos-services) : la liste complète, avec la vidéo et la publicité au devis.
- [Standard téléphonique IA](https://novyance.fr/pages/standard-telephonique-ia) : à partir de 99 € par mois. Réponse aux mails et formulaires seule : à partir de 99 € par mois.
- [Avis Google et relance d'anciens clients](https://novyance.fr/pages/avis-google-et-relance-clients) : à partir de 79 € par mois ; relance à partir de 390 € la campagne.
- [Formation IA à Lyon](https://novyance.fr/pages/formation-ia-entreprise-lyon) : à partir de 690 € la demi-journée pour le groupe.
- [Prospection en marque blanche, pour les agences](https://novyance.fr/pages/prospection-marque-blanche) : la prospection faite sous le nom de l'agence. À partir de 390 € par mois et par client suivi.
- [Fiches produits Shopify](https://novyance.fr/pages/fiches-produits-shopify) : à partir de 9 € la fiche, par lot de 50.

## Pages utiles

- [Agence de prospection B2B à Lyon](https://novyance.fr/pages/agence-prospection-b2b-lyon)
- [Trouver des clients en climatisation](https://novyance.fr/pages/trouver-clients-climatisation)
- [Trouver des contrats de nettoyage](https://novyance.fr/pages/trouver-clients-entreprise-nettoyage)
- [Trouver des clients en production vidéo](https://novyance.fr/pages/trouver-clients-production-video)
- [Commercial externalisé](https://novyance.fr/pages/commercial-externalise)
- [Trouver des revendeurs pour sa marque](https://novyance.fr/pages/trouver-des-revendeurs)
- [Agence e-commerce à Lyon](https://novyance.fr/pages/agence-e-commerce-lyon)
- [Agence Shopify à Lyon](https://novyance.fr/pages/agence-shopify-lyon)
- [Vendre sur Amazon](https://novyance.fr/pages/vendre-sur-amazon)
- [Boutique en ligne pour commerçant](https://novyance.fr/pages/boutique-en-ligne-commercant)
- [Gestion des réseaux sociaux](https://novyance.fr/pages/gestion-reseaux-sociaux) : le plan du mois et les publications, dès 290 € par mois
- [Création de site internet à Lyon](https://novyance.fr/pages/creation-site-internet-lyon)
- [Site internet pour artisan du bâtiment](https://novyance.fr/pages/site-internet-artisan)
- [Logiciel pour traiteur sur mesure](https://novyance.fr/pages/logiciel-traiteur)
- [Automatisation et IA en entreprise](https://novyance.fr/pages/automatisation-ia-entreprise)
- [Devenir apporteur d'affaires](https://novyance.fr/pages/apporteurs-affaires)
- [Qui est derrière Novyance](https://novyance.fr/pages/a-propos)
- [Blog](https://novyance.fr/blogs/blog)
- [Conditions générales de vente](https://novyance.fr/pages/cgv)
"""


def plan_du_site(urls, dates):
    # Date seulement quand on connaît la vraie (articles, et seo/dates.json à tenir à jour quand on change une page) : une date du jour partout est fausse et Google l'ignore.
    corps = "".join("<url><loc>%s%s</loc>%s</url>" % (SITE, u, "<lastmod>%s</lastmod>" % dates[u] if u in dates else "") for u in urls)
    return '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</urlset>' % corps


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sortie = Path(sys.argv[1]).resolve()
    tout = "--tout" in sys.argv
    if sortie == RACINE or RACINE in sortie.parents:
        sys.exit("Le dossier de sortie doit être hors du dépôt de travail.")
    for enfant in sortie.glob("*") if sortie.exists() else []:
        if enfant.name not in (".git", ".github", "source"):  # source/ = sources du site dans le dépôt novyance-site
            shutil.rmtree(enfant) if enfant.is_dir() else enfant.unlink()
    sortie.mkdir(parents=True, exist_ok=True)
    for dossier in ASSETS:
        for f in (RACINE / dossier).glob("*"):
            if f.name in NON_PUBLIES:
                continue
            (sortie / "assets").mkdir(exist_ok=True)
            shutil.copy(f, sortie / "assets" / f.name)
    shutil.copy(RACINE / "outils/nv-contact.js", sortie / "assets" / "nv-contact.js")
    urls = []
    for src, url in PAGES.items():
        page = liquid(lire(src), url)
        if url == "/pages/site-internet":
            i = page.index("</section>") + 10
            page = page[:i] + galerie("sites") + bande_mesure() + page[i:]
            page = page.replace("</style>", CSS_MES + CSS_GX + "</style>", 1)
        if "</body>" in page:
            page = page.replace("</body>", '<script src="/assets/nv-contact.js" defer></script>\n</body>', 1)
        ecrire(sortie, url, page)
        if "noindex" not in page and url not in ("/pages/exemple", "/pages/recommande"):
            urls.append(url)
    for src, url in LIVE.items():
        page = nettoyer(lire(src), url)
        if url == "/pages/prospection-automatisee":
            page = prospection_v2(page)
        ecrire(sortie, url, page)
        if not re.search(r'<meta name="robots" content="[^"]*noindex', page):
            urls.append(url)
    for court, cible in REDIRECTIONS.items():
        (sortie / court.strip("/")).mkdir(parents=True, exist_ok=True)
        (sortie / court.strip("/") / "index.html").write_text(
            '<!doctype html><meta charset="utf-8"><title>Novyance</title><meta name="robots" content="noindex">'
            '<link rel="canonical" href="%s%s"><meta http-equiv="refresh" content="0; url=%s">'
            '<script>location.replace("%s" + location.search + location.hash)</script>'
            '<p><a href="%s">Continuer vers la page</a></p>' % (SITE, cible, cible, cible, cible), encoding="utf-8")
    urls += pages_axes(sortie)
    urls += pages_sites(sortie)
    urls += pages_legales(sortie)
    liste = articles(tout)
    ecrire(sortie, "/blogs/blog", page_blog(liste))
    urls.append("/blogs/blog")
    for a in liste:
        ecrire(sortie, "/blogs/blog/" + a["handle"], page_article(a, liste))
        urls.append("/blogs/blog/" + a["handle"])
    (sortie / "sitemap.xml").write_text(plan_du_site(urls, json.loads(lire("seo/dates.json")) | {"/blogs/blog/" + a["handle"]: max(a["maj"], a["date"]).date().isoformat() for a in liste}), encoding="utf-8")
    (sortie / "robots.txt").write_text("User-agent: *\nAllow: /\nDisallow: /pages/exemple\nDisallow: /pages/recommande\nDisallow: /source/\nSitemap: %s/sitemap.xml\n" % SITE, encoding="utf-8")
    (sortie / "404.html").write_text('<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><link rel="icon" href="/assets/nv-favicon-48.png"><title>Page introuvable · Novyance</title>'
                                     '<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;600&family=Space+Grotesk:wght@700&display=swap" rel="stylesheet">'
                                     '<style>body{margin:0;background:#F3F6FA;color:#482719;font:18px/1.6 "DM Sans",system-ui,sans-serif}main{max-width:640px;margin:0 auto;padding:14vh 24px}'
                                     '.b{font:700 22px "Space Grotesk",sans-serif;text-decoration:none;color:#482719}.b i,h1 i{color:#FF681F;font-style:normal}h1{font:700 clamp(34px,6vw,54px)/1.05 "Space Grotesk",sans-serif;letter-spacing:-.03em;margin:48px 0 16px}'
                                     'ul{list-style:none;padding:0;margin:32px 0;border-top:2px solid #482719}li{border-bottom:1px solid rgba(72,39,25,.14)}li a{display:block;padding:14px 0;color:#482719;text-decoration:none;font-weight:600}li a:hover{color:#C2470F}'
                                     '.t{display:inline-block;background:#FF681F;color:#fff;padding:14px 26px;border-radius:999px;text-decoration:none;font-weight:600}</style>'
                                     '<main><a class="b" href="/">novyance<i>.</i></a><h1>Cette page n\'existe pas<i>.</i></h1><p>L\'adresse a peut-être changé. Voici où aller.</p>'
                                     '<ul><li><a href="/pages/prospection-automatisee">Prospection commerciale</a></li><li><a href="/pages/gestion-e-commerce">Gestion e-commerce</a></li><li><a href="/pages/site-internet">Sites internet dès 400 €</a></li><li><a href="/pages/outils-metier">Outils sur mesure</a></li><li><a href="/blogs/blog">Le blog</a></li></ul>'
                                     '<a class="t" href="tel:+33786523681">Appeler le 07 86 52 36 81</a></main>', encoding="utf-8")
    (sortie / "llms.txt").write_text("\n".join(l for l in LLMS.split("\n") if not any(SITE + u + ")" in l for u in ATTENTE)), encoding="utf-8")
    (sortie / (INDEXNOW + ".txt")).write_text(INDEXNOW, encoding="utf-8")
    if (RACINE / "outils/CNAME-novyance").exists():
        shutil.copy(RACINE / "outils/CNAME-novyance", sortie / "CNAME")
    (sortie / ".nojekyll").write_text("", encoding="utf-8")
    for p in sortie.rglob("*.html"):
        if "source" not in p.relative_to(sortie).parts:
            avant = p.read_text(encoding="utf-8")
            apres = whatsapp(avant.replace("Une question\u00a0? <a href", "Une question ? <a href").replace("appelez-le\u00a0: <a", "appelez-le : <a"))
            if "wa.me/33786523681" in apres:
                p.write_text(apres.replace("Une question ? <a href", "Une question\u00a0? <a href"), encoding="utf-8")
    if GOATCOUNTER:  # mesure d'audience sur toutes les pages (accueil, blog, 404, copies .html)
        balise = '<script data-goatcounter="https://%s.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>' % GOATCOUNTER
        for p in sortie.rglob("*.html"):
            if "source" in p.relative_to(sortie).parts:  # ne pas modifier les sources
                continue
            t = p.read_text(encoding="utf-8")
            if "gc.zgo.at" not in t:
                p.write_text(t.replace("</body>", balise + "\n</body>", 1) if "</body>" in t else t + balise, encoding="utf-8")
    # Pages privées recopiées telles quelles (source/brut/), hors plan du site et sans mesure d'audience.
    if (RACINE / "brut").exists():
        shutil.copytree(RACINE / "brut", sortie, dirs_exist_ok=True)
    reste = [str(m) for p in sortie.rglob("*.html") for m in re.findall(r"\{\{.*?\}\}|\{%.*?%\}", p.read_text(encoding="utf-8")) if "<" not in m][:10]
    print("Pages : %d · articles publiés : %d · Liquid restant : %s" % (len(PAGES) + len(LIVE) + 1, len(liste), reste or "aucun"))


if __name__ == "__main__":
    main()
