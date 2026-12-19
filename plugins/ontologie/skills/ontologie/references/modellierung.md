# Modellierung

## Aufbau
- **Begriffe** sind SKOS-Konzepte und zugleich Instanzen genau einer Fachklasse. Das trennt das kleine, stabile Schema (Klassen) vom wachsenden Vokabular (Instanzen). Nicht für jeden Begriff eine OWL-Klasse anlegen.
- **Hierarchie** über `skos:broader`, nur innerhalb einer Klasse und ohne Zyklen.
- **Fachbeziehungen** sind eigene OWL-Eigenschaften mit Richtung, Definitions- und Wertebereich.
- **Belege**: Jede Beziehung hat einen Belegknoten zu ihren Aussagen, jede Aussage eine Fundstelle in einer Quelle (PROV-O). So bleibt jede Kante nachprüfbar.
- **Aussagen** geben wieder, was eine Quelle sagt. Sie sind nicht automatisch wahr und tragen einen Prüfstatus.

OWL und SHACL tun Verschiedenes: OWL schließt unter offener Welt, eine fehlende Angabe ist dort kein Fehler. Pflichtangaben prüft SHACL. Logische Regeln nur setzen, wo sie einer Prüffrage dienen; für reine Begriffssammlungen trägt SKOS mit SHACL.

Einzelne Personen, Firmen, Produkte oder Orte sind keine Fachbegriffe im engen Sinn. Werden sie gebraucht, bekommen sie eine eigene Klasse und keine Unterbegriffe.

## Gute Klassen und Beziehungen
Klassen schließen sich gegenseitig aus und lassen sich in einem Satz abgrenzen. Wenn zwei Personen einen Begriff verschieden einordnen würden, Definition schärfen oder Klassen vereinen. Beziehungen sind Verben mit einer Bedeutung. „hängt zusammen mit“ ist keine. Wird die Beschreibung einer Beziehung im Auftrag nicht mitgegeben, urteilen Prüfer nach eigenem Verständnis.

## Häufige Fehler
| Fehler | Beispiel | Besser |
|---|---|---|
| Teil-von als Art-von | Motor unter Auto | eigene Beziehung „Teil von“ |
| Aufzählung als Hierarchie | „Basis: A und B“ → A unter B | weglassen |
| Gegenstand als Mittel | Serverumzug – umgesetzt mit – Server | weglassen |
| Einzelbeispiel als Regel | einmal mit X gezeigt → nutzt X | Aussage behalten, keine Beziehung |
| Vergleich als Alternative | „anders als Y“ → Alternative zu Y | nur bei ausdrücklicher Austauschbarkeit |
| Umgekehrte Wirkung | Folge beeinflusst Ursache | Richtung prüfen |
| Synonym als Unterbegriff | PLZ unter Postleitzahl | zusammenlegen |
| Zu viel zusammengelegt | Kennzahl und ihr Kehrwert | trennen |
| Definition aus einem Beispiel | „Getränkekiste mit 12 Flaschen“ | allgemein fassen |

## SKOS-Regeln
Ein bevorzugter Name je Sprache (S14). Alternativnamen nie gleich dem bevorzugten (S13). `related` nie zwischen Begriffen derselben Ober-Unter-Kette (S27). Ein Alternativname darf zu zwei Begriffen gehören, die Suche zeigt dann beide; der Prüfbericht listet solche Namen. Ist er zugleich Hauptname eines anderen Begriffs, lässt das Skript ihn weg und meldet es. Die Hierarchie ohne Kreise ist eine Regel dieses Skills, SKOS selbst verlangt sie nicht.

## Bewusst nicht enthalten
Kein Datenbankserver, keine Einbettungen, kein Community-GraphRAG, kein RDF 1.2 oder SHACL 1.2. Für einige Tausend Aussagen fehlt ein belegter Vorteil, oder der Standard ist noch Entwurf (Dezember 2026). Erst wenn der `suchtest` mit Volltextsuche nicht reicht, Einbettungen daneben messen.

## Grundlagen
- Text- gegen Graphsuche: https://arxiv.org/abs/2502.11371 (einfache Fakten: Textsuche vorn, mehrstufige Fragen: einzelne Graphverfahren rund drei Punkte besser)
- Selbsttests: Yang u. a. 2021, 222 Studien, g = 0,50: https://gwern.net/doc/psychology/spaced-repetition/2021-yang.pdf
- Verteiltes Wiederholen: https://wixtedlab.ucsd.edu/publications/wixted/Cepeda_et_al_%282006%29.pdf ; die Abstände 1, 3, 7, 14, 30 Tage sind eine Setzung, kein belegtes Optimum
- Modelle als Prüfer und ihre Verzerrungen: https://aclanthology.org/2025.ijcnlp-long.18.pdf
- Zitate als Textanker: https://www.w3.org/TR/annotation-model/
- SKOS: https://www.w3.org/TR/skos-reference/
- SHACL (Empfehlung 2017): https://www.w3.org/TR/shacl/ ; SHACL 1.2 war im Dezember 2026 noch Entwurf
- LOT-Vorgehen (Anforderungen, Umsetzung, Veröffentlichung, Pflege): https://zenodo.org/records/10890090
- OOPS!-Fehlerkatalog: https://oops.linkeddata.es/catalogue.jsp ; der Webdienst lädt Inhalte hoch, also nicht für Privates
- Schema im Auftrag und nachträgliche Korrektur: https://arxiv.org/abs/2605.29168 (gültige Tripel stiegen dort von 63 bis 68 % auf 97 bis 98 %)
- Sprachmodelle als Prüfer von Prüffragen: https://arxiv.org/abs/2507.14552v1 ; falsche KI-Hinweise verschlechterten dort menschliche Urteile deutlich
- Stufenprüfung aus Syntax, Reasoner, SHACL, SPARQL, OOPS!: https://pmc.ncbi.nlm.nih.gov/articles/PMC13848457 (kleine Machbarkeitsstudie)
