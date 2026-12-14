# Systém pro půjčovnu sportovního vybavení „Hory a voda“

> **Předmět:** Pokročilé programování (PPRO) – ZS 2026/2027, FIM UHK  
> **Zadání:** Varianta D – Půjčovna vybavení  
> **Klient:** Martin Řehák, *Hory a voda*  
> **Typ projektu:** Semestrální projekt (třívrstvá webová/podniková aplikace)

---

## 1. Úvod a kontext zadání

Firma **Hory a voda** (majitel Martin Řehák) provozuje celoroční půjčovnu sportovního vybavení. V zimní sezóně půjčuje sjezdové lyže, snowboardy, boty a hůlky; v letní sezóně pak kánoe, rafty, pádla, vesty a barelly. 

Sportovní sezóny jsou krátké a vysoce intenzivní – špička nastává typicky v pátek odpoledne a v sobotu ráno, kdy se před provozovnou tvoří fronty zákazníků vyžadujících rychlé odbavení.

### 1.1 Současný stav (AS-IS)
- Vybavení je značeno inventárními čísly psanými lihovým fixem přímo na materiálu.
- Veškerá evidence probíhá ručně v papírovém sešitě.
- Rezervace se přijímají telefonicky a zapisují se na papírové lístky připíchnuté na nástěnce nad pultem.
- Běžně dochází k chybám – tentýž pár lyží či vybavení je v návalu přislíben dvěma zákazníkům současně. V sobotním ranním shonu není prostor incidenty dohledávat, situace se řeší improvizací (výměna za jiné vybavení, vynucené poskytování slev).
- Chybí přesný přehled o tom, co je v servisu, co je půjčené, co má zpoždění a které položky jsou ekonomicky nejvytíženější.

### 1.2 Cíl systému (TO-BE)
Vyvinout spolehlivý informační systém pro správu inventáře, rezervací, výpůjček, servisu a cenotvorby, který eliminuje kolize při rezervacích, zrychlí ranní odbavení na přepážce a poskytne podklady pro finanční i materiální řízení půjčovny.

---

## 2. Detailní specifikace požadavků ze zadání

### 2.1 Funkční požadavky („Co klient chce“)
1. **Evidence jednotlivých kusů vybavení:**
   - Každý fyzický kus má unikátní evidenci: inventární číslo, kategorii, velikost (např. délka lyží v cm, velikost bot v EU), rok pořízení a aktuální stav opotřebení (např. nové, zachovalé, silně opotřebené, vyřazeno).
   - Dva identické páry lyží téhož výrobce představují dva samostatné záznamy v databázi s vlastní historií.
2. **Kategorie vybavení:**
   - Číselník kategorií (např. lyže, snowboardy, boty, hole, lodě, vesty).
   - Kategorie slouží jako základ pro kategorizaci a cenotvorbu.
3. **Evidence zákazníků:**
   - Jméno, příjmení, telefonní číslo, číslo dokladu totožnosti (OP/pas) a informace o složené kauci.
4. **Správa výpůjček:**
   - Jedna výpůjčka může obsahovat více kusů různého vybavení.
   - Výpůjčka má definované datum a čas od–do.
   - Tentýž kus vybavení se v čase půjčuje opakovaně různým zákazníkům.
5. **Rezervace dopředu:**
   - Možnost zaevidovat rezervaci s předstihem (např. telefonát v úterý na víkendovou výpůjčku od soboty).
6. **Vracení vybavení (včetně částečného):**
   - Možnost vrátit část vypůjčeného setu dříve (např. lyže vráceny odpoledne, boty ponechány do večera).
7. **Servisní kniha a odstávky:**
   - Kus odeslaný na servis (broušení hran, voskování, oprava skluznice/laminace) je dočasně vyřazen z dostupnosti pro výpůjčky a rezervace.
   - Přehled o tom, co se v servisu nachází a jak dlouho odstávka trvá.
8. **Ceník a tarifikace:**
   - Ceník definován podle kategorie a délky trvání (počtu dní).
   - Obchodní pravidlo: víkend se počítá jako dva dny, ale zápůjčka začíná již v pátek odpoledne.
9. **Manažerské přehledy a reporting:**
   - Přehled aktuálně vydaného vybavení („co je právě venku“).
   - Přehled opožděných výpůjček („co mělo být vráceno a dosud není“).
   - Statistika obrátky/vytížení jednotlivých kusů jako podklad pro nákup nového vybavení na další sezónu.

---

### 2.2 Obchodní pravidla a integritní omezení („Na čem klient trvá“)
- **Zákaz kolizí (Overbooking prevention):** Jeden kus vybavení **nesmí** být přiřazen do dvou výpůjček nebo rezervací, jejichž časové intervaly se překrývají. Toto omezení musí vynutit aplikace/databáze, nikoliv lidská pozornost.
- **Blokace servisem:** Kus se statutem „v servisu“ nebo s plánovaným servisem v daném intervalu nelze vypůjčit ani rezervovat.
- **Sankční penále:** Za pozdní vrácení vybavení po sjednaném termínu se automaticky účtuje penále za každý započatý den prodlení.
- **Nenávratnost historie:** Historie výpůjček a servisních úkonů daného kusu se nikdy fyzicky nemaže. Slouží k vyřizování reklamací, posuzování opotřebení a ekonomickému rozhodování o vyřazení.
- **Integrita zákazníků:** Zákaznické záznamy s návaznou historií výpůjček se nemažou.

---

### 2.3 Přání, ergonomie a nálady („Co klient prohodil mimochodem“)
- **Rychlý dispečink pro sobotní ranní špičku:** Na jedné přehledné obrazovce okamžitě vidět, co je v danou chvíli volné a připravené k okamžitému výdeji do fronty.
- **Kauce v hotovosti:** Klient vybírá kauci v hotovosti a nechce složitou pokladní agendu, ale systém musí evidovat stav složení/vrácení kauce u výpůjčky.
- **Individuální slevy:** Obsluha musí mít možnost poskytnout ruční slevu na celkovou výpůjčku (např. kompenzace, věrnostní sleva).
- **Tisk smlouvy o výpůjčce:** Podpora generování / tiskového náhledu předávacího protokolu a smlouvy o výpůjčce pro podpis zákazníkem.

---

## 3. Otevřené body zadání („Kde se návrh láme“)

Zadání obsahuje 5 explicitně nedořešených bodů, které vyžadují jasná architektonická a procesní rozhodnutí:

1. **Rezervace konkrétního kusu vs. rezervace typu (kapacity):**
   *Klient:* Zákazník hlásí „lyže 170“, nezajímá ho inventární číslo 412.  
   *Problém:* Půjčovna potřebuje alokovat inventář buď okamžitě na konkrétní ID kusu, nebo držet kapacitní kvótu v dané kategorii/velikosti a konkrétní kus přiřadit až u pultu.
2. **Expirace a propadnutí nevyzvednuté rezervace:**
   *Klient:* Rezervace platí „do desíti dopoledne“, ale není jasné chování v 10:05.  
   *Problém:* Má systém rezervaci zrušit automaticky, nebo nabídnout obsluze upozornění k ručnímu uvolnění pro čekající ve frontě?
3. **Evidence poškození a vazba na kauci:**
   *Klient:* Dnes si poškození pamatuje z hlavy.  
   *Problém:* Jak evidovat škodu vzniklou během výpůjčky – zda k výpůjčce, ke kusu (změna opotřebení/servisní požadavek) a jak vyčíslit srážku z vratné kauce.
4. **Částečné vrácení setu a výpočet penále:**
   *Klient:* Zákazník vrátí včas lyže, ale boty si nechá déle.  
   *Problém:* Zůstává celá výpůjčka ve stavu „rozpůjčeno“, nebo se stav sleduje per položka (výpůjční řádek)? Jak férově počítat penále – z celé výpůjčky, nebo pouze za nevrácené položky?
5. **Změna ceníku během sezóny vs. platnost stávajících smluv:**
   *Klient:* Chce měnit ceník, ale dříve uzavřené výpůjčky a rezervace musí zachovat původně sjednanou cenu.  
   *Problém:* Řešení oddělením platnosti ceníkových položek a ukládáním cenového snímku (snapshotu) přímo do řádku výpůjčky.

---

## 4. Architektonický a obchodní deník rozhodnutí (Decisions Log)

Tato sekce zaznamenává klíčová rozhodnutí učiněná během analýzy a vývoje. Každý bod obsahuje kontext, zvolenou variantu a její důsledky.

| ID | Oblast | Téma / Otevřený bod | Status | Zvolené řešení |
| :--- | :--- | :--- | :--- | :--- |
| **DEC-01** | Rezervace | Konkrétní kus vs. typová kapacita | **Implementováno** | Dvoufázová rezervace (typová kvóta s možností vázat konkrétní kus při výdeji) |
| **DEC-02** | Rezervace | Expirace rezervace po limitním čase | **Implementováno** | Expirace s tolerancí + vizuální semafor pro obsluhu |
| **DEC-03** | Škodní události | Evidence poškození a vypořádání kauce | **Implementováno** | Protokol o poškození vázaný na položku výpůjčky s odečtem z kauce a auto-servisem |
| **DEC-04** | Výpůjčky | Částečné vrácení položek a penále | **Implementováno** | Stav výpůjčky rozpadlý na položky; penále počítáno striktně per opožděný kus |
| **DEC-05** | Finanční model | Změna cen a neměnnost sjednaných výpůjček | **Implementováno** | Snapshot cen do položky výpůjčky i rezervace při jejím vzniku (immutability) |
| **DEC-06** | Architektura | Třívrstvá architektura se striktními závislostmi | **Schváleno** | Web API / Presentation -> Application / Service -> Domain / Infrastructure |
| **DEC-07** | Infrastruktura | Kontejnerizace a databáze | **Schváleno** | Docker Compose + PostgreSQL + migrační nástroj |
| **DEC-08** | Technologie | Volba jazyka a backendového frameworku | **Schváleno** | Python 3 + FastAPI + SQLAlchemy 2.0 + Alembic |

---

### Detailní záznamy rozhodnutí (ADR)

#### DEC-01: Způsob rezervace (Konkrétní kus vs. Typ / Velikost)
- **Kontext:** Zákazník poptává kategorii a velikost (např. sjezdové lyže 170 cm), obsluha nechce zkoumat konkrétní výrobní čísla předem. Současně však nesmí dojít k overbookingu.
- **Rozhodnutí:** Rezervace se zakládá na **kategorii + požadovaný parametr velikosti** (s tolerančním rozsahem, např. 168–172 cm). Systém kontroluje dostupnou kapacitu volných kusů dané kategorie/velikosti v čase. Ke konkrétnímu inventárnímu číslu je výpůjčka spárována nejpozději při fyzickém výdeji na přepážce (systém doporučí nejvhodnější volný kus dle rotace opotřebení).
- **Důsledky:** Flexibilní odbavení fronty, ochrana před situací, kdy by se rezervovaný konkrétní kus nečekaně poškodil den předem.

#### DEC-02: Expirace rezervace a uvolnění kapacit
- **Kontext:** Klient drží rezervace do 10:00. Pokud se zákazník nedostaví a neozve, před půjčovnou čeká fronta dalších zájemců.
- **Rozhodnutí:** Rezervace má definovaný čas propadnutí (výchozí: sjednaný den v 10:00, konfigurovatelný). Po vypršení termínu systém nezruší záznam bez vědomí obsluhy, ale označí rezervaci jako **„Expirovaná – k uvolnění“** (výrazný žlutý/červený příznak na dispečinku). Obsluha jedním kliknutím uvolní kapacitu pro nového zákazníka, případně telefonicky prodlouží platnost.
- **Důsledky:** Obsluha má plnou kontrolu, nedojde k nechtěnému zrušení při 5minutovém zpoždění zákazníka na parkovišti, ale materiál je okamžitě nabídnut k uvolnění.

#### DEC-03: Evidence poškození vybavení a finanční vypořádání
- **Kontext:** Vybavení se vrací poškrábané, zlomené nebo s poškozeným vázáním.
- **Rozhodnutí:** Při vrácení položky výpůjčky může obsluha zaznamenat událost „Poškození“: popis závady, fotodokumentaci/poznámku a vyčíslenou náhradu škody. Tato částka se automaticky strhne z evidované hotovostní kauce. Kus se současně automaticky přepne do stavu „Nutný servis / Odstávka“ a nelze jej znovu půjčit.
- **Důsledky:** Přehledná finanční bilance kauce při vrácení, jasná návaznost na servisní modul a zachování historie poškození na kartě kusu.

#### DEC-04: Částečné vrácení a výpočet sankčního penále
- **Kontext:** Zákazník má v jedné výpůjčce lyže, hůlky a boty. Lyže vrátí v neděli večer, boty až v pondělí po poledni.
- **Rozhodnutí:** Výpůjčka se skládá z položek (`RentalItem`). Každá položka má vlastní stav (`ISSUED`, `RETURNED`, `DAMAGED`) a přesné datum a čas skutečného vrácení. Celková výpůjčka je uzavřena až vrácením poslední položky. Penále za pozdní vrácení se počítá **pouze za dny prodlení konkrétních nevrácených kusů** na základě jejich denní sazby (neplatí se penále za set, který byl včas vrácen).
- **Důsledky:** Zcela spravedlivý a transparentní výpočet pro zákazníka, jednoduchá obhajoba ceny u pultu.

#### DEC-05: Změna ceníku během sezóny a stabilita sjednaných cen
- **Kontext:** Majitel upraví ceny v půlce sezóny (např. vánoční přirážka), ale staré rezervace a smlouvy musí být vyúčtovány v dohodnuté výši.
- **Rozhodnutí:** Ceník má časovou platnost (`valid_from`, `valid_to`). Při vytvoření rezervace nebo výpůjčky se sjednaná jednotková cena i podmínky penále uloží přímo do záznamu položky výpůjčky jako neměnný cenový otisk (snapshot).
- **Důsledky:** Editace globálního ceníku neovlivní žádnou existující ani rozpracovanou výpůjčku.

#### DEC-08: Volba technologie – Python & FastAPI
- **Kontext:** Potřeba moderního, vysoce výkonného a typovaného backendu s přehlednou strukturou vrstev a automatickou OpenAPI dokumentací.
- **Rozhodnutí:** Jako primární technologický stack zvolen **Python 3** s webovým frameworkem **FastAPI**, validační vrstvou **Pydantic v2**, ORM **SQLAlchemy 2.0** a migračním nástrojem **Alembic**. Databáze **PostgreSQL** v Dockeru.
- **Důsledky:** Rychlý vývoj, nativní asynchronní I/O, automaticky generovaný Swagger UI (`/docs`) pro testování API, striktní Pydantic DTOs a čistá implementace repozitářového vzoru.

---

## 5. Povinné technické minimum (standardy PPRO)

Projekt plně respektuje a implementuje společné technické minimum předmětu PPRO:

1. **Architektura:**
   - Striktně třívrstvá architektura se závislostmi jedním směrem:
     - **Prezentační vrstva:** UI / REST API kontrolery, validace vstupů, DTOs.
     - **Aplikační / Byznys vrstva:** Aplikační služby, byznys logika, správa transakcí, orchestrování případů užití.
     - **Doménová a datová vrstva:** Doménové entity, repozitáře, přístup k databázi (ORM/migrace).
2. **Kontejnerizace a infrastruktura:**
   - Relační databáze (PostgreSQL) běžící v Docker kontejneru.
   - Kompletní sestavení a spuštění celého systému jediným příkazem:
     ```bash
     docker compose up --build
     ```
3. **Databázové migrace:**
   - Schéma databáze je řízeno verzovanými migračními skripty.
   - Žádné ruční vytváření tabulek v databázovém GUI.
4. **Datový model:**
   - Minimálně 5 doménových entit a alespoň jedna vazba M:N (viz předběžný model níže).
5. **Testování:**
   - Pokrytí klíčové byznys logiky automatizovanými testy (detekce kolizí rezervací, kalkulace penále, stavy výpůjček).
6. **Integrita a syntetická data:**
   - V repozitáři se nenachází žádná reálná osobní data ani citlivé přístupové údaje. Databáze je vybavena generátorem / seedem realistických syntetických testovacích dat.

---

## 6. Předběžný návrh datového modelu

Splňuje podmínku minimálně 5 entit a vazby M:N:

```mermaid
erDiagram
    EQUIPMENT_CATEGORY ||--o{ EQUIPMENT_ITEM : "kategorizuje"
    EQUIPMENT_CATEGORY ||--o{ PRICING_TIER : "definuje sazby"
    CUSTOMER ||--o{ RENTAL : "vytváří"
    RENTAL ||--|{ RENTAL_ITEM : "obsahuje (M:N vazba)"
    EQUIPMENT_ITEM ||--o{ RENTAL_ITEM : "je půjčován"
    EQUIPMENT_ITEM ||--o{ SERVICE_RECORD : "má servisní záznamy"
    RENTAL_ITEM ||--o| DAMAGE_RECORD : "může mít poškození"

    CUSTOMER {
        uuid id PK
        string first_name
        string last_name
        string phone
        string id_card_number
        datetime created_at
    }

    EQUIPMENT_CATEGORY {
        uuid id PK
        string code
        string name
        string description
    }

    EQUIPMENT_ITEM {
        uuid id PK
        uuid category_id FK
        string inventory_number UK
        string size_value
        int manufacture_year
        string wear_status
        string current_state
    }

    RENTAL {
        uuid id PK
        uuid customer_id FK
        string rental_number UK
        string status
        datetime reserved_from
        datetime reserved_to
        decimal deposit_amount
        decimal discount_amount
        decimal total_price
        datetime created_at
    }

    RENTAL_ITEM {
        uuid id PK
        uuid rental_id FK
        uuid equipment_item_id FK
        datetime picked_up_at
        datetime expected_returned_at
        datetime actual_returned_at
        decimal daily_rate_snapshot
        decimal penalty_amount
        string status
    }

    SERVICE_RECORD {
        uuid id PK
        uuid equipment_item_id FK
        datetime started_at
        datetime finished_at
        string description
        string service_type
        decimal cost
    }
```

*Poznámka:* Vazba mezi `RENTAL` a `EQUIPMENT_ITEM` je realizována asociační entitou `RENTAL_ITEM` (klasická M:N dekompozice s bohatými atributy stavu, času vrácení a cenového otisku).

---

## 7. Technologický stack
- **Jazyk:** Python 3 (typované anotace, `typing`, Pydantic v2)
- **Webový framework:** FastAPI (ASGI, Uvicorn, asynchronní podpora, dependency injection)
- **ORM & Databázový přístup:** SQLAlchemy 2.0 (deklarativní mapování, Repository pattern)
- **Migrace:** Alembic (verzované migrační skripty)
- **Autentizace & Bezpečnost:** OAuth2 Password Bearer s JWT (PyJWT / python-jose), hashování hesel pomocí Passlib (bcrypt)
- **Databáze:** PostgreSQL v Docker kontejneru (podpora SQLite pro lokální offline demo)
- **Frontend pro demo:** Moderní odlehčené HTML5 + CSS3 UI + vestavěný interaktivní Swagger UI (`/docs`)
- **Testování:** pytest, pytest-asyncio, HTTPX (testovací REST klient)
- **Kontejnerizace:** Docker, Docker Compose

---

## 8. Plán realizace a milníky

- [x] **Milník 0:** Inicializace repozitáře, technická specifikace zadání, rozhodovací deník, pravidla vývoje (`AGENTS.md`).
- [x] **Milník 1 (4. cvičení):** Finální schválení volby zadání a detailního návrhu datového modelu s vyučujícím.
- [x] **Milník 2:** Nastavení Docker Compose, inicializace databáze, migrací (Alembic) a seedu syntetických dat.
- [x] **Milník 3:** Implementace doménové a aplikační vrstvy (ochrana proti kolizím rezervací, správa kusu a servisu, tarifikace včetně víkendového pravidla od pátku 12:00).
- [x] **Milník 4:** Automatizované testy (unitní a integrační ověření obchodních pravidel i REST API).
- [x] **Milník 5:** Uživatelské rozhraní pro přepážku („rychlá ranní sobota“, výdej, vracení, částečné vracení, servisní kniha, tisk smlouvy).
- [x] **Milník 6:** Finální dokumentace, příprava k obhajobě.
