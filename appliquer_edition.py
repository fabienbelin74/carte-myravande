#!/usr/bin/env python3
"""Applique une demande « [Carte] x;y » créée depuis le bouton « Modifier cette case » de la page.
Lit l'événement GitHub (variable GITHUB_EVENT_PATH), met à jour les fichiers texte de captures/nouvelles/
et écrit un compte rendu dans le fichier indiqué par la variable RESUME."""
import json, os, re, sys, datetime, unicodedata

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
