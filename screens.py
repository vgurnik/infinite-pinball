import math
import pygame
from game_effects import AnimatedEffect
from inventory import InventoryItem, PackInventory
from utils.textures import mouse_scale, display_screen, create_display
from utils.text import format_text, loc
from ui import Button, Ui
from config import fontfile
import game_context
import rules
import design
from save_system import checkpoint as save, save_pref


def overlay_menu(screen, title, options):
    game = game_context.game
    selected = 0
    overlay = pygame.Surface((screen.get_width(), screen.get_height()))
    overlay.set_alpha(180)
    overlay.fill((0, 0, 0))
    option_rects = []
    frozen = screen.copy()
    clock = pygame.time.Clock()

    while True:
        mouse_pos = mouse_scale(pygame.mouse.get_pos())
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                game.quit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP:
                    selected = (selected - 1) % len(options)
                elif event.key == pygame.K_DOWN:
                    selected = (selected + 1) % len(options)
                elif event.key == pygame.K_RETURN:
                    game.sound.play('doubleclick')
                    return options[selected]
                elif event.key == pygame.K_ESCAPE:
                    game.sound.play('doubleclick')
                    if title == 'tutorial.ask':
                        return 'tutorial.no'
                    return 'ui.button.exit' if title == 'ui.text.main' else options[0]
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mouse_pos = mouse_scale(event.pos)
                for i, rect in enumerate(option_rects):
                    if rect.collidepoint(mouse_pos):
                        game.sound.play('doubleclick')
                        return options[i]
            elif event.type == pygame.MOUSEMOTION:
                for i, rect in enumerate(option_rects):
                    if rect.collidepoint(mouse_pos):
                        selected = i

        if title == 'ui.text.main':
            design.menu_chrome(screen, loc(title), main=True, option_count=len(options))
        else:
            screen.blit(frozen, (0, 0))
            screen.blit(overlay, (0, 0))
            design.panel(screen, (415, 110, 450, max(400, 200 + len(options) * 55)))
            design.label(screen, loc(title), (640, 165), 38, design.TEXT, True)
        option_rects = []
        for idx, option in enumerate(options):
            y = (290 if title == 'ui.text.main' else 235) + idx * 55
            rect = pygame.Rect(460, y, 360, 44)
            screen.blit(design.button_texture(rect.size, design.GOLD if idx == 0 else design.CYAN,
                                              idx == selected, False, False), rect)
            design.label(screen, loc(option), rect.center, 26,
                         design.GOLD if idx == selected else design.TEXT, True)
            option_rects.append(rect)
        display_screen(screen)
        clock.tick(60)


def open_pack(items, start, kind, amount, opening_sprite):
    game = game_context.game
    clock = pygame.time.Clock()
    dt = 1.0 / (game.real_fps if game.real_fps > 1 else game.config.fps)
    big_font = pygame.font.Font(fontfile, 36)
    opening_inventory = PackInventory(len(items) * 150)
    opening_inventory.position.x = 800 - opening_inventory.width / 2 + 15
    for item in items:
        opening_inventory.add_item(InventoryItem.from_catalog(item, start))
    taken = 0
    warning = ""
    if game.pending_pack:
        taken = game.pending_pack.get("taken", 0)
    skip_button = Button(loc("ui.button.skip"),
                         (692, 455), (216, 40), (0, 255, 100))
    opening_effect = AnimatedEffect(game.display, game.screen_size)
    design.background(game.screen)

    header = big_font.render(loc("ui.text.shop"), False, design.TEXT)
    game.screen.blit(header, (game.config.shop_pos[0] + 50, game.config.shop_pos[1]))
    game.ui.draw(game.screen)
    game.ui.update(dt)
    game.inventory.update(dt)
    game.inventory.draw(game.screen)
    game.sound.play('tear')
    opening_effect.start(game.screen, opening_sprite, (start.x, start.y - 20),
                         (120, 180))
    for item in opening_inventory.items:
        item.pos = start.copy()
        item.rect.topleft = start
    opening_inventory.recalculate_targets()
    clock.tick(game.config.fps)
    dt = 0
    opening_surface = pygame.Surface(game.config.base_resolution, pygame.SRCALPHA)
    while taken < amount and opening_inventory.items:
        opening_inventory.recalculate_targets()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                game.quit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    return "skip"
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if skip_button.is_hovered():
                    skip_button.pressed = True
            action = game.inventory.handle_event(event) or {}
            sold = action.get('try_selling')
            used = action.get('try_using')
            if sold and game.inventory.sell_item(sold):
                game.sound.play('coins+')
                warning = ''
            elif used and used.usable('shop') and used.use():
                game.inventory.remove_item(used)
                warning = ''
            item = opening_inventory.handle_event(event)
            if item is not None:
                selected = opening_inventory.items[:] if kind == 'all' else [item]
                if game.inventory.add_bundle(selected):
                    for chosen in selected:
                        opening_inventory.remove_item(chosen)
                    taken = amount if kind == 'all' else taken + 1
                    game.sound.play('install')
                    rules.prices()
                    if game.pending_pack:
                        game.pending_pack.update(taken=taken, items=[i.properties for i in opening_inventory.items])
                    if taken >= amount:
                        return 'continue'
                else:
                    game.sound.play('buzz_low')
                    warning = loc('ui.message.not_enough_space')
            if game.pending_pack and (item or sold or used):
                save()

        design.background(game.screen)

        header = big_font.render(loc("ui.text.shop"), False, design.TEXT)
        game.screen.blit(header, (game.config.shop_pos[0] + 50, game.config.shop_pos[1]))
        game.ui.draw(game.screen)
        game.ui.update(dt)
        game.inventory.update(dt)
        game.inventory.draw(game.screen)

        opening_surface.fill((0,0,0,0))
        opening_surface.fill((12, 17, 33, 215), (320, 95, 960, 440))
        design.label(opening_surface, loc("design.pack_tip"), (790, 142), 20, design.MUTED, True)
        if warning:
            design.label(opening_surface, warning, (770, 565), 24, design.RED, True)
        skip_button.draw(opening_surface)
        if skip_button.is_pressed():
            return "skip"

        opening_inventory.update(dt)
        opening_inventory.draw(opening_surface)
        if kind == 'oneof':
            pack_header = big_font.render(loc("ui.text.take").format(taken, amount),
                                          False, design.TEXT)
        else:
            pack_header = big_font.render(loc("ui.text.take_all"), False, design.TEXT)
        opening_surface.blit(pack_header, (opening_inventory.position[0] + (opening_inventory.width -
                                                                            pack_header.get_width()) / 2,
                                           opening_inventory.position[1] - 50))

        game.screen.blit(opening_surface, (0, 0))
        game.inventory.context.draw(game.screen)
        display_screen(game.screen)
        dt = clock.tick(game.config.fps) / 1000
        game.real_fps = clock.get_fps()
    return "continue"


def help_screen():
    game = game_context.game
    clock = pygame.time.Clock()
    design.background(game.screen)
    design.panel(game.screen, (110, 30, 1060, 660), design.CYAN)
    design.label(game.screen, loc('ui.button.help'), (640, 77), 38, design.GOLD, True)
    for i, (heading, detail) in enumerate(loc('guide')):
        y = 124 + 72 * i
        design.label(game.screen, heading, (165, y), 24, design.CYAN)
        game.screen.blit(design.fitted(detail, 23, 952), (165, y + 26))
    design.label(game.screen, loc('design.guide'), (640, 647), 21, design.MUTED, True)
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                game.quit()
            if event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                return
        display_screen(game.screen)
        clock.tick(30)


def offer_tutorial():
    game = game_context.game
    design.background(game.screen)
    choice = overlay_menu(game.screen, 'tutorial.ask', ['tutorial.yes', 'tutorial.no'])
    game.tutorial_pending = ['round', 'shop', 'field_modification', 'boss'] if choice == 'tutorial.yes' else []
    game.tutorial_seen = True
    save_pref()


def tutorial(stage=None):
    """Show tips once at the relevant table, or replay the complete guide from settings."""
    game = game_context.game
    if stage and stage not in game.tutorial_pending:
        return False
    clock = pygame.time.Clock()
    pages = [page for page in loc('tutorial.pages') if stage is None or page[0] == stage]
    frozen = game.screen.copy()
    shade = pygame.Surface(game.screen.get_size(), pygame.SRCALPHA)
    shade.fill((5, 10, 23, 175))
    index = 0
    while index < len(pages):
        _, title, lines, highlight = pages[index]
        game.screen.blit(frozen, (0, 0))
        game.screen.blit(shade, (0, 0))
        x, y = 640, 350
        if stage:
            focus = pygame.Rect(highlight)
            game.screen.blit(frozen, focus, focus)
            pygame.draw.rect(game.screen, design.GOLD, focus.inflate(6, 6), 3)
            x = 412 if focus.centerx > 700 else 805
            if focus.width > 500:
                y = 535 if focus.centery < 360 else 178
        design.panel(game.screen, (x-320, y-139, 640, 278), design.CYAN)
        design.label(game.screen, title, (x, y-96), 30, design.GOLD, True)
        for i, line in enumerate(lines):
            image = design.fitted(line, 24, 580)
            game.screen.blit(image, image.get_rect(center=(x, y-46+32*i)))
        design.label(game.screen, f'{index+1} / {len(pages)}', (x, y+92), 18, design.MUTED, True)
        skip = pygame.Rect(x-280, y+72, 196, 44)
        advance = pygame.Rect(x+84, y+72, 196, 44)
        for rect, key in [(skip, 'skip'), (advance, 'next' if index+1 < len(pages) else 'done')]:
            design.panel(game.screen, rect, design.CYAN if rect == advance else design.EDGE)
            design.label(game.screen, loc('tutorial.' + key), rect.center, 20, design.TEXT, True)
        display_screen(game.screen)
        clock.tick(60)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                game.quit()
            click = event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
            key = event.key if event.type == pygame.KEYDOWN else None
            if key == pygame.K_ESCAPE or (click and skip.collidepoint(mouse_scale(event.pos))):
                game.tutorial_pending.clear()
                index = len(pages)
                break
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_RIGHT) or (
                    click and advance.collidepoint(mouse_scale(event.pos))):
                index += 1
                break
            if key == pygame.K_LEFT:
                index = max(0, index-1)
    if stage is None:
        game.tutorial_pending.clear()
    elif stage in game.tutorial_pending:
        game.tutorial_pending.remove(stage)
    save_pref()
    game.screen.blit(frozen, (0, 0))
    return True


def ticket_screen(endless=False):
    game = game_context.game
    choices = ['claim'] if endless else ['endless', 'claim']
    clock = pygame.time.Clock()
    selected = 0
    screen = game.screen
    design.background(screen)
    design.panel(screen, (315, 55, 650, 596), design.GOLD)
    design.label(screen, 'INFINITE   PINBALL', (640, 104), 24, design.MUTED, True)
    design.label(screen, loc('ticket.record' if endless else 'ticket.win'), (640, 157), 42, design.GOLD, True)
    for y in (200, 425):
        for x in range(346, 940, 14):
            pygame.draw.rect(screen, design.GOLD, (x, y, 7, 3))
    values = (game.round if endless else game.round+1, game.stats['score'],
              game.stats['hits'], game.stats['best'], game.money)
    for i, (heading, value) in enumerate(zip(loc('ticket.stats'), values)):
        y = 222 + 39*i
        design.label(screen, heading, (380, y), 24, design.TEXT)
        image = design.fitted(format_text('{}', value), 24, 210, design.CYAN)
        screen.blit(image, image.get_rect(topright=(900, y)))
    hint = loc('ticket.complete' if endless else 'ticket.choice')
    design.label(screen, hint, (640, 458), 21, design.MUTED, True)
    rects = [pygame.Rect(440, 492+i*60, 400, 48) for i in range(len(choices))]
    while True:
        for i, (choice, rect) in enumerate(zip(choices, rects)):
            color = design.GOLD if selected == i else design.TEXT
            screen.blit(design.button_texture(rect.size, color, selected == i, False, False), rect)
            design.label(screen, loc('ticket.' + choice), rect.center, 25, color, True)
        display_screen(screen)
        clock.tick(60)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                game.quit()
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_UP, pygame.K_DOWN):
                    selected = (selected+1) % len(choices)
                elif event.key == pygame.K_RETURN:
                    return choices[selected]
            if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                for i, rect in enumerate(rects):
                    if rect.collidepoint(mouse_scale(event.pos)):
                        selected = i
                        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                            return choices[i]


def settings_menu():
    game = game_context.game
    cfg = game.config
    clock = pygame.time.Clock()
    options = ['resolution', 'fullscreen', 'language', 'music', 'sfx', 'tutorial', 'back']
    rows = [pygame.Rect(390, 195+i*50, 500, 40) for i in range(len(options))]
    selected = 0
    while True:
        design.background(game.screen)
        design.panel(game.screen, (350, 80, 580, 485), design.CYAN)
        design.label(game.screen, loc('ui.text.settings'), (640, 135), 36, design.TEXT, True)
        values = [loc('ui.settings.resolution').format(' x '.join(map(str, game.screen_size))),
                  loc('ui.settings.fullscreen').format(loc('ui.settings.on' if cfg.fullscreen else 'ui.settings.off')),
                  loc('ui.settings.language').format(loc('lang_name')),
                  loc('ui.settings.music') + f'   {cfg.music_volume}%',
                  loc('ui.settings.sfx') + f'   {cfg.sfx_volume}%', loc('tutorial.replay'), loc('ui.settings.back')]
        for i, rect in enumerate(rows):
            active = i == selected
            color = design.GOLD if active else design.TEXT
            if active:
                design.panel(game.screen, rect, design.GOLD)
                if i < len(rows)-2:
                    for x, symbol in [(410, '<'), (870, '>')]:
                        design.label(game.screen, symbol, (x,rect.centery), 24, color, True)
            design.label(game.screen, values[i], rect.center, 24, color, True)
        display_screen(game.screen)
        clock.tick(60)
        for event in pygame.event.get():
            step = 1
            if event.type == pygame.QUIT:
                save_pref()
                game.quit()
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_UP, pygame.K_DOWN):
                    selected = (selected + (1 if event.key == pygame.K_DOWN else -1)) % len(options)
                    continue
                if event.key == pygame.K_ESCAPE:
                    return save_pref()
                if event.key not in (pygame.K_RETURN, pygame.K_LEFT, pygame.K_RIGHT):
                    continue
                if event.key == pygame.K_LEFT:
                    step = -1
            elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                x, y = mouse_scale(event.pos)
                row = next((i for i, r in enumerate(rows) if r.top <= y < r.bottom and 290 <= x <= 990), None)
                if row is None:
                    continue
                selected = row
                if event.type == pygame.MOUSEMOTION or event.button != 1:
                    continue
                if x < 475:
                    step = -1
            else:
                continue
            key = options[selected]
            if key == 'back':
                return save_pref()
            if key == 'tutorial':
                tutorial()
                continue
            if key == 'resolution':
                index = cfg.resolutions.index(game.screen_size)
                game.screen_size = cfg.resolutions[(index+step) % len(cfg.resolutions)]
            elif key == 'fullscreen':
                cfg.fullscreen = not cfg.fullscreen
            elif key == 'language':
                cfg.lang = cfg.langs[(cfg.langs.index(cfg.lang)+step) % len(cfg.langs)]
                mode = game.ui.mode
                game.ui = Ui()
                game.ui.change_mode(mode)
                game.round_instance.ui = game.ui
            else:
                attr = key + '_volume'
                setattr(cfg, attr, (getattr(cfg, attr) + 10*step) % 110)
                game.sound.apply(cfg)
            if key in ('resolution', 'fullscreen'):
                game.display = create_display(cfg, game.screen_size)
            game.sound.play('click')


def round_results_overlay(score, min_score):
    game = game_context.game
    game.immediate['interest'] = 0
    game.immediate['interest_cap'] = 0
    game.immediate['$per_order'] = 0
    game.immediate['$per_ball'] = 0
    game.immediate['$additional'] = []
    game.callback("round_end")
    game.stats['score'] += score
    award = game.config.award_for_round(game.round)
    extra_orders = int(math.log2(score / min_score)) if score >= min_score else 0
    order_reward = extra_orders * (game.config.extra_award_per_order + game.immediate['$per_order'])
    charged_ball = 0
    if len(game.round_instance.active_balls) > 0 and not game.round_instance.ball_launched:
        charged_ball += 1
    ball_reward = (len(game.round_instance.ball_queue) + charged_ball) * (
            game.config.extra_award_per_ball + game.immediate['$per_ball'])
    interest_reward = max(min(int((game.config.interest_rate + game.immediate['interest']) * game.money), (
            game.config.interest_cap + game.immediate['interest_cap'])), 0)
    if rules.cards('audit'):
        interest_reward = 0
    if score >= min_score:
        game.immediate['paid_interest'] = interest_reward
        if interest_reward:
            game.callback('interest')
        game.money += award + order_reward + ball_reward + interest_reward
        game.money += sum(value for value, _ in game.immediate['$additional'])

    design.background(game.screen)
    game.ui.change_mode('results')
    game.ui.draw(game.screen)
    game.ui.update(0)
    game.screen.blit(game.field.draw(), game.field.position)

    design.panel(game.screen, (375, 90, 650, 540), design.GOLD if score >= min_score else design.RED)
    if score < min_score:
        result = 'lose'
        texts = [
            loc("ui.message.lose"),
            format_text("ui.message.score", score, min_score),
            format_text("ui.message.money", game.money),
            loc("ui.message.return_lose")
        ]
        game.sound.play("lose")
        save(delete=True)
    else:
        result = 'win'
        texts = [
            loc("ui.message.complete"),
            format_text("ui.message.score", score, min_score),
            format_text("ui.message.reward", award),
            format_text("ui.message.money", game.money),
            loc("ticket.open" if game.round + 1 == len(game.config.min_score) else "ui.message.go_next")
        ]
        if interest_reward > 0:
            texts.insert(3, format_text("ui.message.interest", round(game.config.interest_rate * 100), interest_reward,
                                        game.config.interest_cap))
        if order_reward > 0:
            texts.insert(3, format_text("ui.message.score_reward", order_reward))
        if ball_reward > 0:
            texts.insert(3, format_text("ui.message.ball_reward", ball_reward))
        for add, tag in game.immediate['$additional']:
            texts.insert(3, format_text("{}: ${}", tag, add))
        game.sound.play("win")
        save()
    accent = design.GOLD if result == 'win' else design.RED
    design.label(game.screen, texts[0], (700, 160), 42, accent, True)
    for i, line in enumerate(texts[1:-1]):
        txt = design.fitted(line, 27, 600)
        game.screen.blit(txt, txt.get_rect(center=(700, 228 + i * min(48, 300//max(1,len(texts)-2)))))
    design.label(game.screen, texts[-1], (700, 566), 23, design.CYAN, True)
    game.in_run = False
    clock = pygame.time.Clock()
    waiting = True
    while waiting:
        clock.tick(60)
        for event in pygame.event.get():
            match event.type:
                case pygame.QUIT:
                    game.quit()
                case pygame.MOUSEBUTTONDOWN:
                    waiting = False
                case pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN:
                        waiting = False
        display_screen(game.screen)
    if result == 'lose' and game.round >= len(game.config.min_score):
        ticket_screen(endless=True)
    game.in_run = True
    return result
