import pygame
from game_effects import ContextWindow
from utils.textures import mouse_scale
from utils.text import format_text, loc
from config import fontfile
from inventory import InventoryItem
import game_context
import design


class Button:
    def __init__(self, text, pos, size, color, font_size=36, offset=(0, 0)):
        font = pygame.font.Font(fontfile, font_size)
        self.color = color
        self.caption = text
        self.font_size = font_size
        self.text = font.render(text, True, design.TEXT)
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
        size = min(self.font_size, 27)
        while size > 12 and design.font(size).size(self.caption)[0] > rect.width - 18:
            size -= 1
        design.label(surface, self.caption, rect.move(0, 2 if self.pressed else 0).center,
                     size, design.MUTED if disabled else design.TEXT, True)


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

    def draw(self, surface):
        game = game_context.game
        font = design.font(19)
        ui_surface = pygame.Surface((self.config.ui_width, self.config.screen_height))
        ui_surface.fill(design.INK)
        design.panel(ui_surface, (0, 0, self.config.ui_width, self.config.screen_height - 8))
        design.panel(ui_surface, (8, 5, self.config.ui_width - 16, 130))
        design.label(ui_surface, 'INFINITE / PINBALL', (15, 682), 17, design.MUTED)
        if self.mode in ['round', 'round_finishable', 'results']:
            ratio = min(1, max(0, game.round_instance.score / max(1, game.score_needed)))
            pygame.draw.rect(ui_surface, design.EDGE, (14, 134, 252, 3), border_radius=1)
            if ratio:
                pygame.draw.rect(ui_surface, design.CYAN, (14, 134, round(252 * ratio), 3), border_radius=1)
        req = int(game.score_needed) if (game.score_needed == int(game.score_needed)) else game.score_needed
        if self.mode in ['round', 'round_finishable', 'results']:
            if self.mode == 'round_finishable':
                self.play_button.draw(ui_surface)
            score = game.round_instance.score
            min_score_text = font.render(format_text("ui.text.req_score", req), True, (255, 255, 255))
            score_text = font.render(format_text("ui.text.score", score), True, (255, 255, 255))
            ui_surface.blit(score_text, self.config.ui_score_pos)
            ui_surface.blit(min_score_text, self.config.ui_min_score_pos)

        elif self.mode in ['shop', 'field_modification']:
            self.play_button.draw(ui_surface)
            self.field_button.draw(ui_surface)
            if self.mode == 'shop':
                self.reroll_button.draw(ui_surface, game.money < game.reroll_cost)
            score_text = font.render(format_text("ui.text.next_score", req), True, (255, 255, 255))
            ui_surface.blit(score_text, self.config.ui_min_score_pos)

        round_text = font.render(format_text("ui.text.round", game.round + 1),
                                 True, design.VIOLET)
        ui_surface.blit(round_text, self.config.ui_round_pos)
        money_text = font.render(format_text("$ {}", game.money), True, design.GOLD)
        ui_surface.blit(money_text, self.config.ui_money_pos)
        basemult_text = font.render(format_text("x{}", game.flags["base_mult"]), True, design.CYAN)
        ui_surface.blit(basemult_text, (230, 276))
        design.label(ui_surface, loc('design.inventory'), (60, 280), 14, design.MUTED)
        surface.blit(ui_surface, self.position)
        if self.mode in ['round', 'round_finishable', 'field_modification']:
            design.label(surface, loc('design.controls'), (690, 702), 15, design.MUTED, True)
            design.label(surface, loc('design.effects'), (1064, 20), 15, design.MUTED)
        self.context.draw(surface)

    def update(self, _dt):
        mpos = mouse_scale(pygame.mouse.get_pos())
        if self.mode in ['shop', 'field_modification'] and self.play_button.is_hovered():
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
        if event.type == pygame.MOUSEBUTTONUP:
            if self.mode in ['shop', 'field_modification'] and self.play_button.is_pressed():
                return "continue"
            if self.mode in ['shop', 'field_modification'] and self.field_button.is_pressed():
                return "field_setup"
            if self.mode == 'shop' and self.reroll_button.is_pressed():
                return "reroll"
            if self.mode == 'round_finishable' and self.play_button.is_pressed():
                return "round_over"
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if self.mode in ['shop', 'field_modification'] and self.play_button.is_hovered():
                self.play_button.pressed = True
            if self.mode in ['shop', 'field_modification'] and self.field_button.is_hovered():
                self.field_button.pressed = True
            if self.mode == 'shop' and self.reroll_button.is_hovered():
                self.reroll_button.pressed = True
            if self.mode == 'round_finishable' and self.play_button.is_hovered():
                self.play_button.pressed = True
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_LCTRL and self.mode == 'round_finishable':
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
                    case pygame.K_p:
                        name = input('spawn card:')
                        item = None
                        for i in game.config.shop_items["card"]:
                            if i.get("name") == name:
                                item = i
                                break
                        if item is None:
                            for i in game.config.shop_items["buildable"]:
                                if i.get("name") == name:
                                    item = i
                                    break
                        if item is not None and game.inventory.add_item(
                                InventoryItem(properties=item, sprite=game.textures.get(item.get("sprite")))):
                            print('spawned', loc(name))
                        else:
                            print('can not spawn', loc(name))
        return None
