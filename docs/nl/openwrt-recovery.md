# OpenWrt: verbinding en verkeershistorie herstellen
Een groene WAN-status betekent niet automatisch dat apparaatverkeer werkt.
## Controle vóór aanpassing
- Controleer de firmware en geïnstalleerde LuCI/NLBWmon-pakketten. Gebruik de pakketbeheerder van de geïnstalleerde versie.
- Controleer als routerbeheerder de gekozen interface via `ubus call network.interface.wan status` en het werkelijke device via `ubus call network.device status '{"name":"wan"}'`. Vervang wan waar nodig.
- Controleer lokaal `/usr/libexec/nlbwmon-action periods` en `/usr/libexec/nlbwmon-action download -g mac,ip`.
- Een geslaagde root-test bewijst geen toegang voor het aparte RPC-account. Controleer in Control Center onder Netwerk > OpenWrt zowel WAN als Bandwidth Monitor. Deel geen wachtwoorden, sessietokens of onbewerkte apparaatlijsten in openbare tickets.
## Minimale leesrechten
De integratie vraagt alleen de status van de ingestelde netwerkinterface, de netwerkdevice-status, optioneel `luci-rpc getHostHints` en de twee genoemde LuCI CGI-opdrachten op. Controleer de exacte ACL-syntax van het geïnstalleerde LuCI-pakket. Geef geen algemene uitvoerrechten, schrijfrechten, databaseherstel of commitrechten. De integratie verwacht geen nlbwmon-ubus-object.
Herlaad rpcd na wijzigingen in een onderhoudsvenster en test met het afzonderlijke account. Gebruik bij voorkeur HTTPS met een vertrouwd certificaat. Stel router-RPC nooit bloot aan internet.
## Firmware-upgrade en gegevensbehoud
- Maak vooraf een configuratie- en databaseback-up. Controleer de aangepaste ACL-bestanden en de werkelijke databasedirectory (`uci -q get nlbwmon.@nlbwmon[0].database_directory`). Controleer `/etc/sysupgrade.conf` en `sysupgrade -l` en verifieer de uiteindelijke back-up.
- Controleer na de upgrade de pakketten, ACL's, database en beide verkeersmetingen. Verwijder de oorspronkelijke database niet.
- Bij netlink-fouten: controleer lokale logs, de NLBWmon-instellingen, `sysctl net.core.rmem_max net.core.rmem_default` en conntrack-belasting. Het verschil tussen configuratie en sysctl-limiet is geen bewijs van de effectieve socketbuffer. Pas geen sysctl-waarden automatisch aan en wis geen gegevens.
- Ongeldige tellers worden geweigerd zonder historie te overschrijven. De laatste opgeslagen meting wordt binnen de huidige monitorsessie getoond. Een geldig antwoord bewijst niet dat alle pakketten zijn geregistreerd.
Test op de echte router na herstart en vergelijk de tellingen en periodes met LuCI. De geautomatiseerde tests vervangen deze praktijkcontrole niet.

[English version](../en/openwrt-recovery.md)
