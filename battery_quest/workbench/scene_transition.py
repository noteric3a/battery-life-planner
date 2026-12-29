"""Wave between scenes and turn individual pages inside the current screen."""

import pygame as pg

from battery_quest.common.menu_keys import MODIFIER_KEYS
from battery_quest.meter_bay.bench_lessons import LABS
from battery_quest.workbench import table_motion


DURATION = 0.40
TURN_TIME = 0.22
WAVE_WIDTH = 116
ROW_HEIGHT = 12
# The crest repeats in stepped bands to match the island scenery.
CREST = (0, 8, 16, 28, 36, 36, 28, 20, 12, 4, 0, -8, -16, -24, -28, -28, -20, -12, -4)
CREST_PAD = max(abs(offset) for offset in CREST)
CAMPAIGN_SCENES = {"brief", "dock_transfer", "lab", "lesson", "play", "reef_check", "rescue_clock", "sandbox", "selector",
                   "selector_diagnosis", "story", "win"}
REFERENCES = {"sheet", "clock_lab", "gate_lab", "nano_lab", "led_lab", "tick_replay", "memory_rows",
              "schematic", "controls", "gates", "firmware", "paths", "part_picker"}
SKIP_EVENTS = {pg.KEYDOWN, pg.TEXTINPUT, pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL, pg.DROPFILE}
TINTED_PAGES = {
    "world", "recorded readings", "catalog", "saved builds", "table",
    "circuit", "battery", "inventory", "supply", "loads", "practice",
}


def scene_key(app):
    """Identify the destination, leaving temporary panels and their controls alone."""
    if app.quit_open:
        return None
    if app.dialogs.open:
        form = app.dialogs.panel
        # The leave prompt sits over the Sandbox. Confirming it can change scenes.
        if form and form.kind == "leave":
            return ("editor",)
        return ("presets",) if form and form.picker else None
    if app.view == "editor" and app.pin_ref:
        return "reference", "pin map"
    if app.view != "island":
        return (app.view,)

    game = app.campaign
    if game.hint_visit or game.travel or (game.entry and game.entry.elapsed is not None):
        return None
    mode = game.mode
    if mode in REFERENCES:
        return "reference", mode
    if mode == "sandbox" and game.sandbox.mode in REFERENCES:
        return "reference", game.sandbox.mode
    if mode == "fpga" and game.deck.workshop_page:
        return mode, game.deck.workshop_page
    if mode in ("map", "fpga"):
        return (mode,)
    if mode == "bay":
        if not game.bay.pending_dialogue:
            return (mode, game.bay.number, game.bay.screen)
        return None
    if mode == "scale_bench":
        return mode, game.number, game.scale_bench.job
    if mode in ("flow", "confirm"):
        mode = "play"
    if mode in CAMPAIGN_SCENES:
        return (mode, game.number)


def visible_pages(app, scene):
    """Track visible content. A covered circuit must never slide over a menu."""
    if app.settings_open:
        return
    if scene[0] == "presets":
        from battery_quest.workbench.preset_picker import PRESET_PAGE

        picker = app.dialogs.panel.picker
        yield (picker, picker.query), picker.start, PRESET_PAGE
    elif app.dialogs.open:
        return
    elif app.view == "editor" and app.planner:
        if app.pin_ref or app.lesson or app.edits.menu or app.planner.drawer:
            return
        if app.planner.panels and not app.search.is_focused:
            from battery_quest.workbench.workbench_ui import PAGE_SIZE, card_rect

            cards = card_rect(0).union(card_rect(PAGE_SIZE - 1))
            yield "catalog", app.library_page, cards
        b = app.bench
        if b.panels and not (app.edits.swap or app.edits.join_mode or b.drag or b.camera.pan_button):
            yield "battery", (b.page, b.camera.crop.copy()), b.viewport.copy()
    elif app.view == "feeds" and app.bench.panels:
        from battery_quest.workbench.supply_controls import RAIL_PAGE

        yield "supply", app.power_panel.page, RAIL_PAGE
    elif app.view == "graph" and app.chart:
        from battery_quest.workbench.runtime_controls import LOAD_PAGE

        yield "loads", app.breakdown_page, LOAD_PAGE
    elif app.view == "island":
        g = app.campaign
        if g.entry or g.travel or g.hint_visit:
            return
        if g.star_book:
            from battery_quest.island.island_stars import ROWS_AREA

            book = g.star_book
            yield book, (book.route, book.page), ROWS_AREA
            return
        owner = g.sandbox if g.mode == "sandbox" else g
        if g.mode == "map":
            from battery_quest.island.island_map import VIEWPORT

            yield "world", g.world, VIEWPORT
        elif g.mode == "bay":
            from battery_quest.island.island_board import BOARD
            from battery_quest.workbench.board_workspace import LARGE

            bay, workspace = g.bay, app.workspace
            if bay.screen != "bench" or not bay.session.logged or len(bay.session.history) < 2:
                return
            if workspace and (
                workspace.owner != (bay, bay.session)
                or workspace.drawer or workspace.last_drawer
                or workspace.progress(app.canvas, workspace.change_at) < 1
            ):
                return
            area = LARGE if workspace and not workspace.panels else BOARD
            yield "recorded readings", (bay.number, bay.displayed.index), area
        elif g.mode == "story":
            yield "dialogue", g.story.page, g.story.text_area
        elif owner is not g and owner.mode == "recent":
            from battery_quest.sandbox.sandbox_builds import COPY_LIST

            yield "saved builds", owner.recent_page, COPY_LIST
        elif owner is not g and owner.mode == "truth":
            from battery_quest.sandbox.sandbox_library import truth_page

            yield "table", (owner.row_page, owner.output_page), truth_page(owner)
        elif owner.mode == "play" and app.workspace and not owner.drag:
            workspace = app.workspace
            if not workspace.drawer:
                yield "circuit", owner.page, workspace.board_frame()
            if owner is g and g.level.open_gates:
                if workspace.drawer == "parts":
                    tray, _ = workspace.parts_tray(g, False)
                    cards = pg.Rect(tray.x + 10, tray.y + 50, tray.w - 20, tray.h - 60)
                    yield "inventory", g.inventory_page, cards
                elif workspace.panels and not workspace.drawer and g.inspected_gate is None:
                    yield "inventory", g.inventory_page, pg.Rect(952, 88, 297, 174)
        elif owner is g and owner.mode == "part_picker":
            yield "inventory", g.part_picker.page, pg.Rect(70, 113, 1140, 552)
        elif owner.mode == "sheet":
            if owner is g:
                from battery_quest.island.island_guide import practice_area

                yield "practice", g.level.modules.index(g.sheet_module), practice_area(g.level)
            else:
                from battery_quest.sandbox.sandbox_sheets import SHEET, part_rect

                yield "example", part_rect(owner.sheet.key).y, SHEET
        elif g.mode == "lesson":
            demo = g.example
            # The counting examples, answer cards, and adder use different controls.
            if demo.counting_active:
                group, step = int(demo.counting.practicing), demo.counting.page
            else:
                group, step = 2, demo.step
            yield "lesson", (group, step), app.canvas.screen.get_rect()


def draw_turn(screen, outgoing, area, direction, progress):
    """Peel back a stepped edge. Buttons shared by the pages stay in one place."""
    eased = progress * progress * (3 - 2 * progress)
    remaining = round(area.w * (1 - eased))
    if remaining <= 0:
        return
    left = direction > 0
    x = area.x if left else area.right - remaining
    source_x = x - area.x
    screen.blit(outgoing, (x, area.y), (source_x, 0, remaining, area.h))
    seam = area.x + remaining if left else area.right - remaining
    clip = screen.get_clip()
    screen.set_clip(clip.clip(area))
    for y in range(area.top, area.bottom, 12):
        step = (0, 3, 6, 3)[((y - area.top) // 12) % 4]
        edge = seam + direction * step
        screen.fill("#112940", (edge - 9, y, 18, 12))
        screen.fill("#278698", (edge - 6, y, 12, 12))
        screen.fill("#ffc572", (edge - 3, y, 6, 12))
        screen.fill("#fff7d2", (edge + (1 if left else -3), y, 2, 12))
        if ((y - area.top) // 12 + round(6 * progress)) % 9 == 0:
            screen.fill("#fff7d2", (edge - 7, y + 5, 14, 2))
            screen.fill("#fff7d2", (edge - 1, y, 2, 12))
    screen.set_clip(clip)


def draw_wave(screen, outgoing, progress):
    """Move the foam edge across the outgoing scene and reveal the destination behind it."""
    width, height = screen.get_size()
    eased = progress * progress * (3 - 2 * progress)
    front = round((width + WAVE_WIDTH + 2 * CREST_PAD) * eased) - CREST_PAD
    for row, y in enumerate(range(0, height, ROW_HEIGHT)):
        line = min(ROW_HEIGHT, height - y)
        tip = front + CREST[row % len(CREST)]
        edge = max(0, tip)
        if edge < width:
            screen.blit(outgoing, (edge, y), (edge, y, width - edge, line))
        screen.fill("#103246", (tip - WAVE_WIDTH, y, WAVE_WIDTH, line))
        screen.fill("#17647a", (tip - 64, y, 64, line))
        screen.fill("#30a7ac", (tip - 21, y, 21, line))
        screen.fill("#91e9cf", (tip - 7, y, 7, line))
        if row % 5 in (0, 1) and line > 3:
            screen.fill("#61bec0", (tip - 46, y + 3, 13, min(3, line - 3)))


class SceneTransition:
    """Keep one outgoing frame while the next scene draws and receives input normally."""

    def __init__(self):
        self.scene = None
        self.outgoing = None
        self.elapsed = 0.0
        self.pages = {}
        self.area = None
        self.direction = 1
        self.table_elapsed = None

    def handle_input(self, event):
        """Finish a wipe on deliberate input so the destination responds immediately."""
        if event.type == pg.KEYDOWN and event.key in MODIFIER_KEYS:
            return
        if event.type in SKIP_EVENTS or event.type == pg.WINDOWFOCUSLOST:
            self.table_elapsed = None
            if self.outgoing is None:
                return
            # These pages show the destination while the edge moves. Keep it for a quick reversal.
            if self.scene not in (("map",), ("presets",)) and self.pages.keys().isdisjoint(TINTED_PAGES):
                self.pages.clear()
            # A student can pick a station before the deck's wave settles.
            # Keep that visible origin so the next FPGA page gets its own wave.
            if not self.scene or self.scene[0] != "fpga":
                self.scene = None
            self.outgoing = self.area = None

    def turn(self, screen, area, forward):
        self.area = area.copy()
        self.direction = 1 if forward else -1
        self.outgoing = screen.subsurface(area).copy()
        self.elapsed = 0

    def table_border(self, app, seconds):
        """Follow the real panel and the player's chosen board size, including a quick reversal."""
        c = app.canvas
        if (c.reduced_motion or app.view != "island" or app.settings_open or app.quit_open
                or self.outgoing is not None or app.campaign.mode not in ("table", "play")
                or app.campaign.travel or app.campaign.hint_visit):
            self.table_elapsed = None
            return
        panel = c.menu.visible.get("table")
        if bool(panel) != ("table" in c.menu.previous):
            self.table_elapsed = 0
        if self.table_elapsed is None:
            return
        self.table_elapsed += seconds
        if self.table_elapsed >= table_motion.TIME:
            self.table_elapsed = None
            return
        if panel or app.workspace and app.workspace.active is app.campaign:
            box = panel.bounds if panel else app.workspace.board_frame()
            table_motion.draw_border(c.screen, box, bool(panel), self.table_elapsed / table_motion.TIME)

    def draw(self, app, seconds):
        """Clip local turns to their content so toolbar and pointer feedback stay live."""
        c = app.canvas
        scene = scene_key(app)
        pages = {key: (index, box) for key, index, box in visible_pages(app, scene)} if scene else {}
        finished_homecoming = scene == ("map",) and app.campaign.homecoming_map_pending
        if c.reduced_motion or scene is None or app.settings_open:
            self.outgoing = self.area = None
        elif finished_homecoming or (self.scene is not None and scene != self.scene):
            screens = scene[0], self.scene[0] if self.scene else None
            fpga_practice = "fpga" in screens
            if "presets" in screens:
                self.outgoing = self.area = None
            elif "reference" in screens:
                self.turn(c.screen, c.screen.get_rect(), scene[0] == "reference")
                campaign_sheet_turn = (
                    scene in (("reference", "nano_lab"), ("reference", "led_lab"), ("reference", "tick_replay"),
                              ("reference", "memory_rows"), ("reference", "gate_lab"), ("reference", "part_picker"))
                    or self.scene == ("reference", "tick_replay") and scene[0] == "play"
                    or self.scene == ("reference", "led_lab") and scene[0] == "lesson"
                    or scene == ("reference", "sheet") and app.campaign.mode == "sheet"
                    or self.scene == ("reference", "sheet") and scene[0] in ("play", "lesson", "selector")
                    and app.campaign.mode == scene[0]
                )
                returning_to_drawbridge = self.scene == ("reference", "schematic") and scene == ("play", 3)
                if (campaign_sheet_turn or returning_to_drawbridge or fpga_practice
                        or ("reference", "pin map") in (self.scene, scene)):
                    # Keep the live contacts and controls visible through the turn.
                    self.outgoing.fill("#102a40")
                    self.outgoing.set_alpha(64)
            else:
                self.area = None
                self.outgoing = c.screen.copy()
                self.elapsed = 0.0
                finished_bay = scene == ("map",) and self.scene == ("bay", len(LABS), "win")
                bay_bench_turn = (
                    scene[0] == "bay" and self.scene[:2] == scene[:2]
                    and (scene[2], self.scene[2]) in (("bench", "guide"), ("guide", "bench"), ("bench", "question"),
                                                     ("sensor_check", "question"), ("win", "sensor_check"),
                                                     ("bench", "filter_tune"), ("win", "filter_tune"),
                                                     ("bench", "power_audit"), ("win", "power_audit"),
                                                     ("bench", "recorder_feed"), ("win", "recorder_feed"),
                                                     ("bench", "cargo_camera"), ("win", "cargo_camera"),
                                                     ("bench", "sensor_cartridge"), ("win", "sensor_cartridge"),
                                                     ("bench", "display_voltage"), ("win", "display_voltage"),
                                                     ("bench", "dock_polarity"), ("win", "dock_polarity"),
                                                     ("bench", "pedal_resistors"), ("win", "pedal_resistors"),
                                                     ("bench", "receiver_calibration"), ("win", "receiver_calibration"))
                )
                opening_bay_question = scene[0] == "bay" and scene[2] in (
                    "question", "filter_tune", "power_audit", "recorder_feed", "cargo_camera", "sensor_cartridge",
                    "display_voltage", "dock_polarity", "pedal_resistors", "receiver_calibration",
                )
                keep_visible = finished_homecoming or finished_bay or bay_bench_turn or opening_bay_question
                if keep_visible or fpga_practice or {"selector", "reef_check", "rescue_clock", "scale_bench"}.intersection(screens) or screens in (
                    ("editor", "feeds"), ("feeds", "editor"),
                    ("editor", "graph"), ("graph", "editor"),
                    ("batteries", "graph"), ("graph", "batteries"),
                    ("home", "characters"), ("characters", "home"),
                    ("home", "map"), ("map", "home"),
                    ("bay", "map"),
                    ("lesson", "story"), ("lab", "story"), ("play", "lab"), ("play", "lesson"),
                ):
                    # Keep the destination controls visible behind the wave.
                    self.outgoing.fill("#102a40")
                    self.outgoing.set_alpha(64)
        elif self.outgoing is None:
            for key, (index, box) in pages.items():
                if key not in self.pages:
                    continue
                old, previous = self.pages[key]
                if old == index or previous != box:
                    continue
                demo = app.campaign.example if key == "lesson" else None
                live_controls = demo and (
                    demo.vote is not None or
                    (demo.counting is not None and (old[0] != index[0] or not demo.counting_active))
                )
                if key == "battery":
                    old, before = old
                    index, after = index
                    # At Fit all, the board highlight moves between visible boards.
                    # A wipe would cover the socket the player just picked.
                    if old == index or before == after or before.contains(app.bench.panels[index]):
                        continue
                self.turn(c.screen, box, index > old)
                if key == "dialogue":
                    # Reveal a new sentence on clean paper, never through the previous line.
                    self.outgoing.fill(app.campaign.story.paper)
                    self.direction *= -1
                elif (live_controls or scene == ("presets",) or key in TINTED_PAGES
                      or key is getattr(app.campaign, "star_book", None)):
                    # Keep the current targets and readings visible during the turn.
                    self.outgoing.fill("#102a40")
                    self.outgoing.set_alpha(64)
                break
        self.scene = scene
        self.pages = pages

        app.draw()
        self.table_border(app, seconds)
        if self.outgoing is None:
            return
        self.elapsed += seconds
        duration = TURN_TIME if self.area else DURATION
        if self.elapsed >= duration:
            self.outgoing = self.area = None
        elif self.area:
            draw_turn(c.screen, self.outgoing, self.area, self.direction, self.elapsed / duration)
        else:
            draw_wave(c.screen, self.outgoing, self.elapsed / duration)
