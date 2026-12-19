# Formate

## projekt.json
| Feld | Inhalt |
|---|---|
| `titel`, `beschreibung`, `version`, `sprache`, `rechte` | Angaben zur Ontologie |
| `namensraum` | Endet auf `:`, `/` oder `#`. Privat: `urn:mein-thema:` |
| `quellenpfad` | Ordner der Quelldateien, relativ zum Zielordner |
| `klassen` | `{"Name": "Beschreibung"}`, ASCII, Großbuchstabe am Anfang. Vergeben: Fachbegriff, Aussage, Fundstelle, Quelle, Beziehungsbeleg |
| `klassennamen` | Optional: `{"Groesse": "Größe"}`, Anzeigename in der Ansicht |
| `beziehungen` | `{"name": {"label", "umgekehrt", "beschreibung", "von": [Klassen] oder "*", "nach": ebenso, "symmetrisch": true, "gleiche_klasse": true, "voraussetzung": true}}`, die letzten drei optional. `voraussetzung`: Das Ziel muss man vorher können; Kreise meldet `bauen`, Lernkarten richten sich danach |
| `arten`, `phasen` | Erlaubte Werte für Aussagen. Leere Liste = Feld nicht benutzt |
| `vergleichsklasse` | Klasse für die Vergleichsansicht, sonst `null` |
| `prueffragen` | `{"CQ01": ["Frage", "SPARQL"]}`; Präfixe `:`, `skos:`, `rdfs:`, `prov:` sind gesetzt. Dritter Eintrag: `{"erwartet": [["Spalte1", "Spalte2"]], "genau": true}` nennt Zeilen, die vorkommen müssen (`genau`: und keine anderen); `"leer"`, wenn nichts kommen darf; `"leer_ok"`, wenn null Treffer zulässig sind. `SERVICE` und `FROM` sind gesperrt |
| `gegensaetze_geprueft` | Optional: Satz zum Ergebnis der Widerspruchssuche, auch wenn nichts gefunden wurde; erscheint in der Ansicht |
| `mehrdeutige_namen_behalten` | Optional `false`: Alternativnamen weglassen, die zu mehreren Begriffen gehören |
| `zitate_pflicht` | `true`: Jede Fundstelle braucht ein wörtliches Zitat |
| `suchtest` | Optional: `[["Frage", ["richtige Aussage-ID"]]]` |
| `vollstaendigkeit` | Optional: Satz mit dem Ergebnis der Vollständigkeitsprobe, erscheint im Prüfbericht |

## daten.json
- `begriffe`: `{"id": {"name", "klasse", "definition", "andere": [], "en", "ober": id oder null, "belege": [Aussage-IDs, die die Definition tragen], "abgrenzung", "beispiel" (beide optional), "gleich_wie": [URIs gleicher Begriffe in anderen Vokabularen, optional]}}`. Eine ID ohne `|`, kurz, sprechend und dauerhaft: Aus ihr entsteht die IRI. Quellen werden über ihren Pfad erkannt, Dateien also nicht ohne Anpassung umbenennen.
- `aussagen`: `{"id": {"text", "art", "phase", "begriffe": [Begriffs-IDs], "quellen": [[Datei oder URL, Stelle, "JJJJ-MM-TT", "wörtliches Zitat"]], "pruefstatus"}}`. Datum (leer: `""`) und Zitat sind optional. Prüfstatus: `ungeprüft` (ohne Angabe), `modellgeprüft`, `bestätigt` (durch einen Menschen), `strittig`, `verworfen` (bleibt in der Datei, fehlt in allen Ausgaben). `modellgeprüft` erst setzen, wenn ein anderes Modell die Aussage mit dem Original verglichen hat; die Prüfung der Beziehungen allein genügt nicht. In KI-Export und Suche wird daraus bei Gegensätzen `strittig` oder `abgelöst`. Optional sind `gilt_fuer` (Teilmenge von `begriffe`, für die die Aussage wirklich gilt, statt sie nur zu erwähnen) und `hinweis` (Auffälligkeit, etwa ein vermuteter Rechenfehler; erscheint an der Aussage). Aussagen ohne Begriff werden weggelassen und gezählt.
- `beziehungen`: `[["von-id", "beziehung", "nach-id", ["Aussage-ID"]]]`
- `gegensaetze`: `[{"a", "b", "art": "widerspricht" oder "aktualisiert", "grund"}]`; bei `aktualisiert` ist `a` die neuere. Korrigiert eine Quelle etwas, das in keiner anderen steht, gehört das in den `hinweis` der Aussage.

- `lernfragen`: optional, `[{"begriff": ID, "frage", "loesung", "belege": [Aussage-IDs], "ziel"}]`. Der Lernstand liegt nur im Browser, nie in der Ontologie.

Eingabefehler meldet `bauen` gesammelt, bevor etwas geschrieben wird.

## SPARQL-Bausteine
- Wörtliches Zitat: `?f :zitat ?z`, Abgrenzung `skos:scopeNote`, Beispiel `skos:example`
- Name: `?x skos:prefLabel ?name`, alle Begriffe einer Klasse: `?x a :Klasse`
- Beziehung mit Beleg und Quelle: `?z a :Beziehungsbeleg ; :beziehung "nutzt" ; :subjekt ?x ; :objekt ?y ; :gestuetztAuf ?a . ?a :text ?text ; :belegtDurch ?f . ?f :stelle ?stelle ; :inQuelle/:datei ?datei`
- Aussagen zu einem Begriff: `?a :behandelt ?x` (erwähnt) oder `?a :giltFuer ?x` (gilt dafür), dazu `?a :behandelt ?x ; :art "Regel" ; :text ?text`
- Gegensätze: `?a :aktualisiert ?b`, `?a :widerspricht ?b`
- Mit `GROUP_CONCAT` über ein `OPTIONAL` in rdflib `COALESCE(?v, "")` verwenden, sonst bricht die Abfrage bei fehlendem Wert ab.
- `:datum` und `:datei` hängen an der Quelle, nicht an der Fundstelle: `?a :belegtDurch/:inQuelle/:datum ?d`. `:datum` ist Text im Format JJJJ-MM-TT und lässt sich so sortieren und mit `MIN`/`MAX` auswerten.
