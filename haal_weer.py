"""AstraHora · het weer voor Vandaag (BESLUITEN §254, §256; 9 dec 2026).

Haalt elk uur de verwachting van de Deutscher Wetterdienst per weerstation (MOSMIX_S, open data; Quelle: Deutscher Wetterdienst)
en schrijft per taal van AstraHora één klein bestand met de stations in en rond dat land, en één bestand wereld.json met de grote stations elders. De bezoeker van astrahora.com haalt
dat hele bestand op en zijn toestel kiest zelf het dichtstbijzijnde station: niemand leert waar hij is.

  python3 haal_weer.py <uitmap>

Per bestand: {"v":1, "bron":..., "product":"MOSMIX_S", "t": uitgiftetijd (ms), "t0": eerste uur (ms), "stap": 3600000,
"s": [[id, naam, lat, lon, T, R, F, D, N, W], ...]} met per station de uurwaarden vanaf een uur geleden tot 30 uur vooruit:
T temperatuur op 2 m (tienden graad Celsius), R neerslag in het uur ervoor (tienden mm), F gemiddelde wind (tienden m/s),
D windrichting (graden), N bewolking (procent), W het weer als ww-code. Ontbreekt een waarde, dan null.
Alleen de standaardbibliotheek van Python.
"""
import calendar
import io
import json
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

BRON = 'https://opendata.dwd.de/weather/local_forecasts/mos/MOSMIX_S/all_stations/kml/MOSMIX_S_LATEST_240.kmz'
ELEMENTEN = ['TTT', 'RR1c', 'FF', 'DD', 'N', 'ww']
UUR = 3600000
VOORUIT = 26
# Per taal van AstraHora het gebied (zuid, noord, west, oost) en een kern waarin elk station meedoet; daarbuiten alleen de
# stations met een WMO-nummer (vijf cijfers); in de kern per vak van 0,25 graad één station, daarbuiten per vak van 0,6 graad.
GEBIED = {
    'nl': {'vak': (47.0, 55.5, 2.0, 15.5), 'kern': (49.4, 53.7, 2.5, 7.3)},
    'en': {'vak': (49.5, 61.0, -11.0, 2.0), 'kern': (49.8, 59.5, -8.7, 1.9)},
    # 11 dec 2026 (Ronald op vakantie op Gran Canaria: "het weer moet je ook regelen"): de rest van de wereld, alleen stations met
    # een WMO-nummer, één per vak van 1 graad. Het toestel haalt dit bestand alleen op als er in het bestand van zijn taal geen
    # station dicht genoeg bij is; ook dan het hele bestand, zodat niemand leert waar de bezoeker is.
    'wereld': {'vak': (-90.0, 90.0, -180.0, 180.0), 'kern': None, 'raster': 1.0},
}


def naam(s):
    """'GRONINGEN/EELDE' -> 'Groningen/Eelde'"""
    return re.sub(r'[^\W\d_]+', lambda m: m.group(0).capitalize(), s.strip().lower())


def lees(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    kml = z.open(z.namelist()[0])
    stappen, uitgifte, stations = [], None, []
    huidig = {}
    for ev, el in ET.iterparse(kml, events=('end',)):
        tag = el.tag.rsplit('}', 1)[-1]
        if tag == 'TimeStep':
            stappen.append(el.text.strip())
        elif tag == 'IssueTime':
            uitgifte = el.text.strip()
        elif tag == 'Forecast':
            n = next((v for k, v in el.attrib.items() if k.rsplit('}', 1)[-1] == 'elementName'), None)
            w = el.find('.//{*}value')
            if n in ELEMENTEN and w is not None:
                huidig[n] = w.text.split()
            el.clear()
        elif tag == 'Placemark':
            nm = el.find('{*}name')
            ds = el.find('{*}description')
            co = el.find('.//{*}coordinates')
            if nm is not None and co is not None:
                lon, lat = (float(x) for x in co.text.strip().split(',')[:2])
                stations.append((nm.text.strip(), naam(ds.text if ds is not None and ds.text else nm.text), lat, lon, huidig))
            huidig = {}
            el.clear()
    return uitgifte, stappen, stations


def ms(iso):
    return calendar.timegm(time.strptime(iso[:19], '%Y-%m-%dT%H:%M:%S')) * 1000


def getal(x, f):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return f(v)


def maak(uitgifte, stappen, stations, gebied, nu):
    z, n, w, o = gebied['vak']
    kz, kn, kw, ko = gebied['kern'] or (0, -1, 0, -1)   # zonder kern: geen enkel station hoort erbij
    t = [ms(s) for s in stappen]
    i0 = next((i for i, x in enumerate(t) if x >= nu - UUR), len(t))
    i1 = min(len(t), i0 + VOORUIT + 2)
    gezien, uit = set(), []
    for sid, nm, lat, lon, d in stations:
        if not (z <= lat <= n and w <= lon <= o):
            continue
        kern = kz <= lat <= kn and kw <= lon <= ko
        if not kern and not (len(sid) == 5 and sid.isdigit()):
            continue
        m = 0.25 if kern else gebied.get('raster', 0.6)
        vak = (kern, round(lat / m), round(lon / m))
        if vak in gezien:
            continue
        rij = lambda k, f: [getal(x, f) for x in d.get(k, [])[i0:i1]] if k in d else []
        T = rij('TTT', lambda v: round((v - 273.15) * 10))
        if not T or all(x is None for x in T):
            continue
        gezien.add(vak)
        uit.append([sid, nm, round(lat, 3), round(lon, 3), T, rij('RR1c', lambda v: round(v * 10)), rij('FF', lambda v: round(v * 10)),
                    rij('DD', lambda v: round(v)), rij('N', lambda v: round(v)), rij('ww', lambda v: round(v))])
    return {'v': 1, 'bron': 'Deutscher Wetterdienst', 'product': 'MOSMIX_S', 't': ms(uitgifte), 't0': t[i0] if i0 < len(t) else None,
            'stap': UUR, 's': uit}


def main(map_):
    os.makedirs(map_, exist_ok=True)
    data = urllib.request.urlopen(urllib.request.Request(BRON, headers={'User-Agent': 'AstraHora-weer (astrahora.com)'}), timeout=300).read()
    uitgifte, stappen, stations = lees(data)
    print(f'MOSMIX_S {uitgifte}: {len(stations)} stations, {len(stappen)} uren')
    if not stations or not stappen:
        raise SystemExit('geen stations of uren gelezen')
    voorbeeld = next((s for s in stations if s[0] == '06280'), stations[0])
    print('elementen bij', voorbeeld[0], voorbeeld[1], sorted(voorbeeld[4]))
    nu = int(time.time() * 1000)
    for taal, g in GEBIED.items():
        d = maak(uitgifte, stappen, stations, g, nu)
        p = os.path.join(map_, taal + '.json')
        json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        print(taal, len(d['s']), 'stations,', os.path.getsize(p), 'bytes')
    open(os.path.join(map_, 'index.html'), 'w', encoding='utf-8').write(
        '<!doctype html><meta charset="utf-8"><title>AstraHora weer</title><p>De weerverwachting voor '
        '<a href="https://astrahora.com">AstraHora</a>, elk uur uit de open data van de Deutscher Wetterdienst (MOSMIX). '
        'Quelle: Deutscher Wetterdienst.</p>\n')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'uit')
