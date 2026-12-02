# eNoVa-Webeditor

Python-Webanwendung auf Basis des geforkten eNoVA-Editors. Im Anwendungscontainer
ist **kein Java** erforderlich. Die ursprüngliche README und Java-Quellen bleiben
als Dokumentation des Upstreamprojekts erhalten.

## Funktionen

- XJustiz-eNoVA-2900003-Anfragen öffnen und mit den vorhandenen Vorlagen anzeigen.
- Absender und persönlichen Kontakt erfassen, optional nur auf diesem Browser speichern.
- Fragen entfernen oder bekannte Fragen ergänzen; passende Entscheidungen wählen.
- Antwortvorschau, unsignierte XML-Antwort und XML-/HTML-ZIP herunterladen.
- Eingaben nach Flurstücken aufteilen, ohne die Originaldatei zu verändern.
- Deutsche, responsive Oberfläche ohne Anmeldung und ohne dauerhafte Dokumentablage.

Fachregeln, Konfigurationsquellen und Grenzen: [Architektur](ARCHITECTURE.md).
Es gibt keine elektronische Signatur, beBPo-Versendung oder vollständige
XSD-Validierung. Neue persönliche Kontaktdaten werden ausdrücklich erfasst;
die versionierten Upstream-Beispielkontakte werden nicht automatisch verwendet.

## Einfacher Start mit Docker Compose

Die Compose-Datei der **Anwendung liegt im Repositoryroot: `compose.yaml`**.
Zum ersten Start das Repository klonen und die lokale Umgebung anlegen:

```bash
git clone https://github.com/BiboXXX/eNoVa-Webeditor.git
cd eNoVa-Webeditor
cp .env.example .env
chmod 600 .env
nano .env
```

In `.env` bei Bedarf Port und Image-Tag einstellen. Es gibt keine Benutzer- oder
Passwortkonfiguration. Danach das fertige, erfolgreich gebaute Image verwenden:

```bash
docker compose pull web
docker compose up -d --wait --no-build web
docker compose ps
```

Standardadresse auf dem Host: **http://127.0.0.1:8086**. Der Loopback-Standard
ermöglicht die Einbindung in einen HTTPS-Reverseproxy. Port und Bind-Adresse sind
über `ENOVA_PORT` und `ENOVA_BIND_ADDRESS` einstellbar. Für Zugriff über das Netz
HTTPS bereitstellen. Dokumente werden an diesen eigenen Server übertragen.

GHCR-Pakete können nach der erstmaligen Veröffentlichung zunächst privat sein.
Dann entweder mit einer Identität mit `read:packages` bei `ghcr.io` anmelden oder
im GitHub-Paket dessen Sichtbarkeit bewusst konfigurieren. Der erste Imagepull
ist erst nach einem erfolgreichen Publish der neuen Webpipeline möglich.

Alternativ direkt aus einem festen Quellstand bauen:

```bash
docker compose build web
docker compose up -d --wait --no-build web
```

Das lädt keine echten Dokumente oder persönlichen Konfigurationen in das Image.

## Updates und Rücknahme

Jeder erfolgreiche main-Build erzeugt
`ghcr.io/biboxxx/enova-webeditor:<vollständiger Commit>` und aktualisiert
`ghcr.io/biboxxx/enova-webeditor:latest`. Für einen festen Rollout `ENOVA_IMAGE_TAG`
in `.env` auf den gewünschten erfolgreich geprüften Commit setzen, dann pull
und up wie oben ausführen. Für Rücknahme den zuvor tatsächlich installierten,
weiterhin verfügbaren Commit-Tag einsetzen. Lokale Einstellungen erhalten.

Der tägliche Workflow **Sync compatible upstream changes** prüft neue Änderungen
von `it-at-m/eNoVa-Editor`. Bei kompatiblen Änderungen wird main aktualisiert
und ausdrücklich ein neuer Webbuild gestartet. Konflikte und fehlgeschlagene
Prüfungen stoppen die Übernahme. Im Fork müssen GitHub Actions aktiviert sein;
unter Actions permissions Schreibrechte für die benötigten Workflows zulassen.
Beide Workflows können zusätzlich über **Run workflow** gestartet werden.

Ohne zusätzlich aktivierten Picard-Timer werden neue Images nicht automatisch
installiert. Die vorbereitete Integration unter `infra/picard` bietet den
gezielten Imageabgleich dieses Compose-Projekts. Der Entwicklungscontainer
erhält dabei keinen Host-Docker-Zugang.

## Entwicklung und Tests

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r web/requirements-test.txt
PYTHONPATH=web .venv/bin/python -m pytest web/tests
```

Webstart zur Entwicklung:

```bash
PYTHONPATH=web .venv/bin/python -m uvicorn enova_web.app:app --host 127.0.0.1 --port 8080 --no-access-log
```

Die CI prüft XML-/API-Verträge, unzulässige Eingaben, tatsächliche
Containerzugriff ohne Zugangsdaten und XML-Ausgabe sowie den vollständigen Browserablauf.
Screenshots werden im jeweiligen Workflow als Artefakt abgelegt.

## Optionaler dauerhafter KI-Zugang auf Picard

Die separate Einrichtung unter `/opt/docker/enova` und deren eigener
Tunnel sind in [infra/picard/README.md](../infra/picard/README.md) beschrieben.
Sie sind von der Compose-Anwendung und vom bestehenden Transkorder-Zugang getrennt.

## Picard mit automatischem Imageabgleich

Für `/opt/docker/enova` steht eine getrennte Einrichtung mit geschützter
Anwendungskonfiguration, GitHub-Spiegel und optionalem Fünf-Minuten-Timer bereit.
Die konkrete Installation steht in [infra/picard/README.md](../infra/picard/README.md).
Der Timer wird erst nach erfolgreichem Erststart ausdrücklich aktiviert; die
Webanwendung und Updates benötigen danach keinen laufenden Desktop oder MCP-Tunnel.

## Umstieg von der bisherigen Passwortversion

Ab Version 0.1.1 entfallen HTTP Basic Auth und die Variablen `ENOVA_USERNAME`/
`ENOVA_PASSWORD`. Alte Werte werden vom neuen Image ignoriert. Es gibt keine
Accounts, Anmeldung oder alternative Authentifizierung in der Anwendung.

Ein bereits installierter root-eigener Picard-Compose-Stand wird vom Imageupdate
nicht ersetzt und kann `ENOVA_PASSWORD` weiterhin zur Compose-Auswertung verlangen.
Vorhandene `.env`-Werte deshalb zunächst erhalten und nur das geprüfte Image
aktualisieren; dadurch entsteht keine Konfigurationsdrift im Updater. Die neue
Anwendung verwendet diese Werte nicht mehr. Die obsolete Compose-Umgebungssektion
und die alten Variablen anschließend bei einem gesonderten abgeglichenen
Konfigurationsupdate entfernen. Der Bearbeitungsvorgang Import → Ausfüllen →
Export und die lokale optionale Kontaktspeicherung bleiben erhalten.
