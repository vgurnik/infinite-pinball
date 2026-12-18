"""
sprites.py
This module defines classes for handling 2D sprites and animated sprites in a game using Pygame.
"""
import pygame
from utils.textures import scale, rotoscale
from config import asset_path


class Sprite:
    """
    Represents a 2D sprite that can be drawn on a surface.

    Attributes:
        texture (pygame.Surface): The texture of the sprite.
    """

    def __init__(self, texture_file, uv=None, wh=None):
        """
        Initializes a Sprite object.

        Args:
            texture_file (str | pygame.Surface | Sprite): The file path to the texture or a preloaded surface.
            uv (tuple, optional): The top-left corner of the subsurface (x, y). Defaults to None.
            wh (tuple, optional): The width and height of the subsurface. Defaults to None.
        """
        if isinstance(texture_file, str):
            asset_folder = asset_path.joinpath('textures')
            self.texture = pygame.image.load(asset_folder.joinpath(texture_file)).convert_alpha()
            if uv is not None:
                self.texture = self.texture.subsurface(uv[0], uv[1], wh[0], wh[1])
        elif isinstance(texture_file, pygame.Surface):
            if uv is None:
                self.texture = texture_file
            else:
                self.texture = texture_file.subsurface(uv[0], uv[1], wh[0], wh[1])
        elif isinstance(texture_file, Sprite):
            if uv is None:
                self.texture = texture_file.texture
            else:
                self.texture = texture_file.texture.subsurface(uv[0], uv[1], wh[0], wh[1])

    def draw(self, surface, position, size=None, angle=0, alpha=255):
        """
        Draws the sprite on a given surface.

        Args:
            surface (pygame.Surface): The surface to draw the sprite on.
            position (tuple): The (x, y) position to draw the sprite.
            size (tuple, optional): The size to scale the sprite to. Defaults to the original size.
            angle (float, optional): The angle to rotate the sprite. Defaults to 0.
            alpha (int, optional): The alpha value for transparency. Defaults to 255 (opaque).
        """
        if size is None:
            size = self.texture.get_size()
        size = tuple(max(1, round(v)) for v in size)
        if not hasattr(self, '_scaled'):
            self._scaled = {}
        if size not in self._scaled:
            if len(self._scaled) >= 8:
                self._scaled.clear()
            self._scaled[size] = scale(self.texture, size).copy()
        texture = self._scaled[size]
        texture.set_alpha(alpha)
        if angle != 0:
            rotation_key = (size, round(angle))
            if not hasattr(self, '_rotated'):
                self._rotated = {}
            if rotation_key not in self._rotated:
                if len(self._rotated) >= 128:
                    self._rotated.clear()
                self._rotated[rotation_key] = pygame.transform.rotate(texture, round(angle))
            rotated = self._rotated[rotation_key]
            rotated.set_alpha(alpha)
            position = rotated.get_rect(center=position)
            surface.blit(rotated, position)
        else:
            surface.blit(texture, position)


class AnimatedSprite:
    """
    Represents an animated sprite composed of multiple frames.

    Attributes:
        sprite_sheet (Sprite): The sprite sheet containing all frames.
        sprites (list): A list of individual frame sprites.
        current_frame (int): The index of the current frame.
        frame_time (float): The time elapsed since the last frame change.
        animation_time (float): The time duration for each frame.
    """

    def __init__(self, texture_file, uvs=None, wh=None, ft=-1):
        """
        Initializes an AnimatedSprite object.
        Args:
            texture_file (str or pygame.Surface or AnimatedSurface): The file path to the texture or
            a preloaded surface or AnimatedSprite object.
            uvs (list, optional): A list of tuples representing the top-left corners of each frame.
            wh (list, optional): A list of tuples representing the width and height of each frame.
            ft (float, optional): The time duration for each frame. Defaults to -1.
        """
        if isinstance(texture_file, AnimatedSprite):
            self.sprite_sheet = texture_file.sprite_sheet
            self.sprites = texture_file.sprites
            self.current_frame = 0
            self.frame_time = 0
            self.animation_time = texture_file.animation_time
            return
        self.sprite_sheet = Sprite(texture_file)
        self.sprites = [Sprite(self.sprite_sheet.texture, uv=uv, wh=wh) for uv in uvs]
        self.current_frame = 0
        self.frame_time = 0
        self.animation_time = ft

    def copy(self):
        """
        Creates a copy of the AnimatedSprite object.

        Returns:
            AnimatedSprite: A new instance of AnimatedSprite with the same properties.
        """
        return AnimatedSprite(self)

    def update(self, dt, end_stop=False):
        """
        Updates the animation by advancing the frame based on elapsed time.

        Args:
            dt (float): The time elapsed since the last update, in seconds.
            end_stop (bool): If True, stops the animation when it reaches the end and returns True.
        """
        if self.animation_time <= 0:
            return
        self.frame_time += dt
        while self.frame_time >= self.animation_time:
            self.frame_time -= self.animation_time
            stop = self.next_frame(end_stop)
            if stop and end_stop:
                return True
        return False

    def set_frame(self, frame):
        """
        Sets the current frame of the animation.

        Args:
            frame (int): The index of the frame to set as current.
        """
        if 0 <= frame < len(self.sprites):
            self.current_frame = frame
        else:
            raise ValueError("Frame index out of range")

    def next_frame(self, end_stop=False):
        """
        Advances to the next frame in the animation.
        Args:
            end_stop (bool): If True, returns True if next frame is looped.
        """
        self.current_frame = (self.current_frame + 1) % len(self.sprites)
        if end_stop and self.current_frame == 0:
            return True
        return False

    def draw(self, surface, position, size=None, angle=0, alpha=255):
        """
        Draws the current frame of the animated sprite on a given surface.

        Args:
            surface (pygame.Surface): The surface to draw the sprite on.
            position (tuple): The (x, y) position to draw the sprite.
            size (tuple, optional): The size to scale the sprite to. Defaults to the original size.
            angle (float, optional): The angle to rotate the sprite. Defaults to 0.
            alpha (int, optional): The alpha value for transparency. Defaults to 255 (opaque).
        """
        self.sprites[self.current_frame].draw(surface, position, size, angle, alpha)
