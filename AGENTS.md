# Pravidla a metodika práce agenta (AGENTS.md)

Tento dokument slouží jako lokální instrukční a metodický rámec pro AI asistenta (agenta) při vývoji semestrálního projektu.

---

## 1. Stručný popis projektu
Vývoj informačního systému pro správu celoroční půjčovny sportovního vybavení **„Hory a voda“** (Zadání D, předmět Pokročilé programování – PPRO, ZS 2026/2027, FIM UHK). Systém řeší evidenci inventáře, správu rezervací bez overbookingu, výpůjčky s podporou částečného vracení, servisní odstávky a výpočet sankčního penále.

Kompletní specifikace zadání, požadavků a detailní rozbor je k dispozici v technické dokumentaci:
👉 **[Technická dokumentace zadání a deník rozhodnutí (README.md)](./README.md)** *(informace zde nebudou duplikovány).*

---

## 2. Závazné podmínky a technické standardy

Při realizaci projektu je agent povinen striktně dodržovat následující principy:

### 2.1 Architektura a vrstvení
- **Třívrstvá architektura:** Aplikace je členěna na tři vrstvy se závislostmi striktně jedním směrem:
  1. *Prezentační vrstva* (Web UI / REST API kontrolery, validace, DTOs)
  2. *Aplikační / Byznys vrstva* (UseCase handlery, doménové služby, orchestrace transakcí)
  3. *Doménová a infrastrukturní vrstva* (Entity, hodnotové objekty, repozitáře, přístup k DB)
- **Zákaz obcházení vrstev:** Kontrolery nesmí přímo přistupovat k databázi ani obsahovat byznys kalkulace (např. penále, kontrolu překrytí rezervací).

### 2.2 Databáze a migrace
- **Relační databáze:** Běží v Dockeru (PostgreSQL).
- **Verzované migrace:** Veškeré změny schématu musí být prováděny výhradně migračními skripty. Žádné manuální DDL zásahy.
- **Integrita:** Minimálně 5 doménových entit a alespoň jedna vazba M:N.

### 2.3 Kontejnerizace
- Aplikace i databáze musí být kdykoliv snadno sestavitelné a spustitelné jedním příkazem:
  ```bash
  docker compose up --build
  ```

### 2.4 Bezpečnost a data
- **Výhradně syntetická data:** Databáze smí obsahovat pouze generovaná syntetická testovací data. Žádné reálné osobní údaje.
- **Bezpečnost tajemství:** Žádná hesla, privátní klíče ani API tokeny v repozitáři. Konfigurace se načítá z proměnných prostředí (`.env`, v repozitáři pouze `.env.example`).

---

## 3. Metodika a workflow práce na projektu

1. **Iterativní postup a ověřování:**
   - Práce probíhá po malých, logických a testovatelných krocích.
   - Před vytvářením větších celků nejprve navrhnout rozhraní a strukturu.
   - Každá implementovaná logika musí být ověřitelná spuštěním testů nebo aplikace.

2. **Práce s otevřenými body a změnami klienta:**
   - Klient (vyučující na cvičení) vystupuje v reálné roli: upřesňuje požadavky a může přinést změny zadání.
   - Jakákoliv domluva, upřesnění nebo změna se **ihned zapíše do sekce Rozhodnutí** v [README.md](./README.md) (ADR styl).
   - Návrh kódu musí počítat se změnou (vysoká soudržnost, nízká provázanost).

3. **Testovací strategie:**
   - Kritická byznys pravidla (překrývání rezervací, výpočet penále, částečné vrácení, odstávka servisu) musí být pokryta automatizovanými unitními a integračními testy.

4. **Správa verzí (Git):**
   - Dodržovat konvenci Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`).
   - Každý commit musí reprezentovat funkční a ucelenou změnu.
   - Udržovat čistý `.gitignore` odpovídající zvolenému stacku.
