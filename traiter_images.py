#!/usr/bin/env python3
"""Traite toutes les captures déposées dans captures/nouvelles/ (de la plus ancienne à la plus récente),
met à jour carte/ puis régénère la page dans docs/. Les images traitées vont dans captures/archive/,
celles dont le recalage est refusé vont dans captures/refusees/."""
import json, os, re, shutil, subprocess, sys, datetime, unicodedata
import numpy as np, cv2
from PIL import Image

ICI = os.path.dirname(os.path.abspath(__file__))
NOUV, ARCH, REFU = [os.path.join(ICI, 'captures', d) for d in ('nouvelles', 'archive', 'refusees')]
DEPOT, SITE = os.path.join(ICI, 'carte'), os.path.join(ICI, 'docs')
EXT = ('.png', '.jpg', '.jpeg', '.webp')


def lire_nom(f):
    stem = os.path.splitext(f)[0]
    m = re.match(r'^(\d{4}-\d{2}-\d{2})[_ -]+(.+)$', stem)
    if m:
        return m.group(2).strip(), m.group(1), False
    return stem, datetime.date.today().isoformat(), True      # date inconnue -> aujourd'hui, marquée « estimée »


def construire_site():
    j = json.load(open(os.path.join(DEPOT, 'carte.json'), encoding='utf-8'))
    m = j.pop('mosaique')
    im = np.array(Image.open(os.path.join(DEPOT, 'mosaique.png')).convert('RGBA'))
    ys, xs = np.where(im[..., 3] > 0)
    x0, x1, y0, y1 = max(xs.min() - 12, 0), xs.max() + 12, max(ys.min() - 12, 0), ys.max() + 12
    crop = im[y0:y1, x0:x1].astype(float)
    fond = np.array([196, 226, 247], float)          # RGB
    a = crop[..., 3:4] / 255
    rgb = (crop[..., :3] * a + fond * (1 - a)).astype(np.uint8)
    Image.fromarray(rgb).save(os.path.join(SITE, 'capture.jpg'), quality=85)
    j['capture'] = {'x': int(x0 + m['x']), 'y': int(y0 + m['y']), 'w': int(x1 - x0), 'h': int(y1 - y0)}
    json.dump(j, open(os.path.join(SITE, 'carte.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))


def appliquer_zones():
    """Remplace les noms de zones de la carte par ceux de captures/nouvelles/noms-des-zones.txt. Renvoie True si quelque chose a changé."""
    f = os.path.join(NOUV, 'noms-des-zones.txt')
    if not os.path.exists(f):
        return False
    labs = []
    for ligne in open(f, encoding='utf-8'):
        ligne = ligne.strip()
        if not ligne or ligne.startswith('#'):
            continue
        m = re.match(r'^(.+?)\s*=\s*(-?\d+(?:[.,]\d+)?)\s*;\s*(-?\d+(?:[.,]\d+)?)\s*$', ligne)
        if not m:
            print('Ligne ignorée dans zones.txt (format « Nom = x;y ») :', ligne)
            continue
        labs.append({'t': m.group(1).strip(), 'x': float(m.group(2).replace(',', '.')), 'y': float(m.group(3).replace(',', '.'))})
    p = os.path.join(DEPOT, 'carte.json')
    j = json.load(open(p, encoding='utf-8'))
    if j.get('labels') == labs:
        return False
    j['labels'] = labs
    json.dump(j, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('Noms de zones mis à jour : %d zones.' % len(labs))
    return True


def appliquer_notes():
    """Lit captures/nouvelles/notes-des-cases.txt (Emplacement | Objet | Utilité | Statut | Commentaire | Trouvé par | Date)
    et les range dans carte.json. Renvoie True si quelque chose a changé."""
    f = os.path.join(NOUV, 'notes-des-cases.txt')
    if not os.path.exists(f):
        return False
    notes = []
    for ligne in open(f, encoding='utf-8'):
        ligne = ligne.strip()
        if not ligne or ligne.startswith('#'):
            continue
        champs = [c.strip() for c in ligne.split('|')]
        if len(champs) < 2:
            print('Ligne ignorée dans notes-des-cases.txt (séparez les colonnes par « | ») :', ligne)
            continue
        champs += [''] * (7 - len(champs))
        emp, objet, util, statut, comm, par, date = champs[:7]
        m = re.search(r'(-?\d+)\s*;\s*(-?\d+)', emp)
        x = y = None
        if m:
            x, y = int(m.group(1)), int(m.group(2))
            reste = (emp[:m.start()] + emp[m.end():]).strip(' ()')
            if reste:
                comm = (reste + ' — ' + comm) if comm else reste
            if (x + y) % 2:
                print('Numéro de case impossible (x+y doit être pair) :', ligne)
                x = y = None
        elif emp:
            comm = (emp + ' — ' + comm) if comm else emp
        notes.append({'x': x, 'y': y, 'objet': objet, 'utilite': util, 'statut': statut, 'commentaire': comm, 'par': par, 'date': date})
    p = os.path.join(DEPOT, 'carte.json')
    j = json.load(open(p, encoding='utf-8'))
    if j.get('notes') == notes:
        return False
    j['notes'] = notes
    json.dump(j, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('Notes des cases mises à jour : %d notes.' % len(notes))
    return True


def appliquer_grottes():
    """Lit captures/nouvelles/liste-des-grottes.txt (Nom | Entrée x;y | Fichier image | Commentaire | Case dans la grotte), copie les images
    de captures/nouvelles/grottes/ vers docs/grottes/ et range la liste dans carte.json. Renvoie True si quelque chose a changé."""
    f = os.path.join(NOUV, 'liste-des-grottes.txt')
    if not os.path.exists(f):
        return False
    dossier = os.path.join(NOUV, 'grottes')
    out = os.path.join(SITE, 'grottes')
    os.makedirs(out, exist_ok=True)
    grottes = []
    for ligne in open(f, encoding='utf-8'):
        ligne = ligne.strip()
        if not ligne or ligne.startswith('#'):
            continue
        ch = [c.strip() for c in ligne.split('|')]
        ch += [''] * (6 - len(ch))
        nom, emp, fic, comm, dedans, rep = ch[:6]
        mr = re.match(r'^(-?\d+)\s*;\s*(-?\d+)\s*@\s*([\d.]+)\s*,\s*([\d.]+)\s*/\s*([\d.]+)$', rep)
        md = re.search(r'(-?\d+)\s*;\s*(-?\d+)', dedans)
        m = re.search(r'(-?\d+)\s*;\s*(-?\d+)', emp)
        if not nom or not fic:
            print('Ligne ignorée dans liste-des-grottes.txt :', ligne)
            continue
        src = os.path.join(dossier, fic)
        if not os.path.exists(src):
            print('Image introuvable pour la grotte « %s » : %s (à déposer dans captures/nouvelles/grottes/)' % (nom, fic))
            continue
        im = Image.open(src).convert('RGB')
        if max(im.size) > 1600:
            k = 1600 / max(im.size)
            im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
        nomf = re.sub(r'[^A-Za-z0-9_-]+', '-', os.path.splitext(fic)[0]).strip('-') + '.jpg'
        im.save(os.path.join(out, nomf), quality=88)
        e = (int(m.group(1)), int(m.group(2))) if m else None
        if e and (e[0] + e[1]) % 2:
            print('Numéro de case impossible (x+y doit être pair) :', ligne)
            e = None
        grottes.append({'nom': nom, 'entree': list(e) if e else None, 'image': 'grottes/' + nomf, 'commentaire': comm, 'case_grotte': [int(md.group(1)), int(md.group(2))] if md else None,
                        'repere': {'x': int(mr.group(1)), 'y': int(mr.group(2)), 'px': float(mr.group(3)), 'py': float(mr.group(4)), 'dx': float(mr.group(5))} if mr else None})
    p = os.path.join(DEPOT, 'carte.json')
    j = json.load(open(p, encoding='utf-8'))
    if j.get('grottes') == grottes:
        return False
    j['grottes'] = grottes
    json.dump(j, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('Grottes mises à jour : %d grottes.' % len(grottes))
    return True


def appliquer_manuels():
    """Lit captures/nouvelles/terrains-manuels.txt (« x;y = Terrain ») et force ces cases, quelles que soient les captures.
    Renvoie True si quelque chose a changé."""
    f = os.path.join(NOUV, 'terrains-manuels.txt')
    if not os.path.exists(f):
        return False

    def norm(s):
        s = unicodedata.normalize('NFD', s.lower())
        return ''.join(c for c in s if unicodedata.category(c) != 'Mn').strip()
    p = os.path.join(DEPOT, 'carte.json')
    j = json.load(open(p, encoding='utf-8'))
    noms = {}
    for i, T in enumerate(j['terrains']):
        if T.get('nom'):
            noms[norm(T['nom'])] = i
    noms.setdefault('barriere infranchissable', noms.get('barriere'))
    voulu = {}
    for ligne in open(f, encoding='utf-8'):
        ligne = ligne.strip()
        if not ligne or ligne.startswith('#'):
            continue
        m = re.match(r'^(-?\d+)\s*;\s*(-?\d+)\s*=\s*(.+)$', ligne)
        if not m:
            print('Ligne ignorée dans terrains-manuels.txt (format « x;y = Terrain ») :', ligne)
            continue
        x, y, nom = int(m.group(1)), int(m.group(2)), m.group(3).strip()
        if (x + y) % 2:
            print('Numéro de case impossible (x+y doit être pair) :', ligne)
            continue
        if noms.get(norm(nom)) is None:
            print('Terrain inconnu « %s » (terrains connus : %s) : %s' % (nom, ', '.join(T['nom'] for T in j['terrains'] if T.get('nom')), ligne))
            continue
        voulu[(x, y)] = noms[norm(nom)]
    if not voulu:
        return False
    srcs = j['sources']
    si = next((i for i, s in enumerate(srcs) if s.get('fichier') == 'terrains-manuels.txt'), None)
    if si is None:
        srcs.append({'nom': 'Correction manuelle', 'date': datetime.date.today().isoformat(), 'date_estimee': False, 'fichier': 'terrains-manuels.txt'})
        si = len(srcs) - 1
    par_case = {(c[0], c[1]): c for c in j['cells']}
    change = 0
    for (x, y), t in voulu.items():
        c = par_case.get((x, y))
        if c is None:
            j['cells'].append([x, y, t, si, 0]); change += 1
        elif c[2] != t or c[3] != si or c[4]:
            c[2], c[3], c[4] = t, si, 0; change += 1
    if not change:
        return False
    json.dump(j, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('Terrains manuels appliqués : %d case(s) modifiée(s).' % change)
    return True


ICONES_OK = ('bivouac', 'caverne', 'coffre', 'coffre_niv1', 'coffre_niv2', 'coffre_niv3', 'coffre_scelle', 'coffre_ouvert', 'tunnel', 'camp_entrainement', 'salle_golem', 'salle_troll', 'portail_bronze')


def appliquer_icones_manuelles():
    """Lit captures/nouvelles/icones-manuelles.txt (« x;y = coffre » ou « x;y = aucune ») et force ces icônes,
    quelles que soient les captures. Renvoie True si quelque chose a changé."""
    f = os.path.join(NOUV, 'icones-manuelles.txt')
    if not os.path.exists(f):
        return False
    voulu = {}
    for ligne in open(f, encoding='utf-8'):
        ligne = ligne.strip()
        if not ligne or ligne.startswith('#'):
            continue
        m = re.match(r'^(-?\d+)\s*;\s*(-?\d+)\s*=\s*([A-Za-z0-9_ ]+)$', ligne)
        v = m and m.group(3).strip().lower().replace(' ', '_')
        if not m or (v not in ICONES_OK and v != 'aucune'):
            print('Ligne ignorée dans icones-manuelles.txt (format « x;y = %s » ou « aucune ») : %s' % (' / '.join(ICONES_OK), ligne))
            continue
        voulu[(int(m.group(1)), int(m.group(2)))] = v
    if not voulu:
        return False
    p = os.path.join(DEPOT, 'carte.json')
    j = json.load(open(p, encoding='utf-8'))
    srcs = j['sources']
    si = next((i for i, s in enumerate(srcs) if s.get('fichier') == 'terrains-manuels.txt'), None)
    if si is None:
        srcs.append({'nom': 'Correction manuelle', 'date': datetime.date.today().isoformat(), 'date_estimee': False, 'fichier': 'terrains-manuels.txt'})
        si = len(srcs) - 1
    ic = j.get('icones', [])
    par = {(i[0], i[1]): i for i in ic}
    change = 0
    for (x, y), v in voulu.items():
        cur = par.get((x, y))
        if v == 'aucune':
            if cur is not None:
                ic.remove(cur); change += 1
        elif cur is None:
            ic.append([x, y, v, si]); change += 1
        elif cur[2] != v:
            cur[2], cur[3] = v, si; change += 1
    if not change:
        return False
    j['icones'] = ic
    json.dump(j, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('Icônes manuelles appliquées : %d case(s) modifiée(s).' % change)
    return True


def appliquer_noms_terrains():
    """Lit captures/nouvelles/noms-des-terrains.txt (« 9 = Tyrolienne ») et renomme les terrains. Renvoie True si quelque chose a changé."""
    f = os.path.join(NOUV, 'noms-des-terrains.txt')
    if not os.path.exists(f):
        return False
    p = os.path.join(DEPOT, 'carte.json')
    j = json.load(open(p, encoding='utf-8'))
    change = 0
    for ligne in open(f, encoding='utf-8'):
        ligne = ligne.strip()
        if not ligne or ligne.startswith('#'):
            continue
        m = re.match(r'^(\d+)\s*=\s*(.+)$', ligne)
        if not m or int(m.group(1)) >= len(j['terrains']):
            print('Ligne ignorée dans noms-des-terrains.txt (format « numéro = Nom ») :', ligne)
            continue
        T = j['terrains'][int(m.group(1))]
        if T.get('nom') != m.group(2).strip():
            T['nom'] = m.group(2).strip(); change += 1
    if not change:
        return False
    json.dump(j, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('Noms de terrains mis à jour : %d.' % change)
    return True


def appliquer_liens_manuels():
    """Lit captures/nouvelles/liens-manuels.txt (« déplacer x;y -> x2;y2 ») : déplace l'extrémité d'un lien (tunnel ou tyrolienne)
    et la marque comme confirmée. Renvoie True si quelque chose a changé."""
    f = os.path.join(NOUV, 'liens-manuels.txt')
    if not os.path.exists(f):
        return False
    p = os.path.join(DEPOT, 'carte.json')
    j = json.load(open(p, encoding='utf-8'))
    change = 0
    for ligne in open(f, encoding='utf-8'):
        ligne = ligne.strip()
        if not ligne or ligne.startswith('#'):
            continue
        m = re.match(r'^d[ée]placer\s+(-?\d+)\s*;\s*(-?\d+)\s*->\s*(-?\d+)\s*;\s*(-?\d+)$', ligne, re.I)
        if not m:
            print('Ligne ignorée dans liens-manuels.txt (format « déplacer x;y -> x;y ») :', ligne)
            continue
        a, b = [int(m.group(1)), int(m.group(2))], [int(m.group(3)), int(m.group(4))]
        for l in j.get('liens', []):
            for k in ('a', 'b'):
                if l[k] == a:
                    l[k] = b; l.pop('approx', None); change += 1
    if not change:
        return False
    json.dump(j, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('Liens déplacés : %d extrémité(s).' % change)
    return True


def appliquer_territoires():
    """Lit captures/nouvelles/territoires.txt (Nom | couleur | x;y x;y ...) et le range dans carte.json. Renvoie True si quelque chose a changé."""
    f = os.path.join(NOUV, 'territoires.txt')
    if not os.path.exists(f):
        return False
    terr = []
    for ligne in open(f, encoding='utf-8'):
        ligne = ligne.strip()
        if not ligne or ligne.startswith('#'):
            continue
        ch = [c.strip() for c in ligne.split('|')]
        if len(ch) < 3:
            print('Ligne ignorée dans territoires.txt (format « Nom | couleur | x;y x;y ... ») :', ligne)
            continue
        cases = [[int(a), int(b)] for a, b in re.findall(r'(-?\d+)\s*;\s*(-?\d+)', ch[2]) if (int(a) + int(b)) % 2 == 0]
        terr.append({'nom': ch[0], 'couleur': ch[1].lower(), 'cases': cases})
    p = os.path.join(DEPOT, 'carte.json')
    j = json.load(open(p, encoding='utf-8'))
    if j.get('territoires') == terr:
        return False
    j['territoires'] = terr
    json.dump(j, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('Territoires mis à jour : %d territoire(s).' % len(terr))
    return True


def _sauvegarde():
    """Copie de carte/ avant intégration d'une capture, pour pouvoir annuler si le résultat est incohérent."""
    tmp = os.path.join(ICI, '.sauvegarde_carte')
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(DEPOT, tmp)
    return tmp


def _restaurer(tmp):
    shutil.rmtree(DEPOT, ignore_errors=True)
    shutil.copytree(tmp, DEPOT)
    shutil.rmtree(tmp, ignore_errors=True)


def _verifier_apres_import(tmp, c):
    """Détecte une capture mal recalée : beaucoup de cases modifiées, ou des cases bien en dehors du monde déjà connu."""
    try:
        avant = json.load(open(os.path.join(tmp, 'carte.json'), encoding='utf-8'))['cells']
        apres = json.load(open(os.path.join(DEPOT, 'carte.json'), encoding='utf-8'))['cells']
    except Exception:
        return None
    tot = c['confirmees'] + c['modifiees']
    if tot and c['modifiees'] > 0.08 * tot and c['modifiees'] > 40:
        return '%d cases modifiées sur %d comparées' % (c['modifiees'], tot)
    if len(avant) > 3000:
        xs = [a[0] for a in avant]; ys = [a[1] for a in avant]
        x0, x1, y0, y1 = min(xs) - 4, max(xs) + 4, min(ys) - 4, max(ys) + 4
        vus = {(a[0], a[1]) for a in avant}
        dehors = sum(1 for a in apres if (a[0], a[1]) not in vus and not (x0 <= a[0] <= x1 and y0 <= a[1] <= y1))
        if dehors > 15:
            return '%d nouvelles cases en dehors du monde connu' % dehors
    return None


DONNEES = {'noms-des-zones.txt', 'notes-des-cases.txt', 'liste-des-grottes.txt', 'terrains-manuels.txt', 'icones-manuelles.txt',
           'noms-des-terrains.txt', 'liens-manuels.txt', 'territoires.txt'}


def est_svg(f):
    """Fichier .txt/.svg/.html contenant la carte SVG exportée du jeu (et pas l'un des fichiers de données)."""
    if f in DONNEES or not f.lower().endswith(('.txt', '.svg', '.html', '.htm')):
        return False
    try:
        with open(os.path.join(NOUV, f), encoding='utf-8', errors='ignore') as h:
            return '<svg' in h.read(3000)
    except OSError:
        return False


def traiter_svg(f, nom, date, est):
    """Importe la carte SVG exportée du jeu : terrains, brouillard, icônes, liens, territoires, personnages (le plus récent l'emporte)."""
    import importer_svg
    texte = open(os.path.join(NOUV, f), encoding='utf-8', errors='ignore').read()
    svg = importer_svg.lire(texte)
    p = os.path.join(DEPOT, 'carte.json')
    j = json.load(open(p, encoding='utf-8'))
    j['sources'].append({'nom': nom, 'date': date, 'date_estimee': est, 'fichier': f, 'svg': True})
    idx = len(j['sources']) - 1
    def coords(nom_fichier):
        f2 = os.path.join(NOUV, nom_fichier)
        if not os.path.exists(f2):
            return frozenset()
        return frozenset((int(a), int(b)) for a, b in re.findall(r'^\s*(-?\d+)\s*;\s*(-?\d+)\s*=', open(f2, encoding='utf-8').read(), re.M))
    st = importer_svg.integrer(j, svg, idx, date, coords('terrains-manuels.txt'), coords('icones-manuelles.txt'))
    j.setdefault('journal', []).append({'image': f, 'nom': nom, 'date': date, 'type': 'svg', 'statut': 'OK', 'cases': st})
    json.dump(j, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    if importer_svg.territoires_txt(svg, os.path.join(NOUV, 'territoires.txt')):
        appliquer_territoires()
    print('OK      %s (%s, %s%s) : %d nouvelles cases, %d confirmées, %d modifiées, %d personnages'
          % (f, nom, date, ' estimée' if est else '', st['nouvelles'], st['confirmees'], st['modifiees'], st['personnages']))
    return True


def nettoyer_mosaique():
    """Une seule fois : efface les personnages (points bleus/rouges, contours jaunes) de la mosaïque des captures déjà fusionnées."""
    pj = os.path.join(DEPOT, 'carte.json')
    j = json.load(open(pj, encoding='utf-8'))
    if j.get('mosaique_nettoyee'):
        return False
    try:
        import cv2
        import maj_carte
        from nettoyage import retirer_personnages
        chemin = os.path.join(DEPOT, 'mosaique.png')
        im = cv2.imread(chemin, cv2.IMREAD_UNCHANGED)
        h = maj_carte.Depot(DEPOT).h_ref
        cv2.imwrite(chemin, retirer_personnages(im, h))
    except Exception as e:
        print('Nettoyage de la mosaïque impossible :', e)
        return False
    j = json.load(open(pj, encoding='utf-8'))
    j['mosaique_nettoyee'] = True
    json.dump(j, open(pj, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('Mosaïque nettoyée : personnages effacés des captures.')
    return True


def main():
    os.makedirs(ARCH, exist_ok=True); os.makedirs(REFU, exist_ok=True)
    nettoye = nettoyer_mosaique()
    zones = appliquer_zones()
    zones = appliquer_notes() or zones
    zones = appliquer_grottes() or zones
    zones = appliquer_noms_terrains() or zones
    zones = appliquer_territoires() or zones
    zones = appliquer_liens_manuels() or zones
    zones = nettoye or zones
    imgs = sorted(f for f in os.listdir(NOUV) if f.lower().endswith(EXT) or est_svg(f))
    if not imgs:
        zones = appliquer_manuels() or zones
        zones = appliquer_icones_manuelles() or zones
        if zones:
            construire_site()
            print('Page mise à jour (noms de zones).')
        else:
            print('Aucune nouvelle capture.')
        return 0
    items = sorted((lire_nom(f) + (f,) for f in imgs), key=lambda t: (t[1], t[3]))
    ok = 0
    for nom, date, est, f in items:
        src = os.path.join(NOUV, f)
        if est_svg(f):
            try:
                traiter_svg(f, nom, date, est)
                shutil.move(src, os.path.join(ARCH, f)); ok += 1
            except Exception as e:
                print('REFUSÉ  %s : %s' % (f, e))
                shutil.move(src, os.path.join(REFU, f))
            continue
        cmd = [sys.executable, '-I', os.path.join(ICI, 'maj_carte.py'), '--depot', DEPOT, '--image', src, '--nom', nom, '--date', date]
        if est:
            cmd.append('--date-estimee')
        sauve = _sauvegarde()
        r = subprocess.run(cmd, capture_output=True, text=True)
        try:
            log = json.loads(r.stdout[r.stdout.index('{'):r.stdout.rindex('}') + 1])
        except Exception:
            log = {}
        if r.returncode == 0 and log.get('statut') == 'OK':
            c = log['cases']; d = log['decalage_cases']
            raison = _verifier_apres_import(sauve, c)
            if raison:
                _restaurer(sauve)
                print('REFUSÉ  %s : capture incohérente avec la carte (%s). La carte n\'a pas été modifiée.' % (f, raison))
                shutil.move(src, os.path.join(REFU, f))
                continue
            print('OK      %s (%s, %s%s) : %d identiques sur %d comparées, %d nouvelles, %d confirmées, %d modifiées, %d non reconnues'
                  % (f, nom, date, ' estimée' if est else '', d['identiques'], d['cases_comparees'], c['nouvelles'], c['confirmees'], c['modifiees'], log.get('cases_non_reconnues', 0)))
            ic = log.get('icones')
            if isinstance(ic, dict):
                print('        icônes : %d nouvelles, %d confirmées, %d modifiées, %d retirées' % (ic['nouvelles'], ic['confirmees'], ic['modifiees'], ic['retirees']))
            for t in log.get('nouveaux_terrains', []):
                print('        nouveau terrain détecté :', t)
            shutil.move(src, os.path.join(ARCH, f)); ok += 1
        else:
            print('REFUSÉ  %s : %s' % (f, (r.stderr.strip().splitlines() or ['erreur inconnue'])[-1]))
            shutil.move(src, os.path.join(REFU, f))
    shutil.rmtree(os.path.join(ICI, '.sauvegarde_carte'), ignore_errors=True)
    man = appliquer_manuels()
    man = appliquer_icones_manuelles() or man
    if ok or zones or man or nettoye:
        construire_site()
        print('Page mise à jour (%d capture(s) intégrée(s)).' % ok)
    return 0


if __name__ == '__main__':
    sys.exit(main())
