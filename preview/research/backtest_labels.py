# -*- coding: utf-8 -*-
"""StockScope 官網買入提示 回測（唯讀研究腳本，唔屬於 pipeline）
用法：python3 backtest_labels.py  （喺 repo root 執行）
輸出：console 統計 + /tmp/res.json
"""
import json, math, statistics as st, sys

DATA = 'stockscope/data/latest.json'

# ---------- 指標 ----------
def ema(vals, n):
    k = 2/(n+1); out=[]; prev=None
    for v in vals:
        prev = v if prev is None else v*k + prev*(1-k)
        out.append(prev)
    return out

def rsi_series(c, period=14):
    n=len(c); out=[None]*n
    if n<=period: return out
    g=l=0.0
    for i in range(1,period+1):
        ch=c[i]-c[i-1]; g+=max(ch,0); l+=max(-ch,0)
    g/=period; l/=period
    out[period]= 100.0 if l==0 else 100-100/(1+g/l)
    for i in range(period+1,n):
        ch=c[i]-c[i-1]
        g=(g*(period-1)+max(ch,0))/period
        l=(l*(period-1)+max(-ch,0))/period
        out[i]= 100.0 if l==0 else 100-100/(1+g/l)
    return out

def atr_series(h,l,c,period=14):
    n=len(c); tr=[h[0]-l[0]]
    for i in range(1,n): tr.append(max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1])))
    out=[None]*n
    if n<period+1: return out
    a=sum(tr[1:period+1])/period; out[period]=a
    for i in range(period+1,n):
        a=(a*(period-1)+tr[i])/period; out[i]=a
    return out

def obv_series(c,v):
    out=[]; s=0.0
    for i in range(len(c)):
        if i:
            dc=c[i]-c[i-1]; s += (1 if dc>0 else -1 if dc<0 else 0)*(v[i] or 0)
        out.append(s)
    return out

def clip(x,a,b): return max(a,min(b,x))

def prep(r):
    o=r.get('ohlc') or {}
    c,h,l,v = o['c'],o['h'],o['l'],o['v']
    e12,e26 = ema(c,12), ema(c,26)
    macd=[e12[i]-e26[i] for i in range(len(c))]
    sg=ema(macd,9)
    return dict(t=r['ticker'], tarr=o['t'], c=c,h=h,l=l,v=v,
                s50=o.get('s50'), s200=o.get('s200'),
                rsi=rsi_series(c), atr=atr_series(h,l,c), obv=obv_series(c,v),
                mh=[macd[i]-sg[i] for i in range(len(c))])

def score_at(p, i, need52=160):
    """複製 app/analysis.py::analyze_technical 嘅技術評分（52 週範圍用 160 日窗口代替）"""
    c=p['c']
    if i < 60: return None
    last=c[i]; sc=50.0
    s50=p['s50'][i] if p['s50'] else None
    s200=p['s200'][i] if p['s200'] else None
    s50p=p['s50'][i-1] if p['s50'] and i>0 else None
    s200p=p['s200'][i-1] if p['s200'] and i>0 else None
    a50=(last>s50) if s50 is not None else False
    a200=(last>s200) if s200 is not None else False
    r50=(s50 is not None and s50p is not None and s50>s50p)
    r200=(s200 is not None and s200p is not None and s200>s200p)
    if a50 and a200: sc += 18 if (r50 and r200) else 13
    elif a200 and not a50: sc += -4
    elif a50 and not a200: sc += -10
    else: sc += -16
    rs=p['rsi'][i]
    if rs is not None:
        sc += -6 if rs>=70 else 8 if rs>=55 else 0 if rs>=45 else -5 if rs>=30 else 4
    mh=p['mh'][i]; mp=p['mh'][i-1] if i>0 else None
    if mh is not None:
        if mh>0 and (mp is None or mh>=mp): sc+=10
        elif mh>0: sc+=3
        elif mp is not None and mh>mp: sc+=5
        else: sc+=-10
    w=max(0,i+1-need52); hi=max(p['h'][w:i+1]); lo=min(p['l'][w:i+1])
    w52=(last-lo)/(hi-lo)*100 if hi>lo else None
    dist=(last/hi-1)*100 if hi else None
    if dist is not None:
        sc += 7 if dist>-3 else 4 if w52>=60 else 0 if w52>=30 else -7
    if s50 is not None and s200 is not None: sc += 5 if s50>s200 else -8
    if i>=21:
        ob=p['obv']; obv_up=ob[i]>ob[i-21]; price_up=c[i]>c[i-21]
        sc += 4 if (obv_up and price_up) else 0 if (not obv_up and not price_up) else 3 if obv_up else -4
    return clip(50+(sc-50)*0.85, 4, 96)

def label_of(s, hot):
    if s is None: return None
    if s>=70: return 4 if hot else 3
    if s>=55: return 2
    if s>=40: return 1
    return 0
NAME={0:'暫避',1:'觀望',2:'可分批入手',3:'值得入手',4:'偏追高'}

# ---------- 建序列 ----------
d=json.load(open(DATA)); rows=d['rows']
ser={}; val=[]; HOR=20
for r in rows:
    if r.get('type')=='index': continue
    p=prep(r); c=p['c']; h=p['h']; l=p['l']; T=p['tarr']; N=len(c)
    days=[]
    for i in range(60,N):
        s=score_at(p,i); rs=p['rsi'][i]; s50=p['s50'][i] if p['s50'] else None
        s200=p['s200'][i] if p['s200'] else None
        atr=p['atr'][i]; d50=(c[i]/s50-1)*100 if s50 else None; atrp=(atr/c[i]*100) if atr else None
        hot=(rs is not None and rs>=75) or (d50 is not None and d50>=25) or (atrp is not None and atrp>=6)
        lab=label_of(s,hot)
        days.append(dict(i=i,date=T[i],score=s,lab=lab,rsi=rs,d50=d50,atrp=atrp,hot=hot,px=c[i],
                         fwd={k:(c[i+k]/c[i]-1)*100 for k in (5,10,20) if i+k<N},
                         mfe=(max(h[i+1:i+HOR+1])/c[i]-1)*100 if i+HOR<N else None,
                         mae=(min(l[i+1:i+HOR+1])/c[i]-1)*100 if i+HOR<N else None))
    ser[r['ticker']]=days
    if days and r.get('score') is not None:
        val.append(abs(days[-1]['score']-float(r['score'])))

mkt20={}; mkt5={}
for tk,days in ser.items():
    for x in days:
        if 20 in x['fwd']: mkt20.setdefault(x['date'],[]).append(x['fwd'][20])
        if 5 in x['fwd']: mkt5.setdefault(x['date'],[]).append(x['fwd'][5])
mkt20={k:sum(v)/len(v) for k,v in mkt20.items()}
mkt5={k:sum(v)/len(v) for k,v in mkt5.items()}

def stats(evs,k):
    v=[e[k] for e in evs if e.get(k) is not None]
    if not v: return None
    return dict(n=len(v),win=sum(1 for x in v if x>0)/len(v)*100,mean=sum(v)/len(v),med=st.median(v))
def ex(evs,k,mk):
    v=[e[k]-mk.get(e['date'],0) for e in evs if e.get(k) is not None and mk.get(e['date']) is not None]
    if not v: return None
    return dict(n=len(v),win=sum(1 for x in v if x>0)/len(v)*100,mean=sum(v)/len(v))

R={}
R['validate']=dict(mean_err=sum(val)/len(val), exact=sum(1 for v in val if v<0.5)/len(val)*100,
                   near3=sum(1 for v in val if v<=3)/len(val)*100, n=len(val))

# flat samples
samples=[]
for tk,days in ser.items():
    for x in days:
        if 20 not in x['fwd']: continue
        samples.append(dict(tk=tk,date=x['date'],i=x['i'],score=x['score'],lab=x['lab'],rsi=x['rsi'],
                            d50=x['d50'],atrp=x['atrp'],hot=x['hot'],px=x['px'],
                            r5=x['fwd'][5],r10=x['fwd'][10],r20=x['fwd'][20],mfe=x['mfe'],mae=x['mae'],
                            xr5=x['fwd'][5]-mkt5.get(x['date'],0), xr20=x['fwd'][20]-mkt20.get(x['date'],0)))
R['samples_n']=len(samples); R['dates']=len({x['date'] for x in samples})
R['span']=[min(x['date'] for x in samples), max(x['date'] for x in samples)]
R['baseline']={k:stats(samples,k) for k in ('r5','r10','r20')}
R['bands']={}
for l in (3,4,2,1,0):
    sub=[x for x in samples if x['lab']==l]
    R['bands'][NAME[l]]=dict(n=len(sub), r5=stats(sub,'r5'), r10=stats(sub,'r10'), r20=stats(sub,'r20'),
                             xr5=ex(sub,'xr5',{k:0 for k in mkt5}), xr20=ex(sub,'xr20',{k:0 for k in mkt20}),
                             mae=stats(sub,'mae'), mfe=stats(sub,'mfe'))

# ---------- 升級事件 ----------
events=[]
for tk,days in ser.items():
    for j in range(1,len(days)):
        a,b=days[j-1],days[j]
        if b['lab']==3 and a['lab']!=3 and 20 in b['fwd']:
            prev=[]
            for k in range(j-1,-1,-1):
                if days[k]['lab']==3: break
                prev.append(days[k]['lab'])
            events.append(dict(tk=tk,date=b['date'],i=b['i'],score=b['score'],atrp=b['atrp'],d50=b['d50'],
                               rsi=b['rsi'],px=b['px'],r5=b['fwd'][5],r10=b['fwd'][10],r20=b['fwd'][20],
                               mfe=b['mfe'],mae=b['mae'],came_from=prev[0] if prev else None,
                               below_days=len(prev),came_from_batch=(2 in prev),
                               xr20=b['fwd'][20]-mkt20.get(b['date'],0),
                               xr5=b['fwd'][5]-mkt5.get(b['date'],0)))
def dedupe(evs,gap=20):
    out=[]; last={}
    for e in sorted(evs,key=lambda x:x['i']):
        if e['tk'] in last and e['i']-last[e['tk']]<gap: continue
        out.append(e); last[e['tk']]=e['i']
    return out
D=dedupe(events)
R['events']=dict(raw=len(events),dedup=len(D),per_stock=len(events)/len(ser))
def blk(evs):
    return dict(n=len(evs), r5=stats(evs,'r5'), r10=stats(evs,'r10'), r20=stats(evs,'r20'),
                xr5=ex(evs,'xr5',{k:0 for k in mkt5}), xr20=ex(evs,'xr20',{k:0 for k in mkt20}),
                mae=stats(evs,'mae'), mfe=stats(evs,'mfe'))
R['ev_all']=blk(events); R['ev_dedup']=blk(D)
R['by_source']={NAME.get(s,'?'):blk([e for e in D if e['came_from']==s]) for s in (0,1,2,4)}
R['by_batch']={'經過可分批':blk([e for e in D if e['came_from_batch']]),
               '未經可分批':blk([e for e in D if not e['came_from_batch']])}
R['by_age']={f'{lo}-{hi}日':blk([e for e in D if lo<=e['below_days']<=hi]) for lo,hi in ((1,5),(6,15),(16,40),(41,300))}
R['by_filter']={'全部':blk(D),
                'ATR%<=4':blk([e for e in D if e['atrp'] and e['atrp']<=4]),
                '距MA50<=8%':blk([e for e in D if e['d50'] is not None and e['d50']<=8]),
                'ATR%<=4且距MA50<=8%':blk([e for e in D if e['atrp'] and e['atrp']<=4 and e['d50'] is not None and e['d50']<=8]),
                'RSI<70':blk([e for e in D if e['rsi'] and e['rsi']<70])}

# ---------- 可分批第一日 → 之後有冇升級 ----------
ramp=[];never=[]
for tk,days in ser.items():
    for j,x in enumerate(days):
        if x['lab']!=2: continue
        if j>0 and days[j-1]['lab']==2: continue
        up=None
        for k in range(j+1,min(j+21,len(days))):
            if days[k]['lab']==3: up=k; break
        if up is not None:
            ramp.append(dict(tk=tk,d0=x['date'],days_to_up=up-j,ret=(days[up]['px']/x['px']-1)*100,
                             atrp=x['atrp'],d50=x['d50']))
        elif j+20<len(days):
            never.append(dict(tk=tk,d0=x['date'],ret=(days[j+20]['px']/x['px']-1)*100,atrp=x['atrp'],d50=x['d50']))
R['ramp']=dict(total=len(ramp)+len(never), upgraded=len(ramp),
               pct=len(ramp)/(len(ramp)+len(never))*100 if (ramp or never) else None,
               days_to_up_med=st.median([r['days_to_up'] for r in ramp]) if ramp else None,
               gain_mean=st.mean([r['ret'] for r in ramp]) if ramp else None,
               never_mean=st.mean([r['ret'] for r in never]) if never else None,
               all_mean=st.mean([r['ret'] for r in ramp+never]) if (ramp or never) else None,
               never_n=len(never))


# ---------- 事件時間路徑 & 各持有期 ----------
HZ=(1,3,5,10,15,20)
path={h:[] for h in HZ}; path_ex={h:[] for h in HZ}
mkt={h:{} for h in HZ}
for tk,days in ser.items():
    for j,x in enumerate(days):
        for h in HZ:
            if j+h<len(days):
                mkt[h].setdefault(x['date'],[]).append((days[j+h]['px']/x['px']-1)*100)
for h in HZ: mkt[h]={k:sum(v)/len(v) for k,v in mkt[h].items()}
for e in D:
    tk=e['tk']; days=ser[tk]
    j=next(j for j,x in enumerate(days) if x['i']==e['i'])
    for h in HZ:
        if j+h<len(days):
            r=(days[j+h]['px']/days[j]['px']-1)*100
            path[h].append(r); path_ex[h].append(r-mkt[h].get(e['date'],0))
R['horizon']={}
for h in HZ:
    v=path[h]; ve=path_ex[h]
    R['horizon'][h]=dict(n=len(v), mean=sum(v)/len(v), med=st.median(v),
                         win=sum(1 for x in v if x>0)/len(v)*100,
                         ex_mean=sum(ve)/len(ve), ex_win=sum(1 for x in ve if x>0)/len(ve)*100)
# 逐日累積路徑（1..20）
cum={dd:[] for dd in range(1,21)}
for e in D:
    days=ser[e['tk']]; j=next(j for j,x in enumerate(days) if x['i']==e['i'])
    for dd in range(1,21):
        if j+dd<len(days): cum[dd].append((days[j+dd]['px']/days[j]['px']-1)*100)
R['path']={dd:dict(mean=sum(v)/len(v), med=st.median(v), pos=sum(1 for x in v if x>0)/len(v)*100) for dd,v in cum.items()}


# ---------- 止蝕期望值（值得入手樣本）----------
def stop_table(sub):
    out={}
    base=sum(x['r20'] for x in sub)/len(sub)
    for sl in (-4,-5,-6,-8,-10):
        p=sum(1 for x in sub if x['mae']<=sl)/len(sub)
        surv=[x['r20'] for x in sub if x['mae']>sl]
        e=p*sl+(1-p)*(sum(surv)/len(surv)) if surv else p*sl
        out[sl]=dict(p=p*100, exp=e, edge=e-base)
    tapping=dict(p_t10=sum(1 for x in sub if x['mfe']>=10)/len(sub)*100,
                 p_t8=sum(1 for x in sub if x['mfe']>=8)/len(sub)*100,
                 p_t5=sum(1 for x in sub if x['mfe']>=5)/len(sub)*100,
                 base=base)
    return dict(stops=out, target=tapping, n=len(sub))
W=[x for x in samples if x['lab']==3]
Ws=[x for x in W if x['atrp'] and x['atrp']<=4 and x['d50'] is not None and x['d50']<=8]
R['stops_all']=stop_table(W); R['stops_strict']=stop_table(Ws)

json.dump(R, open('/tmp/res.json','w'), ensure_ascii=False, indent=1)
print(json.dumps({k:v for k,v in R.items() if k in ('validate','samples_n','dates','span','baseline','events','ev_all','ev_dedup')}, ensure_ascii=False, indent=1))
