"""Native 60 x 80 pixel illustrations and tear animations for the second card set."""
import math
import os
from pathlib import Path
import random

os.environ['SDL_VIDEODRIVER'] = os.environ['SDL_AUDIODRIVER'] = 'dummy'
import pygame as pg
pg.init()
ROOT = Path(__file__).resolve().parents[1] / 'assets'
I,N,E,M,W,C,G,V,R,B,H,D,J,Z,O = [tuple(pg.Color('#'+x)) for x in
    '0c1121 162033 3b4f65 89a2b3 dfe9ea 53cdc1 ebbd63 a384d0 dc6880 4195cc b3f4da 256171 714364 78be63 a6683e'.split()]
clear = (0,0,0,0)


def canvas(w=60,h=80):
    return pg.Surface((w,h),pg.SRCALPHA)


def box(c,x,y,w,h,t=0):
    pg.draw.rect(s,c,(x,y,w,h),t)


def dot(c,x,y,r,t=0):
    pg.draw.circle(s,c,(x,y),r,t)


def path(c,w,*pts):
    pg.draw.lines(s,c,False,pts,w)


def poly(c,*pts):
    pg.draw.polygon(s,c,pts)


def label(txt,y,c=W,size=14,x=30):
    font = pg.font.Font(ROOT/'lang/TDATextCondensed.ttf',size)
    image = font.render(txt,False,c)
    s.blit(image,image.get_rect(center=(x,y)))


def star(x,y,c=W,r=2):
    box(c,x-r,y,r*2+1,1)
    box(c,x,y-r,1,2*r+1)


def orb(x,y,r,c=C):
    dot(I,x,y,r+1)
    dot(E,x,y,r)
    dot(c,x-1,y-1,r-1)
    dot(W,x-r//3,y-r//3,max(1,r//4))


def coin(x,y,r=8):
    dot(I,x,y,r+1)
    dot(O,x,y,r)
    dot(G,x-1,y-1,r-1)
    dot(W,x-3,y-4,2)
    if r>=7:
        label('$',y-1,I,12,x-1)


def dial(x,y,r,accent):
    for radius,c in [(r+2,I),(r,M),(r-2,E),(r-4,N),(r-6,I)]:
        dot(c,x,y,radius)
    for i in range(13):
        a = 2.45+i*.38
        path(R if i>=10 else accent,2,*[(x+round(math.cos(a)*d),y+round(math.sin(a)*d)) for d in (r-9,r-6)])


def ray(x,y,length,n,c):
    pts=[]
    for i in range(2*n):
        a = i*math.pi/n
        radius = length if i%2 else length*.43
        pts.append((x+int(radius*math.sin(a)),y+int(radius*math.cos(a))))
    poly(c,*pts)


def frame(a,i):
    b = {G:O,C:D,V:J,R:J,B:D,Z:D}[a]
    poly(I,(1,4),(5,0),(54,0),(59,4),(59,75),(54,79),(5,79),(1,75))
    box(a,2,3,56,74,2)
    box(a,4,1,52,78,2)
    box(b,5,5,50,70,1)
    box(N,7,7,46,66)
    rng = random.Random(i)
    for j in range(100):
        x,y = rng.randrange(7,53),rng.randrange(7,73)
        box(E if j%4 else b,x,y,1,1)
    for x in (4,52):
        for y in (4,72):
            box(I,x-1,y-1,6,6)
            box(a,x,y,4,4)
            box(W,x,y,2,1)
    for x,y in [(11,14),(44,66),(16,61),(47,25)]:
        star(x,y,a if x%2 else W)
    box(W,7,2,21,1)
    for j in range(3):
        box(a,24+j*5,72,3,2)


def paper(c=H):
    box(I,8,7,46,67)
    box(c,7,6,45,65)
    for x in range(8,51,5):
        poly(clear,(x,70),(x+2,67),(x+4,70))
    for j in range(8):
        box(E,11,53+j%2*4+j//4*5,3+(j*7)%34,1)
    for x in range(12,48,3):
        box(N,x,61,1+x%2,5)


def bolt(x,y,c):
    poly(c,(x+3,y-16),(x-10,y+3),(x-1,y+3),(x-4,y+16),(x+11,y-3),(x+2,y-3))


def icon(k):
    if k=='plus':
        box(M,22,17,16,11,4)
        poly(I,(16,24),(44,24),(54,58),(6,58))
        poly(E,(17,25),(43,25),(50,55),(10,55))
        poly(M,(17,25),(24,25),(17,55),(10,55))
        box(W,18,26,23,2)
        label('+25',42,G,20)
        box(I,11,56,38,3)
    elif k=='speed':
        dial(30,40,22,C)
        poly(R,(26,40),(47,27),(32,44))
        dot(W,30,40,3)
        label('750',51,G,10)
        for j in range(3):
            path(C,1,(7,54+j*3),(17+j*4,54+j*3))
    elif k=='turtle':
        for y in (54,58,63):
            box(D,9,y,41,2)
        for x in (17,35):
            box(Z,x,46,7,10)
            box(H,x+3,53,6,3)
        dot(Z,45,39,8)
        box(H,41,41,12,4)
        dot(I,48,36,2)
        box(W,48,35,1,1)
        dot(I,26,44,18)
        dot(D,26,44,16)
        for x,y in [(16,40),(26,35),(36,40)]:
            poly(Z,(x-5,y),(x,y-6),(x+4,y-2),(x+3,y+5),(x-4,y+5))
        box(N,7,48,37,5)
        box(G,9,45,34,4)
        box(H,12,45,28,2)
        path(C,1,(12,25),(19,23),(24,21))
    elif k=='opener':
        for j in range(5):
            for m in range(2):
                box(W if (j+m)%2 else I,11+8*j,15+8*m,8,8)
        orb(30,45,18,G)
        dot(W,30,45,11)
        label('1',45,I,21)
    elif k=='hang':
        for i in range(18):
            x = 9+int(i*2.5)
            y = int(20+.072*(x-30)**2)
            dot(G,x,y,1)
        orb(38,25,7)
        for x in (7,39):
            box(M,x,55,14,4)
            box(E,x,59,14,3)
        path(C,2,(19,50),(24,45),(19,40))
        path(C,2,(41,50),(36,45),(41,40))
        label('s',46,W,12)
    elif k=='helium':
        path(M,1,(29,35),(29,44),(33,52),(27,60),(34,69))
        for x,y,c in [(18,33,C),(40,32,V),(29,23,R)]:
            poly(c,(x-8,y+5),(x,y+16),(x+8,y+5))
            dot(c,x,y,11)
            dot(W,x-4,y-4,3)
            box(G,x-2,y+15,4,2)
        path(W,2,(42,55),(46,50),(50,55))
        box(W,46,51,2,12)
    elif k=='recoil':
        poly(G,(39,13),(45,32),(39,29),(25,48),(21,43),(34,25),(28,24))
        ray(21,46,13,9,W)
        path(I,13,(14,58),(46,47))
        path(M,9,(14,56),(46,45))
        path(C,4,(14,55),(46,44))
        dot(I,15,56,3)
        orb(22,39,8)
    elif k=='pockets':
        box(B,7,21,46,40)
        box(E,7,23,46,5)
        box(G,24,21,12,8,2)
        for x in (8,34):
            poly(M,(x,31),(x+17,31),(x+17,48),(x+9,56),(x,49))
            poly(W,(x,32),(x+14,32),(x+15,45),(x+9,53),(x,48))
            box(E,x+3,36,10,2)
        path(G,1,(30,33),(30,51),(26,60))
    elif k in ('bang','blast'):
        if k=='bang':
            for n,c in [(26,R),(20,G),(13,W)]:
                ray(30,40,n,11,c)
            label('7',40,I,18)
        else:
            for n,c in [(22,R),(15,G),(8,W)]:
                dot(c,30,40,n,2)
            box(W,6,39,48,2)
            box(W,29,17,2,47)
            ray(30,40,12,7,G)
            dot(W,30,40,4)
    elif k=='tips':
        box(D,12,30,36,31)
        box(C,12,30,36,31,2)
        for x,y in [(19,52),(30,52),(40,51),(25,43)]:
            coin(x,y,6)
        box(M,10,26,40,6)
        box(W,14,27,29,1)
        box(I,20,28,20,2)
        box(H,15,33,2,18)
        coin(33,17)
    elif k=='discount':
        poly(R,(2,32),(16,17),(56,17),(56,49),(16,49))
        path(W,1,(17,20),(53,20),(53,46),(17,46))
        dot(I,11,32,4)
        path(G,2,(11,32),(3,39),(3,54),(13,65))
        label('-20%',33,W,18,33)
    elif k in ('rebate','credit'):
        box(I,2,21,56,38)
        box(C if k=='rebate' else V,2,20,55,36)
        box(N,2,25,55,6)
        box(G,7,35,11,9)
        box(O,7,39,11,1)
        for i in range(4):
            box(W,7+11*i,49,8,2)
        if k=='rebate':
            coin(42,40,9)
            path(W,2,(39,45),(26,45),(26,35),(35,35))
            poly(W,(31,31),(37,35),(31,39))
        else:
            label('-300',39,I,13,36)
    elif k=='dividends':
        for i in range(3):
            for j in range(2+i*2):
                box(O,9+i*14,55-4*j,12,4)
                box(G,9+i*14,54-4*j,12,2)
        path(C,3,(10,42),(21,31),(28,35),(46,16))
        poly(H,(36,15),(49,13),(47,27))
    elif k=='inflation':
        for j,c in enumerate([E,D,C]):
            x,y = 8+4*j,33-6*j
            box(I,x-1,y-1,36,24)
            box(c,x,y,34,22)
            box(N,x+2,y+2,30,18,1)
            label('$',y+11,W,18,x+17)
        poly(R,(14,62),(41,45),(38,41),(52,40),(48,55),(45,50),(22,66))
    elif k in ('commission','audit','insurance','print'):
        paper(W if k!='insurance' else H)
        box(N,11,11,37,10)
        label({'commission':'FEE','audit':'TAX','insurance':'POLICY','print':'TERMS'}[k],16,W,11)
        for y in range(25,51,4):
            box(M,11,y,34 if y%3 else 19,1)
        if k=='print':
            path(I,5,(34,44),(48,57))
            dot(I,26,37,13)
            dot(C,26,37,10)
            label('x2',37,I,14,26)
        elif k=='insurance':
            poly(D,(17,28),(29,23),(42,28),(41,44),(29,55),(18,44))
            path(W,3,(22,37),(28,43),(37,32))
        elif k=='audit':
            dot(R,30,38,14,3)
            path(R,4,(23,31),(37,45))
            path(R,4,(23,45),(37,31))
        else:
            coin(21,34,9)
            coin(37,44,9)
    elif k=='bankrupt':
        poly(M,(7,27),(30,14),(53,27))
        for x in (11,22,33,44):
            box(W,x,29,5,23)
        box(M,7,53,46,6)
        path(R,4,(7,26),(25,41),(31,33),(47,56))
        poly(R,(35,57),(51,61),(50,45))
    elif k=='iron':
        path(M,2,(47,21),(56,15),(54,7),(41,6),(40,12))
        path(I,11,(45,20),(27,43))
        path(B,8,(45,20),(27,43))
        path(H,2,(42,19),(26,40))
        path(M,5,(25,46),(15,57))
        path(G,2,(15,57),(10,62))
        path(C,2,(6,65),(32,65),(40,57),(53,57))
        star(10,62,W,4)
    elif k=='streaker':
        for i in range(9):
            c = C if i<5 else G if i<7 else R
            box(c,10+i*5,56-i*5,4,6+i*5)
        path(W,2,(8,43),(18,43),(23,33),(28,49),(34,22),(39,43),(53,43))
    elif k=='box':
        poly(G,(5,29),(19,18),(54,18),(42,29))
        poly(O,(42,29),(54,18),(54,48),(42,60))
        box(R,5,29,37,31)
        for x in (9,35):
            box(N,x,29,4,31)
            box(W,x,38,4,5)
        label('REC',44,W,12,24)
        dot(W,24,34,2)
    elif k=='net':
        for x,n in [(12,3),(30,4),(48,2)]:
            if x<48:
                m=4 if x==12 else 2
                for i in range(n):
                    for j in range(m):
                        path(D,1,(x,40+(2*i-n+1)*7),(x+18,40+(2*j-m+1)*7))
        for x,n,c in [(12,3,V),(30,4,C),(48,2,G)]:
            for j in range(n):
                orb(x,40+(2*j-n+1)*7,4,c)
    elif k=='trojan':
        poly(O,(9,48),(13,33),(33,33),(31,16),(40,10),(50,23),(46,28),(40,25),(45,48))
        for y in (35,41,47):
            box(G,13,y,30,4)
        box(I,20,34,12,15)
        label('+',42,R,16,26)
        dot(R,39,17,2)
        for x in (16,39):
            dot(M,x,56,6)
            dot(I,x,56,3)
    elif k=='film':
        box(I,5,9,45,61)
        box(M,5,9,45,61,1)
        for y in range(12,68,6):
            for x in (8,44):
                box(clear,x,y,3,4)
        for y in (12,31,50):
            box(V,14,y,27,17)
            orb(20+(y//19)*7,y+7,5)
            path(I,2,(17,y+14),(35,y+11))
        box(G,46,39,9,26)
        box(E,44,35,13,5)
        box(E,44,64,13,4)
    elif k=='watch':
        box(G,25,12,10,10)
        path(M,5,(41,25),(48,19))
        dial(30,42,21,G)
        path(R,2,(30,30),(30,43),(42,39))
        dot(W,30,42,3)
    elif k=='dorm':
        for j,c in enumerate([G,V,C]):
            x,y = 9+j*14,24-6*(j%2)
            box(E,x,y,13,60-y)
            box(M,x,y,13,2)
            for i in range(4):
                box(c,x+2,y+5+i*7,4,4)
                box(I if i%2 else W,x+8,y+5+i*7,3,4)
            box(I,x+4,52,5,8)
    elif k=='tee':
        for x in (12,30,48):
            box(M,x-5,20,10,16)
            box(C,x-6,29,12,7)
            path(E,7,(x,36),(30,46))
        box(C,22,41,16,16)
        box(I,25,45,10,7)
        path(M,4,(30,57),(30,65))
    elif k=='amp':
        box(M,6,17,48,46)
        box(I,8,20,44,41)
        box(R,9,21,42,7)
        for x in range(14,50,7):
            dot(G,x,24,2)
        for n,c in [(15,E),(12,N),(10,M),(8,E),(5,I),(3,W)]:
            dot(c,30,44,n)
    elif k=='override':
        box(M,17,16,26,21,5)
        box(N,37,24,9,12)
        box(R,11,33,38,26)
        for x in range(15,48,8):
            path(G,4,(x,35),(x-4,42))
        bolt(30,47,I)
    elif k=='salvage':
        path(M,3,(29,8),(29,27))
        path(G,4,(29,28),(16,34),(12,44),(18,48))
        path(G,4,(29,28),(42,34),(46,44),(40,48))
        orb(30,45,11)
        box(E,11,59,38,5)
        box(C,13,58,34,2)
    elif k=='metal':
        poly(R,(8,66),(12,34),(21,43),(30,31),(47,50),(35,50),(26,65),(24,55))
        path(M,6,(21,48),(45,18))
        path(I,2,(21,48),(45,18))
        for i in range(6):
            path(W,1,(23+i*3,40-i*4),(27+i*3,44-i*4))
        path(G,7,(44,20),(50,11))
        path(W,3,(17,51),(23,56))
        bolt(13,22,G)
    elif k=='oil':
        poly(C,(30,13),(13,42),(47,42))
        dot(C,30,44,17)
        dot(D,30,46,15)
        dot(C,29,43,14)
        path(W,3,(27,28),(20,41),(20,46))
        dot(W,23,50,2)
    elif k=='rubber':
        for y in (50,42,34):
            pg.draw.ellipse(s,I,(7,y,46,16))
            pg.draw.ellipse(s,M,(7,y,46,16),2)
            pg.draw.ellipse(s,E,(10,y+2,40,11),3)
        path(C,2,(11,16),(29,36),(43,16))
        orb(42,19,7,G)
    elif k=='draft':
        for x,y,c in [(8,29,C),(15,39,W),(9,49,B)]:
            path(c,2,(x,y),(42,y),(47,y-4),(44,y-8),(39,y-8))
        orb(19,40,9)
        poly(G,(35,61),(47,53),(41,63))
    elif k=='gyro':
        for angle,c in [(45,V),(110,G),(0,C)]:
            ring=canvas(46,20)
            pg.draw.ellipse(ring,c,ring.get_rect(),2)
            ring=pg.transform.rotate(ring,angle)
            s.blit(ring,ring.get_rect(center=(30,40)))
        orb(30,40,9)
    elif k=='freeze':
        for j in range(6):
            a=math.pi*j/3
            def point(d,t):
                return (30+round(d*math.sin(a)+t*math.cos(a)),40+round(d*math.cos(a)-t*math.sin(a)))
            path(C,3,point(0,0),point(24,0))
            path(W,2,point(20,-6),point(14,0),point(20,6))
        dot(I,30,40,11)
        for x in (24,32):
            box(H,x,34,4,12)
    elif k=='rewind_time':
        box(M,3,24,54,34)
        box(N,5,26,50,30)
        box(V,6,27,48,20)
        for x in (17,42):
            dot(I,x,37,8)
            dot(M,x,37,4)
        for x in (29,35):
            poly(W,(x,32),(x,42),(x-6,37))
        box(E,13,49,34,6)
    elif k=='rust':
        ray(30,40,23,12,O)
        dot(R,30,40,16)
        dot(O,30,40,13)
        dot(I,30,40,8)
        for x,y in [(15,32),(38,48),(29,26),(22,49),(39,34)]:
            box(G,x,y,3,2)
            box(J,x,y+2,2,3)
    elif k=='warming':
        ray(22,31,17,10,R)
        dot(G,22,31,10)
        dot(B,30,51,15)
        poly(Z,(16,49),(23,39),(33,44),(29,54),(22,54))
        poly(Z,(39,43),(42,55),(36,59),(31,48))
        box(W,39,14,6,37)
        dot(W,42,52,6)
        dot(R,42,52,4)
        box(R,41,20,2,32)
    elif k=='cooling':
        box(E,6,16,48,48)
        box(M,6,16,48,48,2)
        dot(I,30,40,21)
        for i in range(5):
            a=i*math.tau/5
            poly(C,*[(30+int(r*math.sin(a+b)),40+int(r*math.cos(a+b)))
                     for r,b in [(4,0),(18,.2),(19,.7),(13,.9),(5,.5)]])
        dot(M,30,40,6)
        dot(W,29,39,3)
        for x in (11,49):
            for y in (21,59):
                dot(I,x,y,2)
    elif k=='fuse':
        box(D,8,31,44,16)
        path(G,2,(10,39),(21,39),(27,34),(32,44),(38,39),(50,39))
        box(H,10,32,40,2)
        for x in (4,45):
            box(E,x,28,11,22)
            box(M,x,29,11,14)
            box(W,x,31,11,4)
        star(29,23,G,5)
    elif k=='backup':
        for x in (14,34):
            box(M,x+4,15,8,7)
            box(E,x,20,17,41)
            box(G,x,22,17,11)
            box(C,x,35,17,23)
            box(H,x+2,36,3,21)
        bolt(32,41,I)
    elif k=='feeder':
        for j in range(3):
            orb(20,22+16*j,9)
        for x in (8,30):
            box(M,x,11,4,52)
            box(W,x,11,1,51)
        box(G,7,60,29,6)
        for y in (23,35,47):
            path(C,4,(38,y+7),(46,y),(53,y+7))
    else:
        raise ValueError(k)


def pouch(k):
    c = dict(pool=C, secret=V, clearance=R)[k]
    box(I,1,0,58,80)
    box(c,2,2,56,76,1)
    box(dict(pool=D,secret=J,clearance=O)[k],4,6,52,68)
    for x in range(5,55,4):
        path(E,1,(x,9),(x,71))
        for y in (2,75):
            box(c,x,y,2,3)
    box(N,5,55,50,16)
    label(dict(pool='POOL',secret='???',clearance='SALE')[k],63,c,14)
    if k=='pool':
        for x,y,b in [(20,40,G),(40,40,R),(30,23,I)]:
            orb(x,y,10,b)
        dot(W,30,23,6)
        label('8',23,I,11)
    elif k=='secret':
        ray(30,33,22,11,V)
        dot(I,30,33,15)
        label('?',33,W,28)
    else:
        poly(R,(11,19),(48,19),(48,46),(11,46))
        label('$0',33,W,22)
        box(G,11,19,37,2)
    for x,y in [(11,14),(44,48),(47,25)]:
        star(x,y,W)
    return c


if __name__ == '__main__':
    import json
    catalog = json.loads((ROOT/'config/cards.json').read_text(encoding='utf8'))
    atlas = canvas(480, 480)
    packs = canvas(480, 270)
    free = 'discount rebate credit commission print audit insurance iron box film tee amp rewind_time cooling fuse backup feeder'.split()
    ids = [e['sprite'][6:] for group in ('card','immediate','pack') for e in catalog[group]
           if e.get('sprite','').startswith('orbit_')]
    for i,k in enumerate(ids[:-3]):
        s=canvas()
        if k not in free:
            frame(R if k in ('warming','rust') else [C,G,Z,V,B,R][i%6],i)
        icon(k)
        if k in ('credit','rebate','film','print','audit','discount','commission','insurance','rewind_time'):
            tilted=pg.transform.rotate(s, 9 if i%2 else -8)
            s=canvas()
            s.blit(tilted,tilted.get_rect(center=(30,40)))
        atlas.blit(s,(i%8*60,i//8*80))
    for row,k in enumerate(ids[-3:]):
        s=canvas()
        c=pouch(k)
        body=s
        packs.blit(body,(0,row*90+10))
        for frame_no in range(7):
            s=canvas(60,90)
            drop=[0,0,0,1,4,16,43][frame_no]
            s.blit(body,(0,18+drop),(0,8,60,72))
            if frame_no<5:
                lid=pg.transform.rotate(body.subsurface((0,0,60,8)),-frame_no*6)
                s.blit(lid,(-frame_no,10-frame_no*3))
            if frame_no>=2:
                for j in range(3):
                    x,y=10+10*j,20-(frame_no-2)*13+abs(j-1)*5
                    box(I,x,y,20,29)
                    box(c,x,y,20,29,2)
                    star(x+10,y+13,W,3)
            packs.blit(s,(60*(frame_no+1),90*row))
    pg.image.save(atlas, ROOT/'textures/orbit.bmp')
    pg.image.save(packs, ROOT/'textures/orbit_packs.bmp')
