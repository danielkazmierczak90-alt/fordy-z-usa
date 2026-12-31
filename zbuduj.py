"""Buduje stronę „Fordy z USA” do folderu www/ (statyczne HTML, gotowe do GitHub Pages).

Auta z „Moich aut” (Supabase, funkcja oferta_publiczna: tylko „Na stronie”, bez VIN i kosztów), zdjęcia kopiowane do www/zdjecia
(z miniaturami), każde auto i każdy model ma własną stronę z treścią w HTML – Google widzi ją bez JavaScriptu.
Uruchom:  python zbuduj.py        (potem otwórz www/index.html)
Opinie:   python zbuduj.py --opinie   (pobiera rekomendacje z fanpage'a do zrodla/opinie.json; token z FB_PAGE_TOKEN,
          z ~/.fb-oferta/config.json albo wpisany ręcznie)
"""
import datetime, html, io, json, os, pathlib, re, shutil, sys, urllib.request

from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")
TU = pathlib.Path(__file__).parent
ZRODLA = TU / "zrodla"
WWW = TU / "www"

# Adres strony – do linków kanonicznych, mapy strony, strony 404 i podglądu linków na Facebooku.
# Domena fordyzusa.com (główna od 2026-12-18; fordy-z-usa.pl przekierowuje): STRONA_ADRES i STRONA_INDEKSUJ=1 ustawione w .github/workflows/strona.yml.
ADRES = os.environ.get("STRONA_ADRES", "https://danielkazmierczak90-alt.github.io/fordy-z-usa").rstrip("/")
# Dopóki strona jest pod adresem tymczasowym, Google ma jej nie indeksować (inaczej zapamięta github.io zamiast domeny).
INDEKSUJ = os.environ.get("STRONA_INDEKSUJ") == "1"

SUPA_URL = "https://ubephfycwzffrlsqunjl.supabase.co"
SUPA_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InViZXBoZnljd3pmZnJsc3F1bmpsIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcxMDA1MzYsImV4cCI6MjExMjY3NjUzNn0.rnLNZ06VVjpjgnMiwAYHDxkky4LXIkGq_w1-_jVzETs"

FIRMA = {
    "nazwa": "Fordy z USA sp. z o.o.",
    "adres": "87-700 Aleksandrów Kujawski, Ośno 48F",  # od użytkownika (2026-12-15)
    "godziny": "pon.–pt. 9:00–17:00, sob. 10:00–13:00",
    "nip": "891-164-01-45", "krs": "0001082100", "regon": "527515928",
    "tel": "+48736768158", "tel_ladny": "736 768 158", "osoba": "Daniel", "email": "kontakt@fordyzusa.com",
    "fb": "https://www.facebook.com/importautzameryki",
    "messenger": "https://m.me/importautzameryki",
    "whatsapp": "https://wa.me/48736768158",
}
OGLADANIE = "Ośno k. Aleksandrowa Kuj., po umówieniu"  # karta auta na miejscu (adres w FIRMA)
MAPA = "https://www.google.com/maps/search/?api=1&query=" + urllib.request.quote("Ośno 48F, 87-700 Ośno")
# Opinie klientów: strona bierze je z zrodla/opinie.json – {"tekst": …, "kto": …, "data": "RRRR-MM-DD", "zrodlo": "facebook"}. Pusta = brak sekcji.
# Plik odświeża ręcznie „python zbuduj.py --opinie” (Graph API, token strony – więc „me” to fanpage); token nie trafia na GitHuba.
OPINIE = []  # wypełniane w main()
OPINIE_WYNIK = None  # (ile poleca, ile wszystkich) – licznik „X% poleca” z zrodla/opinie.json
FB_API = "v27.0"
OPINIE_MAX = 4
# Omnibus: trzeba podać, czy i jak sprawdzamy autorów opinii. Nie sprawdzamy, więc nie piszemy „opinie klientów”.
OPINIE_INFORMACJA = "Rekomendacje z naszego fanpage'a – nie weryfikujemy ich autorów."

e = lambda s: html.escape(str(s if s is not None else ""), quote=True)

# ---------- dane aut ----------
STATUS_ETAPU = {"kupione": "transport", "usa": "transport", "port_usa": "transport", "statek": "transport", "port_ue": "transport",
                "odprawione": "przygotowanie", "naprawa": "przygotowanie", "gotowe": "na-miejscu", "sprzedane": "sprzedane"}
STATUSY = {"na-miejscu": ("Dostępne na miejscu", "Na miejscu"), "przygotowanie": ("W przygotowaniu", "W przygotowaniu"),
           "transport": ("W transporcie z USA", "W transporcie"), "sprzedane": ("Sprzedane", "Sprzedane")}
CHIP_ETAPU = {"kupione": "Kupione w USA", "usa": "W drodze do portu", "port_usa": "Port w USA", "statek": "Na statku", "port_ue": "W porcie"}
OPIS_ETAPU = {"kupione": "Kupione na aukcji w USA", "usa": "Jedzie do portu w USA", "port_usa": "W porcie w USA, czeka na statek",
              "statek": "Płynie do Europy", "port_ue": "W porcie, odprawa celna", "odprawione": "W Polsce, po odprawie",
              "naprawa": "W Polsce, w naprawie", "gotowe": "W Polsce, gotowe do odbioru"}
NR_ETAPU = {"kupione": 0, "usa": 0, "port_usa": 1, "statek": 2, "port_ue": 3, "odprawione": 4, "naprawa": 4, "gotowe": 4, "sprzedane": 4}
ETAPY = ["Kupione w USA", "Port w USA", "Statek", "Port w Europie", "W Polsce"]
ETAPY_KROTKO = ["USA", "Port USA", "Statek", "Port UE", "Polska"]  # pasek etapów na stronie auta: jedna linia także na telefonie
TYTUL_ETAPU = ["Kupione w USA", "W porcie w USA", "Na statku", "W porcie w Europie", "W Polsce"]  # nagłówek listy po kliknięciu przystanku
PODPIS_ZDJECIA = {"aukcja": "Zdjęcie z aukcji w USA", "atlantic-odbior": "Odbiór z aukcji", "atlantic-port": "Port w USA",
                  "atlantic-zaladunek": "Załadunek do kontenera", "atlantic-rozladunek": "Rozładunek w Europie", "moje": ""}
USZKODZENIA = [(r"ALL OVER", "uszkodzenia wielu stron"), (r"LEFT FRONT|FRONT LEFT", "lewy przód"), (r"RIGHT FRONT|FRONT RIGHT", "prawy przód"),
               (r"LEFT REAR|REAR LEFT", "lewy tył"), (r"RIGHT REAR|REAR RIGHT", "prawy tył"), (r"FRONT", "przód"), (r"REAR", "tył"),
               (r"LEFT SIDE", "lewy bok"), (r"RIGHT SIDE", "prawy bok"), (r"SIDE", "bok"), (r"ROOF", "dach"), (r"UNDERCARRIAGE", "podwozie"),
               (r"HAIL", "grad"), (r"FLOOD|WATER", "zalanie"), (r"MECHANICAL", "usterka mechaniczna"), (r"VANDAL", "wandalizm"),
               (r"BURN", "spalony"), (r"MINOR DENT|SCRATCH", "drobne wgniecenia i rysy"), (r"NORMAL WEAR", "normalne zużycie")]
STANY_AUTA = [(r"RUN.*DRIVE|DRIVE", "odpala i jedzie"), (r"STATIONARY|NOT START|NO START", "nie odpala"), (r"START", "odpala")]
MIESIACE = "stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia".split()


def tlumacz(tekst, slownik):
    t = str(tekst or "").upper()
    return next((pl for wz, pl in slownik if re.search(wz, t)), "")


def nazwa_auta(n):
    """„2024 FORD EDGE ST-LINE” → „Ford Edge ST-Line” (krótkie oznaczenia jak ST, SEL zostają wielkie)."""
    slowa = re.sub(r"^\d{4}\s+", "", n).split()
    f = lambda c: c if len(c) <= 3 else c[:1] + c[1:].lower()
    return " ".join(w if len(w) <= 3 and re.fullmatch(r"[A-Z0-9-]+", w) else "-".join(map(f, w.split("-"))) for w in slowa)


def slug(t):
    t = t.lower()
    for a, b in zip("ąćęłńóśźż", "acelnoszz"):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def male(t):
    """Pierwsza litera mała („Port w USA” → „port w USA”)."""
    return t[:1].lower() + t[1:]


def skroc(t, n=155):
    """Opis dla Google: najwyżej n znaków, cięty na granicy słowa."""
    t = " ".join(str(t).split())
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(",.;:–-") + "…"


def data_pl(d):
    return f"{d.day} {MIESIACE[d.month - 1]}"


def zl(x):
    return f"{round(x):,}".replace(",", " ") + " zł"


def zapytaj(sciezka, cialo):
    r = urllib.request.Request(SUPA_URL + sciezka, data=json.dumps(cialo).encode(), method="POST",
                               headers={"apikey": SUPA_KEY, "Authorization": "Bearer " + SUPA_KEY, "Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=60).read() or b"null")


def pobierz_auta():
    auta = zapytaj("/rest/v1/rpc/oferta_publiczna", {})
    sciezki = [z["sciezka"] for a in auta for z in a["zdjecia"]]
    podpisane = {}
    if sciezki:
        for x in zapytaj("/storage/v1/object/sign/zdjecia", {"paths": sciezki, "expiresIn": 3600}):
            if x.get("signedURL"):
                podpisane[x["path"]] = SUPA_URL + "/storage/v1" + x["signedURL"]
        # awaria magazynu zdjęć nie może skasować zdjęć ze strony: wtedy przerywamy (zostaje poprzednia wersja)
        if len(podpisane) < 0.9 * len(sciezki):
            sys.exit(f"Podpisano tylko {len(podpisane)} z {len(sciezki)} zdjęć – przerywam, strona zostaje bez zmian.")
    wynik = []
    for a in auta:
        etap = a["etap"]
        nazwa = nazwa_auta(a["nazwa"])
        rok = a.get("rok") or (re.match(r"\d{4}", a["nazwa"]) or [""])[0]
        transport = STATUS_ETAPU.get(etap, "transport") == "transport"
        w_polsce = None
        if transport and a.get("w_polsce"):  # ręczna data z Moich aut (dane.w_polsce), gdy ETA z Atlantic nie wystarcza
            w_polsce = datetime.date.fromisoformat(a["w_polsce"])
        elif transport and a.get("eta"):
            w_polsce = datetime.date.fromisoformat(a["eta"]) + datetime.timedelta(days=7 if a.get("port_ue") == "ROTTERDAM" else 4)
        zdj = []
        for z in a["zdjecia"]:
            if z["sciezka"] not in podpisane:
                continue
            plik = z["sciezka"].removeprefix("www/")  # <auto>/<zdjęcie>.jpg
            zdj.append({"plik": plik, "url": podpisane[z["sciezka"]], "podpis": PODPIS_ZDJECIA.get(z["zrodlo"], ""),
                        "grupa": "wlasne" if z["zrodlo"] == "moje" else "aukcja" if z["zrodlo"] == "aukcja" else "plac"})
        zdj.sort(key=lambda z: ["wlasne", "aukcja", "plac"].index(z["grupa"]))  # kolejność jak sekcje galerii
        wynik.append({
            "id": a["id"], "nazwa": nazwa, "rok": str(rok or ""), "status": STATUS_ETAPU.get(etap, "transport"), "etap": etap,
            "gdzie": OPIS_ETAPU.get(etap, "") + (f" (statek {a['statek'].title()})" if etap == "statek" and a.get("statek") else ""),
            "w_polsce": w_polsce, "przebieg": round(a["przebieg_km"] / 1000) if a.get("przebieg_km") else None,
            "uszkodzenie": "" if etap == "gotowe" else tlumacz(a.get("uszkodzenie"), USZKODZENIA),
            "stan": tlumacz(a.get("stan_auta"), STANY_AUTA) if transport else "",
            # zarezerwowane: cena ukryta wszędzie (karta, opis, schema.org, „ceny od”)
            "cena": None if a.get("zarezerwowane") else a.get("cena"), "do_naprawy": None if a.get("zarezerwowane") else a.get("cena_do_naprawy"),
            "rezerwacja": a.get("zarezerwowane") and etap != "sprzedane", "ks": a.get("umowa_ks"),
            "spec": a.get("spec") or {}, "usa": a.get("z_usa", True), "opis": (a.get("opis") or "").strip(),
            "wyposazenie": grupy_wyposazenia(a.get("wyposazenie")),
            "zdjecia": zdj, "slug": f"{slug(nazwa)}-{rok}-{a['id'][:6]}" if rok else f"{slug(nazwa)}-{a['id'][:6]}",
        })
    return wynik


def grupy_wyposazenia(tekst):
    """Pole „Wyposażenie” z Moich aut → [(grupa, [pozycje])]. Linia zakończona „:” zaczyna grupę."""
    grupy = []
    for l in (tekst or "").replace("\r", "").split("\n"):
        l = l.strip().lstrip("-•").strip()
        if not l:
            continue
        if l.endswith(":"):
            grupy.append((l[:-1].strip(), []))
        else:
            if not grupy:
                grupy.append(("", []))
            grupy[-1][1].append(l)
    return [g for g in grupy if g[1]]


def wyposazenie_html(grupy):
    if not grupy:
        return ""
    ramki = "".join(f'<div class="ramka">{f"<h3>{e(g)}</h3>" if g else ""}<ul class="lista-ok">{"".join(f"<li>{e(x)}</li>" for x in poz)}</ul></div>' for g, poz in grupy)
    return f'<section><div class="sec-head"><h2>Wyposażenie</h2></div><div class="dwie">{ramki}</div></section>'


WERSJA_ZDJEC = "3: 1600/800/320, jakość 86/84/80"


def zapisz_zdjecia(auta):
    """Zdjęcia do www/zdjecia/<auto>/<id>.jpg (≤1600 px) + <id>-m.jpg (800 px, karty i telefon) + <id>-t.jpg (320 px, miniatury).
    Pobiera tylko nowe; usuwa nieużywane."""
    folder = WWW / "zdjecia"
    # zmiana rozmiarów/jakości → stare pliki (także z pamięci GitHub Actions) do wygenerowania od nowa
    znacznik = folder / ".wersja"
    if folder.exists() and (not znacznik.exists() or znacznik.read_text() != WERSJA_ZDJEC):
        shutil.rmtree(folder)
    folder.mkdir(parents=True, exist_ok=True)
    znacznik.write_text(WERSJA_ZDJEC)
    potrzebne = set()
    for a in auta:
        dobre = []
        for z in a["zdjecia"]:
            cel = folder / z["plik"]
            mini = cel.with_name(cel.stem + "-m.jpg")
            maly = cel.with_name(cel.stem + "-t.jpg")
            try:
                if not (cel.exists() and mini.exists() and maly.exists()):
                    cel.parent.mkdir(parents=True, exist_ok=True)
                    im = Image.open(io.BytesIO(urllib.request.urlopen(z["url"], timeout=60).read())).convert("RGB")
                    for plik, bok, jakosc in ((cel, 1600, 86), (mini, 800, 84), (maly, 320, 80)):
                        kopia = im.copy(); kopia.thumbnail((bok, bok))
                        kopia.save(plik, "JPEG", quality=jakosc, optimize=True, progressive=True)
                for klucz, plik in (("", cel), ("m", mini), ("t", maly)):
                    with Image.open(plik) as im:
                        z[klucz + "w"], z[klucz + "h"] = im.size
            except Exception as blad:  # jedno złe zdjęcie nie zatrzymuje aktualizacji strony
                print(f"Pomijam zdjęcie {z['plik']}: {blad}")
                continue
            potrzebne |= {cel, mini, maly}
            dobre.append(z)
        a["zdjecia"] = dobre
    if folder.exists():
        for p in folder.rglob("*.jpg"):
            if p not in potrzebne:
                p.unlink()
        for d in folder.iterdir():
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()


# ---------- modele (strony pod wyszukiwanie „ford edge z usa” itp.) ----------
# Akcyza w Polsce: do 2,0 l 3,1%, powyżej 18,6%; hybryda do 2,0 l 1,55%, 2,0–3,5 l 9,3%; elektryczne 0%.
MODELE = [
    {"slug": "ford-edge-z-usa", "nazwa": "Ford Edge", "wzor": r"\bEDGE\b",
     "lead": "Ford Edge to średni SUV (produkowany w Kanadzie), który w Europie był sprzedawany tylko z dieslem 2.0 TDCi. W USA dostępny był z benzynowymi silnikami EcoBoost, w tym 2.7 V6 w wersjach Sport i ST – dlatego większość Edge'ów z mocnym silnikiem w Polsce pochodzi właśnie z USA.",
     "silniki": [("2.0 EcoBoost", "ok. 245–250 KM", "3,1%"), ("2.7 V6 EcoBoost (Sport, ST)", "ok. 315–335 KM", "18,6%"), ("3.5 V6 (do 2018)", "ok. 280 KM", "18,6%")],
     "uwagi": "Najczęściej szukane są wersje ST (2019–2023) i Titanium z napędem AWD. Edge z silnikiem 2.0 ma niską akcyzę, co mocno obniża koszt sprowadzenia."},
    {"slug": "ford-explorer-z-usa", "nazwa": "Ford Explorer", "wzor": r"\bEXPLORER\b",
     "lead": "Ford Explorer to duży, 7-osobowy SUV. W Europie poprzednia generacja była tylko hybrydą plug-in (od 2024 r. pod tą nazwą jest tam inny, elektryczny model); z USA sprowadzisz go z benzynowym 2.3 EcoBoost, mocnym 3.0 V6 w wersji ST albo jako hybrydę 3.3.",
     "silniki": [("2.3 EcoBoost", "ok. 300 KM", "18,6%"), ("3.0 V6 EcoBoost (ST, Platinum)", "ok. 365–400 KM", "18,6%"), ("3.3 V6 Hybrid", "ok. 318 KM", "9,3%")],
     "uwagi": "Explorer od 2020 r. ma napęd na tył lub AWD i trzy rzędy siedzeń. Hybryda ma niższą akcyzę niż wersje benzynowe."},
    {"slug": "ford-escape-z-usa", "nazwa": "Ford Escape", "wzor": r"\bESCAPE\b",
     "lead": "Ford Escape to amerykański odpowiednik Kugi. Części i serwis są w Polsce łatwo dostępne, a wersje z silnikiem do 2,0 l mają niską akcyzę – to jeden z najtańszych w sprowadzeniu Fordów z USA.",
     "silniki": [("1.5 EcoBoost", "ok. 180 KM", "3,1%"), ("2.0 EcoBoost", "ok. 250 KM", "3,1%"), ("2.5 Hybrid", "ok. 200 KM", "9,3%")],
     "uwagi": "Escape to bliźniak Kugi od 2013 r., a od 2020 r. odpowiada Kudze III."},
    {"slug": "ford-mustang-z-usa", "nazwa": "Ford Mustang", "wzor": r"\bMUSTANG\b(?!.*MACH)",
     "lead": "Ford Mustang to najczęściej sprowadzane z USA auto sportowe. Na aukcjach jest bardzo dużo egzemplarzy, więc łatwo znaleźć konkretny kolor, skrzynię i wersję – EcoBoost albo GT z V8.",
     "silniki": [("2.3 EcoBoost (od 2015)", "ok. 310–315 KM", "18,6%"), ("5.0 V8 (GT, Dark Horse)", "ok. 435–500 KM", "18,6%"), ("3.7 V6 (2011–2014)", "ok. 305 KM", "18,6%")],
     "uwagi": "Oba silniki mają pojemność powyżej 2,0 l, więc akcyza wynosi 18,6%. Różnica w cenie na aukcji między EcoBoostem a GT bywa mniejsza niż w Polsce."},
    {"slug": "ford-mustang-mach-e-z-usa", "nazwa": "Ford Mustang Mach-E", "wzor": r"MACH",
     "lead": "Mustang Mach-E to elektryczny SUV Forda. Auta elektryczne nie płacą akcyzy, co mocno obniża koszt sprowadzenia.",
     "silniki": [("Bateria standardowa (SR)", "ok. 266–290 KM", "0%"), ("Bateria powiększona (ER)", "ok. 290–346 KM", "0%"), ("GT", "ok. 480 KM", "0%")],
     "uwagi": "Przed zakupem sprawdzamy, czy auto ma europejskie gniazdo ładowania albo co trzeba wymienić, żeby ładować je w Polsce."},
    {"slug": "ford-f-150-z-usa", "nazwa": "Ford F-150", "wzor": r"F-?150",
     "lead": "Ford F-150 to najpopularniejszy pickup w USA. W Polsce oficjalnie nie był sprzedawany, więc praktycznie każdy F-150 na naszych drogach przypłynął zza oceanu.",
     "silniki": [("2.7 V6 EcoBoost", "ok. 325 KM", "18,6%"), ("3.5 V6 EcoBoost", "ok. 400 KM", "18,6%"), ("5.0 V8", "ok. 400 KM", "18,6%"), ("3.5 PowerBoost Hybrid", "ok. 430 KM", "9,3%")],
     "uwagi": "Akcyza 18,6% dotyczy wersji z podwójną kabiną (SuperCrew, SuperCab), odprawianych jako osobowe. F-150 to duże auto – transport morski jest droższy niż dla osobówki, co uwzględnia nasz kalkulator (typ: pickup)."},
    {"slug": "ford-bronco-sport-z-usa", "nazwa": "Ford Bronco Sport", "wzor": r"BRONCO\s+SPORT",
     "lead": "Ford Bronco Sport to kompaktowy terenowy SUV, niedostępny w europejskich salonach. Ma silniki do 2,0 l, więc niską akcyzę.",
     "silniki": [("1.5 EcoBoost", "ok. 180 KM", "3,1%"), ("2.0 EcoBoost (Badlands)", "ok. 250 KM", "3,1%")],
     "uwagi": "Wszystkie wersje mają napęd 4x4. Badlands ma mocniejszy silnik i bardziej zaawansowany napęd."},
    {"slug": "ford-fusion-z-usa", "nazwa": "Ford Fusion", "wzor": r"\bFUSION\b",
     "lead": "Ford Fusion to amerykański odpowiednik Mondeo (produkowany do 2020 r.). Tani na aukcjach, a części są wspólne z Mondeo, więc naprawa w Polsce jest prosta.",
     "silniki": [("1.5 EcoBoost", "ok. 180 KM", "3,1%"), ("2.0 EcoBoost", "ok. 240–245 KM", "3,1%"), ("2.5", "ok. 175 KM", "18,6%"), ("2.7 V6 EcoBoost (Sport)", "ok. 325 KM", "18,6%"), ("2.0 Hybrid", "ok. 190 KM", "1,55%"), ("2.0 Energi (plug-in)", "ok. 190 KM", "0%")],
     "uwagi": "Fusion Hybrid ma akcyzę 1,55%, a hybryda plug-in Fusion Energi (2.0) jest z akcyzy zwolniona do końca 2029 r. Wersja Sport ma napęd AWD."},
]

# Dłuższe opisy modeli (generacje, wersje, na co uważać) – strony pod wyszukiwanie „<model> z usa”.
# Usterki opisane jako zgłaszane przez użytkowników, nie jako pewnik; przed licytacją sprawdzamy konkretne auto.
TEKSTY_MODELI = {
    "ford-edge-z-usa": """
<h2>Generacje Forda Edge</h2>
<p><b>I generacja (2007–2014)</b> – na rynek amerykański, głównie z silnikiem 3.5 V6. Po liftingu w 2011 r. pojawiły się 2.0 EcoBoost i 3.7 V6 w wersji Sport.
  Dziś to auta tanie na aukcjach, ale starsze i z wysoką akcyzą (poza 2.0).</p>
<p><b>II generacja (2015–2024)</b> – najczęściej sprowadzana. Ta sama karoseria była sprzedawana w Europie (z dieslem), więc blacharka, lampy
  i wiele części nadwozia są w Polsce łatwo dostępne. Silniki: 2.0 EcoBoost, 2.7 V6 EcoBoost (Sport, później ST) i do 2018 r. 3.5 V6.
  Lifting w 2019 r. przyniósł 8-biegową automatyczną skrzynię (wcześniej 6 biegów) i wersję ST, a od 2021 r. duży pionowy ekran multimediów.
  Produkcję w kanadyjskiej fabryce Oakville zakończono w 2024 r.</p>
<h2>Wersje wyposażenia</h2>
<ul>
  <li><b>SE</b> – podstawowa, zwykle 2.0 EcoBoost.</li>
  <li><b>SEL</b> – najpopularniejsza: lepsze multimedia, więcej systemów wspomagania.</li>
  <li><b>Titanium</b> – skórzana tapicerka, nagłośnienie Bang &amp; Olufsen (wcześniej Sony), większe felgi.</li>
  <li><b>ST-Line</b> – sportowy wygląd z silnikiem 2.0.</li>
  <li><b>Sport / ST</b> – 2.7 V6 EcoBoost, napęd AWD, sportowe zawieszenie (ST od 2019 r.).</li>
</ul>
<h2>Na co uważać</h2>
<ul>
  <li>W części silników 2.0 EcoBoost z lat ok. 2015–2019 zgłaszano przedostawanie się płynu chłodzącego do cylindrów – sprawdzamy historię i stan płynu.</li>
  <li>W wersjach AWD skrzynka rozdzielcza (PTU) nie lubi zaniedbanego oleju – przy zakupie zwracamy uwagę na wycieki i zapach przegrzanego oleju.</li>
  <li>2.7 V6 ma plastikową miskę olejową, przy której zdarzają się wycieki.</li>
  <li>W 3.5 V6 pompa wody jest wewnątrz silnika i napędzana łańcuchem rozrządu – jej wyciek może uszkodzić silnik, dlatego przy tym silniku sprawdzamy ją szczególnie.</li>
</ul>
<h2>Czy warto?</h2>
<p>Edge z USA to duży, wygodny SUV z mocnym benzynowym silnikiem, którego w Europie nie było. Najrozsądniejszy wybór to 2.0 EcoBoost z AWD
  (niska akcyza 3,1%). ST z 2.7 V6 daje dużo więcej mocy, ale akcyza 18,6% podnosi koszt o kilka tysięcy złotych.</p>
""",
    "ford-explorer-z-usa": """
<h2>Generacje Forda Explorera</h2>
<p><b>V generacja (2011–2019)</b> – napęd na przód lub AWD, 7 miejsc. Silniki: 3.5 V6, 3.5 V6 EcoBoost (Sport, Platinum), 2.0 EcoBoost (do 2016 r.,
  jedyny z niską akcyzą 3,1%) i od 2017 r. 2.3 EcoBoost.</p>
<p><b>VI generacja (od 2020 r.)</b> – nowa platforma z napędem na tył lub AWD i 10-biegową automatyczną skrzynią. Silniki: 2.3 EcoBoost,
  3.0 V6 EcoBoost (ST, Platinum, King Ranch) i 3.3 V6 Hybrid. Od 2025 r. zmodernizowane wnętrze z dużym ekranem.
  Produkowany w Chicago.</p>
<h2>Wersje wyposażenia</h2>
<ul>
  <li><b>XLT</b> – najczęstsza, dobrze wyposażona.</li>
  <li><b>Limited</b> – skóra, nagłośnienie B&amp;O, więcej systemów wspomagania.</li>
  <li><b>ST</b> – 3.0 V6 ok. 400 KM, sportowe zawieszenie i hamulce.</li>
  <li><b>Platinum, King Ranch</b> – najbogatsze, zwykle z 3.0 V6.</li>
  <li><b>Timberline</b> (od 2021 r.) – podniesiony, z osłonami podwozia, do lekkiego terenu.</li>
</ul>
<h2>Na co uważać</h2>
<ul>
  <li>Pierwsze roczniki VI generacji (2020–2021) miały sporo akcji serwisowych – sprawdzamy, czy zostały wykonane.</li>
  <li>W 3.5 V6 (V generacja) pompa wody jest wewnątrz silnika – jej wyciek może uszkodzić silnik.</li>
  <li>To duże i ciężkie auto: transport i części kosztują więcej niż przy mniejszych SUV-ach.</li>
</ul>
<h2>Czy warto?</h2>
<p>Explorer to jeden z niewielu 7-osobowych SUV-ów z mocnym benzynowym silnikiem w rozsądnej cenie. Najtańszy w podatkach jest Hybrid (akcyza 9,3%),
  najwięcej frajdy daje ST. Wersje 2.3 i 3.0 płacą akcyzę 18,6%.</p>
""",
    "ford-escape-z-usa": """
<h2>Generacje Forda Escape</h2>
<p><b>III generacja (2013–2019)</b> – bliźniak Kugi II. Silniki: 1.6 EcoBoost (2013–2016), 1.5 EcoBoost (2017–2019), 2.0 EcoBoost (ok. 240–245 KM)
  i wolnossący 2.5 (ok. 168 KM). Uwaga: 2.5 ma ponad 2,0 l, więc akcyzę 18,6% – zwykle nie opłaca się go sprowadzać.</p>
<p><b>IV generacja (od 2020 r.)</b> – bliźniak Kugi III, produkowany w Louisville w USA. Silniki: 1.5 EcoBoost (trzy cylindry), 2.0 EcoBoost (ok. 250 KM,
  tylko AWD), 2.5 Hybrid i 2.5 hybryda plug-in. Benzynowe wersje mają 8-biegowy automat. Od 2023 r. odświeżony wygląd i wersja ST-Line.</p>
<h2>Wersje wyposażenia</h2>
<ul>
  <li><b>S, SE</b> – podstawowe, zwykle 1.5 EcoBoost.</li>
  <li><b>SEL</b> – lepiej wyposażona, często z AWD.</li>
  <li><b>Titanium</b> (do 2022 r.) – najbogatsza, często z 2.0 EcoBoost.</li>
  <li><b>ST-Line, Platinum</b> (od 2023 r.) – sportowy wygląd albo najbogatsze wyposażenie.</li>
</ul>
<h2>Na co uważać</h2>
<ul>
  <li>W części silników 1.5 i 2.0 EcoBoost z lat ok. 2017–2019 zgłaszano przedostawanie się płynu chłodzącego do cylindrów – sprawdzamy historię auta.</li>
  <li>1.6 EcoBoost z pierwszych roczników III generacji był objęty akcją serwisową związaną z przegrzewaniem – sprawdzamy, czy ją wykonano.</li>
  <li>Hybryda i plug-in mają silnik 2.5, więc akcyzę 9,3%, a nie najniższą stawkę.</li>
</ul>
<h2>Czy warto?</h2>
<p>Escape to jeden z najtańszych Fordów do sprowadzenia: silniki 1.5 i 2.0 płacą tylko 3,1% akcyzy, a części są wspólne z Kugą, więc naprawa i serwis
  w Polsce są proste. 2.0 EcoBoost z AWD jest mocniejszy od większości Kug sprzedawanych w Europie.</p>
""",
}
# Opisy i pytania pozostałych modeli (Mustang, F-150, Bronco Sport, Fusion, Mach-E) oraz pytania do Edge/Explorera/Escape:
# zrodla/teksty_modeli.json (napisane i sprawdzone 2026-12-14; klucze = slug modelu, edge_faq/explorer_faq/escape_faq).
_TEKSTY_JSON = json.loads((ZRODLA / "teksty_modeli.json").read_text(encoding="utf-8")) if (ZRODLA / "teksty_modeli.json").exists() else {}
for _m in MODELE:
    _j = _TEKSTY_JSON.get(_m["slug"]) or {}
    _m["tekst"] = TEKSTY_MODELI.get(_m["slug"]) or _j.get("tekst", "")
    _m["faq"] = _j.get("faq") or _TEKSTY_JSON.get(_m["slug"].split("-")[1] + "_faq") or []


BIERNIK = {"Ford Edge": "Forda Edge", "Ford Explorer": "Forda Explorera", "Ford Escape": "Forda Escape", "Ford Mustang": "Forda Mustanga",
           "Ford Mustang Mach-E": "Forda Mustanga Mach-E", "Ford F-150": "Forda F-150", "Ford Bronco Sport": "Forda Bronco Sport", "Ford Fusion": "Forda Fusion"}


def model_auta(a):
    return next((m for m in MODELE if re.search(m["wzor"], a["nazwa"].upper())), None)


# ---------- FAQ ----------
FAQ = [
    ("Ile trwa sprowadzenie auta z USA?",
     "<p>Zwykle 6–10 tygodni od licytacji: 1–3 tygodnie transportu do portu w USA, 4–6 tygodni statkiem do Europy i kilka dni na odprawę. Przy każdym aucie w transporcie podajemy, gdzie teraz jest i kiedy będzie w Polsce.</p>"),
    ("Co zawiera cena auta na stronie?",
     "<p>Cena jest brutto (faktura VAT 23% albo umowa kupna-sprzedaży – podajemy przy każdym aucie) i zawiera wszystkie opłaty: zakup w USA, transport, cło, akcyzę i VAT. Przy części aut podajemy dwie ceny: <b>do naprawy</b> (auto odprawione, w stanie z aukcji) i <b>na gotowo</b> (po naprawie, gotowe do rejestracji).</p>"),
    ("Czy mogę zarezerwować auto, które jeszcze płynie?",
     "<p>Tak. Auto w transporcie rezerwujemy po wpłacie zaliczki – szczegóły ustalamy telefonicznie i potwierdzamy na piśmie. Auto z rezerwacją ma na stronie oznaczenie „Rezerwacja”.</p>"),
    ("Czy wystawiacie fakturę VAT?",
     "<p>Tak, jesteśmy spółką (Fordy z USA sp. z o.o.). Większość aut sprzedajemy na fakturę VAT 23% – firma może odliczyć VAT. Część aut, np. Tesle, sprzedajemy na umowę kupna-sprzedaży – przy każdym aucie piszemy, jak jest sprzedawane.</p>"),
    ("Jak wygląda import auta na zamówienie?",
     "<p>Ustalamy model, wersję i budżet, wyszukujemy auta na aukcjach Copart i IAAI i przed licytacją podajemy pełny koszt z dostawą. Licytujemy przez licencjonowane konto dilera w USA. Po wygranej zajmujemy się transportem, odprawą i – na życzenie – naprawą.</p>"),
    ("Ile kosztuje sprowadzenie auta z USA?",
     "<p>Do ceny auta dochodzą opłaty aukcyjne, transport do Polski, cło 10% i VAT 21% przy odprawie w Holandii (Rotterdam) oraz akcyza w Polsce (3,1% dla silników do 2,0 l, 18,6% powyżej). Policz to sam w naszym <a href=\"{baza}kalkulator-importu-z-usa/\">kalkulatorze importu</a>.</p>"),
    ("Czy auto z USA można zarejestrować w Polsce?",
     "<p>Tak. Do rejestracji potrzebne są przetłumaczone dokumenty z USA, dowód odprawy i opłacenia akcyzy, badanie techniczne i ubezpieczenie OC. Nie da się zarejestrować auta z tytułem „junk”, „parts only” ani „certificate of destruction”. Auta „na gotowo” oddajemy z kompletem dokumentów.</p>"),
    ("Czy można obejrzeć auto na miejscu?",
     "<p>Tak – auta, które są już w Polsce, możesz obejrzeć u nas po wcześniejszym umówieniu się telefonicznie. Auta w drodze pokazujemy na zdjęciach z aukcji, z odbioru i z załadunku do kontenera.</p>"),
    ("Czy pomagacie w leasingu lub kredycie?",
     "<p>Tak, zostaw numer w formularzu „Finansowanie” – przygotujemy propozycję leasingu albo kredytu na wybrane auto.</p>"),
]


# ---------- szablony ----------
IKONA_TEL = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.6a1 1 0 0 1-.25 1z"/></svg>'
IKONA_CZAT = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2a10 10 0 0 0-8.7 14.9L2 22l5.3-1.3A10 10 0 1 0 12 2zm0 18a8 8 0 0 1-4.1-1.1l-.3-.2-3.1.8.8-3-.2-.3A8 8 0 1 1 12 20z"/></svg>'
SYLWETKA = """<svg viewBox="0 0 200 92" aria-hidden="true"><ellipse cx="102" cy="80" rx="92" ry="5" fill="currentColor" opacity=".12"/>
<path d="M8 64 L10 50 Q12 43 24 41 L50 37 L70 19 Q75 14 84 14 L148 14 Q158 14 164 21 L180 38 Q193 40 195 49 L195 64 Q195 68 190 68 L12 68 Q8 68 8 64 Z" fill="#8a9099" stroke="rgba(127,135,150,.55)"/>
<path d="M57 37 L75 21 L110 21 L110 37 Z M116 21 L146 21 Q154 21 158 27 L166 37 L116 37 Z" fill="#9fb3c8" opacity=".75"/>
<circle cx="48" cy="66" r="14" fill="#15181d"/><circle cx="48" cy="66" r="6" fill="#9aa1ab"/><circle cx="160" cy="66" r="14" fill="#15181d"/><circle cx="160" cy="66" r="6" fill="#9aa1ab"/></svg>"""


def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def sprzedawca():
    return {"@type": "AutoDealer", **({"@id": ADRES + "/#firma"} if ADRES else {}), "name": "Fordy z USA", "legalName": FIRMA["nazwa"], "telephone": FIRMA["tel"], "email": FIRMA["email"],
            "address": {"@type": "PostalAddress", "streetAddress": "Ośno 48F", "postalCode": "87-700", "addressLocality": "Aleksandrów Kujawski", "addressCountry": "PL"},
            "openingHoursSpecification": [
                {"@type": "OpeningHoursSpecification", "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"], "opens": "09:00", "closes": "17:00"},
                {"@type": "OpeningHoursSpecification", "dayOfWeek": "Saturday", "opens": "10:00", "closes": "13:00"}],
            "areaServed": "PL", "taxID": FIRMA["nip"].replace("-", ""), "sameAs": [FIRMA["fb"]], **({"url": ADRES + "/"} if ADRES else {})}


DOMYSLNY_OBRAZ = None  # pierwsze zdjęcie z oferty – podgląd linku dla stron bez własnego zdjęcia (ustawiane w main)


def strona(sciezka, tytul, opis, tresc, baza, aktywny=None, obraz=None, dane=(), skrypty=(), typ="website", wa_tekst="", indeksuj=True):
    """Cała strona: sciezka np. "auto/ford-edge-2019-ab12cd/" (względem głównej), baza = "../.." do zasobów."""
    kanon = f'<link rel="canonical" href="{ADRES}/{sciezka}">\n<meta property="og:url" content="{ADRES}/{sciezka}">' if ADRES and indeksuj else ""
    obraz = DOMYSLNY_OBRAZ if obraz is None else obraz
    og_img = (f'<meta property="og:image" content="{obraz if str(obraz).startswith("http") else ADRES + "/" + obraz}">\n<meta name="twitter:card" content="summary_large_image">' if ADRES and obraz
              else '<meta name="twitter:card" content="summary">')
    menu = [("", "Oferta"), ("kalkulator-importu-z-usa/", "Kalkulator"), ("#zamowienie", "Na zamówienie"),
            ("#finansowanie", "Leasing"), ("#faq", "Pytania"), ("o-nas/", "O nas"), ("#kontakt", "Kontakt")]
    biezaca = ' aria-current="page"'
    linki = "".join(f'<a href="{baza + h if h else baza or "./"}"{biezaca if h == aktywny else ""}>{n}</a>' for h, n in menu)
    return f"""<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(tytul)}</title>
<meta name="description" content="{e(skroc(opis))}">
{"" if INDEKSUJ and indeksuj else '<meta name="robots" content="noindex">'}
<meta property="og:type" content="{typ}">
<meta property="og:locale" content="pl_PL">
<meta property="og:site_name" content="Fordy z USA">
<meta property="og:title" content="{e(tytul)}">
<meta property="og:description" content="{e(skroc(opis, 200))}">
{kanon}
{og_img}
<meta name="theme-color" content="#0f1d33">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%230f1d33'/%3E%3Cpath d='M9 5h15v5H15v3.5h8v5h-8V23H9z' fill='%23fff'/%3E%3Crect x='6' y='25.5' width='20' height='3' rx='1.5' fill='%23e03a3e'/%3E%3C/svg%3E">
<link rel="preload" href="{baza}fonty/barlow-condensed-700-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{baza}fonty/barlow-400-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{baza}styl.css">
{"".join(ld(d) for d in dane)}
<script data-goatcounter="https://licznik.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</head>
<body>
<a class="skip" href="#tresc">Przejdź do treści</a>
<header class="naglowek"><div class="wrap">
  <a class="brand" href="{baza or './'}">Fordy z USA<small>Import aut z USA – Aleksandrów Kujawski</small></a>
  <button type="button" class="menu-przycisk" aria-expanded="false" aria-controls="menu" aria-label="Menu"><span aria-hidden="true">☰</span></button>
  <nav class="menu" id="menu" aria-label="Menu">{linki}</nav>
  <a class="btn btn-primary tel" href="tel:{FIRMA['tel']}">{IKONA_TEL}{FIRMA['tel_ladny']}</a>
</div></header>
{tresc}
{kontakt(baza)}
<div class="pasek-tel"><a class="btn btn-primary" href="tel:{FIRMA['tel']}" style="background:var(--band-ink);color:var(--band)">{IKONA_TEL}Zadzwoń</a><a class="btn btn-wa" href="{FIRMA['whatsapp']}{'?text=' + urllib.request.quote(wa_tekst) if wa_tekst else ''}" target="_blank" rel="noopener">{IKONA_CZAT}WhatsApp</a></div>
{"".join(f'<script src="{baza}{s}"></script>' for s in skrypty)}
<script src="{baza}strona.js"></script>
</body>
</html>
"""


def formularz(typ, baza, przycisk, pola="", auto_id=None, dzieki=None, imie=True, id_=None):
    return f"""<form class="formularz" method="post" data-typ="{typ}"{f' data-auto="{auto_id}"' if auto_id else ''}{f' data-dzieki="{e(dzieki)}"' if dzieki else ''}{f' id="{id_}"' if id_ else ''}>
  <fieldset class="f-pola" disabled><div class="pola">{'<label>Imię<input name="imie" autocomplete="given-name" maxlength="80"></label>' if imie else ''}
    <label>Telefon *<input name="telefon" type="tel" autocomplete="tel" required inputmode="tel" maxlength="30"></label></div>
  {pola}
  <label class="pulapka" aria-hidden="true">Strona www<input name="www" tabindex="-1" autocomplete="off"></label>
  <button class="btn btn-primary" type="submit">{przycisk}</button></fieldset>
  <noscript><p class="wynik">Formularz działa z włączonym JavaScriptem – zadzwoń: {FIRMA['tel_ladny']}.</p></noscript>
  <p class="wynik" role="status"></p>
  <p class="zgoda">Numer wykorzystamy tylko, żeby odpowiedzieć na to zapytanie. <a href="{baza}polityka-prywatnosci/">Polityka prywatności</a>.</p>
</form>"""


def kontakt(baza):
    return f"""<div class="band contact" id="kontakt"><div class="wrap">
  <div>
    <h2>Zapytaj o auto</h2>
    <a class="phone" href="tel:{FIRMA['tel']}">{FIRMA['tel_ladny']}</a>
    <div class="actions"><a class="btn btn-wa" href="{FIRMA['whatsapp']}" target="_blank" rel="noopener">{IKONA_CZAT}WhatsApp</a>
      <a class="btn btn-ghost" href="{FIRMA['messenger']}" target="_blank" rel="noopener">Messenger</a>
      <a class="btn btn-ghost" href="{FIRMA['fb']}" target="_blank" rel="noopener">Facebook</a></div>
    <address><b>{FIRMA['nazwa']}</b><br><a href="{MAPA}" target="_blank" rel="noopener">{FIRMA['adres']}</a><br><a href="mailto:{FIRMA['email']}">{FIRMA['email']}</a><br>Otwarte: {FIRMA['godziny']} (oglądanie aut po umówieniu)<br>NIP {FIRMA['nip']} · KRS {FIRMA['krs']} · REGON {FIRMA['regon']}</address>
  </div>
  <div>
    <h3 style="font-size:1.5rem;text-transform:uppercase;margin-bottom:8px">Oddzwonimy</h3>
    <p style="margin:0 0 10px">W godzinach otwarcia zwykle jeszcze tego samego dnia.</p>
    {formularz("oddzwon", baza, "Proszę o telefon", '<label>Kiedy najlepiej?<select data-tresc="Kiedy dzwonić"><option>jak najszybciej</option><option>9–12</option><option>12–15</option><option>15–18</option><option>po 18</option></select></label>')}
  </div>
</div>
<footer class="wrap stopka"><nav class="stopka-kol" aria-label="Modele"><b>Fordy z USA</b><ul class="stopka-modele">{"".join(f'<li><a href="{baza}{m["slug"]}/">{m["nazwa"]} z USA</a></li>' for m in MODELE)}</ul></nav>
  <nav class="stopka-kol" aria-label="Firma"><b>Firma</b><ul><li><a href="{baza}kalkulator-importu-z-usa/">Kalkulator importu</a></li><li><a href="{baza}o-nas/">O nas</a></li><li><a href="{baza}polityka-prywatnosci/">Polityka prywatności</a></li></ul></nav>
  <p class="stopka-prawa">© {datetime.date.today().year} {FIRMA['nazwa']}</p></footer></div>"""


def ceny(a, duze=False):
    if a["rezerwacja"]:
        return '<div class="cena-tel">Zarezerwowane</div>'
    if not a["cena"] and not a["do_naprawy"]:
        # bez ceny: zamiast szarego „Cena na telefon” wezwanie do pytania (link obok, nie w linku karty)
        wa = urllib.request.quote(f"Dzień dobry, pytam o cenę: {a['nazwa']} {a['rok']} {ADRES}/auto/{a['slug']}/")
        wiersze = f'<div class="cena"><span>Cena</span><a class="cena-pyt" href="{FIRMA["whatsapp"]}?text={wa}" target="_blank" rel="noopener">Zapytaj o cenę →<span class="sr"> {e(a["nazwa"])} {a["rok"]}</span></a></div>'
    else:
        wiersze = ""
    if a["do_naprawy"]:
        wiersze += f'<div class="cena drugi"><span>Do naprawy</span><b>{zl(a["do_naprawy"])}</b></div>'
    if a["cena"]:
        wiersze += f'<div class="cena"><span>Na gotowo</span><b>{zl(a["cena"])}</b></div>'
    roznica = f' · na gotowo = +{zl(a["cena"] - a["do_naprawy"])}: naprawa i przygotowanie do rejestracji' if duze and a["cena"] and a["do_naprawy"] else ""
    return f'<div class="ceny">{wiersze}<small>brutto, {"umowa kupna-sprzedaży" if a["ks"] else "faktura VAT 23%"}{roznica}</small></div>'


def chipy(a):
    c = f'<span class="chip s-{a["status"]}">{CHIP_ETAPU.get(a["etap"], STATUSY[a["status"]][1])}</span>'
    if a["rezerwacja"]:
        c += '<span class="chip s-rezerwacja">Rezerwacja</span>'
    return f'<div class="chipy">{c}</div>'


def wiersz(t, v):
    return f"<dt>{t}</dt><dd>{e(v)}</dd>" if v else ""


def karta(a, baza, od_razu=False):
    link = f"{baza}auto/{a['slug']}/"
    km = f", {a['przebieg']} tys. km" if a["przebieg"] else ""
    # auto z USA już w Polsce: krótko, co jest w cenie (jak w co_zawiera_cena; serwis tylko przy Fordach na gotowo, jak pakiet_na_gotowo)
    w_cenie = ("cło, akcyza, VAT, serwis" if a["cena"] and a["nazwa"].upper().startswith("FORD") else "cło, akcyza i VAT") \
        if a["usa"] and a["status"] in ("na-miejscu", "przygotowanie") else ""
    if a["zdjecia"]:
        z = a["zdjecia"][0]
        mini = z["plik"].replace(".jpg", "-m.jpg")
        foto = f'<img src="{baza}zdjecia/{mini}" alt="{e(a["nazwa"])} {a["rok"]}{km}{" z USA" if a["usa"] else ""}" {"" if od_razu else 'loading="lazy" '}width="{z['mw']}" height="{z['mh']}">'
        foto += f'<span class="n">{len(a["zdjecia"])} zdjęć</span>' if len(a["zdjecia"]) > 1 else ""
        foto += '<span class="z-aukcji">Zdjęcie z aukcji</span>' if z["grupa"] == "aukcja" else ""
    else:
        foto = SYLWETKA + '<span class="note">Zdjęcia wkrótce</span>'
    na_miejscu = a["status"] == "na-miejscu" and not a["rezerwacja"]
    umow = (f'<a class="btn btn-line" href="{FIRMA["whatsapp"]}?text={urllib.request.quote(f"Dzień dobry, chcę umówić oglądanie / jazdę próbną: {a["nazwa"]} {a["rok"]}{km} {ADRES}/auto/{a["slug"]}/")}" target="_blank" rel="noopener">'
            f'Umów oglądanie<span class="sr">: {e(a["nazwa"])} {a["rok"]}{km}</span></a>') if na_miejscu else ""
    nr = NR_ETAPU.get(a["etap"], 0)
    postep = "" if a["status"] == "sprzedane" or not a["usa"] else ('<div class="postep" aria-hidden="true">'
              + "".join(f'<span{" class=z" if i <= nr else ""}></span>' for i in range(len(ETAPY))) + "</div>")
    return f"""<article class="car" data-status="{a['status']}" data-etap="{nr}">
  <div class="photo">{foto}{chipy(a)}{postep}</div>
  <div class="car-body">
    <div><h3><a href="{link}">{e(a['nazwa'])}<span class="sr"> {a['rok']}{km}</span></a></h3><div class="spec">{" · ".join(x for x in [a['rok'], f"{a['przebieg']} tys. km" if a['przebieg'] else "", a['spec'].get('silnik', ''), "4x4" if "4x4" in a['spec'].get('naped', '') else ""] if x)}</div></div>
    <dl>{wiersz("Gdzie jest", a["gdzie"].split(" (statek ")[0])}{wiersz("Obejrzysz", OGLADANIE) if na_miejscu else ""}{wiersz("W Polsce", "ok. " + data_pl(a["w_polsce"]) if a["w_polsce"] else "")}{wiersz("Uszkodzenie", a["uszkodzenie"])}{wiersz("Stan", a["stan"])}{wiersz("W cenie", w_cenie)}</dl>
    {ceny(a) if a["status"] != "sprzedane" else '<div class="cena-tel">Sprzedane – sprowadzimy podobne</div>'}
    <div class="actions">{umow}<a class="btn btn-wa" href="{FIRMA['whatsapp']}?text={urllib.request.quote(f"Dzień dobry, pytam o {a['nazwa']} {a['rok']}{km} {ADRES}/auto/{a['slug']}/")}" target="_blank" rel="noopener">{IKONA_CZAT}Zapytaj o to auto<span class="sr">: {e(a['nazwa'])} {a['rok']}{km}</span></a></div>
  </div>
</article>"""


# ---------- okazje z licytacji: w HTML (Google je widzi), z licytacje.js robionego codziennie przez serwer kalkulatora ----------
DNI = ["pon.", "wt.", "śr.", "czw.", "pt.", "sob.", "niedz."]
MIES = "sty lut mar kwi maj cze lip sie wrz paź lis gru".split()


def wczytaj_licytacje():
    plik = TU / "licytacje.js"
    if not plik.exists():
        return []
    tekst = plik.read_text(encoding="utf-8")
    m = re.search(r"=\s*(\[.*\])\s*;", tekst, re.S)
    dzis = datetime.date.today().isoformat()
    lista = [l for l in json.loads(m.group(1)) if not l.get("licytacja") or l["licytacja"] >= dzis] if m else []
    stan = re.search(r"\((\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})\)", tekst)  # kiedy pobrano oferty (nagłówek pliku, czas polski)
    for l in lista:
        l["_stan"] = (stan.group(2) if stan.group(1) == dzis else f"{stan.group(1)[8:10]}.{stan.group(1)[5:7]} {stan.group(2)}") if stan else ""
    return sorted(lista, key=lambda l: (l.get("marka") != "Ford", l.get("licytacja") or "9999"))  # najpierw Fordy


def karta_licytacji(l, baza):
    nazwa = f"{l.get('marka', '')} {l.get('model', '')}".strip()
    d = datetime.date.fromisoformat(l["licytacja"]) if l.get("licytacja") else None
    kiedy = f"{DNI[d.weekday()]} {d.day} {MIES[d.month - 1]}" if d else ""
    spec = " · ".join(x for x in [l.get("rok", ""), " ".join(x for x in [l.get("silnik", ""), f"{l['moc']} KM" if l.get("moc") else ""] if x), l.get("naped", "")] if x)
    km = f"{l['przebieg']} tys. km" if l.get("przebieg") else ""
    termin = ""  # dokładny termin (czas polski) + odliczanie w strona.js
    if l.get("koniec"):
        try:
            from zoneinfo import ZoneInfo
            t = datetime.datetime.fromisoformat(l["koniec"].replace("Z", "+00:00")).astimezone(ZoneInfo("Europe/Warsaw"))
            termin = (f'<dt>Licytacja</dt><dd><time datetime="{e(l["koniec"])}">{DNI[t.weekday()]} {t.day} {MIES[t.month - 1]}, {t:%H:%M}</time>'
                      f'<span class="odliczanie" data-koniec="{e(l["koniec"])}"></span></dd>')
        except ValueError:
            pass
    if l.get("oferta"):
        teraz = (f'<div class="cena drugi"><span>Aktualna oferta {l["oferta"]:,} $'.replace(",", " ")
                 + (f'<br><small>stan z godz. {e(l["_stan"])}</small>' if l.get("_stan") else "") + "</span>"
                 + (f'<b>{zl(l["cena_teraz"])}</b>' if l.get("cena_teraz") else "") + "</div>")
    elif "oferta" in l:
        teraz = '<div class="cena drugi"><span>Aktualna oferta</span><b>brak ofert</b></div>'
    else:
        teraz = ""
    opis = ", ".join(x for x in [" ".join(x for x in [nazwa, l.get("wersja", ""), str(l.get("rok", ""))] if x), km, l.get("lokalizacja", ""), f"licytacja {kiedy}" if kiedy else ""] if x)
    wa = urllib.request.quote(f"Dzień dobry, pytam o okazję z licytacji: {opis}")
    klasa = ' class="iaai"' if "vis.iaai.com" in (l.get("zdjecie") or "") else ""  # pasek z numerem auta na dole zdjęć IAAI: ucinany w CSS
    foto = (f'<img{klasa} src="{e(l["zdjecie"])}" alt="{e(" ".join(x for x in [nazwa, l.get("wersja", ""), str(l.get("rok", "")), km] if x))} na aukcji w USA" loading="lazy" referrerpolicy="no-referrer" '
            f'onerror="this.replaceWith(Object.assign(document.createElement(\'span\'),{{className:\'note\',textContent:\'Zdjęcia wyślemy na WhatsApp\'}}))">') if l.get("zdjecie") else '<span class="note">Zdjęcia wyślemy na WhatsApp</span>'
    zdj = [u for u in l.get("zdjecia") or [] if isinstance(u, str)][:10]
    if l.get("zdjecie") and len(zdj) > 1:  # galeria z aukcji: strzałki, licznik i powiększenie (strona.js)
        foto = (foto.replace("<img ", f'<img data-zdjecia="{e(json.dumps(zdj))}" ', 1)
                + f'<button type="button" class="strz poprz" aria-label="Poprzednie zdjęcie">‹</button><button type="button" class="strz nast" aria-label="Następne zdjęcie">›</button><span class="n">1 / {len(zdj)}</span>')
    return f"""<article class="car" data-licytacja="{e(l.get('licytacja', ''))}">
  <div class="photo">{foto}<div class="chipy"><span class="chip s-licytacja">Licytacja{(' · ' + kiedy) if kiedy else ''}</span></div></div>
  <div class="car-body">
    <div><h3>{e(" ".join(x for x in [nazwa, l.get('wersja', '')] if x))}</h3><div class="spec">{e(spec)}</div></div>
    <dl>{termin}{wiersz("Przebieg", km)}{wiersz("Uszkodzenie", l.get("uszkodzenie"))}{wiersz("Stan", l.get("stan"))}{wiersz("Lokalizacja", l.get("lokalizacja"))}</dl>
    {f'<div class="ceny"><div class="cena"><span>Szacunkowo</span><b>{e(l["cena"])}</b></div>{teraz}<small>pod domem: z akcyzą, wszystkimi opłatami i naszą prowizją, bez naprawy</small></div>' if l.get("cena") else (f'<div class="ceny">{teraz}</div>' if teraz else '<div class="cena-tel">Cena po wycenie</div>')}
    <div class="actions"><a class="btn btn-line" href="{baza}kalkulator-importu-z-usa/{('#okazja=' + l['kalk']['h'][0]) if (l.get('kalk') or {}).get('h') else ''}">Policz koszt</a><a class="btn btn-wa" href="{FIRMA['whatsapp']}?text={wa}" target="_blank" rel="noopener">{IKONA_CZAT}Zapytaj</a></div>
  </div>
</article>"""


def co_zawiera_cena(tylko_gotowe=False):
    """Dwie ramki: do naprawy i na gotowo. Przy aucie bez ceny „do naprawy” tylko „na gotowo” (z pełną listą)."""
    baza_ceny = ("<li>auto kupione w USA i przywiezione do Polski</li><li>cło, akcyza i VAT zapłacone, auto odprawione</li>"
                 "<li>dokumenty z USA</li>")
    do_naprawy = ('<div class="ramka"><h3>Do naprawy</h3><ul class="lista-ok">' + baza_ceny
                  + "<li>stan jak na zdjęciach z aukcji – naprawiasz sam albo zlecasz nam</li></ul></div>")
    na_gotowo = ('<div class="ramka"><h3>Na gotowo</h3><ul class="lista-ok">'
                 + (baza_ceny if tylko_gotowe else "<li>wszystko z ceny „do naprawy”</li>")
                 + "<li>naprawa blacharsko-lakiernicza i wymiana uszkodzonych części</li>"
                   "<li>modyfikacje pod Europę i pełny serwis eksploatacyjny</li>"
                   "<li>przetłumaczone dokumenty i badanie techniczne</li><li>auto gotowe do rejestracji i jazdy</li></ul></div>")
    return f'<div class="dwie">{"" if tylko_gotowe else do_naprawy}{na_gotowo}</div>'


# Pakiet przy cenie „na gotowo” – jak w postach z realizacji (Edge ST-Line 2023, 2026-12); ostatnia ramka: opieka nad klientem.
PAKIET = [
    ("Modyfikacje i dostosowanie do Europy", ["spolszczenie radia i licznika", "odblokowanie wszystkich pasm radiowych",
     "dołożenie tylnego światła przeciwmgielnego", "zakodowanie drugiego kluczyka",
     "tarcza prędkościomierza tylko w km/h", "odczyt kodu do zamka szyfrowego w drzwiach"]),
    ("Serwis eksploatacyjny", ["wymiana oleju w silniku, skrzyni biegów i tylnym moście", "nowe filtry: oleju, powietrza i kabinowy",
     "serwis klimatyzacji", "kompleksowy serwis układu hamulcowego"]),
    ("Zaopiekujemy się Tobą", ["przed wydaniem sprawdzamy auto komputerem diagnostycznym i jedziemy nim próbnie",
     "oddajemy auto wypolerowane, z wyczyszczonym wnętrzem", "przy odbiorze pokazujemy, jak obsługiwać auto i ustawić je pod siebie",
     "po zakupie jesteśmy pod telefonem – doradzimy w sprawie serwisu i części"]),
]


def pakiet_na_gotowo(a):
    awd = "4x4" in (a["spec"].get("naped") or "") or not a["spec"].get("naped")
    return ('<section><div class="sec-head"><h2>W cenie na gotowo: modyfikacje i serwis</h2>'
            "<p>Auto odbierasz gotowe do jazdy w Polsce – bez dokładania pieniędzy na start.</p></div><div class=\"dwie\">"
            + "".join(f'<div class="ramka"><h3>{t}</h3><ul class="lista-ok">{"".join(f"<li>{x if awd else x.replace(', skrzyni biegów i tylnym moście', ' i skrzyni biegów')}</li>" for x in lista)}</ul></div>' for t, lista in PAKIET)
            + "</div></section>")


def faq_html(baza, lista=FAQ):
    return '<div class="faq">' + "".join(f"<details><summary>{e(p)}</summary><div>{o.format(baza=baza)}</div></details>" for p, o in lista) + "</div>"


def faq_ld(lista=FAQ):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": p, "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", o.format(baza=""))}} for p, o in lista]}


def sekcja_zamowienia(baza):
    return f"""<section id="zamowienie">
  <div class="sec-head"><h2>Import na zamówienie</h2><p>Nie ma tu auta dla Ciebie? Znajdziemy je na aukcji w USA.</p></div>
  <ol class="steps">
    <li><h3>Wybór auta</h3><p>Ustalamy model, wersję i budżet. Wyszukujemy pasujące auta na aukcjach Copart i IAAI.</p></li>
    <li><h3>Wycena i licytacja</h3><p>Przed licytacją dostajesz pełny koszt z cłem, akcyzą, VAT i transportem. Licytujemy przez licencjonowane konto dilera w USA.</p></li>
    <li><h3>Transport</h3><p>Auto jedzie do portu w USA i płynie kontenerem do Europy. Na bieżąco wiesz, gdzie jest.</p></li>
    <li><h3>Odprawa i odbiór</h3><p>Zajmujemy się odprawą celną. Na życzenie naprawiamy, serwisujemy i przygotowujemy auto do rejestracji.</p></li>
  </ol>
  <div class="ramka" style="margin-top:24px">
    <div class="zakladki" role="tablist">
      <button type="button" role="tab" id="t-szukam" aria-selected="true" aria-controls="f-szukam">Szukam auta</button>
      <button type="button" role="tab" id="t-aukcja" aria-selected="false" aria-controls="f-aukcja">Mam link do aukcji</button></div>
    <div id="f-szukam" role="tabpanel" aria-labelledby="t-szukam">{formularz("szukam", baza, "Wyślij – oddzwonimy z propozycjami",
        '<label>Jakiego auta szukasz?<textarea data-tresc="" maxlength="1500" placeholder="Model, wersja, silnik, kolor, wyposażenie…"></textarea></label>'
        '<div class="pola"><label>Budżet (zł)<input data-tresc="Budżet" inputmode="numeric" maxlength="40" placeholder="np. 70 000"></label>'
        '<label>Roczniki<input data-tresc="Roczniki" maxlength="40" placeholder="np. 2020–2023"></label></div>'
        '<div class="pola"><label>Stan auta<select data-tresc="Stan"><option value="">wybierz</option><option>na gotowo – naprawione, gotowe do rejestracji</option>'
        '<option>do naprawy – naprawię sam</option><option>obojętnie, liczy się cena</option></select></label>'
        '<label>Kiedy potrzebujesz auta?<select data-tresc="Kiedy"><option value="">wybierz</option><option>jak najszybciej</option>'
        '<option>w ciągu 1–2 miesięcy</option><option>w ciągu 3 miesięcy</option><option>na razie się rozglądam</option></select></label></div>')}</div>
    <div id="f-aukcja" role="tabpanel" aria-labelledby="t-aukcja">{formularz("aukcja", baza, "Wyślij – wycenimy to auto",
        '<label>Link do auta na Copart lub IAAI *<input type="text" inputmode="url" required data-link data-tresc="" placeholder="https://www.copart.com/lot/…"></label>'
        '<label>Uwagi<textarea data-tresc="Uwagi" maxlength="1000" placeholder="np. maksymalny budżet"></textarea></label>',
        dzieki="Dziękujemy! Policzymy pełny koszt tego auta i oddzwonimy.")}</div>
  </div>
</section>"""


def sekcja_finansowania(baza):
    return f"""<section id="finansowanie"><div class="dwie">
  <div class="fin-opis"><div class="sec-head"><h2>Leasing i kredyt</h2></div>
    <p class="tekst">Nie musisz płacić całej kwoty od razu. Zostaw numer – przygotujemy propozycję finansowania na wybrane auto.</p>
    <ul class="lista-ok"><li>Leasing dla firm, kredyt dla osób prywatnych</li><li>Na auto z naszej oferty albo sprowadzane na zamówienie</li>
      <li>Przy autach na fakturę VAT 23% firma może odliczyć VAT</li><li>Oddzwonimy – w godzinach otwarcia zwykle tego samego dnia</li></ul></div>
  <div class="ramka">{formularz("finansowanie", baza, "Zapytaj o finansowanie",
      '<div class="pola"><label>Rodzaj<select data-tresc="Rodzaj"><option>leasing</option><option>kredyt</option><option>jeszcze nie wiem</option></select></label>'
      '<label>Kwota (zł)<input inputmode="numeric" data-tresc="Kwota" maxlength="20"></label></div>'
      '<label>Które auto?<input data-tresc="Auto" maxlength="200" placeholder="np. Ford Edge ST z oferty"></label>',
      dzieki="Dziękujemy! Oddzwonimy z propozycją finansowania.")}</div>
</div></section>"""


def skroc_nazwisko(n):
    """„Marek Kowalski” → „Marek K.” – repo jest publiczne, pełne nazwiska zostałyby w historii gita."""
    czesci = str(n or "").split()
    return f"{czesci[0]} {czesci[-1][0]}." if len(czesci) > 1 else " ".join(czesci)


def opinie_z_facebooka(token):
    """{"poleca": ile pozytywnych, "wszystkie": ile rekomendacji, "opinie": pozytywne z tekstem} z Graph API. Przy błędzie: None."""
    ukryj = lambda s: str(s).replace(token, "<TOKEN>")
    try:
        adres = f"https://graph.facebook.com/{FB_API}/me/ratings?" + urllib.parse.urlencode(
            {"fields": "created_time,recommendation_type,review_text,reviewer", "limit": 100, "access_token": token})
        lista, poleca, wszystkie = [], 0, 0
        for _ in range(20):  # najwyżej 20 stron po 100
            odp = json.loads(urllib.request.urlopen(adres, timeout=30).read())
            for r in odp.get("data") or []:
                # licznik „X% poleca” liczy wszystkie rekomendacje, także bez tekstu i negatywne – jak na Facebooku
                if r.get("recommendation_type") in ("positive", "negative"):
                    wszystkie += 1
                    poleca += r["recommendation_type"] == "positive"
                tekst = r.get("review_text") or ""
                if r.get("recommendation_type") == "positive" and tekst.strip():
                    lista.append({"tekst": tekst.strip(), "kto": skroc_nazwisko((r.get("reviewer") or {}).get("name", "")),
                                  "data": (r.get("created_time") or "")[:10], "zrodlo": "facebook"})
            adres = (odp.get("paging") or {}).get("next")
            if not adres:
                break
        print(f"Opinie z Facebooka: {poleca} z {wszystkie} poleca, {len(lista)} pozytywnych z tekstem")
        return {"poleca": poleca, "wszystkie": wszystkie, "opinie": lista}
    except Exception as b:  # adresów nie wypisujemy – paging.next zawiera token
        if isinstance(b, urllib.error.HTTPError):
            try:
                blad = json.loads(b.read()).get("error") or {}
                opis = f"HTTP {b.code}, kod {blad.get('code')}: {blad.get('message')}"
            except Exception:
                opis = f"HTTP {b.code}"
        else:
            opis = f"{type(b).__name__}: {b}"
        print(f"Opinie z Facebooka: nie udało się ({ukryj(opis)})")
        return None


def zapisz_opinie_z_facebooka():
    """--opinie: pobiera rekomendacje i nadpisuje zrodla/opinie.json. Przy błędzie albo braku opinii plik zostaje bez zmian."""
    import getpass
    token = os.environ.get("FB_PAGE_TOKEN", "").strip()
    fb_oferta = pathlib.Path.home() / ".fb-oferta" / "config.json"  # token strony zapisany przez skill fb-oferta (setup)
    if not token and fb_oferta.exists():
        try:
            cfg = json.loads(fb_oferta.read_text(encoding="utf-8"))
            token = cfg.get("page_token", "").strip()
            print(f"Token z {fb_oferta} (strona: {cfg.get('page_name', '?')})")
        except Exception as b:
            print(f"Nie odczytałem {fb_oferta} ({type(b).__name__})")
    if not token:
        token = getpass.getpass("Token strony (EAA…, niewidoczny przy wpisywaniu): ").strip()
    if not token:
        sys.exit("Brak tokenu – zrodla/opinie.json bez zmian.")
    wynik = opinie_z_facebooka(token)
    if wynik is None:
        sys.exit("zrodla/opinie.json bez zmian.")
    if not wynik["opinie"]:
        print("Facebook nie zwrócił żadnej pozytywnej opinii z tekstem – zrodla/opinie.json bez zmian.")
        return
    wynik["opinie"].sort(key=lambda o: o["data"], reverse=True)
    (ZRODLA / "opinie.json").write_text(json.dumps(wynik, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Zapisano {len(wynik['opinie'])} opinii w zrodla/opinie.json – sprawdź je i wyślij (git commit, git push).")


def wczytaj_opinie():
    """Opinie do pokazania; przy okazji ustawia OPINIE_WYNIK (poleca, wszystkie) do licznika „X% poleca”."""
    global OPINIE_WYNIK
    OPINIE_WYNIK = None
    try:
        dane = json.loads((ZRODLA / "opinie.json").read_text(encoding="utf-8"))
        lista = dane.get("opinie") if isinstance(dane, dict) else dane  # sama lista = plik wpisany ręcznie
        if not isinstance(lista, list) or not all(isinstance(o, dict) for o in lista):
            raise ValueError("to nie jest lista opinii")
        if isinstance(dane, dict) and isinstance(dane.get("poleca"), int) and isinstance(dane.get("wszystkie"), int) and 0 <= dane["poleca"] <= dane["wszystkie"] > 0:
            OPINIE_WYNIK = (dane["poleca"], dane["wszystkie"])
    except Exception as b:  # zły plik nie może zatrzymać budowania strony
        print(f"Opinie: brak zrodla/opinie.json albo zły plik ({type(b).__name__}) – bez opinii")
        lista = []
    dobre = []
    for o in lista:
        if not str(o.get("tekst") or "").strip():
            continue
        if RESZTKI_KODU.search(str(o.get("tekst") or "")) or RESZTKI_KODU.search(str(o.get("kto") or "")):
            print("Opinie: pomijam jedną opinię – jej tekst wygląda dla kontroli strony jak kod (np. słowo True/None)")
            continue
        dobre.append(o)
    # najnowsze najpierw; bez daty – na końcu
    dobre.sort(key=lambda o: str(o.get("data") or ""), reverse=True)
    return dobre[:OPINIE_MAX]


IKONA_POLECA = '<svg viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M3 8.5l3.2 3L13 4.5"/></svg>'


def sekcja_opinii():
    """Ciemny pas jak baner: równe karty w rzędzie, na telefonie przewijane w bok."""
    def opinia(o):
        tekst, kto, zrodlo = str(o.get("tekst") or "").strip(), str(o.get("kto") or "").strip(), str(o.get("zrodlo") or "facebook")
        if len(" ".join(tekst.split())) <= 220:
            tresc = f"<p>{e(tekst)}</p>"
        else:
            tresc = f'<details><summary><span class="skrot">{e(skroc(tekst, 170))}</span> <span class="wiecej">więcej</span></summary><p>{e(tekst)}</p></details>'
        kto_ladnie = kto or ("Rekomendacja na Facebooku" if zrodlo == "facebook" else "Opinia klienta")
        kiedy = "" if zrodlo == "facebook" else e(zrodlo)
        try:
            d = datetime.date.fromisoformat(str(o.get("data") or ""))
            kiedy = f'<time datetime="{d.isoformat()}">{data_pl(d)} {d.year}</time>' + (f", {kiedy}" if kiedy else "")
        except ValueError:
            pass
        awatar = e(kto[0].upper()) if kto else "✓"
        return (f'<blockquote class="opinia"><span class="poleca">{IKONA_POLECA}Poleca</span>' + tresc
                + f'<footer class="autor"><span class="awatar" aria-hidden="true">{awatar}</span><span><b>{e(kto_ladnie)}</b>{f"<small>{kiedy}</small>" if kiedy else ""}</span></footer></blockquote>')
    if OPINIE_WYNIK:
        poleca, wszystkie = OPINIE_WYNIK
        proc = poleca * 100 // wszystkie  # w dół: 99,6% to nie 100%
        ile = "opinia" if wszystkie == 1 else "opinie" if 2 <= wszystkie % 10 <= 4 and not 12 <= wszystkie % 100 <= 14 else "opinii"
        naglowek = (f'<a class="wynik" href="{FIRMA["fb"]}/reviews" target="_blank" rel="noopener"><b>{proc}%</b>'
                    f'<span><strong>poleca nas na Facebooku</strong>{wszystkie} {ile}</span></a>')
    else:
        naglowek = "<p>Sprowadziliśmy już kilkadziesiąt aut w tym roku.</p>"
    return f"""<section id="opinie" class="band opinie-pas"><div class="sec-head"><h2>Opinie z Facebooka</h2>{naglowek}</div>
  <div class="opinie">{"".join(opinia(o) for o in OPINIE)}</div>
  <p class="opinie-info">{e(OPINIE_INFORMACJA)}</p>
  <div class="actions" style="margin-top:14px;max-width:560px"><a class="btn btn-line" href="{FIRMA['fb']}/reviews" target="_blank" rel="noopener">Zobacz wszystkie opinie na Facebooku</a></div></section>"""


def opinie_krotko():
    """Pasek pod nagłówkiem strony głównej: wynik opinii z Facebooka, link do sekcji opinii."""
    if not OPINIE_WYNIK:
        return ""
    poleca, wszystkie = OPINIE_WYNIK
    ile = "opinia" if wszystkie == 1 else "opinie" if 2 <= wszystkie % 10 <= 4 and not 12 <= wszystkie % 100 <= 14 else "opinii"
    return (f'<a class="hero-opinie" href="#opinie"><b>{poleca * 100 // wszystkie}%</b> poleca nas na Facebooku'
            f' <span>· {wszystkie} {ile} →</span></a>')


def sekcja_modeli(baza):
    return f"""<section id="modele"><div class="sec-head"><h2>Popularne Fordy z USA</h2><p>Wersje, silniki i akcyza – co warto wiedzieć przed zakupem.</p></div>
  <div class="modele">{"".join(f'<a href="{baza}{m["slug"]}/"><b>{m["nazwa"]} z USA</b><span>{m["silniki"][0][0]}, {male(m["silniki"][1][0])}</span></a>' for m in MODELE)}</div></section>"""


# ---------- strony ----------
def glowna(auta, licytacje):
    baza = ""
    # najpierw auta na miejscu, potem w przygotowaniu, potem w drodze – te, które najszybciej będą w Polsce
    kolej = {"na-miejscu": 0, "przygotowanie": 1, "transport": 2, "sprzedane": 3}
    sprzedane = [a for a in auta if a["status"] == "sprzedane"]
    auta = [a for a in auta if a["status"] != "sprzedane"]
    auta = sorted(auta, key=lambda a: (kolej[a["status"]], NR_ETAPU.get(a["etap"], 0) * -1, a["w_polsce"] or datetime.date.max))
    lista = "".join(karta(a, baza, od_razu=i < 3) for i, a in enumerate(auta)) or f'<p class="empty">Wszystkie auta właśnie się sprzedały. Zadzwoń <a href="tel:{FIRMA["tel"]}">{FIRMA["tel_ladny"]}</a> albo <a href="#zamowienie">zamów auto z USA</a>.</p>'
    ceny_od = [c for a in auta for c in (a["do_naprawy"], a["cena"]) if c]
    najblizej = min((a["w_polsce"] for a in auta if a["w_polsce"]), default=None)
    podtytul = f"{len(auta)} {'auto' if len(auta) == 1 else 'auta' if 2 <= len(auta) % 10 <= 4 and not 12 <= len(auta) % 100 <= 14 else 'aut'}" + (f" od {zl(min(ceny_od))}" if ceny_od else "")
    # trasa w banerze: ile aut jest na każdym etapie drogi z USA; kliknięcie przystanku filtruje listę (strona.js)
    na_etapie = [sum(NR_ETAPU.get(a["etap"], 0) == i for a in auta) for i in range(len(ETAPY))]
    trasa = "".join(f'<li><button type="button" class="przystanek" data-e="{i}" data-tytul="{TYTUL_ETAPU[i]}" aria-pressed="false"{"" if n else " disabled"}>'
                    f'<b>{n}</b><i></i><span>{nazwa}</span>{f"<small>pierwsze ok. {data_pl(najblizej).replace(' ', chr(160))}</small>" if i == len(ETAPY) - 1 and not n and najblizej else ""}</button></li>'
                    for i, (nazwa, n) in enumerate(zip(ETAPY, na_etapie)))
    tresc = f"""<main id="tresc"><div class="band"><div class="wrap hero">
  <div><h1>Auta z USA – w drodze i na miejscu w Polsce{f'<small>{podtytul}</small>' if auta else ''}</h1>
    <p>{"Auta z aukcji w USA. Przy każdym widzisz, gdzie teraz jest i kiedy będzie w Polsce – możesz je zarezerwować, zanim przypłynie." if auta else "Sprowadzamy auta z aukcji w USA na zamówienie – z naprawą i przygotowaniem do rejestracji."}</p>
    <div class="actions"><a class="btn btn-ghost" href="#oferta">Zobacz auta</a><a class="btn btn-wa" href="{FIRMA['whatsapp']}" target="_blank" rel="noopener">{IKONA_CZAT}Zapytaj na WhatsApp</a></div>
  </div>
  {f'<div class="hero-prawa"><div class="trasa"><p id="trasa-tytul">Gdzie są teraz nasze auta <span class="trasa-wskazowka">· kliknij etap, żeby filtrować</span></p><ol id="trasa" aria-labelledby="trasa-tytul">{trasa}</ol></div></div>' if auta else ""}
  <ul class="atuty"><li>Faktura VAT 23% (większość aut)</li><li>Cena ze wszystkimi opłatami</li><li>Naprawa i przygotowanie do rejestracji</li><li>Leasing i kredyt</li></ul>
  {opinie_krotko()}
  <nav class="skroty" aria-label="Na skróty"><a href="#oferta">Auta w Polsce i w drodze</a><a href="#licytacje">Okazje z licytacji</a><a href="#zamowienie">Sprowadź na zamówienie</a></nav>
</div></div>
<div class="wrap">
  <section id="oferta"><div class="sec-head"><h2 id="oferta-tytul">Wszystkie auta</h2><button type="button" class="filtr-etapu" id="filtr-etapu" hidden>Pokaż wszystkie <span aria-hidden="true">✕</span></button><p>Kliknij auto, żeby zobaczyć wszystkie zdjęcia i szczegóły.</p></div>
    <div class="grid" id="lista" data-limit="6">{lista}</div></section>
  {sekcja_opinii() if OPINIE else ""}
  {f'<section id="sprzedane"><div class="sec-head"><h2>Ostatnio sprzedane</h2><p>Te auta już mają nowych właścicieli. Szukasz podobnego? <a href="#zamowienie">Sprowadzimy je dla Ciebie</a>.</p></div><div class="grid">{"".join(karta(a, baza) for a in sprzedane)}</div></section>' if sprzedane else ""}
  <section id="ceny"><div class="sec-head"><h2>Co zawiera cena</h2><p>Ceny brutto, z cłem, akcyzą i transportem. Przy każdym aucie podajemy, czy jest na fakturę VAT 23%, czy na umowę kupna-sprzedaży.</p></div>{co_zawiera_cena()}</section>
  <section id="licytacje"><div class="sec-head"><h2>Okazje z licytacji</h2><p>Auta z aukcji w USA, które możemy dla Ciebie kupić. <a href="kalkulator-importu-z-usa/">Policz koszt sam</a>.</p></div>
    <div class="grid" id="licytacje-lista" data-limit="6">{"".join(karta_licytacji(l, baza) for l in licytacje) or f'<p class="empty">Aktualne auta z licytacji publikujemy na bieżąco na <a href="{FIRMA["fb"]}" target="_blank" rel="noopener">naszym Facebooku</a>.</p>'}</div></section>
  {sekcja_zamowienia(baza)}
  {sekcja_modeli(baza)}
  {sekcja_finansowania(baza)}
  <section id="faq"><div class="sec-head"><h2>Najczęstsze pytania</h2></div>{faq_html(baza)}</section>
</div></main>"""
    org = {"@context": "https://schema.org", **sprzedawca()}
    return strona("", "Auta z USA – Fordy z USA, Aleksandrów Kujawski",
                  f"Fordy i inne auta sprowadzone z USA: {len(auta)} aut na miejscu i w drodze, ceny ze wszystkimi opłatami, faktura VAT 23%. Import aut z aukcji Copart i IAAI na zamówienie, naprawa, leasing.",
                  tresc, baza, aktywny="", obraz=next((f"zdjecia/{a['zdjecia'][0]['plik']}" for a in auta if a["zdjecia"]), None),
                  dane=[org, faq_ld()])


GRUPY_ZDJEC = [("wlasne", "Zdjęcia auta"), ("aukcja", "Z aukcji w USA"), ("plac", "Z odbioru, portu i załadunku")]


def miniatury_w_sekcjach(a, baza):
    """Miniatury pogrupowane: własne, z aukcji, z Atlantic. Numeracja wspólna (tak jak w data-zdjecia), więc galeria w strona.js działa bez zmian."""
    numer = {id(z): i for i, z in enumerate(a["zdjecia"])}
    def przycisk(z):
        i = numer[id(z)]
        return (f'<button aria-label="Zdjęcie {i + 1}" aria-current="{str(i == 0).lower()}"><img src="{baza}zdjecia/{z["plik"].replace(".jpg", "-t.jpg")}" '
                f'alt="{e(a["nazwa"])} {a["rok"]}{f", {a['przebieg']} tys. km" if a["przebieg"] else ""} – {e(male(z["podpis"] or "zdjęcie"))} {i + 1}" '
                f'width="{z.get("tw", 320)}" height="{z.get("th", 240)}" loading="lazy"></button>')
    sekcje = [(n, [z for z in a["zdjecia"] if z.get("grupa") == g]) for g, n in GRUPY_ZDJEC]
    sekcje = [(n, l) for n, l in sekcje if l]
    if len(sekcje) == 1:
        return f'<div class="miniatury">{"".join(przycisk(z) for z in sekcje[0][1])}</div>'
    return "".join(f'<h3 class="gal-sekcja">{n} <span>{len(l)}</span></h3><div class="miniatury">{"".join(przycisk(z) for z in l)}</div>' for n, l in sekcje)


def strona_auta(a, auta):
    baza = "../../"
    m = model_auta(a)
    zdj = [{"url": f"{baza}zdjecia/{z['plik']}", "mini": f"{baza}zdjecia/{z['plik'].replace('.jpg', '-m.jpg')}", "w": z.get("w", 1280), "mw": z.get("mw", 640), "podpis": z["podpis"]} for z in a["zdjecia"]]
    z0 = a["zdjecia"][0] if a["zdjecia"] else {}
    if zdj:
        gal = f"""<div class="galeria" data-zdjecia="{e(json.dumps(zdj, ensure_ascii=False))}">
  <button class="glowne" aria-label="Powiększ zdjęcie"><img src="{zdj[0]['url']}" srcset="{zdj[0]['mini']} {z0.get('mw', 640)}w, {zdj[0]['url']} {z0.get('w', 1280)}w" sizes="(max-width: 900px) 100vw, 60vw" alt="{e(a['nazwa'])} {a['rok']} – {male(zdj[0]['podpis'] or 'zdjęcie')} 1" width="{z0.get('w', 1280)}" height="{z0.get('h', 960)}" fetchpriority="high">{f'<span class="n">1 / {len(zdj)}</span>' if len(zdj) > 1 else ''}</button>
  <figcaption>{e(zdj[0]['podpis'])}</figcaption>
  {miniatury_w_sekcjach(a, baza)}
</div>
<dialog id="powiekszenie" aria-label="Zdjęcia"><div class="dlg-pasek"><span class="licznik" aria-live="polite"></span><span><button class="btn" data-poprz aria-label="Poprzednie">‹</button> <button class="btn" data-nast aria-label="Następne">›</button> <button class="btn" data-zamknij>Zamknij</button></span></div><img alt=""></dialog>"""
    else:
        gal = f'<div class="photo" style="border-radius:10px">{SYLWETKA}<span class="note">Zdjęcia wkrótce</span></div>'
    nr = NR_ETAPU.get(a["etap"], 0)
    etapy = "".join(f'<li class="{"teraz" if i == nr else "zrobione" if i < nr else ""}"{' aria-current="step"' if i == nr else ''}><span class="sr">{n}</span><span aria-hidden="true">{ETAPY_KROTKO[i]}</span></li>' for i, n in enumerate(ETAPY))
    w_drodze = a["status"] == "transport"
    sprzedane = a["status"] == "sprzedane"
    sp = a["spec"]
    adres_auta = f"{ADRES}/auto/{a['slug']}/"
    wa = lambda t: f"{FIRMA['whatsapp']}?text={urllib.request.quote(t)}"
    opis = [f"{a['nazwa']} z {a['rok']} roku {'sprowadzony z USA' if a['usa'] else 'w wersji europejskiej'}" + (f", przebieg {a['przebieg']} tys. km." if a["przebieg"] else ".")]
    if a["opis"]:
        opis.append(a["opis"])
    if sp:
        opis.append("Silnik " + " ".join(x for x in [sp.get("silnik", ""), sp.get("paliwo", "")] if x)
                    + (f", napęd {sp['naped']}" if sp.get("naped") else "") + (f", skrzynia {sp['skrzynia']}" if sp.get("skrzynia") else "") + ".")
    if sprzedane:
        stan_zd = "To auto jest już sprzedane. Sprowadzimy dla Ciebie podobne z aukcji w USA."
    elif w_drodze:
        stan_zd = "Możesz go zarezerwować przed przyjazdem."
    elif a["status"] == "przygotowanie":
        stan_zd = "Auto jest już w Polsce i przygotowujemy je do sprzedaży."
    else:
        stan_zd = "Auto jest na miejscu – możesz je obejrzeć po umówieniu się telefonicznie."
    opis.append((f"Teraz: {a['gdzie'][:1].lower() + a['gdzie'][1:]}." + (f" W Polsce będzie około {data_pl(a['w_polsce'])}." if a["w_polsce"] else "") + " " if w_drodze else "") + stan_zd)
    if a["uszkodzenie"]:
        opis.append(f"Uszkodzenie według aukcji: {a['uszkodzenie']}" + (f", stan: {a['stan']}." if a["stan"] else "."))
    # widoczny opis bez powtórzeń z tabeli w panelu (silnik, napęd, uszkodzenie, gdzie jest); pełny `opis` zostaje w meta description i schema.org
    # opis z „Moich aut” zachowuje podział na linie: pusta linia = nowy akapit, pojedyncza = <br>
    akapity = [opis[0]] + [x for x in re.split(r"\n\s*\n", (a["opis"] or "").replace("\r", "").strip()) if x.strip()] + [stan_zd]
    krotki = "".join("<p>" + "<br>".join(e(l.strip()) for l in x.split("\n") if l.strip()) + "</p>" for x in akapity)
    dopis = ("" if sprzedane else "Numer VIN i raport historii auta wyślemy Ci na WhatsApp – kliknij „Raport historii”.") + (f' Więcej o tym modelu: <a href="{baza}{m["slug"]}/">{m["nazwa"]} z USA</a>.' if m else '')
    inne = [x for x in auta if x["id"] != a["id"] and x["status"] != "sprzedane"]
    inne = sorted(inne, key=lambda x: model_auta(x) is not m)[:3]
    tresc = f"""<main class="wrap" id="tresc">
  <nav class="okruszki" aria-label="Ścieżka"><a href="{baza}">Oferta</a> › {f'<a href="{baza}{m["slug"]}/">{m["nazwa"]} z USA</a> › ' if m else ''}{e(a['nazwa'])} {a['rok']}</nav>
  <div class="auto">
    <div>{gal}</div>
    <div class="panel">
      {chipy(a)}
      <div class="tytul"><h1>{e(a['nazwa'])} {a['rok']} {'<span class="sr">z USA</span>' if a['usa'] else ''}</h1><div class="spec">{f"{a['przebieg']} tys. km · " if a['przebieg'] else ""}{'sprowadzony z USA' if a['usa'] else 'wersja europejska'}</div></div>
      {"" if sprzedane or not a["usa"] else f'<ol class="etapy" aria-label="Gdzie jest auto">{etapy}</ol>'}
      <dl>{wiersz("Gdzie jest", a["gdzie"])}{wiersz("W Polsce", "ok. " + data_pl(a["w_polsce"]) if a["w_polsce"] else "")}{wiersz("Przebieg", f"{a['przebieg']} tys. km" if a["przebieg"] else "")}{wiersz("Silnik", " ".join(x for x in [sp.get("silnik", ""), sp.get("paliwo", "")] if x))}{wiersz("Napęd", sp.get("naped"))}{wiersz("Skrzynia", sp.get("skrzynia"))}{wiersz("Nadwozie", sp.get("nadwozie"))}{wiersz("Uszkodzenie", a["uszkodzenie"])}{wiersz("Stan", a["stan"])}</dl>
      {'<div class="cena-tel">Sprzedane</div>' if sprzedane else ceny(a, duze=True)}
      <div class="actions"><a class="btn btn-wa" href="{wa(('Dzień dobry, szukam auta podobnego do ' if sprzedane else 'Dzień dobry, pytam o ') + a['nazwa'] + ' ' + a['rok'])}" target="_blank" rel="noopener">{IKONA_CZAT}WhatsApp</a><a class="btn btn-tel" href="tel:{FIRMA['tel']}">{IKONA_TEL}Zadzwoń</a></div>
      {"" if sprzedane or a["rezerwacja"] else f'<div class="actions"><a class="btn btn-line" href="{wa("Dzień dobry, chcę zarezerwować " + a["nazwa"] + " " + a["rok"] + " " + adres_auta)}" target="_blank" rel="noopener">Zarezerwuj</a><a class="btn btn-line" href="{wa("Dzień dobry, proszę o raport historii auta " + a["nazwa"] + " " + a["rok"] + " " + adres_auta)}" target="_blank" rel="noopener">Raport historii</a></div>'}
      {"" if sprzedane or a["rezerwacja"] else '<p class="notka">Rezerwację ustalamy telefonicznie i potwierdzamy na piśmie. VIN i raport historii wysyłamy przed wpłatą.</p>'}
      <p class="linki"><a href="{FIRMA['messenger']}" target="_blank" rel="noopener">Napisz na Messengerze</a><button type="button" data-udostepnij>Udostępnij</button></p>
    </div>
  </div>
  <section class="dwie{"" if a["opis"] else " opis-maly"}">
    {f'<div class="ramka"><h2>Opis</h2>{krotki}<p class="muted">{dopis}</p></div>' if a["opis"] else f'<div class="opis-krotki">{krotki}<p class="muted">{dopis}</p></div>'}
    <div class="ramka"><h2>{"Szukam podobnego" if sprzedane else "Powiadom mnie o przyjeździe" if w_drodze else "Zapytaj o to auto"}</h2>
      {formularz("szukam", baza, "Znajdźcie mi podobne", f'<label>Rocznik, wersja, budżet<textarea data-tresc="Podobne do {e(a["nazwa"])} {a["rok"]}" maxlength="1500"></textarea></label>', dzieki="Dziękujemy! Oddzwonimy z propozycjami aut z aukcji.") if sprzedane else
       formularz("powiadom" if w_drodze else "auto", baza, "Powiadomcie mnie" if w_drodze else "Proszę o telefon", "" if w_drodze else '<label>Pytanie<textarea data-tresc="" maxlength="1000"></textarea></label>', auto_id=a["id"],
                 dzieki="Dziękujemy! Zadzwonimy, gdy auto będzie w Polsce." if w_drodze else None)}</div>
  </section>
  {wyposazenie_html(a["wyposazenie"])}
  <section><div class="sec-head"><h2>Co zawiera cena</h2></div>{co_zawiera_cena(tylko_gotowe=not a["do_naprawy"])}</section>
  {"" if sprzedane or not a["nazwa"].upper().startswith("FORD") else pakiet_na_gotowo(a)}
  {f'<section><div class="sec-head"><h2>Inne nasze auta</h2><p><a href="{baza}">Cała oferta</a></p></div><div class="grid">{"".join(karta(x, baza) for x in inne)}</div></section>' if inne else ''}
</main>"""
    dostepnosc = "https://schema.org/SoldOut" if sprzedane else "https://schema.org/InStock" if a["status"] == "na-miejscu" else "https://schema.org/PreOrder"
    # Google: Car nie jest automatycznie Product – oba typy, żeby cena mogła się pokazać w wynikach
    car = {"@context": "https://schema.org", "@type": ["Car", "Product"], "name": f"{a['nazwa']} {a['rok']}", "brand": {"@type": "Brand", "name": a["nazwa"].split()[0]},
           "vehicleModelDate": a["rok"], "itemCondition": "https://schema.org/UsedCondition", "description": " ".join(opis),
           **({"model": m["nazwa"].removeprefix("Ford ")} if m else {}),
           **({"vehicleConfiguration": a["nazwa"][len(m["nazwa"]):].strip()} if m and a["nazwa"].startswith(m["nazwa"]) and len(a["nazwa"]) > len(m["nazwa"]) else {}),
           **({"vehicleEngine": {"@type": "EngineSpecification", "name": sp["silnik"], **({"fuelType": sp["paliwo"]} if sp.get("paliwo") else {})}} if sp.get("silnik") else {}),
           **({"driveWheelConfiguration": "https://schema.org/AllWheelDriveConfiguration" if "4x4" in sp["naped"] else "https://schema.org/FrontWheelDriveConfiguration" if "przednie" in sp["naped"] else "https://schema.org/RearWheelDriveConfiguration"} if sp.get("naped") and any(x in sp["naped"] for x in ("4x4", "przednie", "tylne")) else {}),
           **({"vehicleTransmission": sp["skrzynia"]} if sp.get("skrzynia") else {}), **({"bodyType": sp["nadwozie"]} if sp.get("nadwozie") else {})}
    if a["przebieg"]:
        car["mileageFromOdometer"] = {"@type": "QuantitativeValue", "value": a["przebieg"] * 1000, "unitCode": "KMT"}
    if ADRES and a["zdjecia"]:
        car["image"] = [f"{ADRES}/zdjecia/{z['plik']}" for z in a["zdjecia"][:6]]
    if a["cena"] or a["do_naprawy"]:
        ceny_auta = [c for c in (a["do_naprawy"], a["cena"]) if c]
        car["offers"] = {"@type": "AggregateOffer", "lowPrice": min(ceny_auta), "highPrice": max(ceny_auta), "offerCount": len(ceny_auta)} if len(ceny_auta) > 1 else {"@type": "Offer", "price": ceny_auta[0]}
        car["offers"] |= {"priceCurrency": "PLN", "availability": dostepnosc, "seller": {"@id": ADRES + "/#firma", "@type": "AutoDealer", "name": "Fordy z USA"} if ADRES else sprzedawca(),
                         "priceValidUntil": (datetime.date.today() + datetime.timedelta(days=30)).isoformat(),
                         **({"url": f"{ADRES}/auto/{a['slug']}/"} if ADRES else {})}
    else:
        car["@type"] = "Car"  # Product bez offers/review = błąd krytyczny w Search Console
    okruszki = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, **({"item": f"{ADRES}/{u}"} if ADRES else {})}
        for i, (n, u) in enumerate([("Oferta", "")] + ([(f"{m['nazwa']} z USA", m["slug"] + "/")] if m else []) + [(f"{a['nazwa']} {a['rok']}", f"auto/{a['slug']}/")])]}
    # tytuł różny dla każdego auta: przebieg (zaokrąglony) i cena albo etap
    dopisek = ", ".join(x for x in [f"{a['przebieg']} tys. km" if a["przebieg"] else "", "sprzedane" if sprzedane else zl(a["cena"]) if a["cena"] else male(CHIP_ETAPU.get(a["etap"], STATUSY[a["status"]][1]))] if x)
    return strona(f"auto/{a['slug']}/", f"{a['nazwa']} {a['rok']}{' z USA' if a['usa'] else ''} – {dopisek} | Fordy z USA",
                  " ".join(opis), tresc, baza, obraz=f"zdjecia/{a['zdjecia'][0]['plik']}" if a["zdjecia"] else None, dane=[car, okruszki],
                  typ="product", wa_tekst=f"Dzień dobry, pytam o {a['nazwa']} {a['rok']}")


PODOBNE = {"ford-edge-z-usa": ["ford-explorer-z-usa", "ford-escape-z-usa"], "ford-explorer-z-usa": ["ford-edge-z-usa", "ford-f-150-z-usa"],
           "ford-escape-z-usa": ["ford-bronco-sport-z-usa", "ford-fusion-z-usa"], "ford-bronco-sport-z-usa": ["ford-escape-z-usa", "ford-edge-z-usa"],
           "ford-mustang-z-usa": ["ford-mustang-mach-e-z-usa", "ford-f-150-z-usa"], "ford-mustang-mach-e-z-usa": ["ford-mustang-z-usa", "ford-escape-z-usa"],
           "ford-f-150-z-usa": ["ford-explorer-z-usa", "ford-mustang-z-usa"], "ford-fusion-z-usa": ["ford-escape-z-usa", "ford-edge-z-usa"]}


def strona_modelu(m, auta, licytacje=()):
    baza = "../"
    moje = [a for a in auta if model_auta(a) is m and a["status"] != "sprzedane"]
    okazje = [l for l in licytacje if l.get("marka") == "Ford" and re.search(m["wzor"], f"{l.get('model', '')} {l.get('wersja', '')}".upper())]
    sekcja_okazji = (f'<section><div class="sec-head"><h2>{m["nazwa"]} na aukcjach w USA</h2><p>Licytacje w najbliższych dniach – kupimy dla Ciebie. '
                     f'<a href="{baza}kalkulator-importu-z-usa/">Policz koszt</a>.</p></div><div class="grid" data-limit="6">{"".join(karta_licytacji(l, baza) for l in okazje)}</div></section>') if okazje else ""
    podobne = [x for x in MODELE if x["slug"] in PODOBNE.get(m["slug"], [])]
    gotowe = [a["cena"] for a in moje if a["cena"]]
    widelki = (f"<p>W naszej ofercie {m['nazwa']} na gotowo (po naprawie, cena brutto) kosztuje teraz od {zl(min(gotowe))} do {zl(max(gotowe))}"
               + (f", a w wersji do naprawy od {zl(min(a['do_naprawy'] for a in moje if a['do_naprawy']))}" if any(a["do_naprawy"] for a in moje) else "") + ".</p>") if gotowe else ""
    tabela = "".join(f"<tr><td>{e(s)}</td><td>{e(k)}</td><td>{e(ak)}</td></tr>" for s, k, ak in m["silniki"])
    faq = [
        (f"Ile kosztuje {m['nazwa']} z USA?",
         f"<p>Koszt to cena na aukcji plus opłaty aukcyjne, transport, cło {'(10% jako osobowy, 22% gdy odprawiony jako ciężarowy)' if 'F-150' in m['nazwa'] else '10%'}, VAT 21% przy odprawie w Holandii i akcyza. Akcyza zależy od silnika – patrz tabela wyżej. Dokładną kwotę dla konkretnego egzemplarza policzysz w <a href=\"{{baza}}kalkulator-importu-z-usa/\">kalkulatorze importu</a> albo podamy ją przed licytacją.</p>"),
    ] + [(x["q"], x["a"].replace("{", "{{").replace("}", "}}")) for x in m.get("faq", [])]  # pytania tylko o ten model (bez powtórzeń między stronami)
    tresc = f"""<main class="wrap" id="tresc">
  <nav class="okruszki" aria-label="Ścieżka"><a href="{baza}">Oferta</a> › {m['nazwa']} z USA</nav>
  <section style="padding-top:18px"><h1 style="font-size:clamp(2.4rem,6vw,3.8rem);text-transform:uppercase">{m['nazwa']} z USA</h1>
    <p class="tekst" style="font-size:1.1rem;margin-top:10px">{e(m['lead'])}</p></section>
  <section><div class="sec-head"><h2>{m['nazwa']} – dostępne teraz</h2>{f"<p>{len(moje)} w ofercie</p>" if moje else ""}</div>
    {f'<div class="grid">{"".join(karta(a, baza) for a in moje)}</div>' if moje else f'<p class="empty">Teraz nie mamy w ofercie modelu {m["nazwa"]}. Zostaw numer – znajdziemy go dla Ciebie na aukcji w USA.</p>'}</section>
  {sekcja_okazji}
  <section class="dwie">
    <div class="tekst"><h2>Wersje i silniki</h2>
      <div class="przewijana"><table class="tabela"><tr><th>Silnik</th><th>Moc</th><th>Akcyza</th></tr>{tabela}</table></div>
      <p style="margin-top:12px">{e(m['uwagi'])}</p>
      {widelki}
      {m.get("tekst", "")}
      <h2>Jak kupujemy</h2>
      <p>Szukamy aut na aukcjach Copart i IAAI, sprawdzamy zdjęcia, historię i opis uszkodzeń. Przed licytacją dostajesz pełny koszt
        z dostawą do Polski. Po zakupie widzisz, gdzie jest auto: port w USA, statek, port w Europie. Na życzenie naprawiamy auto i przygotowujemy je do rejestracji.</p>
      <p><a class="btn btn-line" href="{baza}kalkulator-importu-z-usa/">Policz koszt w kalkulatorze</a></p></div>
    <div class="ramka"><h2>Szukam: {m['nazwa']}</h2>
      {formularz("szukam", baza, "Znajdźcie mi to auto", f'<label>Rocznik, wersja, budżet<textarea data-tresc="{e(m["nazwa"])}" maxlength="1500" placeholder="np. 2019–2021, AWD, do 120 tys. zł"></textarea></label>',
                 dzieki="Dziękujemy! Oddzwonimy z propozycjami aut z aukcji.")}</div>
  </section>
  <section><div class="sec-head"><h2>Pytania o {BIERNIK.get(m['nazwa'], m['nazwa'])} z USA</h2></div>{faq_html(baza, faq)}</section>
</main>"""
    tresc = tresc.replace("</main>", f'<section><div class="sec-head"><h2>Podobne modele</h2></div><div class="modele">{"".join(f"<a href=\"{baza}{x["slug"]}/\"><b>{x["nazwa"]} z USA</b><span>{", ".join(s[0] for s in x["silniki"][:2])}</span></a>" for x in podobne)}</div></section>\n</main>') if podobne else tresc
    return strona(f"{m['slug']}/", f"{m['nazwa']} z USA – ceny, oferta, na zamówienie",
                  (f"{m['nazwa']} z USA: {len(moje)} w ofercie, " if moje else f"{m['nazwa']} z USA na zamówienie: ") + f"wersje i silniki, akcyza, koszt importu. {m['lead']}",
                  tresc, baza, obraz=next((f"zdjecia/{a['zdjecia'][0]['plik']}" for a in moje if a["zdjecia"]), None) or next((l["zdjecie"] for l in okazje if l.get("zdjecie")), False), dane=[faq_ld([(p, o.replace("{{baza}}", "")) for p, o in faq])])


def strona_kalkulatora():
    baza = "../"
    akcyzy = [("3.1", "do 2,0 l – akcyza 3,1%"), ("18.6", "powyżej 2,0 l – 18,6%"), ("1.55", "hybryda do 2,0 l – 1,55%"),
              ("9.3", "hybryda 2,0–3,5 l – 9,3%"), ("0", "elektryczny lub plug-in do 2,0 l – 0%")]
    faq = [
        ("Jak liczy się cło przy imporcie auta z USA?", "<p>Auto odprawiamy w Holandii (Rotterdam). Cło wynosi 10% wartości celnej, czyli ceny auta z opłatami aukcyjnymi i transportem do Rotterdamu.</p>"),
        ("Od czego liczy się VAT?", "<p>VAT 21% płaci się w Holandii przy odprawie, od wartości celnej powiększonej o cło. Do tego dochodzi opłata agencji celnej 500 €.</p>"),
        ("Jak liczy się akcyzę?", "<p>Akcyzę płaci się w Polsce, w urzędzie skarbowym, przed rejestracją: 3,1% dla silników do 2,0 l, 18,6% powyżej 2,0 l, dla hybryd 1,55% (do 2,0 l) lub 9,3% (2,0–3,5 l). Auta elektryczne nie płacą akcyzy. Kwotę ustala urząd od wartości auta, dlatego kalkulator podaje ją jako szacunek.</p>"),
    ]
    tresc = f"""<main class="wrap" id="tresc">
  <nav class="okruszki" aria-label="Ścieżka"><a href="{baza}">Oferta</a> › Kalkulator importu</nav>
  <section style="padding-top:18px"><h1 style="font-size:clamp(2.2rem,6vw,3.6rem);text-transform:uppercase">Kalkulator importu auta z USA</h1>
    <p class="tekst" style="font-size:1.1rem;margin-top:10px">Policz, ile kosztuje auto z aukcji Copart lub IAAI z dostawą do Polski przez Rotterdam: opłaty aukcyjne, transport, cło, VAT, odprawa i akcyza.</p></section>
  <div class="kalk">
    <form id="kalkulator" class="ramka formularz" onsubmit="return false">
      <label>Znajdź auto<input name="szukaj" type="search" autocomplete="off" placeholder="Marka, model, VIN, numer lotu lub link z aukcji"></label>
      <div id="kalk-wyniki" class="kalk-wyniki" aria-live="polite"></div>
      <div id="kalk-auto"></div>
      <div class="pola"><label>Aukcja<select name="aukcja"><option value="copart">Copart</option><option value="iaai">IAAI</option></select></label>
        <label>Cena auta na aukcji ($)<input name="cena" type="number" min="0" step="1" inputmode="numeric" placeholder="np. 8000" value="8000"></label></div>
      <label>Placówka aukcji (miasto - stan)<input name="placowka" list="placowki" autocomplete="off" placeholder="zacznij pisać, np. Atlanta"></label>
      <datalist id="placowki"></datalist>
      <div class="pola"><label>Typ auta<select name="typ"><option value="car">osobowe</option><option value="suv">SUV</option><option value="pickup">pickup</option></select></label>
        <label>Silnik<select name="akcyza">{"".join(f'<option value="{v}">{n}</option>' for v, n in akcyzy)}</select></label></div>
      <div class="pola"><label class="zaz"><input type="checkbox" name="z_akcyza" checked> Dolicz akcyzę</label></div>
      <fieldset class="opcje"><legend>Opcje dodatkowe</legend>
        <div class="pola"><label class="zaz"><input type="checkbox" name="z_tlum"> Tłumaczenie dokumentów (450 zł)</label>
          <label class="zaz"><input type="checkbox" name="z_przeglad"> Przegląd rozszerzony (300 zł)</label></div></fieldset>
      <div class="pola"><label>Kurs dolara (NBP)<input name="kurs_usd" inputmode="decimal"></label>
        <label>Kurs euro (NBP)<input name="kurs_eur" inputmode="decimal"></label></div>
    </form>
    <p class="sr" id="kalk-suma" aria-live="polite"></p>
    <div class="ramka" id="kalk-wynik"><noscript><p>Kalkulator działa z włączonym JavaScriptem – albo zadzwoń: {FIRMA['tel_ladny']}, policzymy za Ciebie.</p></noscript></div>
  </div>
  <section class="tekst">
    <h2>Z czego składa się koszt auta z USA</h2>
    <ol>
      <li><b>Cena auta na aukcji</b> Copart lub IAAI (w dolarach).</li>
      <li><b>Opłaty aukcyjne</b> – zależą od ceny auta i aukcji, przy aucie za 8000 $ to zwykle ok. 1000–1200 $, do tego obsługa licencjonowanego dilera.</li>
      <li><b>Transport w USA i statkiem</b> – z placówki aukcji do portu (Savannah, Newark, Houston, Los Angeles i inne) i kontenerem do Rotterdamu. Cena zależy od placówki i wielkości auta.</li>
      <li><b>Cło 10%</b> od wartości celnej: cena auta z opłatami aukcyjnymi i transportem do Rotterdamu.</li>
      <li><b>VAT 21%</b> w Holandii od wartości celnej z cłem i <b>agencja celna</b> 500 €.</li>
      <li><b>Transport z Rotterdamu pod dom</b> i, jeśli trzeba, tłumaczenie dokumentów.</li>
      <li><b>Akcyza</b> płacona w Polsce przed rejestracją – stawka zależy od silnika (tabela niżej).</li>
    </ol>
    <h2>Stawki akcyzy 2026</h2>
    <div class="przewijana"><table class="tabela"><tr><th>Silnik</th><th>Akcyza</th></tr>
      <tr><td>benzyna lub diesel do 2,0 l</td><td>3,1%</td></tr><tr><td>benzyna lub diesel powyżej 2,0 l</td><td>18,6%</td></tr>
      <tr><td>hybryda do 2,0 l</td><td>1,55%</td></tr><tr><td>hybryda 2,0–3,5 l</td><td>9,3%</td></tr>
      <tr><td>hybryda plug-in do 2,0 l</td><td>0% (do końca 2029 r.)</td></tr><tr><td>elektryczny</td><td>0%</td></tr></table></div>
    <p style="margin-top:12px">Przykład: dla <a href="{baza}ford-edge-z-usa/">Forda Edge</a> różnica między silnikiem 2.0 (3,1%) a 2.7 V6 (18,6%) to przy tej samej cenie na aukcji kilka tysięcy złotych samej akcyzy.</p>
    <h2>Ile to trwa</h2>
    <p>Od licytacji do odbioru w Polsce zwykle 6–10 tygodni: 1–3 tygodnie transportu do portu w USA, 4–6 tygodni statkiem do Rotterdamu i kilka dni na odprawę i transport do Polski.</p>
  </section>
  <section class="dwie" id="wycena">
    <div class="tekst"><h2>Masz konkretne auto?</h2><p>Wyślij link z Copart lub IAAI – policzymy dokładny koszt, sprawdzimy zdjęcia i historię auta, a jeśli zechcesz, wylicytujemy je dla Ciebie.</p></div>
    <div class="ramka">{formularz("aukcja", baza, "Wyślij link do wyceny", '<label>Link do auta *<input type="text" inputmode="url" required data-link data-tresc="" placeholder="https://www.copart.com/lot/…"></label>', dzieki="Dziękujemy! Policzymy koszt i oddzwonimy.")}</div>
  </section>
  <section><div class="sec-head"><h2>Jak liczymy</h2></div>{faq_html(baza, faq)}</section>
</main>"""
    return strona("kalkulator-importu-z-usa/", "Kalkulator importu auta z USA – cło, akcyza, VAT",
                  "Darmowy kalkulator kosztów sprowadzenia auta z USA z aukcji Copart i IAAI przez Rotterdam: opłaty aukcyjne, transport, cło, VAT, odprawa i akcyza. Wyszukaj auto po marce, modelu, VIN lub numerze lotu.",
                  tresc, baza, aktywny="kalkulator-importu-z-usa/", dane=[faq_ld(faq)], skrypty=["obliczenia.js", "kalkulator-dane.js", "licytacje.js"])


def strona_o_nas():
    baza = "../"
    tresc = f"""<main class="wrap" id="tresc"><section class="tekst"><nav class="okruszki" aria-label="Ścieżka"><a href="{baza}">Oferta</a> › O nas</nav>
  <h1 style="font-size:clamp(2.2rem,6vw,3.4rem);text-transform:uppercase;margin-top:12px">O nas</h1>
  <p style="font-size:1.1rem">Fordy z USA to firma z Ośna pod Aleksandrowem Kujawskim, która sprowadza auta z amerykańskich aukcji Copart i IAAI – głównie Fordy, ale na zamówienie także inne marki.
    W tym roku sprowadziliśmy kilkadziesiąt aut dla klientów i do sprzedaży na miejscu.</p>
  <h2>Jak pracujemy</h2>
  <ul>
    <li>Kupujemy przez licencjonowane konto dilera w USA – licytujemy na żywo, z zabezpieczoną płatnością.</li>
    <li>Przed licytacją liczymy pełny koszt z dostawą: opłaty aukcyjne, transport, cło, akcyzę i VAT. Ten sam kalkulator jest <a href="{baza}kalkulator-importu-z-usa/">na naszej stronie</a>.</li>
    <li>Śledzimy każde auto od odbioru z aukcji, przez port i statek, aż do Polski – na stronie widać, gdzie teraz jest i kiedy przypłynie.</li>
    <li>Na życzenie naprawiamy auto, przygotowujemy dokumenty do rejestracji i oddajemy je gotowe do jazdy.</li>
    <li>Większość aut sprzedajemy na fakturę VAT 23% – firma może odliczyć VAT; część (np. Tesle) na umowę kupna-sprzedaży.</li>
  </ul>
  <h2>Dane firmy</h2>
  <p>{FIRMA['nazwa']}<br>{FIRMA['adres']}<br>NIP {FIRMA['nip']} · KRS {FIRMA['krs']} · REGON {FIRMA['regon']}<br>
    Otwarte: {FIRMA['godziny']}. Auta na miejscu można obejrzeć po wcześniejszym umówieniu się.</p>
  <p>Kontakt: {FIRMA['osoba']}, <a href="tel:{FIRMA['tel']}">{FIRMA['tel_ladny']}</a>, <a href="mailto:{FIRMA['email']}">{FIRMA['email']}</a>, <a href="{FIRMA['fb']}" target="_blank" rel="noopener">Facebook</a>.</p>
</section></main>"""
    return strona("o-nas/", "O nas – Fordy z USA, Ośno k. Aleksandrowa Kujawskiego",
                  "Fordy z USA sp. z o.o. – sprowadzamy auta z aukcji Copart i IAAI, naprawiamy i sprzedajemy na fakturę VAT. 87-700 Aleksandrów Kujawski, Ośno 48F.",
                  tresc, baza, aktywny="o-nas/", dane=[{"@context": "https://schema.org", **sprzedawca()}])


def strona_prywatnosci():
    baza = "../"
    tresc = f"""<main class="wrap" id="tresc"><section class="tekst"><h1 style="font-size:2.6rem;text-transform:uppercase">Polityka prywatności</h1>
  <p>Administratorem danych podanych w formularzach na tej stronie jest {FIRMA['nazwa']}, {FIRMA['adres']}, NIP {FIRMA['nip']}, tel. {FIRMA['tel_ladny']}, e-mail <a href="mailto:{FIRMA['email']}">{FIRMA['email']}</a>.</p>
  <p>Zbieramy tylko to, co wpiszesz w formularz (imię, numer telefonu, treść zapytania) oraz skrót adresu IP, który służy wyłącznie do ochrony formularzy przed spamem. Dane wykorzystujemy wyłącznie, żeby odpowiedzieć na zapytanie
    lub przygotować ofertę (art. 6 ust. 1 lit. b i f RODO). Danych nie sprzedajemy ani nie przekazujemy innym firmom, poza dostawcą bazy danych, na której działa formularz.</p>
  <p>Zapytania przechowujemy do 12 miesięcy, chyba że zawrzemy umowę – wtedy tak długo, jak wymagają przepisy. Masz prawo dostępu do swoich danych,
    ich poprawienia, usunięcia, ograniczenia przetwarzania oraz skargi do Prezesa UODO. Wystarczy zadzwonić lub napisać na Messengerze.</p>
  <p>Strona nie używa plików cookie do śledzenia ani reklam.</p>
  <p>Liczymy odwiedziny strony za pomocą usługi GoatCounter, która nie używa plików cookie i nie zapisuje adresów IP ani danych pozwalających Cię rozpoznać – widzimy tylko łączne statystyki (np. które podstrony są oglądane, z jakiej strony ktoś trafił, rodzaj urządzenia).</p></section></main>"""
    return strona("polityka-prywatnosci/", "Polityka prywatności | Fordy z USA", "Polityka prywatności strony Fordy z USA.", tresc, baza)


def strona_klienta():
    """Prywatna strona klienta z jego autem: adres z tajnym kodem (#kod) + PIN; treść rysuje klient.js. Poza mapą strony i Google."""
    tresc = '<main class="wrap kl" id="tresc"><section id="klient"><noscript>Ta strona działa z włączonym JavaScriptem.</noscript></section></main>'
    return strona("moje-auto/", "Moje auto | Fordy z USA", "Status transportu Twojego auta.", tresc, "../", skrypty=["klient.js"], indeksuj=False)


# Kontrola przed zapisem: w widocznej treści strony nie może być kodu Pythona (np. niewykonany warunek w zwykłym napisie,
# jak 2026-12-15 w „Co zawiera cena”). Gdy coś znajdzie, przebudowa się zatrzymuje i na stronie zostaje poprzednia wersja.
RESZTKI_KODU = re.compile(r"\{[^{}<]{0,60}\bif\b[^{}<]{0,60}\}|'{3}|\x22{3}|\{(?:e|a|m|l|z|FIRMA)\[|\{e\(|\b(?:None|True|False)\b")


def zapisz(sciezka, tresc):
    if sciezka.endswith(".html"):
        widoczne = re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<style.*?</style>", "", tresc, flags=re.S))
        if (m := RESZTKI_KODU.search(widoczne)):
            sys.exit(f"BŁĄD w {sciezka}: w treści strony jest kod: …{widoczne[max(0, m.start() - 40):m.end() + 40].strip()}…")
    p = WWW / sciezka
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(tresc, encoding="utf-8")


def main():
    if "--opinie" in sys.argv:
        return zapisz_opinie_z_facebooka()
    auta = pobierz_auta()
    WWW.mkdir(exist_ok=True)
    zapisz_zdjecia(auta)
    for a in auta:
        zapisz(f"auto/{a['slug']}/index.html", strona_auta(a, auta))
    if (WWW / "auto").exists():  # sprzedane (albo przemianowane) auta znikają dopiero po zapisaniu nowych stron
        for d in (WWW / "auto").iterdir():
            if d.name not in {a["slug"] for a in auta}:
                shutil.rmtree(d)
    licytacje = wczytaj_licytacje()
    global DOMYSLNY_OBRAZ
    DOMYSLNY_OBRAZ = next((f"zdjecia/{a['zdjecia'][0]['plik']}" for a in auta if a["zdjecia"]), None)
    global OPINIE
    OPINIE = wczytaj_opinie()
    zapisz("index.html", glowna(auta, licytacje))
    for m in MODELE:
        zapisz(f"{m['slug']}/index.html", strona_modelu(m, auta, licytacje))
    zapisz("kalkulator-importu-z-usa/index.html", strona_kalkulatora())
    zapisz("polityka-prywatnosci/index.html", strona_prywatnosci())
    zapisz("o-nas/index.html", strona_o_nas())
    zapisz("moje-auto/index.html", strona_klienta())
    zapisz("404.html", strona("404.html", "Nie ma takiej strony | Fordy z USA", "Nie ma takiej strony.",
                              '<main class="wrap" id="tresc"><section><h1>Nie ma takiej strony</h1><p>To auto mogło się już sprzedać. <a href="' + ADRES + '/">Zobacz aktualną ofertę</a>.</p></section></main>', ADRES + "/", indeksuj=False))
    for plik in ["styl.css", "strona.js", "klient.js"]:
        shutil.copy(ZRODLA / plik, WWW / plik)
    shutil.copytree(ZRODLA / "fonty", WWW / "fonty", dirs_exist_ok=True)  # Barlow z własnego serwera (bez Google Fonts)
    for plik in ["licytacje.js", "kalkulator-dane.js", "obliczenia.js"]:  # generowane przez kalkulator (serwer.py, zbuduj.py)
        if (TU / plik).exists():
            shutil.copy(TU / plik, WWW / plik)
    adresy = [""] + [f"auto/{a['slug']}/" for a in auta] + [m["slug"] + "/" for m in MODELE] + ["kalkulator-importu-z-usa/", "o-nas/"]
    if ADRES:
        # bez lastmod: data „dziś” przy każdej przebudowie byłaby nieprawdziwa, a Google ignoruje takie daty
        zapisz("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "".join(f"  <url><loc>{ADRES}/{u}</loc></url>\n" for u in adresy) + "</urlset>\n")
    zapisz("robots.txt", "User-agent: *\nAllow: /\n" + (f"Sitemap: {ADRES}/sitemap.xml\n" if ADRES else ""))
    print(f"OK: {len(auta)} aut, {sum(len(a['zdjecia']) for a in auta)} zdjęć, {len(adresy)} stron → {WWW}" + ("" if ADRES else " (bez domeny: brak sitemap.xml i linków kanonicznych)"))


if __name__ == "__main__":
    main()
