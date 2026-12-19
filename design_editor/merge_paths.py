"""Weld selected open contours into one unbranched editable path."""
from math import hypot


def merge_paths(parts, manual=None):
    if len(parts)<(1 if manual else 2) or any(p['closed'] or len(p['commands'])<2 for p in parts):
        return {'error':'Select at least two open paths. Trim closed outlines first.'}
    ends=[tuple(p['commands'][0][1:]) if side==0 else tuple(p['commands'][-1][-2:])
          for p in parts for side in (0,1)]
    links={}
    if manual:
        first,last=manual
        if first==last or min(first,last)<0 or max(first,last)>=len(ends):
            return {'error':'Choose two different open endpoints.'}
        if first//2==last//2:
            commands=parts[first//2]['commands']
            if len(commands)<3 or (len(commands)==3 and not any(cmd[0]=='C' for cmd in commands)):
                return {'error':'This outline needs another node or a curve before it can close.'}
        links={first:last,last:first}
    else:
        for i,a in enumerate(ends):
            hits=[]
            for j,b in enumerate(ends):
                if i//2==j//2: continue
                tolerance=max(.35,min(8,(parts[i//2]['stroke']+parts[j//2]['stroke'])/2+.30))
                d=hypot(a[0]-b[0],a[1]-b[1])
                if d<=tolerance:
                    hits.append((d,j))
            hits.sort()
            if hits:
                if len(hits)>1 and hits[1][0]-hits[0][0]<.15:
                    return {'error':'Several endpoints meet at one spot. Merge an unbranched outline.'}
                links[i]=hits[0][1]
    if any(links.get(j)!=i for i,j in links.items()):
        return {'error':'Endpoints have ambiguous matches. Merge an unbranched outline.'}
    free=[i for i in range(len(ends)) if i not in links]
    if len(free) not in (0,2):
        return {'error':'The selected paths do not meet end to end.'}
    closed=not free
    start=0 if closed else free[0]
    cursor=start
    seen=set()
    result=[]

    def join(i):
        a=ends[i]
        if i not in links:return a
        if manual:return ends[manual[1]]
        b=ends[links[i]]
        return ((a[0]+b[0])/2,(a[1]+b[1])/2)

    while cursor//2 not in seen:
        idx,reverse=divmod(cursor,2)
        seen.add(idx)
        commands=parts[idx]['commands']
        segments=[]
        for a,b in zip(commands,commands[1:]):
            segments.append([tuple(a[-2:]),*([tuple(b[1:3]),tuple(b[3:5])] if b[0]=='C' else []),tuple(b[-2:])])
        if reverse:segments=[list(reversed(s)) for s in reversed(segments)]
        for segment,k,endpoint in ((segments[0],0,join(cursor)),(segments[-1],-1,join(cursor^1))):
            old=segment[k]
            if len(segment)==4:
                c=1 if k==0 else -2
                segment[c]=tuple(x+y-z for x,y,z in zip(segment[c],endpoint,old))
            segment[k]=endpoint
        if not result:result.append(['M',*segments[0][0]])
        for s in segments:
            result.append(['C' if len(s)==4 else 'L',*(v for xy in s[1:] for v in xy)])
        if cursor^1 not in links:break
        cursor=links[cursor^1]
    if len(seen)!=len(parts) or (closed and cursor!=start):
        return {'error':'Select the paths of one connected outline, not separate shapes.'}
    return {'commands':result,'closed':closed}
