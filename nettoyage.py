"""Retire des captures d'écran les pastilles des personnages (points bleus/rouges, contours jaunes) : ils bougent tous les jours."""
import cv2
import numpy as np

BLEU = np.array([229, 136, 30], np.float32)    # BGR de #1E88E5
ROUGE = np.array([53, 57, 229], np.float32)    # BGR de #E53935
JAUNE = np.array([7, 193, 255], np.float32)    # BGR de #FFC107


def _proche(img, c, seuil):
    return np.sqrt(((img.astype(np.float32) - c) ** 2).sum(axis=2)) < seuil


def retirer_personnages(img, hexh):
    """img : image BGR (ou BGRA) ; hexh : hauteur d'un hexagone en pixels dans cette image. Renvoie une copie nettoyée."""
    bgr = img[:, :, :3]
    r = max(2, int(round(0.10 * hexh)))                      # rayon approximatif d'une pastille
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r - 1 if r > 2 else 3,) * 2)
    masque = np.zeros(bgr.shape[:2], np.uint8)
    for c, seuil in ((BLEU, 22), (ROUGE, 28)):
        m = _proche(bgr, c, seuil).astype(np.uint8)
        if r >= 4:
            m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k)          # supprime les contours fins (territoires) : il ne reste que les disques
        n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
        amin, amax = max(4, 0.5 * np.pi * r * r), 6.0 * np.pi * r * r
        for i in range(1, n):
            x, y, w, h, a = st[i]
            if amin <= a <= amax and 0.6 < w / max(h, 1) < 1.7 and a > 0.55 * w * h:
                masque[lab == i] = 255
    pastilles = masque.copy()
    masque = cv2.dilate(masque, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 3,) * 2))   # + l'anneau blanc ou sombre
    # contours jaunes (personnages du joueur) : fins, hexagonaux, sans noir à côté (sinon c'est une icône du jeu)
    j = _proche(bgr, JAUNE, 35).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(j, connectivity=8)
    sombre = (bgr.max(axis=2) < 70)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a >= 2 and max(w, h) <= 1.3 * hexh and (a < 0.45 * w * h or max(w, h) <= 3):
            x0, y0, x1, y1 = max(x - 3, 0), max(y - 3, 0), x + w + 3, y + h + 3
            if sombre[y0:y1, x0:x1].sum() < 3:
                masque[lab == i] = 255
    masque = cv2.dilate(masque, np.ones((3, 3), np.uint8))
    if not masque.any():
        return img.copy()
    out = img.copy()
    out[:, :, :3] = cv2.inpaint(np.ascontiguousarray(bgr), masque, 3, cv2.INPAINT_TELEA)
    return out
