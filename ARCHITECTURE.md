# Plan architektury i struktura projektu (`tcg_guard`)

Projekt demonstruje obudowanie niedeterministycznego modelu językowego (OpenRouter) twardymi regułami biznesowymi, walidacją schematów Pydantic, deterministyczną bazą kart (SQLite), pętlą naprawczą oraz automatyczną ewaluacją (`eval.py`).

## 1. Stack technologiczny

* **Język i zarządzanie zależnościami:** Python 3.10+ + Poetry
* **API (Warstwa wejścia):** FastAPI + Uvicorn + `python-multipart`
* **Obsługa załączników:** `pymupdf` (`fitz`) dla PDF, wbudowany moduł `csv` dla CSV
* **Brama LLM (OpenRouter):** `openai` (`AsyncOpenAI` z `base_url="https://openrouter.ai/api/v1"`)
  * Automatyczny fallback przez `extra_body={"models": [...]}`
  * Telemetryka kosztów i tokenów przez `extra_body={"usage": {"include": True}}`
* **Kontrakt danych i konfiguracja:** Pydantic v2 + `pydantic-settings` (`.env`)
* **Baza danych:** SQLite (przez SQLAlchemy 2.0) — lokalny plik `data/tcg.db`, bez potrzeby Dockera
* **Testy i ewaluacja:** `pytest`, `pytest-asyncio`, `rich` (raport w `eval/eval.py`)

## 2. Struktura katalogów

```text
Openrouter-project/
├── ARCHITECTURE.md             # Ten dokument — plan projektu i przepływ danych
├── pyproject.toml              # Konfiguracja Poetry i zależności
├── .env.example                # Szablon zmiennych środowiskowych (klucz OpenRouter, modele, progi)
├── .gitignore                  # Wykluczenia (.env, lokalna baza tcg.db, cache)
├── data/
│   └── seed_cards.json         # Deterministyczny zbiór startowy kart + orientacyjne ceny rynkowe
├── src/
│   └── tcg_guard/
│       ├── __init__.py
│       ├── main.py             # Aplikacja FastAPI (/health, /api/v1/analyze, /api/v1/submissions)
│       ├── config.py           # Ustawienia ładowane z .env (modele, progi, ścieżka bazy)
│       ├── schemas/
│       │   ├── __init__.py
│       │   ├── api.py          # Modele HTTP Request/Response
│       │   └── llm.py          # Kontrakty Pydantic: Etap 1 (Triage) i Etap 2 (Extraction)
│       ├── ingestion/
│       │   ├── __init__.py
│       │   └── normalizer.py   # Ekstrakcja tekstu z PDF/CSV i normalizacja kontekstu wejściowego
│       ├── llm/
│       │   ├── __init__.py
│       │   ├── client.py       # Klient OpenRouter (routing, fallback models[], koszt, latencja)
│       │   └── prompts.py      # Prompty systemowe + izolacja wejścia użytkownika
│       ├── db/
│       │   ├── __init__.py
│       │   ├── models.py       # Modele SQLAlchemy: cards, card_prices, submissions
│       │   ├── repository.py   # Zapytania do katalogu kart i zapis zgłoszeń/decyzji
│       │   └── seed.py         # Ładowanie data/seed_cards.json do data/tcg.db
│       ├── guardrails/
│       │   ├── __init__.py
│       │   ├── validator.py    # Weryfikacja istnienia kart, HP/parametrów (podróbki), kompletności
│       │   ├── economics.py    # Wycena NM/LP/MP/HP + cash_delta + reguła tolerancji (15%)
│       │   └── injection.py    # Detekcja prób prompt injection
│       └── pipeline/
│           ├── __init__.py
│           └── orchestrator.py # Przepływ: Ingestion -> Etap 1 -> Etap 2 -> Guardrails -> Self-correction
├── tests/
│   ├── __init__.py
│   ├── test_ingestion.py       # Testy parsowania PDF/CSV i normalizacji
│   ├── test_guardrails.py      # Testy wycen, HP mismatch, progu >15% (100% lokalne, bez API)
│   └── test_pipeline.py        # Testy orkiestracji i pętli naprawczej na mocku LLM
└── eval/
    ├── cases.json              # 15–20 przypadków testowych ze wszystkich 5 kategorii
    └── eval.py                 # Runner CLI mierzący 4 metryki + koszt i czas
```

## 3. Jak działa `data/seed_cards.json` i baza SQLite

`data/seed_cards.json` to zwykły plik JSON trzymany w repozytorium — pełni rolę „źródła prawdy” (katalogu referencyjnego kart Pokémon TCG i ich cen rynkowych).

1. Skrypt `src/tcg_guard/db/seed.py` czyta `data/seed_cards.json`, tworzy lokalny plik bazy SQLite `data/tcg.db` (tabele `cards` i `card_prices`) i wypełnia je rekordami.
2. Dzięki temu każdy uruchomiony test (`pytest` i `eval/eval.py`) widzi dokładnie te same karty, te same wartości HP i te same ceny — nic nie zależy od zewnętrznego API ani zmian cen w internecie.
3. Kiedy aplikacja dostaje wiadomość (np. „Zard SIR z 151”), model językowy jedynie *tłumaczy slang* na `set_code="MEW", card_number="199/165"`, a kod Pythona w `guardrails/` sprawdza tę parę bezpośrednio w `data/tcg.db`, pobiera oficjalne HP oraz cenę rynkową i dopiero wtedy podejmuje decyzję.

## 4. Przepływ danych (Pipeline)

1. **Warstwa wejścia (`ingestion/normalizer.py`):** łączy wiadomość z tekstem wyciągniętym z opcjonalnego pliku PDF/CSV, czyści białe znaki i zamyka treść użytkownika w znacznikach izolujących.
2. **Etap 1 — Triage (`llm/client.py`):** szybki, tani model klasyfikuje intencję (`TRADE_OFFER`, `PRICE_CHECK_VALUATION`, `DECK_ADVICE`, `SCAM_OR_FAKE_ALERT`, `SPAM_OR_OFF_TOPIC`) i ocenia, czy potrzebna jest głęboka analiza.
3. **Etap 2 — Ekstrakcja strukturalna (`llm/client.py`):** dla wymian, wycen i podejrzeń podróbek silniejszy model (z tablicą zapasowych modeli `models: [...]` po stronie OpenRoutera) parsuje tekst na ścisły schemat Pydantic (`offered_cards`, `requested_cards`, `cash_delta`, `missing_info`, `reasoning`).
4. **Guardrails (`guardrails/`):**
   * Walidacja schematu Pydantic.
   * Weryfikacja istnienia `(set_code, card_number)` w `tcg.db`.
   * Porównanie zadeklarowanych parametrów (np. HP) z bazą -> rozbieżność = flaga podróbki (`SCAM_OR_FAKE_ALERT`).
   * Wycena wymiany w oparciu o ceny z bazy, stan karty (`NM/LP/MP/HP`) i `cash_delta` -> różnica >15% na niekorzyść użytkownika blokuje automatyzację.
   * Sprawdzenie kompletności danych (np. brak stanu przy drogiej wymianie) oraz sygnałów prompt injection.
5. **Pętla naprawcza (`pipeline/orchestrator.py`):** w razie błędu walidacji Pydantic lub nieznalezienia karty w bazie, system odsyła treść błędu (i ew. podpowiedzi z katalogu) do modelu (max 1–2 próby). Jeśli nadal brak jednoznaczności -> `needs_human_review = True`.
6. **Wyjście i zapis:**
   * Ścieżka automatyczna: zapis w tabeli `submissions` + zwrot podsumowania JSON z wyliczoną wartością.
   * Ścieżka eskalacji: zapis powodu blokady + szkic odpowiedzi dla nadawcy z prośbą o doprecyzowanie.

## 5. Plan realizacji krok po kroku

- [x] **Etap 0:** Zapis planu i utworzenie szkieletu repozytorium (Poetry + SQLite).
- [ ] **Etap 1:** Kontrakty Pydantic (`schemas/`) i konfiguracja (`config.py`).
- [ ] **Etap 2:** Modele SQLAlchemy (`db/models.py`), pełniejszy `data/seed_cards.json`, `db/seed.py` i `db/repository.py`.
- [ ] **Etap 3:** Warstwa wejścia (`ingestion/normalizer.py`) + deterministyczne `guardrails/` + testy `pytest`.
- [ ] **Etap 4:** Klient OpenRouter (`llm/client.py`, `llm/prompts.py`) + orkiestrator z pętlą naprawczą (`pipeline/orchestrator.py`) + testy na mocku.
- [ ] **Etap 5:** Endpointy FastAPI (`main.py`).
- [ ] **Etap 6:** Zestaw 15–20 przypadków (`eval/cases.json`) i runner telemetryki (`eval/eval.py`).
