"""Layout in logical pixels. Break oversized lyric cues only between Pango lines."""
from motion import mix


def paginate(ends, limit):
    pages=[]
    start=last=0
    for end in ends:
        if end-start>limit and last>start:
            pages.append((start,last))
            start=last
        last=end
    pages.append((start,last))
    return pages


def positions(heights, focus, height):
    """Return top, scale, opacity, highlight for each row, including outside rows."""
    before,active,after=(heights.get(focus+i,0) for i in (-1,0,1))
    side=.84
    gap=6
    if active+side*(before+after)+2*gap>height:
        side=.80
        gap=3
    prev=side*before+gap if before else 0
    nxt=side*after+gap if after else 0
    room=height-active
    show_prev=prev+nxt<=room or (nxt>room and prev<=room)
    show_next=nxt<=room
    top=max(prev if show_prev else 0,min(room/2,room-(nxt if show_next else 0)))
    rows={focus:(top,1.,1.,1.)}
    for i,h in heights.items():
        if i<focus:
            y=top-gap-side*h if i==focus-1 else -side*h
            rows[i]=(y,side,float(show_prev and i==focus-1),0.)
        elif i>focus:
            y=top+active+gap if i==focus+1 else height
            rows[i]=(y,side,float(show_next and i==focus+1),0.)
    return rows


def frame(heights, slide, height):
    now=positions(heights,0,height)
    if not slide:return now
    neighbor=positions(heights,-1 if slide>0 else 1,height)
    return {i:tuple(mix(a,b,abs(slide)) for a,b in zip(row,neighbor[i]))
            for i,row in now.items()}
