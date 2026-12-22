#!/usr/bin/env python3
"""Draws the Manic Miner app icon: Willy (willy_icon_cutout.png) on a thin brick ledge in a cavern, with faint
Central Cavern details behind him.

    python3 reference/generate_app_icon.py

Writes assets/AppIcon.png and assets/AppIcon.icns. Needs Pillow, numpy, scipy, sips, iconutil and the shared
~/Developer/BBCGameKit/Tools/reframe_icon.swift, which puts the picture in the standard icon shape.
"""
import subprocess,tempfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from scipy import ndimage
HERE=Path(__file__).resolve().parent;ASSETS=HERE.parent/'assets';N=1024
yy,xx=np.mgrid[0:N,0:N].astype(float);rng=np.random.default_rng(1983)
def cloud(seed,ks=(4,8,16,32,64)):
    r=np.random.default_rng(seed);o=np.zeros((N,N))
    for k in ks:o+=np.asarray(Image.fromarray(r.random((k+1,k+1)).astype('float32')).resize((N,N),Image.BICUBIC))/k**.7
    return (o-o.min())/(o.max()-o.min())
def shade(im,mask,col,seed,amt=.5,rim=(0,0,0),up=False):
    """A rock layer: textured colour with a soft lit edge."""
    m=np.asarray(mask,float)/255;t=cloud(seed)[...,None];h=ndimage.gaussian_filter(m,7);gx=ndimage.sobel(h,1);gy=ndimage.sobel(h,0)
    l=np.clip((-gx*.5+gy*(1 if up else .6))*2.2,0,1)[...,None]
    c=np.array(col)*(1-amt/2+amt*t)+np.array(rim)*l;im[:]=im*(1-m[...,None])+c*m[...,None]
def spikes(top,seed,n,lo,hi,base,wid):
    r=np.random.default_rng(seed);S=2;im=Image.new('L',(N*S,N*S),0);d=ImageDraw.Draw(im)
    edge=[base+(14*np.sin(x/57+seed)+9*np.sin(x/23+2*seed)) for x in range(0,N+8,8)]
    pts=[(x*8*S,(e if top else N-e)*S) for x,e in enumerate(edge)];d.polygon([(0,0 if top else N*S)]+pts+[(N*S,0 if top else N*S)],fill=255)
    for i in range(n):
        x=60+(i+r.uniform(.1,.9))*(N-120)/n;h=r.uniform(lo,hi);w=r.uniform(*wid);L=[];R=[]
        for t in np.linspace(0,1,14):
            ww=w*(1-t)**1.6+1.5;y=base-14+t*h;y=y if top else N-y;L.append(((x-ww)*S,y*S));R.append(((x+ww+3*np.sin(t*5))*S,y*S))
        d.polygon(L+R[::-1],fill=255)
    return im.resize((N,N),Image.LANCZOS)
FLOOR=812
rad=np.clip(1-np.hypot(xx-560,yy-440)/620,0,1)[...,None]**1.3
im=np.array((24,30,62.))*(1-rad)+np.array((78,102,164.))*rad;im*=(.86+.28*cloud(3))[...,None]
shade(im,spikes(True,4,9,60,190,175,(16,34)),(50,62,112),11,.5,(46,58,90));shade(im,spikes(False,6,7,40,130,215,(22,46)),(46,56,104),12,.5,(46,58,90),True)
shade(im,spikes(True,8,7,70,150,132,(18,36)),(30,37,74),13,.6,(44,54,86));shade(im,spikes(False,9,6,30,100,165,(26,50)),(28,34,68),14,.6,(40,50,80),True)
cv=Image.fromarray(np.clip(im,0,255).astype('uint8')).convert('RGBA')
def ledge(d,x0,x1,y,h,bw,c,dim=1.0,drip=0,seed=1):
    r=np.random.default_rng(seed);k=lambda *q:tuple(int(v*dim) for v in q)+(255,);d.rectangle((x0,y,x1,y+h),fill=k(44,8,10));x=x0-bw*.4
    if drip:
        for i in range(int((x1-x0)/16)):
            q=x0+i*16+r.uniform(0,8);l=r.uniform(4,drip);d.polygon([(q-9,y+h-2),(q+9,y+h-2),(q+r.uniform(-3,3),y+h+l)],fill=k(120,14,18))
    while x<x1:
        a,b=max(x0,x+3),min(x1,x+bw-3)
        if b>a:
            d.rectangle((a,y+3,b,y+h-3),fill=k(*c));b2=max(2,h//9);d.rectangle((a,y+3,b,y+3+b2),fill=k(252,96,84));d.rectangle((a,y+h-3-b2,b,y+h-3),fill=k(122,14,16))
        x+=bw
S=2;ov=Image.new('RGBA',(N*S,N*S));big=ImageDraw.Draw(ov)
# the Central Cavern beyond: ledges, a key, a spiky plant and the portal
ledge(big,100*S,300*S,330*S,22*S,58*S,(150,34,46),.72,26,2);ledge(big,664*S,930*S,410*S,22*S,58*S,(150,34,46),.72,26,3);ledge(big,100*S,262*S,590*S,22*S,58*S,(150,34,46),.72,26,4)
k=(214,132,206,255);x,y=842,352;big.ellipse([(x-20)*S,(y-20)*S,(x+20)*S,(y+20)*S],outline=k,width=9*S);big.line([((x-16)*S,(y+14)*S),((x-62)*S,(y+44)*S)],fill=k,width=9*S);big.line([((x-46)*S,(y+34)*S),((x-38)*S,(y+48)*S)],fill=k,width=8*S);big.line([((x-58)*S,(y+42)*S),((x-50)*S,(y+56)*S)],fill=k,width=8*S)
for px,py,q in ((196,328,1),(174,588,.85)):
    for a in np.linspace(-1.45,1.45,11): l=(54 if abs(a)<.9 else 40)*q;big.line([(px*S,py*S),((px+np.sin(a)*l)*S,(py-np.cos(a)*l)*S)],fill=(58,150,84,255),width=int(7*q*S))
big.rectangle([742*S,(FLOOR-150)*S,892*S,FLOOR*S],fill=(150,138,70,255));big.rectangle([756*S,(FLOOR-136)*S,878*S,(FLOOR-12)*S],fill=(40,36,40,255))
for i in range(1,5): big.rectangle([(756+i*24.4-4)*S,(FLOOR-136)*S,(756+i*24.4+4)*S,(FLOOR-12)*S],fill=(176,162,84,255));big.rectangle([756*S,(FLOOR-136+i*24.8-4)*S,878*S,(FLOOR-136+i*24.8+4)*S],fill=(176,162,84,255))
o=ov.resize((N,N),Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.2));al=np.asarray(o.getchannel('A'),float)*.72;o.putalpha(Image.fromarray(al.astype('uint8')));cv.alpha_composite(o)
W=Image.open(HERE/'willy_icon_cutout.png');h=640;W=W.resize((round(W.width*h/W.height),h),Image.LANCZOS)
px=306;py=FLOOR-h+5
lx,ly=px+W.width*.60,py+h*.050
dx,dy=xx-lx,yy-ly;an=np.arctan2(dy,dx);cone=np.clip(1-(np.abs(an-.04)/.30)**1.7,0,1)*(dx>-4);r=np.hypot(dx,dy);b=np.clip(cone**1.3*np.exp(-r/430)*150+np.clip(1-r/60,0,1)**2*120,0,215)
beam=Image.fromarray(np.dstack([np.full_like(b,255),np.full_like(b,240),np.full_like(b,200),b]).astype('uint8'),'RGBA').filter(ImageFilter.GaussianBlur(3));cv.alpha_composite(beam)
g=Image.new('RGBA',(N*S,N*S));d=ImageDraw.Draw(g)
ledge(d,0,N*S,FLOOR*S,42*S,112*S,(208,32,32),1,34,5)
sh=Image.new('RGBA',(N,N));ImageDraw.Draw(sh).ellipse((px+4,FLOOR-9,px+W.width-10,FLOOR+17),fill=(0,0,0,170))
cv.alpha_composite(g.resize((N,N),Image.LANCZOS));cv.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)));cv.alpha_composite(W,(px,py))
with tempfile.TemporaryDirectory() as t:
    t=Path(t);cv.convert('RGB').crop((100,100,924,924)).save(t/'art.png');png=ASSETS/'AppIcon.png'
    subprocess.run(['swift',str(Path.home()/'Developer/BBCGameKit/Tools/reframe_icon.swift'),str(t/'art.png'),str(png)],check=True)
    (t/'AppIcon.iconset').mkdir()
    for s in (16,32,128,256,512):
        for k,x in ((1,''),(2,'@2x')): subprocess.run(['sips','-s','format','png','-z',str(s*k),str(s*k),str(png),'--out',str(t/f'AppIcon.iconset/icon_{s}x{s}{x}.png')],check=True,stdout=subprocess.DEVNULL)
    subprocess.run(['iconutil','-c','icns',str(t/'AppIcon.iconset'),'-o',str(ASSETS/'AppIcon.icns')],check=True)
