// Fordy z USA – skrypt wszystkich stron. Treść (auta, modele, FAQ) jest już w HTML z zbuduj.py (ważne dla Google);
// tu tylko: filtr statusów, galeria, formularze (zapis do Supabase przez wyslij_zapytanie), kalkulator i okazje z licytacji.
const SUPA_URL = "https://ubephfycwzffrlsqunjl.supabase.co";
const SUPA_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InViZXBoZnljd3pmZnJsc3F1bmpsIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcxMDA1MzYsImV4cCI6MjExMjY3NjUzNn0.rnLNZ06VVjpjgnMiwAYHDxkky4LXIkGq_w1-_jVzETs";
const TEL = "+48736768158";
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const zl = x => Math.round(x).toLocaleString("pl-PL", { useGrouping: "always" });
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

// ---------- filtr statusów (strona główna) ----------
const liczniki = $("#counts");
if (liczniki) liczniki.addEventListener("click", e => {
  const b = e.target.closest(".count");
  if (!b) return;
  for (const x of $$(".count", liczniki)) x.setAttribute("aria-pressed", String(x === b));
  const f = b.dataset.f;
  for (const k of $$("#lista .car")) k.hidden = !!f && k.dataset.status !== f;
  $("#oferta-tytul").textContent = b.dataset.tytul;
});

// ---------- galeria (strona auta) ----------
const galeria = $(".galeria");
if (galeria) {
  const zdj = JSON.parse(galeria.dataset.zdjecia);
  let nr = 0;
  const dlg = $("#powiekszenie");
  const pokaz = i => {
    nr = (i + zdj.length) % zdj.length;
    $(".glowne img", galeria).src = zdj[nr].url;
    $("figcaption", galeria).textContent = zdj[nr].podpis;
    $$(".miniatury button", galeria).forEach((b, j) => b.setAttribute("aria-current", String(j === nr)));
    if (dlg.open) { $("img", dlg).src = zdj[nr].url; $(".licznik", dlg).textContent = `${nr + 1} / ${zdj.length}`; }
  };
  $$(".miniatury button", galeria).forEach((b, j) => b.addEventListener("click", () => pokaz(j)));
  $(".glowne", galeria).addEventListener("click", () => { dlg.showModal(); pokaz(nr); });
  $("[data-poprz]", dlg).addEventListener("click", () => pokaz(nr - 1));
  $("[data-nast]", dlg).addEventListener("click", () => pokaz(nr + 1));
  $("[data-zamknij]", dlg).addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", e => { if (e.target === dlg) dlg.close(); });
  dlg.addEventListener("keydown", e => { if (e.key === "ArrowLeft") pokaz(nr - 1); if (e.key === "ArrowRight") pokaz(nr + 1); });
  let x0 = null;  // przesuwanie palcem
  dlg.addEventListener("touchstart", e => { x0 = e.touches[0].clientX; }, { passive: true });
  dlg.addEventListener("touchend", e => { if (x0 == null) return; const d = e.changedTouches[0].clientX - x0; if (Math.abs(d) > 50) pokaz(nr + (d < 0 ? 1 : -1)); x0 = null; });
}

// udostępnianie linku do auta (telefon: menu systemu, komputer: kopiuj)
for (const b of $$("[data-udostepnij]")) b.addEventListener("click", async () => {
  const dane = { title: document.title, url: location.href };
  try {
    if (navigator.share) await navigator.share(dane);
    else { await navigator.clipboard.writeText(location.href); b.textContent = "Link skopiowany ✓"; }
  } catch {}
});

// ---------- formularze ----------
// <form data-typ="szukam|aukcja|oddzwon|powiadom|finansowanie|auto" data-auto="id?">: pola imie, telefon, reszta → treść.
for (const z of $$(".zakladki")) z.addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  for (const x of $$("button", z)) { x.setAttribute("aria-selected", String(x === b)); $("#" + x.getAttribute("aria-controls")).hidden = x !== b; }
});
for (const f of $$("form[data-typ]")) f.addEventListener("submit", async e => {
  e.preventDefault();
  const wynik = $(".wynik", f), przycisk = $("button[type=submit]", f);
  if (f.elements.www && f.elements.www.value) { wynik.className = "wynik ok"; wynik.textContent = "Dziękujemy!"; f.reset(); return; }  // pułapka na boty
  const tresc = $$("[data-tresc]", f).filter(el => el.value.trim()).map(el => (el.dataset.tresc ? el.dataset.tresc + ": " : "") + el.value.trim()).join("\n");
  const cyfry = f.elements.telefon.value.replace(/\D/g, "");
  if (cyfry.length < 9) { wynik.className = "wynik blad"; wynik.textContent = "Podaj numer telefonu (9 cyfr)."; return; }
  przycisk.disabled = true; wynik.className = "wynik"; wynik.textContent = "Wysyłam…";
  try {
    const odp = await fetch(SUPA_URL + "/rest/v1/rpc/wyslij_zapytanie", {
      method: "POST", headers: { apikey: SUPA_KEY, Authorization: "Bearer " + SUPA_KEY, "Content-Type": "application/json" },
      body: JSON.stringify({ typ: f.dataset.typ, telefon: f.elements.telefon.value, imie: f.elements.imie ? f.elements.imie.value : null,
                             tresc: tresc || null, auto_id: f.dataset.auto || null }) });
    if (!odp.ok) throw new Error(odp.status);
    wynik.className = "wynik ok"; wynik.textContent = f.dataset.dzieki || "Dziękujemy! Oddzwonimy najszybciej, jak to możliwe.";
    f.reset();
  } catch {
    wynik.className = "wynik blad";
    wynik.innerHTML = `Nie udało się wysłać. Zadzwoń: <a href="tel:${TEL}">736 768 158</a>.`;
  } finally { przycisk.disabled = false; }
});

// ---------- kalkulator importu (strona /kalkulator-importu-z-usa/) ----------
// Te same obliczenia co zakładka „Dla klienta” w panelu kosztów (obliczenia.js): trasa przez Gdynię, odprawa na firmę z VAT.
// Dopłaty dla klienta jak KLIENT w rozszerzenie/panel.js; transport z Gdyni + tłumaczenie + przegląd razem 1200 zł.
const KLIENT = { oplaty: 150, transport: 250, prowizja: 3000 }, DILER = 150, ODPRAWA_G = 2000, PL_RAZEM = 1200, VAT = 23;  // cło z pola „Kraj produkcji”: 10% albo 0% (auta z USA od 07.2026, rozp. UE 2026/1455)
const kalk = $("#kalkulator");
if (kalk && typeof KALK !== "undefined") {
  const pole = n => kalk.elements[n];
  const lista = $("#placowki");
  const typy = { car: 1, suv: 2, pickup: 3 };
  const wypelnijPlacowki = () => { lista.innerHTML = KALK.placowki[pole("aukcja").value].map(p => `<option value="${esc(p[0])}">`).join(""); };
  wypelnijPlacowki();
  const kursy = fetch("https://api.nbp.pl/api/exchangerates/rates/a/usd/?format=json").then(r => r.json())
    .then(d => { if (!pole("kurs").value) pole("kurs").value = (d.rates[0].mid + 0.02).toFixed(4); }).catch(() => {});
  const przelicz = () => {
    const wyn = $("#kalk-wynik");
    const cena = Math.max(0, parseFloat(pole("cena").value) || 0), kurs = parseFloat(String(pole("kurs").value).replace(",", ".")) || 0;
    const p = KALK.placowki[pole("aukcja").value].find(x => x[0] === pole("placowka").value.trim());
    const transport = p ? p[typy[pole("typ").value]] : null;
    if (!cena || !kurs || transport == null) {
      wyn.innerHTML = `<p class="muted">${!cena ? "Wpisz cenę auta na aukcji." : !p ? "Wybierz placówkę aukcji z listy (miasto i stan, np. „Atlanta East - Georgia”)." : transport == null ? "Dla tej placówki i typu auta nie mamy ceny transportu – zadzwoń, wycenimy." : "Wpisz kurs dolara."}</p>`;
      return;
    }
    const oplaty = oplatyAukcyjne(KALK.oplaty[pole("aukcja").value], cena, "live");
    const t = obliczTrase({ cena, oplaty, diler: DILER + KLIENT.oplaty + KLIENT.transport, ladowy: transport, morski: 0, kurs, cloPct: parseFloat(pole("clo").value),
      akcyzaPct: parseFloat(pole("akcyza").value), vatPct: VAT, odprawa: ODPRAWA_G, vatOdprawyPct: VAT, transportPl: PL_RAZEM, tlumaczenie: 0, przeglad: 0,
      prowizja: KLIENT.prowizja });
    const sumaOplat = oplaty.reduce((s, [, k]) => s + k, 0);
    const w = (n, v, j = "zł") => `<tr><td>${n}</td><td>${zl(v)} ${j}</td></tr>`;
    wyn.innerHTML = `<table class="tabela"><tr><th>Pozycja</th><th>Kwota</th></tr>
      ${w("Cena auta na aukcji", cena, "$")}
      ${w("Opłaty aukcyjne i obsługa dilera w USA", sumaOplat + DILER + KLIENT.oplaty, "$")}
      ${w("Transport do portu w USA i statkiem do Gdyni", transport + KLIENT.transport, "$")}
      ${w(`Razem w USA (kurs ${kurs.toFixed(4)} zł)`, t.usaPln)}
      ${w(`Cło ${pole("clo").value}%`, t.clo)}
      ${w("Akcyza", t.akcyza)}
      ${w("VAT 23%", t.vat)}
      ${w("Odprawa i rozładunek kontenera w Gdyni (z VAT)", t.odprawa + t.vatOdprawy)}
      ${w("Transport z Gdyni, tłumaczenie dokumentów, przegląd", PL_RAZEM)}
      ${w("Nasza prowizja", KLIENT.prowizja)}
    </table>
    <div class="suma"><span>Razem, auto pod domem</span><b>${zl(t.razemZVat)} zł</b></div>
    <p class="muted" style="font-size:.88rem">Szacunek dla auta w stanie z aukcji (bez naprawy). Opłaty aukcyjne wg cenników Copart/IAAI, kurs NBP + 2 gr.
      Dokładną wycenę konkretnego auta dostaniesz od nas przed licytacją.</p>`;
  };
  kalk.addEventListener("input", przelicz);
  pole("aukcja").addEventListener("change", () => { pole("placowka").value = ""; wypelnijPlacowki(); przelicz(); });
  kursy.then(przelicz);
  przelicz();
}

// ---------- okazje z licytacji (strona główna, licytacje.js z obserwowanych Copart/IAAI) ----------
const okazje = $("#licytacje-lista");
if (okazje) {
  const dzis = new Date().toISOString().slice(0, 10);
  const akt = (typeof LICYTACJE !== "undefined" ? LICYTACJE : []).filter(l => !l.licytacja || l.licytacja >= dzis)
    .sort((a, b) => (a.licytacja || "9999").localeCompare(b.licytacja || "9999"));
  // pierwsze 6 (najbliższe licytacje), reszta po kliknięciu – na telefonie 16 kart to kilka metrów przewijania
  const NA_START = 6;
  if (akt.length) okazje.innerHTML = akt.map((l, i) => {
    const data = l.licytacja ? new Date(l.licytacja + "T12:00").toLocaleDateString("pl-PL", { weekday: "short", day: "numeric", month: "short" }) : "";
    const nazwa = `${l.marka || ""} ${l.model || ""}`.trim();
    const spec = [l.rok, [l.silnik, l.moc ? l.moc + " KM" : ""].filter(Boolean).join(" "), l.naped].filter(Boolean).join(" · ");
    const wiersz = (t, v) => v ? `<dt>${t}</dt><dd>${esc(v)}</dd>` : "";
    return `<article class="car"${i >= NA_START ? " hidden" : ""}>
      <div class="photo">${l.zdjecie ? `<img src="${esc(l.zdjecie)}" alt="${esc(nazwa)} ${esc(l.rok)}" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">` : ""}<div class="chipy"><span class="chip s-transport">Licytacja${data ? " · " + esc(data) : ""}</span></div></div>
      <div class="car-body">
        <div><h3>${esc(nazwa)} <span class="muted">${esc(l.wersja)}</span></h3><div class="spec">${esc(spec)}</div></div>
        <dl>${wiersz("Przebieg", l.przebieg ? l.przebieg + " tys. km" : "")}${wiersz("Uszkodzenie", l.uszkodzenie)}${wiersz("Stan", l.stan)}${wiersz("Lokalizacja", l.lokalizacja)}</dl>
        ${l.cena ? `<div class="ceny"><div class="cena"><span>Pod domem</span><b>${esc(l.cena)}</b></div><small>szacunkowo, po wszystkich opłatach z akcyzą</small></div>` : `<div class="cena-tel">Cena na telefon</div>`}
        <div class="actions"><a class="btn btn-primary" href="tel:${TEL}">Zadzwoń</a><a class="btn btn-line" href="https://wa.me/48736768158?text=${encodeURIComponent(`Dzień dobry, pytam o okazję z licytacji: ${nazwa} ${l.rok || ""}${data ? ", licytacja " + data : ""}`)}" target="_blank" rel="noopener">Zapytaj</a></div>
      </div></article>`;
  }).join("");
  if (akt.length > NA_START) {
    const b = document.createElement("button");
    b.className = "btn btn-line"; b.type = "button"; b.style.marginTop = "14px";
    b.textContent = `Pokaż wszystkie (${akt.length})`;
    b.addEventListener("click", () => { for (const k of $$(".car[hidden]", okazje)) k.hidden = false; b.remove(); });
    okazje.after(b);
  }
}
