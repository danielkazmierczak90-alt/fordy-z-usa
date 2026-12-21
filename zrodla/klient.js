// Strona klienta „Moje auto” (fordyzusa.com/moje-auto/#<kod>): po PIN-ie etap transportu, daty i zdjęcia jego auta.
// Dane z funkcji auto_klienta w Supabase (bez kosztów); zdjęcia podpisywane tokenem sesji (nagłówek x-klient, ważny 2 h).
(() => {
  const SUPA_URL = 'https://ubephfycwzffrlsqunjl.supabase.co';
  const SUPA_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InViZXBoZnljd3pmZnJsc3F1bmpsIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTcxMDA1MzYsImV4cCI6MjExMjY3NjUzNn0.rnLNZ06VVjpjgnMiwAYHDxkky4LXIkGq_w1-_jVzETs';
  const el = document.getElementById('klient');
  const kod = decodeURIComponent(location.hash.slice(1)).trim();
  const esc = s => String(s ?? '').replace(/[<>&"']/g, c => `&#${c.charCodeAt(0)};`);
  const dzis = new Date().toLocaleDateString('sv-SE');
  const data = d => d ? new Date(d + 'T12:00:00').toLocaleDateString('pl-PL', { day: 'numeric', month: 'long', year: 'numeric' }) : '';
  const dniDo = d => Math.round((new Date(d + 'T12:00:00') - new Date(dzis + 'T12:00:00')) / 86400000);
  const pamiec = { get: k => { try { return localStorage.getItem(k); } catch { return null; } },
                   set: (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch {} } };
  const naglowki = (dod = {}) => ({ apikey: SUPA_KEY, Authorization: 'Bearer ' + SUPA_KEY, 'Content-Type': 'application/json', ...dod });
  const KOLEJNOSC = ['kupione', 'usa', 'port_usa', 'statek', 'port_ue', 'odprawione', 'naprawa', 'gotowe', 'sprzedane'];
  const PODPIS = { aukcja: 'Zdjęcia z aukcji w USA', 'atlantic-odbior': 'Odbiór z aukcji', 'atlantic-port': 'W porcie w USA',
                   'atlantic-zaladunek': 'Załadunek do kontenera', 'atlantic-rozladunek': 'Rozładunek w Europie', moje: 'Nasze zdjęcia' };
  const SLEDZENIE = { Maersk: n => `https://www.maersk.com/tracking/${n}`, MSC: n => `https://www.msc.com/en/track-a-shipment?agencyPath=msc&trackingNumber=${n}`,
                      'Hapag-Lloyd': n => `https://www.hapag-lloyd.com/en/online-business/track/track-by-container-solution.html?container=${n}`,
                      'CMA CGM': n => `https://www.cma-cgm.com/ebusiness/tracking/search?SearchBy=Container&Reference=${n}`,
                      ONE: n => `https://ecomm.one-line.com/one-ecom/manage-shipment/cargo-tracking?trakNoParam=${n}&trakNoType=CN` };

  if (kod.length < 16) {
    el.innerHTML = '<h1>Moje auto</h1><p>Ten adres jest niepełny. Otwórz link, który dostałeś od nas, albo zadzwoń.</p>';
    return;
  }

  function formularz(blad = '') {
    el.innerHTML = `<h1>Twoje auto</h1>
      <p>Wpisz 4-cyfrowy PIN, który podaliśmy Ci razem z linkiem.</p>
      <form class="kl-pin"><label>PIN<input name="pin" inputmode="numeric" pattern="[0-9]{4}" maxlength="4" autocomplete="one-time-code" required autofocus></label>
        <button class="btn btn-primary" type="submit">Pokaż auto</button></form>
      <p class="kl-blad" role="alert">${esc(blad)}</p>`;
    el.querySelector('form').onsubmit = ev => { ev.preventDefault(); otworz(ev.target.pin.value.trim()); };
  }

  async function otworz(pin) {
    el.setAttribute('aria-busy', 'true');
    try {
      const r = await fetch(SUPA_URL + '/rest/v1/rpc/auto_klienta', { method: 'POST', headers: naglowki(), body: JSON.stringify({ kod, pin }) });
      const d = await r.json();
      if (!r.ok) return formularz(String(d && d.message).includes('limit') ? 'Za dużo błędnych prób. Spróbuj za 15 minut albo zadzwoń do nas.' : 'Coś poszło nie tak. Spróbuj za chwilę.');
      if (!d) { pamiec.set('pin:' + kod, null); return formularz('Nieprawidłowy PIN albo link jest już nieaktualny.'); }
      pamiec.set('pin:' + kod, pin);
      await pokaz(d);
    } catch {
      formularz('Brak połączenia. Spróbuj za chwilę.');
    } finally {
      el.removeAttribute('aria-busy');
    }
  }

  // Etapy jak w „Moich autach” (dane z portalu spedytora); data w przyszłości = planowana, nie zaliczona.
  function etapy(a) {
    const e = a.etapy || {}, zPortalu = Object.keys(e).length > 0, nr = KOLEJNOSC.indexOf(a.etap);
    const port = a.port_ue === 'ROTTERDAM' ? 'Rotterdamie' : 'Gdyni';
    const krok = (nazwa, klucze, etap, zapas = null) => {
      const k = klucze.find(x => e[x]), d = k ? e[k] : {};
      const f = d.f && d.f <= dzis ? d.f : null, p = (d.f && d.f > dzis ? d.f : d.p) || zapas;
      const zrobione = !!f || (!zPortalu || nr > KOLEJNOSC.indexOf('port_ue')) && nr >= KOLEJNOSC.indexOf(etap);
      return { nazwa, data: f || p, plan: !f && !zrobione, zrobione };
    };
    return [
      { nazwa: 'Kupione na aukcji', data: (e.new && e.new.f) || a.data_zakupu, zrobione: true },
      krok('Odebrane z aukcji', ['picked_up'], 'usa'),
      krok('W porcie w USA', ['received'], 'port_usa'),
      krok('Załadowane do kontenera', ['loaded', 'loading'], 'statek', a.data_zaladunku),
      krok('Wypłynęło do Europy', ['sailed'], 'statek'),
      krok(`W porcie w ${port}`, ['arrived'], 'port_ue', a.eta),
    ];
  }

  async function pokaz(a) {
    const kroki = etapy(a), teraz = kroki.map(k => k.zrobione).lastIndexOf(true);
    const nazwa = a.nazwa.replace(/^\d{4}\s+/, '');
    const nr = (a.kontener || '').trim().toUpperCase(), sledz = SLEDZENIE[a.armator];
    const dojechalo = KOLEJNOSC.indexOf(a.etap) > KOLEJNOSC.indexOf('statek') || (kroki[5].zrobione);
    const ile = a.eta ? dniDo(a.eta) : null;
    const eta = !dojechalo && a.eta ? `<div class="kl-eta"><span>Przewidywane przypłynięcie do ${a.port_ue === 'ROTTERDAM' ? 'Rotterdamu' : 'Gdyni'}</span>
      <b>${data(a.eta)}</b><small>${ile > 0 ? `za ${ile} ${ile === 1 ? 'dzień' : 'dni'}` : ile === 0 ? 'dziś' : 'lada dzień'} · termin podaje armator i może się przesunąć</small></div>` : '';
    el.innerHTML = `<p class="kl-nad">Twoje auto</p><h1>${esc(nazwa)} <span>${esc(a.rok || '')}</span></h1>
      <p class="muted">${a.vin ? `VIN ${esc(a.vin)}` : ''}</p>
      ${eta}
      <ol class="kl-etapy">${kroki.map((k, i) => `<li class="${k.zrobione ? 'ok' : ''}${i === teraz ? ' teraz' : ''}">
        <i aria-hidden="true"></i><b>${k.nazwa}</b><span>${k.data ? (k.plan ? 'plan. ' : '') + data(k.data) : '—'}</span></li>`).join('')}</ol>
      <dl class="kl-dane">
        ${a.placowka ? `<dt>Skąd</dt><dd>${esc(a.placowka)}${a.port_usa ? ` → port ${esc(a.port_usa)}` : ''}</dd>` : ''}
        <dt>Dokąd</dt><dd>port ${a.port_ue === 'ROTTERDAM' ? 'Rotterdam (Holandia)' : 'Gdynia'}</dd>
        ${a.statek ? `<dt>Statek</dt><dd>${esc(a.statek)}</dd>` : ''}
        ${nr ? `<dt>Kontener</dt><dd>${sledz ? `<a href="${esc(sledz(encodeURIComponent(nr)))}" target="_blank" rel="noopener">${esc(nr)}</a> (${esc(a.armator)})` : esc(nr)}</dd>` : ''}
      </dl>
      <div id="klZdjecia"></div>
      <p class="muted small">Dane odświeżamy kilka razy dziennie z systemu przewoźnika. Pytania? Zadzwoń albo napisz na WhatsApp.</p>`;
    if (!a.zdjecia.length) return;
    const r = await fetch(SUPA_URL + '/storage/v1/object/sign/zdjecia', { method: 'POST', headers: naglowki({ 'x-klient': a.sesja }),
      body: JSON.stringify({ paths: a.zdjecia.map(z => z.sciezka), expiresIn: 7200 }) });
    const urle = r.ok ? await r.json() : [];
    const zdj = a.zdjecia.map((z, i) => ({ ...z, url: urle[i] && urle[i].signedURL ? SUPA_URL + '/storage/v1' + urle[i].signedURL : null })).filter(z => z.url);
    const grupy = [...new Set(zdj.map(z => z.zrodlo))];
    document.getElementById('klZdjecia').innerHTML = grupy.map(g => `<h2>${esc(PODPIS[g] || 'Zdjęcia')}</h2><div class="kl-galeria">${zdj.map((z, i) => z.zrodlo === g
      ? `<button type="button" data-i="${i}"><img src="${esc(z.url)}" alt="${esc(PODPIS[g] || 'Zdjęcie auta')}" loading="lazy"></button>` : '').join('')}</div>`).join('');
    galeria(zdj);
  }

  function galeria(zdj) {
    const dlg = document.createElement('dialog');
    dlg.className = 'kl-podglad';
    dlg.innerHTML = '<img alt=""><button class="kl-zamknij" aria-label="Zamknij">×</button><button class="kl-wstecz" aria-label="Poprzednie">‹</button><button class="kl-dalej" aria-label="Następne">›</button>';
    document.body.appendChild(dlg);
    let nr = 0;
    const idz = i => { nr = (i + zdj.length) % zdj.length; dlg.querySelector('img').src = zdj[nr].url; };
    el.querySelectorAll('.kl-galeria button').forEach(b => b.onclick = () => { idz(+b.dataset.i); dlg.showModal(); });
    dlg.querySelector('.kl-zamknij').onclick = () => dlg.close();
    dlg.querySelector('.kl-wstecz').onclick = () => idz(nr - 1);
    dlg.querySelector('.kl-dalej').onclick = () => idz(nr + 1);
    dlg.onclick = ev => { if (ev.target === dlg) dlg.close(); };
    dlg.onkeydown = ev => { if (ev.key === 'ArrowLeft') idz(nr - 1); if (ev.key === 'ArrowRight') idz(nr + 1); };
  }

  const zapamietany = pamiec.get('pin:' + kod);
  zapamietany ? otworz(zapamietany) : formularz();
})();
