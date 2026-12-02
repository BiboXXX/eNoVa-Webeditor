# Picard: eNoVa unter /opt/docker/enova

Hosteinrichtung vom Benutzer angelegt; laufende Webversion noch nicht nachgewiesen.
Anwendung und GitHub-/Imageabgleich
laufen unabhängig von Desktop-App und MCP-Tunnel. Der optionale Entwicklungszugang
benötigt einen eigenen verbundenen eNoVa-Tunnel. ioBroker und Transkorder bleiben
getrennt; deren Zugänge werden nicht als Hostshell verwendet.

## Ordner und Rechte

| Ordner | Zweck und Zugriff |
| --- | --- |
| `workspace` | Git-Checkout für Entwicklung, UID 10000, nur dieses Projekt |
| `jobs` | Begrenzte Entwicklungsjob-Ausgaben, UID 10000 |
| `control` | Root-eigene, fest installierte Steuerdateien und MCP-Compose |
| `app` | Root-eigene App-Compose, `.env`, verwaltete `compose.override.yaml` |
| `github.git` | Root-eigener Bare-Spiegel von GitHub-main, automatischer Fetch |
| `state` | Private Konfigurations-/Containerbackups und letzter Deploymentnachweis |
| `secrets` | Nur Tunnel-ID und Runtime-Key, außerhalb der Entwicklungsmounts |

Der Entwicklungscontainer sieht nur `workspace` und `jobs`, keinen Docker-Socket,
keine App-Konfiguration, Host-Zugangsdaten oder Tunnel-Secrets. Sein internes
Netz ist isoliert; GitHub/PyPI sind über einen begrenzten HTTPS-Proxy erreichbar.
Die Einrichtung verlangt Docker Engine >=28 und aktuelles Docker Compose V2.
Python 3 und Git müssen auf dem Debian-Host vorhanden sein. Das Image ist derzeit
für Linux amd64 gebaut; vor Installation `uname -m` prüfen.

## 1. Einmalig als root vorbereiten

Aus einem ausdrücklich geprüften Commit arbeiten:

```bash
setup_dir=$(mktemp -d /tmp/enova-setup.XXXXXX)
git clone https://github.com/BiboXXX/eNoVa-Webeditor.git "$setup_dir/source"
git -C "$setup_dir/source" checkout --detach GEPRUEFTER_COMMIT
bash "$setup_dir/source/infra/picard/prepare.sh"
```

Das Skript verweigert vorhandenes `/opt/docker/enova` und überschreibt nichts.
Es startet weder Container noch Timer. Es verschiebt auch keine vorhandene
Installation aus einem anders benannten Ordner. GitHub- und Registry-Zugangsdaten
des Chats werden nicht auf Picard übertragen. Falls ein Pull Anmeldung verlangt,
ausschließlich lokal einen passenden lesenden Zugang einrichten.

## 2. Lokale Einstellungen prüfen und Anwendung starten

```bash
nano /opt/docker/enova/app/.env
```

Die Anwendung hat keine Anmeldung oder Benutzerverwaltung. `ENOVA_IMAGE_TAG=latest`
für automatische Updates belassen. Auf Picard `ENOVA_PORT=8087` verwenden, sofern
dieser Port frei ist: 8086 ist laut Hostausgabe bereits durch Zigbee2MQTT belegt.
`ENOVA_BIND_ADDRESS=127.0.0.1` erhalten. Die generische Compose-Vorlage verwendet
weiterhin 8086; die lokale `.env` überschreibt diesen Standard.
Keine Geheimnisse in den Chat oder GitHub kopieren. Falls GHCR privat ist:

```bash
docker login ghcr.io -u BiboXXX
```

Den Token nur am Passwortprompt eingeben (lesender Paket-Zugang). Der Update-
Dienst läuft als root und benötigt dafür dieselbe lokale Registryanmeldung.
Dann den ersten Abgleich und Start ausführen:

```bash
python3 /opt/docker/enova/control/deploy.py update
python3 /opt/docker/enova/control/deploy.py status
curl -fsS http://127.0.0.1:8087/healthz
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8087/
```

Erwartet: nachgewiesene Image-/Quellrevision, Health `ready=true`, Oberfläche
ohne Anmeldung mit HTTP `200`. Der Dienst baut nichts auf Picard. Er lädt nur das veröffentlichte Image
und startet ausschließlich `web` mit der geschützten Compose-Konfiguration.

## 3. Automatischen GitHub-/Imageabgleich aktivieren

Erst nach erfolgreichem Erststart:

```bash
bash /opt/docker/enova/control/enable-updates.sh
systemctl list-timers enova-update.timer
journalctl -u enova-update.service -n 40 --no-pager
```

Das Installationsskript verweigert bereits vorhandene gleichnamige Unitdateien.
Der Timer prüft nach dem Boot und anschließend ungefähr alle fünf Minuten. Bei
Netz-/Registryfehlern bleibt der laufende Container erhalten. Desktop und Tunnel
sind für diesen Ablauf nicht erforderlich. Dies ist ein lokaler systemd-Timer,
keine ChatGPT-Aufgabe und kein allgemeiner Agent mit Hostzugriff.

Ablauf: täglicher Upstream-Sync in GitHub → Tests und erfolgreicher Webbuild →
GHCR → nächster Picard-Abgleich. Eigene Webänderungen auf main starten die
Webpipeline direkt. Der Quellnachweis des Images muss zu GitHub-main gehören;
automatische Quellrücksprünge werden abgewiesen. Ausschließlich in Java ergänzte
Funktionen werden durch diesen Ablauf nicht automatisch nach Python portiert.

Der GitHub-Fetch aktualisiert `github.git`; er überschreibt weder lokale Änderungen
noch Branches in `workspace`. Der Entwickler synchronisiert seinen Arbeitsbranch
bewusst mit `git fetch` und Merge/Rebase nach Prüfung. Unfertige Entwicklungsarbeit
führt nicht zu einer produktiven Installation. Die GitHub-Anbindung des Chats
kann weiterhin für Commits verwendet werden. Privater Git-Fetch/Push im Container
braucht bei Bedarf einen eigenen repo-begrenzten Zugang; keine Host-Schlüssel oder
kompletten Benutzerverzeichnisse einbinden.

## 4. HTTPS-Adresse einbinden

Ziel **https://enova.io.home.arpa/**. DNS auf denselben Proxy wie ioBroker setzen.
Die neue root-eigene Vorlage liegt nach Vorbereitung unter
`/opt/docker/enova/control/traefik-enova.yml`. Die bestehende ioBroker-Route wird
nicht geändert. Nur wenn noch keine eNoVa-Datei existiert:

```bash
(
  set -e
  target=/opt/docker/traefik/data_config/dynamic/enova.yml
  test ! -e "$target" && test ! -L "$target"
  install -m 0644 /opt/docker/enova/control/traefik-enova.yml "$target"
)
```

Bei vorhandener Datei zuerst lesen, privat sichern und abgleichen; kein pauschales
Überschreiben. Die Vorlage verwendet `websecure`, `secHeaders` und `ziebartCA`
sowie ein Loopback-Backend. Die Vorlagen-Backendadresse vor Installation auf
`http://127.0.0.1:8087` anpassen, passend zur lokalen `.env`. Bei aktivem File-Provider-Watching übernimmt Traefik
die Datei ohne Gesamtrestart. Danach Zertifikat, direkten Zugriff, Upload, sichtbare
iframe-Vorschau und Export im Browser prüfen. Details und Proxy-Rücknahme:
[Traefik-Anleitung](../traefik/README.md). Globale Schutzheader nicht pauschal
entfernen, wenn die Vorschau durch eine zusätzliche CSP blockiert wird.

## 5. Optional: eigener KI-Entwicklungszugang

Einen eigenen eNoVa-Tunnel erstellen und lokal bearbeiten:

```bash
nano /opt/docker/enova/secrets/tunnel.env
cd /opt/docker/enova/control
docker compose config --quiet
docker compose build workspace
docker compose up -d --wait workspace egress
docker compose up -d tunnel
docker compose ps
```

Eigene `CONTROL_PLANE_TUNNEL_ID`; bestehender Runtime-Key ist bei passenden
Read-/Use-Rechten zulässig. Keine ID eines anderen Projekts verwenden. Den Tunnel
als eigenen ChatGPT-MCP-Zugang verbinden. `project_info` muss
`BiboXXX/eNoVa-Webeditor` nennen. Kleine Jobs starten und deren tatsächlichen
Abschluss mit `job_get` prüfen. Anschließend Infrastruktur- und Webtests im
eigenen Workspace ausführen; Pythonumgebung unter `/workspace/.home` anlegen.
Vor Codeänderungen `AGENTS.md` und Projektverträge lesen.

Zwei parallele Jobs, höchstens eine Stunde pro Job, 2 MiB Log je Job; CPU, RAM,
PIDs und Dockerlogs sind begrenzt. Für dauerhafte autonome Nutzung zusätzlich
Festplattenquote oder eigenen begrenzten Datenträger einrichten. Keine
Löschautomatik für Arbeitsdaten. Einen Cloud-Aufgabentest bei ausgeschalteter
Desktop-App ausdrücklich durchführen; ein erreichbarer Tunnel allein belegt
keine autonome Dauerbearbeitung des Projekts.

## Kontrolle, Rücknahme und Wartung

```bash
python3 /opt/docker/enova/control/deploy.py status
cd /opt/docker/enova/app
docker compose ps
```

`compose.override.yaml` wird vom Werkzeug verwaltet und bei normalen Compose-
Aufrufen automatisch mitgelesen. Sie fixiert ein erhaltenes lokales Image-Tag
nach tatsächlicher Image-ID. Nicht von Hand überschreiben. Basis-Compose und
`.env` bleiben root-eigen; neue Dateien in GitHub ersetzen installierte
Steuerdateien nicht automatisch. Keine durch den Entwicklungscontainer
bearbeitbare Compose-Datei als root ausführen.

Vor jedem Imagewechsel entstehen private Sicherungen unter `state/`, einschließlich
`.env`, Compose und vollständigem Containerinspect. Nicht veröffentlichen. Das
Vorgänger-Image wird lokal getaggt erhalten. Bei fehlgeschlagenem Health-Start
wird ein zuvor gesunder Vorgänger erneut gestartet und geprüft, solange keine
zwischenzeitliche Drift vorliegt. Das fehlgeschlagene Image wird anschließend
über `state/failed-image.json` für Wiederholungen gesperrt. Bei gezieltem Wieder-
versuch erst Ursache prüfen und diesen Sperrnachweis bewusst lokal entfernen.
Keine automatische Datenträgerbereinigung; Backups/Images brauchen Überwachung.

Für manuelle Rücknahme zuerst weitere automatische Updates anhalten:

```bash
systemctl disable --now enova-update.timer
systemctl stop enova-update.service
python3 /opt/docker/enova/control/deploy.py rollback
python3 /opt/docker/enova/control/deploy.py status
```

Der letzte gesicherte Vorgänger muss verfügbar sein. Bei abweichender Konfiguration
oder anderem Containerstand wird nicht blind zurückgerollt. Ohne gesunden
Vorgänger ist keine Laufzeitrücknahme möglich; Erstinstallation gezielt mit
`docker compose down` nur im Ordner `app` stoppen. Den Timer nach einem manuellen
Rollback erst nach bewusster Versionsentscheidung wieder aktivieren; `latest`
würde sonst den neueren Build erneut anbieten. Konfigurationsänderungen separat
gezielt bereitstellen und nachweisen; bei Drift keine Statusdateien blind ändern.
Bereits exportierte Dokumente werden durch ein Image-Rollback nicht verändert.

Zum Stilllegen nur diese Timer/Compose-Projekte stoppen. `workspace`, Zugangsdaten
und persönliche Browserkontakte erhalten. Keine globalen Prunes, Resets oder
`down --volumes`. Installation, Image-ID, Version, tatsächliche Browserabnahme
und gegebenenfalls Rücknahme in `docs/operations/PICARD-STAND.md` nachtragen.

## Bestehende Passwortinstallation aktualisieren

Ab 0.1.1 sind Oberfläche und API ohne Passwort erreichbar. Nur das Image über
`python3 /opt/docker/enova/control/deploy.py update` aktualisieren; vorhandene
`.env` und Basis-Compose zunächst erhalten. Die installierte alte Compose-Datei
kann die Passwortvariable noch als Interpolationswert verlangen, während die neue
Anwendung sie vollständig ignoriert. Ungeprüftes Entfernen würde den Aufruf
blockieren oder die Driftprüfung auslösen. Später obsolet gewordene Konfiguration
separat abgeglichen entfernen. Kein erneuter Lauf von `prepare.sh` und kein
Zurücksetzen des Entwicklungscheckouts.

Die Hostausgabe am 02.12.2026 zeigte außerdem `/opt/docker` mit `775 root:root`.
Die installierte Schutzprüfung verlangt dort fehlende Gruppen-/Fremdschreibrechte.
Als gezielte Korrektur wurde `chmod g-w /opt/docker` beschrieben, ohne Rekursion;
die tatsächliche Ausführung und der Erststart sind noch nicht bestätigt.
