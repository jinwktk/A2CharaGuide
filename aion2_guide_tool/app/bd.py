import json,heapq,collections
COST={'Common':1,'Rare':2,'Legend':3,'Unique':4,'None':0}
BN={1:'ネザカン',2:'ジケル',3:'バイゼル',4:'トリニエル',5:'アリエル',6:'アスフェル',7:'マルクタン'}
def load(k,b):
    with open(f'{k}_b{b}.json',encoding='utf-8') as f:
        d=json.load(f)
    N={(n['row'],n['col']):n for n in d['nodeList'] if n['type']!='None'}
    return N
def nb(p,N):
    r,c=p
    for q in((r-1,c),(r+1,c),(r,c-1),(r,c+1)):
        if q in N: yield q
def opened(N):
    return {p for p,n in N.items() if n['open'] or n['type']=='Start'}
def dist_from(N,src):
    D={p:0 for p in src};prev={};h=[(0,p) for p in src]
    while h:
        d,p=heapq.heappop(h)
        if d>D.get(p,1e9):continue
        for q in nb(p,N):
            if q in src: continue
            nd=d+COST[N[q]['grade']]
            if nd<D.get(q,1e9): D[q]=nd;prev[q]=p;heapq.heappush(h,(nd,q))
    return D,prev
def path(prev,src,q):
    out=[]
    while q not in src: out.append(q);q=prev[q]
    return out[::-1]
def connected(N,S):
    st=[p for p in S if N[p]['type']=='Start']; seen=set(st)
    while st:
        p=st.pop()
        for q in nb(p,N):
            if q in S and q not in seen: seen.add(q);st.append(q)
    return seen==set(S)
def eff(n): return ';'.join(e['desc'] for e in n['effectList'])
