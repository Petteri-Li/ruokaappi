import csv,json,re,collections
import sys
# Käyttö: python3 tools/build_fineli.py <Fineli_Rel20-kansio> [ulostulo=fineli.json]
D=sys.argv[1].rstrip('/')+'/'
OUT=sys.argv[2] if len(sys.argv)>2 else 'fineli.json'
def rd(f): return list(csv.DictReader(open(D+f,encoding='latin-1',newline=''),delimiter=';'))
num=lambda s: float(s.replace(',','.')) if s not in('',None) else None
names={r['FOODID']:r['FOODNAME'] for r in rd('foodname_FI.csv')}
food={r['FOODID']:r for r in rd('food.csv')}
cv=collections.defaultdict(dict)
for r in rd('component_value.csv'):
    if r['EUFDNAME'] in('ENERC','PROT','FAT','CHOAVL','FIBC','FIBT'): cv[r['FOODID']][r['EUFDNAME']]=num(r['BESTLOC'])
un=collections.defaultdict(dict)
for r in rd('foodaddunit.csv'): un[r['FOODID']][r['FOODUNIT']]=num(r['MASS'])
def cap(s):
    s=s.strip().lower()
    return s[:1].upper()+s[1:]
out=[];skipped=0
for fid,n in names.items():
    c=cv.get(fid,{})
    if c.get('ENERC') is None or c.get('PROT') is None or c.get('FAT') is None or c.get('CHOAVL') is None: skipped+=1;continue
    fi=c.get('FIBC'); 
    if fi is None: fi=c.get('FIBT') or 0
    u=un.get(fid,{})
    o={'i':int(fid),'n':cap(n),'k':round(c['ENERC']/4.184,1),'p':round(c['PROT'],1),'f':round(c['FAT'],1),'c':round(c['CHOAVL'],1),'fi':round(fi,1)}
    if food[fid]['FOODTYPE']=='DISH': o['t']=1
    for src,dst in (('DL','d'),('RKL','r'),('TL','t2'),('PORTM','a')):
        if u.get(src): o[dst]=round(u[src],1)
    k=u.get('KPL_M') or u.get('KPL_S') or u.get('KPL_L')
    if k: o['u']=round(k,1)
    out.append(o)
print(len(out),'skipped',skipped)
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
import os,gzip
b=open(OUT,'rb').read();print(len(b),len(gzip.compress(b)))
