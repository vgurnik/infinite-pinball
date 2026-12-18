import pygame
from game_effects import ContextWindow
from utils.textures import mouse_scale
from utils.text import format_text, loc
from config import fontfile
from inventory import InventoryItem
import game_context
import rules
import readouts
import design


class Button:
    def __init__(self, text, pos, size, color, font_size=36, offset=(0, 0)):
        font = pygame.font.Font(fontfile, font_size)
        self.color = color
        self.caption = text
        self.font_size = font_size
        self.text = font.render(text, False, design.TEXT)
        self.button = self.text.get_rect()
        if size != "auto":
            self.button.size = size
        self.button.topleft = pos
        self.offset = offset
        self.pressed = False

    def is_pressed(self):
        if self.pressed and not pygame.mouse.get_pressed()[0]:
            game_context.game.sound.play('click')
            self.pressed = False
            return True
        return False

    def is_hovered(self):
        return self.button.inflate(20, 10).move(self.offset).collidepoint(mouse_scale(pygame.mouse.get_pos()))

    def update(self):
        if not self.is_hovered():
            self.pressed = False

    def draw(self, surface, disabled=False):
        self.update()
        accent = design.GOLD if self.color[0] > 200 and self.color[1] > 200 else (
            design.VIOLET if self.color[0] > 200 else design.CYAN)
        rect = self.button.inflate(20, 10)
        surface.blit(design.button_texture(rect.size, accent, self.is_hovered() and not disabled,
                                          self.pressed, disabled), rect)
        caption = design.fitted(self.caption, 28, rect.width - 18,
                                design.MUTED if disabled else design.TEXT)
        surface.blit(caption, caption.get_rect(center=rect.move(0, 2 if self.pressed else 0).center))


class Ui:

    def __init__(self):
        self.config = game_context.game.config
        self.mode = 'round'
        self.position = self.config.ui_pos
        self.play_button = Button(loc("ui.button.play"), self.config.ui_continue_pos,
                                  (self.config.ui_butt_width_1, 40), (255, 255, 0), 36, offset=self.position)
        self.field_button = Button(loc("ui.button.field"), self.config.ui_field_config_pos,
                                   (self.config.ui_butt_width_2, 40), (255, 0, 100), 36, offset=self.position)
        self.reroll_button = Button(loc("ui.button.reroll"), self.config.ui_reroll_pos,
                                    (self.config.ui_butt_width_2, 40), (0, 255, 100), 36, offset=self.position)
        self.context = ContextWindow()
        self.arrival = None

    def change_mode(self, mode):
        assert mode in ['shop', 'round', 'round_finishable', 'field_modification', 'results']
        self.mode = mode
        self.context.set_visibility(False)
        if self.mode == 'round_finishable':
            self.play_button = Button(loc("ui.button.finish"), self.config.ui_continue_pos,
                                      (self.config.ui_butt_width_1, 40), (255, 255, 0), offset=self.position)
        elif self.mode in ['shop', 'field_modification']:
            self.play_button = Button(loc("ui.button.play"), self.config.ui_continue_pos,
                                      (self.config.ui_butt_width_1, 40), (255, 255, 0), offset=self.position)
            if self.mode == 'shop':
                self.field_button = Button(loc("ui.button.field"), self.config.ui_field_config_pos,
                                           (self.config.ui_butt_width_2, 40), (255, 0, 100), offset=self.position)
            else:
                self.field_button = Button(loc("ui.button.back"), self.config.ui_field_config_pos,
                                           (self.config.ui_butt_width_2, 40), (255, 0, 100), offset=self.position)

    def draw(self, surface, *, tooltips=True):
        game = game_context.game
        if not hasattr(self, '_surface'):
            self._surface = pygame.Surface((self.config.ui_width, self.config.screen_height))
        ui_surface = self._surface
        ui_surface.fill(design.INK)
        design.panel(ui_surface, (0, 0, self.config.ui_width, self.config.screen_height - 8))
        design.panel(ui_surface, (8, 5, self.config.ui_width - 16, 130))
        design.label(ui_surface, loc('design.hand'), (140, 686), 16, design.MUTED, True)
        req = int(game.score_needed) if game.score_needed == int(game.score_needed) else game.score_needed
        if self.mode in ['round', 'round_finishable', 'results']:
            r = game.round_instance
            if self.mode == 'round_finishable':
                self.play_button.draw(ui_surface)
                design.label(ui_surface, loc('design.ready'), (140,224), 17, design.GOLD, True)
            elif self.mode == 'round':
                design.panel(ui_surface, (10,151,260,106), design.EDGE)
                design.label(ui_surface, loc('design.left'), (20,164), 20, design.MUTED)
                for i, ball in enumerate(r.ball_queue[-6:]):
                    ball.sprite.draw(ui_surface, (230-i*21,164), (20,20))
                if not r.ball_launched:
                    caption = loc('design.launch') if not r.state['auto'] else loc('design.auto') + f"  {r.state['auto']:.1f}"
                    design.label(ui_surface, caption, (20,196), 20, design.CYAN)
                    count = round(20*r.launch_charge/self.config.launch_max_impulse)
                    for i in range(20):
                        color = (design.CYAN if i < 16 else design.GOLD) if i < count else design.EDGE
                        pygame.draw.rect(ui_surface, color, (21+12*i,226,9,14))
                elif r.streak >= 2:
                    design.label(ui_surface, f'{r.streak}  COMBO', (140,211), 28, design.GOLD, True)
                    pygame.draw.rect(ui_surface, design.GOLD, (22,236,round(236*r.streak_time/2.5),4))
                else:
                    design.label(ui_surface, 'A   /   S   /   D', (140,222), 26, design.CYAN, True)
            ratio = min(1, max(0, game.round_instance.score / max(1, game.score_needed)))
            pygame.draw.rect(ui_surface, design.EDGE, (14, 134, 252, 4))
            if ratio: pygame.draw.rect(ui_surface, design.CYAN, (14, 134, round(252 * ratio), 4))
            design.label(ui_surface, format_text('ui.text.score', game.round_instance.score), self.config.ui_score_pos, 22)
            design.label(ui_surface, format_text('ui.text.req_score', req), self.config.ui_min_score_pos, 22)
        elif self.mode in ['shop', 'field_modification']:
            self.play_button.draw(ui_surface)
            self.field_button.draw(ui_surface)
            if self.mode == 'shop':
                self.reroll_button.caption = format_text('{} ${}', 'ui.button.reroll', game.reroll_cost)
                self.reroll_button.draw(ui_surface, not rules.affordable(game.reroll_cost))
            design.label(ui_surface, format_text('ui.text.next_score', req), self.config.ui_min_score_pos, 22)
            if rules.cards('credit'):
                design.label(ui_surface, format_text('design.credit', rules.credit_limit()),
                             self.config.ui_score_pos, 18, design.RED if game.money < 0 else design.CYAN)
        progress = format_text('ui.text.round', game.round+1)
        if game.round < len(self.config.min_score):
            progress += f' / {len(self.config.min_score)}'
        else:
            progress += '   +'
        design.label(ui_surface, progress, self.config.ui_round_pos, 22, design.VIOLET)
        design.label(ui_surface, format_text('$ {}', game.money), self.config.ui_money_pos, 22, design.GOLD)
        (bonus, base, factor), recent = readouts.indicators()
        values = (readouts.signed(bonus) if bonus else '-',
                  'x' + readouts.number(base), 'x' + readouts.number(factor))
        for i, (value, color) in enumerate(zip(values, (design.GOLD, design.CYAN, design.VIOLET))):
            rect = self.indicator_rect(i)
            design.panel(ui_surface, rect, color)
            if recent:
                pygame.draw.line(ui_surface, color, (rect.x+9,rect.bottom-5), (rect.right-9,rect.bottom-5), 2)
            text = design.fitted(value, 22, rect.w-10, color)
            ui_surface.blit(text, text.get_rect(center=rect.center))
        design.label(ui_surface, loc('design.inventory'), (82, 308), 16, design.MUTED)
        surface.blit(ui_surface, self.position)
        if self.mode in ['round', 'round_finishable', 'field_modification']:
            building = self.mode == 'field_modification'
            guide = 'design.rotate' if building and game.field.placement else 'design.build' if building else 'design.controls'
            design.label(surface, loc(guide), (670,702), 16, design.TEXT, True)
            if not building:
                design.panel(surface, (1050, 10, 200, 35))
                design.label(surface, loc('design.effects'), (1150,28), 16, design.VIOLET, True)
            else:
                design.panel(surface,(1050,90,200,215), design.VIOLET)
                for j, line in enumerate(loc('design.build_help')):
                    design.label(surface, line, (1150,129+26*j), 18, design.TEXT, True)
        if game.boss and self.mode != 'results':
            shop = self.mode == 'shop'
            rect = pygame.Rect(730, 13, 490, 82) if shop else pygame.Rect(1068, 460, 202, 112)
            if shop and self.arrival is not None:
                t = min(1., (pygame.time.get_ticks() - self.arrival) / 650)
                rect.x += round(560 * (1-t)**3 - 10 * (1-t) * t)
                if t >= 1:
                    self.arrival = None
            design.panel(surface, rect, design.RED)
            title, *details = loc('boss.' + game.boss)
            lines = [title, ' '.join(details)] if shop else [title, *details]
            for i, line in enumerate(lines):
                txt = design.fitted(line, 21 if i == 0 else 18, rect.width-14, design.RED if i == 0 else design.TEXT)
                surface.blit(txt, txt.get_rect(center=(rect.centerx, rect.y+24+28*i)))
        if tooltips:
            self.context.draw(surface)

    @staticmethod
    def indicator_rect(index):
        return pygame.Rect(11+87*index, 265, 83, 36)

    def update(self, _dt):
        mpos = mouse_scale(pygame.mouse.get_pos())
        metric = next((i for i in range(3) if self.indicator_rect(i).move(self.position).collidepoint(mpos)), None)
        if metric is not None:
            state = 'design.metric_hit' if readouts.indicators()[1] else 'design.metric_live'
            self.context.update(mpos, 'text', loc('design.metrics')[metric] + '\n' + loc(state))
            self.context.set_visibility(True)
        elif self.mode in ['shop', 'field_modification'] and self.play_button.is_hovered():
            self.context.update(mpos, 'text', loc("ui.message.play_description"))
            self.context.set_visibility(True)
        elif self.mode == 'shop' and self.field_button.is_hovered():
            self.context.update(mpos, 'text', loc("ui.message.field_description"))
            self.context.set_visibility(True)
        elif self.mode == 'field_modification' and self.field_button.is_hovered():
            self.context.update(mpos, 'text', loc("ui.message.back_description"))
            self.context.set_visibility(True)
        elif self.mode == 'shop' and self.reroll_button.is_hovered():
            self.context.update(mpos, 'text', format_text("ui.message.reroll_description",
                                                          game_context.game.reroll_cost))
            self.context.set_visibility(True)
        elif self.mode == 'round_finishable' and self.play_button.is_hovered():
            self.context.update(mpos, 'text', loc("ui.message.finish_description"))
            self.context.set_visibility(True)
        else:
            self.context.set_visibility(False)

    def handle_event(self, event):
        game = game_context.game
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.mode in ['shop', 'field_modification'] and self.play_button.is_pressed():
                return "continue"
            if self.mode in ['shop', 'field_modification'] and self.field_button.is_pressed():
                return "field_setup"
            if self.mode == 'shop' and self.reroll_button.is_pressed():
                return "reroll"
            if self.mode == 'round_finishable' and self.play_button.is_pressed():
                return "round_over"
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.mode in ['shop', 'field_modification'] and self.play_button.is_hovered():
                self.play_button.pressed = True
            if self.mode in ['shop', 'field_modification'] and self.field_button.is_hovered():
                self.field_button.pressed = True
            if self.mode == 'shop' and self.reroll_button.is_hovered():
                self.reroll_button.pressed = True
            if self.mode == 'round_finishable' and self.play_button.is_hovered():
                self.play_button.pressed = True
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_LCTRL, pygame.K_RCTRL, pygame.K_RETURN) and self.mode == 'round_finishable':
                return "round_over"
            if game.debug_mode:
                match event.key:
                    case pygame.K_EQUALS:
                        game.money += 1000
                        print('+$1000')
                    case pygame.K_MINUS:
                        game.round_instance.score += 1000
                        print('+1000 score')
                    case pygame.K_i:
                        game.reroll_cost = 0
                        print('reroll reset')
                    case pygame.K_o:
                        game.round_instance.score = game.score_needed
                        print('round won')
        return None
