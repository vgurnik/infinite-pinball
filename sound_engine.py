"""Audio is optional. Sound variations never consume the gameplay RNG."""
import random
import pygame
from config import asset_path


class SoundEngine:
    def __init__(self, config):
        self.sounds = {}
        self.channels = {}
        self.rng = random.Random()
        self.last = {}
        self.music = False
        if not pygame.mixer.get_init():
            return
        root = asset_path / 'audio'
        pygame.mixer.set_num_channels(16)
        pygame.mixer.set_reserved(3)
        self.channels = {k: pygame.mixer.Channel(i) for i, k in enumerate(('round', 'ui', 'effects'))}
        for path in sorted(root.glob('*.wav')):
            try:
                cue = pygame.mixer.Sound(str(path))
            except pygame.error:
                continue
            self.sounds.setdefault(path.stem.rsplit('_v',1)[0], []).append(cue)
        try:
            pygame.mixer.music.load(str(root / 'night_orbit.ogg'))
            self.music = True
            self.apply(config)
            pygame.mixer.music.play(-1, fade_ms=600)
        except (pygame.error, OSError):
            self.music = False
            self.apply(config)

    def apply(self, config):
        if self.music:
            pygame.mixer.music.set_volume(config.music_volume / 100)
        for group in self.sounds.values():
            for sound in group:
                sound.set_volume(config.sfx_volume / 100)

    def play(self, sound_name, channel=None):
        choices = self.sounds.get(sound_name)
        if choices:
            options = [sound for sound in choices if sound != self.last.get(sound_name)]
            sound = self.rng.choice(options or choices)
            self.last[sound_name] = sound
            if channel in self.channels:
                self.channels[channel].play(sound)
            else:
                sound.play()
