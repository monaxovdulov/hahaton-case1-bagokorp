"""
Геометрический deskew и декодер отельных дампов (без зависимости от OCR).

Решает главные проблемы стандартного OCR на изображениях утечек:
- выравнивает наклон таблицы по максимуму дисперсии горизонтальных проекций;
- оценивает шаг моноширинного шрифта `cw` по колонкам дат `YYYY-MM-DD`;
- точно определяет длины масок (не теряет звёздочки `*`);
- находит пары гостей, проживающих в одном номере в одинаковые даты.

Использование:
    python scripts/decode_dump.py path/to/dump.jpg
"""

import sys
import cv2
import numpy as np


def deskew_and_segment(image_path: str):
    im = cv2.imread(image_path)
    if im is None:
        raise FileNotFoundError(f"Cannot read image: {image_path}")

    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    med = float(np.median(gray))
    is_light = med > 128.0
    mask = (gray < med - 40).astype(np.uint8) if is_light else (gray > med + 30).astype(np.uint8)

    h, w = mask.shape
    m8 = (mask * 255).astype(np.uint8)

    # 1. Грубый и точный поиск угла наклона по максимуму дисперсии проекции на ось Y
    best_angle, best_score = 0.0, -1.0
    for angle in np.linspace(-5.0, 5.0, 41):
        M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
        rot = cv2.warpAffine(m8, M, (w, h), flags=cv2.INTER_NEAREST)
        score = float((rot > 0).sum(axis=1).astype(np.float64).var())
        if score > best_score:
            best_angle, best_score = float(angle), score

    for angle in np.linspace(best_angle - 0.25, best_angle + 0.25, 11):
        M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
        rot = cv2.warpAffine(m8, M, (w, h), flags=cv2.INTER_NEAREST)
        score = float((rot > 0).sum(axis=1).astype(np.float64).var())
        if score > best_score:
            best_angle, best_score = float(angle), score

    M = cv2.getRotationMatrix2D((w / 2, h / 2), best_angle, 1.0)
    dm = (cv2.warpAffine(m8, M, (w, h), flags=cv2.INTER_NEAREST) > 0).astype(np.uint8)
    border = (255, 255, 255) if is_light else (0, 0, 0)
    im_warp = cv2.warpAffine(im, M, (w, h), flags=cv2.INTER_LINEAR, borderValue=border)

    # 2. Сегментация строк и токенов
    row_sums = dm.sum(axis=1)
    segs, in_row, start = [], False, 0
    for i, v in enumerate(row_sums):
        if v >= 3 and not in_row:
            start, in_row = i, True
        elif v < 3 and in_row:
            if i - start >= 5:
                segs.append((start, i))
            in_row = False
    if in_row and len(row_sums) - start >= 5:
        segs.append((start, len(row_sums)))

    rows = []
    for y0, y1 in segs:
        cs = dm[y0:y1].sum(axis=0)
        xs = np.where(cs > 0)[0]
        toks = []
        if len(xs):
            st, prev = int(xs[0]), int(xs[0])
            for x in xs[1:]:
                xi = int(x)
                if xi - prev > 4:
                    toks.append((st, prev))
                    st = xi
                prev = xi
            toks.append((st, prev))
        rows.append((y0, y1, toks))

    return im_warp, dm, rows, best_angle, is_light


def patch(dm, y0, y1, x0, x1):
    sub = dm[y0:y1, x0 : x1 + 1].astype(np.float32)
    if sub.size == 0:
        return None
    return cv2.resize(sub, (40, 20), interpolation=cv2.INTER_AREA)


def shifted_cosine(a, b) -> float:
    if a is None or b is None:
        return -1.0
    best = -1.0
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            bb = np.roll(np.roll(b, dy, axis=0), dx, axis=1)
            denom = float(np.sqrt(np.sum(a * a) * np.sum(bb * bb))) + 1e-9
            c = float(np.sum(a * bb)) / denom
            if c > best:
                best = c
    return best


def analyze_dump(image_path: str):
    _, dm, rows, angle, is_light = deskew_and_segment(image_path)

    # Калибровка ширины символа cw по токенам дат YYYY-MM-DD (10 символов)
    cws = [
        (x1 - x0 + 1) / 10.0
        for y0, y1, toks in rows
        if 8 <= y1 - y0 <= 28
        for x0, x1 in toks
        if 55 <= (x1 - x0 + 1) <= 130
    ]
    cw = float(np.median(cws)) if cws else 8.6

    parsed = []
    for idx, (y0, y1, toks) in enumerate(rows):
        if not (8 <= y1 - y0 <= 30):
            continue
        guest_toks = [t for t in toks if t[0] < 310 and (t[1] - t[0]) < 270]
        room_toks = [t for t in toks if 270 <= t[0] <= 450 and 12 <= (t[1] - t[0]) <= 60]
        date_toks = [t for t in toks if t[0] > 400 and 55 <= (t[1] - t[0]) <= 135]
        if len(guest_toks) >= 2 and room_toks:
            l1 = round((guest_toks[0][1] - guest_toks[0][0] + 1) / cw)
            l2 = round((guest_toks[1][1] - guest_toks[1][0] + 1) / cw)
            rp = patch(dm, y0, y1, room_toks[0][0], room_toks[0][1])
            dp = patch(dm, y0, y1, date_toks[0][0], date_toks[0][1]) if date_toks else None
            parsed.append((idx, y0, y1, (l1, l2), rp, dp))

    print(f"File: {image_path}")
    print(f"Theme: {'light' if is_light else 'dark'} | Deskew angle: {angle:.2f} deg | Char width: {cw:.2f} px")
    print(f"Parsed guest rows: {len(parsed)}")
    print("\nShared-room pairs (adjacent rows, room_sim >= 0.94, date_sim >= 0.90):")
    for i in range(len(parsed)):
        for j in range(i + 1, min(i + 3, len(parsed))):
            rsim = shifted_cosine(parsed[i][4], parsed[j][4])
            if rsim >= 0.94:
                dsim = (
                    shifted_cosine(parsed[i][5], parsed[j][5])
                    if parsed[i][5] is not None and parsed[j][5] is not None
                    else 1.0
                )
                if dsim >= 0.90:
                    print(
                        f"  rows ({parsed[i][0]}, {parsed[j][0]}) y=({parsed[i][1]}, {parsed[j][1]}) "
                        f"lens={parsed[i][3]} + {parsed[j][3]} | room_sim={rsim:.2f} date_sim={dsim:.2f}"
                    )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/decode_dump.py <path_to_dump_image>")
        sys.exit(1)
    analyze_dump(sys.argv[1])
