import pygame
from copy import deepcopy
import pymunk
import pymunk.pygame_util
import game_objects
import hardware
import design
import math
from game_effects import draw_aura
from static_objects import StaticObjects
import game_context


class Field:
    def __init__(self, board_objects=None):
        game = game_context.game
        self.config = game.config
        self.shield_count = 0
        self.space = pymunk.Space()
        self.space.sleep_time_threshold = 1
        self.space.idle_speed_threshold = 5
        self.space.gravity = self.config.gravity
        self.position = self.config.field_pos

        StaticObjects.create_boundaries(self.space, self.config)
        self.ramp_gate, self.ramp_recline = StaticObjects.create_ramp_gates(self.space, self.config,
                                                                            game.textures.get("ramps"))
        self.shield = StaticObjects.create_shield(self.space, self.config, game.textures.get("shield"))

        self.objects = []
        self.textures = game.textures
        for obj in self.config.board_objects if board_objects is None else board_objects:
            if obj["type"] == "bumper":
                bumper_def = deepcopy(self.config.objects_settings["bumper"][obj["class"]])
                bumper_def["pos"] = obj["pos"]
                bumper = game_objects.Bumper(self.space, bumper_def, sprite=game.textures.get(bumper_def["texture"]))
                self.objects.append(bumper)
            elif obj["type"] == "pin":
                bumper_def = deepcopy(self.config.objects_settings["pin"][obj["class"]])
                bumper_def["pos"] = obj["pos"]
                bumper = game_objects.Pin(self.space, bumper_def, sprite=game.textures.get(bumper_def["texture"]))
                self.objects.append(bumper)
            elif obj['type'] == 'device':
                definition = dict(self.config.objects_settings['device'][obj['class']], pos=obj['pos'],
                                  angle=obj.get('angle', 0))
                self.objects.append(game_objects.Device(self.space, definition, game.textures[definition['texture']]))
            elif obj["type"] == "flipper":
                flipper_def = deepcopy(self.config.objects_settings["flipper"][obj["class"]])
                flipper_def["pos"] = obj["pos"]
                flipper = game_objects.Flipper(self.space, flipper_def, obj["is_left"], self.config,
                                               sprite=game.textures.get(flipper_def["texture"]))
                if obj["is_left"]:
                    self.left_flipper = flipper
                else:
                    self.right_flipper = flipper
                self.objects.append(flipper)

        for _ in range(18):
            self.space.step(self.config.max_dt)

        # Create the balls.
        self.balls = [game_objects.Ball(self.config.objects_settings["ball"]["standard"], self.config.ball_start,
                                        game.textures.get(self.config.objects_settings["ball"]["standard"]["texture"])
                                        ) for _ in range(self.config.balls)]

        self.hovered_item = None
        self._hovered_object = None
        self.placement = None
        self.direction = 0
        for obj in self.objects:
            hardware.initialize(self, obj)

    @property
    def hovered_object(self):
        return self._hovered_object

    @hovered_object.setter
    def hovered_object(self, new_object):
        old_object = self._hovered_object
        self._hovered_object = new_object
        if old_object:
            self.space.remove(old_object.body, old_object.shape)

    def update(self, dt):
        self.shield.sprite.update(dt)
        self.space.step(dt)

    def draw(self):
        if not hasattr(self, '_draw_surface'):
            self._draw_surface = pygame.Surface((self.config.field_size[0] + 60, self.config.screen_height), pygame.SRCALPHA)
        field_surface = self._draw_surface
        field_surface.fill((0, 0, 0, 0))
        if game_context.game.debug_mode:
            self.space.debug_draw(pymunk.pygame_util.DrawOptions(field_surface))
        if self.textures.get("field"):
            self.textures.get("field").draw(field_surface, (0, 0), self.config.field_size)
        draw_lf = True
        draw_rf = True

        for obj in self.objects:
            hardware.halo(obj, field_surface)
            if obj.config.get('background'):
                obj.draw(field_surface)
        for obj in self.objects:
            if obj.shape.type != 'flipper' and not obj.config.get('background'):
                obj.draw(field_surface)

        self.hovered_object = None
        if self.hovered_item:
            allowed = True
            props = self.hovered_item.properties
            pos = self.cursor(self.hovered_item)
            if props["object_type"] == "flipper":
                config = deepcopy(self.config.objects_settings["flipper"][props["class"]])
                config["pos"] = list(pos)
                is_left = True
                if self._try_placing(self.hovered_item):
                    if pos.distance_to(self.config.right_flipper_pos) < 80:
                        draw_rf = False
                        config["pos"] = list(self.config.right_flipper_pos)
                        is_left = False
                    elif pos.distance_to(self.config.left_flipper_pos) < 80:
                        draw_lf = False
                        config["pos"] = list(self.config.left_flipper_pos)
                else:
                    allowed = False
                if not allowed:
                    config["pos"][0] -= config["size"][0] / 2
                    config["pos"][1] -= config["size"][1] / 2
                self.hovered_object = game_objects.Flipper(self.space, config, is_left, self.config,
                                                           sprite=self.textures.get(config.get("texture")),
                                                           additional=True)
                self.hovered_object.draw(field_surface, allowed)
            elif props["object_type"] == "bumper":
                config = deepcopy(self.config.objects_settings["bumper"][props["class"]])
                config["pos"] = list(pos)
                self.hovered_object = game_objects.Bumper(self.space, config,
                                                          sprite=self.textures.get(config.get("texture")))
                if not self._try_placing(self.hovered_item):
                    allowed = False
                hardware.halo(self.hovered_object, field_surface, True)
                self.hovered_object.draw(field_surface, allowed)
            elif props['object_type'] == 'device':
                spec = dict(self.config.objects_settings['device'][props['class']], pos=tuple(pos), angle=self.direction)
                self.hovered_object = game_objects.Device(self.space, spec, self.textures[spec['texture']], True)
                hardware.halo(self.hovered_object, field_surface, True)
                self.hovered_object.draw(field_surface, self._try_placing(self.hovered_item))
                if self.placement:
                    vector = pygame.Vector2(1,0).rotate(math.degrees(self.direction))
                    tip = pos + 82*vector
                    pygame.draw.line(field_surface, design.CYAN, pos + vector*27, tip, 2)
                    pygame.draw.lines(field_surface, design.GOLD, False,
                                      [tip-vector.rotate(30)*12,tip,tip-vector.rotate(-30)*12],3)
            elif props["object_type"] == "pin":
                config = deepcopy(self.config.objects_settings["pin"][props["class"]])
                config["pos"] = list(pos)
                self.hovered_object = game_objects.Pin(self.space, config,
                                                       sprite=self.textures.get(config.get("texture")))
                if not self._try_placing(self.hovered_item):
                    allowed = False
                self.hovered_object.draw(field_surface, allowed)

        if draw_lf:
            self.left_flipper.draw(field_surface)
        if draw_rf:
            self.right_flipper.draw(field_surface)
        if not self.ramp_gate.sensor and self.ramp_gate.sprite is not None:
            self.ramp_gate.sprite.draw(field_surface, (0, 0), self.config.field_size)
        if not self.shield.sensor and self.shield.sprite is not None:
            self.shield.sprite.draw(field_surface, (self.shield.a[0], self.shield.a[1] - 10),
                                    (self.shield.b[0]-self.shield.a[0], 50))
        for obj in self.objects:
            draw_aura(obj, field_surface)
            if obj.disabled:
                x, y = obj.body.position
                r = obj.radius
                pygame.draw.circle(field_surface, (30, 30, 47), (x, y), r)
                for sign in (-1, 1):
                    pygame.draw.line(field_surface, (220, 104, 128),
                                     (x-r//2, y-sign*r//2), (x+r//2, y+sign*r//2), 4)
        return field_surface

    def cursor(self, item):
        if self.placement and self.placement[0] is item:
            return self.placement[1]
        return item.pos - item.offset - self.position

    def anchor(self, item):
        if not self._try_placing(item):
            return False
        self.placement = (item, self.cursor(item))
        self.hovered_item = item
        self.direction = 0
        return True

    def aim(self, point):
        delta = pygame.Vector2(point) - self.position - self.placement[1]
        if delta.length_squared() > 4:
            self.direction = math.atan2(delta.y, delta.x)

    def cancel(self):
        self.placement = self.hovered_item = self.hovered_object = None
        self.direction = 0

    def _try_placing(self, item):
        pos = self.cursor(item)
        if item.properties["object_type"] == "flipper":
            if pos.distance_to(self.config.left_flipper_pos) < 80:
                return True
            if pos.distance_to(self.config.right_flipper_pos) < 80:
                return True
            return False
        if not (self.config.left_wall_x < pos[0] < self.config.right_wall_x and
                self.config.top_wall_y < pos[1] < self.config.field_height):
            return False
        size = self.config.objects_settings[item.properties["object_type"]][item.properties["class"]]
        if size.get("spacing") is None:
            size = size.get("size", 0)
        else:
            size = size.get("spacing")
        # Reserve the launch exit and the swept area of both upgradeable flippers.
        if pos.x > self.config.right_wall_x - size - 40 and 330-size < pos.y < 430+size:
            return False
        for anchor in (self.config.left_flipper_pos, self.config.right_flipper_pos):
            if pos.distance_to(anchor) < 112 + size:
                return False
        preview_shape = self.hovered_object.shape if self.hovered_object is not None else None
        if any(hit.shape is not preview_shape
               for hit in self.space.point_query(tuple(pos), 10 + size, pymunk.ShapeFilter(1))):
            return False
        for obj in self.objects:
            if pos.distance_to(obj.body.position) < 10 + size + obj.spacing:
                return False
        return True

    def place(self, item):
        self.hovered_item = None
        self.hovered_object = None
        if not self._try_placing(item):
            return False

        props = item.properties
        pos = self.cursor(item)
        if props["object_type"] == "flipper":
            config = deepcopy(self.config.objects_settings["flipper"][props["class"]])
            config["pos"] = list(pos)
            is_left = True
            if pos.distance_to(self.config.right_flipper_pos) < 80:
                config["pos"] = self.config.right_flipper_pos
                is_left = False
            elif pos.distance_to(self.config.left_flipper_pos) < 80:
                config["pos"] = self.config.left_flipper_pos
            obj = game_objects.Flipper(self.space, config, is_left, self.config,
                                       sprite=self.textures.get(config.get("texture")))
            if is_left:
                self.objects.remove(self.left_flipper)
                self.left_flipper.destroy()
                self.left_flipper = obj
            else:
                self.objects.remove(self.right_flipper)
                self.right_flipper.destroy()
                self.right_flipper = obj
        elif props['object_type'] == 'device':
            spec = dict(self.config.objects_settings['device'][props['class']], pos=tuple(pos), angle=self.direction)
            obj = game_objects.Device(self.space, spec, self.textures[spec['texture']])
        elif props["object_type"] == "bumper":
            config = deepcopy(self.config.objects_settings["bumper"][props["class"]])
            config["pos"] = list(pos)
            obj = game_objects.Bumper(self.space, config, sprite=self.textures.get(config["texture"]))
        elif props["object_type"] == "pin":
            config = deepcopy(self.config.objects_settings["pin"][props["class"]])
            config["pos"] = list(pos)
            obj = game_objects.Pin(self.space, config, sprite=self.textures.get(config["texture"]))
        else:
            return False
        self.objects.append(obj)
        hardware.initialize(self, obj)
        game_context.game.callback('installed', [obj])
        return True

    def delete(self, mouse_object, notify=True):
        if issubclass(mouse_object.__class__, game_objects.GameObject):
            if mouse_object.shape.type == 'flipper':
                return False
            if mouse_object in self.objects:
                self.objects.remove(mouse_object)
                if hasattr(mouse_object, 'pivot') and mouse_object.pivot is not None:
                    self.space.remove(mouse_object.pivot)
                self.space.remove(mouse_object.body, mouse_object.shape)
                if notify:
                    game_context.game.callback('destroyed', [mouse_object])
                return True
            return False
        mouse_pos = mouse_object
        for obj in self.objects[:]:
            if obj.shape.point_query((mouse_pos[0] - self.position[0],
                                      mouse_pos[1] - self.position[1])).distance <= 5:
                if obj.shape.type != 'flipper':
                    return self.delete(obj, notify)
        return False
