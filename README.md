# Infinite Pinball
Maybe this shall be a game someday

build:
```bash
pip install pygame pymunk pyinstaller
pyinstaller main.spec
```

### TODO:
#### 1 ✔
- [x] Add build mode
  - [x] Separate field and UI
- [x] Actually add card effects
  - [x] Add event system
- [x] Add pack opening
- [x] Add descriptions (context)
- [x] Add preferences
#### 2
- [x] Finish texturing the field
  - [x] Resolution rescale
- [ ] Texturize GUI
  - [x] Separate buttons finally
- [x] Texturize cards
  - [x] Card texturing backend
- [x] Add active effects visualization
- [x] Add negative+rare packs
  - [x] Add negative effects
#### 3
- [x] Add saves
  - [x] Make saves actually viable
- [x] Add more balls
  - [x] Add multiball possibility
  - [x] Add multiball ability
- [x] Add more card-object-effect options
  - [x] Implement rarity
  - [x] Implement multiple effects per card
  - [x] Rewrite effects as callbacks
  - [x] Implement functionals to check if card is allowed to show up
  - [x] Allow cards to affect effects (params, flags)
#### 4
- [ ] Balance scoring
  - [x] Implement effect cooldown
  - [ ] Add building restrictions
- [ ] Balance economy
  - [x] Implement shop rerolls
- [ ] Finish starting field
#### 5
- [ ] Implement special effects (combos)
- [ ] Add starting field options
- [ ] Add unlockables (fields, cards, difficulties)
- [ ] ***Add even more card-object-effect options***
#### ?
- [x] Add sounds
- [x] Pack the app conveniently
- [x] Add localization
- [ ] Add tutorial
- [ ] Add SCALED resolution maybe, works strangely
#### Known bugs and TODOs
- Should probably be able to sell/use cards while opening packs
- Need to save current shop / current field
- Probably add seeds for shops
### Development and regression tests

Python 3.11 is the verified environment. Pymunk is pinned to 6.11.1 because
this version of the game uses the `Space.add_collision_handler` API.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python main.py
```

Tests use SDL dummy video/audio drivers and isolated saves. They exercise real
Pygame assets and Pymunk physics; no desktop window or personal save is needed.
Temporary test data is written to `.pytest_tmp/`.

See [AUDIT.md](AUDIT.md) for findings, verification scope and remaining limitations.
