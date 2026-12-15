"""Original schematic fixtures. No fault labels or industrial data."""
import io
import math
import numpy as np
from PIL import Image, ImageDraw

SCOPE = "synthetic-flange-v1"


def png(im):
    buf = io.BytesIO()
    im.save(buf,format="PNG")
    return buf.getvalue()


def render(seed):
    rng = np.random.default_rng(seed)
    bg = int(rng.integers(42,140))
    im = Image.new("RGB",(320,320),(bg,bg+5,bg+9))
    d = ImageDraw.Draw(im)
    x,y = rng.integers(136,185,2)
    radius = int(rng.integers(93,132))
    def disc(cx,cy,r,fill):
        d.ellipse((int(cx-r),int(cy-r),int(cx+r),int(cy+r)),fill=fill,outline="#283341",width=2)
    disc(x+8,y+9,radius,"#323a40")
    disc(x,y,radius,"#b6bdc3")
    disc(x,y,radius*.59,"#88939a")
    disc(x,y,radius*rng.uniform(.23,.5),(bg,bg+5,bg+9))
    n = int(rng.integers(4,11))
    angle = rng.random()
    for j in range(n):
        a = angle + 2*math.pi*j/n
        disc(x+radius*.79*math.cos(a),y+radius*.79*math.sin(a),radius*.09,"#25323c")
    return png(im)
