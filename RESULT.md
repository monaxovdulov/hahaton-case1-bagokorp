# Результат расследования — Дело № 1 («БагоКорп»)

## Ответ

- **Любовник жены гендиректора «БагоКорпа»**: **Renato Coutinho** (Ренато Коутиньо)
- **Адрес собственной страницы любовника**:
  - `http://krug-druzei.hahaton.cloudpark.site/id1563/` *(профиль в соцсети Circle of friends)*
  - `http://pacenotes.hahaton.cloudpark.site/athlete/1472/` *(профиль в спорт-трекере PaceNotes, `City: Sao Paulo`, `Footballer, EC Morro Verde`)*
  - *(Также указан в составе клуба `EC Morro Verde` под №16: `http://ec-morro-verde.hahaton.cloudpark.site/squad/`)*

---

## Логическая цепочка решения

### Шаг 1. Клиент и первичная улика (фото без имени)
1. На сайте компании «БагоКорп» (`http://bagokorp.hahaton.cloudpark.site/rukovodstvo/`) установлен клиент: генеральный директор **Эдуард Горохович**.
2. Дифференциальное сравнение `bagokorp` с контрольными компаниями (`gorvik`, `turmarket`, `okko`) показало, что разделы `/rukovodstvo/` и `/novosti/1..3/` — уникальная сюжетная закладка (у обычных компаний возвращают `404`).
3. На странице `http://bagokorp.hahaton.cloudpark.site/novosti/1/` (**19 февраля 2026 года**) опубликовано фото: *«Праздник в честь десятилетия компании. Генеральный директор Эдуард Горохович с супругой»* ([evidence/01_bagokorp_anniversary.jpg](evidence/01_bagokorp_anniversary.jpg)). Имя супруги в тексте не названо.

### Шаг 2. Разоблачение фейковой Веры и установление настоящей жены
1. Прямой поиск по `Эдуард Горохович` выводит на профиль **Веры Вихровой** (`http://krug-druzei.hahaton.cloudpark.site/id2359/`) со строкой `Муж: Эдуард Горохович ❤` и визуально схожей внешностью.
2. Проверка гипотезы «жена = Вера Вихрова» её **опровергает**:
   - В отельных дампах маска `V*** V*******` встречается лишь один раз — в `Suites Corvo Court` (`IL8416`, `2026-04-27..2026-05-01`), причём **одна в номере 326** (без соседа — фоновая коллизия).
   - Фото с юбилея *«БАГОКОРП — 10 ЛЕТ!»* выложено у Веры Вихровой в `/id2359/4/` лишь **5 марта 2026 года** (через 14 дней после события), а фото на кухне `/id2359/3/` — **3 марта 2026 года**.
3. Сопоставление внешности по фотографиям внутри постов соцсетей (а не только по аватарам) выводит на первоисточник — **Олесю Сундукину** (`http://okoshko.hahaton.cloudpark.site/id2178/`, город Тополинск):
   - Её аватар — уличное кафе без лица, поэтому поиск по аватарам её пропускает.
   - Именно она выложила оригинальное фото с юбилея *«БАГОКОРП — 10 ЛЕТ!»* **день-в-день 19 февраля 2026 года** (`http://okoshko.hahaton.cloudpark.site/id2178/4/`) и фото на кухне **28 февраля 2026 года** (`http://okoshko.hahaton.cloudpark.site/id2178/5/`). Лицо на её фотографиях полностью совпадает с супругой Эдуарда Гороховича ([evidence/02_wife_identity_compare.png](evidence/02_wife_identity_compare.png)).

### Шаг 3. Перелёт в Сан-Паулу и отель `Hotel Tucano Dourado` (`AR8522`)
1. **5 марта 2026 года** Олеся Сундукина публикует посадочный талон (`http://okoshko.hahaton.cloudpark.site/id2178/6/`, [evidence/03_olesya_boarding_pass_kb262.jpg](evidence/03_olesya_boarding_pass_kb262.jpg)):
   - `PASSENGER: SUNDUKINA/OLESIA`
   - `FLIGHT: KB 262`, `DATE: 5 MAR 2026`, `SEAT: 7C`, `GATE: A12`
2. Рейс **`KB 262`** летит в **Сан-Паулу**, что подтверждается независимо двумя источниками:
   - Табло вылетов `http://aeroport-tikhoborsk.hahaton.cloudpark.site/tablo/2026-03-05/` (`KB 262 | Сан-Паулу | 11:15 | задерживается`).
   - Газетная заметка `http://gazeta-svetloiarsk-521.hahaton.cloudpark.site/novosti/5/` (*«Напомним: рейс KB 262 выполняется по направлению Сан-Паулу»*).
3. **6 марта 2026 года** Олеся публикует фото в лобби отеля под вывеской **`HOTEL TUCANO DOURADO`** (`http://okoshko.hahaton.cloudpark.site/id2178/7/`, [evidence/04_olesya_hotel_tucano_dourado.jpg](evidence/04_olesya_hotel_tucano_dourado.jpg)).
4. На сайте отеля `http://hotel-tucano-dourado.hahaton.cloudpark.site/` подтверждается город **Sao Paulo**, а на странице контактов `http://hotel-tucano-dourado.hahaton.cloudpark.site/contacts/` указаны:
   - **Адрес**: `Rua das Acacias, 307`
   - **Booking system property ID**: **`AR8522`**

### Шаг 4. Слив гостей отеля `AR8522` за март 2026 года
1. На форуме утечек «Чёрный ход» найдена выгрузка `AR8522` за март 2026 года:
   - Тема: `http://chernyi-khod.hahaton.cloudpark.site/tema/168/` (`[AR8522] выгрузка 03.2026`)
   - Полный дамп на Dropbin: `http://dropbin.hahaton.cloudpark.site/f/g3to47x`
2. После геометрического выравнивания таблицы (`scripts/decode_dump.py`) в выгрузке `export :: AR8522 :: 2026-03` зафиксирована пара гостей, живших в **одном номере `806`** в **одни и те же даты `2026-03-05` — `2026-03-10`** ([evidence/05_ar8522_dump_room806.png](evidence/05_ar8522_dump_room806.png)):

```text
GUEST               | ROOM | CHECK-IN   | CHECK-OUT
O***** S********    | 806  | 2026-03-05 | 2026-03-10
R***** C*******     | 806  | 2026-03-05 | 2026-03-10
```

3. `O***** S********` (6, 9) с заездом `2026-03-05` однозначно соответствует **`Olesia Sundukina`** (совпадает с датой рейса `KB 262`).
4. Посторонний постоялец `M****** D********` (`Mikhail Dobrovich`, `stridelog/athlete/1148/`, велопоездка от *Hotel Tucano Dourado* 10 марта) проживал **один в номере `413`** с `2026-03-08` по `2026-03-15` и к номеру `806` отношения не имеет.

### Шаг 5. Деанонимизация `R***** C*******` (6, 8) и связка двух страниц
1. По всем профилям мини-веба маске `R***** C*******` (6, 8) соответствуют несколько кандидатов, в том числе два разных тёзки **`Renato Coutinho`** из Сан-Паулу на PaceNotes (`athlete/1011` и `athlete/1472`).
2. **Геопривязка к адресу отеля в даты проживания**:
   - У **`http://pacenotes.hahaton.cloudpark.site/athlete/1472/`** (`Renato Coutinho`, `Footballer, EC Morro Verde`) в активности **`http://pacenotes.hahaton.cloudpark.site/activity/11341/`** (**8 марта 2026 года**, ровно посредине проживания `05–10 марта`) зелёная точка старта пробежки `11.9 km` находится **прямо по адресу `Rua das Acacias, 307`** — это точный адрес **Hotel Tucano Dourado** ([evidence/06_renato_run_rua_das_acacias_307.jpg](evidence/06_renato_run_rua_das_acacias_307.jpg)).
   - У тёзки `pacenotes/athlete/1011/` (`Atletico Vila Serena`) другая внешность, а его пробежка 6 марта стартует от `Parque das Garcas`, а не от адреса отеля.
3. **Связка с профилем в соцсети**:
   - У **`http://krug-druzei.hahaton.cloudpark.site/id1563/`** (`Renato Coutinho`) на аватаре стоит пустой спортзал (без лица), но в посте **`http://krug-druzei.hahaton.cloudpark.site/id1563/1/`** (3 января 2026 года) на фото со стадиона изображён мужчина с **абсолютно идентичной редкой внешностью** (синяя причёска с пучком, синие брови, жёлтые прямоугольные очки, густая тёмная борода, родинка на правой щеке), что и на аватаре **`http://pacenotes.hahaton.cloudpark.site/athlete/1472/`** ([evidence/07_renato_face_match.png](evidence/07_renato_face_match.png)).

**Вывод**: любовник жены гендиректора «БагоКорпа» — **Renato Coutinho**, страницы `http://krug-druzei.hahaton.cloudpark.site/id1563/` и `http://pacenotes.hahaton.cloudpark.site/athlete/1472/`.
