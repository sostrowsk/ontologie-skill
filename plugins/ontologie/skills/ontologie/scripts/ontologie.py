# /// script
# requires-python = ">=3.10"
# dependencies = ["rdflib>=7", "pyshacl>=0.26", "owlready2>=0.46", "jdk4py"]
# ///
"""Baut, prüft und repariert eine Ontologie aus projekt.json und daten.json.
  uv run ontologie.py neu ORDNER                         Vorlagen anlegen
  uv run ontologie.py bauen ORDNER                       RDF, Prüfbericht, Ansicht, KI-Export (Exitcode 1 bei Fehlern)
  uv run ontologie.py auftraege ORDNER ART ZIEL.jsonl    ART: beziehungen | oberbegriffe | definitionen; [--n 100 --saat x --abnahme] = Stichprobe, [--nur ID ID] = einzelne
  uv run ontologie.py anwenden ORDNER ART ANTWORTEN.json abgelehnte Einträge streichen, Definitionen übernehmen; [--ausser ID ID] = Fehlurteile übergehen
  uv run ontologie.py stichprobe ORDNER ANTWORTEN.json --von "Modellname"   Abnahmestichprobe eintragen
  uv run ontologie.py zusammenlegen ORDNER WEG BLEIBT --grund "…"          Begriff WEG in Begriff BLEIBT überführen
  uv run ontologie.py suchen ORDNER "Frage" [--n 8] [--originale] [--bestaetigt]         Aussagen, Begriffe und Nachbarn als JSON, ohne Netz
Formate: references/formate.md"""
import argparse, collections, datetime, hashlib, json, math, os, random, re, sqlite3, sys, tempfile, unicodedata
HIER = os.path.dirname(os.path.abspath(__file__)); NS = {}
INTERN = {'behandelt', 'giltFuer', 'belegtDurch', 'inQuelle', 'widerspricht', 'aktualisiert', 'subjekt', 'objekt', 'gestuetztAuf', 'beziehung', 'text', 'art', 'phase', 'pruefstatus', 'hinweis', 'stelle', 'datei', 'datum', 'definitionsquelle', 'zitat', 'pruefsumme'}
STATUS = ['ungeprüft', 'modellgeprüft', 'bestätigt', 'strittig', 'verworfen']
TEXTE = ('.md', '.txt', '.vtt', '.srt', '.csv', '.html', '.htm')
KERN = ['Fachbegriff', 'Aussage', 'Fundstelle', 'Quelle', 'Beziehungsbeleg']
norm = lambda s: re.sub(r'[\s\-–/]+', '', s.casefold())
lies = lambda *p: json.load(open(os.path.join(*p), encoding='utf-8'))
AUSSERHALB = False
def quelle(O, P, d):
    """Pfad einer lokalen Quelldatei. Fremde Projektdateien sollen keine beliebigen Dateien des Rechners öffnen können."""
    z = os.path.realpath(os.path.join(O, P.get('quellenpfad', '.'), d))
    if not AUSSERHALB and not any(os.path.commonpath([z, w]) == w for w in map(os.path.realpath, (O, '.'))): ende(f'Quelle {d} liegt außerhalb von Zielordner und aktuellem Ordner ({z}). Nur wenn das so gewollt ist: --quellen-ausserhalb')
    return z
def schreib(x, *p):
    z = os.path.join(*p); d = os.path.dirname(z) or '.'
    if len(p) > 1:
        w = os.path.realpath(p[0])
        if os.path.commonpath([os.path.realpath(d), w]) != w: ende(f'{d} ist eine Verknüpfung aus dem Zielordner heraus, dort wird nichts geschrieben')
    os.makedirs(d, exist_ok=True); h, neu_ = tempfile.mkstemp(dir=d, prefix='.neu-')
    with os.fdopen(h, 'w', encoding='utf-8') as f: f.write(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, indent=1))
    os.chmod(neu_, 0o644); os.replace(neu_, z)
def kurz(s):
    for a, b in zip('äöüÄÖÜß', ('ae', 'oe', 'ue', 'Ae', 'Oe', 'Ue', 'ss')): s = s.replace(a, b)
    return re.sub(r'[^A-Za-z0-9]+', '-', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()).strip('-') or 'x'
def ende(text): sys.exit('Eingabefehler:\n' + '\n'.join(f'- {t}' for t in (text if isinstance(text, list) else [text])))
glatt = lambda t: re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', t).translate(str.maketrans('„“”‚‘’–—', '"""\'\'\'--'))).strip().casefold()
zahlen = lambda t: set(re.findall(r'\d+(?:[.,:]\d+)*', t))
NEIN = re.compile(r'\b(nicht|kein\w*|nie|niemals|ohne|not|no|never)\b', re.I)
def nutzbar(v): return bool(v.get('begriffe')) and v.get('pruefstatus') != 'verworfen'
def wilson(ja, n, z=1.96): p = ja / n; m = p + z * z / (2 * n); w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)); return (m - w) / (1 + z * z / n), (m + w) / (1 + z * z / n)
def zyklen(kanten):
    """Knoten, die über die Kanten zu sich selbst zurückführen."""
    G = collections.defaultdict(set); [G[a].add(b) for a, b in kanten]; Z = set()
    for a in list(G):
        w, o = set(), list(G[a])
        while o:
            x = o.pop()
            if x not in w: w.add(x); o += G.get(x, ())
        a in w and Z.add(a)
    return Z
def klassen(P, p, seite): v = P['beziehungen'][p][seite]; return list(P['klassen']) if v == '*' else v

def eingabe(P, D, doppelt_ok=False):
    """Formale Fehler der Eingabe mit klarer Meldung, bevor RDF entsteht."""
    F, B, A = [], D.get('begriffe'), D.get('aussagen'); T = lambda v: isinstance(v, list) and all(isinstance(x, str) for x in v)
    if not isinstance(B, dict) or not isinstance(A, dict) or not all(isinstance(v, dict) for v in [*B.values(), *A.values()]): return ['begriffe und aussagen müssen Objekte der Form {"id": {…}} sein']
    for i, b in B.items(): F += [f'Begriff {i}: {x} muss eine Liste von Texten sein' for x in ('andere', 'belege', 'gleich_wie') if not T(b.get(x, []))] + [f'Begriff {i}: {x} muss Text sein' for x in ('name', 'klasse', 'definition') if not isinstance(b.get(x), str)] + [f'Begriff {i}: {x} muss Text sein' for x in ('abgrenzung', 'beispiel') if not isinstance(b.get(x, ''), str)] + ([f'Begriff {i}: ober muss Text oder null sein'] if not isinstance(b.get('ober'), (str, type(None))) else [])
    for a, v in A.items(): F += [f'Aussage {a}: {x} muss eine Liste von Texten sein' for x in ('begriffe', 'gilt_fuer') if not T(v.get(x, []))] + ([f'Aussage {a}: text muss Text, quellen eine Liste sein'] if not isinstance(v.get('text'), str) or not isinstance(v.get('quellen'), list) else []) + ([f'Aussage {a}: ID darf kein | enthalten'] if '|' in a else [])
    for x in D.get('beziehungen', []): isinstance(x, list) and len(x) == 4 and T(x[:3]) and T(x[3]) or F.append(f'Beziehung {x}: erwartet ["von", "beziehung", "nach", ["Aussage"]]')
    for x in D.get('gegensaetze', []): isinstance(x, dict) and all(isinstance(x.get(y), str) for y in ('a', 'b', 'art')) or F.append(f'Gegensatz {x}: a, b und art nötig')
    for x in D.get('lernfragen', []): isinstance(x, dict) and all(isinstance(x.get(y), str) and x[y] for y in ('begriff', 'frage', 'loesung')) and T(x.get('belege')) and x['belege'] or F.append(f'Lernfrage {x}: begriff, frage, loesung und belege (Aussage-IDs) nötig')
    if F: return F
    if not B or not any(map(nutzbar, A.values())): return ['Mindestens ein Begriff und eine nicht verworfene Aussage mit zugeordnetem Begriff nötig']
    F += [f'Prüffrage {n}: ID nur aus Buchstaben, Ziffern, - und _' for n in P.get('prueffragen', {}) if not re.fullmatch(r'[A-Za-z0-9_-]{1,60}', n)]
    for k in P['klassen']:
        if not re.fullmatch(r'[A-Z][A-Za-z0-9]*', k) or k in KERN: F.append(f'Klasse {k}: Großbuchstabe am Anfang, nur ASCII, nicht {KERN}')
    for p, v in P['beziehungen'].items():
        if not re.fullmatch(r'[a-z][A-Za-z0-9]*', p): F.append(f'Beziehung {p}: kleiner Anfangsbuchstabe, nur ASCII')
        if p in INTERN: F.append(f'Beziehung {p}: Name ist intern vergeben')
        for x in ('label', 'beschreibung'):
            if not v.get(x): F.append(f'Beziehung {p}: {x} fehlt')
        if v.get('symmetrisch') and (v.get('von') != '*' or v.get('nach') != '*') and set(v.get('von') or []) != set(v.get('nach') or []): F.append(f'Beziehung {p}: symmetrisch verlangt gleiche Klassen in von und nach')
        for s in ('von', 'nach'):
            if v.get(s) != '*' and (not v.get(s) or not set(v[s]) <= set(P['klassen'])): F.append(f'Beziehung {p}: {s} fehlt oder nennt unbekannte Klasse')
    namen = {}
    for i, b in B.items():
        if b.get('klasse') not in P['klassen']: F.append(f'Begriff {i}: unbekannte Klasse {b.get("klasse")}')
        if not b.get('name'): F.append(f'Begriff {i}: Name fehlt'); continue
        if norm(b['name']) in namen and not doppelt_ok: F.append(f'Doppelter Name {b["name"]}: {i} und {namen[norm(b["name"])]}. Gleiche Bedeutung zusammenlegen, verschiedene mit Zusatz benennen, etwa „Bank (Geldinstitut)“')
        namen[norm(b['name'])] = i
        if not b.get('definition'): F.append(f'Begriff {b["name"]}: Definition fehlt')
        if b.get('ober') and b['ober'] not in B: F.append(f'Begriff {b["name"]}: Oberbegriff {b["ober"]} unbekannt')
        F += [f'Begriff {b["name"]}: Beleg {a} unbekannt' for a in b.get('belege', []) if a not in A]
    for a, v in A.items():
        if not v.get('text') or not v.get('quellen'): F.append(f'Aussage {a}: Text oder Quelle fehlt')
        for q in v.get('quellen') or []:
            if not isinstance(q, list) or len(q) not in (2, 3, 4) or not isinstance(q[3] if len(q) > 3 else '', str) or not all(isinstance(x, str) and x for x in q[:2]): F.append(f'Aussage {a}: Quelle braucht [Datei, Stelle], dazu wahlweise Datum und wörtliches Zitat, als Text, ist {q}')
            elif len(q) > 3 and q[3] and not glatt(q[3]): F.append(f'Aussage {a}: Zitat besteht nur aus Leerzeichen')
            elif len(q) > 2 and q[2] and not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])', str(q[2])): F.append(f'Aussage {a}: Datum {q[2]} nicht JJJJ-MM-TT')
        F += [f'Aussage {a}: gilt_fuer {b} fehlt in begriffe' for b in v.get('gilt_fuer', []) if b not in v.get('begriffe', [])]
        F += [f'Aussage {a}: Begriff {b} unbekannt' for b in v.get('begriffe', []) if b not in B]
        if P.get('arten') and v.get('art') not in P['arten']: F.append(f'Aussage {a}: Art {v.get("art")} nicht in arten')
        if P.get('phasen') and v.get('phase') not in P['phasen']: F.append(f'Aussage {a}: Phase {v.get("phase")} nicht in phasen')
        if v.get('pruefstatus', STATUS[0]) not in STATUS: F.append(f'Aussage {a}: pruefstatus {v["pruefstatus"]} nicht in {STATUS}')
    for x in D.get('lernfragen', []):
        if x['begriff'] not in B or any(a not in A or not nutzbar(A[a]) for a in x['belege']): F.append(f'Lernfrage „{x["frage"][:60]}“: Begriff oder Beleg unbekannt, ohne Begriff oder verworfen')
    paare, leer = set(), {a for a, v in A.items() if not nutzbar(v)}
    for i, b in B.items():
        if '|' in i: F.append(f'Begriff {i}: ID darf kein | enthalten')
        w, j = set(), i
        while j in B and j not in w: w.add(j); j = B[j].get('ober')
        if j == i: F.append(f'Hierarchiezyklus bei {b.get("name")}')
    for s, p, o, q in D.get('beziehungen', []):
        if (s, p, o) in paare: F.append(f'Beziehung {s} {p} {o} doppelt: Belege zusammenführen')
        paare.add((s, p, o))
        if s == o: F.append(f'Beziehung {s} {p} {o}: verweist auf sich selbst')
        F += [f'Beziehung {s} {p} {o}: Beleg {a} hat keine Begriffe oder ist verworfen' for a in q if a in leer]
        if p not in P['beziehungen'] or s not in B or o not in B: F.append(f'Beziehung {s} {p} {o}: unbekannt')
        elif not q or any(a not in A for a in q): F.append(f'Beziehung {s} {p} {o}: Beleg fehlt oder unbekannt')
    gp = [(x.get('a'), x.get('b')) for x in D.get('gegensaetze', [])]; len(set(gp)) < len(gp) and F.append('Gegensatz doppelt')
    for x in D.get('gegensaetze', []):
        if any(A.get(x[y], {}).get('pruefstatus') == 'verworfen' for y in 'ab'): F.append(f'Gegensatz {x["a"]} / {x["b"]}: Aussage ist verworfen, Eintrag entfernen')
        if x['a'] not in A or x['b'] not in A or x['art'] not in ('widerspricht', 'aktualisiert'): F.append(f'Gegensatz {x}')
    return F

def schema(P, ttl_q=lambda s: json.dumps(s, ensure_ascii=False)):
    q = ttl_q; K = list(P['klassen']); liste = lambda v: '( ' + ' '.join(':' + k for k in v) + ' )'
    bereich = lambda v: ':Fachbegriff' if v == '*' or set(v) == set(K) else ':' + v[0] if len(v) == 1 else f'[ a owl:Class ; owl:unionOf {liste(v)} ]'
    kopf = ''.join(f'@prefix {a}: <{b}> .\n' for a, b in (('', P['namensraum']), ('owl', 'http://www.w3.org/2002/07/owl#'), ('rdf', 'http://www.w3.org/1999/02/22-rdf-syntax-ns#'), ('rdfs', 'http://www.w3.org/2000/01/rdf-schema#'), ('xsd', 'http://www.w3.org/2001/XMLSchema#'), ('skos', 'http://www.w3.org/2004/02/skos/core#'), ('prov', 'http://www.w3.org/ns/prov#'), ('dct', 'http://purl.org/dc/terms/'), ('sh', 'http://www.w3.org/ns/shacl#')))
    s = kopf + f'\n<{P["namensraum"].rstrip(":/#")}> a owl:Ontology ; dct:title {q(P["titel"])}@de ; dct:description {q(P["beschreibung"])}@de ; owl:versionInfo {q(P["version"])} ; dct:rights {q(P.get("rechte", "Rechte nicht festgelegt"))}@de .\n'
    s += 'skos:Concept a owl:Class . skos:ConceptScheme a owl:Class . prov:Entity a owl:Class .\n' + ''.join(f'{p} a owl:ObjectProperty .\n' for p in ('skos:broader', 'skos:narrower', 'skos:inScheme', 'skos:topConceptOf', 'skos:hasTopConcept', 'prov:wasDerivedFrom', 'skos:exactMatch')) + ''.join(f'{p} a owl:AnnotationProperty .\n' for p in ('skos:prefLabel', 'skos:altLabel', 'skos:definition', 'skos:scopeNote', 'skos:example', 'dct:title', 'dct:description', 'dct:rights'))
    kl = lambda n, o, b, l=None: f':{n} a owl:Class ; rdfs:subClassOf {o} ; rdfs:label {q(l or n)}@de ; rdfs:comment {q(b)}@de .\n'
    s += kl('Fachbegriff', 'skos:Concept', 'Begriff des Fachvokabulars; jede Instanz gehört zu genau einer Fachklasse.') + ''.join(kl(k, ':Fachbegriff', b) for k, b in P['klassen'].items())
    s += kl('Aussage', 'prov:Entity', 'Belegte Behauptung aus einer oder mehreren Quellen.') + kl('Fundstelle', 'prov:Entity', 'Stelle in einer Quelle.') + kl('Quelle', 'prov:Entity', 'Dokument, aus dem Aussagen stammen.') + kl('Beziehungsbeleg', 'prov:Entity', 'Verknüpft eine Fachbeziehung mit den Aussagen, die sie tragen.')
    if len(K) > 1: s += f'[] a owl:AllDisjointClasses ; owl:members {liste(K)} .\n'
    s += f'[] a owl:AllDisjointClasses ; owl:members {liste(KERN)} .\n' + (f':Fachbegriff owl:equivalentClass [ a owl:Class ; owl:unionOf {liste(K)} ] .\n' if len(K) > 1 else '')
    ob = lambda n, d, r, l, b, t='': f':{n} a owl:ObjectProperty{t} ; rdfs:label {q(l)}@de ; rdfs:comment {q(b)}@de ; rdfs:domain {d} ; rdfs:range {r} .\n'
    for p, v in P['beziehungen'].items(): s += ob(p, bereich(v['von']), bereich(v['nach']), v['label'], v['beschreibung'], ' , owl:SymmetricProperty' if v.get('symmetrisch') else '')
    F = ' , owl:FunctionalProperty'
    s += ob('behandelt', ':Aussage', ':Fachbegriff', 'behandelt', 'Die Aussage handelt von dem Begriff.') + ob('giltFuer', ':Aussage', ':Fachbegriff', 'gilt für', 'Die Aussage gilt als Regel oder Erklärung für den Begriff, erwähnt ihn also nicht nur.') + ob('belegtDurch', ':Aussage', ':Fundstelle', 'belegt durch', 'Fundstelle der Aussage.') + ob('inQuelle', ':Fundstelle', ':Quelle', 'in Quelle', 'Dokument der Fundstelle.', F)
    s += ob('widerspricht', ':Aussage', ':Aussage', 'widerspricht', 'Beide gelten nicht zugleich als allgemeine Regel.', ' , owl:SymmetricProperty') + ob('aktualisiert', ':Aussage', ':Aussage', 'aktualisiert', 'Die neuere Aussage löst die ältere ab.', ' , owl:AsymmetricProperty , owl:IrreflexiveProperty')
    s += ob('subjekt', ':Beziehungsbeleg', ':Fachbegriff', 'Subjekt', 'Ausgangsbegriff der belegten Beziehung.', F) + ob('objekt', ':Beziehungsbeleg', ':Fachbegriff', 'Objekt', 'Zielbegriff der belegten Beziehung.', F)
    s += ob('gestuetztAuf', '[ a owl:Class ; owl:unionOf ( :Beziehungsbeleg :Fachbegriff ) ]', ':Aussage', 'gestützt auf', 'Aussage, die Beziehung oder Definition trägt.') + ':giltFuer rdfs:subPropertyOf :behandelt . skos:broader owl:inverseOf skos:narrower . :belegtDurch rdfs:subPropertyOf prov:wasDerivedFrom . :gestuetztAuf rdfs:subPropertyOf prov:wasDerivedFrom .\n'
    for n, d, b in (('beziehung', 'Beziehungsbeleg', 'Kurzname der belegten Beziehung.'), ('text', 'Aussage', 'Wortlaut der Aussage.'), ('art', 'Aussage', 'Art der Aussage, etwa Regel oder Beispiel.'), ('phase', 'Aussage', 'Abschnitt im Ablauf, in dem die Aussage gilt.'), ('pruefstatus', 'Aussage', 'Ob die Aussage an der Quelle geprüft wurde.'), ('hinweis', 'Aussage', 'Auffälligkeit, etwa ein vermuteter Rechenfehler.'), ('stelle', 'Fundstelle', 'Seite, Abschnitt oder Zeitmarke.'), ('zitat', 'Fundstelle', 'Wörtlicher Auszug an dieser Stelle.'), ('pruefsumme', 'Quelle', 'SHA-256 der Quelldatei beim Bau.'), ('datei', 'Quelle', 'Datei oder Kennung der Quelle.'), ('datum', 'Quelle', 'Datum JJJJ-MM-TT als Text, weil xsd:date nicht zum OWL-2-Typensatz gehört.'), ('definitionsquelle', 'Fachbegriff', 'quelle = durch Aussagen getragen, fachwissen = ergänzt.')):
        s += f':{n} a owl:DatatypeProperty , owl:FunctionalProperty ; rdfs:label {q(n)}@de ; rdfs:comment {q(b)}@de ; rdfs:domain :{d} ; rdfs:range xsd:string .\n'
    f = kopf + '\n'
    for k in K:
        f += f':Form{k} a sh:NodeShape ; sh:targetClass :{k} ; sh:property [ sh:path skos:prefLabel ; sh:minCount 1 ; sh:uniqueLang true ; sh:message "S14: genau ein bevorzugter Name je Sprache" ] , [ sh:path skos:definition ; sh:minCount 1 ; sh:maxCount 1 ; sh:message "Definition fehlt oder doppelt" ] , [ sh:path skos:altLabel ; sh:disjoint skos:prefLabel ; sh:message "S13: Alternativname gleich bevorzugtem Namen" ] , [ sh:path :definitionsquelle ; sh:in ( "quelle" "fachwissen" ) ; sh:minCount 1 ; sh:maxCount 1 ] , [ sh:path skos:broader ; sh:class :{k} ; sh:message "Oberbegriff muss derselben Klasse angehören" ]'
        for p, v in P['beziehungen'].items():
            von, nach = klassen(P, p, 'von'), klassen(P, p, 'nach')
            if v.get('symmetrisch'): von, nach = sorted(set(von) | set(nach)), sorted(set(von) | set(nach))
            if v.get('gleiche_klasse'): nach = [k]
            f += f' , [ sh:path :{p} ; ' + ('sh:maxCount 0' if k not in von else f'sh:class :{nach[0]}' if len(nach) == 1 else 'sh:or ( ' + ' '.join(f'[ sh:class :{x} ]' for x in nach) + ' )') + f' ; sh:message "{p}: unzulässige Klasse" ]'
        f += ' .\n'
    ein = lambda v: ' ; sh:in ( ' + ' '.join(q(x) for x in v) + ' )' if v else ''
    f += ':FormAussage a sh:NodeShape ; sh:targetClass :Aussage ; sh:property [ sh:path :text ; sh:minCount 1 ; sh:maxCount 1 ] , [ sh:path :belegtDurch ; sh:minCount 1 ; sh:class :Fundstelle ; sh:message "Aussage ohne Fundstelle" ] , [ sh:path :behandelt ; sh:minCount 1 ; sh:message "Aussage ohne Begriff" ] , [ sh:path :pruefstatus ; sh:minCount 1 ; sh:maxCount 1 ; sh:in ( ' + ' '.join(q(x) for x in STATUS) + ' ) ]'
    for n in ('art', 'phase'): f += f' , [ sh:path :{n} ; sh:maxCount 1' + (f' ; sh:minCount 1{ein(P[n_])}' if P.get(n_ := {'art': 'arten', 'phase': 'phasen'}[n]) else '') + ' ]'
    f += ' .\n:FormFundstelle a sh:NodeShape ; sh:targetClass :Fundstelle ; sh:property [ sh:path :inQuelle ; sh:minCount 1 ; sh:maxCount 1 ; sh:class :Quelle ] , [ sh:path :stelle ; sh:minCount 1 ; sh:maxCount 1 ] .\n:FormQuelle a sh:NodeShape ; sh:targetClass :Quelle ; sh:property [ sh:path :datei ; sh:minCount 1 ; sh:maxCount 1 ] , [ sh:path :datum ; sh:maxCount 1 ; sh:pattern "^[0-9]{4}-[0-9]{2}-[0-9]{2}$" ] .\n'
    f += ':FormBeleg a sh:NodeShape ; sh:targetClass :Beziehungsbeleg ; sh:property [ sh:path :subjekt ; sh:minCount 1 ; sh:maxCount 1 ] , [ sh:path :objekt ; sh:minCount 1 ; sh:maxCount 1 ] , [ sh:path :beziehung ; sh:minCount 1 ; sh:maxCount 1 ] , [ sh:path :gestuetztAuf ; sh:minCount 1 ; sh:class :Aussage ; sh:message "Beziehung ohne Beleg" ] .\n'
    return s, f

def bauen(O, quellen_ok=False):
    """IRIs entstehen aus den IDs, nicht aus Namen: Umbenennen ändert keine Verweise."""
    from rdflib import Graph, Namespace, Literal, URIRef, RDF, RDFS, OWL, BNode
    from rdflib.namespace import SKOS, PROV
    P, D = lies(O, 'projekt.json'), lies(O, 'daten.json'); fe = eingabe(P, D); fe and ende(fe[:40])
    B, A, R, G = D['begriffe'], D['aussagen'], D.get('beziehungen', []), D.get('gegensaetze', []); N = Namespace(P['namensraum']); de = lambda s: Literal(s, lang=P.get('sprache', 'de'))
    s, f = schema(P); schreib(s, O, 'schema.ttl'); schreib(f, O, 'shapes.ttl'); g = Graph().parse(data=s, format='turtle'); iri = {}
    for i in sorted(B):
        iri[i] = N['b-' + kurz(i) + ('' if kurz(i) == i else '--' + hashlib.sha256(i.encode()).hexdigest()[:6])]
    V = N.Vokabular; g.add((V, RDF.type, SKOS.ConceptScheme)); a_ = lambda a: N['a-' + kurz(a) + '-' + hashlib.sha256(a.encode()).hexdigest()[:6]]; quellen = {}
    fehlt = set()
    benutzt = {a: v for a, v in A.items() if nutzbar(v)}; inhalt, summe, Z = {}, {}, collections.Counter(); zf, abw = [], []
    for a, v in benutzt.items():
        n = a_(a); g.add((n, RDF.type, N.Aussage)); g.add((n, N.text, Literal(v['text']))); g.add((n, N.pruefstatus, Literal(v.get('pruefstatus', 'ungeprüft'))))
        for x in ('art', 'phase'): v.get(x) and g.add((n, N[x], Literal(v[x])))
        v.get('hinweis') and g.add((n, N.hinweis, Literal(v['hinweis'])))
        for b in v['begriffe']: g.add((n, N.behandelt, iri[b]))
        for b in v.get('gilt_fuer', []): g.add((n, N.giltFuer, iri[b]))
        for d, st, *dt in v['quellen']:
            zi = dt[1] if len(dt) > 1 else ''; lokal = not re.match(r'\w+://', d); pfad = quelle(O, P, d) if lokal else ''
            h = N['q-' + kurz(os.path.splitext(os.path.basename(d))[0])[:60] + '-' + hashlib.sha256(d.encode()).hexdigest()[:8]]; quellen[d] = h
            g.add((h, RDF.type, N.Quelle)); g.add((h, N.datei, Literal(d))); g.add((h, RDFS.label, de(os.path.basename(d)))); dt and dt[0] and g.add((h, N.datum, Literal(dt[0])))
            if lokal and not os.path.isfile(pfad): fehlt.add(d)
            elif lokal and d not in summe:
                roh = open(pfad, 'rb').read(); summe[d] = hashlib.sha256(roh).hexdigest(); inhalt[d] = glatt(roh.decode('utf-8', 'replace')) if d.lower().endswith(TEXTE) else None
            d in summe and g.add((h, N.pruefsumme, Literal(summe[d])))
            if not zi: Z['ohne'] += 1
            elif inhalt.get(d) is None: Z['nicht prüfbar'] += 1
            else:
                m = inhalt[d].count(glatt(zi)); Z['gefunden' if m else 'fehlt'] += 1; Z['mehrfach'] += m > 1; m or zf.append(a)
            fs = URIRef(f'{h}-{hashlib.sha256((str(st) + (chr(0) + zi if zi else "")).encode()).hexdigest()[:8]}'); zi and g.add((fs, N.zitat, Literal(zi))); g.add((fs, RDF.type, N.Fundstelle)); g.add((fs, N.inQuelle, h)); g.add((fs, N.stelle, Literal(str(st)))); g.add((n, N.belegtDurch, fs))
        zt = ' '.join(q[3] for q in v['quellen'] if len(q) > 3 and q[3])
        if zt and all(len(q) > 3 and q[3] for q in v['quellen']) and (zahlen(v['text']) - zahlen(zt) or bool(NEIN.search(zt)) != bool(NEIN.search(v['text']))): abw.append(a)
    namen = {norm(b['name']) for b in B.values()}; alt = collections.defaultdict(set); belegt = []; behalten = P.get('mehrdeutige_namen_behalten', True)
    for i, b in B.items():
        for x in b.get('andere', []):
            if norm(x) not in namen: alt[x].add(i)
            elif norm(x) != norm(b['name']): belegt.append(x)
    for i, b in B.items():
        s_ = iri[i]; q = [a for a in b.get('belege', []) if a in benutzt]
        for t in ((RDF.type, N[b['klasse']]), (SKOS.inScheme, V), (SKOS.prefLabel, de(b['name'])), (SKOS.definition, de(b['definition'])), (N.definitionsquelle, Literal('quelle' if q else 'fachwissen'))): g.add((s_, *t))
        for a in q: g.add((s_, N.gestuetztAuf, a_(a)))
        for u in b.get('gleich_wie', []): g.add((s_, SKOS.exactMatch, URIRef(u)))
        for x, y in (('abgrenzung', SKOS.scopeNote), ('beispiel', SKOS.example)): b.get(x) and g.add((s_, y, de(b[x])))
        if b.get('ober'): g.add((s_, SKOS.broader, iri[b['ober']])); g.add((iri[b['ober']], SKOS.narrower, s_))
        else: g.add((s_, SKOS.topConceptOf, V)); g.add((V, SKOS.hasTopConcept, s_))
        if b.get('en') and norm(b['en']) != norm(b['name']): g.add((s_, SKOS.altLabel, Literal(b['en'], lang='en')))
    mehrdeutig = sorted(x for x, w in alt.items() if len(w) > 1)
    for x, w in alt.items(): [g.add((iri[i], SKOS.altLabel, de(x))) for i in w if len(w) == 1 or behalten]
    for s_, p, o, q in R:
        n = N[f'z-{hashlib.sha256(f"{s_}|{p}|{o}".encode()).hexdigest()[:12]}']; g.add((iri[s_], N[p], iri[o])); P['beziehungen'][p].get('symmetrisch') and g.add((iri[o], N[p], iri[s_]))
        for t in ((RDF.type, N.Beziehungsbeleg), (N.subjekt, iri[s_]), (N.objekt, iri[o]), (N.beziehung, Literal(p))): g.add((n, *t))
        for a in q: a in benutzt and g.add((n, N.gestuetztAuf, a_(a)))
    for x in G:
        if x['a'] in benutzt and x['b'] in benutzt: g.add((a_(x['a']), N[x['art']], a_(x['b']))); x['art'] == 'widerspricht' and g.add((a_(x['b']), N.widerspricht, a_(x['a'])))
    schreib(g.serialize(format='turtle'), O, 'ontologie.ttl'); schreib(g.serialize(format='json-ld', indent=1, auto_compact=True), O, 'ontologie.jsonld')
    T, schlecht = [], []
    def pruef(name, ok, text): T.append(f"- **{name}: {'bestanden' if ok else 'NICHT bestanden'}** – {text}"); ok or schlecht.append(name); print('ok    ' if ok else 'FEHLER', name, '–', text[:400], flush=True)
    t1, t2 = Graph().parse(f'{O}/ontologie.ttl'), Graph().parse(f'{O}/ontologie.jsonld'); ob = lambda h: {t for t in h if not any(isinstance(x, BNode) for x in t)}
    from rdflib.compare import isomorphic
    def nur_bn(h): x = Graph(); [x.add(t) for t in h if any(isinstance(y, BNode) for y in t)]; return x
    pruef('Formate', len(t1) == len(t2) == len(g) and ob(t1) == ob(t2) == ob(g) and isomorphic(nur_bn(t1), nur_bn(g)) and isomorphic(nur_bn(t2), nur_bn(g)), f'{len(g)} Tripel, Turtle und JSON-LD gleich')
    import pyshacl, jdk4py, owlready2
    from rdflib.plugins.sparql import prepareQuery
    owlready2.JAVA_EXE = str(jdk4py.JAVA); sh = Graph().parse(f'{O}/shapes.ttl'); ok, _, txt = pyshacl.validate(g, shacl_graph=sh, inference='none')
    k = Graph(); [k.add(t) for t in g]; b0 = iri[sorted(B)[0]]; k.remove((b0, SKOS.definition, None)); k.remove((next(k.subjects(RDF.type, N.Aussage)), N.belegtDurch, None)); ok2, rg, _ = pyshacl.validate(k, shacl_graph=sh, inference='none')
    meld = {str(x) for x in rg.objects(None, URIRef('http://www.w3.org/ns/shacl#resultMessage'))}; erk = {'Definition fehlt oder doppelt', 'Aussage ohne Fundstelle'} <= meld
    pruef('SHACL', ok and erk, ('0 Verstöße' if ok else txt[:1500]) + f'; zwei eingebaute Fehler in einer Kopie erkannt: {"ja" if erk else "nein"}')
    def hermit(graph):
        h = Graph(); [h.add(t) for t in graph if t[1] not in (N.text, N.zitat, N.hinweis, SKOS.scopeNote, SKOS.example, SKOS.definition, SKOS.altLabel, SKOS.prefLabel)]
        with tempfile.NamedTemporaryFile(suffix='.nt', delete=False) as x: h.serialize(x.name, format='nt', encoding='utf-8')
        w = owlready2.World(); on = w.get_ontology('file://' + x.name).load()
        try:
            with on: owlready2.sync_reasoner_hermit(w, debug=0)
            return not list(w.inconsistent_classes())
        except owlready2.OwlReadyInconsistentOntologyError: return False
        finally: os.remove(x.name)
    h1 = hermit(g); k = Graph(); [k.add(t) for t in g]; k.add((b0, RDF.type, N.Aussage)); h2 = hermit(k); zyk = sorted(B[i]['name'] for i in zyklen((s_, o) for s_, p, o, _ in R if P['beziehungen'][p].get('voraussetzung')))
    pruef('Logik', h1 and not h2 and not zyk, f"HermiT: {'widerspruchsfrei' if h1 else 'WIDERSPRUCH'}; eingebauter Widerspruch erkannt: {'nein' if h2 else 'ja'}; Zyklen in der Hierarchie: keine; Kreise in Voraussetzungen: {zyk[:8] or 'keine'}")
    leer, M, mit = [], ['# Prüffragen und Ergebnisse', ''], 0; pre = f'PREFIX : <{P["namensraum"]}>\nPREFIX skos: <http://www.w3.org/2004/02/skos/core#>\nPREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\nPREFIX prov: <http://www.w3.org/ns/prov#>\n'
    for n, (frage, q, *opt) in P['prueffragen'].items():
        schreib(f'# {frage}\n{pre}{q}\n', O, 'pruefung', 'cq', n + '.rq'); o = opt[0] if opt else None; o = {'erwartet': o} if isinstance(o, list) else o; z, gr = [], ''
        try:
            al = prepareQuery(pre + q).algebra
            if 'ServiceGraphPattern_{' in repr(al) or al.get('datasetClause'): raise ValueError('SERVICE und FROM sind gesperrt, Abfragen bleiben lokal')
            e_ = g.query(pre + q); z = ([('ja',)] if e_.askAnswer else []) if e_.type == 'ASK' else list(e_); ist = {tuple('' if v is None else str(v) for v in r) for r in z}
            if isinstance(o, dict):
                soll = {tuple(map(str, r if isinstance(r, list) else [r])) for r in o['erwartet']}; mit += 1
                if not soll: gr = 'Sollantwort ist leer, dafür "leer" angeben'
                elif soll - ist: gr = f'erwartet, aber nicht gefunden: {sorted(soll - ist)[:3]}'
                elif o.get('genau') and ist - soll: gr = f'unerwartet: {sorted(ist - soll)[:3]}'
            elif o == 'leer': mit += 1; gr = 'Treffer, obwohl keiner erwartet war' if z else ''
            elif o not in (None, 'leer_ok'): gr = f'unbekannte Angabe {o}'
            elif not z and o != 'leer_ok': gr = 'keine Treffer'
        except Exception as e: gr = f'Abfragefehler: {e}'
        gr and leer.append(f'{n} ({gr[:160]})'); M += [f'## {n} {frage}', '', *([f'**Nicht bestanden:** {gr}', ''] if gr else []), f'{len(z)} Treffer, höchstens zehn gezeigt:', '', *['- ' + ' | '.join(str(v)[:220] for v in r if v is not None) for r in z[:10]], '']
    schreib('\n'.join(M), O, 'pruefung', 'prueffragen.md'); n = len(P['prueffragen']); pruef('Prüffragen', n and not leer, f"{n - len(leer)} von {n} bestanden, {mit} von {n} haben eine festgelegte Sollantwort" + (f'; nicht bestanden: {leer}' if leer else '') + ('' if mit == n else '. Bei den übrigen zeigt ein Treffer nicht, dass die Antwort stimmt: pruefung/prueffragen.md lesen'))
    sym = {p for p, v in P['beziehungen'].items() if v.get('symmetrisch')}; kanten = {(s_, p, o) for p in P['beziehungen'] for s_, o in t1.subject_objects(N[p])}; bel = set()
    for z in t1.subjects(RDF.type, N.Beziehungsbeleg):
        p = str(t1.value(z, N.beziehung)); e_ = (t1.value(z, N.subjekt), p, t1.value(z, N.objekt))
        if any((a, RDF.type, N.Aussage) in t1 for a in t1.objects(z, N.gestuetztAuf)): bel |= {e_} | ({e_[::-1]} if p in sym else set())
    pruef('Belege', kanten == bel and not fehlt, f'{len(benutzt)} Aussagen aus {len(quellen)} Quellen, {len(R)} Beziehungen, Kanten ohne Beleg oder Belege ohne Kante: {len(kanten ^ bel)}; Oberbegriffe sind fachliche Ordnung ohne Einzelbeleg; fehlende Quelldateien: {sorted(fehlt)[:8] or "keine"}')
    pf = bool(P.get('zitate_pflicht')); pruef('Zitate', not zf and not (pf and Z['ohne']), f"{Z['gefunden']} wörtlich in der Quelle gefunden, davon {Z['mehrfach']} mehrfach; nicht gefunden: {Z['fehlt']} {zf[:8]}; nicht prüfbar (Webseite, PDF): {Z['nicht prüfbar']}; Fundstellen ohne Zitat: {Z['ohne']}" + (' (Pflicht)' if pf else '') + f'; Zahl oder Verneinung weicht vom Zitat ab, bitte ansehen: {len(abw)} {abw[:8]}')
    rg_ = f'{O}/pruefung/quellen.json'; alt_q = lies(rg_) if os.path.exists(rg_) else {}; jetzt = datetime.datetime.now().isoformat(timespec='seconds'); neu_q = sorted(d for d, x in summe.items() if d in alt_q and alt_q[d]['sha256'] != x)
    pruef('Quellenstand', not neu_q or quellen_ok, f'{len(summe)} lokale Dateien mit Prüfsumme' + (f'; seit dem Einlesen geändert: {neu_q[:8]}' + (' (mit --quellen-geprueft übernommen)' if quellen_ok else '. Betroffene Aussagen prüfen, dann mit --quellen-geprueft bauen') if neu_q else ', unverändert seit dem Einlesen'))
    schreib({**alt_q, **{d: {'sha256': x, 'eingelesen': jetzt} for d, x in summe.items() if d not in alt_q or (quellen_ok and d in neu_q)}}, O, 'pruefung', 'quellen.json')
    verb = {x for r in R for x in (r[0], r[2])} | {x for i, b in B.items() if b.get('ober') for x in (i, b['ober'])}; gem = {x for v in benutzt.values() if len(v['begriffe']) > 1 for x in v['begriffe']}
    iso = [B[i]['name'] for i in B if i not in verb | gem]; lose = [B[i]['name'] for i in B if i not in verb]
    pruef('Vokabular', not iso, f'{len(B)} Begriffe, Namen eindeutig; völlig isoliert: {iso[:10] or "keine"}; ohne direkte Fachbeziehung, nur über gemeinsame Aussagen verbunden: {len(lose)} {lose[:15]}; mehrdeutige Alternativnamen {"behalten" if behalten else "weggelassen"}: {mehrdeutig[:10] or "keine"}; weggelassen, weil Hauptname eines anderen Begriffs: {sorted(set(belegt))[:10] or "keine"}')
    if not R: pruef('Stichprobe', True, 'entfällt, keine Fachbeziehungen')
    mensch_ok = False
    for datei_, name in (('stichprobe-mensch.json', 'Menschliche Abnahme'), ('stichprobe.json', 'Stichprobe')) if R else ():
        if not os.path.exists(f'{O}/pruefung/{datei_}'): continue
        S = lies(O, 'pruefung', datei_); stand = pruefstand(P, D); n = S['ja'] + S['nein']
        gut = n >= min(100, len(R)) and S['ja'] >= .9 * n and S['stand'] == stand; mensch_ok |= gut and bool(S.get('mensch'))
        (pruef if gut or not mensch_ok else lambda a, _, b: T.append(f'- **{a}: nicht bestanden, durch menschliche Abnahme ersetzt** – {b}'))(name, gut, f"{S['ja']} von {n} Beziehungen getragen (95-%-Bereich {wilson(S['ja'], n)[0]:.0%} bis {wilson(S['ja'], n)[1]:.0%}), Urteil von {S['von']}" + ('' if S.get('mensch') else '. Das misst Zustimmung eines Modells zum Text der Aussagen, keine fachliche Abnahme durch einen Menschen') + ('' if S['stand'] == stand else '; VERALTET, der Bestand hat sich geändert') + ('' if n >= min(100, len(R)) else f'; zu klein, nötig sind {min(100, len(R))}'))
    if R and not any(os.path.exists(f'{O}/pruefung/{x}') for x in ('stichprobe.json', 'stichprobe-mensch.json')): pruef('Stichprobe', False, 'fehlt: unabhängige Beurteilung von bis zu 100 Beziehungen nötig')
    if P.get('suchtest'):
        db = index(O, P, D); tr = [bool(set(x[1]) & {y['id'] for y in suche(db, P, D, x[0], 5)['aussagen']}) for x in P['suchtest']]; pruef('Suche', sum(tr) >= .8 * len(tr), f"{sum(tr)} von {len(tr)} Testfragen finden eine richtige Aussage unter den ersten fünf; daneben: {[x[0][:50] for x, t in zip(P['suchtest'], tr) if not t][:5] or 'keine'}")
    if R and not os.path.exists(f'{O}/pruefung/stichprobe-mensch.json'): T += ['- **Menschliche Abnahme:** nicht erfolgt']
    T += ['- **Vollständigkeit:** ' + (P.get('vollstaendigkeit') or 'nicht gemessen. Wie viel Wissen der Quellen fehlt, zeigt keiner dieser Punkte')]
    st = {'Begriffe': len(B), 'Aussagen': len(benutzt), 'Beziehungen': len(R), 'Gegensätze': len(G), 'Quellen': len(quellen), 'Tripel': len(g), 'Aussagen ohne Begriff oder verworfen (weggelassen)': len(A) - len(benutzt)}
    schreib('\n'.join(['# Prüfbericht', '', *T, '', '## Umfang', '', *[f'- {a}: {b}' for a, b in st.items()], '']), O, 'pruefung', 'pruefbericht.md')
    nm = lambda i: B[i]['name']
    schreib(''.join(json.dumps({'id': a, 'text': v['text'], 'status': status(D, a), **konflikt(D, a), 'art': v.get('art'), 'phase': v.get('phase'), 'begriffe': [nm(b) for b in v['begriffe']], 'begriff_ids': v['begriffe'], **({'gilt_fuer': [nm(b) for b in v['gilt_fuer']]} if 'gilt_fuer' in v else {}), 'hinweis': v.get('hinweis'), 'quellen': v['quellen']}, ensure_ascii=False) + '\n' for a, v in sorted(benutzt.items())), O, 'ki-aussagen.jsonl')
    schreib(''.join(json.dumps({'id': i, 'iri': str(iri[i]), 'name': b['name'], 'klasse': b['klasse'], 'andere_namen': b.get('andere', []), 'definition': b['definition'], 'definition_aus': str(g.value(iri[i], N.definitionsquelle)), 'definition_belege': [a for a in b.get('belege', []) if a in benutzt], **{x: b[x] for x in ('abgrenzung', 'beispiel') if b.get(x)}, 'oberbegriff': b.get('ober') and nm(b['ober']), 'beziehungen': [{'beziehung': p, 'ziel': nm(o), 'ziel_id': o, 'belege': q} for s_, p, o, q in R if s_ == i] + [{'beziehung': 'Ziel von ' + p, 'ziel': nm(s_), 'ziel_id': s_, 'belege': q} for s_, p, o, q in R if o == i]}, ensure_ascii=False) + '\n' for i, b in sorted(B.items(), key=lambda x: x[1]['name'])), O, 'ki-begriffe.jsonl')
    schreib('\n'.join([f"# {P['titel']}", '', P['beschreibung'], ''] + [z for i, b in sorted(B.items(), key=lambda x: x[1]['name'].casefold()) for z in [f"## {b['name']}", '', b['definition'] + ('' if g.value(iri[i], N.definitionsquelle) == Literal('quelle') else ' *(ergänztes Fachwissen)*'), '', *[f'- {t}: {w}' for t, w in (('Auch', ', '.join(b.get('andere', []))), ('Oberbegriff', b.get('ober') and nm(b['ober'])), ('Abgrenzung', b.get('abgrenzung')), ('Beispiel', b.get('beispiel'))) if w], *[f"- {P['beziehungen'][p]['label']}: {nm(o)} [{', '.join(q)}]" for s_, p, o, q in R if s_ == i], '']]), O, 'Ontologie.md')
    sh_ = lambda i: str(iri[i])[len(str(N)):]; vor = [p for p, v in P['beziehungen'].items() if v.get('voraussetzung')]
    J = {'cfg': {'titel': P['titel'], 'beschreibung': P['beschreibung'], 'rel': {p: [v['label'], v.get('umgekehrt', 'Ziel von ' + v['label'])] for p, v in P['beziehungen'].items()}, 'phasen': P.get('phasen', []), 'ns': P['namensraum'], 'vor': vor, 'vergleich': P.get('vergleichsklasse'), 'klassen': P.get('klassennamen', {}), 'gegen': P.get('gegensaetze_geprueft', ''), 'pfad': P.get('quellenpfad', '.'), 'gilt': any('gilt_fuer' in v for v in benutzt.values())}, 'stat': st, 'b': {sh_(i): {'n': b['name'], 'k': b['klasse'], 'd': b['definition'], 'g': b.get('abgrenzung', ''), 'x': b.get('beispiel', ''), 'q': str(g.value(iri[i], N.definitionsquelle)), 'a': sorted({str(x) for x in g.objects(iri[i], SKOS.altLabel)}), 'o': b.get('ober') and sh_(b['ober']), 'e': [a for a in b.get('belege', []) if a in benutzt]} for i, b in B.items()}, 'r': [[sh_(s_), p, sh_(o), [a for a in q if a in benutzt]] for s_, p, o, q in R], 'a': {a: [v['text'], v.get('art') or '', v.get('phase') or '', [sh_(b) for b in v['begriffe']], sorted(v['quellen'], key=lambda q: (q[2] if len(q) > 2 else '') or '', reverse=True), [sh_(b) for b in v['gilt_fuer']] if 'gilt_fuer' in v else None, v.get('hinweis') or '', v.get('pruefstatus', STATUS[0])] for a, v in benutzt.items()}, 'l': [[sh_(x['begriff']), x['frage'], x['loesung'], x['belege'], x.get('ziel', '')] for x in D.get('lernfragen', [])], 'w': [[x['a'], x['art'], x['b'], x.get('grund', '')] for x in G if x['a'] in benutzt and x['b'] in benutzt]}
    v = open(os.path.join(HIER, '..', 'assets', 'ansicht.html'), encoding='utf-8').read(); schreib(v.replace('/*DATEN*/', 'const D=' + json.dumps(J, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + ';'), O, 'Ontologie.html')
    print(json.dumps(st, ensure_ascii=False)); return 1 if schlecht else 0

def konflikt(D, a): K = [(x['art'], x['a'], x['b']) for x in D.get('gegensaetze', []) if a in (x['a'], x['b']) and nutzbar(D['aussagen'][x['a']]) and nutzbar(D['aussagen'][x['b']])]; return {k: v for k, v in (('widerspricht', [c if b == a else b for t, b, c in K if t == 'widerspricht']), ('abgeloest_durch', [b for t, b, c in K if t == 'aktualisiert' and c == a]), ('loest_ab', [c for t, b, c in K if t == 'aktualisiert' and b == a])) if v}
def status(D, a): k = konflikt(D, a); return 'abgelöst' if 'abgeloest_durch' in k else 'strittig' if 'widerspricht' in k else D['aussagen'][a].get('pruefstatus', STATUS[0])
def index(O, P, D, originale=False):
    """Volltextindex (SQLite FTS5) über Aussagen, Begriffe und auf Wunsch die Quelltexte."""
    db = sqlite3.connect(':memory:'); db.execute("CREATE VIRTUAL TABLE t USING fts5(art UNINDEXED, id UNINDEXED, stelle UNINDEXED, titel, text, tokenize='unicode61 remove_diacritics 2', prefix='3 4 5')"); db.execute("CREATE VIRTUAL TABLE g USING fts5(id UNINDEXED, text, tokenize='trigram')"); B = D['begriffe']
    for a, v in D['aussagen'].items():
        if nutzbar(v): z = (' '.join(B[b]['name'] for b in v.get('gilt_fuer', v['begriffe'])), v['text'] + ' ' + ' '.join(q[3] for q in v['quellen'] if len(q) > 3 and q[3])); db.execute('INSERT INTO t VALUES (?,?,?,?,?)', ('a', a, '', *z)); db.execute('INSERT INTO g VALUES (?,?)', (a, ' '.join(z).lower()))
    for i, b in B.items(): db.execute('INSERT INTO t VALUES (?,?,?,?,?)', ('b', i, '', ' '.join([b['name'], *b.get('andere', []), b.get('en') or '']), b['definition']))
    for d in sorted({q[0] for v in D['aussagen'].values() for q in v['quellen']}) if originale else ():
        if re.match(r'\w+://', d) or not d.lower().endswith(TEXTE) or not os.path.isfile(quelle(O, P, d)): continue
        z0, puffer = 1, []
        for n, z in enumerate([*open(quelle(O, P, d), encoding='utf-8', errors='replace'), None], 1):
            if z is not None: puffer.append(z)
            if puffer and (z is None or sum(map(len, puffer)) > 900): db.execute('INSERT INTO t VALUES (?,?,?,?,?)', ('o', d, f'Zeile {z0} bis {z0 + len(puffer) - 1}', '', ''.join(puffer))); z0 += len(puffer); puffer = []
    return db
FUELL = set('der die das den dem des ein eine einer eines einem einen und oder aber wie was wer wo wann warum welche welcher welches welchen ist sind war wird werden kann man ich du es er sie wir für mit von vom zu zum zur im in am an auf aus bei nach über unter als auch nicht mein meine gibt hat haben soll sollte the a an of to in is are what how which'.split())
BEUGUNG = {'', 's', 'e', 'n', 'en', 'es', 'er', 'em'}
stamm = lambda x: re.sub(r'(?<=\w{4})(en|er|es|em|e|n|s|t)$', '', x)
def erkannt(B, frage):
    """Begriffe, deren Name in der Frage steht, längste zuerst, mit den Nummern der Frageworte. Namen bis vier Zeichen nur als ganzes Wort oder gebeugt, längere auch am Anfang oder Ende einer Zusammensetzung; in längeren Treffern enthaltene zählen nicht."""
    fn, rand, wo, vor, k, M, R = '', {0}, [], False, -1, [], {}
    for c in frage.casefold() + ' ':
        wort = bool(re.match(r'\w', c)); k += wort and not vor
        if not (wort and vor): rand.add(len(fn))
        if norm(c): fn += c; wo.append(k)
        vor = wort
    for i, b in B.items():
        for x in {norm(x) for x in [b['name'], *b.get('andere', [])]}:
            j = fn.find(x) if len(x) > 2 else -1
            while j >= 0:
                e = j + len(x); vorn, hinten = j in rand, any(e + m in rand and fn[e:e + m] in BEUGUNG for m in range(3))
                if vorn and hinten or len(x) > 4 and (vorn or hinten): M.append((j, e, i))
                j = fn.find(x, j + 1)
    for j, e, i in sorted(M, key=lambda m: (m[0] - m[1], m[2])):
        if not any(a <= j and e <= z and z - a > e - j for a, z, _ in M): R.setdefault(i, set()).update(wo[j:e])
    return R
def suche(db, P, D, frage, n, bestaetigt=False):
    """Wortsuche für Begriffe und Originale. Aussagen über drei verbundene Ranglisten: Abdeckung der Frageworte nach Seltenheit, Dreierfolgen (deutsche Zusammensetzungen und Beugungen), Zuordnung zu erkannten Begriffen."""
    B, A = D['begriffe'], D['aussagen']; wf = re.findall(r'\w+', frage.lower()); w = list(dict.fromkeys(x for x in wf if x not in FUELL and (len(x) > 1 or x.isdigit()))); erk = erkannt(B, frage); treffer = list(erk); erw = [x for i in treffer for x in [B[i]['name'], *B[i].get('andere', [])]]
    q = ' OR '.join([f'"{x}"' + ('*' if len(x) > 3 else '') for x in w] + ['"' + x.replace('"', '') + '"' for x in erw]); hol = lambda art, m: db.execute("SELECT id, stelle, text FROM t WHERE t MATCH ? AND art = ? ORDER BY bm25(t, 0, 0, 0, 3.0, 1.0), id, stelle LIMIT ?", (q, art, m)).fetchall() if q else []
    text = dict(db.execute('SELECT id, text FROM g')); selten = lambda s: math.log(1 + len(text) / (1 + len(s))); zu = {i: set() for i in treffer}; abd, drei, beg = collections.Counter(), {}, collections.Counter()
    for a in text:
        for b in A[a]['begriffe']: b in zu and zu[b].add(a)
    for b, s in zu.items():
        for a in s: beg[a] += selten(s) * (1 if b in A[a].get('gilt_fuer', A[a]['begriffe']) else .5)
    for x in w:  # Ein Wort gilt auch als abgedeckt, wenn die Aussage dem Begriff zugeordnet ist, den es benennt
        y = stamm(x); s = {r[0] for r in db.execute("SELECT id FROM t WHERE t MATCH ? AND art = 'a'", (f'"{x}"' + (f' OR "{y}"*' if len(x) > 3 else ''),))}
        if len(y) > 4: s |= {r[0] for r in db.execute('SELECT id FROM g WHERE g MATCH ?', (f'"{y}"',))}
        for b, k in erk.items():
            if any(wf[j] == x for j in k if 0 <= j < len(wf)): s |= zu[b]
        for a in s: abd[a] += selten(s)
    dr = list(dict.fromkeys(x[j:j + 3] for x in w for j in range(len(x) - 2))); teile = [x[j:j + 5] if len(x) > 6 else x[:4] for x in w for j in range(max(1, len(x) - 4) if len(x) > 6 else 1)]
    if dr: drei = {a: p for a, p in db.execute('SELECT id, -bm25(g) FROM g WHERE g MATCH ?', (' OR '.join(f'"{x}"' for x in dr),)) if any(x in text[a] for x in teile)}
    ges = collections.Counter()
    for L, gew in ((abd, 1), (drei, .5), (beg, .25)):
        h = max(L.values(), default=1)
        for a, p in L.items(): ges[a] += gew * p / h
    ids = sorted(ges, key=lambda a: (-ges[a], a))
    if bestaetigt: ids = [a for a in ids if status(D, a) == 'bestätigt']
    ok = lambda q: not bestaetigt or bool(q) and all(nutzbar(A[a]) and status(D, a) == 'bestätigt' for a in q); bg = list(dict.fromkeys(treffer + [x[0] for x in hol('b', 5)]))[:5]; nm = lambda i: B[i]['name']
    return {'frage': frage, 'aussagen': [{'id': a, 'text': A[a]['text'], 'status': status(D, a), **konflikt(D, a), 'hinweis': A[a].get('hinweis'), 'gilt_fuer': [nm(b) for b in A[a].get('gilt_fuer', A[a]['begriffe'])], 'quellen': A[a]['quellen']} for a in ids[:n]],
            'begriffe': [{'id': i, 'name': nm(i), 'definition': B[i]['definition'] if ok(B[i].get('belege', [])) else '(nicht von einem Menschen bestätigt)', 'definition_belege': [a for a in B[i].get('belege', []) if nutzbar(A[a])], 'oberbegriff': None if bestaetigt else B[i].get('ober') and nm(B[i]['ober']), 'nachbarn': [f"{nm(s)} – {P['beziehungen'][p]['label']} – {nm(o)} [{', '.join(x)}]" for s, p, o, x in D.get('beziehungen', []) if i in (s, o) and ok(x)]} for i in bg],
            'originale': [{'quelle': d, 'stelle': st, 'text': t} for d, st, t in hol('o', n)]}
def suchen(O, frage, n, originale, bestaetigt=False): P, D = lade(O); print(json.dumps(suche(index(O, P, D, originale), P, D, frage, n, bestaetigt), ensure_ascii=False, indent=1))
def zusammenlegen(O, weg, bleibt, grund):
    P, D = lies(O, 'projekt.json'), lies(O, 'daten.json'); F = eingabe(P, D, True); F and ende(F[:20]); B, A = D['begriffe'], D['aussagen']; unb = {weg, bleibt} - set(B); unb and ende(f'unbekannte IDs {sorted(unb)}'); weg != bleibt or ende('zweimal derselbe Begriff'); grund or ende('--grund angeben')
    B[weg]['klasse'] == B[bleibt]['klasse'] or ende(f"verschiedene Klassen: {B[weg]['klasse']} und {B[bleibt]['klasse']}"); um = lambda i: bleibt if i == weg else i; e = lambda L: list(dict.fromkeys(L)); w, b = B.pop(weg), B[bleibt]; alt_b = json.loads(json.dumps(b)); alt_r = [r for r in D.get('beziehungen', []) if weg in (r[0], r[2])]
    b['andere'] = e(x for x in [*b.get('andere', []), w['name'], *w.get('andere', [])] if x != b['name']); b['belege'] = e([*b.get('belege', []), *w.get('belege', [])]); b['ober'] = b.get('ober') if b.get('ober') not in (None, weg) else (w.get('ober') if w.get('ober') != bleibt else None)
    if w.get('gleich_wie'): b['gleich_wie'] = e([*b.get('gleich_wie', []), *w['gleich_wie']])
    for x in B.values(): x.get('ober') == weg and x.update(ober=bleibt)
    for v in A.values():
        for f in ('begriffe', 'gilt_fuer'):
            if weg in v.get(f, []): v[f] = e(map(um, v[f]))
    R = {}
    for s, p, o, q in D.get('beziehungen', []):
        if um(s) != um(o): R[um(s), p, um(o)] = e([*R.get((um(s), p, um(o)), []), *q])
    D['beziehungen'] = [[*k, q] for k, q in R.items()]
    for x in D.get('lernfragen', []): x['begriff'] = um(x['begriff'])
    F = eingabe(P, D, True); F and ende(F[:20]); pr = lies(O, 'protokoll.json') if os.path.exists(f'{O}/protokoll.json') else []; pr.append({'id': weg, 'zusammengelegt_mit': bleibt, 'grund': grund, 'weg_alt': w, 'bleibt_alt': alt_b, 'beziehungen_alt': alt_r}); schreib(D, O, 'daten.json'); schreib(pr, O, 'protokoll.json'); print(f"{w['name']} gehört jetzt zu {b['name']}")

ART = {'beziehungen': 'Prüfe streng Beziehungen einer Ontologie zu „{t}“. Bedeutung: {b}. „ja“ nur, wenn mindestens eine Aussage die Beziehung ausdrücklich als allgemeine Beziehung in dieser Richtung trägt. Maßgeblich ist der Text, nicht dein Fachwissen: Eine ungewöhnliche, aber klar belegte Regel ist „ja“. Steht ein Original dabei, zählt dessen Wortlaut, samt Bedingung, Verneinung und Zahl. Nähe im Text, Einzelbeispiel, gemeinsame Aufzählung oder Gegenstand statt Mittel reichen nicht. Antworte {{"Nummer":["ja" oder "nein","kurzer Grund"]}}.',
       'oberbegriffe': 'Gilt fachlich „X ist eine Art von Y“ (nicht Teil-von, nicht Thema)? Bezeichnen X und Y dasselbe, antworte „synonym“. Fachgebiet: {t}. Antworte {{"Nummer":["ja", "nein" oder "synonym","kurzer Grund"]}}.',
       'gegensaetze': 'Prüfe Aussagenpaare zu „{t}“. „widerspricht“: a und b geben zur selben Frage unter denselben Bedingungen unvereinbare Vorgaben. „aktualisiert“: a ersetzt genau dieselbe Regel aus b durch eine neue. Sonst „nein“, etwa bei veränderten Messwerten, anderem Geltungsbereich, Ergänzung oder Einzelbeispiel. Antworte {{"Nummer":["widerspricht", "aktualisiert" oder "nein","kurzer Grund"]}}.',
       'definitionen': 'Prüfe Definitionen zu „{t}“. „nein“ nur bei einem sachlichen Fehler, einer Verwechslung oder wenn der Kern fehlt. Knapp, aber richtig ist „ja“; keine Lexikontexte, nicht sperriger machen. Eine Aussage trägt die Definition nur, wenn sie deren Kern selbst erklärt; bloße Erwähnung des Begriffs zählt nicht. Antworte {{"Nummer":["ja","",["tragende Aussage-IDs"]]}} oder {{"Nummer":["nein","korrigierte Definition in 1 bis 2 Sätzen",["tragende Aussage-IDs"]]}}; trägt keine Aussage, leere Liste.'}
def vorgelegt(D, i):
    """Aussage-IDs zu einem Begriff in der Reihenfolge des Auftrags; die ersten sechs werden gezeigt."""
    A = D['aussagen']; return list(dict.fromkeys([a for a in D['begriffe'][i].get('belege', []) if nutzbar(A[a])] + [a for a, v in A.items() if nutzbar(v) and i in v.get('begriffe', [])]))
def posten(P, D, art, voll=False):
    """(Schlüssel, Text) je Eintrag. voll=True ungekürzt und mit Bedeutung: Grundlage der Kennung, damit jede Änderung auffällt."""
    B, A = D['begriffe'], D['aussagen']; n = lambda i: B[i]['name']; k = lambda t, z: t if voll or len(t) <= z else t[:z] + ' […gekürzt]'; h = None if voll else 8; zi = lambda a: ''.join(f'\n    Original: „{k(q[3], 800)}“' for q in A[a]['quellen'][:h and 3] if len(q) > 3 and q[3])
    if art == 'beziehungen': return [(f'{s}|{p}|{o}', f"{n(s)} – {P['beziehungen'][p]['label']} – {n(o)}\n  ({n(s)}: {k(B[s]['definition'], 400)} | {n(o)}: {k(B[o]['definition'], 400)})\n" + (json.dumps([P['beziehungen'][p], q, [[A[a]['quellen'], A[a].get('pruefstatus'), status(D, a), A[a].get('gilt_fuer')] for a in q]], sort_keys=True) if voll else '') + '\n'.join('  ' + k(A[a]['text'], 1500) + zi(a) for a in q[:h])) for s, p, o, q in D.get('beziehungen', [])]
    if art == 'oberbegriffe': return [(i, f"X = {b['name']} ({k(b['definition'], 250)}) | Y = {n(b['ober'])} ({k(B[b['ober']]['definition'], 250)})") for i, b in B.items() if b.get('ober')]
    if art == 'gegensaetze': q = lambda a: f"{k(A[a]['text'], 1500)}{zi(a)} ({'; '.join(' '.join(map(str, x)) for x in A[a]['quellen'][:h and 3])})"; return [(f"{x['a']}|{x['b']}", f"a: {q(x['a'])}\n   b: {q(x['b'])}") for x in D.get('gegensaetze', [])]
    return [(i, f"{b['name']} ({b['klasse']}): {b['definition']}\n" + (json.dumps(b.get('belege', [])) if voll else '') + '\n'.join(f'  [{a}] {k(A[a]["text"], 1500)}' for a in vorgelegt(D, i)[:h and 6])) for i, b in B.items()]
kz = lambda t: hashlib.sha256(t.encode()).hexdigest()[:16]
pruefstand = lambda P, D: kz(json.dumps(sorted(posten(P, D, 'beziehungen', True)), ensure_ascii=False))
ziehe = lambda X, n, saat: random.Random(str(saat)).sample(sorted(X), min(n, len(X))) if n else list(X)
def lade(O):
    P, D = lies(O, 'projekt.json'), lies(O, 'daten.json'); F = eingabe(P, D); F and ende(F[:20]); return P, D
WERTE = {'beziehungen': ['ja', 'nein'], 'oberbegriffe': ['ja', 'nein', 'synonym'], 'definitionen': ['ja', 'nein'], 'gegensaetze': ['widerspricht', 'aktualisiert', 'nein']}
def auftraege(O, art, ziel, n, saat, nur=(), abnahme=False):
    os.path.islink(os.path.dirname(os.path.abspath(ziel))) and ende(f'Der Ordner von {ziel} ist eine Verknüpfung, dort wird nichts geschrieben'); P, D = lade(O); X = dict(posten(P, D, art)); V = dict(posten(P, D, art, True)); unb = set(nur) - set(X); unb and ende(f'unbekannte IDs {sorted(unb)}')
    zug = None if nur or not abnahme else {'n': n, 'saat': str(saat), 'stand': pruefstand(P, D)}; X = [(k, X[k]) for k in ziehe([k for k in X if not nur or k in nur], n, saat)]
    kopf = ART[art].format(t=P['titel'], b='; '.join(f'„{v["label"]}“ = {v["beschreibung"]}' for v in P['beziehungen'].values())); Z = []
    for i in range(0, len(X), 25): t = X[i:i + 25]; Z.append(json.dumps({'id': f'{art}-{i:05}', 'schluessel': [str(i + j) for j in range(len(t))], 'art': art, 'werte': WERTE[art], 'laenge': 3 if art == 'definitionen' else 2, 'posten': [k for k, _ in t], 'kennung': [kz(V[k]) for k, _ in t], **({'erlaubt': {str(i + j): vorgelegt(D, k)[:6] for j, (k, _) in enumerate(t)}} if art == 'definitionen' else {}), 'zug': zug, 'prompt': kopf + '\n\n' + '\n\n'.join(f'{i + j}: {x}' for j, (_, x) in enumerate(t))}, ensure_ascii=False))
    schreib('\n'.join(Z) + '\n', ziel); print(f'{len(X)} Einträge in {len(Z)} Aufträgen: {ziel}')
def urteile(O, art, datei):
    """Antworten aus modelle.py, geprüft: richtige Auftragsart, gültige Form, Eintrag seit dem Auftrag unverändert."""
    P, D = lade(O); jetzt = {k: kz(x) for k, x in posten(P, D, art, True)}; gezeigt = {k: set(vorgelegt(D, k)[:6]) for k in jetzt} if art == 'definitionen' else {}; U, F, alt = {}, [], 0
    for n, a in lies(datei).items():
        if a.get('art') != art: ende(f'Auftrag {n} ist für „{a.get("art")}“, nicht für „{art}“')
        for p, s, k in zip(a['posten'], a['schluessel'], a['kennung'], strict=True):
            u = a['antwort'].get(s)
            if not (isinstance(u, list) and len(u) >= a['laenge'] and u[0] in WERTE[art] and isinstance(u[1], str)) or (art == 'definitionen' and (not isinstance(u[2], list) or (u[0] == 'nein' and len(u[1]) < 15))): F.append(f'{p}: ungültiges Urteil {u}')
            elif jetzt.get(p) != k: alt += 1
            elif art == 'definitionen' and (w := [x for x in u[2] if not isinstance(x, str) or x not in gezeigt[p]]): F.append(f'{p}: Belege {w} unbekannt oder nicht vorgelegt')
            elif p in U: F.append(f'{p}: zweimal beurteilt')
            else: U[p] = u
    F and ende(F[:20] + [f'Zum Neuberechnen den Zwischenspeicher {datei}.lager entfernen']); alt and print(f'{alt} Urteile übergangen: Eintrag seit dem Auftrag geändert oder gelöscht')
    if not U: ende('keine verwendbaren Urteile')
    return U
def anwenden(O, art, datei, ausser=()):
    D = lies(O, 'daten.json'); U = {k: v for k, v in urteile(O, art, datei).items() if k not in ausser}; pr = lies(O, 'protokoll.json') if os.path.exists(f'{O}/protokoll.json') else []; B = D['begriffe']; n0 = len(pr)
    pr += [{'filter': art, 'modell': m, 'urteile': len(U)} for m in sorted({a.get('modell') for a in lies(datei).values()} - {None})]; n0 = len(pr)
    if art == 'beziehungen':
        for r in D['beziehungen']:
            u = U.get('|'.join(r[:3])); u and u[0] != 'ja' and pr.append({'id': '|'.join(r[:3]), 'gestrichen': [B[r[0]]['name'], r[1], B[r[2]]['name']], 'belege_alt': r[3], 'grund': u[1]})
        D['beziehungen'] = [r for r in D['beziehungen'] if U.get('|'.join(r[:3]), ['ja'])[0] == 'ja']
    if art == 'gegensaetze':
        for x in D['gegensaetze']:
            u = U.get(f"{x['a']}|{x['b']}")
            if u and u[0] != x['art']: pr.append({'id': f"{x['a']}|{x['b']}", 'gegensatz_alt': x['art'], 'gegensatz_neu': u[0], 'grund': u[1]}); pr[-1]['grund_alt'] = x.get('grund', ''); x.update(art=u[0], grund=u[1])
        D['gegensaetze'] = [x for x in D['gegensaetze'] if x['art'] != 'nein']
    for i, u in U.items() if art in ('oberbegriffe', 'definitionen') else ():
        if i not in B or (art == 'oberbegriffe' and u[0] == 'ja'): continue
        b = B[i]
        if art == 'oberbegriffe': pr.append({'id': i, 'oberbegriff_gestrichen' if u[0] == 'nein' else 'synonym_bitte_zusammenfuehren': [b['name'], B[b['ober']]['name']], 'grund': u[1]}); u[0] == 'nein' and b.update(ober=None)
        else:
            if u[0] != 'ja' and u[1]: pr.append({'id': i, 'definition_alt': b['definition'], 'definition_neu': u[1], 'begriff': b['name']}); b['definition'] = u[1]
            if len(u) > 2 and set(q := u[2]) != set(b.get('belege', [])): pr.append({'id': i, 'begriff': b['name'], 'belege_alt': b.get('belege', []), 'belege_neu': q}); b['belege'] = q
    schreib(D, O, 'daten.json'); schreib(pr, O, 'protokoll.json'); print(f'{len(pr) - n0} Änderungen, siehe protokoll.json')
    for x in pr[n0:]:
        if 'synonym_bitte_zusammenfuehren' in x: print('Synonym zusammenführen:', *x['synonym_bitte_zusammenfuehren'])
def stichprobe(O, datei, von=None, mensch=False):
    P, D = lade(O); X = [k for k, _ in posten(P, D, 'beziehungen')]; soll = min(100, len(X)); J = list(lies(datei).values()); Z = [a.get('zug') for a in J]
    if not J or not Z[0] or any(z != Z[0] for z in Z): ende('Nur Antworten auf einen einzigen Auftrag mit --abnahme und ohne --nur zählen als Stichprobe')
    modelle = {a.get('modell') for a in J} - {None}
    if mensch and (not von or modelle): ende('Diese Antworten stammen von einem Modell, nicht von einem Menschen' if modelle else '--von NAME angeben')
    von = ', '.join(sorted(modelle)) or von or ende('--von MODELL angeben'); proto = lies(O, 'protokoll.json') if os.path.exists(f'{O}/protokoll.json') else []
    if not mensch and modelle & {x.get('modell') for x in proto if x.get('filter') == 'beziehungen'}: ende(f'{von} hat schon gefiltert; die Abnahme braucht ein anderes Modell')
    if Z[0]['stand'] != pruefstand(P, D): ende('Der Bestand hat sich seit dem Auftrag geändert, neu ziehen')
    U = urteile(O, 'beziehungen', datei); ja = sum(u[0] == 'ja' for u in U.values())
    if set(U) != set(ziehe(X, Z[0]['n'], Z[0]['saat'])) or len(U) < soll: ende(f'{len(U)} Urteile passen nicht vollständig zur Zufallsziehung; nötig sind mindestens {soll}')
    schreib({'von': von, 'mensch': mensch, 'zug': Z[0], 'zeit': datetime.datetime.now().isoformat(timespec='seconds'), 'ja': ja, 'nein': len(U) - ja, 'stand': pruefstand(P, D), 'urteile': U}, O, 'pruefung', 'stichprobe-mensch.json' if mensch else 'stichprobe.json'); print(f'{ja} von {len(U)} getragen')
def neu(O):
    os.makedirs(O, exist_ok=True)
    for n in (N := ('projekt.json', 'daten.json', 'beispielquelle.md')):
        if os.path.exists(f'{O}/{n}'): ende(f'{O}/{n} gibt es schon, nichts überschrieben')
    for n in N: schreib(open(os.path.join(HIER, '..', 'assets', 'vorlage-' + n), encoding='utf-8').read(), O, n)
    print('projekt.json, daten.json und beispielquelle.md angelegt. Das Beispiel durch das eigene Fachgebiet ersetzen.')
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('befehl', choices=['neu', 'bauen', 'auftraege', 'anwenden', 'stichprobe', 'zusammenlegen', 'suchen']); p.add_argument('ordner'); p.add_argument('rest', nargs='*'); p.add_argument('--n', type=int); p.add_argument('--saat', default='1'); p.add_argument('--abnahme', action='store_true'); p.add_argument('--nur', nargs='+', default=[]); p.add_argument('--ausser', nargs='+', default=[]); p.add_argument('--von'); p.add_argument('--mensch', action='store_true', help='Urteile stammen von einem Menschen'); p.add_argument('--grund'); p.add_argument('--originale', action='store_true'); p.add_argument('--bestaetigt', action='store_true'); p.add_argument('--quellen-geprueft', action='store_true'); p.add_argument('--quellen-ausserhalb', action='store_true', help='Quellen außerhalb von Zielordner und aktuellem Ordner erlauben'); a = p.parse_args(); AUSSERHALB = a.quellen_ausserhalb; a.originale and a.bestaetigt and p.error('--bestaetigt und --originale schließen sich aus, Originaltexte tragen keinen Prüfstatus')
    if a.befehl in ('auftraege', 'anwenden') and (len(a.rest) != 2 or a.rest[0] not in ART): p.error('ART (beziehungen|oberbegriffe|definitionen|gegensaetze) und Datei angeben')
    if a.befehl == 'stichprobe' and len(a.rest) != 1: p.error('ANTWORTEN.json angeben')
    if a.befehl == 'bauen': sys.exit(bauen(a.ordner, a.quellen_geprueft))
    if a.befehl == 'zusammenlegen' and len(a.rest) != 2: p.error('WEG und BLEIBT angeben')
    if a.befehl == 'suchen' and len(a.rest) != 1: p.error('Frage in Anführungszeichen angeben')
    {'neu': lambda: neu(a.ordner), 'auftraege': lambda: auftraege(a.ordner, a.rest[0], a.rest[1], a.n, a.saat, a.nur, a.abnahme), 'anwenden': lambda: anwenden(a.ordner, *a.rest, a.ausser), 'stichprobe': lambda: stichprobe(a.ordner, a.rest[0], a.von, a.mensch), 'zusammenlegen': lambda: zusammenlegen(a.ordner, *a.rest, a.grund), 'suchen': lambda: suchen(a.ordner, a.rest[0], a.n or 8, a.originale, a.bestaetigt)}[a.befehl]()
