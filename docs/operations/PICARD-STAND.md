# Betriebsstand eNoVa-Webeditor

Stand: 02.12.2026. **Version 0.1.1 ohne Authentifizierung in Prüfung.
Die nachfolgend genannten Buildnachweise beziehen sich noch auf 0.1.0.
Hosteinrichtung vom Benutzer angelegt; laufender Webcontainer nicht nachgewiesen.**

## Quellen und veröffentlichtes Image

- Ausgangspunkt des Forks: `1c4b52d6b6bf71359372687e356af608fb4b4a35` aus
  `it-at-m/eNoVa-Editor`.
- Geprüfter Webquellstand:
  `9530f38066c839f48d42032e633da059ebc9ede4`.
- Geprüfte Installation/Hostintegration:
  `64707bf69d76902c810999e013bd081c69116791`.
- Veröffentlichtes Image:
  `ghcr.io/biboxxx/enova-webeditor:9530f38066c839f48d42032e633da059ebc9ede4`.
- Registry-Digest:
  `sha256:9696f50d720458da73e36d5464e9f254492f8ac1f421db5cedf34a901cb7348f`.
- `latest` zeigt zum Prüfzeitpunkt auf denselben Digest. Es ist kein fester
  Produktivversionsnachweis für spätere Installationen.
- [Erfolgreiche Webpipeline](https://github.com/BiboXXX/eNoVa-Webeditor/actions/runs/46674888731).
- [Erfolgreiche Infrastrukturpipeline](https://github.com/BiboXXX/eNoVa-Webeditor/actions/runs/46675654151).

Die Java-Quellen, vorhandenen Vorlagen und Fachregeln wurden erhalten. Die
Webanwendung verwendet Python, FastAPI und SaxonC-HE, ohne Java im Laufzeitimage.
Die neuen/geänderten Repositorydateien wurden nach Veröffentlichung vollständig
zurückgelesen. Anschließende reine Betriebsdokumentation kann auf main weiter
sein als der feste Image-/Installationscommit.

## Tatsächlich erfolgte Prüfungen

- **21 Python-/API-Tests bestanden:** Eingangserkennung, verschachtelte Anfrage-
  codes, lesbare Vorlagen, Reihenfolge und Hinzufügen/Entfernen von Fragen,
  Empfängerreferenzen für Eigentümer und gesetzliche Vertreter, Flurstückteilung,
  UTF-8/CRLF, ZIP-Inhalt, Anmeldung, Größenlimits und Abweisung von DOCTYPE/Entities.
- **Browserablauf mit Chromium bestanden:** Upload einer Upstream-Beispieldatei,
  Kontaktformular mit synthetischen Testdaten, Aktenzeichen, Entscheidungsauswahl,
  sichtbare Antwort im isolierten iframe und tatsächlicher XML-Download.
- Desktop- und Mobilansicht aufgenommen, kein horizontaler Überlauf bei 390 px
  Breite. Die Desktopvorschau wurde zusätzlich visuell angesehen. Screenshots
  liegen als Artefakt `enova-browser-previews` im erfolgreichen Web-Prüflauf.
- JavaScript-Syntax und Compose-Konfiguration geprüft.
- **Gebauter Linux-amd64-Container geprüft:** Start als unprivilegierter Benutzer
  mit schreibgeschütztem Rootdateisystem und begrenztem temporärem Speicher;
  Health erreichbar, Zugriff ohne Anmeldung verweigert, XML-Antwort mit Anmeldung
  tatsächlich erzeugt. Keine Signaturdatei oder Verweise darauf vorgetäuscht.
- Registry-Push von Commit-Tag und `latest` erfolgreich; Digest aus der
  tatsächlichen Pushantwort übernommen.
- **14 Infrastrukturtests bestanden**, zusätzlich Entwicklungscontainer gebaut
  und dessen Datei-/Netzwerkgrenzen in GitHub CI geprüft. Lokal waren davon elf
  Tests ausführbar; die drei SDK-Tests wurden erst in CI ausgeführt.
- **Sechs echte Docker-Deploymenttests bestanden:** Erststart, unveränderter
  Stand, Upgrade und manuelle Rücknahme; private Sicherung mit erhaltenem
  Passwort; automatische Rücknahme nach Healthfehler und Wiederholungssperre;
  Verweigerung bei manueller Konfigurationsdrift, Quellrücksprung, fehlendem
  Quelllabel, Symlink oder fremden Schreibrechten. Tests verwenden synthetische
  Images und isolierte CI-Compose-Projekte, keinen produktiven Host.

Keine Installation auf Picard, keine echte Benutzernachricht, keine beBPo-
Versendung, elektronische Signatur oder XSD-/Fachabnahme durchgeführt. Keine
produktiven Container, persönlichen Konfigurationen oder bestehenden Tunnel
verändert. Containerimage derzeit nur für Linux amd64 gebaut und getestet.

## Zieladresse und Reverseproxy

Gewünschte produktive Adresse: **https://enova.io.home.arpa/**.
DNS, Zertifikat und Proxyroute sind noch nicht als eingerichtet bestätigt.
Eine DNS-Abfrage aus der Entwicklungsumgebung konnte den Namen am 01.12.2026
nicht auflösen; das belegt nicht den Resolverstand auf Picard oder anderen Clients.

Der Benutzer hat die bestehende Traefik-Datei
`/opt/docker/traefik/data_config/dynamic/iobroker.yml` bereitgestellt. Sie verwendet
`websecure`, `secHeaders`, den TLS-Resolver `ziebartCA` und ein Loopback-Backend.
Die entsprechende neue eNoVa-Vorlage liegt unter
[infra/traefik/enova.yml](../../infra/traefik/enova.yml) und routet den Hostnamen an
`http://127.0.0.1:8086`. Die Anwendung bleibt auf Host-Loopback gebunden.

[Installation, Prüfung und Rücknahme](../../infra/traefik/README.md) sind
vorbereitet. Die YAML-Datei wurde mit einem YAML-Parser strukturell geprüft;
keine Traefik-Laufzeitprüfung oder Liveinstallation erfolgt. Die vollständige
Middlewarekonfiguration `secHeaders` wurde noch nicht gelesen. DNS-Zuordnung,
Zertifikatsausstellung, Headerverträglichkeit der Dokumentvorschau und tatsächlich
aktivierte Route bleiben live zu prüfen. Die bestehende ioBroker-Datei und das
interne CA-System wurden nicht verändert.

## Erster Start auf Picard

Vorgesehenes Ziel `/opt/docker/enova` mit getrennten Bereichen
`workspace`, `control`, `secrets`, `jobs`, `app`, `github.git` und `state`. Das Vorbereitungsskript
überschreibt kein vorhandenes Ziel. Anleitung:
[infra/picard/README.md](../../infra/picard/README.md).

Das Compose **der Webanwendung liegt im Repositoryroot**; bei dieser Vorbereitung
wird es zusätzlich root-eigen nach `/opt/docker/enova/app/compose.yaml`
kopiert. Das Compose in `control` startet nur den optionalen Entwicklungszugang.
Die Webanwendung benötigt keinen laufenden MCP-Tunnel.

Vor dem Start `app/.env` ausschließlich lokal bearbeiten: eigenes
`ENOVA_PASSWORD`, gewünschter Benutzer, `ENOVA_IMAGE_TAG=latest` für den
automatischen Abgleich. Der neue root-eigene `control/deploy.py update`
synchronisiert den Bare-Spiegel `github.git`, lädt das erfolgreiche Image und
fixiert dessen tatsächliche Image-ID in einer geschützten Compose-Override-Datei.
Der Entwicklungscheckout wird nicht überschrieben. Nach erfolgreichem Erststart
kann `control/enable-updates.sh` den Fünf-Minuten-Timer installieren und aktivieren.
Standardbindung bleibt Host-Loopback auf Port 8086. Private GHCR-Sichtbarkeit kann
eine Registryanmeldung mit Leserechten erfordern.

Der Hostabgleich wurde in der oben verlinkten Infrastrukturpipeline mit echten,
isolierten Docker-Testcontainern geprüft. Er ist noch nicht auf Picard installiert
oder live geprüft. Ein CI-Rollbacktest ist kein Nachweis einer Rücknahme auf Picard.
Der aktivierte Timer synchronisiert den Bare-Spiegel und übernimmt das geprüfte
Image, ersetzt aber keine installierten Steuerdateien aus GitHub.

## Automatische Upstream-Übernahme

Der Workflow `Sync compatible upstream changes` ist täglich und manuell
auslösbar eingerichtet. Er prüft Upstream in einem Kandidatenbranch und
übernimmt nur ohne Konflikte und nach erfolgreichen Python-/Java-/Containertests.
Anschließend wird die vollständige Webpipeline ausdrücklich gestartet. Kein
Force-Push. Auf Picard ist bislang kein automatischer Imageabgleich aktiviert;
der jetzt vorbereitete gesonderte Timer würde diesen nach lokaler Aktivierung übernehmen.

Ein zukünftiger Zeitplanlauf und eine tatsächliche neue Upstream-Übernahme wurden
noch nicht beobachtet. Neue ausschließlich in Java implementierte Funktionen
werden nicht automatisch in Python übersetzt. Gemeinsame Vorlagen, Codelisten
und Transformationsregeln werden aus den übernommenen Quellen verwendet;
weitergehende Funktionsänderungen benötigen eine gezielte Portierung.

## Rücknahmebasis und offene Abnahme

Noch kein produktiver Vorgängerstand auf Picard. Die neue Integration hält bei
späteren Wechseln private Konfigurations-/Containerbackups und lokale Tags der
tatsächlichen Images für die Rücknahme vor; diese Basis entsteht erst bei
erfolgter Installation und Updates auf Picard. Der ursprüngliche Forkcommit
bleibt in Git erhalten; es wird kein vorhandenes altes Webimage behauptet.
Eine Erstinstallation kann durch Stoppen ausschließlich des neuen Compose-
Projekts zurückgenommen werden. Arbeitsordner, Zugangsdaten und Kontaktdaten im
Browser erhalten. Vor späteren Updates tatsächlichen installierten Digest und
betroffene Konfigurationen privat sichern und den alten Commit-Tag verfügbar
halten. Bereits heruntergeladene Dokumente werden durch Code-Rücknahme nicht
verändert.

Offen sind Erstinstallation/Registrypull auf Picard, Zielarchitektur,
DNS-/TLS-/Proxy-Anbindung der festgelegten HTTPS-Adresse, Liveprüfung von Upload/Vorschau/Export, fachliche Abnahme sowie
gegebenenfalls eigener MCP-Tunnel, Git-Identität, Datenträgerquote und der
Cloud-Aufgabentest bei ausgeschalteter Desktop-App.


## Beauftragte Umstellung ohne Anmeldung

Der Benutzer hat am 02.12.2026 die Entfernung der ergänzten HTTP-Basic-Anmeldung
ausdrücklich beauftragt. Version 0.1.1 entfernt sie aus Oberfläche, API, Compose,
Beispielkonfiguration und Testaufbau. Kein dauerhafter Dokumentbestand, keine
Accounts oder zusätzliche Authentifizierung. Temporäre Verarbeitung, optionale
Browserkontakte und Import-/Exportablauf bleiben erhalten. Der neue CI-Nachweis
und Image-Digest werden nach erfolgreichem Build aktualisiert.

Die Hostausgabe belegt `/opt/docker/enova/control/deploy.py` und die vorbereiteten
Unterordner. Der Updater brach wegen `775 root:root` an `/opt/docker` ab; Port 8086
wird von Zigbee2MQTT belegt. Gezielt fehlende Gruppenschreibrechte am Elternordner
und freier Alternativport 8087 wurden als Korrektur beschrieben. Deren Ausführung,
Start, Timeraktivierung und Proxy-/Browserabnahme sind noch nicht bestätigt.
Ein vorhandener Passwortwert in der alten geschützten Compose-Konfiguration
kann vorerst bestehen bleiben: Das neue Image ignoriert ihn. Ein Imageupdate
ersetzt keine root-eigenen lokalen Compose-/`.env`-Dateien.
