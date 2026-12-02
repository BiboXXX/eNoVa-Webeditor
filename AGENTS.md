# eNoVa-Webeditor

## Einstieg

Zuerst `README.md`, `web/README.md` und `web/ARCHITECTURE.md` lesen. Bei Arbeiten
an Picard zusätzlich `infra/picard/README.md` und den aktuellen Betriebsnachweis
lesen. Bestehende Quellen und tatsächlich bereitgestellte Version getrennt prüfen.

## Projektgrenzen

- Ursprungsprojekt: `it-at-m/eNoVa-Editor`. Dessen Java-Bestand, XML-Fachregeln,
  Codelisten und Beispiele bleiben für nachvollziehbare Übernahmen erhalten.
- Automatischer Upstream-Sync übernimmt Quelländerungen und baut nach Tests neu.
  Neue ausschließlich in Java implementierte Funktionen werden dadurch nicht
  automatisch nach Python übersetzt; solche Änderungen separat fachlich portieren.
- Die Webanwendung liegt unter `web/`, verwendet Python und SaxonC-HE und braucht
  keine Java-Laufzeit. Fachregeln aus der XSLT nicht stillschweigend neu erfinden.
- Das Compose im Repositoryroot startet die Webanwendung. Das getrennte Compose
  unter `infra/picard` dient ausschließlich dem optionalen KI-Entwicklungszugang.
- GUI-Texte bleiben sachlich: Funktionsbezeichnungen und kurze Bedienhinweise,
  keine Werbeslogans, Nutzenversprechen oder dekorativen Einführungstexte.
- Die Webanwendung hat ausdrücklich keine Anmeldung oder Benutzerverwaltung.
  Keine neue Passwortpflicht ohne Auftrag einführen.
- Keine echten Dokumente, Kontaktdaten, Passwörter oder Livebackups veröffentlichen.
  Hochgeladene Dokumente werden nicht dauerhaft serverseitig gespeichert.
- Export ist unsigniert. Keine Referenz auf eine nicht vorhandene PKCS#7-Datei
  erzeugen und keine XSD-/Fachabnahme allein aufgrund von Parser-/Regressionstests behaupten.

## Prüfung und Veröffentlichung

Python-/API-Verträge, Browserablauf und gebauten Container prüfen. Upstream-
Übernahmen müssen ohne Konflikte und mit erfolgreichen Tests erfolgen; Fehler
nicht durch schwächere Tests beheben. Kein Force-Push, keine pauschalen Resets.
Images eindeutig nach Commit versionieren; `latest` erst nach erfolgreicher
Pipeline veröffentlichen. Build ist kein Live-Deployment. Vor Liveänderungen
betroffene Konfigurationen und tatsächliche Rücknahmebasis privat sichern,
unmittelbar vor Schreiben erneut auf Änderungen prüfen, anschließend Livewirkung
und installierte Version prüfen. Offene Schritte ausdrücklich dokumentieren.

## Picard-Integration

Ziel ist `/opt/docker/enova`. Der Entwicklungszugang darf nur `workspace` und
`jobs` schreiben. Root-eigene Steuerdateien, App-Konfiguration, Bare-Git-Spiegel
und Sicherungen bleiben außerhalb seiner Mounts. Der optionale Update-Timer
synchronisiert GitHub und genau den Webdienst mit geprüftem Image; er führt
keinen Code und keine Compose-Dateien aus dem schreibbaren Checkout als root aus.
Änderungen an installierten Steuerdateien benötigen eine gezielte Aktualisierung;
GitHub-Sync ersetzt sie nicht automatisch.

Der optionale Betriebszugang nutzt ausschließlich den root-eigenen
`ops_host.py` über einen lokal eingebundenen Unix-Socket. Nur feste eNoVa-Aktionen
sind erlaubt; keine freien Pfade, Shellbefehle oder Docker-API-Weiterleitung.
Mutationen mit `production_job_get` bis zum Abschluss prüfen. Rohlogs,
Containerinspect, Compose-Inhalte und Sicherungen nicht in den Chat übernehmen.
Vor Rücknahme automatische eNoVa-Updates pausieren; andere Projekte und Traefik
bleiben außerhalb des Betriebszugangs.
