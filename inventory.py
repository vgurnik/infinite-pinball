from copy import deepcopy
import math
import pygame
from game_effects import ContextWindow, draw_aura
from utils.text import multiline, loc, multiline_in_rect
from utils.textures import mouse_scale
import effects
import mechanics
import rules
from config import fontfile
import game_context
import design


class InventoryItem:
    def __init__(self, properties=None, sprite=None, target_position=(0, 0), card_size=(120, 160),
                 init_pos=None, for_buildable=None):
        if properties is None:
            properties = {}
        self.sprite = sprite
        self.properties = deepcopy(properties)
        self.name = properties["name"]
        if self.properties.get("type") == "buildable":
            if hasattr(for_buildable, "copy"):
                self.buildable_sprite = for_buildable.copy()
            else:
                self.buildable_sprite = for_buildable
        self.properties["buy_price"] = properties.get("price", 0)
        # If no initial position is provided, start at the target position.
        self.pos = pygame.math.Vector2(init_pos if init_pos is not None else target_position)
        self.target_position = pygame.math.Vector2(target_position)
        self.card_size = card_size
        self.rect = pygame.Rect(self.pos.x, self.pos.y, card_size[0], card_size[1])
        self.flags = properties.get("flags", {}).copy()
        self.effects = [{
            **effect,
            "name": effect.get("effect", None),
            "effect": effects.get_card_function(effect.get("effect", None)),
            "negative_effect": effects.get_card_function(effect.get("effect", None), negative=True),
            "trigger": effect.get("trigger", "*" if "on_tags" in effect else "use"),
            "usage": effect.get("usage", "passive"),
            "is_negative": effect.get("negative", False),
            "duration": effect.get("duration", 0),
            "params": effect.get("params", []).copy()
        } for effect in properties.get("effects", [])]
        self.active = False
        self.duration = 0
        self.dragging = False
        self.highlighted = False
        self.visibility = True

    @classmethod
    def from_catalog(cls, properties, position=(0, 0)):
        game = game_context.game
        part = None
        sprite = game.textures.get(properties.get("sprite"))
        if properties["type"] == "buildable":
            definition = game.config.objects_settings[properties["object_type"]][properties["class"]]
            part = game.textures[definition["texture"]]
            sprite = game.textures["buildable_pack"]
        return cls(properties, sprite, position, for_buildable=part)

    @property
    def tags(self):
        return mechanics.tags(self)

    def usable(self, mode):
        if self.properties.get('type') != 'card':
            return False
        return any(e['usage'] == 'active' for e in self.effects) and mode in self.properties.get('modes', ['round'])

    def use(self):
        """activate all usage:active trigger:use\n
        recall all usage:passive trigger:use (=self.sell) is assumed to be called too"""

        called = []
        for effect in self.effects:
            if effect["usage"] == "active" and effect["trigger"] == "use":
                if effects.call(effect, card=self):
                    called.append(effect)
                else:
                    break
        else:
            self.active = True
            self.duration = max((e["duration"] for e in self.effects), default=0)
            return True
        for effect in called:
            if not effects.recall(effect, card=self):
                raise RuntimeError("Failed to recall just called effect (?) probably a design error")
        return False

    def end_use(self):
        """recall all usage:active trigger:use"""
        for effect in self.effects:
            if effect["usage"] == "active" and effect["trigger"] == "use":
                if not effects.recall(effect, card=self):
                    raise RuntimeError("Failed to recall lasting effect (?) probably a design error")
        return True

    def add(self, negative=None):
        """activate all usage:passive trigger:use"""
        if negative is None:
            if not self.add(negative=False):
                return False
            if self.add(negative=True):
                return True
            self.sell(negative=False, rollback=True)
            return False
        called = []
        for effect in self.effects:
            if negative and effect["is_negative"] or not negative and not effect["is_negative"]:
                if effect["usage"] == "passive" and effect["trigger"] == "use":
                    if effects.call(effect, card=self):
                        called.append(effect)
                    else:
                        break
        else:
            return True
        for effect in called:
            if not effects.recall(effect, card=self):
                raise RuntimeError("Failed to recall just called effect (?) probably a design error")
        return False

    def sell(self, negative=None, *, rollback=False):
        """recall all usage:passive trigger:use"""
        if negative is None:
            return self.sell(negative=True) and self.sell(negative=False)
        recalled = []
        called = []
        for effect in self.effects:
            if negative and effect["is_negative"] or (not negative and not effect["is_negative"]):
                if effect["usage"] == "passive" and effect["trigger"] == "use":
                    if effects.recall(effect, card=self):
                        recalled.append(effect)
                    else:
                        break
                if not rollback and effect["trigger"] == "sell":
                    if effects.call(effect, card=self):
                        called.append(effect)
                    else:
                        break
        else:
            return True
        for effect in recalled:
            if not effects.call(effect, card=self):
                raise RuntimeError("Failed to call just recalled effect (?) probably a design error")
        for effect in called:
            if not effects.recall(effect, card=self):
                raise RuntimeError("Failed to call just recalled effect (?) probably a design error")
        return False

    def update(self, dt):
        if not self.dragging:
            # Smoothly move toward the target position.
            self.pos += (self.target_position - self.pos) * min(10 * dt, 1)
            if not self.rect.collidepoint(mouse_scale(pygame.mouse.get_pos())):
                self.highlighted = False
        self.rect.topleft = (int(self.pos.x), int(self.pos.y))

    def draw(self, surface):
        if not self.visibility:
            return
        rect = self.rect
        shaped = self.properties.get('sprite') in design.SPECIAL_SHAPES
        if not shaped and self.properties.get("type") not in ("buildable", "immediate"):
            pygame.draw.rect(surface, (4, 9, 20), rect.move(0, 4))
        if self.highlighted:
            pygame.draw.rect(surface, design.CYAN, rect.inflate(4, 4), 2)
        # If an image is provided, draw the scaled image.
        if self.sprite:
            if self.properties.get("type") == "buildable":
                center = self.rect.center
                if hasattr(self.buildable_sprite, "texture"):
                    texture_size = self.buildable_sprite.texture.get_size()
                else:
                    texture_size = self.buildable_sprite.sprites[0].texture.get_size()
                # scale = self.card_size[0] * 0.5 / texture_size[0]         # if I want to normalize to card size
                scale = 2 * rect.height / 160
                texture_size = (int(texture_size[0] * scale), int(texture_size[1] * scale))
                self.buildable_sprite.draw(surface, (center[0] - texture_size[0]//2,
                                                     center[1] - texture_size[1]//2), texture_size)
                self.sprite.draw(surface, rect.topleft, rect.size)
            else:
                self.sprite.draw(surface, rect.topleft, rect.size)
        else:
            # Draw a simple card background.
            match self.properties["type"]:
                case "immediate":
                    color = (255, 100, 100)
                case "buildable":
                    color = (100, 100, 255)
                case "pack":
                    color = (100, 255, 100)
                case _:
                    color = (200, 200, 200)
            pygame.draw.rect(surface, color, rect)
            pygame.draw.rect(surface, (255, 255, 255), rect, 2)
            # Draw the item name centered at the top of the card.
            font = pygame.font.Font(fontfile, 20)
            text_surface = multiline_in_rect(loc(self.name), font, rect, (0, 0, 0))
            x = rect.x + (rect.width - text_surface.get_width()) / 2
            y = rect.y + 5
            surface.blit(text_surface, (x, y))


        if self.properties.get('type') == 'pack':
            amount = self.properties['amount']
            if amount[0] > 1 or amount[1] > 4:
                badge = 'x' + str(amount[0]) if amount[0] > 1 else 'XL'
                design.panel(surface, (rect.right-39, rect.y+8, 42, 26), design.GOLD)
                design.label(surface, badge, (rect.right-18, rect.y+21), 18, design.GOLD, True)
        if getattr(self, 'aura_style', None) != 'riff':
            draw_aura(self, surface)
        if self.active:
            max_left = 0
            for effect in self.effects:
                max_left = max(max_left, effect["duration"])
            angle = int(360 * (1 - max_left / self.duration)) if self.duration > 0 else 0
            if angle > 0:
                overlay = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
                center = (rect.width // 2, rect.height // 2)
                radius = (rect.width ** 2 + rect.height ** 2) ** 0.5 / 2
                points = [center]
                for a in range(-90, -90 + angle + 1, 1):
                    rad = math.radians(a)
                    x = center[0] + radius * math.cos(rad)
                    y = center[1] + radius * math.sin(rad)
                    points.append((x, y))

                pygame.draw.polygon(overlay, (0, 0, 0, 100), points)
                surface.blit(overlay, rect.topleft)
            if max_left > 0:
                design.panel(surface, (rect.right-48,rect.y+4,46,26), design.GOLD)
                design.label(surface, str(math.ceil(max_left)), (rect.right-25,rect.y+17), 18, design.GOLD, True)


class Inventory:
    """
    Base Inventory class for an arbitrary shaped table.
    In this version, items are considered immutable – they follow a fixed layout.
    """
    def __init__(self):
        self.items = []
        self.dragging_item = None
        self.clicked_item = None
        self.context = ContextWindow()

    def collect_names(self):
        return [item.name for item in self.items]

    def add_item(self, item: InventoryItem):
        self.items.append(item)

    def remove_item(self, item: InventoryItem):
        if item in self.items:
            self.items.remove(item)
            if self.dragging_item is item:
                self.dragging_item = None
                item.dragging = False
                item.visibility = True
            self.context.set_visibility(False)

    def update(self, dt):
        for item in self.items:
            item.update(dt)

    def draw(self, surface, *, tooltips=True):
        for item in self.items:
            if not item.dragging:
                item.draw(surface)
        if self.dragging_item is not None:
            self.dragging_item.draw(surface)
        if tooltips:
            self.context.draw(surface)

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:  # left click
                mouse_pos = mouse_scale(getattr(event, "pos", pygame.mouse.get_pos()))
                for item in reversed(self.items):
                    if item.rect.collidepoint(mouse_pos):
                        self.clicked_item = item
                        return None
        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button == 1:  # left click
                mouse_pos = mouse_scale(getattr(event, "pos", pygame.mouse.get_pos()))
                clicked, self.clicked_item = self.clicked_item, None
                for item in reversed(self.items):
                    if item.rect.collidepoint(mouse_pos) and item == clicked:
                        self.context.set_visibility(False)
                        self.clicked_item = None
                        return item
        elif event.type == pygame.MOUSEMOTION:
            mouse_pos = mouse_scale(getattr(event, "pos", pygame.mouse.get_pos()))
            for item in self.items:
                item.highlighted = False
            for item in reversed(self.items):
                if item.rect.collidepoint(mouse_pos):
                    item.highlighted = True
                    self.context.update(mouse_pos, 'description', item)
                    self.context.set_visibility(True)
                    break
            else:
                self.context.set_visibility(False)
        return None


class PackInventory(Inventory):
    def __init__(self, width=400, slot_margin=10):
        super().__init__()
        self.position = pygame.math.Vector2(game_context.game.config.pack_opening_pos)
        self.width = width
        self.slot_margin = slot_margin

    def recalculate_targets(self):
        if len(self.items) == 0:
            return
        # Arrange items horizontally.
        spacing = min(150. + self.slot_margin, self.width / len(self.items))
        for index, item in enumerate(self.items):
            target_x = self.position.x + index * spacing
            target_y = self.position.y
            item.target_position = pygame.math.Vector2(target_x, target_y)


class PlayerInventory(Inventory):
    """
    Inherited PlayerInventory class where items are permutable.
    Items are ordered column first and can be dragged to re-order.
    """
    def __init__(self, slot_height=170, slot_margin=10, overrides=None):
        super().__init__()
        self.config = game_context.game.config
        self.position = pygame.math.Vector2(self.config.ui_inventory_pos)
        self.width = self.config.ui_width
        self.height = self.config.ui_inventory_height
        self.pending_item = None
        self.rows = self.config.inventory_size
        self.columns = 1
        self.column_counts = [0]
        self.extra_slots = 0
        self.deletion_zone = pygame.Rect(self.config.ui_deletion_pos, self.config.ui_deletion_size)
        self.chosen_item = None
        self.explicit = False
        if overrides is not None:
            self.position = pygame.math.Vector2(overrides.get("pos", self.position))
            self.width = overrides.get("width", self.width)
            self.height = overrides.get("height", self.height)
            self.max_size = overrides.get("max_size", self.max_size)
            self.explicit = True
            self.deletion_zone = None
        self.slot_height = slot_height
        self.slot_margin = slot_margin

    @property
    def max_size(self):
        return self.rows * self.columns + self.extra_slots

    @max_size.setter
    def max_size(self, value):
        self.extra_slots = int(value) - self.rows * self.columns

    def resize(self, difference, axis='slots'):
        attr = {'slots': 'extra_slots', 'rows': 'rows', 'columns': 'columns'}[axis]
        value = getattr(self, attr) + difference
        if axis != 'slots' and value < 1:
            return False
        setattr(self, attr, value)
        self.recalculate_targets()
        return True

    def capacities(self):
        per, remainder = divmod(max(self.max_size, len(self.items)), self.columns)
        return [per + (i < remainder) for i in range(self.columns)]

    def layout(self):
        """Column lengths partition the existing item list without any null cards."""
        limits = self.capacities()
        counts = (self.column_counts + [0]*self.columns)[:self.columns]
        counts = [min(n, limit) for n, limit in zip(counts, limits)]
        if sum(counts) > len(self.items):
            counts = [0]*self.columns
        remaining = len(self.items) - sum(counts)
        for col, n in enumerate(counts):
            add = min(remaining, limits[col]-n)
            counts[col] += add
            remaining -= add
        return counts

    def cells(self):
        return [(col,row) for col,n in enumerate(self.layout()) for row in range(n)]

    def free_cell(self):
        return next(((i,n) for i,(n,capacity) in enumerate(zip(self.layout(),self.capacities()))
                     if n < capacity), None)

    def move_to(self, item, col, row):
        counts = self.layout()
        selected = self.items[self.chosen_item] if self.chosen_item is not None else None
        index = self.items.index(item)
        old, _ = self.cells()[index]
        if not self.capacities()[col]:
            return
        if old != col and counts[col] >= self.capacities()[col]:
            j = sum(counts[:col]) + min(row,counts[col]-1)
            self.items[index], self.items[j] = self.items[j], item
        else:
            self.items.pop(index)
            counts[old] -= 1
            self.items.insert(sum(counts[:col]) + min(row,counts[col]), item)
            counts[col] += 1
        self.column_counts = counts
        if selected is not None:
            self.chosen_item = self.items.index(selected)
        self.recalculate_targets()

    def find(self, source=None, scope='inventory', tags=None, *, prospective=False):
        if scope == 'inventory':
            return [item for item in self.items if item is not source and mechanics.matches(item.tags, tags)]
        cells = self.cells()
        if source in self.items:
            origin = cells[self.items.index(source)]
        elif source is not None and (source is self.pending_item or prospective):
            origin = self.free_cell()
        else:
            return []
        if origin is None:
            return []
        found = []
        for (x,y), item in zip(cells,self.items):
            dx,dy = x-origin[0], y-origin[1]
            if abs(dx)+abs(dy) == 1 and scope in ('adjacent','horizontal' if dx else 'vertical'):
                if mechanics.matches(item.tags, tags):
                    found.append(item)
        return found

    def column_center(self, col):
        gap = min(120, (self.width-30)/self.columns)
        return self.position.x + (self.width-30)/2 + (col-(self.columns-1)/2)*gap

    def slot_rects(self):
        if self.explicit:
            count = len(self.items)
            step = min(170, self.height / max(1, count))
            height = max(4, int(min(160, step-6)))
            return [pygame.Rect(self.position.x, self.position.y + i*step, int(height*.75), height)
                    for i in range(count)]
        counts = self.layout()
        rows = max(1, max(counts))
        gap = min(120, (self.width-30)/self.columns)
        h = max(6, int(min(144, (gap-7)*4/3, self.height/(1+(rows-1)*.59))))
        w = int(h*.75)
        step = min(h+8, (self.height-h)/max(1,rows-1))
        if rows >= 3:
            step = (self.height-h)/(rows-1)
        slots, empty = [], []
        for col,(n,limit) in enumerate(zip(counts,self.capacities())):
            x = round(self.column_center(col)-w/2)
            for row in range(n):
                slots.append(pygame.Rect(x,round(self.position.y+row*step),w,h))
            if n < limit:
                start = slots[-1].bottom+6 if n else self.position.y
                end = self.position.y+self.height
                band = (end-start)/(limit-n)
                for j in range(limit-n):
                    if band >= 18:
                        rect = pygame.Rect(x,round(start+j*band),w,int(band)-4)
                    else:
                        # When artwork fills the column, keep only tiny vacancy marks below it.
                        rect = pygame.Rect(round(self.column_center(col)+(j-(limit-n-1)/2)*9)-3,end+2,6,6)
                    empty.append(rect)
        return slots + empty

    def recalculate_targets(self):
        self.column_counts = self.layout()
        if not self.items:
            self.chosen_item = None
        elif self.chosen_item is not None:
            self.chosen_item = min(self.chosen_item, len(self.items)-1)
        for item, slot in zip(self.items, self.slot_rects()):
            item.card_size = item.rect.size = slot.size
            item.target_position = pygame.Vector2(slot.topleft)

    def add_item(self, item: InventoryItem):
        if self.explicit:
            super().add_item(item)
            self.recalculate_targets()
            return True
        # Do not fire acquisition callbacks on a full hand unless the item can add slots.
        if len(self.items) >= self.max_size and not any(e["name"] == "inventory_size" for e in item.effects):
            return False
        # A passive acquisition may query neighbors at its prospective slot.
        self.pending_item = item
        try:
            return self._acquire(item)
        finally:
            self.pending_item = None

    def _acquire(self, item):
        if not item.add(negative=False):
            return False
        if len(self.items) < self.max_size:
            if not item.add(negative=True):
                item.sell(negative=False, rollback=True)
                return False
            counts = self.layout()
            col, row = self.free_cell()
            index = sum(counts[:col])+row
            self.items.insert(index, item)
            if self.chosen_item is not None and index <= self.chosen_item:
                self.chosen_item += 1
            counts[col] += 1
            self.column_counts = counts
            self.recalculate_targets()
            if item.properties["rarity"] != "negative" and item.properties["price"] > 1:
                item.properties["price"] = max(item.properties["price"] // 2, 1)
            return True
        item.sell(negative=False, rollback=True)
        return False

    def add_bundle(self, items):
        acquired = []
        for item in items:
            price = item.properties["price"]
            if not self.add_item(item):
                for previous, original in reversed(acquired):
                    self.remove_item(previous, rollback=True)
                    previous.properties["price"] = original
                return False
            acquired.append((item, price))
        return True

    def remove_item(self, item: InventoryItem, *, rollback=False):
        if item not in self.items:
            return False
        if self.explicit:
            super().remove_item(item)
            self.recalculate_targets()
            return True
        game = game_context.game
        if not rollback:
            if (item.flags.get('count', 0) < item.properties.get('unlock_at', 0)
                    or ('credit' in item.tags and game.money < 0)
                    or ('audit' in item.tags and game.money < -item.properties['price'])):
                self.context.update(item.rect.midright, 'text', 'design.blocked')
                self.context.set_visibility(True)
                game.sound.play('buzz_low')
                return False
        index = self.items.index(item)
        counts = self.layout()
        counts[self.cells()[index][0]] -= 1
        overflow = max(0, len(self.items) - self.max_size)
        if not item.sell(negative=False, rollback=rollback):
            return False
        if len(self.items) - 1 <= self.max_size + overflow and item.sell(negative=True, rollback=rollback):
            super().remove_item(item)
            self.column_counts = counts
            if self.chosen_item is not None and self.chosen_item > index:
                self.chosen_item -= 1
            self.recalculate_targets()
            if game.round_instance:
                game.round_instance.sequences.prune()
            if 'markup' in item.tags or 'discount' in item.tags:
                rules.prices()
            return True
        item.add(negative=False)
        return False

    def sell_item(self, item):
        if not self.remove_item(item):
            return False
        game = game_context.game
        game.money += item.properties['price']
        if item.properties['type'] == 'buildable':
            game.callback('part_sold', [item])
        return True

    def _over(self, item, point):
        return item.rect.collidepoint(point)

    def draw_grid(self, surface):
        slots = self.slot_rects()
        layer = pygame.Surface((self.width, self.height+10), pygame.SRCALPHA)
        cells = self.cells() + [(col,row) for col,(n,limit) in enumerate(zip(self.layout(),self.capacities()))
                                for row in range(n,limit)]
        for i, (slot,(col,row)) in enumerate(zip(slots,cells)):
            color = design.VIOLET if col or row >= self.config.inventory_size else design.CYAN
            empty = i >= len(self.items)
            rect = slot.move(-self.config.ui_pos[0], -self.position.y+5)
            if slot.h < 18:
                pygame.draw.line(layer, (*color,65), (rect.x,rect.y), (rect.right-2,rect.y))
                continue
            if not empty:
                rect.inflate_ip(4,4)
            pygame.draw.rect(layer, (*design.INK, 46), rect, border_radius=4)
            pygame.draw.rect(layer, (*color, 29), rect, 1, 4)
            for x, sign in ((rect.left+3, 1), (rect.right-4, -1)):
                pygame.draw.lines(layer, (*color, 59), False,
                                  [(x, rect.top+9), (x, rect.top+3), (x+sign*6, rect.top+3)], 1)
            if empty or self.items[i].dragging:
                x, y = rect.center
                pygame.draw.line(layer, (*color, 68), (x-3,y), (x+3,y), 1)
                pygame.draw.line(layer, (*color, 68), (x,y-3), (x,y+3), 1)
        surface.blit(layer, (self.config.ui_pos[0], self.position.y-5))

    def handle_event(self, event):
        if self.explicit:
            if event.type == pygame.MOUSEMOTION:
                super().handle_event(event)
            return None
        mouse_pos = mouse_scale(getattr(event, "pos", pygame.mouse.get_pos()))
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            # Iterate in reverse so that top-most drawn items are prioritized.
            for item in reversed(self.items):
                if self._over(item, mouse_pos):
                    item.dragging = True
                    self.dragging_item = item
                    item.offset = pygame.math.Vector2(item.pos) - pygame.math.Vector2(mouse_pos)
                    break
        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button == 1 and self.dragging_item:
                self.dragging_item.dragging = False
                self.dragging_item.visibility = True
                in_question = self.dragging_item
                in_question.pos = pygame.Vector2(mouse_pos) + in_question.offset
                i = self.items.index(in_question)
                if in_question.pos.distance_to(in_question.target_position) < 12:
                    self.chosen_item = None if self.chosen_item == i else i
                elif mouse_pos[0] <= self.config.ui_pos[0] + self.width:
                    col = min(range(self.columns), key=lambda c: abs(mouse_pos[0]-self.column_center(c)))
                    occupied = [slot for slot,(c,_) in zip(self.slot_rects(), self.cells()) if c == col]
                    row = sum(slot.top <= mouse_pos[1] for slot in occupied)-1
                    if occupied and mouse_pos[1] > occupied[-1].centery:
                        row = len(occupied)
                    self.move_to(in_question, col, max(0,row))
                self.recalculate_targets()
                self.dragging_item = None
                if self.deletion_zone.collidepoint(mouse_pos):
                    self.context.set_visibility(False)
                    return {"try_selling": in_question}
                if mouse_pos[0] > self.config.ui_pos[0] + self.width and in_question.properties["type"] in ["card", "buildable"]:
                    self.context.set_visibility(False)
                    return {"try_using": in_question}
            if event.button in [2, 3]:
                for item in reversed(self.items):
                    if self._over(item, mouse_pos):
                        if event.button == 2:
                            self.context.set_visibility(False)
                            return {"try_selling": item}
                        if event.button == 3 and item.properties["type"] == "card":
                            self.context.set_visibility(False)
                            return {"try_using": item}
                        break
                if self.chosen_item is not None and self.chosen_item < len(self.items):
                    if event.button == 2:
                        return {"try_selling": self.items[self.chosen_item]}
                    if event.button == 3:
                        return {"try_using": self.items[self.chosen_item]}
        elif event.type == pygame.KEYDOWN:
            if self.chosen_item is not None and self.chosen_item < len(self.items):
                if event.key == pygame.K_TAB:
                    return {"try_selling": self.items[self.chosen_item]}
                if event.key == pygame.K_LSHIFT:
                    return {"try_using": self.items[self.chosen_item]}
            if event.key == pygame.K_q:
                if not self.items:
                    self.chosen_item = None
                elif self.chosen_item is None:
                    self.chosen_item = 0
                else:
                    self.chosen_item = (self.chosen_item - 1) % len(self.items)
            if event.key == pygame.K_e:
                if not self.items:
                    self.chosen_item = None
                elif self.chosen_item is None:
                    self.chosen_item = len(self.items) - 1
                else:
                    self.chosen_item = (self.chosen_item + 1) % len(self.items)
            self.recalculate_targets()
        elif event.type == pygame.MOUSEWHEEL:
            if not self.items:
                self.chosen_item = None
                return None
            if event.y > 0:
                if self.chosen_item is None and len(self.items) > 0:
                    self.chosen_item = 0
                else:
                    self.chosen_item = (self.chosen_item - 1) % len(self.items)
            else:
                if self.chosen_item is None and len(self.items) > 0:
                    self.chosen_item = len(self.items) - 1
                else:
                    self.chosen_item = (self.chosen_item + 1) % len(self.items)
            self.recalculate_targets()
        elif event.type == pygame.MOUSEMOTION:
            if self.dragging_item:
                self.dragging_item.visibility = True
                self.dragging_item.pos = pygame.math.Vector2(mouse_pos) + self.dragging_item.offset
                if self.dragging_item.properties["type"] == "buildable" and mouse_pos[0] > self.width \
                        and game_context.game.ui.mode == 'field_modification':
                    self.context.set_visibility(False)
                    self.dragging_item.visibility = False
                    return {"hovering": self.dragging_item}
            for item in self.items:
                item.highlighted = False
            for item in reversed(self.items):
                if self._over(item, mouse_pos) and item != self.dragging_item:
                    item.highlighted = True
                    self.context.update((self.config.ui_pos[0] + self.width, mouse_pos[1]), 'description', item)
                    self.context.set_visibility(True)
                    break
            else:
                if self.dragging_item is not None and self._over(self.dragging_item, mouse_pos):
                    self.dragging_item.highlighted = True
                    self.context.update(mouse_pos, 'description', self.dragging_item)
                    self.context.set_visibility(True)
                else:
                    self.context.set_visibility(False)
            if self.deletion_zone.collidepoint(mouse_pos) and self.dragging_item:
                self.context.update(mouse_pos, 'sell', self.dragging_item.properties['price'])
                self.context.set_visibility(True)

    def draw(self, surface, *, tooltips=True):
        if self.deletion_zone is not None:
            design.panel(surface, self.deletion_zone, design.RED)
            x, y = self.deletion_zone.center
            design.label(surface, loc('design.sell'), (x, y-21), 26, design.RED, True)
            design.label(surface, loc('ui.text.sell_zone'), (x, y+7), 18, design.TEXT, True)
            design.label(surface, 'TAB  /  MMB', (x, y+33), 16, design.MUTED, True)
            self.draw_grid(surface)
            design.label(surface, f'{len(self.items)} / {self.max_size}',
                         (self.position.x, self.position.y - 24), 16)
            focus = next((item for item in self.items if item.highlighted and not item.dragging), None)
            selected = self.items[self.chosen_item] if self.chosen_item is not None else None
            focus = focus or selected
            for item in self.items:
                if item is not focus and not item.dragging:
                    item.draw(surface)
            if focus and not focus.dragging:
                # Keep the neighboring artwork out of transparent cutouts and sleeves.
                pygame.draw.rect(surface, design.PANEL, focus.rect)
                focus.draw(surface)
            if selected and not selected.dragging:
                pygame.draw.rect(surface, design.GOLD, selected.rect.inflate(6,6), 2, 4)
            if self.dragging_item:
                self.dragging_item.draw(surface)
            for item in self.items:
                if getattr(item, 'aura_style', None) == 'riff':
                    draw_aura(item, surface)
            if tooltips:
                self.context.draw(surface)
        else:
            super().draw(surface, tooltips=tooltips)
