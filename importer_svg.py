#!/usr/bin/env python3
"""Lecture de la carte SVG exportée depuis le jeu (Inspecteur -> Copier -> HTML externe)."""
import re, math

R = 10.0
HY = R * math.sqrt(3) / 2          # 8.66 : pas vertical
HX = 15.0                          # pas horizontal


def _cases_du_chemin(d):
    """Un <path> de cellules : un sous-chemin hexagonal par case -> liste de (x,y)."""
    out = []
    for sub in d.split('M')[1:]:
        nb = [float(v) for v in re.findall(r'-?\d+(?:\.\d+)?', sub)]
        xs, ys = nb[0::2][:6], nb[1::2][:6]
        if len(xs) < 6:
            continue
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        x, y = round(cx / HX), round(cy / HY)
        if (x + y) % 2:
            continue
        out.append((x, y))
    return out


def _pt(x, y):
    return round(x / HX), round(y / HY)


def _centre_proche(px, py):
    """Case valide (x+y pair) la plus proche d'un point en coordonnées SVG."""
    bx, by, bd = None, None, 1e18
    x0, y0 = round(px / HX), round(py / HY)
    for dx in range(-2, 3):
        for dy in range(-3, 4):
            x, y = x0 + dx, y0 + dy
            if (x + y) % 2:
                continue
            d = (x * HX - px) ** 2 + (y * HY - py) ** 2
            if d < bd:
                bx, by, bd = x, y, d
    return bx, by


def _attr(a, n):
    m = re.search(r'\b%s="([^"]*)"' % n, a)
    return m.group(1) if m else None


def lire(texte):
    noms = []
    mn = re.search(r'<!--PERSOS:(.*?)-->', texte, re.S)
    if mn:
        try:
            import json as _json
            noms = [d for d in _json.loads(mn.group(1)) if isinstance(d, dict) and 'x' in d and 'y' in d and d.get('nom')]
        except Exception:
            noms = []
    t = re.sub(r'<image\b[^>]*>', '', texte)
    if '<svg' not in t:
        raise ValueError('pas un SVG')
    paths = []
    for m in re.finditer(r'<path\b([^>]*)>', t):
        a = m.group(1)
        d = _attr(a, 'd')
        if d:
            paths.append((a, d, m.start()))
    res = {'couleurs': {}, 'brouillard': set(), 'tunnel_entrees': set(), 'liens_tunnel': [], 'liens_tyro': [],
           'contours': {}, 'coffres': {}, 'personnages': [], 'noms': noms}
    # --- cases par couleur
    for a, d, pos in paths:
        if 'stroke="rgba(0, 0, 0, 0.3)"' in a and 'stroke-width="0.6"' in a:
            f = _attr(a, 'fill')
            res['couleurs'].setdefault(f, []).append(_cases_du_chemin(d))
    # --- brouillard
    for a, d, pos in paths:
        if 'url(#carte-hachures)' in a:
            res['brouillard'] = set(_cases_du_chemin(d))
    # --- icônes (petits chemins hors cases)
    def debuts(d):
        return [tuple(float(v) for v in re.findall(r'-?\d+(?:\.\d+)?', s)[:2]) for s in d.split('M')[1:]]
    for a, d, pos in paths:
        f = _attr(a, 'fill'); s = _attr(a, 'stroke')
        if f == '#8D5524':
            res['coffres'].update({_centre_proche(*p): 'coffre' for p in debuts(d)})
        elif f == '#3E2A4F':
            # coffres scellés/ouverts : on reconnaît l'ouvert au chemin #120A18 juste avant
            res['coffres'].setdefault('_violets', []).append(debuts(d))
        elif f == '#120A18':
            res['coffres'].setdefault('_ouverts', []).append(debuts(d))
        # liens
        da = _attr(a, 'stroke-dasharray')
        if da == '0 6' and s == '#4E342E':
            res['liens_tunnel'] = _segments(d)
        elif da == '6 4' and s and s.startswith('rgba(38'):
            res['liens_tyro'] = _segments(d)
        elif s in ('#1E88E5', '#E53935') and _attr(a, 'stroke-width') == '3':
            res['contours'].setdefault(s, []).append(_segments(d))
    # --- personnages
    i = t.find('calque-personnages')
    if i >= 0:
        for m in re.finditer(r'<(polygon|circle|g) class="carte-point" style="transform: translate\((-?[\d.]+)px, (-?[\d.]+)px\);"([^>]*)>', t[i:]):
            tag, px, py, rest = m.groups()
            x, y = _pt(float(px), float(py))
            if tag == 'g':
                res['personnages'].append((x, y, 'marqueur'))
            else:
                col = _attr(rest, 'fill')
                res['personnages'].append((x, y, {'#1E88E5': 'bleu', '#E53935': 'rouge'}.get(col, 'gris')))
    return res


def _segments(d):
    seg = []
    for sub in d.split('M')[1:]:
        nb = [float(v) for v in re.findall(r'-?\d+(?:\.\d+)?', sub)]
        pts = list(zip(nb[0::2], nb[1::2]))
        seg.append(pts)
    return seg


# ---------------------------------------------------------------- fusion dans carte.json
COUL_TERRAIN = {'#1976D2': 1, '#5D4037': 0, '#E8D18A': 7, '#8BC34A': 3, '#B3E5FC': 6, '#2E7D32': 2,
                '#9E9E9E': 4, '#F4F6F8': 5, '#000000': 9}
ICONE_COUL = {'#455A64': 'bivouac', '#4A4541': 'caverne', '#8A837C': 'portail_bronze'}
ICONES_SALLES_CAMPS = ('camp_entrainement', 'salle_golem', 'salle_troll')
COFFRES_NIVEAU = ('coffre_niv1', 'coffre_niv2', 'coffre_niv3')
VOIS = ((1, 1), (1, -1), (-1, 1), (-1, -1), (0, 2), (0, -2))


def _k(vx, vy):
    return (round(vx * 2), round(vy * 2))


def _cle_arete(p, q):
    return _k((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)


def _cases_du_territoire(groupes):
    """Cases entourées par les arêtes d'un contour (remplissage borné à 400 cases)."""
    bloque = set()
    for g in groupes:
        for pts in g:
            for p, q in zip(pts, pts[1:]):
                bloque.add(_cle_arete(p, q))

    def passe(x, y, ex, ey):
        return _k(x * HX + ex * HX / 2, y * HY + ey * HY / 2) not in bloque

    graines = set()
    for (kx, ky) in bloque:
        mx, my = kx / 2, ky / 2
        for ex, ey in VOIS:
            x, y = round((mx - ex * HX / 2) / HX), round((my - ey * HY / 2) / HY)
            if (x + y) % 2 == 0 and _k(x * HX + ex * HX / 2, y * HY + ey * HY / 2) == (kx, ky):
                graines.add((x, y))
    dedans, vus = set(), set()
    for s in graines:
        if s in vus:
            continue
        comp, pile, ok = {s}, [s], True
        while pile and ok:
            x, y = pile.pop()
            for ex, ey in VOIS:
                n = (x + ex, y + ey)
                if n in comp or not passe(x, y, ex, ey):
                    continue
                comp.add(n); pile.append(n)
                if len(comp) > 400:
                    ok = False; break
        vus |= comp
        if ok:
            dedans |= comp
    return dedans


def integrer(j, svg, src_idx, date, prot_terrain=frozenset(), prot_icone=frozenset()):
    """Fusionne la carte SVG lue (dict de lire()) dans le dict carte.json. Le plus récent l'emporte ; l'ancien terrain va dans l'historique."""
    def dsrc(i):
        return j['sources'][i].get('date') or '0000-00-00'

    def bat(i):
        """Cette carte du jeu (données exactes) l'emporte sur une capture d'écran, même plus récente ; contre une autre carte du jeu, le plus récent gagne."""
        return (not j['sources'][i].get('svg')) or date >= dsrc(i)
    st = dict(nouvelles=0, confirmees=0, modifiees=0, ignorees_plus_anciennes=0, inconnues=0)
    cells = {(c[0], c[1]): c for c in j['cells']}
    brou = svg['brouillard']
    vus = set()
    tunnels_ent = set(svg['couleurs'].get('#5D4037', [[], []])[1]) if len(svg['couleurs'].get('#5D4037', [])) > 1 else set()
    for col, groupes in svg['couleurs'].items():
        for gi, g in enumerate(groupes):
            if col == '#5D4037' and gi == 1:
                t = 8
            elif col in COUL_TERRAIN:
                t = COUL_TERRAIN[col]
            elif col in ICONE_COUL or col == '#795548':
                t = 8
            else:
                st['inconnues'] += len(g); continue
            for p in g:
                vus.add(p)
                if p in prot_terrain:
                    continue            # terrain imposé à la main : l'import n'y touche pas
                fog = 1 if p in brou else 0
                rec = cells.get(p)
                if rec is None:
                    cells[p] = [p[0], p[1], t, src_idx, fog]; st['nouvelles'] += 1; continue
                newer = bat(rec[3])
                if rec[2] == t:
                    st['confirmees'] += 1
                    if newer:
                        rec[3], rec[4] = src_idx, fog
                elif newer:
                    hist = (rec[5] if len(rec) > 5 else []) + [[rec[2], rec[3]]]
                    cells[p] = [p[0], p[1], t, src_idx, fog, hist]; st['modifiees'] += 1
                else:
                    st['ignorees_plus_anciennes'] += 1
    j['cells'] = sorted(cells.values())
    # --- icônes
    ic = {(e[0], e[1]): e for e in j.get('icones', [])}
    nouv = {}
    for col, typ in ICONE_COUL.items():
        for g in svg['couleurs'].get(col, []):
            for p in g:
                nouv[p] = typ
    groupes = svg['couleurs'].get('#5D4037', [])
    if len(groupes) > 1:
        for p in groupes[1]:
            nouv[p] = 'tunnel'
    for p in (svg['couleurs'].get('#795548') or [[]])[0]:
        ex = ic.get(p)
        nouv[p] = ex[2] if ex and ex[2] in ICONES_SALLES_CAMPS else 'camp_entrainement'
    ouverts = {_centre_proche(*q) for g in svg['coffres'].get('_ouverts', []) for q in g}
    for g in svg['coffres'].get('_violets', []):
        for q in g:
            c = _centre_proche(*q)
            nouv[c] = 'coffre_ouvert' if c in ouverts else 'coffre_scelle'
    for p, typ in svg['coffres'].items():
        if isinstance(p, tuple):
            nouv[p] = typ
    for p in ouverts:
        nouv[p] = 'coffre_ouvert'
    for p, typ in nouv.items():
        ex = ic.get(p)
        if typ == 'coffre' and ex is not None and ex[2] in COFFRES_NIVEAU:
            continue                    # le niveau du coffre, donné à la main, est conservé
        if p in prot_icone:
            continue
        if ex is None or len(ex) < 4 or bat(ex[3]):
            ic[p] = [p[0], p[1], typ, src_idx]
    # une icône disparue de la case (visible, non brouillard) est retirée seulement si la case est vue dans cette carte et plus récente
    for p in list(ic):
        if p in vus and p not in nouv and p not in prot_icone:
            e = ic[p]
            if bat(e[3] if len(e) > 3 else 0) and e[2] in ('bivouac', 'caverne', 'tunnel', 'portail_bronze', 'coffre', 'coffre_scelle', 'coffre_ouvert') + COFFRES_NIVEAU:
                del ic[p]
    j['icones'] = sorted(ic.values())
    # --- liens
    liens = j.get('liens', [])
    def cle(l):
        return tuple(sorted((tuple(l['a']), tuple(l['b']))))
    def vers_case(pt):
        return list(_centre_proche(pt[0], pt[1]))
    nv = []
    for seg in svg['liens_tunnel']:
        nv.append(('tunnel', vers_case(seg[0]), vers_case(seg[-1])))
    tyro = [('tirets', vers_case(s[0]), vers_case(s[-1])) for s in svg['liens_tyro']]
    if svg['liens_tyro']:
        liens = [l for l in liens if l['type'] != 'tirets']      # les tyroliennes du jeu remplacent les détections
    nv += tyro
    exist = {cle(l): l for l in liens}
    for typ, a, b in nv:
        k = tuple(sorted((tuple(a), tuple(b))))
        if k in exist:
            l = exist[k]; l.pop('approx', None)
            if src_idx not in l['sources']:
                l['sources'] = sorted(set(l['sources']) | {src_idx})
        else:
            liens.append({'type': typ, 'a': a, 'b': b, 'sources': [src_idx]})
    j['liens'] = liens
    # --- personnages : positions des cases visibles remplacées par celles de cette carte
    pers = []
    for p in j.get('personnages', []):
        c = (p[0], p[1])
        garde = (c not in vus) or (c in brou) or date < dsrc(p[3])
        if garde:
            pers.append(p)
    noms = {}
    for d in svg.get('noms', []):
        try:
            noms[(int(d['x']), int(d['y']))] = {k: str(d[k])[:60] for k in ('nom', 'joueur', 'rang', 'xp') if d.get(k) not in (None, '')}
        except (ValueError, TypeError):
            pass
    for x, y, typ in svg['personnages']:
        if (x, y) in brou:
            continue
        e = [x, y, typ, src_idx]
        if typ != 'marqueur' and (x, y) in noms:
            e.append(noms[(x, y)])
        pers.append(e)
    uniq = {}
    for e in pers:
        uniq[(e[0], e[1], e[2], e[3])] = e
    j['personnages'] = sorted(uniq.values(), key=lambda e: (e[0], e[1], e[2], e[3]))
    st['personnages'] = len([p for p in j['personnages'] if p[3] == src_idx])
    return st


def territoires_txt(svg, chemin):
    """Réécrit les listes de cases de territoires.txt (une ligne par couleur) à partir des contours du jeu."""
    import os
    noms = {'#1E88E5': ('bleu', 'Campement des Golems'), '#E53935': ('rouge', 'Campement des Trolls')}
    lignes = open(chemin, encoding='utf-8').read().splitlines() if os.path.exists(chemin) else [
        '# Territoires (zones entourées sur la carte du jeu). Une ligne par territoire :',
        '#   Nom | couleur (bleu, rouge, vert, orange, violet) | liste des cases séparées par des espaces (x;y x;y ...)',
        '# Le contour est tracé automatiquement autour de ces cases. Les lignes qui commencent par # sont ignorées.', '']
    change = False
    for s, (coul, nom_def) in noms.items():
        gros = [pts for pts in svg['contours'].get(s, []) if len(pts) > 6]
        if not gros:
            continue
        cases = sorted(_cases_du_territoire(gros))
        if not cases:
            continue
        cs = set(cases)
        per = {_k(x * HX + ex * HX / 2, y * HY + ey * HY / 2) for (x, y) in cs for ex, ey in VOIS if (x + ex, y + ey) not in cs}
        bl = {_cle_arete(p, q) for g in gros for pts in g for p, q in zip(pts, pts[1:])}
        if bl - per:
            continue                      # contour non fermé (zone partiellement connue) : on ne l'importe pas
        txt = ' '.join('%d;%d' % c for c in cases)
        for i, l in enumerate(lignes):
            ch = [c.strip() for c in l.split('|')]
            if not l.startswith('#') and len(ch) >= 3 and ch[1].lower() == coul:
                nouvelle = '%s | %s | %s' % (ch[0], coul, txt)
                if nouvelle != l:
                    lignes[i] = nouvelle; change = True
                break
        else:
            lignes.append('%s | %s | %s' % (nom_def, coul, txt)); change = True
    if change:
        open(chemin, 'w', encoding='utf-8').write('\n'.join(lignes) + '\n')
    return change
