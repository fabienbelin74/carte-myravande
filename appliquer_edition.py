#!/usr/bin/env python3
"""Applique une demande « [Carte] x;y » créée depuis le bouton « Modifier cette case » de la page.
Lit l'événement GitHub (variable GITHUB_EVENT_PATH), met à jour les fichiers texte de captures/nouvelles/
et écrit un compte rendu dans le fichier indiqué par la variable RESUME."""
import json, os, re, sys, datetime, unicodedata, io
import urllib.request

ICI = os.path.dirname(os.path.abspath(__file__))
NOUV = os.path.join(ICI, 'captures', 'nouvelles')
ICONES = ('bivouac', 'caverne', 'coffre', 'coffre_niv1', 'coffre_niv2', 'coffre_niv3', 'coffre_scelle', 'coffre_ouvert', 'tunnel', 'camp_entrainement', 'salle_golem', 'salle_troll', 'portail_bronze', 'aucune')


def norm(s):
    s = unicodedata.normalize('NFD', s.lower())
    return ''.join(c for c in s if unicodedata.category(c) != 'Mn').strip()


def propre(s, n=300):
    return re.sub(r'\s+', ' ', s.replace('|', '/')).strip()[:n]


def remplacer_ligne(fichier, x, y, ligne, entete):
    chemin = os.path.join(NOUV, fichier)
    lignes = open(chemin, encoding='utf-8').read().split('\n') if os.path.exists(chemin) else entete.split('\n')
    motif = re.compile(r'^\s*%d\s*;\s*%d\s*=' % (x, y))
    lignes = [l for l in lignes if not motif.match(l)]
    while lignes and lignes[-1] == '':
        lignes.pop()
    lignes.append(ligne)
    open(chemin, 'w', encoding='utf-8').write('\n'.join(lignes) + '\n')


def telecharger(url):
    """Télécharge une image jointe à la demande. Essaie sans, puis avec le jeton GitHub. Renvoie les octets ou None."""
    essais = [{}]
    if os.environ.get('GITHUB_TOKEN'):
        essais.append({'Authorization': 'Bearer ' + os.environ['GITHUB_TOKEN']})
    for ent in essais:
        try:
            req = urllib.request.Request(url, headers=dict({'User-Agent': 'carte-bot'}, **ent))
            return urllib.request.urlopen(req, timeout=60).read()
        except Exception as e:
            print('Téléchargement impossible (%s) : %s' % (url, e))
    return None


def ajouter_grotte(champs, corps, fin):
    from PIL import Image
    nom = propre(champs.get('grotte', ''), 80)
    m = re.match(r'^(-?\d+)\s*;\s*(-?\d+)$', champs.get('entree', ''))
    if not nom or not m or (int(m.group(1)) + int(m.group(2))) % 2:
        return fin('Demande ignorée : nom de grotte ou case d\'entrée invalide.')
    x, y = int(m.group(1)), int(m.group(2))
    slug = re.sub(r'[^A-Za-z0-9]+', '-', unicodedata.normalize('NFD', nom).encode('ascii', 'ignore').decode()).strip('-').lower() or 'grotte'
    fic = slug + '.png'
    dossier = os.path.join(NOUV, 'grottes')
    os.makedirs(dossier, exist_ok=True)
    urls = re.findall(r'!\[[^\]]*\]\((https?://[^)\s]+)\)', corps) + re.findall(r'<img[^>]+src="(https?://[^"]+)"', corps)
    msgs = []
    if urls:
        data = telecharger(urls[0])
        try:
            im = Image.open(io.BytesIO(data)).convert('RGB')
            im.save(os.path.join(dossier, fic))
            msgs.append('image enregistrée')
        except Exception as e:
            print('Image illisible :', e)
            data = None
        if data is None or not os.path.exists(os.path.join(dossier, fic)):
            msgs.append('IMAGE NON RÉCUPÉRÉE : déposez-la à la main dans captures/nouvelles/grottes/ sous le nom ' + fic)
    elif not os.path.exists(os.path.join(dossier, fic)):
        msgs.append('AUCUNE IMAGE jointe : déposez-la dans captures/nouvelles/grottes/ sous le nom ' + fic)
    ded = re.search(r'(-?\d+)\s*;\s*(-?\d+)', champs.get('dedans', ''))
    ligne = ' | '.join([nom, '%d;%d' % (x, y), fic, propre(champs.get('commentaire', ''), 200), ('%s;%s' % ded.groups()) if ded else '', ''])
    chemin = os.path.join(NOUV, 'liste-des-grottes.txt')
    lignes = open(chemin, encoding='utf-8').read().split('\n') if os.path.exists(chemin) else []
    ancien = ''
    nouv = []
    for l in lignes:
        c = [t.strip() for t in l.split('|')]
        if not l.startswith('#') and len(c) >= 2 and c[0] == nom and c[1] == '%d;%d' % (x, y):
            ancien = c[5] if len(c) > 5 else ''
            continue
        nouv.append(l)
    while nouv and nouv[-1] == '':
        nouv.pop()
    nouv.append(ligne[:-1] + ancien if ancien else ligne)
    open(chemin, 'w', encoding='utf-8').write('\n'.join(nouv) + '\n')
    if not re.search(r'^\s*%d\s*;\s*%d\s*=' % (x, y), open(os.path.join(NOUV, 'icones-manuelles.txt'), encoding='utf-8').read() if os.path.exists(os.path.join(NOUV, 'icones-manuelles.txt')) else '', re.M):
        remplacer_ligne('icones-manuelles.txt', x, y, '%d;%d = caverne' % (x, y), '')
        msgs.append('icône caverne posée en %d;%d' % (x, y))
    return fin('Grotte « %s » (entrée %d;%d) ajoutée — %s. La carte sera à jour dans une minute.' % (nom, x, y, ' ; '.join(msgs)))


def main():
    resume = os.environ.get('RESUME', os.path.join(ICI, 'resume-edition.txt'))
    ev = json.load(open(os.environ['GITHUB_EVENT_PATH'], encoding='utf-8'))
    auteur = ev['issue']['user']['login']
    champs = {}
    for l in (ev['issue'].get('body') or '').splitlines():
        m = re.match(r'^\s*([a-z]+)\s*:\s*(.*)$', l)
        if m:
            champs[m.group(1)] = m.group(2).strip()
    msgs = []

    def fin(txt):
        open(resume, 'w', encoding='utf-8').write(txt)
        print(txt)
        return 0
    if champs.get('grotte'):
        return ajouter_grotte(champs, ev['issue'].get('body') or '', fin)
    m = re.match(r'^(-?\d+)\s*;\s*(-?\d+)$', champs.get('case', ''))
    if not m or (int(m.group(1)) + int(m.group(2))) % 2:
        return fin('Demande ignorée : numéro de case invalide (« %s »).' % champs.get('case', ''))
    x, y = int(m.group(1)), int(m.group(2))
    j = json.load(open(os.path.join(ICI, 'carte', 'carte.json'), encoding='utf-8'))
    noms = {norm(T['nom']): T['nom'] for T in j['terrains'] if T.get('nom')}
    t = champs.get('terrain', '')
    if t:
        if norm(t) in noms:
            remplacer_ligne('terrains-manuels.txt', x, y, '%d;%d = %s' % (x, y, noms[norm(t)]), '')
            msgs.append('terrain : ' + noms[norm(t)])
        else:
            msgs.append('terrain « %s » inconnu, ignoré' % propre(t, 40))
    ic = champs.get('icone', '').lower().replace(' ', '_')
    if ic:
        if ic in ICONES:
            remplacer_ligne('icones-manuelles.txt', x, y, '%d;%d = %s' % (x, y, ic), '')
            msgs.append('icône : ' + ic)
        else:
            msgs.append('icône « %s » inconnue, ignorée' % propre(ic, 40))
    objet = propre(champs.get('objet', ''), 120)
    if objet:
        ligne = ' | '.join([('%d;%d' % (x, y)), objet, propre(champs.get('utilite', ''), 120), propre(champs.get('statut', ''), 120),
                            propre(champs.get('commentaire', '')), propre(champs.get('par', '') or auteur, 60),
                            datetime.date.today().strftime('%d/%m')])
        chemin = os.path.join(NOUV, 'notes-des-cases.txt')
        with open(chemin, 'a', encoding='utf-8') as f:
            f.write('\n' + ligne + '\n')
        msgs.append('note : ' + objet)
    if not msgs:
        return fin('Demande de %s sur la case %d;%d : rien à modifier.' % (auteur, x, y))
    return fin('Case %d;%d modifiée par %s — %s. La carte sera à jour dans une minute.' % (x, y, auteur, ' ; '.join(msgs)))


if __name__ == '__main__':
    sys.exit(main())
