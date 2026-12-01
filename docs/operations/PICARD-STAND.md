# Betriebsstand eNoVa-Webeditor

Stand: 01.12.2026. **Webversion 0.1.0 entwickelt, geprüft und als Containerimage
veröffentlicht. Auf Picard noch nicht installiert.**

## Quellen und veröffentlichtes Image

- Ausgangspunkt des Forks: `1c4b52d6b6bf71359372687e356af608fb4b4a35` aus
  `it-at-m/eNoVa-Editor`.
- Geprüfter Web-/Installationsquellstand:
  `6f446b327419063dcb16fea7c27882195b402ac3`.
- Veröffentlichtes Image:
  `ghcr.io/biboxxx/enova-webeditor:6f446b327419063dcb16fea7c27882195b402ac3`.
- Registry-Digest:
  `sha256:03831a83fda0d9b14e5840592a814b0c1dca24bdfb8d6b9155262e13e0c469c3`.
- `latest` zeigt zum Prüfzeitpunkt auf denselben Digest. Es ist kein fester
  Produktivversionsnachweis für spätere Installationen.
- [Erfolgreiche Webpipeline](https://github.com/BiboXXX/eNoVa-Webeditor/actions/runs/46668085564).
- [Erfolgreiche Infrastrukturpipeline](https://github.com/BiboXXX/eNoVa-Webeditor/actions/runs/46667057337).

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

Keine Installation auf Picard, keine echte Benutzernachricht, keine beBPo-
Versendung, elektronische Signatur oder XSD-/Fachabnahme durchgeführt. Keine
produktiven Container, persönlichen Konfigurationen oder bestehenden Tunnel
verändert. Containerimage derzeit nur für Linux amd64 gebaut und getestet.

## Zieladresse und Reverseproxy

Gewünschte produktive Adresse: **https://enova.io.home.arpa/**.
DNS, Zertifikat und Proxyroute sind noch nicht als eingerichtet bestätigt.
Eine DNS-Abfrage aus der Entwicklungsumgebung konnte den Namen am 01.12.2026
nicht auflösen; das belegt nicht den Resolverstand auf Picard oder anderen Clients.

Die interne DNS-Zuordnung soll auf den vorhandenen HTTPS-Reverseproxy zeigen.
Dieser terminiert TLS über das bestehende interne Zertifikatssystem und reicht
Anfragen unter `/` an den Webdienst auf Containerport 8080 weiter. Bei einem
Proxy direkt auf dem Host oder im Hostnetz ist dafür die vorgesehene Bindung
`http://127.0.0.1:8086` verwendbar. Bei einem Proxy in einem separaten Docker-
Bridge-Netz muss stattdessen eine gezielte gemeinsame Netzverbindung mit dem
Webdienst eingerichtet werden; dessen `127.0.0.1` ist nicht der Picard-Host.
Dafür sind Proxyprodukt und dessen Betriebsform noch zu klären. Die vorhandene
Loopback-Bindung nicht pauschal für alle Hostinterfaces öffnen.

Die Größenbegrenzung des Proxys muss mindestens die bis zu 12 MiB großen
JSON-Anfragen der Anwendung zulassen (8 MiB XML plus Base64-Overhead).
Die Anwendungsanmeldung und die Authorization-Weitergabe erhalten. Eine
Proxykonfiguration oder Zertifikatsausstellung wurde noch nicht verändert.

## Erster Start auf Picard

Vorgesehenes Ziel `/opt/docker/enova-webeditor` mit getrennten Bereichen
`workspace`, `control`, `secrets`, `jobs` und `app`. Das Vorbereitungsskript
überschreibt kein vorhandenes Ziel. Anleitung:
[infra/picard/README.md](../../infra/picard/README.md).

Das Compose **der Webanwendung liegt im Repositoryroot**; bei dieser Vorbereitung
wird es zusätzlich root-eigen nach `/opt/docker/enova-webeditor/app/compose.yaml`
kopiert. Das Compose in `control` startet nur den optionalen Entwicklungszugang.
Die Webanwendung benötigt keinen laufenden MCP-Tunnel.

Vor dem Start `app/.env` ausschließlich lokal bearbeiten: eigenes
`ENOVA_PASSWORD`, gewünschter Benutzer und fester `ENOVA_IMAGE_TAG` aus dem
geprüften Commit. Danach in `app` `docker compose pull web` und
`docker compose up -d --wait --no-build web` ausführen. Standardbindung ist
Host-Loopback auf Port 8086; für Browserzugriff im Netz HTTPS-Reverseproxy bzw.
passende Einbindung konfigurieren. Private GHCR-Sichtbarkeit kann eine
Registryanmeldung mit Leserechten erfordern.

## Automatische Upstream-Übernahme

Der Workflow `Sync compatible upstream changes` ist täglich und manuell
auslösbar eingerichtet. Er prüft Upstream in einem Kandidatenbranch und
übernimmt nur ohne Konflikte und nach erfolgreichen Python-/Java-/Containertests.
Anschließend wird die vollständige Webpipeline ausdrücklich gestartet. Kein
Force-Push und keine automatische Installation auf Picard.

Ein zukünftiger Zeitplanlauf und eine tatsächliche neue Upstream-Übernahme wurden
noch nicht beobachtet. Neue ausschließlich in Java implementierte Funktionen
werden nicht automatisch in Python übersetzt. Gemeinsame Vorlagen, Codelisten
und Transformationsregeln werden aus den übernommenen Quellen verwendet;
weitergehende Funktionsänderungen benötigen eine gezielte Portierung.

## Rücknahmebasis und offene Abnahme

Noch kein produktiver Vorgängerstand auf Picard. Der ursprüngliche Forkcommit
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
