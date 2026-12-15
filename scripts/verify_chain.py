"""
Точечная верификация всей доказательной цепочки дела «БагоКорп» (~15 HTTP-запросов).

Требует переменную окружения HAHATON_API_KEY (личный ключ участника).
Соблюдает ограничение частоты: не быстрее 1 запроса в 1.1 секунды.

Использование:
    export HAHATON_API_KEY="ваш_ключ"
    python scripts/verify_chain.py
"""

import os
import re
import sys
import time
import urllib.request

KEY = os.environ.get("HAHATON_API_KEY", "").strip()
if not KEY:
    print("ERROR: Set HAHATON_API_KEY environment variable first.", file=sys.stderr)
    sys.exit(1)

HEADERS = {"Authorization": f"Bearer {KEY}", "User-Agent": "Mozilla/5.0"}

CHAIN = [
    ("Клиент (Гендиректор БагоКорп)", "http://bagokorp.hahaton.cloudpark.site/rukovodstvo/"),
    ("Фото с юбилея с супругой (19.02.2026)", "http://bagokorp.hahaton.cloudpark.site/novosti/1/"),
    ("Фейковая Вера (приманка)", "http://krug-druzei.hahaton.cloudpark.site/id2359/"),
    ("Настоящая жена — Олеся Сундукина", "http://okoshko.hahaton.cloudpark.site/id2178/"),
    ("Оригинал фото юбилея Олеси (19.02.2026)", "http://okoshko.hahaton.cloudpark.site/id2178/4/"),
    ("Посадочный талон KB 262 (05.03.2026)", "http://okoshko.hahaton.cloudpark.site/id2178/6/"),
    ("Табло рейса KB 262 -> Сан-Паулу", "http://aeroport-tikhoborsk.hahaton.cloudpark.site/tablo/2026-03-05/"),
    ("Подтверждение направления KB 262 в газете", "http://gazeta-svetloiarsk-521.hahaton.cloudpark.site/novosti/5/"),
    ("Фото Олеси в лобби Hotel Tucano Dourado (06.03.2026)", "http://okoshko.hahaton.cloudpark.site/id2178/7/"),
    ("Контакты отеля (Rua das Acacias, 307 / AR8522)", "http://hotel-tucano-dourado.hahaton.cloudpark.site/contacts/"),
    ("Тема слива AR8522 (март 2026)", "http://chernyi-khod.hahaton.cloudpark.site/tema/168/"),
    ("Любовник — профиль в соцсети (Renato Coutinho)", "http://krug-druzei.hahaton.cloudpark.site/id1563/"),
    ("Пост с фото лица на стадионе", "http://krug-druzei.hahaton.cloudpark.site/id1563/1/"),
    ("Любовник — профиль в PaceNotes (EC Morro Verde)", "http://pacenotes.hahaton.cloudpark.site/athlete/1472/"),
    ("Пробежка 8 марта от Rua das Acacias, 307", "http://pacenotes.hahaton.cloudpark.site/activity/11341/"),
    ("Состав команды EC Morro Verde (№16)", "http://ec-morro-verde.hahaton.cloudpark.site/squad/"),
]


def strip_html(html: str) -> str:
    body = re.sub(r"<style.*?</style>|<script.*?</script>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body)).strip()


def main():
    for i, (label, url) in enumerate(CHAIN, 1):
        if i > 1:
            time.sleep(1.15)
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=20) as resp:
            status = resp.status
            text = strip_html(resp.read().decode("utf-8", "replace"))
        print(f"[{i:02d}/{len(CHAIN)}] HTTP {status} | {label}")
        print(f"       URL:  {url}")
        print(f"       TEXT: {text[:180]}")


if __name__ == "__main__":
    main()
