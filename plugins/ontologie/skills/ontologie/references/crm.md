# CRM und HubSpot

Stand: mit dem erfundenen Startbeispiel geprüft, noch nicht an einem echten CRM erprobt. Deshalb mit einem Pilot aus 5 bis 10 Fragen beginnen.

## Was hineingehört
Die Ontologie erklärt, was die Daten **bedeuten** und welche Regeln gelten. Die Datensätze bleiben im CRM.

| Hinein | Nicht hinein |
|---|---|
| Objektarten: Kontakt, Firma, Deal, Ticket | einzelne Personen, Firmen, Deals |
| Status und Phasen mit Eintritts- und Austrittsbedingung | aktueller Status eines Datensatzes |
| Bedeutung wichtiger Felder samt internem Feldnamen | Feldwerte |
| Zuständigkeiten nach Rolle | Namen von Beschäftigten |
| Regeln zu Qualifizierung, Übergabe, Pflichtangaben | Verkaufszahlen und Berichte |

Will jemand Zahlen („Wie viele Deals stehen in Phase X?“), beantwortet das CRM sie. Die Ontologie liefert dazu die Definition von X.

## Quellen
Vertriebshandbuch, Feld- und Phasenbeschreibungen, Schulungsunterlagen, Gespräche mit Marketing und Vertrieb. Aus HubSpot genügen meist die **Eigenschaften und Pipelines**, also die Einrichtung statt der Kontakte. Nur lesend zugreifen. Nichts im CRM ändern, ohne dass es ausdrücklich beauftragt ist.

- Anzeigename und interner Name sind verschieden. Den internen Namen als Alternativnamen oder in der Definition festhalten, sonst fragt eine KI später das falsche Feld ab.
- Welche Phasen und Felder es gibt, im jeweiligen Konto nachsehen. Nicht aus allgemeinem HubSpot-Wissen ergänzen: Pipelines und Felder sind anpassbar.
- Einrichtung und gelebte Praxis weichen oft ab. Beides als Aussagen mit Quelle aufnehmen und als Gegensatz markieren.

## Datenschutz
Kontakte, E-Mails, Notizen und Gesprächsmitschriften enthalten Personenbezug. Vor der Auswertung entfernen; Namen auch aus Zitaten, Dateinamen und `SPEC.md`. Zitate wörtlich halten heißt dann: eine anonymisierte Kopie der Quelldatei anlegen und daraus zitieren, das Original unverändert lassen. Geht das nicht, erst klären, ob die Verarbeitung erlaubt ist, und nur ein Modell auf eigenen Rechnern verwenden. Achtung: Auch Claude Code selbst überträgt Gelesenes an seinen Anbieter; `lokal:` schützt nur die Prüfaufträge.

## Schema
`assets/start-crm/` zeigt vier Klassen (Objekt, Status, Merkmal, Rolle) und drei Beziehungen (gilt für, erfordert, übergibt). Beim Erweitern häufig nützlich: Ausschlussgrund, Ereignis, Folge zwischen Status.

Typische Fehler:
- „Qualifiziert“ als ein Begriff, obwohl Marketing und Vertrieb Verschiedenes meinen. Zwei Begriffe mit Abgrenzung anlegen.
- Lebenszyklus eines Kontakts und Phase eines Deals vermischen.
- Eine Phase über das beschreiben, was nach ihr passiert, statt über die Bedingung für den Eintritt.

## Gute Prüffragen
1. Was muss vorliegen, bevor ein Deal in Phase X darf?
2. Worin unterscheiden sich marketing- und vertriebsqualifiziert?
3. Welche Rolle übergibt wann an wen?
4. Welches Feld belegt Bedingung Y, und wie heißt es intern?
5. Welche Regel wurde zuletzt geändert?
6. Gegenprobe: Gibt es Status ohne Bedingung?

## Nutzen im Alltag
Eine KI schlägt zuerst mit `suchen` die Bedeutung nach und fragt dann das CRM ab. In der Antwort stehen Definition mit Fundstelle und Zahl mit Abrufdatum getrennt.
