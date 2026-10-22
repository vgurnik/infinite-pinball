"""Build native-size pixel art atlases. No high-resolution images are loaded by the game.
Original UVs and atlas dimensions remain stable; only unused card cells are extended.
"""
import os
os.environ.setdefault('SDL_VIDEODRIVER','dummy')
os.environ.setdefault('SDL_AUDIODRIVER','dummy')
from pathlib import Path
import json
import math
import random
import pygame as pg
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'assets/design/source'
OUT=ROOT/'assets/textures'
pg.init(); pg.display.set_mode((1,1))
INK=(12,17,33); NAVY=(22,32,51); EDGE=(59,79,101)
CYAN=(83,205,193); GOLD=(235,189,99); VIOLET=(163,132,208); WHITE=(223,233,234)
PALETTE=[INK,NAVY,(30,43,65),EDGE,(87,111,133),(137,162,179),WHITE,
 (24,60,78),(37,97,113),(51,149,152),CYAN,(160,232,216),
 (43,31,70),(78,55,109),(116,84,157),VIOLET,(202,178,227),
 (69,42,38),(111,66,49),(165,112,62),GOLD,(255,224,145),
 (44,67,40),(66,112,55),(104,167,72),(162,207,111),
 (93,34,54),(151,59,84),(220,104,128),(242,160,168),
 (91,93,104),(171,171,165)]

def canvas(size): return pg.Surface(size,pg.SRCALPHA)
def save(name,image): pg.image.save(image,OUT/(name+'.bmp'))
def snap(image,size,alpha=True):
    image=pg.transform.scale(image,size)
    result=canvas(size); cache={}
    for y in range(size[1]):
        for x in range(size[0]):
            c=image.get_at((x,y))
            if alpha and c.a<128: continue
            key=(c.r,c.g,c.b)
            if key not in cache:
                cache[key]=min(PALETTE,key=lambda p:sum((p[i]-key[i])**2 for i in range(3)))
            result.set_at((x,y),(*cache[key],255))
    return result

def rect(s,c,r,width=0): pg.draw.rect(s,c,r,width)
def text(s,txt,pos,size=8,c=WHITE):
    image=pg.font.Font(str(ROOT/'assets/lang/TDATextCondensed.ttf'),size).render(txt,False,c)
    s.blit(image,pos)

def star(s,x,y,c=WHITE):
    s.set_at((x,y),c)
    if x>0 and y>0 and x<s.get_width()-1 and y<s.get_height()-1:
        pg.draw.line(s,c,(x-1,y),(x+1,y)); pg.draw.line(s,c,(x,y-1),(x,y+1))

def disc(size,accent,active=False,symbol=None):
    s=canvas((size,size)); c=size//2; r=c-1
    pg.draw.circle(s,INK,(c,c),r)
    pg.draw.circle(s,EDGE,(c,c-1),r-1)
    pg.draw.circle(s,accent,(c,c-1),r-2,1)
    pg.draw.circle(s,(30,43,65),(c,c-1),max(1,r-4))
    pg.draw.circle(s,accent if active else (87,111,133),(c,c-2),max(1,r//2))
    pg.draw.line(s,WHITE,(c-r//2,c-r//2),(c-1,c-r//2),1)
    if symbol: text(s,symbol,(c-3,c-5),8,INK if active else WHITE)
    return s

# All original sheet dimensions and cell coordinates are preserved.
config_path=ROOT/'assets/config/sprites.json'
config_text=config_path.read_text()
conf=json.loads(config_text)
for name,size,accent,symbol in [('bumper_big',32,CYAN,None),('bumper_small',16,VIOLET,None),('bumper_money',16,GOLD,'$'),('chaos',16,(220,104,128),'?')]:
    s=canvas((size*2,size))
    s.blit(disc(size,accent),(0,0)); s.blit(disc(size,accent,True,symbol),(size,0)); save(name,s)
balls=canvas((32,48))
for i,(accent,symbol) in enumerate([((137,162,179),None),(GOLD,None),((104,167,72),None),(CYAN,'+'),((59,79,101),'8'),(VIOLET,'+')]):
    ball=canvas((16,16))
    pg.draw.circle(ball,INK,(8,8),7)
    pg.draw.circle(ball,accent,(7,7),6)
    pg.draw.circle(ball,tuple(min(255,v+25) for v in accent),(6,6),4)
    rect(ball,WHITE,(4,3,3,2)); ball.set_at((3,5),WHITE)
    if symbol:
        if symbol=='8':
            pg.draw.circle(ball,WHITE,(8,8),4); text(ball,'8',(6,4),8,INK)
        else: text(ball,symbol,(5,4),8,WHITE)
    balls.blit(ball,((i%2)*16,(i//2)*16))
save('balls',balls)
for name,w,accent in [('flipper',40,CYAN),('longboi',45,VIOLET),('pro_flipper',30,GOLD)]:
    s=canvas((w,20))
    for frame in range(2):
        y=frame*10
        pg.draw.polygon(s,INK,[(4,y),(w-4,y),(w-1,y+3),(w-1,y+6),(w-4,y+9),(4,y+9),(0,y+6),(0,y+3)])
        rect(s,accent,(4,y+1,w-8,7)); rect(s,WHITE,(5,y+1,w-11,1))
        rect(s,(30,43,65) if not frame else accent,(6,y+3,w-12,3))
        rect(s,GOLD,(3,y+3,3,3))
    save(name,s)
pins=canvas((40,20))
for i,c in enumerate([GOLD,CYAN,WHITE]):
    rect(pins,INK,(i*10+2,1,7,19)); rect(pins,c,(i*10+3,1,4,17)); rect(pins,WHITE,(i*10+3,1,2,2))
save('pins',pins)
s=canvas((30,20))
for i,c in enumerate([EDGE,CYAN]):
    rect(s,INK,(0,i*10,30,10)); rect(s,c,(2,i*10+2,26,6)); rect(s,WHITE,(3,i*10+2,24,1))
save('charge_indicator',s)
s=canvas((280,60))
for i in range(7):
    x=i*40; top=5+i*4
    rect(s,INK,(x+1,0,38,60)); rect(s,EDGE,(x+4,1,32,58),1)
    for y in range(top+6,54,max(2,(50-top)//7)):
        pg.draw.line(s,(137,162,179),(x+8,y),(x+31,y+2))
    rect(s,GOLD,(x+5,top,30,4)); rect(s,WHITE,(x+6,top,28,1))
save('spring',s)
s=canvas((200,90))
for i in range(3):
    pts=[(x,15+i*30+int(math.sin(x*.15+i)*2)) for x in range(200)]
    pg.draw.lines(s,(37,97,113),False,pts,5)
    pg.draw.lines(s,CYAN,False,pts,3); pg.draw.lines(s,WHITE,False,pts,1)
save('shield',s)

# Generated art is resampled once offline onto the actual 60x80 authored pixel grid.
# No filtering, intermediate-sized sprites, or per-item files are used at runtime.
cards=snap(pg.image.load(str(SOURCE/'pixel-cards.png')),(540,480))
for x,y in [(0,400),(60,400),(300,400),(360,400),(420,400),(480,400),(0,320),(60,320)]:
    # Last row's unused cells and transparent standalone items are explicitly separated below.
    if y==400: cards.fill((0,0,0,0),(x,y,60,80))
# Original coordinate map is the editable contract, including standalone object silhouettes.
def slot(name):
    uv,wh=conf['sheet_static']['cards'][name]
    return pg.Rect(uv,wh)
def put(name,image):
    r=slot(name); cards.fill((0,0,0,0),r); cards.blit(image,r)
# Generated reference edges can bleed across cells. Keep only the actual standalone
# silhouette, with a transparent one-pixel editing margin around the native cell.
for name in ('wrench','backpack','+ball','multiplier','launcher','reroll_market','reroll_sale','extra_shelf'):
    image=cards.subsurface(slot(name)).copy()
    rect(image,(0,0,0,0),(0,0,60,80),1)
    put(name,image)
# Transparent heat-sealed plastic sleeve: object is rendered underneath this alpha overlay.
bag=canvas((60,80))
rect(bag,(137,162,179,36),(2,7,56,68))
rect(bag,(160,232,216,95),(1,5,58,73),1)
for y in (2,3,76,77):
    pg.draw.line(bag,(137,162,179,170),(0,y),(59,y))
for x in range(1,59,4):
    pg.draw.line(bag,(223,233,234,150),(x,1),(x+1,5))
    pg.draw.line(bag,(87,111,133,160),(x,74),(x+1,79))
pg.draw.polygon(bag,(223,233,234,65),[(4,11),(26,20),(5,23)])
pg.draw.polygon(bag,(223,233,234,60),[(55,44),(32,58),(54,61)])
pg.draw.line(bag,(223,233,234,90),(5,12),(5,64))
put('buildable_pack',bag)
# Credit card is the entire object, with a chip and magnetic stripe; no standard backing.
credit=canvas((60,80))
pg.draw.polygon(credit,INK,[(3,25),(46,16),(58,49),(15,62)])
pg.draw.polygon(credit,(137,162,179),[(4,25),(45,17),(56,48),(15,60)])
pg.draw.line(credit,WHITE,(5,26),(44,18),2)
pg.draw.line(credit,EDGE,(8,35),(48,26),5)
pg.draw.polygon(credit,GOLD,[(15,38),(23,36),(26,44),(18,46)])
pg.draw.line(credit,EDGE,(19,38),(22,44)); pg.draw.line(credit,EDGE,(17,42),(24,40))
pg.draw.line(credit,WHITE,(28,47),(47,43),2)
put('platinum',credit)
# Ticket remains a full-height notched ticket. Its colour and shape communicate its identity.
ticket=canvas((60,80))
pg.draw.polygon(ticket,(111,66,49),[(3,0),(23,0),(27,7),(34,7),(38,0),(57,0),(59,3),(59,76),(56,79),(38,79),(34,72),(27,72),(23,79),(3,79),(0,76),(0,3)])
pg.draw.polygon(ticket,GOLD,[(4,2),(22,2),(26,9),(35,9),(39,2),(55,2),(57,4),(57,74),(54,77),(39,77),(35,70),(26,70),(22,77),(4,77),(2,74),(2,4)])
rect(ticket,(165,112,62),(7,12,46,55),1); pg.draw.line(ticket,(255,224,145),(8,13),(51,13))
text(ticket,'$',(20,26),28,INK)
for y in range(17,65,4): ticket.set_at((11,y),WHITE); ticket.set_at((48,y),WHITE)
put('ticket',ticket)
# Five formerly missing cards occupy free slots of the same 540x480 atlas.
extra_names=['cashback','useful','pro_mode','extra_showcase','extra_pack']
extra_uv=[(0,400),(60,400),(300,400),(360,400),(420,400)]
for name,uv in zip(extra_names,extra_uv): conf['sheet_static']['cards'][name]=[list(uv),[60,80]]
for i,name in enumerate(extra_names):
    s=canvas((60,80)); accent=[CYAN,CYAN,(220,104,128),GOLD,GOLD][i]
    rect(s,INK,(1,1,58,78)); rect(s,accent,(1,1,58,78),1); rect(s,EDGE,(3,3,54,74),1)
    if i==0:
        pg.draw.circle(s,(165,112,62),(30,42),15); pg.draw.circle(s,GOLD,(28,40),14)
        text(s,'$',(23,29),22,INK)
        pg.draw.lines(s,CYAN,False,[(12,52),(8,44),(10,29),(18,20),(34,18),(45,25)],3)
        pg.draw.polygon(s,CYAN,[(40,20),(49,24),(44,32)])
    elif i==1:
        pg.draw.lines(s,CYAN,False,[(12,32),(18,21),(36,21),(45,32)],3)
        pg.draw.lines(s,GOLD,False,[(45,49),(39,60),(21,60),(12,49)],3)
        pg.draw.polygon(s,CYAN,[(41,26),(49,32),(41,35)])
        pg.draw.polygon(s,GOLD,[(16,47),(8,49),(16,55)])
        star(s,29,41,GOLD)
    elif i==2:
        s.blit(pg.transform.scale(balls.subsurface((0,0,16,16)),(28,28)),(16,32))
        pg.draw.polygon(s,GOLD,[(17,21),(24,27),(29,17),(35,27),(43,21),(40,33),(20,33)])
        rect(s,(111,66,49),(19,32,23,2)); rect(s,VIOLET,(14,62,32,5))
    elif i==3:
        rect(s,EDGE,(9,24,42,38),2); rect(s,(37,97,113),(12,27,36,31))
        for j in range(3): pg.draw.circle(s,[CYAN,GOLD,VIOLET][j],(19+j*11,43),4)
        rect(s,GOLD,(7,22,46,3)); rect(s,GOLD,(7,62,46,3)); rect(s,WHITE,(13,29,1,27))
    else:
        for j,c in enumerate([VIOLET,CYAN]):
            rect(s,EDGE,(11+j*17,25-j*5,21,34),1); rect(s,c,(13+j*17,27-j*5,17,30),1)
            text(s,'+', (18+j*17,35-j*5),12,c)
        text(s,'+', (41,53),16,GOLD)
    put(name,s)
save('cards',cards)

# Packs use exactly the original 60x90 frames, grouped by category in packs.bmp.
packs=canvas((540,360))
for row,accent in enumerate([CYAN,GOLD,VIOLET]):
    body=canvas((60,80))
    rect(body,INK,(1,0,58,80)); rect(body,accent,(2,1,56,78),1)
    rect(body,(30,43,65),(4,6,52,68))
    for y in (2,75):
        for x in range(4,57,3): pg.draw.line(body,accent,(x,y),(x,y+3))
    pg.draw.line(body,EDGE,(5,11),(54,11)); pg.draw.line(body,EDGE,(5,71),(54,71))
    if row==0:
        for j in range(3):
            rect(body,INK,(15+j*5,24-j*3,23,31)); rect(body,accent,(15+j*5,24-j*3,23,31),1)
        text(body,'?',(29,30),18,WHITE)
    elif row==1:
        body.blit(disc(26,GOLD),(17,25)); text(body,'+',(25,31),12,INK)
    else:
        pg.draw.polygon(body,accent,[(30,22),(44,38),(30,56),(16,38)],1)
        star(body,30,38,WHITE)
    text(body,['CARDS','PARTS','EPIC'][row],(15,61),8,accent)
    packs.blit(body,(0,row*90+10))
    for frame in range(7):
        f=canvas((60,90))
        if frame==0: f.blit(body,(0,10))
        else:
            # Tear the top seam away, then let the opened pouch fall while cards rise out.
            drop=[0,0,0,1,4,16,42][frame]
            bottom=body.subsurface((0,8,60,72)); f.blit(bottom,(0,18+drop))
            rect(f,INK,(4,16+drop,52,3))
            if frame<5:
                lid=body.subsurface((0,0,60,8)).copy()
                angle=[0,-4,-12,-23,-35][frame]
                lid=pg.transform.rotate(lid,angle)
                f.blit(lid,(max(-8,-frame*2),max(0,11-frame*3)))
            if frame>=3:
                y=23-(frame-3)*17
                for j in range(2):
                    rect(f,INK,(18+j*8,y+j*4,22,29))
                    rect(f,WHITE,(18+j*8,y+j*4,22,29),1)
                    rect(f,accent,(21+j*8,y+4+j*4,16,20),1)
        packs.blit(f,(60*(frame+1),row*90))
save('packs',packs)

# Native 320x180 background atlas. Quantization is offline; the game performs integer scaling.
bg=snap(pg.image.load(str(SOURCE/'pixel-background.png')),(320,180),False)
save('backgrounds',bg)
# Mechanical rails use the exact old 340x360 field raster and collision layout.
field=canvas((340,360)); field.fill((14,29,47))
rng=random.Random(71)
for _ in range(100):
    x,y=rng.randrange(15,306),rng.randrange(15,350)
    field.set_at((x,y),(24,43,62))
for radius in (55,90,125): pg.draw.circle(field,(24,43,62),(150,160),radius,1)
def rail(a,b,accent=CYAN):
    a,b=tuple(round(v/2) for v in a),tuple(round(v/2) for v in b)
    pg.draw.line(field,INK,a,b,6); pg.draw.line(field,EDGE,a,b,4); pg.draw.line(field,accent,a,b,1)
for a,b in [((15,720),(15,10)),((615,720),(615,410)),((615,350),(615,110)),((15,10),(665,10)),((300,150),(300,300)),((15,560),(180,630)),((615,560),(420,630)),((665,610),(665,10)),((665,610),(615,610))]: rail(a,b)
for cx,sign in [(565,1),(115,-1)]:
    for i in range(10):
        a,b=i/10*math.pi/2,(i+1)/10*math.pi/2
        rail((cx+sign*100*math.cos(a),110-100*math.sin(a)),(cx+sign*100*math.cos(b),110-100*math.sin(b)))
text(field,'INFINITE / PINBALL',(105,104),10,EDGE)
for x,y in [(17,15),(322,15),(17,330),(322,295)]: rect(field,GOLD,(x,y,2,2))
save('field',field)
ramps=canvas((340,360)); pg.draw.line(ramps,GOLD,(308,5),(308,205),2); pg.draw.line(ramps,GOLD,(308,205),(332,190),2); save('ramps',ramps)
ui=canvas((128,96))
rect(ui,NAVY,(0,0,16,16))
for x,y in [(3,3),(11,7),(6,13)]: ui.set_at((x,y),(24,35,54))
# Corners, states, emblems and icons live in one editable UI atlas.
for i,c in enumerate([EDGE,CYAN,GOLD,VIOLET,(220,104,128)]):
    rect(ui,INK,(i*16,40,16,16)); rect(ui,c,(i*16+1,41,14,14),1); rect(ui,c,(i*16+3,43,2,2))
pg.draw.ellipse(ui,EDGE,(34,7,60,18),1); pg.draw.ellipse(ui,CYAN,(44,1,40,30),1)
rect(ui,GOLD,(80,13,3,3)); star(ui,64,15,WHITE)
save('ui',ui)
if '"cashback"' not in config_text:
    additions=[f'      "{name}": [[{uv[0]}, {uv[1]}], [60, 80]]' for name,uv in zip(extra_names,extra_uv)]
    config_text=config_text.replace('"boost": [[240, 400], [60, 80]]',
        '"boost": [[240, 400], [60, 80]],\n'+',\n'.join(additions))
    config_path.write_text(config_text)
print('Built native pixel atlases; original dimensions and UVs preserved.')
pg.quit()
