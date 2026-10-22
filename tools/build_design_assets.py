"""Rebuild Observatory PNGs from the generated source atlas; requires only pygame.

Run from any directory: .venv/Scripts/python tools/build_design_assets.py
Artwork is baked at 4x the legacy atlas resolution. Physics coordinates never change.
"""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
from pathlib import Path
import json
import math
import pygame as pg

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'assets/design/textures'
OUT.mkdir(parents=True, exist_ok=True)
pg.init()
pg.display.set_mode((1, 1))
CYAN, GOLD, VIOLET = (92, 222, 220), (241, 194, 111), (174, 147, 232)
manifest = {}


def save(name, image, frames=None, ft=-1):
    pg.image.save(image, OUT / (name + '.png'))
    manifest[name] = {'file': name + '.png'}
    if frames:
        manifest[name].update(uvs=frames, wh=[image.get_width() // len(frames), image.get_height()], ft=ft)


def canvas(size):
    return pg.Surface(size, pg.SRCALPHA)


def glow_disc(size, accent, active=False, ball=False, symbol=None):
    s = canvas((size, size))
    c, r = size // 2, size // 2 - 3
    pg.draw.circle(s, (0, 0, 0, 100), (c, c + 2), r)
    for radius in range(r, 0, -1):
        t = radius / r
        base = (18, 31, 49) if not ball else accent
        factor = .33 + .67 * (1 - t * .65)
        col = tuple(min(255, int(v * factor + (30 if active else 0))) for v in base)
        pg.draw.circle(s, col, (c, c), radius)
    pg.draw.circle(s, accent, (c, c), r - 2, max(1, size // 28))
    if not ball:
        pg.draw.circle(s, (73, 96, 116), (c, c), int(r * .75), max(1, size // 40))
        pg.draw.circle(s, accent, (c, c), int(r * .56), max(2, size // 18))
        for a in range(0, 360, 60):
            x, y = c + math.cos(math.radians(a)) * r * .84, c + math.sin(math.radians(a)) * r * .84
            pg.draw.circle(s, GOLD, (round(x), round(y)), max(1, size // 40))
    pg.draw.ellipse(s, (234, 250, 255, 185), (size * .22, size * .17, size * .28, size * .14))
    if symbol:
        f = pg.font.Font(str(ROOT / 'assets/lang/Exo2.ttf'), int(size * .4))
        txt = f.render(symbol, True, (242, 246, 250) if ball else accent)
        s.blit(txt, txt.get_rect(center=(c, c)))
    return s


def animated_discs(name, size, accent, symbol=None):
    sheet = canvas((size * 2, size))
    for i in range(2):
        sheet.blit(glow_disc(size, accent, bool(i), symbol=symbol), (i * size, 0))
    save(name, sheet, [[0, 0], [size, 0]])


for name, accent, symbol in [('bumper', CYAN, None), ('bumper_small', VIOLET, None),
                              ('bumper_money', GOLD, '$'), ('chaos', (235, 119, 139), '?')]:
    animated_discs(name, 128 if name == 'bumper' else 64, accent, symbol)
for name, accent, symbol in [('ball', (208, 227, 240), None), ('goldball', GOLD, None),
                              ('slimeball', (121, 229, 135), None), ('luckyball', (67, 209, 164), '+'),
                              ('8ball', (55, 62, 82), '8'), ('1up', VIOLET, '+')]:
    save(name, glow_disc(64, accent, ball=True, symbol=symbol))

for name, width, accent in [('flipper', 320, CYAN), ('longboi', 360, VIOLET), ('pro_flipper', 240, GOLD)]:
    s = canvas((width * 2, 80))
    for i in range(2):
        x = i * width
        pg.draw.rect(s, (7, 15, 28), (x + 2, 6, width - 4, 72), border_radius=36)
        pg.draw.rect(s, (59, 81, 103), (x + 4, 2, width - 8, 70), border_radius=35)
        pg.draw.rect(s, accent, (x + 8, 5, width - 16, 62), 4, border_radius=30)
        pg.draw.rect(s, accent if i else (31, 48, 66), (x + 24, 17, width - 48, 34), border_radius=16)
        pg.draw.circle(s, GOLD, (x + 33, 36), 11, 3)
        pg.draw.line(s, (203, 223, 232), (x + 65, 12), (x + width - 40, 12), 2)
    save(name, s, [[0, 0], [width, 0]])

for name, accent in [('pin', GOLD), ('pin_points', CYAN)]:
    count = 2 if name == 'pin_points' else 1
    s = canvas((40 * count, 80))
    for i in range(count):
        pg.draw.rect(s, (42, 62, 83), (i * 40 + 7, 4, 26, 72), border_radius=12)
        pg.draw.rect(s, accent if not i else (230, 244, 249), (i * 40 + 12, 7, 16, 62), border_radius=7)
    save(name, s, [[0, 0], [40, 0]] if count == 2 else None)

# Rails are traced from the exact simulation geometry, including the segmented curves.
SCALE = 2
def line(s, a, b, accent=CYAN):
    a, b = tuple(round(v * SCALE) for v in a), tuple(round(v * SCALE) for v in b)
    pg.draw.line(s, (6, 13, 25), a, b, 20)
    pg.draw.line(s, (55, 82, 105), a, b, 14)
    pg.draw.line(s, accent, a, b, 4)

s = canvas((680 * SCALE, 720 * SCALE))
bg = pg.image.load(str(ROOT / 'assets/design/source/observatory.png'))
s.blit(pg.transform.smoothscale(bg, s.get_size()), (0, 0))
veil = canvas(s.get_size()); veil.fill((9, 22, 39, 185)); s.blit(veil, (0, 0))
for x in range(35, 615, 30):
    for y in range(30, 590, 30):
        pg.draw.circle(s, (42, 62, 79), (x * SCALE, y * SCALE), 1)
for radius in (110, 180, 250):
    pg.draw.circle(s, (37, 56, 74), (300 * SCALE, 320 * SCALE), radius * SCALE, 1)
f = pg.font.Font(str(ROOT / 'assets/lang/Exo2.ttf'), 24)
txt = f.render('I N F I N I T E   /   P I N B A L L', True, (81, 115, 137))
s.blit(txt, txt.get_rect(center=(300 * SCALE, 210 * SCALE)))
segments = [((15,720),(15,10)),((615,720),(615,410)),((615,350),(615,110)),
            ((15,10),(665,10)),((300,150),(300,300)),((15,560),(180,630)),
            ((615,560),(420,630)),((665,610),(665,10)),((665,610),(615,610))]
for a,b in segments:
    line(s,a,b)
for cx, sign in [(565,1),(115,-1)]:
    for i in range(10):
        a,b = i/10*math.pi/2,(i+1)/10*math.pi/2
        line(s,(cx+sign*100*math.cos(a),110-100*math.sin(a)),
             (cx+sign*100*math.cos(b),110-100*math.sin(b)))
for x,y in [(33,30),(645,30),(33,660),(645,590)]:
    pg.draw.circle(s, GOLD, (x*SCALE,y*SCALE), 4)
save('field',s)
s=canvas((1360,1440)); line(s,(615,10),(615,410),GOLD); line(s,(615,410),(665,380),GOLD); save('ramps',s)

s=canvas((800*3,120))
for i in range(3):
    pg.draw.rect(s, (*CYAN,70+i*40), (i*800+2,36,796,48), border_radius=20)
    pg.draw.line(s, (219,255,251), (i*800+4,60), (i*800+796,60), 4)
save('shield',s,[[0,0],[800,0],[1600,0]],.1)
s=canvas((160*7,240))
for i in range(7):
    x=i*160; top=16+i*15
    pg.draw.rect(s,(17,29,47),(x+8,4,144,232),border_radius=18)
    for y in range(top,210,max(5,(210-top)//7)):
        pg.draw.line(s,(117,143,162),(x+28,y),(x+132,y+7),5)
    pg.draw.rect(s,GOLD,(x+20,top,120,18),border_radius=6)
save('spring',s,[[i*160,0] for i in range(7)])
s=canvas((240,40))
for i in range(2):
    pg.draw.rect(s,CYAN if i else (45,70,88),(i*120+2,2,116,36),border_radius=9)
save('charge_indicator',s,[[0,0],[120,0]])

# Each named card gets its own illustration, with a shared enamel frame.
atlas = pg.image.load(str(ROOT / 'assets/design/source/item-atlas.png')).convert()
names = ['buildable_pack','wrench','doublescore','quintupler','overload','ticket','slowmo','cardholder',
         'shield_card','+ball','backpack','slimeball_card','agile_card','bumperball_card','goldball_card','sellball',
         'multiball','bonus_ball','multiplier','launcher','5xscore','platinum','luckyball_card','1up_card',
         '8ball_card','collection','giveaway','reroll_market','reroll_sale','forget','special','rewind',
         'dupe','investment','deposit','shuffle','extra_shelf','broken_chip','debt','brittle',
         'venture','bonus_mult','adrenaline','devil','accumulator','peak','boost']
definitions=json.loads((ROOT/'assets/config/cards.json').read_text())
rarities={item.get('sprite'):item.get('rarity') for group in definitions.values() if isinstance(group,list) for item in group}
colors={'common':(142,164,184),'uncommon':CYAN,'rare':GOLD,'epic':VIOLET,'negative':(235,119,139)}
for i,name in enumerate(names):
    accent=colors.get(rarities.get(name),CYAN)
    card=canvas((240,320))
    pg.draw.rect(card,(6,12,23),(0,0,240,320),border_radius=18)
    pg.draw.rect(card,accent,(3,3,234,314),3,border_radius=16)
    pg.draw.rect(card,(29,44,63),(10,10,220,300),1,border_radius=11)
    x0=round((i%8)*atlas.get_width()/8); y0=round((i//8)*atlas.get_height()/6)
    x1=round((i%8+1)*atlas.get_width()/8); y1=round((i//8+1)*atlas.get_height()/6)
    art=pg.transform.smoothscale(atlas.subsurface((x0,y0,x1-x0,y1-y0)),(200,200))
    if name != 'buildable_pack':
        card.blit(art,(20,60))
    else:
        for radius in (50, 75, 95):
            pg.draw.circle(card, (31, 49, 66), (120, 160), radius, 1)
    pg.draw.line(card,accent,(20,267),(220,267),2)
    for j in range({'uncommon':2,'rare':3,'epic':4,'negative':4}.get(rarities.get(name),1)):
        pg.draw.circle(card,accent,(24+j*12,20),3)
    save(name,card)

for row,(name,accent) in enumerate([('card_pack',CYAN),('object_pack',GOLD),('epic_pack',VIOLET)]):
    pack=canvas((240,320))
    pg.draw.rect(pack,(17,29,47),(2,2,236,316),border_radius=8)
    pg.draw.rect(pack,accent,(5,5,230,310),3,border_radius=7)
    for y in (12,298):
        for x in range(12,230,8):
            pg.draw.line(pack,(68,87,108),(x,y),(x,y+10),2)
    index = [35, 0, 47][row]
    x0, y0 = round(index % 8 * atlas.get_width()/8), round(index // 8 * atlas.get_height()/6)
    x1, y1 = round((index % 8 + 1) * atlas.get_width()/8), round((index // 8 + 1) * atlas.get_height()/6)
    art=pg.transform.smoothscale(atlas.subsurface((x0,y0,x1-x0,y1-y0)),(180,180))
    pack.blit(art,(30,60))
    pg.draw.rect(pack,accent,(20,255,200,4),border_radius=2)
    for j in range(row+1):
        pg.draw.circle(pack,accent,(120+(j-row/2)*22,280),5)
    save(name,pack)
    sheet=canvas((240*7,360))
    for i in range(7):
        frame=pack.copy(); frame.set_alpha(255-i*28)
        sheet.blit(frame,(i*240,40+i*3))
        pg.draw.line(sheet,accent,(i*240+10,40-i*4),(i*240+230,40-i*4),5)
    save(name+'_opening',sheet,[[i*240,0] for i in range(7)],.07)

# Reuse the generated spherical materials for the balls, with real transparent silhouettes.
for name,index in [('ball',9),('goldball',14),('slimeball',11),('luckyball',22),('8ball',24)]:
    x,y=round(index%8*atlas.get_width()/8),round(index//8*atlas.get_height()/6)
    w,h=round(atlas.get_width()/8),round(atlas.get_height()/6)
    art=pg.transform.smoothscale(atlas.subsurface((x+round(w*.06),y+round(h*.06),round(w*.88),round(h*.88))),(64,64)).convert_alpha()
    mask=canvas((64,64)); pg.draw.circle(mask,(255,255,255,255),(32,32),30)
    art.blit(mask,(0,0),special_flags=pg.BLEND_RGBA_MULT)
    if name=='8ball':
        pg.draw.circle(art,(234,239,240),(32,32),11)
        txt=pg.font.Font(str(ROOT/'assets/lang/Exo2.ttf'),20).render('8',True,(11,20,33))
        art.blit(txt,txt.get_rect(center=(32,32)))
    save(name,art)

extra=pg.image.load(str(ROOT/'assets/design/source/extra-atlas.png')).convert()
for i,name in enumerate(('cashback','useful','pro_mode','extra_showcase','extra_pack','1up_card')):
    x0,y0=round(i%3*extra.get_width()/3),round(i//3*extra.get_height()/2)
    x1,y1=round((i%3+1)*extra.get_width()/3),round((i//3+1)*extra.get_height()/2)
    art=pg.transform.smoothscale(extra.subsurface((x0,y0,x1-x0,y1-y0)),(200,200))
    accent=colors.get(rarities.get(name),VIOLET)
    card=canvas((240,320))
    pg.draw.rect(card,(6,12,23),(0,0,240,320),border_radius=18)
    pg.draw.rect(card,accent,(3,3,234,314),3,border_radius=16)
    pg.draw.rect(card,(29,44,63),(10,10,220,300),1,border_radius=11)
    card.blit(art,(20,60))
    pg.draw.line(card,accent,(20,267),(220,267),2)
    save(name,card)
    if name=='1up_card':
        orb=pg.transform.smoothscale(art,(64,64)).convert_alpha()
        mask=canvas((64,64)); pg.draw.circle(mask,(255,255,255,255),(32,32),30)
        orb.blit(mask,(0,0),special_flags=pg.BLEND_RGBA_MULT)
        save('1up',orb)

(OUT.parent/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(f'Built {len(manifest)} design textures in {OUT}')
pg.quit()
