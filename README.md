# astrahora-weer

Het weer voor de pagina Vandaag van [AstraHora](https://astrahora.com) (BESLUITEN §254, §256).

Elk uur haalt GitHub Actions de verwachting per weerstation van de Deutscher Wetterdienst op (MOSMIX_S, open data) en zet per
taal één klein bestand online op https://weer.astrahora.com/ (`nl.json`, `en.json`), en `wereld.json` met de grote stations in de rest van de wereld (voor wie op reis is; het toestel haalt het alleen op als er in het eigen bestand geen station dichtbij is). De bezoeker haalt het hele bestand op en
zijn toestel kiest zelf het dichtstbijzijnde station, zodat niemand leert waar hij is.

Bron: Quelle: Deutscher Wetterdienst (https://www.dwd.de/opendata), MOSMIX: https://www.dwd.de/EN/ourservices/met_application_mosmix/met_application_mosmix.html
