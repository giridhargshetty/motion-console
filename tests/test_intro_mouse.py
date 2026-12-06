"""Start-up intro (boot animation + how-to cards) and mouse clicks on the menus."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "prototype"), str(ROOT)]

import fruit_slice as fs  # noqa: E402
from home import Home  # noqa: E402
from intro import CARDS, Intro  # noqa: E402


def cfg(**intro):
    c = fs.load_config()
    c["intro"] = {"boot": True, "boot_seconds": 3.0, "guide": True, "card_seconds": 4.0} | intro
    return c


def run(intro, seconds, step=0.05):
    done = False
    for _ in range(int(seconds / step)):
        done = intro.update(step) or done
    return done


def test_boot_then_every_card_then_done():
    it = Intro(cfg())
    assert it.part == "boot" and "boot" in it.sounds
    run(it, 3.1)
    assert it.part == "guide" and it.card == 0
    run(it, 4.0)
    assert it.card == 1
    assert run(it, 4.0 * len(CARDS))
    assert not it.active


def test_click_skips_boot_then_steps_through_cards():
    it = Intro(cfg())
    it.skip()
    assert it.part == "guide" and it.card == 0
    for _ in range(len(CARDS) - 1):
        it.skip()
    assert it.active and it.card == len(CARDS) - 1
    assert it.skip() and not it.active


def test_skip_all_and_switched_off():
    it = Intro(cfg())
    assert it.skip_all() and not it.active
    assert not Intro(cfg(boot=False, guide=False)).active
    only_cards = Intro(cfg(boot=False))
    assert only_cards.part == "guide"


def test_mouse_click_on_home_tile_and_settings():
    home = Home(fs.load_config())
    u0, v0, u1, v1 = home.zones["tile0"]
    assert home.click((u0 + u1) / 2, (v0 + v1) / 2) == "fruit"
    u0, v0, u1, v1 = home.zones["settings"]
    assert home.click((u0 + u1) / 2, (v0 + v1) / 2) == "settings"
    assert home.click(0.01, 0.99) is None  # empty space


def test_mouse_moves_home_focus():
    home = Home(fs.load_config())
    u0, v0, u1, v1 = home.zones["tile1"]
    home.point((u0 + u1) / 2, (v0 + v1) / 2)
    assert home.focus == "tile1"


def test_mouse_click_picks_players_and_mode_in_fruit_slice():
    game = fs.Game(fs.load_config(), {"classic": 0, "survival": 0})
    game.start()
    assert game.state == "players"
    x0, y0, x1, y1 = game.player_zones()["two"]
    game.click((x0 + x1) / 2, (y0 + y1) / 2)
    assert game.state == "menu" and game.n_players == 2
    x0, y0, x1, y1 = game.menu_zones()["survival"]
    game.click((x0 + x1) / 2, (y0 + y1) / 2)
    assert game.state == "ready" and game.mode == "survival"
    game.click(0.01, 0.99)  # anywhere on the ready screen = OK
    assert game.state == "countdown"


def test_how_to_play_button_opens_the_cards_again():
    home = Home(fs.load_config())
    u0, v0, u1, v1 = home.zones["howto"]
    assert home.click((u0 + u1) / 2, (v0 + v1) / 2) == "howto"
    it = Intro(cfg(boot=False, guide=False))   # even with the start-up cards switched off
    assert not it.active
    it.show_guide()
    assert it.active and it.part == "guide" and it.card == 0 and not it.startup
    assert run(it, 4.0 * len(CARDS) + 0.1) and not it.active


def test_remote_reaches_how_to_play_and_settings():
    import pygame
    home = Home(fs.load_config())
    home.press(pygame.K_UP)                 # from the first tile
    assert home.focus == "howto"
    home.press(pygame.K_RIGHT)
    assert home.focus == "settings"
    home.press(pygame.K_LEFT)
    assert home.press(pygame.K_RETURN) == "howto"
    home.focus = "settings"
    home.press(pygame.K_DOWN)
    assert home.focus == "tile2"
