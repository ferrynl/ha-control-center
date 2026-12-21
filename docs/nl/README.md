# Home Control Center gebruikershandleiding

[English](../en/README.md) | [Inhoud](../README.md)

## Installatie
Maak een Home Assistant-back-up en bewaar een externe kopie. Voeg https://github.com/ferrynl/ha-apps toe aan de repositories van de appwinkel. Installeer Home Control Center, start de app en open de webinterface via Home Assistant. Controleer rechten en logboeken.

## Dashboard en netwerk
Controleer meettijdstempels en waarschuwingen. Configureer onder Network & devices OpenWrt met een apart RPC-account met leesrechten en de WAN-interface (meestal wan). Selecteer voor Zyxel beide cumulatieve download- en uploadsensoren of configureer ondersteunde directe HTTPS-metingen. Controleer numerieke sensorwaarden en eenheden. Configureer waar beschikbaar NextDNS-metingen.

## Verkeer en bandbreedte
Kies Server, Apps, IP-adressen, Apparaten, OpenWrt vergelijken of OpenWrt WAN. Selecteer dag, week, maand of jaar en een datum. Controleer de gekozen bron en laatste meting. Ontbrekende metingen betekenen niet nul verkeer. Tel overlappende router-, modem- en servertotalen niet op.

## Beveiliging en prestaties
Controleer scandekking, datums en bevindingen onder Security checks. Ontbrekend bewijs betekent geen schone scan. Bekijk onder Performance CPU, geheugen, swap en historie. Storage & SMART onderscheidt appopslag, Docker-lagen en back-upgroottes; optionele workers kunnen nodig zijn voor schijfgegevens.

## Gezondheid en logboeken
Bekijk DNS- en netwerkmetingen in Health Center. Gebruik Logs & incidents en het Home Assistant-app-logboek om waarschuwingen te onderzoeken. HTTP 200 alleen bewijst geen succesvolle dataverzameling.

## Back-up en migratie
Bewaar originele back-ups. Bekijk de preview van ondersteunde HA Bandwidth SQLite- en Security Center JSON-imports vóór bevestiging. Controleer historische rapporten, nieuwe metingen en gedrag na herstart voordat je oude collectors stopt. Zie de [migratie-instructies](../../MIGRATION.md).

## Problemen oplossen
- WAN-toegang geweigerd: controleer de exacte RPC-ACL voor het aparte account; root-CLI-toegang bewijst geen app-toegang.
- Modem niet beschikbaar: controleer beide sensoren en eenheden.
- Lege verkeersrapporten: controleer bronselectie en laatst opgeslagen meting. Bekende gaten in 1.0.7 worden gevolgd in tickets #129–#135.
- OpenWrt-upgrades: controleer eigen ACL-bestanden en de NLBWmon-service na de upgrade. Bewaar gecontroleerde eigen bestanden in de sysupgrade-back-up.
- Verwijder nooit historie en geef geen onbeperkte rechten om waarschuwingen te laten verdwijnen.

Meld problemen met versie, verwacht en werkelijk gedrag, reproduceerstappen en opgeschoonde logs. Publiceer nooit inloggegevens of ingress-sessie-URL's.

[Versiegeschiedenis](../../CHANGELOG.md) | [Beveiligingsbeleid](../../SECURITY.md)
