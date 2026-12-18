# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
import sys
sys.path.append(SPECPATH)

root = Path(SPECPATH)
hiddenimports = [f'{folder}.{module.stem}'
                 for folder in ('object_functions', 'card_functions', 'functionals')
                 for module in (root / folder).glob('*.py') if module.stem != '__init__']
runtime_assets = [('assets/config','assets/config'), ('assets/audio','assets/audio'),
                  ('assets/lang/*.json','assets/lang'),
                  ('assets/lang/TDATextCondensed.ttf','assets/lang'),
                  ('assets/lang/TDATextCondensed-OFL.txt','assets/lang')]
runtime_assets.extend((str(path), 'assets/textures') for path in (root / 'assets/textures').glob('*.bmp')
                      if path.stem != 'field_baselines')


a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=[],
    datas=runtime_assets,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='infinite-pinball',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets/textures/ball.ico'] if sys.platform == 'win32' else None,
)

if sys.platform == 'darwin':
    app = BUNDLE(exe, name='Infinite Pinball.app', bundle_identifier='game.infinitepinball.desktop')
