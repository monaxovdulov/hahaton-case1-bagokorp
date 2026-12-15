"""
READ-ONLY детерминированный CLI-инструментарий для Auto-Detective (omp + DeepSeek).

Агенту ЗАПРЕЩЕНО редактировать этот файл.
Все сетевые команды защищены жёстким лимитом --budget (по умолчанию 15 запросов),
кэшированием на диск и rate-limit >= 1.1s. Вывод строго в компактном JSON.

Подкоманды:
  search          Поиск по hahaton.cloudpark.site с пометкой exact/fuzzy
  diff            Дифференциальный аудит целевого хоста против 2-3 аналогов
  slice-day       Временной срез (/den/, /day/, /tablo/) на конкретную дату
  inspect-profile Разбор профиля, постов и автоматическая расшифровка картинок
  inspect-image   Классификация картинки + OCR / геометрический декодер дампа
  face-match      Мультимасштабный поиск лица/персонажа по папке картинок постов
  find-dump       Поиск слива на podval/chernyi-khod по system_id и месяцу
  match-mask      Подбор кандидатов-тёзок под маску X**** Y****** (RU <-> LAT)
"""

import argparse
import glob
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import cv2
import numpy as np

# Подключаем геометрический декодер из scripts/
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT_DIR, "scripts"))
import decode_dump as dd  # noqa: E402

CACHE_DIR = os.path.join(ROOT_DIR, "cache")
IMG_OUT_DIR = os.path.join(ROOT_DIR, "pipeline", "downloaded")
_LAST_REQ = [0.0]


class BudgetExceeded(RuntimeError):
    pass


class BudgetClient:
    """HTTP-клиент с жёстким счётчиком реальных сетевых запросов и дисковым кэшем."""

    def __init__(self, max_net_requests: int = 15, min_delay: float = 1.1):
        self.max_net_requests = max_net_requests
        self.min_delay = min_delay
        self.net_requests = 0
        self.cache_hits = 0
        os.makedirs(CACHE_DIR, exist_ok=True)

    def _headers(self, with_key: bool = True) -> dict:
        hdrs = {"User-Agent": "Mozilla/5.0"}
        if with_key:
            key = os.environ.get("HAHATON_API_KEY", "").strip()
            if not key:
                raise RuntimeError("HAHATON_API_KEY is not set.")
            hdrs["Authorization"] = f"Bearer {key}"
        return hdrs

    def fetch(self, url: str, with_key: bool = True, use_cache: bool = True):
        digest = hashlib.sha1(f"{url}|key={with_key}".encode()).hexdigest()
        bin_path = os.path.join(CACHE_DIR, digest + ".bin")
        meta_path = os.path.join(CACHE_DIR, digest + ".meta.json")
        if use_cache and os.path.exists(bin_path) and os.path.exists(meta_path):
            self.cache_hits += 1
            meta = json.load(open(meta_path, encoding="utf-8"))
            return meta["status"], meta["headers"], open(bin_path, "rb").read()

        if self.net_requests >= self.max_net_requests:
            raise BudgetExceeded(
                f"Hard budget cap reached ({self.max_net_requests} network requests). "
                "Stop crawling, evaluate current hypothesis, or narrow by date/ID."
            )

        headers = self._headers(with_key=with_key)
        status, resp_headers, raw = -1, {}, b""
        for attempt in range(2):
            wait = self.min_delay - (time.time() - _LAST_REQ[0])
            if wait > 0:
                time.sleep(wait)
            _LAST_REQ[0] = time.time()
            self.net_requests += 1
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=25) as resp:
                    status, resp_headers, raw = resp.status, dict(resp.headers), resp.read()
                break
            except urllib.error.HTTPError as exc:
                status, resp_headers, raw = exc.code, dict(exc.headers), exc.read()
                if status in (429, 502, 503) and attempt == 0 and self.net_requests < self.max_net_requests:
                    time.sleep(3.0)
                    continue
                break
            except Exception as exc:
                status, resp_headers, raw = -1, {}, str(exc).encode()
                if attempt == 0 and self.net_requests < self.max_net_requests:
                    time.sleep(3.0)
                    continue
                break

        json.dump({"status": status, "headers": resp_headers, "url": url}, open(meta_path, "w", encoding="utf-8"))
        open(bin_path, "wb").write(raw)
        return status, resp_headers, raw

    def fetch_text(self, url: str, **kw):
        st, _, raw = self.fetch(url, **kw)
        return st, raw.decode("utf-8", "replace")


def strip_html(html: str) -> str:
    body = re.sub(r"<style.*?</style>|<script.*?</script>", " ", html, flags=re.S)
    plain = re.sub(r"<[^>]+>", " ", body)
    return re.sub(r"\s+", " ", plain).strip()


# --- Vision / Deterministic Eyes for text-only LLMs ---
_OCR_ENGINE = [None]


def _get_ocr():
    if _OCR_ENGINE[0] is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _OCR_ENGINE[0] = RapidOCR()
        except Exception:
            _OCR_ENGINE[0] = False
    return _OCR_ENGINE[0] or None


def classify_image(im: np.ndarray) -> str:
    h, w = im.shape[:2]
    if w / max(1, h) > 1.8:
        return "boarding_pass"
    # Tracker map: 640x480 with solid orange/blue top banner (y=0..40) and light gray street grid
    if 580 <= w <= 700 and 420 <= h <= 540:
        top_bar = im[:35, :, :]
        top_std = float(top_bar.std())
        body_med = float(np.median(cv2.cvtColor(im[60:, :, :], cv2.COLOR_BGR2GRAY)))
        if top_std < 65 and body_med > 175:
            return "tracker_map"
    # Leak dump: tall monospace table (often height > width or very uniform dark/light bg)
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    med = float(np.median(gray))
    bg_ratio = float(np.mean(np.abs(gray.astype(np.float32) - med) < 18))
    if h >= 600 and bg_ratio > 0.72:
        return "leak_dump"
    return "photo_scene"


def inspect_image_file(path: str) -> dict:
    im = cv2.imread(path)
    if im is None:
        return {"path": path, "error": "unreadable_image"}
    h, w = im.shape[:2]
    kind = classify_image(im)
    res = {"path": path, "width": w, "height": h, "kind": kind}

    if kind == "leak_dump":
        _, dm, rows, angle, is_light = dd.deskew_and_segment(path)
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
            gt = [t for t in toks if t[0] < 310 and (t[1] - t[0]) < 270]
            rt = [t for t in toks if 270 <= t[0] <= 450 and 12 <= (t[1] - t[0]) <= 60]
            dt = [t for t in toks if t[0] > 400 and 55 <= (t[1] - t[0]) <= 135]
            if len(gt) >= 2 and rt:
                l1 = round((gt[0][1] - gt[0][0] + 1) / cw)
                l2 = round((gt[1][1] - gt[1][0] + 1) / cw)
                rp = dd.patch(dm, y0, y1, rt[0][0], rt[0][1])
                dp = dd.patch(dm, y0, y1, dt[0][0], dt[0][1]) if dt else None
                parsed.append((idx, y0, y1, [l1, l2], rp, dp))
        pairs = []
        for i in range(len(parsed)):
            for j in range(i + 1, min(i + 3, len(parsed))):
                rsim = dd.shifted_cosine(parsed[i][4], parsed[j][4])
                if rsim >= 0.94:
                    dsim = (
                        dd.shifted_cosine(parsed[i][5], parsed[j][5])
                        if parsed[i][5] is not None and parsed[j][5] is not None
                        else 1.0
                    )
                    if dsim >= 0.90:
                        pairs.append({
                            "rows": [parsed[i][0], parsed[j][0]],
                            "y": [parsed[i][1], parsed[j][1]],
                            "lens": [parsed[i][3], parsed[j][3]],
                            "room_sim": round(rsim, 3),
                            "date_sim": round(dsim, 3),
                        })
        res.update({
            "theme": "light" if is_light else "dark",
            "deskew_angle": round(angle, 2),
            "char_width": round(cw, 2),
            "guest_rows": len(parsed),
            "shared_pairs": pairs,
        })
        return res

    # For boarding_pass, tracker_map, contacts_card, photo_scene: run OCR for clean printed text
    ocr = _get_ocr()
    if ocr is not None:
        raw_ocr, _ = ocr(im)
        texts = [item[1] for item in (raw_ocr or []) if item[2] >= 0.45]
        res["ocr_text"] = texts
        joined = " ".join(texts)
        res["extracted"] = {
            "system_ids": sorted(set(re.findall(r"\b[A-Z]{2}\d{4}\b", joined))),
            "flights": sorted(set(re.findall(r"\b[A-Z]{2}\s*\d{3,4}\b", joined))),
            "dropbin_links": sorted(set(re.findall(r"dropbin[^\s/]+/f/[a-z0-9]{5,10}", joined, re.I))),
        }
    else:
        res["ocr_text"] = []
        res["note"] = "rapidocr_onnxruntime not installed; install for OCR text extraction"
    return res


def face_match_dir(ref_path: str, target_dir: str, ref_box: str = "", top_k: int = 10) -> dict:
    ref = cv2.imread(ref_path)
    if ref is None:
        return {"error": f"Cannot read ref image: {ref_path}"}
    rh, rw = ref.shape[:2]
    if ref_box:
        y0, y1, x0, x1 = [int(v) for v in ref_box.split(",")]
        tmpl = ref[y0:y1, x0:x1]
    elif rw == 320 and rh == 320:
        # Standard synthetic avatar face center crop (excludes background margins & shirt)
        tmpl = ref[38:215, 78:242]
    else:
        # Center-upper face region fallback
        tmpl = ref[int(rh * 0.22):int(rh * 0.65), int(rw * 0.30):int(rw * 0.70)]

    th, tw = tmpl.shape[:2]
    # Normalize template on grayscale + color to resist slight lighting/tint shifts
    tmpl_lab = cv2.cvtColor(tmpl, cv2.COLOR_BGR2LAB).astype(np.float32)

    if os.path.isfile(target_dir):
        targets = [target_dir]
    else:
        targets = sorted(
            glob.glob(os.path.join(target_dir, "*.jpg"))
            + glob.glob(os.path.join(target_dir, "*.png"))
            + glob.glob(os.path.join(target_dir, "*.jpeg"))
        )

    scored = []
    scales = [0.65, 0.78, 0.90, 1.0, 1.12, 1.25]
    for tp in targets:
        im = cv2.imread(tp)
        if im is None:
            continue
        ih, iw = im.shape[:2]
        im_lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32)
        best_s = -1.0
        best_meta = None
        for sc in scales:
            nw, nh = int(tw * sc), int(th * sc)
            if nw < 24 or nh < 24 or nw >= iw or nh >= ih:
                continue
            t_rs = cv2.resize(tmpl_lab, (nw, nh), interpolation=cv2.INTER_AREA)
            # Channel-weighted correlation (L for structure/glasses/hair, A+B for skin/hair color)
            rL = cv2.matchTemplate(im_lab[:, :, 0], t_rs[:, :, 0], cv2.TM_CCOEFF_NORMED)
            rA = cv2.matchTemplate(im_lab[:, :, 1], t_rs[:, :, 1], cv2.TM_CCOEFF_NORMED)
            rB = cv2.matchTemplate(im_lab[:, :, 2], t_rs[:, :, 2], cv2.TM_CCOEFF_NORMED)
            comb = 0.55 * rL + 0.225 * rA + 0.225 * rB
            _, max_v, _, max_loc = cv2.minMaxLoc(comb)
            if max_v > best_s:
                best_s = float(max_v)
                best_meta = {"scale": sc, "x": int(max_loc[0]), "y": int(max_loc[1]), "w": nw, "h": nh}
        scored.append({"file": tp, "score": round(best_s, 4), "box": best_meta})

    scored.sort(key=lambda x: -x["score"])
    return {"ref": ref_path, "checked": len(scored), "top_matches": scored[:top_k]}


# --- Russian <-> Latin transliteration mask matcher ---
TR = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh", "з": "z",
    "и": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r",
    "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh",
    "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "iu", "я": "ia",
}


def translit_variants(word: str) -> set:
    w = word.strip().lower()
    t = "".join(TR.get(ch, ch) for ch in w)
    out = {w, t}
    for old, new in [("iu", "yu"), ("ia", "ya"), ("ii", "iy"), ("kh", "h"), ("i", "y")]:
        for cur in list(out):
            if old in cur:
                out.add(cur.replace(old, new))
    return out


def match_mask_list(mask_str: str, names_json: str, tol: int = 0) -> dict:
    parts = mask_str.strip().split()
    if len(parts) != 2:
        return {"error": "Mask must have 2 tokens, e.g. 'R***** C*******'"}
    f0, l1 = parts[0][0].lower(), len(parts[0])
    s0, l2 = parts[1][0].lower(), len(parts[1])

    data = json.load(open(names_json, encoding="utf-8"))
    matches = []
    for item in data:
        name = item.get("name", "") if isinstance(item, dict) else str(item)
        np_ = name.strip().split()
        if len(np_) != 2:
            continue
        v1 = translit_variants(np_[0])
        v2 = translit_variants(np_[1])
        hit = None
        for a in v1:
            if a.startswith(f0) and abs(len(a) - l1) <= tol:
                for b in v2:
                    if b.startswith(s0) and abs(len(b) - l2) <= tol:
                        hit = [a, b]
                        break
            if hit:
                break
        if hit:
            matches.append({
                "name": name,
                "translit": hit,
                "url": item.get("url", "") if isinstance(item, dict) else "",
                "plat": item.get("plat", "") if isinstance(item, dict) else "",
                "id": item.get("id", "") if isinstance(item, dict) else "",
            })
    return {"mask": mask_str, "expected_lens": [l1, l2], "tol": tol, "count": len(matches), "matches": matches}


# --- Network Subcommands ---
def cmd_search(args):
    client = BudgetClient(max_net_requests=args.budget)
    q_enc = urllib.parse.quote_plus(args.query)
    items = []
    total = None
    for page in range(1, args.pages + 1):
        url = f"http://hahaton.cloudpark.site/?q={q_enc}" + (f"&p={page}" if page > 1 else "")
        st, html = client.fetch_text(url)
        if st != 200:
            break
        m = re.search(r"Найдено:\s*(\d+)", html)
        if m and total is None:
            total = int(m.group(1))
        ol = re.search(r"<ol[^>]*>(.*?)</ol>", html, re.S)
        if not ol:
            break
        for li in re.findall(r"<li>(.*?)</li>", ol.group(1), re.S):
            a = re.search(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', li, re.S)
            if not a:
                continue
            u = a.group(1)
            title = strip_html(a.group(2))
            snip = strip_html(li.replace(a.group(0), " "))
            exact = args.query.lower() in (title + " " + snip).lower()
            items.append({"url": u, "title": title, "exact": exact, "snippet": snip[:220]})
    return {
        "query": args.query,
        "total_reported": total,
        "returned": len(items),
        "exact_count": sum(1 for x in items if x["exact"]),
        "net_requests": client.net_requests,
        "cache_hits": client.cache_hits,
        "items": items,
    }


def cmd_diff(args):
    client = BudgetClient(max_net_requests=args.budget)
    paths = [p.strip() for p in args.paths.split(",") if p.strip()]
    hosts = [args.target] + args.peers
    matrix = {}
    for host in hosts:
        base = host if host.startswith("http") else f"http://{host}.hahaton.cloudpark.site"
        base = base.rstrip("/")
        matrix[host] = {}
        for p in paths:
            st, html = client.fetch_text(base + p)
            matrix[host][p] = {
                "status": st,
                "bytes": len(html),
                "imgs": re.findall(r'src="([^"]+)"', html) if st == 200 else [],
                "preview": strip_html(html)[:160] if st == 200 else "",
            }
    unique_to_target = []
    for p in paths:
        if matrix[args.target][p]["status"] == 200 and all(matrix[h][p]["status"] != 200 for h in args.peers):
            unique_to_target.append(p)
    return {
        "target": args.target,
        "peers": args.peers,
        "unique_200_routes_on_target": unique_to_target,
        "net_requests": client.net_requests,
        "matrix": matrix,
    }


def cmd_slice_day(args):
    client = BudgetClient(max_net_requests=args.budget)
    plat = args.platform
    base = plat if plat.startswith("http") else f"http://{plat}.hahaton.cloudpark.site"
    base = base.rstrip("/")
    if "stridelog" in base or "pacenotes" in base:
        url = f"{base}/day/{args.date}/"
    elif "aeroport" in base:
        url = f"{base}/tablo/{args.date}/"
    else:
        url = f"{base}/den/{args.date}/"

    st, html = client.fetch_text(url)
    links = re.findall(r'href="(/(?:id\d+/\d+|activity/\d+)/)"', html)
    imgs = re.findall(r'src="([^"]+)"', html)
    return {
        "url": url,
        "status": st,
        "links_count": len(links),
        "links": links[:args.limit],
        "imgs": imgs,
        "preview": strip_html(html)[:400],
        "net_requests": client.net_requests,
    }


def cmd_inspect_profile(args):
    client = BudgetClient(max_net_requests=args.budget)
    os.makedirs(IMG_OUT_DIR, exist_ok=True)
    url = args.url.rstrip("/") + "/"
    st, html = client.fetch_text(url)
    if st != 200:
        return {"url": url, "status": st}

    plain = strip_html(html)
    post_links = []
    for m in re.findall(r'href="(/(?:id\d+/\d+|activity/\d+)/)"', html):
        if m not in post_links:
            post_links.append(m)
    # Check page/2 if present and budget permits
    if "/page/2/" in html and client.net_requests < args.budget - 2:
        st2, h2 = client.fetch_text(url + "page/2/")
        if st2 == 200:
            for m in re.findall(r'href="(/(?:id\d+/\d+|activity/\d+)/)"', h2):
                if m not in post_links:
                    post_links.append(m)

    base_origin = re.match(r"(https?://[^/]+)", url).group(1)
    posts_out = []
    for pl in post_links[:args.max_posts]:
        if client.net_requests >= args.budget:
            break
        pu = base_origin + pl
        pst, phtml = client.fetch_text(pu)
        pimgs = []
        for src in re.findall(r'src="([^"]+)"', phtml):
            if client.net_requests >= args.budget:
                break
            iu = urllib.parse.urljoin(pu, src)
            _, _, ib = client.fetch(iu)
            slug = re.sub(r"[^a-zA-Z0-9_.-]+", "_", pl.strip("/"))
            fn = os.path.join(IMG_OUT_DIR, f"{slug}_{os.path.basename(src)}")
            open(fn, "wb").write(ib)
            pimgs.append(inspect_image_file(fn))
        posts_out.append({"url": pu, "status": pst, "text": strip_html(phtml)[:260], "images": pimgs})

    return {
        "url": url,
        "profile_text": plain[:400],
        "total_links_found": len(post_links),
        "inspected_posts": len(posts_out),
        "net_requests": client.net_requests,
        "posts": posts_out,
    }


def cmd_find_dump(args):
    client = BudgetClient(max_net_requests=args.budget)
    os.makedirs(IMG_OUT_DIR, exist_ok=True)
    forums = ["http://podval.hahaton.cloudpark.site", "http://chernyi-khod.hahaton.cloudpark.site"]
    hits = []
    for fbase in forums:
        for page in range(1, args.max_pages + 1):
            if client.net_requests >= args.budget:
                break
            u = f"{fbase}/razdel/{args.category}/" + (f"page/{page}/" if page > 1 else "")
            st, html = client.fetch_text(u)
            if st != 200:
                break
            for m in re.finditer(r'<a[^>]+href="(/tema/\d+/)"[^>]*>(.*?)</a>', html, re.S):
                title = strip_html(m.group(2))
                if args.system_id.upper() in title.upper():
                    if not args.month or args.month in title:
                        hits.append({"forum": fbase, "url": fbase + m.group(1), "title": title})
    # Inspect matched topic pages to grab preview image / dropbin link
    for h in hits[:3]:
        if client.net_requests >= args.budget:
            break
        st, thtml = client.fetch_text(h["url"])
        h["topic_text"] = strip_html(thtml)[:240]
        imgs = re.findall(r'src="([^"]+)"', thtml)
        h["preview_images"] = []
        for src in imgs:
            if client.net_requests >= args.budget:
                break
            iu = urllib.parse.urljoin(h["url"], src)
            _, _, ib = client.fetch(iu)
            fn = os.path.join(IMG_OUT_DIR, f"preview_{args.system_id}_{os.path.basename(src)}")
            open(fn, "wb").write(ib)
            h["preview_images"].append(inspect_image_file(fn))
    return {"system_id": args.system_id, "category": args.category, "net_requests": client.net_requests, "hits": hits}


def main():
    ap = argparse.ArgumentParser(description="Auto-Detective deterministic tools CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_s = sub.add_parser("search")
    p_s.add_argument("query")
    p_s.add_argument("--pages", type=int, default=2)
    p_s.add_argument("--budget", type=int, default=10)

    p_d = sub.add_parser("diff")
    p_d.add_argument("target")
    p_d.add_argument("peers", nargs="+")
    p_d.add_argument("--paths", default="/,/sotrudniki/,/rukovodstvo/,/novosti/1/,/contacts/,/squad/")
    p_d.add_argument("--budget", type=int, default=15)

    p_day = sub.add_parser("slice-day")
    p_day.add_argument("platform")
    p_day.add_argument("date")
    p_day.add_argument("--limit", type=int, default=40)
    p_day.add_argument("--budget", type=int, default=5)

    p_pr = sub.add_parser("inspect-profile")
    p_pr.add_argument("url")
    p_pr.add_argument("--max-posts", type=int, default=12)
    p_pr.add_argument("--budget", type=int, default=15)

    p_im = sub.add_parser("inspect-image")
    p_im.add_argument("path")

    p_fm = sub.add_parser("face-match")
    p_fm.add_argument("ref_image")
    p_fm.add_argument("target_dir")
    p_fm.add_argument("--ref-box", default="")
    p_fm.add_argument("--top", type=int, default=10)

    p_fd = sub.add_parser("find-dump")
    p_fd.add_argument("system_id")
    p_fd.add_argument("--month", default="")
    p_fd.add_argument("--category", default="oteli")
    p_fd.add_argument("--max-pages", type=int, default=5)
    p_fd.add_argument("--budget", type=int, default=15)

    p_mm = sub.add_parser("match-mask")
    p_mm.add_argument("mask")
    p_mm.add_argument("--names-json", required=True)
    p_mm.add_argument("--tol", type=int, default=0)

    args = ap.parse_args()
    try:
        if args.cmd == "search":
            out = cmd_search(args)
        elif args.cmd == "diff":
            out = cmd_diff(args)
        elif args.cmd == "slice-day":
            out = cmd_slice_day(args)
        elif args.cmd == "inspect-profile":
            out = cmd_inspect_profile(args)
        elif args.cmd == "inspect-image":
            out = inspect_image_file(args.path)
        elif args.cmd == "face-match":
            out = face_match_dir(args.ref_image, args.target_dir, args.ref_box, args.top)
        elif args.cmd == "find-dump":
            out = cmd_find_dump(args)
        elif args.cmd == "match-mask":
            out = match_mask_list(args.mask, args.names_json, args.tol)
        else:
            out = {"error": f"Unknown command {args.cmd}"}
    except BudgetExceeded as exc:
        out = {"error": "BUDGET_EXCEEDED", "message": str(exc)}
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
