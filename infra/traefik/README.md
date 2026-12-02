# Traefik-Anbindung auf Picard

Ziel: **https://enova.io.home.arpa/**.
Die Vorlage `enova.yml` übernimmt aus der vom Benutzer bereitgestellten
ioBroker-Route die vorhandenen Namen `websecure`, `secHeaders` und `ziebartCA`.
Nur Hostregel, Router-/Servicename und Backendport unterscheiden sich.

## Voraussetzungen

- Webanwendung gestartet und lokal unter `http://127.0.0.1:8086/healthz` bereit.
- `.env`: `ENOVA_BIND_ADDRESS=127.0.0.1`, `ENOVA_PORT=8086` und
  fester erfolgreich geprüfter Image-Tag. Die vorhandene Loopback-Bindung erhalten.
- Interner DNS-Eintrag `enova.io.home.arpa` zeigt auf denselben HTTPS-Proxy wie
  `iobroker.io.home.arpa`.
- Der vorhandene File-Provider liest
  `/opt/docker/traefik/data_config/dynamic/` und die genannten Middleware-,
  EntryPoint- und Resolverdefinitionen sind tatsächlich aktiv.

Die Anwendung und die eNoVa-Vorlage verwenden keine Anmeldung. Es wird keine
`auth`-Middleware ergänzt. Auf Picard ist 8086 bereits durch Zigbee2MQTT belegt;
bei lokaler Auswahl von 8087 sowohl `.env` als auch die neue eNoVa-Route auf
`127.0.0.1:8087` abstimmen. Die Vorlage verwendet generisch noch 8086.

## Gezielte Bereitstellung

Nur die neue Datei `/opt/docker/traefik/data_config/dynamic/enova.yml` anlegen;
`iobroker.yml` und andere Router nicht ändern. Falls dort bereits eine eNoVa-
Datei existiert, zunächst vollständig lesen, privat außerhalb des überwachten
Verzeichnisses sichern und unmittelbar vor Schreiben erneut vergleichen.
Keine Kopie aus einem inzwischen durch die KI bearbeitbaren Workspace ungeprüft
als root installieren; die unten referenzierte veröffentlichte Vorlage bzw.
einen festen überprüften Quellstand verwenden.

Bei aktiviertem File-Provider-Watching übernimmt Traefik die Datei automatisch.
Kein Neustart aller Docker-Dienste. Wenn die Route nicht erscheint, erst die
Traefik-Logs auf Parser-, Provider-, Middleware- und Resolverfehler prüfen.
Die Vorlage selbst konfiguriert keine DNS-Einträge oder CA-Zugangsdaten.

## Prüfung

Auf Picard zuerst die Anwendung ohne Proxy prüfen:

```bash
curl -fsS http://127.0.0.1:8086/healthz
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8086/
getent hosts enova.io.home.arpa
```

Erwartet: Health mit `ready=true`, die Oberfläche ohne Anmeldung liefert `200`,
DNS liefert die vorgesehene Proxyadresse. Danach im Browser HTTPS-Adresse öffnen:
Zertifikat vertrauenswürdig und für diesen Namen gültig, direkter Zugriff, Upload,
sichtbare Vorschau und Export mit einer synthetischen Testdatei prüfen. Auch die
Vorschau im iframe prüfen: die tatsächlichen globalen `secHeaders` sind noch nicht
vollständig gelesen und könnten die Content Security Policy beeinflussen.
Eine solche Abweichung gezielt für eNoVa abgleichen, globale Schutzheader nicht
pauschal entfernen. Keine Zertifikatsprüfung zur Abnahme abschalten.

Die Anwendung erlaubt bis zu 8 MiB XML und bis zu 12 MiB JSON-Request. Die Vorlage
ergänzt keine Buffering-Middleware und führt damit keine zusätzliche temporäre
Dokumentablage im Proxy ein. Bereits vorhandene zusätzliche Größenlimits müssen
diesen Bereich zulassen.

## Rücknahme und Status

Für eine neu angelegte Route nur `enova.yml` wieder aus dem überwachten Ordner
entfernen und die übrigen Routen kontrollieren. Wurde eine bestehende eNoVa-Route
gezielt ersetzt, nach Driftprüfung deren private Sicherung wiederherstellen.
Zugangsdaten, Anwendungsdaten und bestehende ioBroker-Route erhalten.

Diese Konfiguration ist vorbereitet und als YAML strukturell geprüft. Sie wurde
aus dem Chat nicht auf Picard geschrieben; DNS, Zertifikat, Proxyaktivierung und
Browserfunktion sind noch nicht live bestätigt.
