# Betriebsstand eNoVa-Webeditor

Stand: 02.12.2026. **Webversion 0.1.1 ohne Authentifizierung geprüft und als
Containerimage veröffentlicht. Die auf Picard laufende eNoVa-Version ist noch
nicht nachgewiesen. Die Zieladresse zeigt derzeit Zigbee2MQTT.**

## Quellen und veröffentlichtes Image

- Web-/Integrationsquellcommit: `1a4cb4bf200c7e585721f239c51f215b48dcc628`.
- Image: `ghcr.io/biboxxx/enova-webeditor:1a4cb4bf200c7e585721f239c51f215b48dcc628`.
- Registry-Digest: `sha256:a0fa7820ce84d05a22ec0a143ba34ae3379473324d51714bf15a72523da2932d`.
- Commit-Tag und `latest` wurden mit demselben Digest veröffentlicht.
  `latest` ist für spätere Installationen kein unveränderlicher Versionsnachweis.
- [Erfolgreiche Webpipeline](https://github.com/BiboXXX/eNoVa-Webeditor/actions/runs/46841054636).
- [Erfolgreiche Infrastrukturpipeline](https://github.com/BiboXXX/eNoVa-Webeditor/actions/runs/46841054887).
- Ursprüngliche Forkbasis: `1c4b52d6b6bf71359372687e356af608fb4b4a35` aus
  `it-at-m/eNoVa-Editor`. Java-Quellen, Vorlagen und Fachregeln bleiben erhalten.

Die Python-/FastAPI-Webanwendung verwendet SaxonC-HE und braucht im Laufzeitimage
kein Java. Das veröffentlichte Image ist für Linux amd64 gebaut und geprüft.

## Aktuelles Verhalten

Die vom Benutzer beauftragte Entfernung der ergänzten HTTP-Basic-Anmeldung ist
umgesetzt. Oberfläche, statische Dateien und API sind ohne Zugangsdaten erreichbar.
Es gibt keine Benutzerverwaltung, Accounts oder Passwortkonfiguration.
`ENOVA_USERNAME` und `ENOVA_PASSWORD` werden von der Anwendung nicht mehr gelesen;
auch die Health-Prüfung benötigt kein Passwort. Die neue Compose-Vorlage und
`.env.example` enthalten diese Variablen nicht mehr. Die eNoVa-Traefik-Vorlage
ergänzt keine Auth-Middleware.

Ablauf: XML importieren, Angaben ergänzen, Antwortvorschau und XML/ZIP exportieren.
Keine dauerhafte serverseitige Dokumentablage. Temporäre Verarbeitungsdateien
werden nach dem Vorgang entfernt. Dokumente und Eingaben verbleiben während der
Bearbeitung im Browser-Tab; Kontaktangaben werden nur auf ausdrückliche Auswahl
lokal im Browser gespeichert. Request-/XML-Größenlimits, Parserprüfungen,
CSP/iframe-Isolation und Containerbegrenzungen bleiben erhalten.
Export bleibt unsigniert; keine beBPo-Versendung oder vollständige XSD-/Fachabnahme.

## Tatsächlich erfolgte Prüfungen

- **23 XML-/API-Tests bestanden:** Fachregressionen, Vorschau, XML-/ZIP-Export,
  Flurstückteilung, Größenlimits, DOCTYPE-/Entity-Abweisung und Schutz persönlicher
  Eingaben in Fehlermeldungen. Zugriff auf Oberfläche, statische Dateien, Katalog
  und Health ohne Credentials getestet: ohne Passwortvariable, mit leerem Wert
  und mit alten gesetzten Benutzer-/Passwortwerten.
- **Chromium-Browserablauf ohne Zugangsdaten bestanden:** Upload einer synthetischen
  Upstream-Beispieldatei, Formular, Entscheidungen, iframe-Vorschau und tatsächlicher
  XML-Download. Version 0.1.1 geprüft, Screenshots für Desktop und 390-px-Mobilansicht,
  kein horizontaler Überlauf. Keine neue visuelle Designabnahme behauptet.
- JavaScript-Syntax und Compose-Konfiguration ohne Passwortvariable geprüft.
- **Gebauter Container ohne Passwort gestartet und geprüft:** unprivilegierter
  Benutzer, schreibgeschütztes Rootdateisystem, begrenztes tmpfs, Health, Oberfläche
  und Katalog erreichbar; unsignierte XML-Antwort ohne Authorization-Header erzeugt.
- **14 Infrastrukturtests und sechs echte Docker-Deploymenttests bestanden**,
  zusätzlich Entwicklungscontainer gebaut und Datei-/Netzwerkgrenzen geprüft.
  Deploymenttests decken Erststart, unveränderten Stand, Upgrade, Rücknahme,
  Healthfehler, Wiederholungssperre, Drift, Quellrücksprung und fremde Images ab.
  Diese Tests verwenden isolierte CI-Projekte und synthetische Daten.
- Commit-Tag und `latest` erfolgreich nach GHCR übertragen, Digest aus beiden
  tatsächlichen Pushantworten übernommen. Geänderte Quellen vollständig zurückgelesen.

Keine echten Justizdokumente, persönliche Konfigurationen oder Livebackups
veröffentlicht. Keine Hostkonfiguration, produktiven Container oder bestehenden
Tunnel aus dem Chat verändert. CI-Tests belegen keine Installation auf Picard.

## Tatsächlicher Host- und Proxybefund

Der Benutzer hat die vorbereiteten Ordner unter `/opt/docker/enova` einschließlich
`control/deploy.py` nachgewiesen. Seine Ausgabe zeigte:
- `/opt/docker`: `775 root:root`; der Updater verweigert dort Gruppenschreibrechte.
- `enova` und `control`: `755 root:root`, `app`: `700 root:root`.
- Host-Loopbackport 8086 ist von Zigbee2MQTT belegt, nicht von eNoVa.

Als gezielte Korrektur wurden `chmod g-w /opt/docker` ohne Rekursion sowie
ein vorher auf Verfügbarkeit zu prüfender Alternativport 8087 beschrieben.
Ausführung, eNoVa-Erststart und Timeraktivierung sind noch nicht bestätigt.

**Browserprüfung am 02.12.2026:** Die Adresse
`https://enova.io.home.arpa/` ist erreichbar und zeigt die Zigbee2MQTT-Oberfläche.
DNS-/HTTPS-Erreichbarkeit dieses Clients ist damit beobachtet; eine eNoVa-
Browserabnahme oder CA-/TLS-Konfigurationsprüfung ist das nicht.
Die konkrete installierte Traefik-Datei wurde nicht gelesen. Das gewünschte
eNoVa-Backend ist bei lokaler Portwahl 8087 `http://127.0.0.1:8087`; `.env`
und ausschließlich die eNoVa-Route müssen übereinstimmen.
Bestehende Zigbee2MQTT-/ioBroker-Routen erhalten.

Die bekannte Traefik-Vorlage verwendet `websecure`, `secHeaders` und
`ziebartCA`. Ihr generischer Backendport ist weiterhin 8086 und muss für Picard
auf den ausgewählten freien eNoVa-Port angepasst werden. Die vollständige
`secHeaders`-Konfiguration und deren Verträglichkeit mit der Vorschau sind
noch nicht geprüft.

## Übernahme, Konfiguration und Rücknahme

Die root-eigene App-Compose liegt unter `/opt/docker/enova/app/compose.yaml`.
`control/deploy.py update` synchronisiert `github.git`, lädt ein passendes
veröffentlichtes Image und fixiert die tatsächliche Image-ID in einer verwalteten
Override-Datei. Ein aktivierter Fünf-Minuten-Timer kann diesen Stand übernehmen.
Eine tatsächliche Übernahme wurde aus dem Chat nicht nachgewiesen.

Der Imageabgleich ersetzt weder die installierte Basis-Compose noch `.env`.
Alte Passwortwerte zunächst erhalten: Die installierte alte Compose-Datei kann
sie noch zur Interpolation verlangen, obwohl Version 0.1.1 sie vollständig
ignoriert. Sie stehen außerdem für die Rücknahme auf die bisherige Passwort-
version bereit. Obsolete Konfiguration später gezielt mit Sicherung und
Driftabgleich entfernen; keine Statusdateien blind neu schreiben und kein
erneutes `prepare.sh` auf einem bestehenden Ziel ausführen.

Vor Änderungen entstehen private Konfigurations-/Containerbackups und lokale
Tags der tatsächlichen Images. Der letzte gesunde Vorgänger kann bei Healthfehlern
reaktiviert und geprüft werden, solange keine Drift vorliegt. Diese CI-geprüfte
Rücknahmebasis entsteht auf Picard erst bei erfolgter Installation und Updates.
Der tatsächlich vorhandene produktive Vorgänger ist bislang unbekannt.

Die zuvor veröffentlichte Version 0.1.0 stammt aus
`9530f38066c839f48d42032e633da059ebc9ede4` mit Digest
`sha256:9696f50d720458da73e36d5464e9f254492f8ac1f421db5cedf34a901cb7348f`.
Ihre heutige lokale Verfügbarkeit ist vor einer Rücknahme zu prüfen; sie
verwendet wieder HTTP Basic Auth. Ein Image-Rollback verändert keine bereits
heruntergeladenen Dokumente oder lokalen Browserkontakte.

## Offene Punkte

- Rechtekorrektur, freier Port und eNoVa-Start auf Picard bestätigen.
- Installierten Quellcommit/Image-Digest und Timerstatus zurücklesen.
- eNoVa-Proxyroute gezielt auf den gewählten Port korrigieren, anschließend
  Version 0.1.1, direkten Zugriff, Upload, Vorschau und Export live prüfen.
- Fachliche/XSD-Abnahme der tatsächlich verwendeten Nachrichten.
- Bei Bedarf eigener eNoVa-MCP-Tunnel, Git-Zugang, Datenträgerquote und ein
  tatsächlicher Cloud-Aufgabentest bei ausgeschalteter Desktop-App.

Der tägliche kompatible Upstream-Sync und die Webpipeline bleiben eingerichtet.
Ein zukünftiger Zeitplanlauf/neuer Upstream-Merge ist nicht allein durch den
Build nachgewiesen. Ausschließlich in Java ergänzte Funktionen benötigen
weiterhin eine gezielte Portierung nach Python.

Anleitungen: [Picard](../../infra/picard/README.md),
[Traefik](../../infra/traefik/README.md), [Webarchitektur](../../web/ARCHITECTURE.md).

## Begrenzter Betriebszugang

Der eigene eNoVa-MCP-Zugang wurde erfolgreich verbunden: Projektidentität,
Dateizugriff und Befehlsausführung mit Exitcode 0 tatsächlich geprüft. Der
vorhandene Entwicklungsworkspace steht noch auf 64707bf6 und ist unverändert.
Produktionszugriff wurde nicht vorgetäuscht: Der bestehende Connector hat keinen
Zugriff auf App/Control oder den Docker-Socket.

Ein root-eigener Unix-Socket-Broker mit festen eNoVa-Aktionen und reversiblem
Installer ist unter Quellcommit `9b52a761c5ae92d13d7c4fe01dac22a2ec6ca520` vorbereitet und geprüft.
Status, gefilterte Ereignisse, Konfigurationscheck, Update/Rücknahme und asynchrone
Jobkontrolle stehen nach gezielter Rootinstallation bereit. Die Einrichtung
verändert keine App-/Proxy-Konfiguration und setzt keine anderen Projekte frei.
Die tatsächlichen ersetzten MCP-Dateien werden privat gesichert und vor
Installation/Rücknahme auf Drift geprüft.

[Erfolgreiche Betriebszugangs-Pipeline](https://github.com/BiboXXX/eNoVa-Webeditor/actions/runs/46852209478):
25 Infrastruktur-/Protokoll-/Installertests bestanden, zusätzlich sechs echte
Docker-Update-/Rollbacktests. Der gebaute Entwicklungscontainer hält weiterhin
seine Datei-/Netzwerkgrenzen ein. Der neue Hostbroker wurde mit einem echten
Docker-Testcontainer, einem schreibgeschützt eingebundenen Unix-Socket,
erlaubter Peer-UID 10000 und abgewiesener UID 10001 geprüft. Die Ausgabe enthält
nur freigegebene Betriebsereignisse, keine Rohlogs, Passwörter oder XML-Inhalte.
Der Installer wurde mit isolierten Dateifixtures und simulierten systemd-
Aufrufen auf Sicherung, Rücknahme, Drift und Erhalt von App/Workspace geprüft;
eine reale systemd-Installation wurde in CI nicht behauptet.

MCP-Version 0.2.0, Webversion weiterhin 0.1.1. Die bestehende root-eigene App-
Compose wird nicht ersetzt und kann weiterhin die alte Passwortvariable
verlangen; der neue Konfigurationscheck meldet dafür eine sichere Fehlerkategorie.
Die Installation des Betriebsdienstes auf Picard und eine tatsächliche
Produktionsdiagnose sind noch nicht erfolgt. Dafür ist einmalig der geprüfte
Installer als root aus einem separaten festen Git-Checkout auszuführen.
Anleitung und Rücknahme: [Betriebszugang](../../infra/picard/README.md#begrenzten-betriebszugang-nachrüsten).
