# Eigener Entwicklungszugang für eNoVa-Webeditor auf Picard

Status: vorbereitet, noch nicht installiert. Ziel `/opt/docker/enova-webeditor`.
Die laufenden Transkorder- und ioBroker-Zugänge werden nicht verwendet oder geändert.

## Aufteilung

| Unterordner | Zweck |
| --- | --- |
| `workspace` | Eigener schreibbarer eNoVa-Git-Checkout, UID 10000 |
| `jobs` | Status und begrenzte Ausgaben der Entwicklungsjobs |
| `control` | Separat installierter MCP-Server und dessen Compose-Datei |
| `secrets/tunnel.env` | Neue Tunnel-ID und berechtigter Runtime-Key, nur im Tunnelprozess |
| `app` | Root-eigene Compose-Datei der Webanwendung und lokale `.env` |

Der Entwicklungscontainer sieht nur Workspace und Jobdaten, keinen Host-Docker-
Socket, keine Tunnel-Secrets und keine Steuerdateien unter `control` oder `app`.
Er ist ausschließlich über ein internes isoliertes Netz und einen auf GitHub/PyPI
begrenzten HTTPS-Proxy verbunden. Docker Engine >=28 ist dafür erforderlich.
Ein neuer Tunnel bekommt eine eigene ID; ein bestehender Runtime-Key darf bei
passenden Rechten wiederverwendet werden. UID 10000 zwischen Projekten bedeutet
keinen gemeinsamen Mount oder allgemeinen Hostzugang.

## Einmalige Vorbereitung als root

```bash
setup_dir=$(mktemp -d /tmp/enova-setup.XXXXXX)
git clone https://github.com/BiboXXX/eNoVa-Webeditor.git "$setup_dir/source"
git -C "$setup_dir/source" checkout --detach GEPRUEFTER_COMMIT
bash "$setup_dir/source/infra/picard/prepare.sh"
```

Vor Ausführung `GEPRUEFTER_COMMIT` durch den nachweislich geprüften festen Commit
ersetzen. Das Skript überschreibt kein vorhandenes Ziel und startet noch nichts.
Für ein privates Repository wird die auf dem Host eingerichtete Authentifizierung
benötigt; der GitHub-Connector des Chats wird nicht automatisch übertragen.

Einen eigenen eNoVa-Tunnel erstellen und in `secrets/tunnel.env` ausschließlich
lokal `CONTROL_PLANE_TUNNEL_ID` und `CONTROL_PLANE_API_KEY` eintragen. Dann:

```bash
cd /opt/docker/enova-webeditor/control
docker compose config --quiet
docker compose build workspace
docker compose up -d --wait workspace egress
docker compose up -d tunnel
docker compose ps
```

Den neuen Tunnel als eigenen ChatGPT-MCP-Zugang verbinden. `project_info` muss
`BiboXXX/eNoVa-Webeditor` nennen. Kleine Jobs starten und tatsächlichen Erfolg mit
`job_get` zurücklesen. Anschließend die 14 Infrastrukturtests und die
Webanwendungstests ausführen. Eine Test-Pythonumgebung unter `/workspace/.home`
verwenden. Vor Codeänderungen `AGENTS.md` und die dort genannten Verträge lesen.

Der Pilot kann Code bearbeiten und Programme im Entwicklungscontainer starten.
Er kann keine produktiven Container verwalten. Privater Git-Fetch/Push benötigt
bei Bedarf einen nur auf dieses Repository beschränkten Zugang; keine Host-
Schlüssel oder komplette Benutzerverzeichnisse einbinden.

## Webanwendung separat starten

`/opt/docker/enova-webeditor/app/compose.yaml` ist die bei der Vorbereitung
separat kopierte Anwendungsdefinition. Nur root bearbeitet die zugehörige `.env`.
Dort `ENOVA_PASSWORD` lokal setzen und ein erfolgreich veröffentlichtes Image
über `ENOVA_IMAGE_TAG` auswählen. Danach:

```bash
cd /opt/docker/enova-webeditor/app
docker compose config --quiet
docker compose pull web
docker compose up -d --wait --no-build web
docker compose ps
```

Der Anwendungscode wird nicht vom Workspace in den Produktivcontainer gemountet.
Für Root-Updates keine durch den Entwicklungscontainer bearbeitbare Compose-Datei
ausführen. Neue Infrastrukturquellen werden erst durch eine gezielte, geprüfte
Aktualisierung der installierten Steuerdateien wirksam.

## Abnahme und Rücknahme

Installation auf Picard, Version, Upload, Vorschau, Export und Erreichbarkeit
separat prüfen und in `docs/operations/PICARD-STAND.md` dokumentieren. Eine
Cloud-Aufgabe bei ausgeschalteter Desktop-App muss den eigenen Zugang tatsächlich
benutzen; Installation allein beweist keine unbeaufsichtigte Ausführbarkeit.
Wiederanlauf und Workspace-Persistenz nach Neustart gesondert prüfen.

Zwei parallele Jobs, höchstens eine Stunde pro Job, 2 MiB Log je Job; CPU, RAM,
PIDs und Dockerlogs sind begrenzt. Für dauerhafte autonome Nutzung zusätzlich
Festplattenquote oder eigenen begrenzten Datenträger einrichten. Keine
Löschautomatik für Arbeitsdaten.

Vor Änderungen echte Image-ID/Digest und betroffene Konfigurationen privat sichern.
Die beiden neuen Compose-Projekte können jeweils aus `control` bzw. `app` mit
`docker compose down` gestoppt werden; Workspace, Secrets und Jobdaten bleiben.
Nicht `--volumes` oder globale Prune-/Resetbefehle einsetzen. Für ein App-Rollback
den zuvor nachgewiesenen verfügbaren Commit-Tag verwenden. Bereits exportierte
Dokumente werden dadurch nicht zurückgenommen.
