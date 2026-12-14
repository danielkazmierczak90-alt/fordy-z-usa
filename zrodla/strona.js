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
  const glowne = $(".glowne img", galeria), licznik = $(".glowne .n", galeria);
  const pokaz = i => {
    nr = (i + zdj.length) % zdj.length;
    const alt = $$(".miniatury img", galeria)[nr].alt;
    glowne.srcset = `${zdj[nr].mini} ${zdj[nr].mw}w, ${zdj[nr].url} ${zdj[nr].w}w`; glowne.src = zdj[nr].url; glowne.alt = alt;
    if (licznik) licznik.textContent = `${nr + 1} / ${zdj.length}`;
    $("figcaption", galeria).textContent = zdj[nr].podpis;
    $$(".miniatury button", galeria).forEach((b, j) => b.setAttribute("aria-current", String(j === nr)));
    if (dlg.open) { $("img", dlg).src = zdj[nr].url; $("img", dlg).alt = alt; $(".licznik", dlg).textContent = `${nr + 1} / ${zdj.length}`; }
  };
  $$(".miniatury button", galeria).forEach((b, j) => b.addEventListener("click", () => pokaz(j)));
  let przesunieto = false;
  $(".glowne", galeria).addEventListener("click", () => { if (przesunieto) { przesunieto = false; return; } dlg.showModal(); pokaz(nr); });
  $("[data-poprz]", dlg).addEventListener("click", () => pokaz(nr - 1));
  $("[data-nast]", dlg).addEventListener("click", () => pokaz(nr + 1));
  $("[data-zamknij]", dlg).addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", e => { if (e.target === dlg) dlg.close(); });
  dlg.addEventListener("keydown", e => { if (e.key === "ArrowLeft") pokaz(nr - 1); if (e.key === "ArrowRight") pokaz(nr + 1); });
  for (const el of [dlg, $(".glowne", galeria)]) {  // przesuwanie palcem: w powiększeniu i na zdjęciu głównym
    let x0 = null;
    el.addEventListener("touchstart", e => { x0 = e.touches[0].clientX; }, { passive: true });
    el.addEventListener("touchend", e => {
      if (x0 == null) return;
      const d = e.changedTouches[0].clientX - x0; x0 = null;
      if (Math.abs(d) > 50) { pokaz(nr + (d < 0 ? 1 : -1)); if (el !== dlg) { przesunieto = true; setTimeout(() => { przesunieto = false; }, 400); } }
    });
  }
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
for (const fs of $$("fieldset.f-pola")) fs.disabled = false;  // bez JS formularz nic by nie wysłał (pola zostają wyłączone)
for (const z of $$(".zakladki")) {
  const karty = $$("button", z);
  z.setAttribute("role", "tablist");
  for (const x of karty) { x.setAttribute("role", "tab"); $("#" + x.getAttribute("aria-controls")).setAttribute("role", "tabpanel"); }
  const wybierz = b => {
    for (const x of karty) {
      x.setAttribute("aria-selected", String(x === b)); x.tabIndex = x === b ? 0 : -1;
      $("#" + x.getAttribute("aria-controls")).hidden = x !== b;
    }
  };
  wybierz(karty.find(x => x.getAttribute("aria-selected") === "true") || karty[0]);
  z.addEventListener("click", e => { const b = e.target.closest("button"); if (b) wybierz(b); });
  z.addEventListener("keydown", e => {
    if (!/^Arrow(Left|Right)$/.test(e.key)) return;
    const n = karty[(karty.indexOf(document.activeElement) + (e.key === "ArrowRight" ? 1 : -1) + karty.length) % karty.length];
    n.focus(); wybierz(n);
  });
}
for (const el of $$("[aria-invalid]")) el.removeAttribute("aria-invalid");
document.addEventListener("input", e => { if (e.target.getAttribute && e.target.getAttribute("aria-invalid")) e.target.removeAttribute("aria-invalid"); });
for (const f of $$("form[data-typ]")) f.addEventListener("submit", async e => {
  e.preventDefault();
  const wynik = $(".wynik", f), przycisk = $("button[type=submit]", f);
  if (f.elements.www && f.elements.www.value) { wynik.className = "wynik ok"; wynik.textContent = "Dziękujemy!"; f.reset(); return; }  // pułapka na boty
  for (const el of $$("[data-link]", f)) if (el.value.trim() && !/^https?:\/\//i.test(el.value.trim())) el.value = "https://" + el.value.trim();
  const tresc = $$("[data-tresc]", f).filter(el => el.value.trim()).map(el => (el.dataset.tresc ? el.dataset.tresc + ": " : "") + el.value.trim()).join("\n");
  const cyfry = f.elements.telefon.value.replace(/\D/g, "");
  if (cyfry.length < 9) {
    wynik.className = "wynik blad"; wynik.textContent = "Podaj numer telefonu (9 cyfr).";
    f.elements.telefon.setAttribute("aria-invalid", "true"); f.elements.telefon.focus(); return;
  }
  f.elements.telefon.removeAttribute("aria-invalid");
  przycisk.disabled = true; wynik.className = "wynik"; wynik.textContent = "Wysyłam…";
  try {
    const odp = await fetch(SUPA_URL + "/rest/v1/rpc/wyslij_zapytanie", {
      method: "POST", headers: { apikey: SUPA_KEY, Authorization: "Bearer " + SUPA_KEY, "Content-Type": "application/json" },
      body: JSON.stringify({ typ: f.dataset.typ, telefon: f.elements.telefon.value, imie: f.elements.imie ? f.elements.imie.value : null,
                             tresc: tresc || null, auto_id: f.dataset.auto || null }),
      signal: AbortSignal.timeout ? AbortSignal.timeout(15000) : undefined });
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
const KLIENT = { oplaty: 150, transport: 250, prowizja: 3000 }, DILER = 150, ODPRAWA_G = 2000, PL_RAZEM = 1200, CLO = 10, VAT = 23;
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
    const lista = KALK.placowki[pole("aukcja").value], kol = typy[pole("typ").value];
    const p = lista.find(x => x[0].toLowerCase() === pole("placowka").value.trim().toLowerCase());
    // bez wybranej placówki: mediana transportu ze wszystkich placówek (oznaczona jako przybliżona)
    const mediana = (() => { const t = lista.map(x => x[kol]).filter(x => x != null).sort((a, b) => a - b); return t[Math.floor(t.length / 2)]; })();
    const transport = p ? p[kol] : mediana;
    if (!cena || !kurs || transport == null) {
      wyn.innerHTML = `<p class="muted">${!cena ? "Wpisz cenę auta na aukcji." : transport == null ? "Dla tej placówki i typu auta nie mamy ceny transportu – zadzwoń, wycenimy." : "Wpisz kurs dolara."}</p>`;
      return;
    }
    const oplaty = oplatyAukcyjne(KALK.oplaty[pole("aukcja").value], cena, "live");
    const t = obliczTrase({ cena, oplaty, diler: DILER + KLIENT.oplaty + KLIENT.transport, ladowy: transport, morski: 0, kurs, cloPct: CLO,
      akcyzaPct: parseFloat(pole("akcyza").value), vatPct: VAT, odprawa: ODPRAWA_G, vatOdprawyPct: VAT, transportPl: PL_RAZEM, tlumaczenie: 0, przeglad: 0,
      prowizja: KLIENT.prowizja });
    const sumaOplat = oplaty.reduce((s, [, k]) => s + k, 0);
    const w = (n, v, j = "zł") => `<tr><td>${n}</td><td>${zl(v)} ${j}</td></tr>`;
    wyn.innerHTML = `<table class="tabela"><tr><th>Pozycja</th><th>Kwota</th></tr>
      ${w("Cena auta na aukcji", cena, "$")}
      ${w("Opłaty aukcyjne i obsługa dilera w USA", sumaOplat + DILER + KLIENT.oplaty, "$")}
      ${w(p ? "Transport do portu w USA i statkiem do Gdyni" : "Transport do Gdyni (przybliżony – wybierz placówkę)", transport + KLIENT.transport, "$")}
      ${w(`Razem w USA (kurs ${kurs.toFixed(4)} zł)`, t.usaPln)}
      ${w("Cło 10%", t.clo)}
      ${w("Akcyza", t.akcyza)}
      ${w("VAT 23%", t.vat)}
      ${w("Odprawa i rozładunek kontenera w Gdyni (z VAT)", t.odprawa + t.vatOdprawy)}
      ${w("Transport z Gdyni, tłumaczenie dokumentów, przegląd", PL_RAZEM)}
      ${w("Nasza prowizja", KLIENT.prowizja)}
    </table>
    <div class="suma"><span>Razem, auto pod domem</span><b>${zl(t.razemZVat)} zł</b></div>
    <p class="muted" style="font-size:.88rem">Szacunek dla auta w stanie z aukcji (bez naprawy). Opłaty aukcyjne wg cenników Copart/IAAI, kurs NBP + 2 gr.
      Dokładną wycenę konkretnego auta dostaniesz od nas przed licytacją.</p>
    <div class="actions"><a class="btn btn-wa" target="_blank" rel="noopener" href="https://wa.me/48736768158?text=${encodeURIComponent(`Dzień dobry, policzyłem w kalkulatorze: ${pole("aukcja").value === "iaai" ? "IAAI" : "Copart"}, ${zl(cena)} $${p ? ", " + p[0] : ""} – ok. ${zl(t.razemZVat)} zł pod domem. Proszę o dokładną wycenę.`)}"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2a10 10 0 0 0-8.7 14.9L2 22l5.3-1.3A10 10 0 1 0 12 2zm0 18a8 8 0 0 1-4.1-1.1l-.3-.2-3.1.8.8-3-.2-.3A8 8 0 1 1 12 20z"/></svg>Wyślij nam – policzymy dokładnie</a>
      <a class="btn btn-line" href="../#zamowienie">Znajdźcie mi auto</a></div>`;
  };
  let ogloszenie;
  kalk.addEventListener("input", () => {
    przelicz();
    clearTimeout(ogloszenie);
    ogloszenie = setTimeout(() => { const s = $(".suma b"); if (s) $("#kalk-suma").textContent = "Razem, auto pod domem: " + s.textContent; }, 1200);
  });
  pole("aukcja").addEventListener("change", () => { pole("placowka").value = ""; wypelnijPlacowki(); przelicz(); });
  kursy.then(przelicz);
  przelicz();
}

// ---------- okazje z licytacji (karty w HTML z zbuduj.py; strona przebudowuje się co godzinę) ----------
// Ukrywa licytacje, które już się odbyły (data lokalna), i pokazuje najwyżej data-limit kart z przyciskiem „Pokaż wszystkie”.
const dzis = new Date().toLocaleDateString("sv-SE");
for (const siatka of $$(".grid[data-limit]")) {
  const karty = $$(".car[data-licytacja]", siatka);
  for (const k of karty) if (k.dataset.licytacja && k.dataset.licytacja < dzis) k.remove();
  const zostaly = $$(".car", siatka), limit = +siatka.dataset.limit;
  if (!zostaly.length) { siatka.closest("section").hidden = true; continue; }
  if (zostaly.length <= limit) continue;
  zostaly.forEach((k, i) => { k.hidden = i >= limit; });
  const b = document.createElement("button");
  b.className = "btn btn-line"; b.type = "button"; b.style.marginTop = "14px";
  b.textContent = `Pokaż wszystkie (${zostaly.length})`;
  b.addEventListener("click", () => { for (const k of zostaly) k.hidden = false; b.remove(); });
  siatka.after(b);
}
