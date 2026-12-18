import pygame
import game_context


def create_display(config, screen_size):
    """Keep the game usable if the video driver rejects exclusive fullscreen."""
    try:
        return pygame.display.set_mode(screen_size, pygame.FULLSCREEN if config.fullscreen else 0)
    except pygame.error:
        if not config.fullscreen:
            raise
        config.fullscreen = False
        return pygame.display.set_mode(screen_size)


def rotoscale(texture, angle, new_size):
    return pygame.transform.rotate(scale(texture, new_size), round(angle))


def scale(texture, new_size):
    size = tuple(max(1, round(value)) for value in new_size)
    if texture.get_size() == size:
        return texture
    return pygame.transform.scale(texture, size)


def mouse_scale(mouse_pos):
    """Scale mouse position from screen coordinates to game coordinates."""
    screen_size = pygame.display.get_window_size()
    width, height, offset_x, offset_y = viewport(screen_size)
    x = (mouse_pos[0] - offset_x) * 1280. / width
    y = (mouse_pos[1] - offset_y) * 720. / height
    return x, y


def viewport(screen_size):
    width, height = screen_size
    if height / width > 720 / 1280:
        content_height = round(width * 720 / 1280)
        return width, content_height, 0, (height - content_height) // 2
    content_width = round(height * 1280 / 720)
    return content_width, height, (width - content_width) // 2, 0


def color(hex_color):
    return [int(hex_color[1:3], 16), int(hex_color[3:5], 16), int(hex_color[5:], 16)]


def display_screen(screen):
    game = game_context.game
    if getattr(game, 'save_failed', False):
        import design
        from utils.text import loc
        design.panel(screen, (340, 5, 600, 34), design.RED)
        design.label(screen, loc('ui.message.write_error'), (640,22), 21, design.RED, True)
    display = game.display
    screen_size = game.screen_size
    width, height, offset_x, offset_y = viewport(screen_size)
    display.fill((0, 0, 0))
    display.blit(scale(screen, (width, height)), (offset_x, offset_y))
    pygame.display.flip()
