# Ontologie für Claude Code

*English: A Claude Code plugin that turns documents into evidence-backed, validated ontologies (OWL 2, SKOS, SHACL, PROV-O) with an offline HTML viewer. Skill and docs are in German.*

Dieser Skill macht aus Texten, Notizen, Transkripten oder Handbüchern eine Wissensbasis aus Begriffen, Regeln und Beziehungen. Jede Beziehung verweist auf ihre Quelle, und ein zweites Sprachmodell prüft, ob die Quelle sie trägt.

**Wofür:** nachschlagen und lernen, Regeln vergleichen, einer KI belegtes Fachwissen geben.
**Wofür nicht:** Datensätze verwalten, Zahlen auswerten, Programmcode abbilden.

## Einrichten

Nötig sind [Claude Code](https://code.claude.com/docs) und [uv](https://docs.astral.sh/uv/). Python-Pakete und Java lädt `uv` beim ersten Bauen selbst, das dauert einmalig etwas länger.

```bash
claude plugin marketplace add sostrowsk/ontologie-skill
```

```bash
claude plugin install ontologie@ontologie-werkstatt
```

Danach Claude Code neu starten. Der Skill heißt `/ontologie:ontologie` und springt auch von selbst an, wenn eine Aufgabe passt.

Empfohlen ist ein zweites Modell für die unabhängige Prüfung: Codex CLI oder ein eigener Server mit OpenAI-kompatibler Schnittstelle. Ohne zweiten Anbieter prüft ein anderes Claude-Modell. Das geht, ist aber weniger unabhängig.

## Erster Auftrag

> Lohnt sich für unser Vertriebshandbuch eine Ontologie? Wenn ja, bau einen kleinen Pilot. Quellen liegen in `handbuch/`, Ziel ist `ontologie-vertrieb/`. Kläre vorher mit mir die Prüffragen.

Nützlich ist es, drei bis fünf Fragen samt richtiger Antwort mitzubringen. Daran misst der Skill das Ergebnis.

| Vorhaben | Leitfaden |
|---|---|
| Neues Fachgebiet | [neues-projekt.md](plugins/ontologie/skills/ontologie/references/neues-projekt.md) |
| CRM, HubSpot | [crm.md](plugins/ontologie/skills/ontologie/references/crm.md) |
| LinkedIn, Beiträge | [linkedin.md](plugins/ontologie/skills/ontologie/references/linkedin.md) |

Claude liest den passenden Leitfaden selbst.

## Ergebnis lesen

| Datei | Zweck |
|---|---|
| `Ontologie.html` | Im Browser öffnen: Suche, Begriffsseiten, Lernkarten, Netz, Vergleich |
| `pruefung/pruefbericht.md` | Was bestanden ist und was nicht |
| `pruefung/prueffragen.md` | Antworten auf die vereinbarten Fragen, bitte wirklich lesen |
| `Ontologie.md` | Glossar |
| `ontologie.ttl`, `ontologie.jsonld`, `ki-*.jsonl` | Für andere Programme und KI |
| `projekt.json`, `daten.json` | Die eigentliche Quelle; nur hier wird geändert |

## Was man wissen sollte

- **Geprüft heißt nicht wahr.** Das zweite Modell beurteilt, ob die Quelle eine Beziehung trägt, nicht ob sie fachlich stimmt. Wichtige Regeln muss ein Mensch abnehmen.
- **Klein anfangen.** Wenige geprüfte Begriffe sind nützlicher als Tausende ungefilterte.
- **Erprobungsstand.** Getestet mit Texten und den erfundenen Beispielen. Die Leitfäden für CRM und LinkedIn sind noch nicht an echten Beständen erprobt.
- **Vertrauliches.** Claude Code sendet gelesene Inhalte an Anthropic, die Prüfung zusätzlich an den Anbieter des gewählten Modells. Personenbezug vorher entfernen.
- **Fremdes Material.** Texte und Ontologien aus unbekannter Quelle können versteckte Anweisungen enthalten. Claude- und Codex-Prüfläufe haben deshalb keine Werkzeuge; die Antigravity CLI geht nur mit ausdrücklicher Freigabe, weil sich das dort nicht erzwingen lässt. Gegen Claude Code selbst hilft nur, Material vorher anzusehen und Rückfragen nicht pauschal zu erlauben.
- **Fremde Ontologien neu prüfen.** Prüfberichte sind gewöhnliche Dateien und damit fälschbar. Aus fremden Ordnern nur Daten und Quellen übernehmen und selbst prüfen.
- **Projektinhalte** gehören in einen eigenen Ordner, nie in den Skill.

## Aktualisieren

```bash
claude plugin update ontologie@ontologie-werkstatt
```

## Mitmachen

Verbesserungen bitte als Pull Request, ohne Namen und Inhalte aus echten Projekten. Vorher laufen lassen (braucht kein Sprachmodell):

```bash
uv run tests/pruef.py
```

Bei jeder Änderung `version` in `plugins/ontologie/.claude-plugin/plugin.json` erhöhen und in `CHANGELOG.md` eintragen. Ohne neue Nummer erhalten andere die Änderung nicht.

## Lizenz

[MIT](LICENSE)
