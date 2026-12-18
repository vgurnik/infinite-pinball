"""In-round mechanics shared by played cards, duplicates and table upgrades."""
import math
import random

import pygame
import pymunk
import design
import game_context
import rules
import hardware
from game_effects import DisappearingItem, aura
from inventory import InventoryItem
from utils.text import loc
from utils.textures import mouse_scale


class TableRules:
    def init_rules(self):
        # Plain values only. The live save includes these clocks and the film exposure.
        self.state = dict(elapsed=0, launches=0, fuse=False, backup=False, auto=0,
                          wind=2.5, track=0, film=None, lost=False, die_seed=random.getrandbits(64))
        self.aiming = None
        self.aim_point = None
        self.bursts = []
        self.field.space.add_collision_handler(1, 0).pre_solve = self.surface_contact
        self.field.space.add_collision_handler(1, 2).pre_solve = self.surface_contact

    def active(self, tag):
        return any(tag in card.tags for card in self.applied_cards.items)

    def surface_contact(self, arbiter, space, data):
        ball, other = arbiter.shapes
        if not self.ball_launched:
            return True
        if ball.parent.flags.get('capture') or ball.parent.flags.get('shattered'):
            return False
        rubber = rules.cards('rubber')
        if rubber:
            if arbiter.is_first_contact and not other.sensor:
                aura(rubber[0], design.VIOLET, .25)
                aura(ball.parent, design.VIOLET, .15)
            if other.body == space.static_body and other.collision_type == 0:
                arbiter.restitution = max(arbiter.restitution * 2, ball.elasticity)
            elif getattr(other, 'type', None) == 'bumper':
                arbiter.restitution *= .75
        return True

    def threshold(self):
        flags = game_context.game.flags
        return max(1, 6 - 2 * (self.boss == 'heat') + 2 * flags['cooling'] - 2 * len(rules.cards('warming')))

    def ball_lost(self, ball):
        game = game_context.game
        self.state['lost'] = True
        hardware.lose(self, ball)
        game.callback('ball_lost', [ball])
        if ball.flags.get('shattered'):
            if ball in self.ball_queue:
                i = self.ball_queue.index(ball)
                self.ball_queue.pop(i)
                self.ball_queue_coords.pop(i)
            return
        if (game.flags['backup'] and not self.state['backup'] and
                not self.active_balls and not self.ball_queue):
            self.state['backup'] = True
            self.ball_queue.append(ball)
            self.ball_queue_coords.append(ball.body.position.y)
            game.sound.play('charge')
            aura(ball, design.GOLD, 1)

    def prepare_ball(self, ball):
        for key in ('capture', 'shattered', 'roll', 'coins', 'released'):
            ball.flags.pop(key, None)
        ball.flags.update(contacts=0, first_launch=self.state['launches'] == 0,
                          last_touch=self.state['elapsed'], recoil=False, trail=[])
        if rules.cards('slick'):
            aura(ball, design.CYAN, 1)
        if self.state['lost'] and game_context.game.flags['feeder']:
            self.state['auto'] = .8
        self.state['lost'] = False

    def update_motion(self, dt):
        state = self.state
        state['elapsed'] += dt
        if not self.ball_launched and state['auto'] > 0:
            state['auto'] = max(0, state['auto'] - dt)
            if not state['auto']:
                for ball in self.active_balls:
                    ball.body.apply_impulse_at_world_point((0, -self.config.launch_max_impulse), ball.body.position)
                game_context.game.sound.play('launch')
        if not self.ball_launched:
            return
        hardware.tick(self, dt)
        scale = math.prod(c.properties['mass_scale'] for c in rules.cards('mass'))
        slick = bool(rules.cards('slick'))
        gyro = self.active('gyro')
        wind = rules.cards('wind')
        gust = 0
        if wind:
            state['wind'] -= dt
            if state['wind'] <= 0:
                state['wind'] = random.uniform(2, 4)
                gust = random.choice([-250, 250])
                game_context.game.sound.play('gust')
                aura(wind[0])
        state['track'] -= dt
        record = state['track'] <= 0
        if record:
            state['track'] = .05
        for ball in self.active_balls:
            if ball.flags.get('released'):
                ball.flags['released'][2] -= dt
                if ball.flags['released'][2] <= 0:
                    ball.flags.pop('released')
            if ball.flags.get('capture'):
                hardware.hold(ball, dt)
                continue
            if ball.flags.get('shattered'):
                continue
            body = ball.body
            if body.mass != ball.mass * scale:
                body.mass = ball.mass * scale
                body.moment = pymunk.moment_for_circle(body.mass, 0, ball.radius)
            hardware.magnets(self, ball, dt)
            friction = 0 if slick else ball.config.get('friction', .9)
            if ball.shape.friction != friction:
                ball.shape.friction = friction
            if gust:
                body.velocity += (gust, 0)
                aura(ball)
            if gyro and body.velocity.length > 600:
                body.velocity -= self.field.space.gravity * (.7 * dt)
                if record:
                    aura(ball, design.VIOLET, .12)
            if record:
                trail = ball.flags.setdefault('trail', [])
                trail.append([state['elapsed'], *body.position, *body.velocity])
                while trail and trail[0][0] < state['elapsed'] - 2:
                    trail.pop(0)

    def play_card(self, item, consume=True, remember=True):
        if not item.usable('round') or not item.use():
            return False
        if consume and not self.inventory.remove_item(item):
            item.end_use()
            return False
        if remember and 'film' not in item.tags:
            self.state['film'] = item.properties
            self.state['film_point'] = tuple(self.aim_point) if self.aim_point is not None else None
        if item.duration:
            if item.duration > 0 and rules.cards('triple'):
                item.flags['cycles'] = 2
                self.shorten(item)
                aura(rules.cards('triple')[0], design.GOLD)
            self.applied_cards.add_item(item)
            aura(item)
        else:
            self.hit_effects.append(DisappearingItem(item, .4))
        game_context.game.sound.play('install')
        return True

    @staticmethod
    def shorten(item):
        for effect in item.effects:
            if effect['duration'] > 0:
                effect['duration'] /= 3
        item.duration /= 3

    def expire(self, card):
        card.end_use()
        self.applied_cards.remove_item(card)
        cycles = card.flags.get('cycles', 0)
        if cycles:
            repeat = InventoryItem.from_catalog(card.properties, card.pos)
            if repeat.use():
                repeat.flags['cycles'] = cycles - 1
                self.shorten(repeat)
                self.applied_cards.add_item(repeat)
                aura(repeat, design.GOLD)
                game_context.game.sound.play('tick')
        else:
            self.hit_effects.append(DisappearingItem(card, .5))

    def freeze_step(self, dt):
        for card in self.applied_cards.items[:]:
            if 'freeze' in card.tags:
                timer = card.effects[0]
                timer['duration'] = max(0, timer['duration'] - dt)
                if not timer['duration']:
                    self.expire(card)

    def table_point(self, pos):
        p = pygame.Vector2(mouse_scale(pos)) - self.field.position
        if 0 < p.x < self.config.right_wall_x and 0 < p.y < self.config.bottom_wall_y:
            return p

    def handle_target(self, event):
        if self.aiming and (not self.ball_launched or self.aiming not in self.inventory.items):
            self.aiming = None
        if self.aiming and event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.aiming = None
            return True
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return False
        point = self.table_point(event.pos)
        if point is None:
            return False
        if self.aiming:
            self.aim_point = point
            if not self.play_card(self.aiming):
                game_context.game.sound.play('buzz_low')
            self.aim_point = self.aiming = None
            return True
        if self.active('freeze'):
            for ball in self.active_balls:
                delta = pymunk.Vec2d(*point) - ball.body.position
                ball.body.velocity = delta.normalized() * max(450, ball.body.velocity.length)
                aura(ball)
            self.freeze_step(100000)
            return True
        return False

    def burst(self, point, radius, sound=True):
        self.bursts.append([tuple(point), radius, 0])
        if sound:
            game_context.game.sound.play('blast')

    def draw_devices(self, surface, dt):
        if self.active('freeze'):
            wash = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            wash.fill((64, 130, 196, 60))
            surface.blit(wash, (0, 0))
            design.label(surface, loc('design.frozen'), (306, 410), 24, design.TEXT, True)
        if self.aiming:
            design.label(surface, loc('design.aim'), (306, 410), 24, design.GOLD, True)
            point = self.table_point(pygame.mouse.get_pos())
            if point:
                pygame.draw.circle(surface, design.GOLD, point, 220, 2)
                pygame.draw.circle(surface, design.GOLD, point, 8, 2)
        for pulse in self.bursts[:]:
            pulse[2] += dt
            (x, y), radius, age = pulse
            if age >= .38:
                self.bursts.remove(pulse)
                continue
            t = age / .38
            pygame.draw.circle(surface, design.GOLD if t < .55 else design.RED, (x, y),
                               int(radius * t**.5), max(1, int(6 * (1-t))))
            for i in range(24):
                a = math.tau*i/24
                d = radius * t * (1.3 if i % 2 else .8)
                pygame.draw.rect(surface, design.TEXT if i % 3 else design.GOLD,
                                 (x + math.cos(a)*d, y + math.sin(a)*d, 5, 5))
