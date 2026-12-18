import json
import random
import mechanics
import rules
import pygame
import design

from utils.misc import load_textures, choose_items
from utils.textures import mouse_scale, display_screen, create_display
from utils.text import format_text, loc
from config import Config, asset_path, fontfile
from field import Field
from ui import Ui
from round import PinballRound
from sound_engine import SoundEngine
import screens
from inventory import Inventory, PlayerInventory, InventoryItem
from game_effects import DisappearingItem
from game_objects import GameObject
import effects
import save_system

class PinballGame:
    def __init__(self):
        pygame.init()
        design.reset_resources()
        self.config = Config()
        self.screen_size = self.config.base_resolution
        self.debug_mode = self.config.debug_mode
        save_system.load_pref(self)
        self.display = create_display(self.config, self.screen_size)
        self.screen = pygame.Surface(self.config.base_resolution, pygame.SRCALPHA)

        with open(asset_path.joinpath('config/sprites.json')) as file:
            sprite_conf = json.load(file)
        self.textures = load_textures(sprite_conf)
        pygame.display.set_caption("Infinite Pinball")
        icon = self.textures['goldball'].texture
        pygame.display.set_icon(icon)

        self.flags = self.config.start_flags.copy()
        self.boss = None
        self.stats = dict(hits=0, best=0, score=0)
        self.relaying = False
        self.reroll_cost = self.flags['reroll_start_cost']
        self.money = 0
        self.round = 0
        self.score_needed = self.config.score_for_round(self.round)
        self.immediate = {}
        self.real_fps = 0
        self.cont = False
        self.ui = None
        self.inventory = None
        self.field = None
        self.round_instance = None
        self.shop = None
        self.pending_pack = None
        self.in_run = False
        self.sound = SoundEngine(self.config)

    def callback(self, event, arbiters=None, event_tags=()):
        signals = {event} | mechanics.labels(event_tags)

        def listens(effect):
            return (effect['trigger'] in (event, '*') and
                    mechanics.matches(signals, effect.get('on_tags')))

        for inventory, usage in ((self.inventory, 'passive'), (self.round_instance.applied_cards, 'active')):
            for card in inventory.items[:]:
                for effect in card.effects:
                    if effect['usage'] == usage and listens(effect) and (usage == 'passive' or effect['duration']):
                        effects.call(effect, arbiters, card)
        for obj in arbiters or ():
            if not isinstance(obj, GameObject) or obj.disabled:
                continue
            if event == 'collision' and obj.cooldown:
                continue
            for effect in obj.effects:
                if listens(effect) and effects.call(effect, arbiters, owner=obj) is not False:
                    if effect['cooldown']:
                        obj.cooldown = max(obj.cooldown, effect['cooldown'])
                        obj.cooldown_timer = obj.cooldown
            if obj.cooldown and event in ('scoring_collision', 'ball_lost', 'recharge', 'round_start', 'cooldown'):
                obj.cooldown_timer = obj.cooldown

    def effect_applied(self, effect, owner, arbiters):
        # A listener may itself apply effects. Never feed its output back into the relay.
        if self.relaying or self.round_instance is None:
            return
        self.relaying = True
        try:
            signals = mechanics.tags(effect) | mechanics.tags(owner)
            if self.round_instance.running:
                self.round_instance.sequences.feed('effect', signals, arbiters)
            self.callback('effect_applied', arbiters, signals)
        finally:
            self.relaying = False

    def stock_shop(self, reroll=False):
        if reroll:
            self.shop.items = [i for i in self.shop.items if i.properties['type'] not in ('card', 'buildable')]
            self.shop.context.set_visibility(False)
        else:
            self.shop = Inventory()
        # Align the expanded shelves within the same panel bounds.
        shelves = [('buildable', 505, 145, 310), ('card', 965, 145, 510),
                   ('immediate', 505, 385, 310), ('pack', 965, 385, 510)]
        for count, (kind, x, y, width) in zip(self.config.shop_size, shelves):
            if reroll and kind not in ('card', 'buildable'):
                continue
            pool = self.config.shop_items[kind]
            excluded = self.inventory.collect_names() if kind == 'card' else []
            offers = choose_items(count, pool, self.config.rarities[kind], exclude_pool=excluded)
            if kind == 'buildable' and not reroll and offers and self.round == 1:
                if all(i['price'] > self.money for i in offers):
                    affordable = [i for i in pool if i['price'] <= self.money]
                    if affordable:
                        offers[-1] = max(affordable, key=lambda i: i['price'])
            spacing = min(130, (width - 120) / max(1, len(offers) - 1))
            for index, properties in enumerate(offers):
                left = x - 60 + (index - (len(offers) - 1) / 2) * spacing
                self.shop.add_item(InventoryItem.from_catalog(properties, (round(left), y)))
        self.callback('reroll' if reroll else 'shop_create', [self.shop])
        rules.prices()

    def pack_contents(self, properties):
        kind = properties['item_type']
        excluded = self.inventory.collect_names() + self.shop.collect_names() if kind == 'card' else []
        pool = self.config.shop_items[kind]
        count = properties['amount']
        if properties['kind'] == 'oneof':
            selection = properties.get('selection')
            if selection == 'pool':
                pool = [p for p in pool if any(e.get('effect') == 'convert_ball' for e in p.get('effects', []))]
            if selection == 'clearance':
                pool = [p for p in pool if 0 < p['price'] <= 100]
            offers = choose_items(count[1], pool, self.config.rarities[kind], exclude_pool=excluded)
            if selection and len(offers) < count[1]:
                return []
            if selection == 'clearance':
                return [dict(p, price=0) for p in offers]
            return offers
        result = []
        for rarity, n in zip(('epic', 'negative'), count[1:]):
            offers = choose_items(n, pool, {rarity: {'value': 1}}, exclude_pool=excluded)
            if len(offers) < n:
                return []
            result.extend(offers)
        return result

    def reveal_pack(self):
        pack = self.pending_pack
        save_system.checkpoint()
        screens.open_pack(pack['items'], pygame.Vector2(pack['start']), pack['kind'], pack['amount'],
                          self.textures[pack['sprite']])
        self.pending_pack = None
        save_system.checkpoint()

    def shop_screen(self, _shop=None):
        clock = pygame.time.Clock()
        dt = 1 / self.config.fps
        self.ui.change_mode("shop")
        if _shop is None:
            self.stock_shop()
            if self.boss:
                self.ui.arrival = pygame.time.get_ticks()
                self.sound.play('alarm', 'ui')
        else:
            self.shop = _shop
        shop = self.shop
        save_system.checkpoint()
        rules.prices()
        if self.pending_pack:
            self.reveal_pack()
            clock.tick()
        message = ""
        visual_effects = []
        while True:
            for event in pygame.event.get():
                ui_return = self.ui.handle_event(event)
                if ui_return is not None:
                    if ui_return == 'reroll':
                        if rules.affordable(self.reroll_cost):
                            self.money -= self.reroll_cost
                            if self.flags['reroll_mode'] == 'm':
                                self.reroll_cost *= self.config.reroll_next
                            else:
                                self.reroll_cost += self.flags["reroll_start_cost"]
                            self.stock_shop(reroll=True)
                            self.sound.play('reroll')
                            save_system.checkpoint()
                    else:
                        save_system.checkpoint()
                        return ui_return, shop
                if event.type == pygame.QUIT:
                    self.quit()
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        choice = screens.overlay_menu(self.screen, "ui.text.pause",
                                                      ["ui.button.resume", "ui.button.settings", "ui.button.main"])
                        if choice == "ui.button.main":
                            save_system.checkpoint()
                            return 'menu', shop
                        if choice == "ui.button.settings":
                            screens.settings_menu()
                        _ = clock.tick(self.config.fps)
                    elif event.key == pygame.K_RETURN:
                        save_system.checkpoint()
                        return "continue", shop
                item = shop.handle_event(event)
                if item is not None:
                    success = True
                    if rules.affordable(item.properties["buy_price"]):
                        if item.properties["type"] in ["card", "buildable"]:
                            if self.inventory.add_item(item):
                                shop.remove_item(item)
                                rules.purchase(item)
                                message = format_text("ui.message.purchased", item.name, item.properties['buy_price'])
                            else:
                                message = loc("ui.message.not_enough_space")
                                success = False
                        elif item.properties["type"] == "immediate":
                            if item.use():
                                visual_effects.append(DisappearingItem(item, 0.3))
                                shop.remove_item(item)
                                rules.purchase(item)
                                message = format_text("ui.message.purchased", item.name, item.properties['buy_price'])
                            else:
                                message = format_text("ui.message.not_purchased", item.name)
                                success = False
                        elif item.properties["type"] == "pack":
                            props = item.properties
                            cards = self.pack_contents(props)
                            if not cards:
                                self.sound.play('buzz_low')
                                message = loc('ui.message.empty_pack')
                                continue
                            rules.purchase(item)
                            shop.remove_item(item)
                            self.pending_pack = dict(items=cards, start=tuple(item.pos), kind=props['kind'],
                                                     amount=min(len(cards), props['amount'][0]),
                                                     sprite=props['sprite'] + '_opening')
                            self.reveal_pack()
                            clock.tick()
                    else:
                        message = format_text("ui.message.not_enough_money", item.name)
                        success = False
                    if success:
                        self.sound.play("coins-")
                        save_system.checkpoint()
                    else:
                        self.sound.play("buzz_low")
                ret = self.inventory.handle_event(event)
                if ret:
                    if "try_selling" in ret and self.inventory.sell_item(ret["try_selling"]):
                        visual_effects.append(DisappearingItem(ret["try_selling"], 0.1))
                        message = format_text("ui.message.sold", ret['try_selling'].name,
                                              ret['try_selling'].properties['price'])
                        self.sound.play("coins+")
                    elif "try_using" in ret:
                        item = ret["try_using"]
                        if item.usable("shop") and item.use():
                            self.inventory.remove_item(item)
                            visual_effects.append(DisappearingItem(item, 0.1))
                        else:
                            self.sound.play('buzz_low')
                    save_system.checkpoint()

            design.background(self.screen)

            design.shop_chrome(self.screen)
            big_font = pygame.font.Font(fontfile, 36)
            header = big_font.render(loc("ui.text.shop"), False, (255, 255, 255))
            self.screen.blit(header, (self.config.shop_pos[0] + 50, self.config.shop_pos[1]))

            if message:
                msg_text = design.fitted(message, 24, 680, design.GOLD)
                self.screen.blit(msg_text, (355, 604))

            shop.update(dt)
            shop.draw(self.screen, tooltips=False)
            for item in shop.items:
                design.label(self.screen, '$ ' + str(item.properties['buy_price']),
                             (item.rect.centerx, item.rect.bottom + 9), 16, design.price_color(item.properties), True)

            self.ui.draw(self.screen, tooltips=False)
            self.ui.update(dt)

            self.inventory.update(dt)
            self.inventory.draw(self.screen, tooltips=False)

            for effect in visual_effects[:]:
                effect.update(dt)
                effect.draw(self.screen)
                if effect.is_dead():
                    visual_effects.remove(effect)

            for layer in (self.ui, shop, self.inventory):
                layer.context.draw(self.screen)
            if screens.tutorial('shop'):
                clock.tick()
            if self.round == 2 and self.boss and self.ui.arrival is None and screens.tutorial('boss'):
                clock.tick()
            display_screen(self.screen)
            dt = clock.tick(self.config.fps) / 1000
            self.real_fps = clock.get_fps()

    def directional(self, item):
        p = item.properties
        return p['type'] == 'buildable' and self.config.objects_settings[p['object_type']][p['class']].get('directional')

    def field_modification_screen(self):
        clock = pygame.time.Clock()
        self.ui.change_mode("field_modification")
        self.field.cancel()
        save_system.checkpoint()
        dt = 1.0 / (self.real_fps if self.real_fps > 1 else self.config.fps)

        while True:
            for event in pygame.event.get():
                if self.field.placement and event.type != pygame.QUIT:
                    if ((event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE) or
                            (event.type == pygame.MOUSEBUTTONDOWN and event.button == 3)):
                        self.field.cancel()
                    elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                        self.field.aim(mouse_scale(event.pos))
                        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                            item = self.field.placement[0]
                            if self.field.place(item):
                                self.inventory.remove_item(item)
                                self.sound.play('install')
                                save_system.checkpoint()
                            self.field.cancel()
                    continue
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    chosen = self.inventory.chosen_item
                    cursor = pygame.Vector2(mouse_scale(event.pos))
                    if chosen is not None and pygame.Rect(self.field.position, self.config.field_size).collidepoint(cursor):
                        item = self.inventory.items[chosen]
                        if self.directional(item):
                            item.offset = item.pos - cursor
                            if not self.field.anchor(item):
                                self.sound.play('buzz_low')
                            self.inventory.context.set_visibility(False)
                            continue
                ui_return = self.ui.handle_event(event)
                if ui_return is not None:
                    self.field.cancel()
                    save_system.checkpoint()
                    return {"continue": "continue", "field_setup": "back"}[ui_return]
                match event.type:
                    case pygame.QUIT:
                        self.quit()
                    case pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE:
                            choice = screens.overlay_menu(self.screen, "ui.text.pause", [
                                "ui.button.resume", "ui.button.settings", "ui.button.main"])
                            if choice == "ui.button.main":
                                save_system.checkpoint()
                                return 'menu'
                            if choice == "ui.button.settings":
                                screens.settings_menu()
                            _ = clock.tick(self.config.fps)
                        elif event.key == pygame.K_RETURN:
                            return "continue"
                ret = self.inventory.handle_event(event)
                if ret:
                    if "try_selling" in ret and self.inventory.sell_item(ret["try_selling"]):
                        self.sound.play("coins+")
                    elif "try_using" in ret:
                        item = ret["try_using"]
                        placed = False
                        if item.properties["type"] == "buildable":
                            cursor = mouse_scale(getattr(event, 'pos', pygame.mouse.get_pos()))
                            item.offset = item.pos - pygame.Vector2(cursor)
                            if self.directional(item):
                                if not self.field.anchor(item):
                                    self.field.cancel()
                                    self.sound.play('buzz_low')
                                continue
                            placed = self.field.place(item)
                        elif item.usable('field_modification'):
                            placed = self.field.delete(mouse_scale(getattr(event, 'pos', pygame.mouse.get_pos())), notify=False)
                        if placed:
                            self.inventory.remove_item(item)
                            if item.properties["type"] != "buildable":
                                self.callback('destroyed')
                            self.sound.play('install')
                        else:
                            self.sound.play('buzz_low')
                    if 'try_using' in ret or 'try_selling' in ret:
                        save_system.checkpoint()
                    if "hovering" in ret:
                        item = ret["hovering"]
                        self.field.hovered_item = item
                    else:
                        self.field.hovered_item = None
                else:
                    self.field.hovered_item = None
            design.background(self.screen)
            self.ui.draw(self.screen, tooltips=False)
            self.ui.update(dt)
            self.screen.blit(self.field.draw(), self.field.position)
            self.inventory.update(dt)
            self.inventory.draw(self.screen, tooltips=False)
            self.ui.context.draw(self.screen)
            self.inventory.context.draw(self.screen)
            if screens.tutorial('field_modification'):
                clock.tick()
            display_screen(self.screen)
            dt = clock.tick(self.config.fps) / 1000
            self.real_fps = clock.get_fps()

    def quit(self):
        if self.in_run:
            save_system.checkpoint()
        pygame.quit()
        raise SystemExit

    def new_run(self):
        self.config = Config(self.config)
        self.ui = Ui()
        self.inventory = PlayerInventory()
        self.field = Field()
        self.flags = self.config.start_flags.copy()
        self.boss = None
        self.stats = dict(hits=0, best=0, score=0)
        self.relaying = False
        self.money = self.round = 0
        self.score_needed = self.config.score_for_round(0)
        self.shop = self.pending_pack = None
        self.reroll_cost = self.flags['reroll_start_cost']
        self.round_instance = PinballRound()

    def play_run(self):
        self.in_run = True
        mode = self.ui.mode
        while True:
            if mode in ('round', 'round_finishable'):
                self.shop = None
                result, score = self.round_instance.run()
                if result != 'round_over':
                    break
                if screens.round_results_overlay(score, self.score_needed) == 'lose':
                    break
                mode = 'results'
            if mode == 'results':
                if self.round + 1 == len(self.config.min_score):
                    self.in_run = False
                    if screens.ticket_screen() == 'claim':
                        save_system.checkpoint(delete=True)
                        break
                    self.in_run = True
                self.round += 1
                self.boss = random.choice(self.config.bosses) if (self.round + 1) % 3 == 0 else None
                self.score_needed = self.config.score_for_round(self.round)
                self.reroll_cost = self.flags['reroll_start_cost']
                self.shop = None
                mode = 'shop'
            if mode == 'field_modification':
                result = self.field_modification_screen()
            else:
                result, self.shop = self.shop_screen(self.shop)
            if result == 'menu':
                break
            if result == 'continue':
                self.field.hovered_item = self.field.hovered_object = None
                self.round_instance = PinballRound()
                mode = 'round'
            else:
                mode = 'field_modification' if result == 'field_setup' else 'shop'
        self.in_run = False

    def run(self):
        self.new_run()
        if not self.tutorial_seen:
            screens.offer_tutorial()
        while True:
            self.cont = save_system.load()
            choices = ["ui.button.start", "ui.button.help", "ui.button.settings", "ui.button.exit"]
            if self.cont:
                choices.insert(0, "ui.button.continue")
            choice = screens.overlay_menu(self.screen, "ui.text.main", choices)
            if choice == "ui.button.exit":
                break
            if choice == "ui.button.settings":
                screens.settings_menu()
            elif choice == "ui.button.help":
                screens.help_screen()
            else:
                if choice == "ui.button.start":
                    if self.cont and screens.overlay_menu(self.screen, 'ui.text.replace',
                            ['ui.button.back', 'ui.button.start']) != 'ui.button.start':
                        continue
                    self.new_run()
                self.play_run()
        pygame.quit()
