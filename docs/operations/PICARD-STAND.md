# Betriebsstand eNoVa-Webeditor

Stand: 02.12.2026. **Webversion 0.1.1 ist auf Picard gestartet, healthy und unter
https://enova.io.home.arpa/ ohne Anmeldung erreichbar. Import, Vorschau, XML-/ZIP-
Export und Flurstückteilung sind über die produktive HTTPS-API geprüft.**

## Installierte Version und Quellen

- Installierter Webquellcommit: `1a4cb4bf200c7e585721f239c51f215b48dcc628`.
- Veröffentlichtes Image:
  `ghcr.io/biboxxx/enova-webeditor:1a4cb4bf200c7e585721f239c51f215b48dcc628`.
- Registry-Digest und vom Host gemeldete Image-ID:
  `sha256:a0fa7820ce84d05a22ec0a143ba34ae3379473324d51714bf15a72523da2932d`.
- Die lokale Compose-Override fixiert dieses tatsächlich verfügbare Image als
  `local/enova-pinned:a0fa7820ce84d05a22ec0a143ba34ae3379473324d51714bf15a72523da2932d`.
- Backend: ausschließlich Host-Loopback, Port 8087. Die bisherige Passwortpflicht
  ist in der installierten App-Compose entfernt (`legacy_password_in_compose=false`).
- Root-Betriebszugang aus geprüftem Quellstand
  `9b52a761c5ae92d13d7c4fe01dac22a2ec6ca520`; MCP-Health meldet Version 0.2.0.
- Vorhandener Entwicklungscheckout zuletzt auf `64707bf6` und unverändert
  nachgewiesen; dieser Checkout ist kein Nachweis der produktiven Webversion.
- Ursprüngliche Forkbasis: `1c4b52d6b6bf71359372687e356af608fb4b4a35` aus
  `it-at-m/eNoVa-Editor`. Vorlagen, Fachregeln und Java-Referenzquellen bleiben erhalten.

Die Python-/FastAPI-Webanwendung verwendet SaxonC-HE, ohne Java im Laufzeitimage.
Das Image ist für Linux amd64 gebaut und geprüft. Ein später fortgeschrittenes
GitHub-main oder `latest` ersetzt diese konkrete Versionszuordnung nicht.

## Tatsächliche Bereitstellung auf Picard

Konfigurationscheck und Status wurden über den begrenzten Hostbroker gelesen.
Vor dem Start: gültige Konfiguration, Port 8087, kein Webcontainer.
Der feste Betriebsauftrag `update` mit ID
`3561613470544a1c9a3b25046d195dc7` wurde gestartet und anschließend bis zum
tatsächlichen Abschluss `succeeded` zurückgelesen.

Start am 02.12.2026 gegen 11:07 Uhr MEZ. Installierte Quellrevision und Image-ID
stimmen mit dem geprüften Webbuild überein. Nach dem Funktionstest erneut
bestätigt: `running=true`, `health=healthy`, `restart_count=0`.
Die gefilterten Betriebsereignisse zeigen Prozessstart, abgeschlossenen
Anwendungsstart und lauschenden Server. Keine freien Rohlogs veröffentlicht.

Die vom Benutzer vorgenommene Entfernung der alten Compose-Passwortpflicht
ist durch den positiven Konfigurationscheck nachgewiesen. Der Chat hat weder
`.env` noch die Basis-Compose oder Traefik überschrieben.
Die tatsächlich installierte Traefik-Datei wurde nicht gelesen/geändert.

## Liveprüfungen

- **Browser:** `https://enova.io.home.arpa/` öffnet jetzt eNoVa statt Zigbee2MQTT,
  ohne Passwortdialog. Version v0.1.1, Startoberfläche und Datei-Auswahl sichtbar;
  keine vom Browser gemeldeten JavaScript-/Konsolenfehler. Oberfläche visuell geprüft.
- **HTTPS-Health:** `ready=true`, Version 0.1.1 und erwartete Upstream-Revision.
- **HTTPS-API ohne Zugangsdaten:** Katalog, XML-Import, Antwortvorschau, XML-Export,
  ZIP-Export mit `antwort.html` und `xjustiz_nachricht.xml`, Aufteilen in drei
  wohlgeformte Flurstück-XML-Dateien erfolgreich.
- Exportierte XML ist wohlgeformt, enthält die synthetischen Testangaben und
  keine vorgetäuschten PKCS#7-Verweise. Ein Testexport hatte 24877 Bytes.
  Das ist ein Funktionstest-Ergebnis, kein Paketmanifest oder stabiler Ausgabehash.
- Die HTTPS-API-Prüfungen verwendeten System-curl mit aktiver Zertifikatsprüfung,
  ohne unsichere TLS-Optionen und ohne Authorization-Header.
- Ausschließlich die öffentliche Upstream-Beispieldatei und synthetische Kontakte
  verwendet. Keine echten Benutzerdokumente oder persönlichen Konfigurationen
  übernommen, keine Kontakte im Browser gespeichert.

Der produktive Datei-Auswahldialog ließ sich in der verwendeten
Browserautomation nicht als Filechooser übernehmen. Der vollständige
Import-/Vorschau-/Downloadablauf ist daher live über die HTTPS-API geprüft,
nicht als vollständig abgeschlossener manueller Browserworkflow.
Den Browser-Dateidialog und die sichtbare iframe-Vorschau unter den tatsächlich
vorhandenen Proxy-Schutzheadern separat abnehmen. Der vollständige Browserablauf
war bereits im CI-Browser ohne Credentials erfolgreich.

## Versions- und Infrastrukturprüfungen in GitHub

- [Webpipeline](https://github.com/BiboXXX/eNoVa-Webeditor/actions/runs/46841054636):
  23 XML-/API-Tests, JavaScript-/Compose-Prüfung ohne Passwort, Chromium-Workflow
  einschließlich Upload/Vorschau/Download, Desktop/Mobil-Screenshots und kein
  horizontaler Überlauf bei 390 px. Tatsächlich gebauter unprivilegierter
  Read-only-Container mit begrenztem tmpfs ohne Passwort gestartet; Katalog und
  unsignierter XML-Export geprüft. Commit-Tag und latest erfolgreich veröffentlicht.
- [Betriebszugangs-Pipeline](https://github.com/BiboXXX/eNoVa-Webeditor/actions/runs/46852209478):
  25 Infrastruktur-/Protokoll-/Installertests sowie sechs echte Docker-
  Update-/Rollbacktests erfolgreich. Datei-/Netzwerkgrenzen des Entwicklungs-
  containers, schreibgeschützter Unix-Socket-Mount, erlaubte UID 10000 und
  verweigerte UID 10001 tatsächlich geprüft. Installations-/Rücknahmelogik mit
  Dateifixtures und simulierten systemd-Aufrufen geprüft; reale Hostinstallation
  wurde durch diese CI-Tests allein nicht behauptet.
- Geänderte Repositorydateien und Nachweise vollständig zurückgelesen.
  CI-Rollbacktests ersetzen keinen tatsächlich durchgeführten Picard-Rollback.

## Zugang und Grenzen

Der eNoVa-MCP-Zugang ist funktional. Entwicklungskommandos laufen im isolierten
Container. Der root-eigene Hostbroker akzeptiert ausschließlich feste
eNoVa-Aktionen: Status, bereinigte Betriebsereignisse, Konfigurationscheck,
Update, Rücknahme und Jobkontrolle. Weil die unmittelbar verfügbaren MCP-
Werkzeugnamen noch den bisherigen Entwicklungsumfang zeigten, wurden die
festen Aktionen über den bereits installierten `ops_client` im Entwicklungsjob
aufgerufen; Entwicklungsexitcode und Betriebsjobabschluss separat geprüft.

Kein Host-Docker-Socket im Entwicklungscontainer, kein freier Host-Shell- oder
Dateizugriff. `app`, `control`, `.env` und private Sicherungen bleiben vor
direktem Entwicklungszugriff geschützt. Traefik und andere Projekte liegen
außerhalb dieses Betriebsprotokolls. Der Hostdienst selbst benötigt root-/
Dockerrechte; seine erlaubten Anfragen werden durch geprüften Code begrenzt.

## Verhalten und Datenschutz

Oberfläche, statische Dateien und API haben keine Authentifizierung oder
Benutzerverwaltung. `ENOVA_USERNAME` und `ENOVA_PASSWORD` werden nicht mehr
ausgewertet. Keine dauerhafte serverseitige Dokumentablage.
Import → Angaben ergänzen → Vorschau → XML/ZIP exportieren bleibt der Ablauf.
Temporäre Verarbeitungsdateien werden entfernt; optionale Kontaktspeicherung
erfolgt nur auf ausdrückliche Auswahl im Browser. Request-/XML-Größenlimits,
Parserprüfungen, CSP/iframe-Isolation und Containerbegrenzungen bleiben erhalten.
Export bleibt unsigniert; keine beBPo-Versendung oder vollständige XSD-/Fachabnahme.

## Sicherung und Rücknahmebasis

Der ausgeführte feste Updater sichert die betroffenen Konfigurationen und
Container-Metadaten privat unter `state/` und fixiert das tatsächlich geladene
Image. Die konkreten privaten Sicherungsinhalte wurden nicht in den Chat
übernommen. Die Installation des Betriebszugangs verfügt zusätzlich über die
vom Installer angelegte private Rücknahmebasis `state/ops-install-*`.

Dies war die erste nachgewiesene eNoVa-Webinstallation: Vorher war kein
Webcontainer vorhanden. **Es gibt deshalb noch keinen gesunden produktiven
Vorgänger für `production_rollback`.** Kein erfolgreicher Picard-Rollback behauptet.
Für Rücknahme dieser Erstinstallation gegebenenfalls den eNoVa-Update-Timer
anhalten und ausschließlich das Compose-Projekt im Ordner `app` stoppen;
Quellen, Konfigurationen und Sicherungen erhalten. Keine globalen Prunes oder
`down --volumes`. Bereits exportierte Dokumente bleiben von Code-Rücknahmen unberührt.

Die ältere veröffentlichte Version 0.1.0 aus
`9530f38066c839f48d42032e633da059ebc9ede4` ist kein nachgewiesener produktiver
Vorgänger. Ihre lokale Verfügbarkeit und erforderliche Passwortkonfiguration
wären vor einer bewusst gewünschten Installation erneut zu prüfen.

## Automatischer GitHub-Abgleich und offene Punkte

GitHub-Webbuild, Veröffentlichung und der feste Hostupdatepfad sind eingerichtet;
ein manueller Betriebsaufruf hat Fetch, Imageübernahme und Start jetzt bewiesen.
Der Aktivierungszustand von `enova-update.timer` ist durch die derzeitigen
Betriebswerkzeuge nicht auslesbar und wurde noch nicht bestätigt.
Für unbeaufsichtigte automatische Imageübernahme diesen Timer einmalig auf
Picard aktivieren bzw. seinen vorhandenen Status prüfen. Der MCP-/Betriebszugang
und die laufende Webanwendung funktionieren bereits unabhängig davon.

Weiter offen:
- Aktivierung und tatsächlicher späterer Lauf des automatischen Update-Timers.
- Produktiver Browserworkflow einschließlich Dateiauswahl, sichtbarer iframe-
  Vorschau und Download; HTTPS-API dafür bereits erfolgreich geprüft.
- Fachliche/XSD-Abnahme der tatsächlich verwendeten Nachrichten.
- Bei Bedarf repo-begrenzter Git-Zugang im Entwicklungscontainer, Datenträgerquote
  und tatsächlicher Cloud-Aufgabentest bei ausgeschalteter Desktop-App.

Der tägliche kompatible Upstream-Sync bleibt eingerichtet; ein zukünftiger
Zeitplanlauf/neuer Upstream-Merge ist nicht allein durch den Build nachgewiesen.
Ausschließlich in Java ergänzte Funktionen benötigen weiterhin gezielte Portierung.

Anleitungen: [Picard](../../infra/picard/README.md),
[Traefik](../../infra/traefik/README.md), [Webarchitektur](../../web/ARCHITECTURE.md).
