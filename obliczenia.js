// Obliczenia kalkulatora importu (bez DOM, testowalne w node).

const r2 = x => Math.round(x * 100) / 100;

// Tabela [[od, kwota | {pct}], ...] posortowana rosnąco; zwraca opłatę dla ceny.
function oplataZTabeli(tabela, cena) {
  let v = 0;
  for (const [od, kwota] of tabela) if (cena >= od) v = kwota;
  return typeof v === 'object' ? r2(cena * v.pct / 100) : v;
}

// Pozycje opłat aukcyjnych w USD dla wariantu tabeli, ceny i rodzaju licytacji ('prebid' | 'live').
function oplatyAukcyjne(wariant, cena, licytacja) {
  return [
    ['Opłata aukcyjna (buyer fee)', oplataZTabeli(wariant.bidding, cena)],
    [licytacja === 'live' ? 'Opłata za licytację na żywo' : 'Opłata za licytację online', oplataZTabeli(wariant[licytacja], cena)],
    ...wariant.fixed.filter(([, kwota]) => kwota > 0),
  ];
}

// w: { cena, oplaty: [[nazwa, usd]], diler, ladowy, morski, kurs, cloPct, akcyzaPct, [akcyzaKwota], vatPct,
//      [vatBezAkcyzy], odprawa, vatOdprawyPct, transportPl, tlumaczenie, przeglad, prowizja, [naprawa] }  (kwoty USA w USD, w Europie w PLN)
// odprawa: odprawa z rozformowaniem kontenera w porcie (netto, PLN); vatOdprawyPct: VAT doliczany do niej.
// naprawa: koszt naprawy z wyceny (PLN), doliczany tylko po kliknięciu „Policz koszty naprawy”.
function obliczTrase(w) {
  const sumaOplat = w.oplaty.reduce((s, [, k]) => s + k, 0);
  const usd = [['Cena auta', w.cena], ...w.oplaty, ['Diler w USA', w.diler],
               ['Transport lądowy w USA', w.ladowy], ['Transport morski', w.morski]];
  const sumaUsd = r2(usd.reduce((s, [, k]) => s + k, 0));
  // Wartość celna: auto z opłatami aukcyjnymi i transportem do portu w UE (bez prowizji dilera).
  const wartoscCelnaUsd = r2(w.cena + sumaOplat + w.ladowy + w.morski);
  const wartoscCelna = r2(wartoscCelnaUsd * w.kurs);
  const clo = r2(wartoscCelna * w.cloPct / 100);
  // akcyzaKwota: kwota wpisana ręcznie (PLN) zamiast wyliczonej ze stawki
  const akcyza = w.akcyzaKwota != null ? r2(w.akcyzaKwota) : r2((wartoscCelna + clo) * w.akcyzaPct / 100);
  // vatBezAkcyzy: VAT zapłacony w Holandii — podstawa bez polskiej akcyzy (płaconej później w Polsce)
  const vat = r2((wartoscCelna + clo + (w.vatBezAkcyzy ? 0 : akcyza)) * w.vatPct / 100);
  const usaPln = r2(sumaUsd * w.kurs);
  const vatOdprawy = r2(w.odprawa * w.vatOdprawyPct / 100);
  const prowizja = w.prowizja || 0;
  const naprawa = w.naprawa || 0;
  const razemZVat = r2(usaPln + clo + akcyza + vat + w.odprawa + vatOdprawy + w.transportPl + w.tlumaczenie + w.przeglad + prowizja + naprawa);
  return { usd, sumaUsd, usaPln, wartoscCelnaUsd, wartoscCelna, clo, akcyza, vat,
           odprawa: w.odprawa, vatOdprawy, transportPl: w.transportPl, tlumaczenie: w.tlumaczenie, przeglad: w.przeglad, prowizja, naprawa,
           razemZVat, razemBezVat: r2(razemZVat - vat - vatOdprawy) };
}

// Trasa przez Rotterdam, odprawa fiskalna w NL (ustalenie użytkownika 2026-12-08): w Holandii cło (cloPct od wartości celnej)
// i odprawa ODPRAWA_NL_EUR € (netto, kurs EUR w.kursEur); VAT nie w NL, tylko w Polsce (WNT, vatPct) — do odliczenia jak przy Gdyni.
// Akcyza w Polsce wg zasady z 2026-11-23: silnik do 2,0 l = Razem w USA (zł) × 5%, powyżej 2,0 l = cena auta w $ wzięta
// jako złote (10 000 $ → 10 000 zł), hybryda połowa tego, elektryk 0. Inna stawka: akcyza nieznana (null), chyba że podana
// w akcyzaKwota. w jak w obliczTrase (+ kursEur), bez odprawa/vatOdprawyPct.
// ryczaltNl: zakładka „Dla klienta” — kwota wpisana ręcznie (PLN) za cło, VAT i odprawę razem, wtedy w całości kosztem.
const ODPRAWA_NL_EUR = 500;
function akcyzaRotterdam(akcyzaPct, usaPln, cenaUsd) {
  const zasada = { 3.1: usaPln * 0.05, 18.6: cenaUsd, 1.55: usaPln * 0.05 / 2, 9.3: cenaUsd / 2, 0: 0 }[akcyzaPct];
  return zasada == null ? null : r2(zasada);
}
function obliczRotterdam(w) {
  const t = w.ryczaltNl != null ? { ...w, cloPct: 0, vatPct: 0, odprawa: w.ryczaltNl, vatOdprawyPct: 0 }
                                 : { ...w, odprawa: r2(ODPRAWA_NL_EUR * w.kursEur), vatOdprawyPct: w.vatPct };
  const akcyza = w.akcyzaKwota ?? akcyzaRotterdam(w.akcyzaPct, obliczTrase({ ...t, akcyzaKwota: 0 }).usaPln, w.cena);
  return { ...obliczTrase({ ...t, akcyzaKwota: akcyza ?? 0 }), akcyzaNieznana: akcyza == null };
}

// Zakładka „Dla klienta”, Rotterdam wg schematu DreamBid (życzenie użytkownika 2026-12-15): import w NL z VAT 21% płaconym
// w Holandii (dla klienta koszt, nie do odliczenia). Cło cloPct od Razem w USA (z dilerem i dopłatami), VAT 21% od
// (Razem w USA + cło), odprawa ODPRAWA_NL_EUR € jako stały koszt; akcyza w PL jak w obliczRotterdam (albo akcyzaKwota).
// wartoscCelnaUsd: wartość celna wpisana ręcznie (USD) zamiast Razem w USA — podstawa cła i VAT.
const VAT_NL = 21;
// Stawki dla klienta (sprowadzamy mu tylko przez Rotterdam; ustalenia użytkownika 2026-12-15, zmiana 2026-12-22): do transportu
// z tabeli diler 300 $ + dopłata 400 $ (osobnego dilera w opłatach klient nie ma; w Razem w USA, więc i w wartości celnej),
// transport NL → PL 2400 zł, prowizja 2500 zł netto + VAT 23%, tłumaczenie dokumentów 450 zł i przegląd rozszerzony 300 zł na życzenie
// (w panelu jednym zaznaczeniem, na stronie jako osobne opcje dodatkowe). Wspólne dla panelu (zakładka „Dla klienta”), okazji na stronie i kalkulatora na stronie.
const KLIENT_NL = { diler: 300, transport: 400, transportPl: 2400, prowizjaNetto: 2500, tlumaczenie: 450, przeglad: 300 };
const prowizjaKlientaNl = () => Math.round(KLIENT_NL.prowizjaNetto * 1.23);
function obliczRotterdamKlient(w) {
  const t = obliczTrase({ ...w, cloPct: 0, vatPct: 0, akcyzaKwota: 0, odprawa: 0, vatOdprawyPct: 0 });
  const wcUsd = w.wartoscCelnaUsd ?? t.sumaUsd, wc = r2(wcUsd * w.kurs);
  const clo = r2(wc * w.cloPct / 100);
  const vat = r2((wc + clo) * VAT_NL / 100);
  const odprawa = r2(ODPRAWA_NL_EUR * w.kursEur);
  const akcyza = w.akcyzaKwota ?? akcyzaRotterdam(w.akcyzaPct, t.usaPln, w.cena);
  const razem = r2(t.razemZVat + clo + vat + odprawa + (akcyza ?? 0));
  return { ...t, wartoscCelnaUsd: wcUsd, wartoscCelna: wc, clo, vat, odprawa, vatOdprawy: 0,
           akcyza: akcyza ?? 0, akcyzaNieznana: akcyza == null, razemZVat: razem, razemBezVat: razem };
}

// Cena transportu morskiego za jedno auto: przy kontenerze "N Cars/Cont" cena dzielona na N aut.
function cenaMorskaZaAuto(typ, cena) {
  const m = /^(\d+) Cars\/Cont/.exec(typ);
  return m ? r2(cena / Number(m[1])) : cena;
}

// Najwyższa cena zakupu (USD, pełne dolary), przy której koszt(cena) nie przekracza budżetu; null, gdy nawet 0 $ go przekracza.
// Koszt rośnie razem z ceną (opłaty aukcyjne rosną progami), więc wystarczy wyszukiwanie binarne.
function maksymalnaCena(koszt, budzet, gora = 500000) {
  if (!(budzet > 0) || koszt(0) > budzet) return null;
  let od = 0, doCeny = gora;
  while (od < doCeny) {
    const s = Math.ceil((od + doCeny) / 2);
    if (koszt(s) <= budzet) od = s; else doCeny = s - 1;
  }
  return od;
}

// ---------- Cenniki transportu i dane auta (wspólne dla kalkulatora i panelu w rozszerzeniu Chrome) ----------

const PORT_MORSKI = { 'New York': 'NEWARK', 'Honolulu': 'PORT OF HONOLULU' };
const KOLEJNOSC = ['1 Regular Car', '1 Large Car', 'Oversize Car', 'Double Space Car', '2 Cars/Cont', '3 Cars/Cont', '4 Cars/Cont'];

// Placówki aukcji ('copart' | 'iaai') z cennika transportu lądowego: [{ nazwa, port, cena, rodzaj, etykieta }].
function placowkiCennika(ladowy, aukcja, typ) {
  const wybrane = new Map();
  for (const [od, port, rodzaj, cena] of ladowy) {
    if (!od.endsWith(' - ' + (aukcja === 'copart' ? 'Copart' : 'IAAI'))) continue;
    const nazwa = od.replace(/ - (Copart|IAAI)$/, '').trim().replace(/^- /, '');
    const klucz = nazwa + '|' + port;
    // cena dla wybranego typu pojazdu, a gdy jej brak, cena dla auta osobowego
    if (rodzaj === typ || (rodzaj === 'car' && !wybrane.has(klucz))) {
      wybrane.set(klucz, { nazwa, port, cena, rodzaj });
    }
  }
  const lista = [...wybrane.values()];
  const ilePortow = {};
  for (const p of lista) ilePortow[p.nazwa] = (ilePortow[p.nazwa] || 0) + 1;
  for (const p of lista) p.etykieta = ilePortow[p.nazwa] > 1 ? `${p.nazwa} (do ${p.port})` : p.nazwa;
  return lista.sort((a, b) => a.etykieta.localeCompare(b.etykieta));
}

// Placówka z listy dla miasta i stanu z aukcji (np. „HAYWARD”, „California”).
function znajdzPlacowke(lista, miasto, stan) {
  const norm = s => (s || '').toUpperCase().replace(/\s*-\s*/g, ' - ').replace(/\s+/g, ' ').trim();
  const cel = norm(`${miasto} - ${stan}`);
  stan = norm(stan); miasto = norm(miasto);
  return lista.find(p => norm(p.nazwa) === cel)
      || lista.find(p => norm(p.nazwa).endsWith(' - ' + stan) && norm(p.nazwa).startsWith(miasto))
      || lista.find(p => norm(p.nazwa).endsWith(' - ' + stan) && miasto.split(/[ \-\/]+/).filter(x => x.length > 3).some(x => norm(p.nazwa).includes(x)))
      // ta sama nazwa placówki w cenniku z innym stanem, np. „DC - WASHINGTON DC” -> „WASHINGTON DC - Maryland”
      || (miasto && lista.find(p => norm(p.nazwa).startsWith(miasto + ' - ')));
}

// Port w USA dla placówki tak, jak nazywa go cennik morski.
const portMorski = p => p ? (PORT_MORSKI[p.port] || p.port.toUpperCase()) : null;

// Rodzaje transportu morskiego z portu (do Gdyni lub Rotterdamu), w kolejności KOLEJNOSC.
function rodzajeMorskie(morski, port) {
  const typy = new Set();
  for (const cel of ['GDYNIA', 'ROTTERDAM']) for (const t of Object.keys((morski[cel] || {})[port] || {})) typy.add(t.trim());
  return [...typy].sort((a, b) => {
    const ia = KOLEJNOSC.indexOf(a), ib = KOLEJNOSC.indexOf(b);
    return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib) || a.localeCompare(b);
  });
}

// Domyślny rodzaj: osobowy jako Regular Car, SUV i pickup jako Large Car (gdy brak, pierwszy dostępny).
function domyslnyRodzajMorski(lista, typ) {
  const domyslny = typ === 'car' ? '1 Regular Car' : '1 Large Car';
  return lista.includes(domyslny) ? domyslny : (lista[0] || '');
}

// Cena za auto z portu do 'GDYNIA' / 'ROTTERDAM' dla rodzaju; null, gdy cennik jej nie ma.
function cenaMorska(morski, cel, port, rodzaj) {
  const wiersz = (morski[cel] || {})[port] || {};
  const klucz = Object.keys(wiersz).find(k => k.trim() === rodzaj);
  return klucz === undefined ? null : cenaMorskaZaAuto(rodzaj, wiersz[klucz]);
}

// Typ pojazdu do cennika transportu i stawka akcyzy (%; null, gdy brak pojemności), jak uzupelnij() w serwer.py.
const typPojazdu = nadwozie => /PICKUP/i.test(nadwozie || '') ? 'pickup' : /SPORT UTILITY|SUV/i.test(nadwozie || '') ? 'suv' : 'car';
function stawkaAkcyzy(paliwo, poj) {
  paliwo = (paliwo || '').toUpperCase();
  if (paliwo.includes('ELECTRIC') && !paliwo.includes('HYBRID')) return 0;
  if (paliwo.includes('HYBRID')) return poj && poj > 2 ? 9.3 : 1.55;
  return poj ? (poj > 2 ? 18.6 : 3.1) : null;
}

if (typeof module !== 'undefined') module.exports = { oplataZTabeli, oplatyAukcyjne, obliczTrase, obliczRotterdam, obliczRotterdamKlient, KLIENT_NL, prowizjaKlientaNl, akcyzaRotterdam, cenaMorskaZaAuto, maksymalnaCena,
  placowkiCennika, znajdzPlacowke, portMorski, rodzajeMorskie, domyslnyRodzajMorski, cenaMorska, typPojazdu, stawkaAkcyzy };
