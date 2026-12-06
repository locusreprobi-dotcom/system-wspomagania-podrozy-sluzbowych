# System wspomagania podróży służbowych

Aplikacja webowa do obsługi podróży służbowych: wniosek o delegację, akceptacja, rozliczenie kosztów,
kursy walut NBP i wydruk rozliczenia w PDF. Projekt wykonany w ramach pracy inżynierskiej.

- **Backend:** Python, Django, Django REST Framework, PostgreSQL
- **Frontend:** React, TypeScript, Vite, Mantine

Poniższa instrukcja prowadzi krok po kroku od pustego komputera z systemem Windows do działającego
systemu i uruchomionych testów. Polecenia są podane dla **PowerShell**.

---

## 1. Wymagane programy

Zainstaluj kolejno (przy każdym instalatorze można zostawić ustawienia domyślne, chyba że niżej
napisano inaczej):

| Program | Wersja | Skąd pobrać | Uwagi |
|---------|--------|-------------|-------|
| Git | dowolna aktualna | https://git-scm.com/downloads | - |
| Python | 3.12 lub nowszy | https://www.python.org/downloads/ | zaznacz **„Add python.exe to PATH”** |
| Node.js | 20.19+ lub 22.12+ (zalecana wersja LTS) | https://nodejs.org/ | npm instaluje się razem z Node.js |
| PostgreSQL | 16 lub nowszy | https://www.postgresql.org/download/windows/ | zapamiętaj **hasło** użytkownika `postgres` i **port** (domyślnie `5432`) |

Po instalacji otwórz **nowe** okno PowerShell i sprawdź, czy wszystko jest widoczne:

```powershell
git --version
python --version
node --version
npm --version
```

---

## 2. Pobranie projektu

Skopiuj adres repozytorium (na stronie repozytorium w serwisie GitHub: przycisk **Code** → zakładka
**HTTPS**), przejdź do folderu, w którym ma się znaleźć projekt, i sklonuj repozytorium, wstawiając
skopiowany adres:

```powershell
git clone <adres-repozytorium>
cd system-wspomagania-podrozy-sluzbowych
```

Wszystkie dalsze polecenia zakładają, że punktem wyjścia jest ten folder (`system-wspomagania-podrozy-sluzbowych`).

---

## 3. Środowisko wirtualne Pythona (venv)

Środowisko wirtualne trzyma biblioteki backendu oddzielnie od reszty systemu. Tworzy się je raz,
w katalogu głównym projektu:

```powershell
python -m venv .venv
```

Aktywacja (trzeba ją powtórzyć w każdym nowym oknie PowerShell, w którym uruchamiasz backend):

```powershell
.\.venv\Scripts\Activate.ps1
```

Po aktywacji na początku wiersza poleceń pojawi się `(.venv)`.

> Jeśli PowerShell zgłosi, że uruchamianie skryptów jest wyłączone, wykonaj jednorazowo
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, zamknij okno, otwórz nowe i ponów aktywację.

Instalacja bibliotek backendu:

```powershell
cd backend
python -m pip install --upgrade pip
pip install -r requirements.txt
cd ..
```

---

## 4. Baza danych PostgreSQL

Utwórz pustą bazę `business_travel_db`. Do wyboru:

**Sposób A - pgAdmin** (instaluje się razem z PostgreSQL): połącz się z serwerem, kliknij prawym
przyciskiem **Databases → Create → Database…**, wpisz nazwę `business_travel_db` i zapisz.

**Sposób B - wiersz poleceń** (numer `18` zamień na zainstalowaną wersję PostgreSQL):

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -c "CREATE DATABASE business_travel_db;"
```

Program zapyta o hasło użytkownika `postgres` podane podczas instalacji.

Tabele w bazie utworzy Django w kroku 6 - ręcznie nie trzeba niczego więcej zakładać.

---

## 5. Plik `.env` - hasło do bazy i klucz Django

Ustawienia połączenia i klucz aplikacji są w pliku `backend/.env`, którego **nie ma w repozytorium**
(zawiera hasła). Utwórz go na podstawie wzoru:

```powershell
Copy-Item backend\.env.example backend\.env
```

Wygeneruj klucz Django (venv musi być aktywny):

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Otwórz `backend/.env` w dowolnym edytorze i uzupełnij wartości:

```
DB_NAME=business_travel_db
DB_USER=postgres
DB_PASSWORD=hasło_użytkownika_postgres
DB_HOST=localhost
DB_PORT=5432

DJANGO_SECRET_KEY=wklej_tutaj_wygenerowany_klucz
```

| Zmienna | Znaczenie |
|---------|-----------|
| `DB_NAME` | nazwa bazy z kroku 4 |
| `DB_USER` | użytkownik PostgreSQL (domyślnie `postgres`) |
| `DB_PASSWORD` | hasło tego użytkownika |
| `DB_HOST` | adres serwera bazy - lokalnie `localhost` |
| `DB_PORT` | port podany przy instalacji PostgreSQL (domyślnie `5432`) |
| `DJANGO_SECRET_KEY` | klucz wygenerowany powyżej |

---

## 6. Migracje - utworzenie tabel

```powershell
cd backend
python manage.py migrate
```

Polecenie tworzy wszystkie tabele aplikacji. Poprawność można sprawdzić poleceniem
`python manage.py showmigrations` - przy każdej migracji powinno być `[X]`.

---

## 7. Dane startowe

Nadal w folderze `backend`, z aktywnym venv:

```powershell
python manage.py create_demo_users
python manage.py load_demo_rates
python manage.py load_demo_delegations
```

- `create_demo_users` tworzy dwa konta testowe (tabela niżej). Uruchomione ponownie **przywraca ich
  hasła** do wartości domyślnych - używaj go tylko na bazie deweloperskiej.
- `load_demo_rates` dodaje przykładowe stawki diet zagranicznych dla 8 krajów. Przed realnym użyciem
  należy je zweryfikować w aplikacji (Ustawienia systemu).
- `load_demo_delegations` dodaje dwa budżety i trzy delegacje konta `jankow`, przechodząc przez ten
  sam obieg co w aplikacji:
  - rozliczoną delegację łączoną Warszawa - Łódź (koszty podzielone między dwa budżety, PDF do pobrania),
  - delegację łączoną Poznań - Warszawa z rozliczeniem czekającym na akceptację,
  - jednodniowy wniosek krajowy do Opola czekający na akceptację.

  Daty są liczone względem dnia uruchomienia. Wymaga wcześniejszego `create_demo_users`.
  Nie potrzebuje dostępu do internetu. Uruchomione ponownie niczego nie dubluje.

| Login | Hasło | Rola |
|-------|-------|------|
| `jankow` | `pracownik1234!` | pracownik - składa wnioski i rozliczenia |
| `annnow` | `admin1234!` | administrator - akceptuje wnioski i rozliczenia, zarządza kontami, budżetami i stawkami |

Kolejnych pracowników dodaje administrator w aplikacji (sekcja **Pracownicy**).

---

## 8. Instalacja frontendu

W drugim oknie PowerShell, z katalogu głównego projektu:

```powershell
cd frontend
npm install
```

Polecenie pobiera biblioteki frontendu do folderu `frontend/node_modules` (jednorazowo, może potrwać
kilka minut).

---

## 9. Uruchomienie systemu

System składa się z dwóch serwerów, które muszą działać jednocześnie - każdy w osobnym oknie
PowerShell.

**Okno 1 - backend** (z katalogu głównego projektu):

```powershell
.\.venv\Scripts\Activate.ps1
cd backend
python manage.py runserver
```

Backend działa pod adresem `http://127.0.0.1:8000`.

**Okno 2 - frontend** (z katalogu głównego projektu):

```powershell
cd frontend
npm run dev
```

Otwórz w przeglądarce **http://localhost:5173** i zaloguj się jednym z kont z kroku 7.

Frontend przekazuje wszystkie zapytania `/api/...` do backendu, dlatego oba serwery muszą być
uruchomione. Kursy walut pobierane są na bieżąco z API NBP, więc do przeliczania wydatków
w walutach obcych potrzebny jest dostęp do internetu.

Zatrzymanie serwera: `Ctrl + C` w jego oknie.

---

## 10. Testy

### Backend

Z aktywnym venv, w folderze `backend`:

```powershell
python manage.py test
```

Django tworzy na czas testów osobną bazę `test_business_travel_db` i usuwa ją po zakończeniu, dlatego
użytkownik bazy z pliku `.env` musi mieć prawo tworzenia baz (użytkownik `postgres` je ma).
Na końcu powinien pojawić się komunikat `OK`.

### Frontend

W folderze `frontend`:

```powershell
npm run lint
npm run build
```

- `npm run lint` - analiza statyczna kodu (oxlint),
- `npm run build` - kontrola typów TypeScript i zbudowanie wersji produkcyjnej do folderu `frontend/dist`.

---

## Kolejne uruchomienia

Instalację wykonuje się raz. Później wystarczy:

1. uruchomić PostgreSQL (na Windows zwykle startuje sam razem z systemem),
2. okno 1: `.\.venv\Scripts\Activate.ps1`, `cd backend`, `python manage.py runserver`,
3. okno 2: `cd frontend`, `npm run dev`,
4. otworzyć http://localhost:5173.

Po pobraniu nowszej wersji projektu (`git pull`) warto dodatkowo wykonać
`pip install -r requirements.txt` i `python manage.py migrate` w `backend` oraz `npm install` we `frontend`.

---

## Najczęstsze problemy

| Objaw | Przyczyna i rozwiązanie |
|-------|-------------------------|
| `No module named 'django'` / `'rest_framework'` | venv nie jest aktywny - wykonaj `.\.venv\Scripts\Activate.ps1` |
| `connection refused` / `could not connect to server` | PostgreSQL nie działa albo w `.env` jest zły `DB_PORT` / `DB_HOST` |
| `password authentication failed` | błędne `DB_PASSWORD` w `backend/.env` |
| `database "business_travel_db" does not exist` | nie wykonano kroku 4 |
| `The SECRET_KEY setting must not be empty` | brak pliku `backend/.env` albo pustego `DJANGO_SECRET_KEY` |
| strona się ładuje, ale logowanie zwraca błąd sieci | backend (okno 1) nie jest uruchomiony |
| `permission denied to create database` przy testach | użytkownik bazy nie ma uprawnienia `CREATEDB` - użyj `postgres` |
| brak kursu NBP przy wydatku w walucie | brak internetu albo NBP nie opublikował kursu z danego okresu |

---

## Struktura projektu

```
backend/
  config/          ustawienia Django, adresy URL, moduł obliczeniowy (wzory) i podział kosztów
  accounts/        logowanie, role pracownik / administrator, zarządzanie kontami
  integrations/    kursy walut NBP, stawki diet zagranicznych
  delegations/     wnioski, rozliczenia, akceptacje, budżety, wydruk PDF
frontend/
  src/
    app/           menu i strony dostępne dla każdej roli
    api/           komunikacja z backendem (sesja, CSRF, pobieranie plików)
    auth/          stan zalogowanego użytkownika
    components/    wspólne komponenty interfejsu i układ strony
    features/      formularze i widoki wniosków oraz rozliczeń
    pages/         ekrany pracownika i administratora
```
