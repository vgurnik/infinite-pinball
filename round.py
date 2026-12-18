import random
import rules
import hardware
from mechanics import Sequences
from table_rules import TableRules
import pygame
import design
import pymunk

from inventory import PlayerInventory
from game_effects import HitEffect, DisappearingItem, aura
from utils.textures import display_screen
from utils.text import format_number
import screens
from config import fontfile
from save_system import checkpoint as save
import game_context


class PinballRound(TableRules):
    def __init__(self):
        game = game_context.game
        self.screen = game.screen
        self.config = game.config
        self.real_fps = self.config.fps
        self.ui = game.ui
        self.inventory = game.inventory
        self.field = game.field
        self.textures = game.textures

        self.ball_queue = self.field.balls.copy()
        if len(self.ball_queue) * 35 > 600:
            spacing = 600 / len(self.ball_queue)
        else:
            spacing = 35
        self.ball_queue_coords = [self.config.ball_queue_lower_y - (len(self.ball_queue) - i) * spacing
                                  for i in range(len(self.ball_queue))]
        random.shuffle(self.ball_queue)
        self.running = False
        self.resuming = False
        self.active_balls = []
        self.ball_launched = False
        self.launch_charge = 0.0
        self.launch_indicators = 0
        self.launch_key_down = False

        self.streak = 0
        self.readout_time = 0
        self.streak_time = 0.0
        self.score = 0
        self.hit_effects = []
        self.applied_cards = PlayerInventory(overrides=self.config.applied_effects_settings)
        self.immediate = {"splash": []}
        self.sequences = Sequences(game)
        self.can_repeat = False
        self.repeats = 0
        self.boss = game.boss

        # Collision handler for objects.
        self.field.space.add_collision_handler(1, 2).begin = self.collision
        self.field.space.add_collision_handler(2, 3).begin = lambda arbiter, space, data: False

        self.time_accumulator = 0
        self.pulses = []
        self.pulsed = set()
        self.init_rules()

    def start_challenge(self, resuming=False):
        if self.boss == 'gravity' and not resuming:
            self.field.space.gravity *= 1.35
        for obj in self.field.objects:
            obj.heat_limit = self.threshold()
            if hardware.kind(obj) == 'safe':
                hardware.set_code(obj, self.field)

    def on_launch(self):
        self.state['launches'] += 1
        for ball in self.active_balls:
            ball.flags['last_touch'] = self.state['elapsed']
            hardware.roll(ball)
        self.state['auto'] = 0
        if self.boss == 'maintenance':
            candidates = [obj for obj in self.field.objects
                          if obj.shape.type != 'flipper' and not obj.disabled]
            if candidates:
                target = random.choice(candidates)
                target.disabled = target.shape.sensor = True
                for obj in self.field.objects:
                    if hardware.kind(obj) == 'safe':
                        hardware.set_code(obj, self.field)

    def end_challenge(self):
        if self.boss == 'gravity':
            self.field.space.gravity /= 1.35
        for obj in self.field.objects:
            obj.heat_limit = 6
            if obj.disabled:
                obj.disabled = False
                obj.shape.sensor = obj.cooldown_timer > .3 or hardware.kind(obj) in ("safe", "trap")

    def request_reactivation(self, count=1):
        if self.can_repeat:
            self.repeats = min(16, self.repeats + max(0, int(count)))

    def collision(self, arbiter, _space, _data):
        ball, target = sorted(arbiter.shapes, key=lambda shape: shape.collision_type)
        ball, target = ball.parent, target.parent
        released = ball.flags.get('released')
        if released and hardware.kind(target) == 'trap' and tuple(released[:2]) == tuple(target.body.position):
            return False
        if (target.disabled or target.config.get('background') or ball.flags.get('capture')
                or ball.flags.get('shattered') or target.cooldown_timer > .3):
            return False
        if target.flags.get('spent'):
            return hardware.kind(target) == 'fuse'
        if hasattr(target, 'bumped'):
            target.bumped = .1
        if hardware.kind(ball) != 'ceramic':
            target.activations += 1
        self.pulses.clear()
        self.pulsed = {target}
        metal = rules.cards('mass')
        if metal:
            game_context.game.sound.play('riff', 'effects')
            for source in metal:
                aura(source, design.RED, .38, 'riff')
        arbiters = [ball, target]
        if target.shape.type in ('flipper','pin') and not target.cooldown and target.config.get('sound'):
            game_context.game.sound.play(target.config['sound'])
        if target.shape.type == 'flipper':
            ball.flags['recoil'] = True
        hit = not target.cooldown and target.shape.type != 'flipper'
        if hit:
            ball.flags['contacts'] = ball.flags.get('contacts', 0) + 1
        self.can_repeat = hit
        self.repeats = 0
        ready = [obj for obj in arbiters if not obj.cooldown]
        try:
            self.resolve_hit(arbiters, hit, 0)
        finally:
            self.can_repeat = False
        for index in range(self.repeats):
            if target not in self.field.objects or target.flags.get('spent'):
                break
            # Replay the activation, without a second physics contact or heat charge.
            for obj in ready:
                obj.cooldown = obj.cooldown_timer = 0
            self.resolve_hit(arbiters, hit, index + 1)
        if hit:
            ball.flags['recoil'] = False
        # Resolve the wave iteratively. Each part can respond at most once per contact.
        while self.pulses:
            obj = self.pulses.pop(0)
            if obj not in self.field.objects or not hardware.ready(obj) or obj.cooldown:
                continue
            if hardware.kind(ball) != 'ceramic':
                obj.activations += 1
            if hasattr(obj, 'bumped'):
                obj.bumped = .1
            self.resolve_hit([ball, obj], True, 0, remote=True)
        self.pulsed.clear()
        ball.flags['last_touch'] = self.state['elapsed']
        return not ball.flags.get('capture') and not ball.flags.get('shattered')

    def resolve_hit(self, arbiters, hit, repeat, remote=False):
        game = game_context.game
        ball, target = arbiters
        x, y = target.body.position
        x += 20
        y -= repeat * 26
        data = self.immediate
        data.update(score=0, bonus=0, money=0, multi=1, mult_bonus=0, hits=[])
        data.update(air=self.state['elapsed'] - ball.flags.get('last_touch', 0),
                    contributions=[], repeat=repeat, earned=0, reflected=None, remote=remote)
        signals = {'remote' if remote else 'repeat' if repeat else 'physical'}
        if hit:
            signals.update({'hit'} | ball.tags | target.tags)
            if not repeat:
                game.stats['hits'] += 1
            self.sequences.feed('hit', signals, arbiters)
        game.callback('collision', arbiters, signals)
        if hit:
            hardware.support(self, target, not repeat and not remote)
            game.callback('bonuses_ready', arbiters)
        if data['reflected'] is not None:
            data['score'] = data['reflected']
            data['bonus'] = 0
        if data['score'] or data['bonus'] or data['money']:
            game.callback('scoring_collision', arbiters)
        points = data['score'] + data['bonus']
        if points:
            base = rules.base_multiplier() + data['mult_bonus']
            if data['reflected'] is not None:
                # A mirror pays the stored result once, never exponentiating it.
                base = 1
                data['multi'] = 1 if data['multi'] else 0
            add = points * base * data['multi']
            if data['reflected'] is None:
                self.state['last_hit'] = add
            self.readout = data['bonus'], base, data['multi']
            self.readout_hand = self.inventory.items + self.applied_cards.items
            self.readout_time = .65
            s_str = ('+' if add >= 0 else '-') + format_number(abs(points))
            for factor in (base, data['multi']):
                if factor != 1:
                    s_str += ' x ' + format_number(abs(factor))
            pos = x + self.field.position[0], y + self.field.position[1]
            self.hit_effects.append(HitEffect(pos, s_str, design.CYAN if add > 0 else design.RED))
            y += 20
            self.score = round(self.score + add, 6)
            data['earned'] = add
            game.callback('hit_settled', arbiters)
            if add > 0:
                self.streak += 1
                self.streak_time = 2.5
                game.stats['best'] = max(game.stats['best'], self.streak)
                if self.streak % 5 == 0:
                    game.callback('combo', arbiters, {'streak'})
                    game.sound.play('install')
        if self.immediate['money']:
            m_v = format_number(self.immediate['money'])
            self.hit_effects.append(HitEffect((x+self.field.position[0], y+self.field.position[1]),
                                              f"{'+' if self.immediate['money'] >= 0 else ''}{m_v}", design.GOLD))
            y += 20
            game.money += self.immediate['money']
        for hit, color in self.immediate['hits']:
            self.hit_effects.append(HitEffect((x+self.field.position[0], y+self.field.position[1]), hit, color))
            y += 20

    def recharge(self):
        if len(self.ball_queue) == 0:
            return False
        self.readout_time = 0
        for obj in self.field.objects:
            if hardware.kind(obj) == 'spinner':
                obj.body.angular_velocity = 0
                obj.flags.update(turn=0, previous=obj.body.angle)
        self.streak_time = self.streak = 0
        self.active_balls.append(self.ball_queue.pop())
        self.ball_queue_coords.pop()
        self.active_balls[-1].activate(self.field.space, self.config.ball_start)
        self.prepare_ball(self.active_balls[-1])
        game_context.game.callback("recharge", arbiters=[self.active_balls[-1]])
        self.ball_launched = False
        self.field.ramp_gate.sensor = self.field.ramp_recline.sensor = True
        self.launch_charge = 0
        self.launch_indicators = 0
        self.launch_key_down = False
        return True

    def advance_effects(self, dt):
        game = game_context.game
        self.readout_time = max(0, self.readout_time - dt)
        self.streak_time = max(0, self.streak_time - dt)
        if not self.streak_time:
            self.streak = 0
        threshold = self.threshold()
        bypass = self.active('bypass')
        # Update board objects
        for obj in self.field.objects[:]:
            obj.heat_limit = threshold
            if bypass:
                obj.activations = 0
            was_hot = obj.cooldown > 1
            obj.update(dt)
            if not was_hot and obj.cooldown > 1:
                if hardware.prevent_heat(self, obj):
                    continue
                if game.flags['fuse'] and not self.state['fuse']:
                    obj.cooldown = obj.cooldown_timer = .35
                    obj.activations = 0
                    self.state['fuse'] = True
                    game.sound.play('short')
                game.callback('cooldown', [obj])

        for card in self.applied_cards.items[:]:
            all_active = True
            for effect in card.effects:
                if effect["duration"] < 0:
                    continue
                effect["duration"] = max(0, effect["duration"] - dt)
                if effect["duration"] == 0:
                    all_active = False
                    break
            if not all_active:
                self.expire(card)

    def draw(self, dt):
        game = game_context.game
        # Clear screen.
        design.background(self.screen)
        field_surface = self.field.draw()

        if game.flags.get("charge_bonus", False):
            for i in range(10):
                if self.launch_indicators > i:
                    self.textures["charge_indicator"].set_frame(1)
                else:
                    self.textures["charge_indicator"].set_frame(0)
                self.textures["charge_indicator"].draw(field_surface, (self.config.right_wall_x + 12,
                                                                       self.config.ramp_recline_end[1] - 40 - i * 25), (30, 10))

        for ball in self.active_balls:
            if ball.body.velocity.length > 420:
                for step in (4,3,2,1):
                    point = ball.body.position - ball.body.velocity * (.012 * step)
                    size = 10 - 2*step
                    pygame.draw.rect(field_surface, design.EDGE if step > 1 else design.CYAN,
                                     (round(point.x)-size//2,round(point.y)-size//2,size,size))
            ball.draw(field_surface)

        # Draw the launch indicator.
        if self.textures.get("spring") is not None:
            self.textures["spring"].set_frame(round(self.launch_charge / self.config.launch_max_impulse * 6))
            self.textures["spring"].draw(field_surface, self.config.launch_indicator_pos,
                                         self.config.launch_indicator_size)
        else:
            if not self.ball_launched:
                ind_x, ind_y = self.config.launch_indicator_pos
                ind_w, ind_h = self.config.launch_indicator_size
                pygame.draw.rect(self.screen, (255, 255, 255), (ind_x, ind_y, ind_w, ind_h), 2)
                charge_ratio = self.launch_charge / self.config.launch_max_impulse
                fill_height = ind_h * charge_ratio
                pygame.draw.rect(self.screen, (0, 255, 0), (ind_x, ind_y + ind_h - fill_height, ind_w, fill_height))

        if len(self.ball_queue) * 35 > 600:
            spacing = 600 / len(self.ball_queue)
        else:
            spacing = 35
        for i, ball in enumerate(self.ball_queue):
            true_y = self.config.ball_queue_lower_y - (len(self.ball_queue) - i) * spacing
            self.ball_queue_coords[i] += (true_y - self.ball_queue_coords[i]) * min(1, 30 * dt)
            ball.move((self.config.ball_queue_x, self.ball_queue_coords[i]))
            ball.draw(field_surface)

        self.draw_devices(field_surface, dt)
        self.screen.blit(field_surface, self.field.position)

        self.ui.draw(self.screen, tooltips=False)
        self.ui.update(dt)
        self.inventory.draw(self.screen, tooltips=False)
        self.applied_cards.draw(self.screen, tooltips=False)

        for splash in self.immediate.get("splash", []):
            self.hit_effects.append(HitEffect((splash[0] + self.field.position[0], splash[1] + self.field.position[1]),
                                              splash[2], splash[3]))

        # Draw hit effects.
        for effect in self.hit_effects[:]:
            effect.update(dt)
            effect.draw(self.screen)
            if effect.is_dead():
                self.hit_effects.remove(effect)

        if game.debug_mode:
            # Draw the FPS counter.
            font = pygame.font.Font(fontfile, 24)
            fps_text = font.render(f"FPS: {int(self.real_fps)}", False, (255, 255, 255))
            self.screen.blit(fps_text, (game.screen_size[0] - fps_text.get_width() - 10, 10))

        self.ui.context.draw(self.screen)
        self.inventory.context.draw(self.screen)
        self.applied_cards.context.draw(self.screen)
        display_screen(self.screen)

    def unstick(self, ball, dt):
        """Detect a trapped ball even if vibrating contacts keep its body awake."""
        body = ball.body
        if ball.anchor is None or body.position.get_distance(ball.anchor) > 65:
            ball.anchor = body.position
            ball.still_time = 0
            return
        ball.still_time += dt
        if ball.still_time < 3:
            return
        for hit in self.field.space.point_query(body.position, ball.radius + 6, pymunk.ShapeFilter()):
            obj = getattr(hit.shape, 'parent', None)
            if obj and obj.shape.type != 'ball' and not obj.shape.sensor:
                # Let gravity release a resting ball, even with no-heat modifiers.
                obj.flags['release'] = True
                body.activate()
        ball.still_time = 0

    def update_ramp(self):
        if self.ball_launched or not self.active_balls:
            return
        game = game_context.game
        all_launched = True
        for ball in self.active_balls:
            if ball.body.position.x > self.config.right_wall_x:
                xb = ball.body.position.x
                x0 = self.config.right_wall_x
                x1 = self.config.launch_ramp_wall_x
                y0 = self.config.bottom_opening_top
                y1 = self.config.bottom_opening_bottom
                line = y0 + (y1 - y0) * (xb - x0) / (x1 - x0)
                if ball.body.position.y + ball.radius < line - 5:
                    self.field.ramp_recline.sensor = False
                if ball.body.position.y - ball.radius > line + 5:
                    self.field.ramp_recline.sensor = True
                self.field.ramp_gate.sensor = True
                all_launched = False
                if game.flags.get("charge_bonus", False):
                    self.launch_indicators = min(max((self.config.ramp_recline_end[1] - 40 - ball.body.position.y +
                                                      ball.radius) // 25, self.launch_indicators), 10)
        if all_launched:
            self.field.ramp_gate.sensor = False
            self.ball_launched = True
            self.on_launch()
            if game.flags.get("charge_bonus", False) and self.active_balls[0].body.position.y >\
                    self.config.ramp_recline_end[1] - 50:
                bonus = self.launch_indicators * self.config.charge_bonus
                if bonus > 0:
                    game.sound.play('coins+')
                    game.money += bonus
                bonus = str(int(bonus)) if bonus == int(bonus) else str(bonus)
                self.hit_effects.append(HitEffect((self.field.position[0] + self.config.right_wall_x + 12,
                                                   self.field.position[1] + self.config.ramp_recline_end[1] - 40
                                                   - self.launch_indicators * 25), '$'+bonus, design.GOLD))
            self.launch_indicators = 0

    def run(self):
        game = game_context.game
        clock = pygame.time.Clock()
        self.running = True
        exit_option = "exit"
        self.start_challenge(self.resuming)
        if not self.resuming:
            self.ui.change_mode("round")
            self.recharge()
            game.callback("round_start", arbiters=self.field.objects + self.active_balls)
        self.resuming = False
        save()
        since_save = 0
        if 'round' in game.tutorial_pending:
            self.draw(0)
            screens.tutorial('round')
            clock.tick()
        dt = 1.0 / (self.real_fps if self.real_fps > 1 else self.config.fps)

        while self.running:
            self.immediate["splash"] = []
            self.time_accumulator += dt
            for event in pygame.event.get():
                if self.handle_target(event):
                    continue
                ui_return = self.ui.handle_event(event)
                if ui_return == "round_over" and self.score >= game.score_needed:
                    exit_option = ui_return
                    self.running = False
                    break
                match event.type:
                    case pygame.QUIT:
                        game.quit()
                    case pygame.WINDOWFOCUSLOST:
                        self.launch_key_down = False
                        self.launch_charge = 0
                    case pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE:
                            self.launch_key_down = False
                            self.launch_charge = 0
                            choice = screens.overlay_menu(self.screen, "ui.text.pause", [
                                "ui.button.resume", "ui.button.settings", "ui.button.main"])
                            if choice == "ui.button.main":
                                save()
                                exit_option = "menu"
                                self.running = False
                                break
                            if choice == "ui.button.settings":
                                screens.settings_menu()
                            _ = clock.tick(self.config.fps)
                        elif event.key == pygame.K_SPACE and not self.ball_launched:
                            self.state["auto"] = 0
                            self.launch_key_down = True
                        elif event.key in [pygame.K_LEFT, pygame.K_RIGHT, pygame.K_DOWN, pygame.K_a, pygame.K_s,
                                           pygame.K_d]:
                            game.sound.play('flipper_on')
                    case pygame.KEYUP:
                        if event.key == pygame.K_SPACE and not self.ball_launched:
                            if self.launch_key_down:
                                for ball in self.active_balls:
                                    if ball.body.position.x > self.config.right_wall_x and ball.body.position.y >= self.config.bottom_wall_y - ball.radius - 12:
                                        impulse = min(self.launch_charge, self.config.launch_max_impulse)
                                        ball.body.apply_impulse_at_world_point((0, -impulse), ball.body.position)
                                        game.sound.play("launch")
                                self.launch_charge = 0
                                self.launch_key_down = False
                        elif event.key in [pygame.K_LEFT, pygame.K_RIGHT, pygame.K_DOWN, pygame.K_a, pygame.K_s,
                                           pygame.K_d]:
                            game.sound.play('flipper_off')
                self.applied_cards.handle_event(event)
                ret = self.inventory.handle_event(event)
                if ret:
                    if "try_selling" in ret and self.inventory.sell_item(ret["try_selling"]):
                        self.hit_effects.append(DisappearingItem(ret["try_selling"], 0.5))
                        game.sound.play("coins+")
                    elif "try_using" in ret:
                        item = ret["try_using"]
                        if 'aim' in item.tags:
                            point = self.table_point(event.pos) if getattr(event, 'button', None) == 1 else None
                            if not point:
                                if self.ball_launched:
                                    self.aiming = item
                                else:
                                    game.sound.play('buzz_low')
                                continue
                            self.aim_point = point
                        if not self.play_card(item):
                            game.sound.play('buzz_low')
                        self.aim_point = self.aiming = None

            if not self.running:
                break
            for ball in self.active_balls[:]:
                x, y = ball.body.position
                if ball.flags.get('shattered') or y > self.config.screen_height + 15 or y < -40 or not -40 < x < self.config.field_size[0] + 40:
                    ball.remove(self.field.space)
                    self.active_balls.remove(ball)
                    game.sound.play('buzz_high', 'round')
                    self.ball_lost(ball)

            if len(self.active_balls) == 0 and not self.recharge():
                exit_option = "round_over"
                self.running = False
                break

            keys = pygame.key.get_pressed()
            self.field.left_flipper.spring.rest_angle = (self.field.left_flipper.active_angle if keys[pygame.K_LEFT]
                                                         or keys[pygame.K_a] or keys[pygame.K_s] or keys[pygame.K_DOWN]
                                                         else self.field.left_flipper.default_angle)
            self.field.right_flipper.spring.rest_angle = (self.field.right_flipper.active_angle if keys[pygame.K_RIGHT]
                                                          or keys[pygame.K_d] or keys[pygame.K_s] or keys[pygame.K_DOWN]
                                                          else self.field.right_flipper.default_angle)
            if self.score >= game.score_needed and self.ui.mode != "round_finishable":
                self.ui.change_mode("round_finishable")
                game.sound.play("goal")
            if self.score < game.score_needed and self.ui.mode == "round_finishable":
                self.ui.change_mode("round")

            # Simulate game physics.
            while self.time_accumulator >= self.config.max_dt:
                if self.active('freeze'):
                    self.freeze_step(self.config.max_dt)
                    self.time_accumulator -= self.config.max_dt
                    continue
                self.update_motion(self.config.max_dt)
                if not self.ball_launched and self.launch_key_down:
                    self.launch_charge += self.config.max_dt * self.config.launch_charge_rate
                    self.launch_charge = min(self.launch_charge, self.config.launch_max_impulse)

                for ball in self.active_balls:
                    ball.update(self.config.max_dt)
                    if ball.body.velocity.length > ball.max_speed and not self.active('bypass'):
                        ball.body.velocity = ball.body.velocity.normalized() * ball.max_speed
                self.advance_effects(self.config.max_dt)
                self.field.update(self.config.max_dt)
                self.update_ramp()
                if self.ball_launched:
                    for ball in self.active_balls:
                        if not ball.flags.get('capture'):
                            self.unstick(ball, self.config.max_dt)
                self.inventory.update(self.config.max_dt)
                self.applied_cards.update(self.config.max_dt)

                self.time_accumulator -= self.config.max_dt

            self.draw(dt)
            since_save += dt
            if since_save >= 10:
                save()
                since_save = 0
            dt = min(0.1, clock.tick(self.config.fps) / 1000)
            self.real_fps = clock.get_fps()

        for applied_effect in self.applied_cards.items:
            applied_effect.end_use()
        self.applied_cards.items.clear()
        self.end_challenge()
        self.running = False
        for ball in self.active_balls:
            ball.remove(self.field.space)
        return exit_option, self.score
