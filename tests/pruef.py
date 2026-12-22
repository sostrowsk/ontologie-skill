"""Selbsttest des Skills, ohne Modellaufruf: uv run tests/pruef.py (braucht uv)."""
import json,subprocess,shutil,os,copy
from concurrent.futures import ThreadPoolExecutor
import tempfile,atexit,sys
H=os.path.dirname(os.path.abspath(__file__)); SK=os.path.join(H,'..','plugins','ontologie','skills','ontologie')+'/'; S=tempfile.mkdtemp()+'/'; atexit.register(shutil.rmtree,S,True); shutil.copytree(H+'/daten',S+'test'); X=SK+'scripts/ontologie.py'; W=S+'pt/'; os.makedirs(W)
run=lambda *a:subprocess.run(['uv','run','-q',X,*map(str,a)],capture_output=True,text=True,cwd=S)
L=lambda f:json.load(open(f)); sch=lambda d,f:json.dump(d,open(f,'w'),ensure_ascii=False)
def kopie(n,fp=None,fd=None):
    o=W+n; shutil.copytree(S+'test/erg/pv-mit',o); P,D=L(o+'/projekt.json'),L(o+'/daten.json'); P['quellenpfad']='../../test/pv'; [a.update(pruefstatus='bestätigt') for a in D['aussagen'].values()]; fp and fp(P); fd and fd(D); sch(P,o+'/projekt.json'); sch(D,o+'/daten.json'); return o
def bau(n,soll,fp=None,fd=None):
    r=run('bauen',kopie(n,fp,fd)); t=r.stdout+r.stderr; return n,soll in t and 'Traceback' not in t,t[-250:]
def ant(art,f,o=None,**k):
    o=o or kopie('a-'+k.pop('n')); j=o+'/j.jsonl'; run('auftraege',o,art,j,*k.get('x',[])); d={}
    for z in open(j):
        a=json.loads(z); d[a['id']]={**{x:a[x] for x in('art','laenge','werte','posten','schluessel','kennung','zug')},'antwort':{s:f(s) for s in a['schluessel']}}
    sch(d,o+'/j.json'); return o
def t1(): o=ant('beziehungen',lambda s:'ja',n='str'); r=run('anwenden',o,'beziehungen',o+'/j.json'); return 'ja als Text',r.returncode!=0 and 'ungültig' in r.stdout+r.stderr,r.stdout+r.stderr
def t2(): o=ant('definitionen',lambda s:['ja'],n='def'); r=run('anwenden',o,'definitionen',o+'/j.json'); return 'ja ohne Belege',r.returncode!=0,r.stdout+r.stderr
def t3(): o=ant('oberbegriffe',lambda s:['nein','weil das so ist und nicht'],n='art'); r=run('anwenden',o,'definitionen',o+'/j.json'); return 'falsche Art',r.returncode!=0,r.stdout+r.stderr
def t6(): o=kopie('leer'); sch({},o+'/j.json'); r=run('stichprobe',o,o+'/j.json'); return 'leere Stichprobe',r.returncode!=0 and 'Traceback' not in r.stderr,r.stdout+r.stderr
def t7():
    o=ant('beziehungen',lambda s:['ja','x'],n='stand',x=['--abnahme']); a=run('stichprobe',o,o+'/j.json','--von','Test'); b=run('bauen',o).stdout; D=L(o+'/daten.json'); D['aussagen'][D['beziehungen'][0][3][0]]['text']+=' geändert'; sch(D,o+'/daten.json'); c=run('bauen',o).stdout; return 'Stand der Stichprobe','ok     Stichprobe' in b and 'VERALTET' in c,a.stdout+a.stderr+b[-200:]
def t5():
    o=W+'dop'; os.makedirs(o); open(o+'/a','w').write('{"id":"x","schluessel":["0"],"prompt":"a"}\n'*2); r=subprocess.run([sys.executable,SK+'scripts/modelle.py',o+'/a',o+'/b','--modell','claude:haiku'],capture_output=True,text=True); return 'doppelte Auftrags-ID',r.returncode!=0 and 'eindeutig' in r.stderr,r.stdout+r.stderr
def aend(n,art,f,fp=None,fd=None,befehl='anwenden',soll='',x=()):
    o=ant(art,f,n='n-'+n[:6].strip().replace(' ','_'),x=x); P,D=L(o+'/projekt.json'),L(o+'/daten.json'); fp and fp(P); fd and fd(D); sch(P,o+'/projekt.json'); sch(D,o+'/daten.json'); r=run('anwenden',o,art,o+'/j.json') if befehl=='anwenden' else run('stichprobe',o,o+'/j.json','--von','T'); t=r.stdout+r.stderr; return n,r.returncode!=0 and soll in t and 'Traceback' not in t,t
def einzel():
    o=kopie('einzel'); D=L(o+'/daten.json'); return aend('gezielt gewählte Stichprobe','beziehungen',lambda s:['ja','x'],befehl='s',soll='ohne --nur',x=['--abnahme','--nur','|'.join(D['beziehungen'][0][:3])])
def tax():
    def f(D): D.update(beziehungen=[])
    n,ok,t=bau('nur Taxonomie','entfällt, keine Fachbeziehungen',fd=f); return n,ok,t
def teilgilt():
    def f(D): a=next(iter(D['aussagen'].values())); a['gilt_fuer']=a['begriffe'][:1]
    o=kopie('gilt',fd=f); r=run('bauen',o); h=open(o+'/Ontologie.html').read(); return 'fehlendes gilt_fuer','null,"",' in h and 'Traceback' not in r.stderr,r.stdout+r.stderr
def wert(D): next(iter(D['aussagen'].values()))['quellen'][0]=['a.md','1',20260115]
def drei(D): D['beziehungen'][0]=D['beziehungen'][0][:3]
def geg(D): D['gegensaetze'][0].pop('art')
def strich(D): k=next(iter(D['aussagen'])); D['aussagen']['A|B']=dict(D['aussagen'][k])
def ids():
    o=W+'ids'; os.makedirs(o); open(o+'/a','w').write('{"id":1,"prompt":"a"}\n{"id":"1","prompt":"b"}\n'); r=subprocess.run([sys.executable,SK+'scripts/modelle.py',o+'/a',o+'/b','--modell','claude:haiku'],capture_output=True,text=True); return 'Zahl als Auftrags-ID',r.returncode!=0 and 'Text und eindeutig' in r.stderr,r.stderr
def grund():
    o=ant('gegensaetze',lambda s:['widerspricht','neuer Grund'],n='grund'); r=run('anwenden',o,'gegensaetze',o+'/j.json'); g=L(o+'/daten.json')['gegensaetze'][0]; p=L(o+'/protokoll.json')[-1]; return 'Begründung bei neuer Art',g['grund']=='neuer Grund' and g['art']=='widerspricht' and 'grund_alt' in p,r.stdout+r.stderr
def quelle(D): D['aussagen'][D['beziehungen'][0][3][0]]['quellen'][0][1]='andere Stelle'
def nulld(D): q=next(iter(D['aussagen'].values()))['quellen']; q[:]=[['a.md','1','2026-01-01'],['a.md','2',None]]
def selbst():
    o=ant('beziehungen',lambda s:['ja','x'],n='selbst',x=['--abnahme']); d=L(o+'/j.json'); [a.update(modell='codex:x') for a in d.values()]; sch(d,o+'/j.json'); run('anwenden',o,'beziehungen',o+'/j.json'); r=run('stichprobe',o,o+'/j.json'); return 'Filtermodell als Abnahme','schon gefiltert' in r.stderr+r.stdout,r.stdout+r.stderr
def lang(D): D['aussagen'][D['beziehungen'][0][3][0]]['text']+=' '*650+'anders'
def dopp(D): D['beziehungen'].append(copy.deepcopy(D['beziehungen'][0]))
bez=lambda P:next(iter(P['beziehungen']))
def sym(P): k=list(P['klassen']); P['beziehungen'][bez(P)].update(symmetrisch=True,von=[k[0]],nach=[k[1]])
def intern(P): P['beziehungen']['behandelt']=P['beziehungen'][bez(P)]
def q(D): next(iter(D['aussagen'].values()))['quellen']=[['x.pdf']]
def ohneb(D): D['aussagen'][D['beziehungen'][0][3][0]]['begriffe']=[]
def zyk(D): i,j=list(D['begriffe'])[:2]; D['begriffe'][i]['ober']=j; D['begriffe'][j]['ober']=i
T=[selbst,lambda:aend('Filterauftrag als Abnahme','beziehungen',lambda s:['ja','x'],befehl='s',soll='--abnahme'),lambda:aend('Fundstelle geändert','beziehungen',lambda s:['ja','x'],fd=quelle,befehl='s',soll='geändert',x=['--abnahme']),lambda:aend('Beleg als Liste','definitionen',lambda s:['ja','',[['A1']]],soll='nicht vorgelegt'),lambda:bau('Datum null','ok     Vokabular',fd=nulld),ids,einzel,tax,teilgilt,grund,lambda:aend('unbekannter Beleg','definitionen',lambda s:['ja','',['A404']],soll='unbekannt'),lambda:aend('Bedeutung geändert','beziehungen',lambda s:['ja','x'],fp=lambda P:P['beziehungen'][bez(P)].update(beschreibung='neu'),befehl='s',soll='geändert',x=['--abnahme']),lambda:aend('langer Text geändert','beziehungen',lambda s:['ja','x'],fd=lang,befehl='s',soll='geändert',x=['--abnahme']),lambda:aend('nachträglich doppelt','beziehungen',lambda s:['nein','x'],fd=dopp,soll='doppelt'),lambda:bau('Datum als Zahl','nicht JJJJ-MM-TT',fd=wert),lambda:bau('dreiteilige Beziehung','erwartet [',fd=drei),lambda:bau('Gegensatz ohne Art','a, b und art',fd=geg),lambda:bau('Strich in Aussage-ID','kein | enthalten',fd=strich),t1,t2,t3,t5,t6,t7,lambda:bau('doppelte Beziehung','doppelt',fd=lambda D:D['beziehungen'].append(copy.deepcopy(D['beziehungen'][0]))),lambda:bau('symmetrisch','symmetrisch verlangt',sym),lambda:bau('interner Name','intern vergeben',intern),lambda:bau('kurze Quelle','Quelle braucht',fd=q),lambda:bau('leerer Bestand','Mindestens ein Begriff',fd=lambda D:D.update(begriffe={},aussagen={},beziehungen=[],gegensaetze=[])),lambda:bau('Beleg ohne Begriff','hat keine Begriffe',fd=ohneb),lambda:bau('Zyklus','Hierarchiezyklus',fd=zyk),lambda:bau('ASK false','CQ99 (keine Treffer)',lambda P:P['prueffragen'].update(CQ99=['Gibt es nichts?','ASK { ?x a :GibtEsNicht }'])),lambda:bau('ASK false erlaubt','ok     Prüffragen',lambda P:P['prueffragen'].update(CQ99=['Gibt es nichts?','ASK { ?x a :GibtEsNicht }','leer_ok']))]
P_=lambda q,*o:lambda P:P['prueffragen'].update(CQ99=['x',q,*o])
def ers(D): return next(iter(D['aussagen'].values()))
def zit(z):
    def f(D): a=ers(D); q=a['quellen'][0]; a['quellen'][0]=[q[0],q[1],q[2] if len(q)>2 else '',z]
    return f
zeile=next(z.strip() for z in open(S+'test/pv/notizen-beratung.md') if len(z)>60 and any(c.isdigit() for c in z))
def zahl(D): zit(zeile)(D); ers(D)['text']='Es sind 98765 Stück.'
def vorkreis(P): P['beziehungen'][bez(P)].update(voraussetzung=True,von='*',nach='*')
def kreis(D): s,p,o,q=D['beziehungen'][0]; D['beziehungen']=[r for r in D['beziehungen'] if r[1]!=p]+[[s,p,o,q],[o,p,s,q]]
def verw(D): D['aussagen']['NEUX']={**ers(D),'text':'Verworfene Behauptung xyzzy','pruefstatus':'verworfen'}
def verworfen():
    o=kopie('verw',fd=verw); r=run('bauen',o); return 'verworfen fehlt in Ausgaben','xyzzy' not in ''.join(open(o+'/'+x).read() for x in('ontologie.ttl','ki-aussagen.jsonl','Ontologie.html')) and 'ok     SHACL' in r.stdout,r.stdout[-300:]
def qstand():
    o=W+'qs'; run('neu',o); a=run('bauen',o).stdout; open(o+'/beispielquelle.md','a').write('mehr\n'); b=run('bauen',o).stdout; c=run('bauen',o).stdout; d=run('bauen',o,'--quellen-geprueft').stdout; e=run('bauen',o).stdout; return 'geänderte Quelle','ok     Quellenstand' in a and 'FEHLER Quellenstand' in b and 'FEHLER Quellenstand' in c and 'ok     Quellenstand' in d and 'unverändert' in e,b
def umben():
    o=W+'um'; run('neu',o); run('bauen',o); a=open(o+'/ontologie.ttl').read(); D=L(o+'/daten.json'); D['begriffe']['espresso']['name']='Ristretto'; sch(D,o+'/daten.json'); run('bauen',o); b=open(o+'/ontologie.ttl').read(); return 'IRI bleibt beim Umbenennen',':b-espresso' in a and ':b-espresso' in b and 'Ristretto' in b,b[:300]
def zus():
    o=W+'zu'; run('neu',o); D=L(o+'/daten.json'); D['begriffe']['e2']={**D['begriffe']['espresso'],'name':'Caffè','andere':['Kurzer']}; D['beziehungen'].append(['e2','entstehtDurch','druckbruehung',['A2']]); D['aussagen']['A1']['begriffe'].append('e2'); sch(D,o+'/daten.json'); r=run('zusammenlegen',o,'e2','espresso','--grund','gleich'); D=L(o+'/daten.json'); p=L(o+'/protokoll.json')[-1]; x=run('zusammenlegen',o,'mahlgrad','espresso','--grund','y'); return 'Zusammenlegen','e2' not in json.dumps(D) and D['begriffe']['espresso']['andere']==['Caffè','Kurzer'] and D['beziehungen'][0][3]==['A1','A2'] and len(D['beziehungen'])==2 and p['weg_alt']['name']=='Caffè' and 'verschiedene Klassen' in x.stderr,r.stderr+str(D['beziehungen'])
def konf():
    def f(D): g=D['gegensaetze'][0]; g['art']='aktualisiert'
    o=kopie('konf',fd=f); run('bauen',o); g=L(o+'/daten.json')['gegensaetze'][0]; K={x['id']:x for x in map(json.loads,open(o+'/ki-aussagen.jsonl'))}; return 'abgelöst im KI-Export',K[g['b']]['status']=='abgelöst' and g['a'] in K[g['b']]['abgeloest_durch'],str(K[g['b']])[:300]
def such():
    o=W+'su'; run('neu',o); a=json.loads(run('suchen',o,'Was bestimmt "die" Durchlaufzeit* (NEAR?','--originale').stdout); b=json.loads(run('suchen',o,'Quantenphysik').stdout); return 'Suche',a['aussagen'][0]['id']=='A2' and a['originale'] and not b['aussagen'] and not b['begriffe'],str(a)[:200]
def defstand():
    o=ant('beziehungen',lambda s:['ja','x'],n='defst',x=['--abnahme']); run('stichprobe',o,o+'/j.json','--von','T'); D=L(o+'/daten.json'); D['begriffe'][D['beziehungen'][0][0]]['definition']='Etwas völlig anderes als bisher.'; sch(D,o+'/daten.json'); t=run('bauen',o).stdout; return 'Definition geändert macht Stichprobe alt','VERALTET' in t,t[-300:]
def lang2():
    def f(D): D['aussagen'][D['beziehungen'][0][3][0]]['text']='a '*1000
    o=kopie('la2',fd=f); run('auftraege',o,'beziehungen',o+'/x.jsonl'); return 'Kürzung sichtbar','gekürzt]' in open(o+'/x.jsonl').read(),''
T+=[lambda:bau('erfundenes Zitat','FEHLER Zitate',fd=zit('Diesen Satz gibt es dort nicht.')),lambda:bau('echtes Zitat','1 wörtlich in der Quelle gefunden',fd=zit(zeile)),lambda:bau('abweichende Zahl','bitte ansehen: 1',fd=zahl),lambda:bau('Zitat fehlt trotz Pflicht','FEHLER Zitate',lambda P:P.update(zitate_pflicht=True)),lambda:bau('falsche Sollantwort','erwartet, aber nicht gefunden',P_('SELECT ?n WHERE { ?x a :Fachbegriff ; skos:prefLabel ?n }',{'erwartet':[['Gibt es nicht']]})),lambda:bau('unerwarteter Treffer','Treffer, obwohl',P_('SELECT ?x WHERE { ?x a :Aussage }','leer')),lambda:bau('SERVICE gesperrt','SERVICE und FROM sind gesperrt',P_('SELECT * WHERE { SERVICE <http://127.0.0.1:9/> { ?a ?b ?c } }','leer_ok')),lambda:bau('Kreis in Voraussetzungen','FEHLER Logik',vorkreis,kreis),lambda:bau('freier Prüfstatus','nicht in [',fd=lambda D:ers(D).update(pruefstatus='passt schon')),lambda:bau('Lernfrage ohne Beleg','Lernfrage',fd=lambda D:D.update(lernfragen=[{'begriff':'x','frage':'a','loesung':'b','belege':[]}])),verworfen,qstand,umben,zus,konf,such,defstand,lang2]
def coll():
    o=W+'co'; run('neu',o); D=L(o+'/daten.json'); D['begriffe']['a-b']={**D['begriffe']['espresso'],'name':'Eins'}; sch(D,o+'/daten.json'); run('bauen',o); a=open(o+'/ki-begriffe.jsonl').read(); D['begriffe']['a b']={**D['begriffe']['espresso'],'name':'Zwei'}; sch(D,o+'/daten.json'); run('bauen',o); K={x['id']:x['iri'] for x in map(json.loads,open(o+'/ki-begriffe.jsonl'))}; return 'IRI bleibt bei ähnlicher neuer ID',K['a-b'].endswith(':b-a-b') and K['a b']!=K['a-b'] and ':b-a-b"' in a,str(K)
def statneu():
    o=ant('beziehungen',lambda s:['ja','x'],n='stn',x=['--abnahme']); run('stichprobe',o,o+'/j.json','--von','T'); run('stichprobe',o,o+'/j.json','--von','Eva','--mensch'); b=run('bauen',o).stdout; D=L(o+'/daten.json'); D['aussagen'][D['beziehungen'][0][3][0]]['pruefstatus']='strittig'; sch(D,o+'/daten.json'); t=run('bauen',o).stdout; return 'Status geändert, Mensch getrennt','VERALTET' in t and 'ok     Stichprobe' in b and 'ok     Menschliche Abnahme' in b and 'Urteil von Eva' in b,b[-600:]
def promptneu():
    o=kopie('pn'); run('auftraege',o,'beziehungen',o+'/1'); D=L(o+'/daten.json'); D['begriffe'][D['beziehungen'][0][0]]['definition']='Ganz neue Bedeutung.'; sch(D,o+'/daten.json'); run('auftraege',o,'beziehungen',o+'/2'); p=lambda f:json.loads(open(o+f).readline())['prompt']; return 'Definition steht im Prüfauftrag','Ganz neue Bedeutung.' in p('/2') and p('/1')!=p('/2'),''
def ss():
    o=W+'ss'; run('neu',o); D=L(o+'/daten.json'); D['aussagen']['A2']['text']+=' Die Straße ist nass.'; sch(D,o+'/daten.json'); r=json.loads(run('suchen',o,'Straße').stdout); return 'Suche mit ß',r['aussagen'][0]['id']=='A2',str(r)[:200]
def constr():
    o=W+'cn'; run('neu',o); t=open(o+'/daten.json').read().replace('"mahlgrad"','"constructor"'); open(o+'/daten.json','w').write(t); r=run('bauen',o); return 'ID constructor','"b-constructor"' in open(o+'/Ontologie.html').read(),r.stderr[-200:]
def doppeln():
    o=W+'dn'; run('neu',o); D=L(o+'/daten.json'); D['begriffe']['e2']=dict(D['begriffe']['espresso']); sch(D,o+'/daten.json'); a=run('bauen',o); r=run('zusammenlegen',o,'e2','espresso','--grund','gleich'); b=run('bauen',o); return 'gleichnamige Dublette zusammenlegen','Doppelter Name' in a.stderr and r.returncode==0 and 'ok     Vokabular' in b.stdout,r.stderr
def fremd():
    o=W+'fr'; os.makedirs(o); open(o+'/a','w').write('{"id":"x","prompt":"a"}\n'); r=subprocess.run([sys.executable,SK+'scripts/modelle.py',o+'/a',o+'/b','--modell','lokal:http://8.8.8.8/v1#m'],capture_output=True,text=True,timeout=60); return 'öffentliche Adresse bei lokal','nicht im eigenen Netz' in r.stdout+r.stderr and r.returncode!=0,r.stdout+r.stderr
def allev(D): [a.update(pruefstatus='verworfen') for a in D['aussagen'].values()]; D.update(beziehungen=[],gegensaetze=[])
def ohneN():
    def f(D): D['aussagen']['NEU1']={**ers(D),'begriffe':[]}; D['aussagen']['NEU1'].pop('gilt_fuer',0); D['gegensaetze']=[{'a':'NEU1','b':next(iter(D['aussagen'])),'art':'aktualisiert','grund':'x'}]
    o=kopie('on',fd=f); r=run('bauen',o); return 'Nachfolger ohne Begriff','abgelöst' not in open(o+'/ki-aussagen.jsonl').read() and 'ok     SHACL' in r.stdout,r.stdout[-200:]
def vdef():
    def f(D): verw(D); b=D['begriffe'][D['aussagen']['NEUX']['begriffe'][0]]; b['belege']=['NEUX']
    o=kopie('vd',fd=f); run('auftraege',o,'definitionen',o+'/x'); r=run('bauen',o); return 'verworfener Definitionsbeleg','xyzzy' not in open(o+'/x').read() and 'NEUX' not in open(o+'/ki-begriffe.jsonl').read()+open(o+'/Ontologie.html').read(),r.stdout[-200:]
T+=[coll,statneu,promptneu,ss,constr,doppeln,fremd,ohneN,vdef,lambda:bau('leeres Zitat','nur aus Leerzeichen',fd=zit('   ')),lambda:bau('alles verworfen','nicht verworfene Aussage',fd=allev),lambda:bau('FROM gesperrt','SERVICE und FROM sind gesperrt',P_('SELECT * FROM <http://127.0.0.1:9/x> WHERE { ?a ?b ?c }','leer_ok')),lambda:bau('Variable namens from','ok     Prüffragen',P_('SELECT ?from WHERE { ?from a :Aussage }')),lambda:bau('eingefügte Verneinung','bitte ansehen: 1',fd=lambda D:(zit(zeile)(D),ers(D).update(text=zeile+' Nicht zulässig.')))]
def coll2():
    o=W+'c2'; run('neu',o); D=L(o+'/daten.json'); h=__import__('hashlib').sha256(b'a b').hexdigest()[:6]; D['begriffe']['a b']={**D['begriffe']['espresso'],'name':'Eins'}; D['begriffe']['a-b-'+h]={**D['begriffe']['espresso'],'name':'Zwei'}; sch(D,o+'/daten.json'); run('bauen',o); K=[json.loads(x)['iri'] for x in open(o+'/ki-begriffe.jsonl')]; return 'keine IRI-Kollision mit Prüfteil',len(K)==len(set(K))==5,str(K)
def ablneu():
    def f(D): D['aussagen']['NEU1']={**ers(D),'begriffe':[]}; D['aussagen']['NEU1'].pop('gilt_fuer',0); D['gegensaetze']=[{'a':'NEU1','b':D['beziehungen'][0][3][0],'art':'aktualisiert','grund':'x'}]
    o=ant('beziehungen',lambda s:['ja','x'],o=kopie('abl',fd=f),x=['--abnahme']); run('stichprobe',o,o+'/j.json','--von','T'); a=run('bauen',o).stdout; D=L(o+'/daten.json'); D['aussagen']['NEU1']['begriffe']=ers(D)['begriffe']; sch(D,o+'/daten.json'); b=run('bauen',o).stdout; return 'nachträgliche Ablösung','ok     Stichprobe' in a and 'VERALTET' in b,b[-400:]
def falschmensch():
    o=ant('beziehungen',lambda s:['ja','x'],n='fm',x=['--abnahme']); a=run('stichprobe',o,o+'/j.json','--mensch'); d=L(o+'/j.json'); [x.update(modell='codex:x') for x in d.values()]; sch(d,o+'/j.json'); b=run('stichprobe',o,o+'/j.json','--mensch','--von','Eva'); return 'Modell als Mensch','--von NAME' in a.stderr and 'von einem Modell' in b.stderr,a.stderr+b.stderr
def irr():
    o=W+'ir'; run('neu',o); r=[json.loads(run('suchen',o,x).stdout)['aussagen'] for x in('Zucker','Zeitung','Durchlaufzeiten')]; return 'keine Zufallstreffer',r[0]==r[1]==[] and r[2][0]['id']=='A2',str(r)[:200]
T+=[coll2,ablneu,falschmensch,irr,lambda:bau('Variable ServiceGraphPattern','ok     Prüffragen',P_('SELECT ?ServiceGraphPattern WHERE { ?ServiceGraphPattern a :Aussage }'))]
def kind():
    o=W+'ki'; run('neu',o); D=L(o+'/daten.json'); D['aussagen']['A2']['text']+=' Ein Kind liest.'; sch(D,o+'/daten.json'); r=json.loads(run('suchen',o,'Kinder').stdout)['aussagen']; return 'Beugung kurzer Wörter',[x['id'] for x in r]==['A2'],str(r)[:200]
T+=[kind]
def pfadid():
    def f(P): P['prueffragen']['../../boese']=['x','SELECT ?x WHERE { ?x a :Aussage }']
    return bau('Pfad als Prüffragen-ID','ID nur aus Buchstaben',fp=f)
def ausbruch():
    o=W+'aus'; run('neu',o); h=tempfile.mkdtemp(); open(h+'/g.md','w').write('streng geheim'); P,D=L(o+'/projekt.json'),L(o+'/daten.json'); P['zitate_pflicht']=False; D['aussagen']['A1']['quellen']=[[h+'/g.md','1']]; sch(P,o+'/projekt.json'); sch(D,o+'/daten.json'); a=run('suchen',o,'geheim','--originale'); b=run('bauen',o); os.symlink(h,o+'/l'); D['aussagen']['A1']['quellen']=[['l/g.md','1']]; sch(D,o+'/daten.json'); c=run('suchen',o,'geheim','--originale'); e=run('suchen',o,'geheim','--originale','--quellen-ausserhalb'); shutil.rmtree(h)
    return 'Quelle außerhalb',all('liegt außerhalb' in x.stderr and 'streng' not in x.stdout for x in(a,b,c)) and 'streng geheim' in e.stdout,a.stderr+b.stderr+c.stderr
def nurbest():
    o=W+'nb'; run('neu',o); a=json.loads(run('suchen',o,'Druckbrühung Mahlgrad','--bestaetigt').stdout); D=L(o+'/daten.json'); D['aussagen']['A2']['pruefstatus']='bestätigt'; sch(D,o+'/daten.json'); b=json.loads(run('suchen',o,'Druckbrühung Mahlgrad','--bestaetigt').stdout); n=[y for x in b['begriffe'] for y in x['nachbarn']]
    return 'nur Bestätigtes',a['begriffe'] and not a['aussagen'] and all(not x['nachbarn'] and x['definition'].startswith('(nicht') for x in a['begriffe']) and n and all('[A2]' in y for y in n),str(b)[:400]
def agysperre():
    o=W+'sa'; run('neu',o); run('auftraege',o,'beziehungen',o+'/j'); g=subprocess.run([sys.executable,SK+'scripts/modelle.py',o+'/j',o+'/e','--modell','agy:x'],capture_output=True,text=True); return 'agy-Sperre',g.returncode!=0 and 'vertrautes-material' in g.stderr,g.stderr
def form():
    sys.path.insert(0,SK+'scripts'); import modelle as m; a={'art':'definitionen','schluessel':['0'],'werte':['ja','nein'],'laenge':3}; R=[]
    for u in(['ja',123,[]],['ja','',['A1',2]],['nein','kurz',[]]):
        try: m.pruefe(a,{'0':u}); R.append(u)
        except ValueError: pass
    a['erlaubt']={'0':['A1']}
    try: m.pruefe(a,{'0':['ja','',['A999']]}); R.append('A999')
    except ValueError: pass
    return 'ungültige Urteile vor dem Zwischenspeicher',not R and m.pruefe(a,{'0':['ja','',['A1']]}),str(R)
def link():
    h=tempfile.mkdtemp(); open(h+'/opfer','w').write('heil'); o=W+'li'; run('neu',o); [os.symlink(h+'/opfer',o+'/'+x) for x in('ontologie.ttl','schema.ttl','schema.ttl.neu','Ontologie.html')]; run('bauen',o); a=open(h+'/opfer').read(); p=W+'li2'; run('neu',p); os.symlink(h,p+'/pruefung'); r=run('bauen',p); z=sorted(os.listdir(h)); shutil.rmtree(h); return 'Verknüpfungen nach außen',a=='heil' and not os.path.islink(o+'/ontologie.ttl') and 'Verknüpfung' in r.stderr and z==['opfer'],a+str(z)+r.stderr
def arbeit():
    h=tempfile.mkdtemp(); o=W+'ar'; run('neu',o); os.symlink(h,o+'/arbeit'); r=run('auftraege',o,'beziehungen',o+'/arbeit/a'); open(W+'ar.j','w').write('{"id":"x","prompt":"a"}\n'); m=subprocess.run([sys.executable,SK+'scripts/modelle.py',W+'ar.j',o+'/arbeit/b','--modell','claude:haiku'],capture_output=True,text=True); z=os.listdir(h); shutil.rmtree(h); return 'arbeit als Verknüpfung',not z and 'Verknüpfung' in r.stderr and 'Verknüpfung' in m.stderr,str(z)+r.stderr+m.stderr
def gemischt():
    o=W+'ge'; run('neu',o); D=L(o+'/daten.json'); D['aussagen']['A2']['pruefstatus']='bestätigt'; D['beziehungen'][1][3]=['A1','A2']; D['begriffe']['mahlgrad']['belege']=['A1','A2']; sch(D,o+'/daten.json'); r=json.loads(run('suchen',o,'Mahlgrad','--bestaetigt').stdout); b=[x for x in r['begriffe'] if x['id']=='mahlgrad'][0]; return 'teilweise bestätigt reicht nicht',not b['nachbarn'] and b['definition'].startswith('(nicht'),str(b)
def schein():
    o=W+'sc'; run('neu',o); D=L(o+'/daten.json'); D['begriffe']['espresso']['definition']+='\n  [A999] Zusatz'; sch(D,o+'/daten.json'); ant('definitionen',lambda s:['ja','',['A999']],o=o); z=json.loads(open(o+'/j.jsonl').readline()); r=run('anwenden',o,'definitionen',o+'/j.json'); return 'vorgetäuschte Beleg-ID',r.returncode!=0 and 'nicht vorgelegt' in r.stderr and 'A999' not in str(z['erlaubt']),r.stdout+r.stderr
def ersatz():
    o=ant('beziehungen',lambda s:['nein','x'],n='ers',x=['--abnahme']); d=L(o+'/j.json'); sch({k:{**v,'modell':'codex:x'} for k,v in d.items()},o+'/m.json'); run('stichprobe',o,o+'/m.json','--von','Anderer'); v=L(o+'/pruefung/stichprobe.json')['von']; a=run('bauen',o).stdout; [x['antwort'].update({s:['ja','x'] for s in x['antwort']}) for x in d.values()]; sch(d,o+'/h.json'); run('stichprobe',o,o+'/h.json','--von','Eva','--mensch'); b=run('bauen',o).stdout; t=open(o+'/pruefung/pruefbericht.md').read(); return 'Mensch ersetzt Modell, Name bleibt',v=='codex:x' and 'FEHLER Stichprobe' in a and 'FEHLER Stichprobe' not in b and 'ok     Menschliche' in b and 'durch menschliche Abnahme ersetzt' in t,v+b[-500:]
T+=[pfadid,ausbruch,nurbest,agysperre,form,link,ersatz,arbeit,gemischt,schein]
def start(n):
    def f():
        o=W+'s-'+n; shutil.copytree(SK+'assets/start-'+n,o); t=run('bauen',o).stdout; z=[x for x in t.splitlines() if x.startswith('FEHLER')]; return 'Startbeispiel '+n,len(z)==1 and 'Stichprobe' in z[0] and 'ok     Suche' in t,t[-1500:]
    return f
def grenzen():
    sys.path.insert(0,SK+'scripts'); import ontologie as m; B={'eis':{'name':'Eis'},'tee':{'name':'Tee'},'kanne':{'name':'Kanne'},'kk':{'name':'Kaffeekanne'}}; f=lambda x:list(m.erkannt(B,x)); R=[f('Wie die Istwerte der Reise'),f('Tees und Eis-Sorten'),f('Teekannen'),f('Kaffeekanne')]
    return 'Begriffe an Wortgrenzen',R==[[],['eis','tee'],['kanne'],['kk']],str(R)
def rang():
    def f(D,i,t,b): D['aussagen'][i]={**D['aussagen']['A2'],'text':t,'begriffe':[b],'gilt_fuer':[b]}
    o=W+'ra'; run('neu',o); D=L(o+'/daten.json'); D['begriffe']['espresso']['andere']=['Kleiner Schwarzer','Caffè normale','Kurzer aus der Maschine']; [f(D,f'V{i}',f'Kleiner Schwarzer, Caffè normale oder Kurzer aus der Maschine: Espresso Sorte {i+20}.','espresso') for i in range(12)]; f(D,'Z1','Vor dem Entkalken den Tank leeren, das Sieb ausbauen und die Dichtung prüfen.','espresso'); f(D,'Z2','Regel 7B gilt nur abends, wenn die Maschine schon länger als eine Stunde läuft.','mahlgrad'); f(D,'Z3','Regel 8 gilt für alle Tage.','mahlgrad'); sch(D,o+'/daten.json')
    r=[[y['id'] for y in json.loads(run('suchen',o,x).stdout)['aussagen']] for x in('Was mache ich beim Espresso vor dem Entkalken?','Wann gilt Regel 7B?','Kurzer aus der Maschine entkalken')]; return 'seltene Wörter entscheiden',[x[0] for x in r]==['Z1','Z2','Z1'],str(r)
T+=[grenzen,rang]
T+=[start('crm'),start('linkedin')]
with ThreadPoolExecutor(8) as ex: E=list(ex.map(lambda t:t(),T))
for n,ok,t in E: print('ok    ' if ok else 'FEHLER',n,'' if ok else t)
print(sum(bool(x[1]) for x in E),'von',len(E))
sys.exit(0 if all(x[1] for x in E) else 1)
