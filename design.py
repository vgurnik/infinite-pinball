"""Observatory pixel art: native atlas UI and cached text surfaces."""
from functools import lru_cache
import pygame
import math
import re
from config import asset_path, fontfile

INK=(12,17,33)
PANEL=(22,32,51)
EDGE=(59,79,101)
TEXT=(223,233,234)
MUTED=(137,162,179)
CYAN=(83,205,193)
GOLD=(235,189,99)
VIOLET=(163,132,208)
RED=(220,104,128)
RARITY={'common':MUTED,'uncommon':CYAN,'rare':GOLD,'epic':VIOLET,'negative':RED}
SPECIAL_SHAPES={'ticket','wrench','platinum','backpack','reroll_market','reroll_sale',
                'multiplier','launcher','extra_shelf','+ball','devil','adrenaline'}

SPECIAL_SHAPES.update('orbit_' + k for k in (
    'discount rebate credit commission print audit insurance iron box film tee amp rewind_time'
).split())

def font(size):
    return pygame.font.Font(fontfile,size)

@lru_cache(maxsize=512)
def lettering(text,size,color):
    return font(size).render(text,False,color)

@lru_cache(maxsize=256)
def fitted(text,size,width,color=TEXT):
    while size>10:
        image=lettering(text,size,color)
        if image.get_width()<=width:
            return image
        size-=2
    return lettering(text,10,color)

def price_color(props):
    if props.get('gift'):
        return CYAN
    price = props['buy_price']
    base = props.get('shelf_price', price)
    if base == price:
        return GOLD
    return CYAN if price < base else RED


def rich_line(line, size, color):
    # Inline tints keep signs, units and changed figures on the same baseline.
    if '<' not in line:
        return lettering(line or ' ', size, color)
    runs = re.split(r'<(up|down)>(.*?)</>', line)
    images = [lettering(runs[0], size, color)] if runs[0] else []
    for tint, value, rest in zip(runs[1::3], runs[2::3], runs[3::3]):
        images.append(lettering(value, size, CYAN if tint == 'up' else RED))
        if rest:
            images.append(lettering(rest, size, color))
    result = pygame.Surface((sum(im.get_width() for im in images),
                             max(im.get_height() for im in images)), pygame.SRCALPHA)
    x = 0
    for image in images:
        result.blit(image, (x, 0))
        x += image.get_width()
    return result


@lru_cache(maxsize=128)
def lines(text,size,color=TEXT):
    images=[rich_line(line,size,color) for line in text.splitlines()]
    height=size+2
    result=pygame.Surface((max((im.get_width() for im in images),default=1),max(1,height*len(images))),pygame.SRCALPHA)
    for i,image in enumerate(images):
        result.blit(image,((result.get_width()-image.get_width())//2,i*height))
    return result

def label(surface,text,pos,size=20,color=TEXT,center=False):
    image=lettering(str(text),size,tuple(color))
    surface.blit(image,image.get_rect(center=pos) if center else pos)

@lru_cache(maxsize=2)
def ui_atlas():
    return pygame.image.load(asset_path/'textures/ui.bmp').convert_alpha()

@lru_cache(maxsize=8)
def backdrop(size):
    image=pygame.image.load(asset_path/'textures/backgrounds.bmp').convert()
    return pygame.transform.scale(image,size)

def background(surface):
    surface.blit(backdrop(surface.get_size()),(0,0))

@lru_cache(maxsize=96)
def panel_texture(size,accent=EDGE):
    w,h=max(4,(size[0]+1)//2),max(4,(size[1]+1)//2)
    small=pygame.Surface((w,h),pygame.SRCALPHA)
    tile=ui_atlas().subsurface((0,0,16,16))
    for y in range(0,h,16):
        for x in range(0,w,16): small.blit(tile,(x,y))
    pygame.draw.lines(small,accent,True,[(2,0),(w-3,0),(w-1,2),(w-1,h-3),(w-3,h-1),(2,h-1),(0,h-3),(0,2)],1)
    pygame.draw.line(small,(86,108,124),(3,1),(w-4,1))
    pygame.draw.line(small,(5,10,22),(3,h-2),(w-4,h-2))
    return pygame.transform.scale(small,size)

def panel(surface,rect,accent=EDGE,radius=0):
    rect=pygame.Rect(rect)
    surface.blit(panel_texture(rect.size,tuple(accent)),rect)

@lru_cache(maxsize=64)
def button_texture(size,accent,hovered,pressed,disabled):
    image=panel_texture(size,EDGE if disabled else accent).copy()
    if hovered and not disabled: pygame.draw.rect(image,accent,image.get_rect().inflate(-8,-8),2)
    if pressed: pygame.draw.line(image,INK,(6,6),(size[0]-6,6),4)
    return image

def shop_chrome(surface):
    from utils.text import loc
    for rect,key,accent in [((340,125,330,205),'design.components',CYAN),((700,125,530,205),'design.cards',VIOLET),((340,365,330,205),'design.upgrades',GOLD),((700,365,530,205),'design.packs',CYAN)]:
        panel(surface,rect)
        label(surface,loc(key),(rect[0]+16,rect[1]-28),20,accent)

def menu_chrome(surface,title,main=False,option_count=3):
    from utils.text import loc
    background(surface)
    if main:
        import game_context
        game = game_context.game
        t = pygame.time.get_ticks() / 1000
        # A fan from the actual deck, including the unframed arcade ticket.
        for j,(name,x,y,angle) in enumerate([('slowmo',160,326,17),('peak',255,374,-9),
                                              ('overload',1012,318,-17),('ticket',1096,389,12)]):
            game.textures[name].draw(surface, (x, y+round(6*math.sin(t*1.6+j))), (180,240), angle)
        emblem=ui_atlas().subsurface((32,0,64,32))
        surface.blit(pygame.transform.scale(emblem,(256,128)),(512,28))
        for i in range(3):
            x = round(640+112*math.cos(t+i*.19))
            y = round(92+32*math.sin(t+i*.19))
            pygame.draw.rect(surface, (EDGE,CYAN,GOLD)[i], (x-4,y-4,9,9))
        game.textures['goldball'].draw(surface,(588,40),(104,104))
        for x in (480,800):
            pygame.draw.line(surface, CYAN, (x-26,92),(x+26,92),3)
            pygame.draw.rect(surface, TEXT,(x-4,88,9,9))
        for dy,c in [(8,(46,37,71)),(4,(58,121,139)),(0,TEXT)]:
            label(surface,'INFINITE PINBALL',(640,181+dy),72,c,True)
        label(surface,loc('design.subtitle'),(640,239),20,CYAN,True)
        panel(surface,(435,267,410,35+option_count*55))
    else: label(surface,title,(640,165),40,TEXT,True)
    label(surface,loc('design.menu_hint'),(640,667),18,MUTED,True)

def reset_resources():
    for function in (lettering,fitted,lines,ui_atlas,backdrop,panel_texture,button_texture): function.cache_clear()
