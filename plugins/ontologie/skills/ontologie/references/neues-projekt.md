# Neues Projekt

## Lohnt sich eine Ontologie?
| Lage | Empfehlung |
|---|---|
| Begriffe werden verschieden benutzt, Regeln stehen verstreut, eine KI soll belegt antworten | Ontologie, klein beginnen |
| Regeln und Zusammenhänge sollen verglichen oder über mehrere Schritte verfolgt werden | Ontologie |
| Nur einzelne Dokumente wiederfinden | Volltextsuche genügt |
| Nur 10 bis 30 Begriffe einheitlich erklären | Glossar genügt |
| Zahlen auswerten, Datensätze verwalten | Datenbank oder Fachsystem; die Ontologie erklärt höchstens deren Bedeutung |
| Niemand kann oder will Ergebnisse fachlich prüfen und pflegen | Noch nicht anfangen |

Sage es offen, wenn eine einfachere Lösung reicht.

## Klären, bevor etwas entsteht
Nur fragen, was Auftrag und Material offenlassen:
1. Wer nutzt das Ergebnis, und welche Entscheidung oder Aufgabe wird damit besser?
2. Welche 5 bis 10 Fragen muss es beantworten? Wie lauten bei drei davon die richtigen Antworten?
3. Welche Quellen gelten, und welche gewinnt bei Widerspruch?
4. Was bleibt draußen?
5. Enthält das Material Personenbezug, Geschäftsgeheimnisse oder fremde Rechte? Welche Modelle dürfen es sehen?
6. Wer nimmt fachlich ab, und wer pflegt später?

## Erster Durchgang
Ein Pilot hat 5 bis 10 Prüffragen, 2 bis 5 Quellen und höchstens etwa 60 Aussagen. Er durchläuft alle Schritte bis zur Abnahme. Danach entscheiden:
- **Weiter**, wenn die Prüffragen richtig beantwortet sind und die Nutzenden damit arbeiten wollen.
- **Schema ändern**, wenn Wichtiges nicht hineinpasst oder Zuordnungen strittig sind. Jetzt ist das noch billig.
- **Aufhören**, wenn Suche oder Glossar dasselbe leisten.

## Auf mehrere Projekte anwenden
- Je Fachgebiet ein eigener Ordner und Namensraum. Nicht alles in eine große Ontologie ziehen.
- Gleiche Begriffe in zwei Ontologien mit `gleich_wie` verknüpfen, statt sie zu kopieren.
- Projektinhalte gehören nie in den Skill-Ordner oder dessen Repository. Dorthin gehören nur allgemeine Verbesserungen, ohne Namen und Inhalte aus dem Projekt.
- `projekt.json`, `daten.json`, `SPEC.md` und die Quellen versionieren; der Rest lässt sich neu bauen. Die Prüfergebnisse unter `pruefung/` aufheben.
