# Betriebsstand eNoVa-Webeditor

Stand: 02.12.2026. **Webversion 0.1.2 ist auf Picard installiert, healthy und unter
https://enova.io.home.arpa/ ohne Anmeldung erreichbar. Die GUI verwendet sachliche
Funktionsbezeichnungen und kurze Bedienhinweise. Die neue Oberfläche wurde live
geprüft; der fachliche HTTPS-API-Ablauf war zuvor mit Version 0.1.1 erfolgreich.**

## Installierte Version und Quellen

- Installierter Webquellcommit: `5cee5b8999c360e22bff80888d6bdbf4a18d61fc`.
- Veröffentlichtes Image:
  `ghcr.io/biboxxx/enova-webeditor:5cee5b8999c360e22bff80888d6bdbf4a18d61fc`.
- Registry-Digest und vom Host gemeldete Image-ID:
  `sha256:ea337fc2046683a298b0f07a83e38d7aa71468faf987df87c2517fc5f1f9109d`.
- Die lokale Compose-Override fixiert dieses tatsächlich verfügbare Image als
  `local/enova-pinned:ea337fc2046683a298b0f07a83e38d7aa71468faf987df87c2517fc5f1f9109d`.
- Backend: ausschließlich Host-Loopback, Port 8087; keine Passwortpflicht in der
  installierten App-Compose (`legacy_password_in_compose=false`).
- Root-Betriebszugang aus geprüftem Quellstand
  `9b52a761c5ae92d13d7c4fe01dac22a2ec6ca520`; MCP-Health zuletzt Version 0.2.0.
- Vorhandener Entwicklungscheckout zuletzt auf `64707bf6` und unverändert
  nachgewiesen; dieser Checkout ist kein Nachweis der produktiven Webversion.
- Ursprüngliche Forkbasis: `1c4b52d6b6bf71359372687e356af608fb4b4a35` aus
  `it-at-m/eNoVa-Editor`. Vorlagen, Fachregeln und Java-Referenzquellen bleiben erhalten.

Die Python-/FastAPI-Webanwendung verwendet SaxonC-HE, ohne Java im Laufzeitimage.
Das Image ist für Linux amd64 gebaut und geprüft. Ein später fortgeschrittenes
GitHub-main oder `latest` ersetzt diese konkrete Versionszuordnung nicht.

## Tatsächliche Bereitstellung auf Picard

Vor dem Update wurde Version 0.1.1 aus
`1a4cb4bf200c7e585721f239c51f215b48dcc628` als laufend und healthy nachgewiesen.
Nach erfolgreicher vollständiger Webpipeline wurde ausschließlich der feste
eNoVa-Betriebsauftrag `update` mit ID `24d45d8cb3b945089b83a35bea505aec`
gestartet und bis zum tatsächlichen Abschluss `succeeded` zurückgelesen.

Übernahme am 02.12.2026 gegen 11:28 Uhr MEZ. Installierte Quellrevision und
Image-ID stimmen mit dem geprüften Webbuild überein. Nach dem Wechsel bestätigt:
`running=true`, `health=healthy`, `restart_count=0`, Port 8087.
Der geprüfte Updatepfad sichert Konfiguration und Vorgängerimage vor dem Wechsel
privat und prüft auf Drift. Kein pauschales Zurücksetzen des Entwicklungscheckouts.
Persönliche Browserkontakte und lokale Hostkonfiguration wurden nicht geändert.

Werbende Texte wie „XJustiz. Einfach bearbeiten.“, „Vom Ersuchen zur Antwort.“,
„Digitaler Arbeitsplatz“ und „Alles im Blick.“ sind entfernt. Verwendet werden
„XJustiz-Nachricht bearbeiten“, „Nachricht öffnen“, „Antwort“ und
„Dokumentvorschau“ mit kurzen Bedienhinweisen. Dekorative Einführungstexte und
die Einleitung im Kontaktdialog sind entfernt; die Überschrift ist kompakter.
Die Vorgabe für sachliche GUI-Texte steht dauerhaft in `AGENTS.md`.

Der Chat hat weder `.env` noch die Basis-Compose oder Traefik überschrieben.
Die tatsächlich installierte Traefik-Datei wurde nicht gelesen/geändert.

## Liveprüfungen

- **Browser:** `https://enova.io.home.arpa/` öffnet jetzt eNoVa statt Zigbee2MQTT,
  ohne Passwortdialog. Version v0.1.2, sachliche Überschriften, Startoberfläche und Datei-Auswahl sichtbar;
  keine vom Browser gemeldeten JavaScript-/Konsolenfehler. Neue Oberfläche visuell geprüft.
- **HTTPS-Health:** aktuelle Version 0.1.2; der Docker-Healthcheck ist healthy.
  Die Upstream-Revision bleibt unverändert.
- **Fachlicher HTTPS-API-Livetest auf Version 0.1.1:** Katalog, XML-Import,
  Antwortvorschau, XML-Export ohne Zugangsdaten,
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

- [Webpipeline](https://github.com/BiboXXX/eNoVa-Webeditor/actions/runs/46860235125):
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
Container-Metadaten privat unter `state/` und fixiert die tatsächlichen Images.
Private Sicherungsinhalte wurden nicht in den Chat übernommen.
Die Installation des Betriebszugangs verfügt zusätzlich über die vom Installer
angelegte private Rücknahmebasis `state/ops-install-*`.

Gesunder produktiver Vorgänger ist nun Version 0.1.1 aus
`1a4cb4bf200c7e585721f239c51f215b48dcc628` mit Image-ID
`sha256:a0fa7820ce84d05a22ec0a143ba34ae3379473324d51714bf15a72523da2932d`.
Dieser Stand wurde unmittelbar vor dem Update laufend und healthy gelesen.
Der Updatepfad erhält das alte lokale Image-Tag und vermerkt den Vorgänger für
`production_rollback`. Eine tatsächliche Rücknahme auf Picard wurde nicht
durchgeführt. Bei bewusster Rücknahme eNoVa-Autoupdates pausieren und danach
Version, Health und Browser prüfen; Drift darf nicht überschrieben werden.
Bereits exportierte Dokumente und Browserkontakte bleiben davon unberührt.
Keine globalen Prunes oder `down --volumes`.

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
