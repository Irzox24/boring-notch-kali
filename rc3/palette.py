"""Pure artwork accent extraction, bounded cost and readable on black."""
import colorsys
from collections import defaultdict

DEFAULT = (.71, .76, .70)

def artwork_accent(pixels, width, height, stride, channels):
    """RGB(A) buffer from a decoded pixbuf. Samples at most about 1024 pixels."""
    if (width <= 0 or height <= 0 or channels not in (3, 4) or
            stride < width*channels or len(pixels) < (height-1)*stride+width*channels):
        return DEFAULT
    groups = defaultdict(lambda: [0., 0., 0., 0.])
    sx, sy = max(1, (width+31)//32), max(1, (height+31)//32)
    for y in range(sy//2, height, sy):
        for x in range(sx//2, width, sx):
            i=y*stride+x*channels
            if channels == 4 and pixels[i+3] < 160: continue
            r,g,b=(v/255. for v in pixels[i:i+3])
            h,s,v=colorsys.rgb_to_hsv(r,g,b)
            if s < .13 or v < .12: continue
            weight=(.2+s)*(.25+v)
            a=groups[int(h*12+.5)%12]
            a[0]+=weight;a[1]+=weight*r;a[2]+=weight*g;a[3]+=weight*b
    if not groups: return DEFAULT
    weight,r,g,b=max(groups.values(),key=lambda a:a[0])
    h,s,v=colorsys.rgb_to_hsv(r/weight,g/weight,b/weight)
    # Pastel range, with a brightness floor even for saturated blue artwork.
    return tuple(round(c,3) for c in colorsys.hsv_to_rgb(h,min(.44,max(.23,s*.58)),.92))


def transition_color(old, new, p):
    p=max(0.,min(1.,p))
    return tuple(a+(b-a)*p for a,b in zip(old,new))
