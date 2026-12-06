r"""The motion console: one camera, a pose tracker, and the games.

Run from the repo root:   .venv\Scripts\python prototype\console.py
(prototype\fruit_slice.py still works and starts the same console.)

Flow (no keyboard needed):
  MOTION BOX boot animation -> how-to cards (intro.py) -> network screen -> calibrate -> HOME SCREEN -> game
    FRUIT SLICE: how many players?, then Classic or Survival (fruit_slice.py)
    BOXING: pick a boxer, 1 player (boxing.py, boxing_draw.py)
    DRESS UP: a magic mirror, costumes follow you (dressup.py, dressup_draw.py, dressup_fit.py)
  The game picker is a TV-style home screen (home.py): six tiles (the games, then empty slots
  for future ones) and Settings.
Keys (for the grown-up): R rotate camera  S skeleton  D debug line  F fullscreen  Ctrl+Q quit
Remote (D-pad): arrows pick, OK starts, Esc/Back = back. Mouse: click anything to pick it.
Settings: prototype/config.toml

The lobby (calibration, player count, picker, tracking people) lives in fruit_slice.Game, which
also runs Fruit Slice itself; boxing borrows its tracking while it's on.
"""

import json
import sys
import time
from pathlib import Path

import pygame

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]  # prototype modules + pose_service

import fruit_slice as fs  # noqa: E402
import player as pl  # noqa: E402
from boxing import Boxing  # noqa: E402
from boxing_draw import BoxingRenderer, make_sounds as boxing_sounds  # noqa: E402
import dressup_fit  # noqa: E402
from dressup import DressUp  # noqa: E402
from dressup_draw import DressUpRenderer, make_sounds as dressup_sounds  # noqa: E402
from console_setup import Setup  # noqa: E402
from home import Home, HomeRenderer  # noqa: E402
from intro import Intro, IntroRenderer, boot_sound  # noqa: E402
from network import Network  # noqa: E402

STOP_CONSOLE = fs.STOP_CONSOLE  # exit code for Ctrl+Q: the launcher stops instead of restarting


def keep_display_awake():
    """Stop Windows blanking the TV or sleeping while the game runs (no system setting changed)."""
    if sys.platform == "win32":
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED, ES_DISPLAY_REQUIRED = 0x80000000, 0x1, 0x2
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)


def save_scores(scores):
    try:
        fs.SCORES_FILE.write_text(json.dumps(scores))
    except OSError:
        pass


def main():
    cfg = fs.load_config()
    g = cfg["game"]

    pygame.mixer.pre_init(22050, -16, 2, 256)  # small buffer = less sound delay
    pygame.init()
    pygame.display.set_caption("Motion Console (prototype)")
    windowed = (g["window_width"], g["window_height"])
    fullscreen = g["fullscreen"]
    keep_display_awake()

    def set_mode():
        # Full screen draws at the screen's own size. On the console that's 720p: run_game.sh sets
        # the TV to 1280x720, because drawing 4K on the CPU starves pose tracking.
        pygame.mouse.set_visible(not fullscreen)
        return pygame.display.set_mode((0, 0) if fullscreen else windowed,
                                       pygame.FULLSCREEN if fullscreen else 0)

    screen = set_mode()
    tracker = pl.PoseTracker(cfg)
    game = fs.Game(cfg, fs.load_scores())   # the lobby + Fruit Slice
    renderer = fs.Renderer(cfg)
    boxing_renderer = BoxingRenderer(renderer)
    boxing = None                           # the boxing game while it's on
    dressup = None                          # Dress Up while it's on
    dressup_renderer = DressUpRenderer(renderer, cfg)
    home = Home(cfg)                        # the home screen (while game.state == "home")
    home_renderer = HomeRenderer(renderer)
    net = Network(cfg["network"]["backend"])
    setup = Setup(cfg, net)
    intro = Intro(cfg)                      # boot animation + how-to cards, then the network screen
    intro_renderer = IntroRenderer(home_renderer)
    if not intro.active and net.available and cfg["network"]["show_at_startup"]:
        setup.open()
    sounds = fs.make_sounds() | boxing_sounds() | dressup_sounds()
    try:
        sounds["boot"] = pygame.sndarray.make_sound(boot_sound(*pygame.mixer.get_init()[::2]))
    except (TypeError, pygame.error):
        pass
    mouse_t = -99.0  # when the mouse last moved: its pointer shows for a few seconds after
    clock = pygame.time.Clock()
    last_seq = 0
    perf_log = HERE.parent / "logs" / "perf.log"  # read remotely to check the box keeps up
    next_perf = time.perf_counter() + 30

    try:
        running = True
        stop_console = False
        while running:
            pick = None  # a home-screen choice this frame (by hand, mouse or remote)
            clicks = []  # left mouse clicks (screen pixels), handled once the play area is known
            events = pygame.event.get()
            for event in events:
                if event.type == pygame.QUIT:
                    running = False
                elif event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                    mouse_t = time.perf_counter()
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not setup.active:
                        clicks.append(event.pos)  # (the setup screens read clicks themselves)
                    elif event.type == pygame.MOUSEMOTION and game.state == "home" and boxing is None                             and dressup is None:
                        w, h = screen.get_size()
                        home.point(event.pos[0] / w, event.pos[1] / h)
                    continue
                elif event.type != pygame.KEYDOWN:
                    continue
                # Quit is Ctrl+Q only: a remote's Back button sends Esc, which must not end the console.
                elif event.key == pygame.K_q and event.mod & pygame.KMOD_CTRL:
                    running, stop_console = False, True
                elif intro.active:
                    if event.key in (pygame.K_ESCAPE, pygame.K_AC_BACK):
                        intro.skip_all()
                    elif event.key not in (pygame.K_LCTRL, pygame.K_RCTRL):
                        intro.skip()
                elif setup.active:
                    continue  # the setup screens use the keys themselves (typing a password)
                elif event.key == pygame.K_r:
                    tracker.cycle_rotation()
                elif event.key == pygame.K_s:
                    renderer.show_skeleton = not renderer.show_skeleton
                elif event.key == pygame.K_d:
                    renderer.show_debug = not renderer.show_debug
                elif event.key == pygame.K_f:
                    fullscreen = not fullscreen
                    screen = set_mode()
                elif boxing is not None:
                    boxing.press(event.key)
                elif dressup is not None:
                    dressup.press(event.key)
                elif game.state == "home":
                    pick = home.press(event.key)
                else:
                    game.press(event.key)

            if intro.active:  # the camera warms up in the background meanwhile
                if not intro.startup:  # replayed from HOW TO PLAY: keep following the players
                    seq, _, people, t_pose = tracker.latest()
                    game.track(people, seq != last_seq, t_pose, time.perf_counter(), game.view)
                    last_seq = seq
                for pos in clicks:
                    if intro.skip_button(screen.get_size()).collidepoint(pos):
                        intro.skip_all()
                    else:
                        intro.skip()
                intro.update(clock.get_time() / 1000)
                for name in intro.sounds:
                    if name in sounds:
                        sounds[name].play()
                intro.sounds.clear()
                if not intro.active and intro.startup and net.available and cfg["network"]["show_at_startup"]:
                    setup.open()
                if fullscreen:
                    pygame.mouse.set_visible(time.perf_counter() - mouse_t < 4)
                if intro.active:
                    intro_renderer.draw(screen, intro)
                    pygame.display.flip()
                    clock.tick(60)
                    continue
                clicks = []

            seq, frame, people, t_pose = tracker.latest()
            fresh = seq != last_seq
            last_seq = seq
            rect, view = fs.layout(frame, screen, cfg)
            game.rotation_locked = tracker.rotation_locked
            tracker.want_people = 1 if boxing is not None or dressup is not None else game.want_people
            tracker.want_mask = dressup is not None and cfg["dressup"]["person_mask"]
            tracker.recheck_rotation = game.state == "calibrate"  # follow the phone if it was turned
            now = time.perf_counter()
            W, H = screen.get_size()
            for mx, my in clicks:  # the mouse: a click picks at once, wherever hands would hover
                if boxing is not None:
                    boxing.click(mx / W, my / H)
                elif dressup is not None:
                    dressup.click(mx / W, my / H)
                elif game.state == "home":
                    pick = home.click(mx / W, my / H) or pick
                else:
                    game.click((mx - rect.x) / rect.h, (my - rect.y) / rect.h)
            if setup.active:
                dt = game.track(people, fresh, t_pose, now, view)
                hands_px = [(int(rect.x + u * rect.w), int(rect.y + v * rect.h)) for u, v in game.pointers()]
                setup.update(rect, hands_px, events, dt)
            elif boxing is not None:
                dt = game.track(people, fresh, t_pose, now, view)
                boxing.update(dt, fresh)
                if boxing.done:  # back to the home screen
                    boxing = None
                    boxing_renderer.stop_audio()
                    game.goto("home")
            elif dressup is not None:
                dt = game.track(people, fresh, t_pose, now, view)
                dressup.update(dt, fresh)
                if dressup.done:
                    dressup = None
                    game.goto("home")
            else:
                dt = game.update(people, fresh, t_pose, now, view)
                if game.just_calibrated:  # the picture is right: start this way up next time
                    game.just_calibrated = False
                    tracker.remember_rotation()
                if game.want_settings:
                    game.want_settings = False
                    if net.available:
                        setup.open()
                if game.state == "home":
                    pick = home.update(game.pointers(), dt) or pick
            if pick == "fruit":
                game.start()
            elif pick == "boxing":
                boxing = Boxing(cfg, game, game.best, save_scores)
            elif pick == "dressup":
                names = dressup_fit.costume_names(cfg["dressup"]["costumes"])
                dressup = DressUp(cfg, game, names, dressup_fit.sparkly(names))
            elif pick == "howto":
                intro.show_guide()
            elif pick == "settings" and net.available:
                setup.open()
            for source in (game, boxing, dressup, home):
                if source is not None:
                    for name in source.sounds:
                        if name in sounds:
                            sounds[name].play()
                    source.sounds.clear()

            # Full screen hides the mouse pointer while you play. In the menus it shows for a few
            # seconds after the mouse moves (a box with no mouse never shows a stray pointer).
            playing = (boxing.state in ("countdown", "fight") if boxing is not None else
                       dressup is None and game.state in ("countdown", "play", "boom"))
            show_mouse = setup.active or (not playing and now - mouse_t < 4)
            if fullscreen and pygame.mouse.get_visible() != show_mouse:
                pygame.mouse.set_visible(show_mouse)
            if boxing is not None and not setup.active:
                boxing_renderer.draw(screen, boxing, tracker, frame, fresh, rect, view, clock.get_fps())
            elif dressup is not None and not setup.active:
                dressup_renderer.draw(screen, dressup, tracker, frame, fresh, view, clock.get_fps())
            elif game.state == "home" and not setup.active:
                home_renderer.draw(screen, home, game, tracker)
            else:  # before a game is picked (calibration, settings): the plain console look
                simple = boxing is None and dressup is None and game.state in ("calibrate", "home")
                renderer.draw(screen, game, tracker, frame, fresh, people, clock.get_fps(), rect, view,
                              overlay=setup if setup.active else None, simple=simple)
            pygame.display.flip()
            if now >= next_perf:
                next_perf = now + 30
                state = (f"boxing:{boxing.state}" if boxing is not None else
                         f"dressup:{dressup.state}:mask={int(dressup_renderer.person_masked)}" if dressup is not None
                         else game.state)
                try:
                    perf_log.parent.mkdir(exist_ok=True)
                    with open(perf_log, "a") as f:
                        f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} fps {clock.get_fps():.1f} "
                                f"pose_ms {tracker.pose_ms:.1f} people {len(game.present)} state {state} "
                                f"players {len(game.participants)}\n")
                except OSError:
                    pass
            clock.tick(60)
    finally:
        tracker.close()
        pygame.quit()
    # Any other ending (an update stopping the game, a crash, a stop signal that SDL turns into a
    # normal quit) returns 0 and the console launcher simply starts the game again.
    return STOP_CONSOLE if stop_console else 0


if __name__ == "__main__":
    sys.exit(main())
