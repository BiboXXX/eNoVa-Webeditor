# Architektur und Verträge der Webanwendung

## Grenzen

Python/FastAPI stellt statische HTML-/CSS-/JavaScript-Dateien und eine zustandslose
JSON-API bereit. SaxonC-HE 12.10 führt die vorhandene XSLT 3.0 aus; lxml übernimmt
sicheres XML-Parsen und die XPath-1.0-Platzhalter der HTML-Vorlagen. JavaFX und
eine Java-Laufzeit werden im Webcontainer nicht verwendet. Java bleibt ausschließlich
als upstreamseitige Referenz und für dessen eigene CI-Tests erhalten.

`Input.htm`, `Output.htm`, `answer-transform.xsl`, `codelists.properties`,
`decision-config.xml`, `schriftgutobjekte.xml` und `codelists/` bleiben die
versionierten Fachquellen im Repositoryroot. Kein manuell auseinanderlaufender
zweiter Regelsatz. Jede Änderung daran löst die Webpipeline aus.

## Ablauf

1. Der Browser hält die ausgewählte Eingabedatei ausschließlich im aktuellen Tab.
   Er sendet Base64-kodierte XML-Daten zur API. Dateigröße maximal 8 MiB; der
   Server begrenzt den gesamten Request vor dem JSON-Parsen auf 12 MiB.
2. Der Parser prüft Namespace, Nachrichtentyp und vorhandenes Ersuchen wie der
   upstreamseitige Eingangstest. DTDs, Entities und externe XML-Auflösung werden
   abgewiesen. Das ist keine vollständige XSD-Validierung.
3. Der Renderer wertet vertrauenswürdige Vorlagen aus und escaped alle XML-Werte.
   Die Vorschau läuft in einem iframe ohne Skriptberechtigung und erhält eine
   eigene Content Security Policy. In den alten Vorlagen enthaltene dynamische
   JavaScript-Aufräumfunktionen werden im iframe bewusst nicht ausgeführt.
4. Die API prüft Fragen und Entscheidungen gegen `decision-config.xml`. Entfernte
   Fragen werden ausgelassen, zusätzliche bekannte Fragen sind möglich; die
   Formularreihenfolge bleibt erhalten. Doppelte Fragen werden abgewiesen.
5. Für jede Antwort werden persönliche Kontaktdaten und Absender in einem
   separaten temporären Verzeichnis erzeugt. Die unveränderte Fach-XSLT wird dort
   mit festen lokalen Ressourcen ausgeführt. SaxonC darf nur Dateiprotokolle
   auflösen; Eingabewerte können keinen Konfigurationspfad vorgeben. Pro Antwort
   eigene Prozessorinstanz; höchstens zwei gleichzeitige Transformationen.
6. Aus der Schriftgutvorlage werden Verweise auf nicht erzeugte Signaturdateien
   entfernt und Dokumentkennungen neu vergeben. Der Export ist ausdrücklich
   unsigniert. Das Original wird nicht verändert. XML-Ausgabe erfolgt in UTF-8
   mit CRLF; ZIP enthält XML und lesbare HTML-Antwort.
7. Aufteilen nach Flurstücken folgt dem ursprünglichen `FlurstueckSplitter`: je
   ausgewähltem Flurstück eine Kopie mit nur der zugehörigen Beschreibung und
   diesem Flurstück. Die geöffnete Eingabe bleibt erhalten. Die aufgeteilten
   Eingaben sind keine neu signierten oder versendeten Nachrichten.

## Konfiguration und Datenschutz

Oberfläche, statische Dateien und API sind ohne Anmeldung verfügbar. Es gibt
keine Benutzerverwaltung und keine Passwortkonfiguration. Alte `ENOVA_USERNAME`-/
`ENOVA_PASSWORD`-Werte werden nicht ausgewertet; auch die Health-Prüfung benötigt
sie nicht. Standardmäßig wird der Port ausschließlich auf Host-Loopback gebunden;
für Netzwerkzugriff einen HTTPS-Reverseproxy verwenden. Der Browser sendet XML
und Kontaktangaben nur an denselben Server. Keine externen Fonts, CDNs, Analyse-
oder Telemetriedienste. Keine dauerhafte serverseitige Dokumentablage und keine
XML-/Kontaktfelder in Validierungsfehlermeldungen. Temporäre Dateien werden nach
jedem Transformationsaufruf entfernt. Access-Logging ist deaktiviert.

Kontaktangaben bleiben im Tab; nur durch ausdrückliche Auswahl können sie im
lokalen Browser gespeichert werden. XML-Dateien werden nie in localStorage
geschrieben. Beendigung des Tabs verwirft dessen nicht gespeicherte Bearbeitung.
Keine Mehrbenutzer-Aktenverwaltung, kein Signaturdienst und keine beBPo-Anbindung.
XSD- und fachliche Abnahme der produktiv verwendeten Nachrichten bleiben separat.

## Upstream und Builds

`web/upstream.json` dokumentiert die übernommene Revision von
`it-at-m/eNoVa-Editor`. Täglicher und manuell auslösbarer Sync arbeitet zunächst
auf einem lokalen Kandidatenbranch. Er mergt ohne Force und prüft Python-/API-
Tests, Java-Referenztests und den gebauten Webcontainer. Bei Konflikten oder
Prüffehlern wird main nicht verschoben. Bei konkurrierenden main-Änderungen
scheitert der normale Push, statt sie zu überschreiben.

Nach erfolgreichem Push löst der Sync die Webpipeline ausdrücklich per
workflow_dispatch aus, weil mit GITHUB_TOKEN erzeugte Pushes nicht zuverlässig
eine weitere Push-Pipeline starten. Die vollständige Webpipeline prüft zusätzlich
den Browserablauf und veröffentlicht nur erfolgreiche main-Builds in GHCR mit
festem Commit-Tag und als `latest`. Der Upstream-Sync selbst führt keinen Produktiv-Rollout aus. Ein gesondert
auf Picard aktivierter Update-Timer kann erfolgreiche Images übernehmen. Er benötigt aktivierte Actions und Schreibrechte des
Workflowtokens im Fork. Bei abgeschalteten Zeitplänen gibt es keinen Sync.

## Docker und Rücknahme

Der Webcontainer läuft als UID 10001, mit schreibgeschütztem Rootdateisystem,
begrenztem temporärem Speicher und ohne Docker-Socket. Die separate optionale
KI-Entwicklungsumgebung darf keine Compose-Dateien des Hosts verändern oder
beliebige Container steuern. Deren installierte Steuerdateien liegen außerhalb
des schreibbaren Quellcheckouts.

Vor einem Produktivupdate tatsächlich installierten Image-Digest/Commit und
betroffene Konfiguration privat sichern. Feste Image-Tags für nachvollziehbare
Rollouts und Rücknahme verwenden. Frühere Images nicht pauschal löschen. Ein
Imagewechsel macht heruntergeladene oder bereits weitergegebene XML-Dateien
nicht rückgängig.

## Geschützter Picard-Abgleich

`infra/picard/deploy.py` ist ein einmalig aus festem Commit root-eigen installiertes
Werkzeug für genau den eNoVa-Webdienst. Ein Bare-Spiegel hält GitHub-main aktuell,
ohne den veränderbaren Entwicklungscheckout zurückzusetzen. Der Timer lädt nur
Images aus dem festgelegten GHCR-Repository. Image-Quelllabel, vollständige Revision
und Zugehörigkeit zu GitHub-main werden geprüft; automatische Quellrücksprünge
werden abgewiesen. Das setzt den bestehenden vertrauenswürdigen GHCR-Buildweg
voraus und ist keine unabhängige kryptografische Build-Attestierung.

Die root-eigene Basis-Compose und `.env` werden nicht aus GitHub ersetzt. Das
Werkzeug fixiert die tatsächliche lokale Image-ID durch ein erhaltenes Image-Tag
und eine separat verwaltete `app/compose.override.yaml`. Vor dem Wechsel sichert
es Konfiguration und vollständige Container-Metadaten privat unter `state/`,
prüft erneut auf Drift und wartet auf Docker-Health. Bei Fehlern wird ein zuvor
gesunder Vorgänger reaktiviert und geprüft; dasselbe fehlgeschlagene Image wird
nicht periodisch erneut installiert. Ohne gesunden Vorgänger gibt es keine
versprochene Laufzeitrücknahme. Manuelle Konfigurations-/Containerdrift kann eine
Rücknahme blockieren. Quellcheckout, Dokumentexporte und Browserkontakte werden
durch ein Image-Rollback nicht verändert. Host-Docker bleibt ausschließlich
beim lokalen Hostdienst, nicht beim Entwicklungscontainer.
