import json,heapq,collections
from decimal import Decimal, InvalidOperation
COST={'Common':1,'Rare':2,'Legend':3,'Unique':4,'None':0}
BN={1:'ネザカン',2:'ジケル',3:'バイゼル',4:'トリニエル',5:'アリエル',6:'アスフェル',7:'マルクタン'}
def detail(k, b):
    with open(f'{k}_b{b}.json', encoding='utf-8') as f:
        return json.load(f)


def load(k, b):
    return grid(detail(k, b))


def grid(data):
    return {(n['row'], n['col']): n for n in data['nodeList'] if n['type'] != 'None'}


def verified_special_detail(data, summary):
    """一覧の更新が遅れた時だけ、詳細の取得位置と集計済み効果を独立に照合する。"""
    count = summary.get('openNodeCount')
    if (summary.get('open') != 1 or summary.get('totalNodeCount') != 152
            or type(count) is not int or not 0 <= count <= 152):
        return False

    def totals(effects):
        result = collections.Counter()
        for entry in effects:
            name, _, amount = entry['desc'].rpartition(' +')
            if not name:
                raise ValueError
            result[name, amount.endswith('%')] += Decimal(amount.rstrip('%'))
        return result

    try:
        nodes = grid(data)
        current = opened(nodes)
        if (len(nodes) != 153 or len(current) <= 1 or nodes[8, 8]['type'] != 'Start'
                or not connected(nodes, current)
                or any(n['boardId'] != summary['id'] or n['open'] not in (0, 1)
                       or n['type'] == 'None' and n['open'] for n in data['nodeList'])):
            return False
        active = [nodes[q]['effectList'] for q in current if q != (8, 8)]
        return (all(active) and bool(data['openStatEffectList'])
                and totals(e for items in active for e in items) == totals(data['openStatEffectList']))
    except (KeyError, TypeError, ValueError, AttributeError, InvalidOperation):
        return False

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
