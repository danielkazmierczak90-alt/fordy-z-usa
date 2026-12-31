// Fordy z USA – skrypt wszystkich stron. Treść (auta, modele, FAQ) jest już w HTML z zbuduj.py (ważne dla Google);
// tu tylko: filtr statusów, galeria, formularze (zapis do Supabase przez wyslij_zapytanie), kalkulator i okazje z licytacji.
const SUPA_URL = "https://ubephfycwzffrlsqunjl.supabase.co";
const SUPA_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InViZXBoZnljd3pmZnJsc3F1bmpsIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcxMDA1MzYsImV4cCI6MjExMjY3NjUzNn0.rnLNZ06VVjpjgnMiwAYHDxkky4LXIkGq_w1-_jVzETs";
const TEL = "+48736768158";
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const zl = x => Math.round(x).toLocaleString("pl-PL", { useGrouping: "always" });
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

// ---------- menu ☰ (telefon): bez JS menu zostaje widoczne (klasa js ukrywa je w CSS) ----------
document.documentElement.classList.add("js");
const menuPrz = $(".menu-przycisk");
if (menuPrz) {
  const nag = menuPrz.closest(".naglowek");
  const ustaw = otw => { nag.classList.toggle("otwarte", otw); menuPrz.setAttribute("aria-expanded", String(otw)); menuPrz.firstElementChild.textContent = otw ? "✕" : "☰"; };
  menuPrz.addEventListener("click", () => ustaw(!nag.classList.contains("otwarte")));
  $("#menu").addEventListener("click", e => { if (e.target.closest("a")) ustaw(false); });
  document.addEventListener("keydown", e => { if (e.key === "Escape") ustaw(false); });
}

// ---------- trasa w banerze (strona główna): przystanek pokazuje tylko auta na tym etapie, drugie kliknięcie – wszystkie ----------
// chip „Pokaż wszystkie ✕” przy nagłówku listy zdejmuje filtr (to samo co drugie kliknięcie przystanku)
const trasa = $("#trasa"), filtrEtapu = $("#filtr-etapu");
if (trasa) trasa.addEventListener("click", e => {
  const b = e.target.closest(".przystanek");
  if (!b) return;
  const wlacz = b.getAttribute("aria-pressed") !== "true";
  for (const x of $$(".przystanek", trasa)) x.setAttribute("aria-pressed", String(wlacz && x === b));
  const wiecej = $("#lista + .pokaz-wszystkie"), limit = +$("#lista").dataset.limit || Infinity;
  $$("#lista .car").forEach((k, i) => { k.hidden = wlacz ? k.dataset.etap !== b.dataset.e : !!wiecej && i >= limit; });
  if (wiecej) wiecej.style.display = wlacz ? "none" : "";  // .btn ma display, więc samo hidden nie działa
  $("#oferta-tytul").textContent = wlacz ? b.dataset.tytul : "Wszystkie auta";
  filtrEtapu.hidden = !wlacz;
  filtrEtapu.setAttribute("aria-label", wlacz ? "Usuń filtr „" + b.dataset.tytul + "” i pokaż wszystkie auta" : "Pokaż wszystkie auta");
  if (wlacz) $("#oferta").scrollIntoView();
});
if (filtrEtapu) filtrEtapu.addEventListener("click", () => $(".przystanek[aria-pressed=true]", trasa).click());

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

// ---------- zdjęcia okazji z licytacji (karta: strzałki i przesuwanie palcem, kliknięcie = powiększenie) ----------
let dlgOkazji = null;
for (const img of $$(".photo img[data-zdjecia]")) {
  const zdj = JSON.parse(img.dataset.zdjecia), foto = img.parentElement, licznik = $(".n", foto);
  let nr = 0;
  const pokaz = i => {
    nr = (i + zdj.length) % zdj.length;
    const iaai = zdj[nr].includes("vis.iaai.com");  // pasek z numerem auta na dole zdjęć IAAI: ucinany w CSS
    img.onerror = null; img.src = zdj[nr]; img.classList.toggle("iaai", iaai); licznik.textContent = `${nr + 1} / ${zdj.length}`;
    if (dlgOkazji && dlgOkazji.open && dlgOkazji.pokaz === pokaz) { const d = $("img", dlgOkazji); d.src = zdj[nr]; d.classList.toggle("iaai", iaai); $(".licznik", dlgOkazji).textContent = licznik.textContent; }
  };
  $(".poprz", foto).addEventListener("click", () => pokaz(nr - 1));
  $(".nast", foto).addEventListener("click", () => pokaz(nr + 1));
  let x0 = null, przesunieto = false;
  foto.addEventListener("touchstart", e => { x0 = e.touches[0].clientX; }, { passive: true });
  foto.addEventListener("touchend", e => {
    if (x0 == null) return;
    const d = e.changedTouches[0].clientX - x0; x0 = null;
    if (Math.abs(d) > 50) { pokaz(nr + (d < 0 ? 1 : -1)); przesunieto = true; setTimeout(() => { przesunieto = false; }, 400); }
  });
  img.style.cursor = "zoom-in";
  img.addEventListener("click", () => {
    if (przesunieto) return;
    if (!dlgOkazji) {
      dlgOkazji = document.createElement("dialog");
      dlgOkazji.setAttribute("aria-label", "Zdjęcia");
      dlgOkazji.innerHTML = '<div class="dlg-pasek"><span class="licznik" aria-live="polite"></span><span><button class="btn" data-poprz aria-label="Poprzednie">‹</button> <button class="btn" data-nast aria-label="Następne">›</button> <button class="btn" data-zamknij>Zamknij</button></span></div><img alt="" referrerpolicy="no-referrer">';
      document.body.append(dlgOkazji);
      $("[data-poprz]", dlgOkazji).addEventListener("click", () => dlgOkazji.pokaz(dlgOkazji.nr() - 1));
      $("[data-nast]", dlgOkazji).addEventListener("click", () => dlgOkazji.pokaz(dlgOkazji.nr() + 1));
      $("[data-zamknij]", dlgOkazji).addEventListener("click", () => dlgOkazji.close());
      dlgOkazji.addEventListener("click", e => { if (e.target === dlgOkazji) dlgOkazji.close(); });
      dlgOkazji.addEventListener("keydown", e => { if (e.key === "ArrowLeft") dlgOkazji.pokaz(dlgOkazji.nr() - 1); if (e.key === "ArrowRight") dlgOkazji.pokaz(dlgOkazji.nr() + 1); });
      let x1 = null;
      dlgOkazji.addEventListener("touchstart", e => { x1 = e.touches[0].clientX; }, { passive: true });
      dlgOkazji.addEventListener("touchend", e => {
        if (x1 == null) return;
        const d = e.changedTouches[0].clientX - x1; x1 = null;
        if (Math.abs(d) > 50) dlgOkazji.pokaz(dlgOkazji.nr() + (d < 0 ? 1 : -1));
      });
    }
    dlgOkazji.pokaz = pokaz; dlgOkazji.nr = () => nr;
    $("img", dlgOkazji).alt = img.alt;
    dlgOkazji.showModal(); pokaz(nr);
  });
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
// Klientom sprowadzamy tylko przez Rotterdam (decyzja użytkownika 2026-12-15): te same obliczenia co zakładka „Dla klienta”
// w panelu kosztów (obliczRotterdamKlient i stawki KLIENT_NL z obliczenia.js). Cło 10% i VAT 21% od wartości celnej
// (Razem w USA) oraz odprawa 500 € pokazane w euro; akcyza i tłumaczenie do zaznaczenia.
const CLO = 10, VAT = 23, ODPRAWA_EUR = 500;
const kalk = $("#kalkulator");
if (kalk && typeof KALK !== "undefined") {
  const pole = n => kalk.elements[n];
  const lista = $("#placowki");
  const typy = { car: 1, suv: 2, pickup: 3 };
  const eur = x => x.toLocaleString("pl-PL", { maximumFractionDigits: 0, useGrouping: "always" });
  const wypelnijPlacowki = () => { lista.innerHTML = KALK.placowki[pole("aukcja").value].map(p => `<option value="${esc(p[0])}">`).join(""); };
  wypelnijPlacowki();
  const nbp = w => fetch(`https://api.nbp.pl/api/exchangerates/rates/a/${w}/?format=json`).then(r => r.json())
    .then(d => { if (!pole("kurs_" + w).value) pole("kurs_" + w).value = d.rates[0].mid.toFixed(4); }).catch(() => {});
  const kursy = Promise.all([nbp("usd"), nbp("eur")]);
  const liczba = n => parseFloat(String(pole(n).value).replace(",", ".")) || 0;
  let wybrane = null;  // auto z wyszukiwarki (do wiadomości na WhatsApp)
  // Wartość celna (pomysł z dreambid.pl, własne teksty): pasek „Wartość celna do odprawy” pod sumą (ⓘ, „Zmień wartość celną ›”, uwaga do zamknięcia)
  // i pole „Wartość celna” w sekcji odprawy; wpisana kwota ($) to podstawa cła i VAT. Zmiana ceny, aukcji, placówki lub typu ją kasuje.
  let wcReczna = null;
  const WC_INFO = "Liczymy cło i VAT od pełnej wartości celnej – tak, jak powinien je naliczyć celnik. Kwota w kalkulatorze nie jest więc sztucznie zaniżona.";
  const WC_RYZYKO = "Jeśli gdzie indziej to samo auto wychodzi dużo taniej, zapytaj, od jakiej wartości celnej liczono cło i VAT. Za zaniżoną wartość odpowiada właściciel auta.";
  const WC_OPIS = "Cena auta, opłaty aukcyjne i transport aż do Rotterdamu. Cło to 10% tej kwoty, a VAT 21% liczy się od kwoty razem z cłem.";
  let wcZamknieta = false;
  try { wcZamknieta = localStorage.getItem("kalkWartoscCelnaZamknieta") === "1"; } catch {}
  const info = (tytul, tekst) => `<details class="info"><summary aria-label="${esc(tytul)}">i</summary><p><b>${esc(tytul)}</b><br>${esc(tekst)}</p></details>`;
  const przelicz = () => {
    const wyn = $("#kalk-wynik");
    const cena = Math.max(0, liczba("cena")), kurs = liczba("kurs_usd"), kursEur = liczba("kurs_eur");
    const lista = KALK.placowki[pole("aukcja").value], kol = typy[pole("typ").value];
    const p = lista.find(x => x[0].toLowerCase() === pole("placowka").value.trim().toLowerCase());
    // bez wybranej placówki: mediana transportu ze wszystkich placówek (oznaczona jako przybliżona)
    const mediana = (() => { const t = lista.map(x => x[kol]).filter(x => x != null).sort((a, b) => a - b); return t[Math.floor(t.length / 2)]; })();
    const transport = p ? p[kol] : mediana;
    if (!cena || !kurs || !kursEur || transport == null) {
      wyn.innerHTML = `<p class="muted">${!cena ? "Wpisz cenę auta na aukcji albo wyszukaj auto." : transport == null ? "Dla tej placówki i typu auta nie mamy ceny transportu – zadzwoń, wycenimy." : "Wpisz kursy dolara i euro."}</p>`;
      return;
    }
    const zAkcyza = pole("z_akcyza").checked, zTlum = pole("z_tlum").checked, zPrzeglad = pole("z_przeglad").checked;
    const oplaty = oplatyAukcyjne(KALK.oplaty[pole("aukcja").value], cena, "live");
    const t = obliczRotterdamKlient({ cena, oplaty, diler: KLIENT_NL.diler + KLIENT_NL.transport, ladowy: transport, morski: 0,
      kurs, kursEur, cloPct: CLO, akcyzaPct: parseFloat(pole("akcyza").value), vatPct: VAT, transportPl: KLIENT_NL.transportPl,
      tlumaczenie: zTlum ? KLIENT_NL.tlumaczenie : 0, przeglad: zPrzeglad ? KLIENT_NL.przeglad : 0, prowizja: prowizjaKlientaNl(), naprawa: 0, ...(zAkcyza ? {} : { akcyzaKwota: 0 }),
      ...(wcReczna != null ? { wartoscCelnaUsd: wcReczna } : {}) });
    const sumaOplat = oplaty.reduce((s, [, k]) => s + k, 0);
    const [cloE, vatE] = [t.clo / kursEur, t.vat / kursEur];
    const w = (n, v, j = "zł") => `<tr><td>${n}</td><td>${zl(v)} ${j}</td></tr>`;
    const we = (n, v) => `<tr><td>${n}</td><td>${eur(v)} €</td></tr>`;
    const naglowek = n => `<tr><th colspan="2">${n}</th></tr>`;
    wyn.innerHTML = `<table class="tabela">
      ${naglowek("W USA")}
      ${w("Cena auta na aukcji", cena, "$")}
      ${w("Opłaty aukcyjne w USA", sumaOplat, "$")}
      ${w(p ? "Transport do portu w USA i statkiem do Rotterdamu" : "Transport do Rotterdamu (przybliżony – wybierz placówkę)", transport + KLIENT_NL.diler + KLIENT_NL.transport, "$")}
      <tr class="pod"><td>Razem w USA</td><td>${zl(t.sumaUsd)} $ · ${zl(t.usaPln)} zł</td></tr>
      ${naglowek("Odprawa celna w Holandii")}
      <tr class="wc"><td><span class="wc-etykieta"><label for="kalk-wc">Wartość celna</label>${info("Co składa się na wartość celną", WC_OPIS)}</span></td>
        <td><span class="wc-pole"><input id="kalk-wc" type="text" inputmode="numeric" autocomplete="off" value="${zl(t.wartoscCelnaUsd)}" aria-describedby="kalk-wc-opis"> $</span></td></tr>
      ${we("Cło 10% wartości celnej", cloE)}
      ${we("VAT 21% (od wartości celnej z cłem)", vatE)}
      ${we("Agencja celna", ODPRAWA_EUR)}
      <tr class="pod"><td>Razem (kurs euro ${kursEur.toFixed(4)} zł)</td><td>${eur(cloE + vatE + ODPRAWA_EUR)} € · ${zl(t.clo + t.vat + t.odprawa)} zł</td></tr>
      ${naglowek("W Polsce")}
      ${w("Transport z Rotterdamu pod dom", KLIENT_NL.transportPl)}
      ${zTlum ? w("Tłumaczenie dokumentów", KLIENT_NL.tlumaczenie) : ""}
      ${zPrzeglad ? w("Przegląd rozszerzony", KLIENT_NL.przeglad) : ""}
      ${zAkcyza ? w("Akcyza (szacunek – kwotę ustala urząd skarbowy)", t.akcyza) : ""}
      ${w(`Nasza prowizja (${zl(KLIENT_NL.prowizjaNetto)} zł netto + VAT 23%)`, t.prowizja)}
    </table>
    <div class="suma"><span>Razem, auto pod domem</span><b>${zl(t.razemZVat)} zł</b></div>
    <div class="celna${wcZamknieta ? "" : " glosna"}">
      <div class="celna-gora"><span>${wcReczna != null ? "Wartość celna (zmieniona)" : "Wartość celna do odprawy"}</span><b>${zl(t.wartoscCelnaUsd)} $</b>${info("Dlaczego pełna wartość celna", WC_INFO)}
        <button type="button" class="celna-link" data-wc-link>Zmień wartość celną ›</button>
        ${wcZamknieta ? "" : `<button type="button" class="celna-zamknij" data-wc-zamknij aria-label="Zamknij">×</button>`}</div>
      ${wcZamknieta ? "" : `<p>${WC_RYZYKO}</p>`}
      <p class="sr" id="kalk-wc-opis">${WC_OPIS}</p>
    </div>
    <div class="actions"><a class="btn btn-wa" target="_blank" rel="noopener" href="https://wa.me/48736768158?text=${encodeURIComponent(`Dzień dobry, policzyłem w kalkulatorze: ${wybrane ? wybrane.opis + ", " : ""}${pole("aukcja").value === "iaai" ? "IAAI" : "Copart"}, ${zl(cena)} $${p ? ", " + p[0] : ""}${wcReczna != null ? `, wartość celna ${zl(wcReczna)} $` : ""} – ok. ${zl(t.razemZVat)} zł pod domem. Proszę o dokładną wycenę.`)}"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M12 2a10 10 0 0 0-8.7 14.9L2 22l5.3-1.3A10 10 0 1 0 12 2zm0 18a8 8 0 0 1-4.1-1.1l-.3-.2-3.1.8.8-3-.2-.3A8 8 0 1 1 12 20z"/></svg>Wyślij nam – policzymy dokładnie</a>
      <a class="btn btn-line" href="../#zamowienie">Znajdźcie mi auto</a></div>`;
  };

  const wynikEl = $("#kalk-wynik");
  wynikEl.addEventListener("input", e => {
    if (e.target.id !== "kalk-wc") return;
    const tekst = e.target.value, kursor = e.target.value.length - e.target.selectionEnd;
    const v = parseInt(tekst.replace(/\D/g, ""), 10);
    wcReczna = Number.isFinite(v) ? v : null;
    przelicz();
    const nowe = $("#kalk-wc");  // przywróć pisanie w nowym polu (tabela przerysowana)
    if (nowe) { nowe.value = tekst; nowe.focus(); const k = Math.max(0, tekst.length - kursor); nowe.setSelectionRange(k, k); }
  });
  wynikEl.addEventListener("click", e => {
    if (e.target.closest("[data-wc-zamknij]")) {
      wcZamknieta = true;
      try { localStorage.setItem("kalkWartoscCelnaZamknieta", "1"); } catch {}
      przelicz();
    } else if (e.target.closest("[data-wc-link]")) {
      const wc = $("#kalk-wc");
      wc.scrollIntoView({ behavior: "smooth", block: "center" });
      wc.focus({ preventScroll: true }); wc.select();
      const wiersz = wc.closest("tr");
      wiersz.classList.remove("podswietl"); void wiersz.offsetWidth; wiersz.classList.add("podswietl");
    }
  });

  // ---- wyszukiwarka: okazje z licytacji (licytacje.js) po marce, modelu, roku, VIN, numerze lotu albo linku ----
  // VIN i numery lotów są w licytacje.js tylko jako skróty SHA-256 (kalk.h), więc porównujemy skróty.
  const dzisK = new Date().toLocaleDateString("sv-SE");
  const okazje = (typeof LICYTACJE !== "undefined" ? LICYTACJE : []).filter(l => l.kalk && (!l.licytacja || l.licytacja >= dzisK));
  const nazwaAuta = l => [l.rok, l.marka, l.model, l.wersja].filter(Boolean).join(" ");
  const skrot = async x => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(x)))]
    .slice(0, 8).map(b => b.toString(16).padStart(2, "0")).join("");
  const wyniki = $("#kalk-wyniki"), wybraneEl = $("#kalk-auto");
  const wybierz = l => {
    const k = l.kalk;
    pole("aukcja").value = k.a; wypelnijPlacowki();
    pole("placowka").value = k.p; pole("typ").value = k.t;
    const ak = [...pole("akcyza").options].find(o => +o.value === k.ak);
    if (ak) pole("akcyza").value = ak.value;
    if (k.c) pole("cena").value = k.c;
    wcReczna = null;
    wybrane = { opis: [nazwaAuta(l), l.lokalizacja, l.licytacja ? "licytacja " + l.licytacja : ""].filter(Boolean).join(", ") };
    wybraneEl.innerHTML = `<div class="kalk-wybrane">${l.zdjecie ? `<img src="${esc(l.zdjecie)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : ""}
      <div><b>${esc(nazwaAuta(l))}</b><span class="muted">${esc([l.silnik, l.przebieg ? l.przebieg + " tys. km" : "", l.uszkodzenie ? "uszkodzenie: " + l.uszkodzenie : "", l.lokalizacja].filter(Boolean).join(" · "))}</span>
      <span class="muted">Cena wpisana orientacyjnie – zmień ją na kwotę, za którą chcesz kupić.</span></div></div>`;
    wyniki.innerHTML = "";
    przelicz();
  };
  const pokazWyniki = (lista, uwaga = "") => {
    wyniki.innerHTML = (uwaga ? `<p class="muted">${uwaga}</p>` : "") + lista.slice(0, 8).map(l => `<button type="button" class="kalk-wynik" data-i="${okazje.indexOf(l)}">
      ${l.zdjecie ? `<img src="${esc(l.zdjecie)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : ""}
      <span><b>${esc(nazwaAuta(l))}</b><span class="muted">${esc([l.lokalizacja, l.licytacja ? "licytacja " + l.licytacja : "", l.cena ? "ok. " + l.cena : ""].filter(Boolean).join(" · "))}</span></span></button>`).join("");
  };
  wyniki.addEventListener("click", e => { const b = e.target.closest(".kalk-wynik"); if (b) wybierz(okazje[+b.dataset.i]); });
  let nrSzukania = 0;
  const szukaj = async () => {
    const q = pole("szukaj").value.trim(), nr = ++nrSzukania;
    if (q.length < 2) { wyniki.innerHTML = ""; return; }
    const link = /copart\.[a-z.]+\/lot\/(\d+)/i.exec(q) || /iaai\.com\/.*?(\d{6,})/i.exec(q);
    const aukcjaZLinku = /copart/i.test(q) ? "copart" : /iaai/i.test(q) ? "iaai" : null;
    const numer = link ? link[1] : (/^[A-HJ-NPR-Z0-9]{17}$/i.test(q) || /^\d{6,}$/.test(q) ? q.toUpperCase() : null);
    if (numer) {
      const h = await skrot(numer);
      if (nr !== nrSzukania) return;
      const l = okazje.find(x => (x.kalk.h || []).includes(h));
      if (l) return wybierz(l);
      if (aukcjaZLinku && pole("aukcja").value !== aukcjaZLinku) { pole("aukcja").value = aukcjaZLinku; pole("placowka").value = ""; wypelnijPlacowki(); przelicz(); }
      const pl = $("[data-link]");
      if (pl && link) pl.value = q;
      wyniki.innerHTML = `<p class="muted">Tego auta nie ma na naszej liście okazji. ${aukcjaZLinku ? `Ustawiliśmy aukcję ${aukcjaZLinku === "iaai" ? "IAAI" : "Copart"} – ` : ""}wpisz cenę i placówkę z ogłoszenia
        albo <a href="#wycena">wyślij nam ${link ? "ten link" : "link"}</a>, a policzymy dokładnie.</p>`;
      return;
    }
    const slowa = q.toLowerCase().split(/\s+/);
    const pasuja = okazje.filter(l => { const t = `${nazwaAuta(l)} ${l.silnik || ""} ${l.lokalizacja || ""}`.toLowerCase(); return slowa.every(s => t.includes(s)); });
    pokazWyniki(pasuja, pasuja.length ? "" : `Nic nie znaleźliśmy wśród ${okazje.length} okazji z licytacji. Wklej link z Copart lub IAAI albo wpisz dane auta ręcznie poniżej.`);
  };
  let zwloka;
  pole("szukaj").addEventListener("input", () => { clearTimeout(zwloka); zwloka = setTimeout(szukaj, 250); });
  pole("szukaj").addEventListener("focus", () => { if (!pole("szukaj").value.trim() && okazje.length) pokazWyniki(okazje, `Okazje z licytacji (${okazje.length}) – wybierz albo wpisz markę, model, VIN, numer lotu lub link:`); });
  pole("szukaj").addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); clearTimeout(zwloka); szukaj(); } });

  let ogloszenie;
  kalk.addEventListener("input", e => {
    if (e.target === pole("szukaj")) return;
    if (["aukcja", "placowka", "typ"].includes(e.target.name)) { wybrane = null; wybraneEl.innerHTML = ""; }
    if (["cena", "aukcja", "placowka", "typ"].includes(e.target.name)) wcReczna = null;  // nowa pełna wartość celna
    przelicz();
    clearTimeout(ogloszenie);
    ogloszenie = setTimeout(() => { const s = $(".suma b"); if (s) $("#kalk-suma").textContent = "Razem, auto pod domem: " + s.textContent; }, 1200);
  });
  pole("aukcja").addEventListener("change", () => { pole("placowka").value = ""; wypelnijPlacowki(); przelicz(); });
  // link „Policz koszt” z karty okazji: #okazja=<skrót>
  const zAdresu = /okazja=([0-9a-f]{16})/.exec(location.hash);
  const zKarty = zAdresu && okazje.find(l => (l.kalk.h || []).includes(zAdresu[1]));
  if (zKarty) wybierz(zKarty);
  kursy.then(przelicz);
  przelicz();
}

// ---------- okazje z licytacji (karty w HTML z zbuduj.py; strona przebudowuje się co godzinę) ----------
// Ukrywa licytacje, które już się odbyły (data lokalna), i pokazuje najwyżej data-limit kart z przyciskiem „Pokaż wszystkie”.
// Licytacja dziś / jutro (data odwiedzającego): „Licytacja · dziś” zamiast daty z HTML.
const dzis = new Date().toLocaleDateString("sv-SE");
const jutroD = new Date(); jutroD.setDate(jutroD.getDate() + 1);
const jutro = jutroD.toLocaleDateString("sv-SE");
// odliczanie do licytacji (termin z rozszerzenia; Copart: start aukcji na żywo, auto wchodzi w jej trakcie)
const odliczanie = () => {
  for (const el of $$(".odliczanie[data-koniec]")) {
    const ms = Date.parse(el.dataset.koniec) - Date.now();
    if (isNaN(ms)) continue;
    const min = Math.floor(ms / 60000), d = Math.floor(min / 1440), h = Math.floor(min % 1440 / 60), m = min % 60;
    el.textContent = ms <= 0 ? " · trwa lub zakończona" : " · za " + (d ? `${d} d ${h} h` : h ? `${h} h ${m} min` : `${m} min`);
    el.classList.toggle("blisko", ms > 0 && ms < 3 * 3600000);
  }
};
odliczanie(); setInterval(odliczanie, 30000);
for (const siatka of $$(".grid[data-limit]")) {
  const karty = $$(".car[data-licytacja]", siatka);
  for (const k of karty) if (k.dataset.licytacja && k.dataset.licytacja < dzis) k.remove();
  for (const k of karty) {
    const chip = $(".s-licytacja", k);
    if (!chip || (k.dataset.licytacja !== dzis && k.dataset.licytacja !== jutro)) continue;
    chip.textContent = "Licytacja · " + (k.dataset.licytacja === dzis ? "dziś" : "jutro");
    chip.classList.toggle("dzis", k.dataset.licytacja === dzis);
  }
  const zostaly = $$(".car", siatka), limit = +siatka.dataset.limit;
  if (!zostaly.length) { if (siatka.id !== "lista") siatka.closest("section").hidden = true; continue; }  // oferta zostaje z komunikatem
  if (zostaly.length <= limit) continue;
  zostaly.forEach((k, i) => { k.hidden = i >= limit; });
  const b = document.createElement("button");
  b.className = "btn btn-line pokaz-wszystkie"; b.type = "button";
  b.textContent = `Pokaż wszystkie (${zostaly.length})`;
  b.addEventListener("click", () => { for (const k of zostaly) k.hidden = false; b.remove(); });
  siatka.after(b);
}
