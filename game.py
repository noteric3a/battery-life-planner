"""The Pygame workbench shares one board and one calculation with the headless demo."""

from html import escape
from pathlib import Path
import textwrap
import webbrowser

import pygame as pg
import pygame_gui as gui

from artwork import board_art, pin_positions
from bench_view import BenchView
from wiring import TOP_MINUS, TOP_PLUS, Wiring, art_of, hole, normalized_wire, pin_end
from breadboard import BATTERIES, BOARDS, Board, demo_board, place, read_board, save_board, simulate
from power_model import Supply
from charts import COLORS, EnergyChart, export_results, runtime_text
from console import GOLD, INK, LINE, MINT, MUTED, PANEL, SIZE, TILE, WHITE, Console, pager
from dialogs import Dialogs
from kicad_import import import_board

PARTS_PER_PAGE = 6
TEST_SECONDS = 12


class Workbench:
    def __init__(self, screen, catalog, output_dir):
        self.canvas = Console(screen)
        self.manager = gui.UIManager(SIZE, Path(__file__).with_name("theme.json"))
        self.dialogs = Dialogs(self.manager)
        self.catalog, self.output_dir = catalog, output_dir
        self.board = demo_board(catalog, ("Raspberry Pi Pico", "Kingbright WP7113ID"))
        pack = BATTERIES["Adafruit #328"]
        self.supplies = [Supply(pack["capacity_mah"], pack["battery_v"])] * 2
        self.target = 96
        self.pin_ref = None
        self.library_page = 0
        self.chart = None
        self.board.wiring = Wiring()
        self.board.wiring.positions = {"P1": (0, 2, 2), "P2": (0, 25, 7)}
        self.board.wiring.wires = {
            normalized_wire(a, b)
            for a, b in (
                (hole(0, 1, TOP_PLUS), pin_end("P1", "right0")),
                (hole(0, 4, TOP_MINUS), pin_end("P1", "right2")),
                (pin_end("P1", "left19"), pin_end("P2", "A")),
                (hole(0, 26, TOP_MINUS), pin_end("P2", "K")),
            )
        }
        self.bench = BenchView(self)
        self.bench.selected = "P1"
        self.notice = "GP15 drives the red LED through its series resistor. Drag a sensor from the catalog to add it."
        self.running = True
        self.save_path = output_dir / "breadboard.json"
        if self.save_path.is_file():
            self.restore()

    def restore(self):
        try:
            board, supplies, target = read_board(self.save_path)
            self.set_board(board, "Saved breadboard loaded. Click two pins or holes to add a jumper.")
            self.supplies, self.target = supplies,target
        except (ValueError, OSError) as error:
            self.notice = f"Could not open saved board: {error}"

    def save(self):
        try:
            save_board(self.save_path, self.board, self.supplies, self.target)
            self.notice = f"Saved {self.save_path.parent.name}/breadboard.json. It will reopen next launch."
        except (ValueError, OSError) as error:
            self.notice = f"Could not save board: {error}"

    def place_part(self, name):
        return place(self.board, name, self.catalog.get(name))

    def custom(self):
        ref = self.place_part("Custom load")
        layout = self.board.wiring
        pos = layout.free_position(self.board, "", self.bench.page)
        layout.positions[ref] = pos
        self.bench.page_to(pos[0])
        self.bench.selected = ref
        self.bench.refresh()
        self.dialogs.edit(self, ref)

    def remove_part(self, ref):
        self.board.wiring.forget(ref)
        del self.board[ref]
        self.bench.cancel()
        self.bench.selected = None
        self.bench.refresh()

    def update_part(self, ref, name, profile):
        socket = self.board[ref]
        if art_of(socket) != profile.art:
            self.change_footprint(ref, profile.art)
        socket.label, socket.profile = name, profile
        self.bench.refresh()

    def change_footprint(self, ref, art):
        layout = self.board.wiring
        spot = layout.positions[ref]
        layout.change_pins(ref, art_of(self.board[ref]), art)
        if not layout.fits(self.board, art, spot, ref):
            spot = layout.free_position(self.board, art, spot[0], ref)
        layout.positions[ref] = spot
        self.bench.cancel()
        self.bench.page_to(spot[0])
        self.bench.selected = ref
        self.notice = "Footprint changed. Review the connections on the replacement part."

    def set_board(self, board, message):
        design = Board(board)
        design.wiring = getattr(board, "wiring", None) or Wiring.from_parallel(design)
        self.board = design
        self.bench = BenchView(self)
        self.pin_ref = None
        self.notice = message

    def import_file(self, path):
        try:
            board = import_board(path, self.catalog)
        except (ValueError, OSError) as error:
            self.notice = f"Import failed: {error}"
            return
        unknown = sum(s.profile is None for s in board.values())
        message = f"{len(board)} parts from {escape(path.name)}. {unknown} need current values. " \
                  "Replace this breadboard with these parallel loads? Review the rails and duty cycles."
        self.dialogs.confirm("Import circuit", message,
                             lambda: self.set_board(board, f"{path.name} loaded. {unknown} loads need review."),
                             "Use circuit")

    def clear(self):
        self.dialogs.confirm("Clear breadboard", "Remove all loads from this breadboard?",
                             lambda: self.set_board({}, "Drag a catalog part onto an open group of holes."), "Clear board")

    def start_test(self):
        self.bench.cancel()
        try:
            results = simulate(self.board, self.supplies, self.target)
            self.chart = EnergyChart(results)
        except ValueError as error:
            self.notice = str(error)
            return
        self.elapsed, self.last_frame = 0.0, 0.0
        self.paused = False
        self.refresh_plot()
        self.notice = f"Accelerated simulation  •  {len(results[0].components)} of {len(self.board)} loads connected."

    def refresh_plot(self):
        self.hours = self.chart.horizon * (self.elapsed / TEST_SECONDS)
        self.chart.update(self.hours)
        buffer = self.chart.canvas.buffer_rgba()
        self.plot = pg.image.frombuffer(buffer, self.chart.canvas.get_width_height(), "RGBA").copy()
        self.last_frame = self.elapsed

    def advance(self, seconds):
        if self.chart is None or self.paused or self.elapsed >= TEST_SECONDS:
            return
        self.elapsed = min(TEST_SECONDS, self.elapsed+seconds)
        if self.elapsed-self.last_frame >= .10 or self.elapsed == TEST_SECONDS:
            self.refresh_plot()

    def back(self):
        self.chart = None
        self.pin_ref = None
        self.notice = "Drag a part to move it. Click two contacts to wire them. Right-click a lead to remove it."

    def pause(self):
        self.paused = not self.paused

    def export(self):
        try:
            folder = export_results(self.chart.results, self.output_dir)
        except (ValueError, OSError) as error:
            self.notice = f"Export failed: {error}"
            return
        self.notice = f"Saved {folder.parent.name}/{folder.name}/  •  results.json and comparison.png"

    def library(self):
        c = self.canvas
        c.box((24, 178, 211, 357), PANEL, LINE)
        c.text("Parts catalog", 36, 197, 12, WHITE, True)
        c.text("Drag onto the board", 36, 221, 13, MUTED)
        start = self.library_page * PARTS_PER_PAGE
        for row, (name, part) in enumerate(list(self.catalog.items())[start:start+PARTS_PER_PAGE]):
            rect = pg.Rect(34, 247+row*39, 191, 35)
            c.box(rect, TILE)
            c.text(name, rect.x + 8, rect.y + 1, 13, WHITE, width=175)
            c.text(f"{part.active_ma:g} mA active", rect.x + 8, rect.y + 19, 11, MUTED)
            c.targets.append((rect, lambda key=name: self.bench.begin_catalog(key)))
        c.button((151, 495, 74, 28), "Custom", self.custom)
        if len(self.catalog) > PARTS_PER_PAGE:
            pager(
                c,
                34,
                496,
                len(self.catalog),
                PARTS_PER_PAGE,
                self.library_page,
                lambda p: setattr(self, "library_page", p),
            )

    def inspect(self, ref):
        self.bench.drag = self.bench.armed = None
        profile = self.board[ref].profile
        if profile and profile.art in BOARDS:
            self.pin_ref = ref
            self.notice = f"{ref}  /  Click a header label to start a jumper."
            return
        self.dialogs.edit(self, ref)

    def pinout(self):
        c = self.canvas
        socket = self.board[self.pin_ref]
        key = socket.profile.art
        board = BOARDS[key]
        c.text(board["model"], 24, 128, 18, WHITE, True)
        c.button((818,115,158,36), "<  Workbench", self.back)
        c.box((24,166,620,458), PANEL, LINE)
        c.text("TOP VIEW", 40, 182, 10, MINT, True)
        pic = board_art(key, self.pin_ref in self.bench.nets.powered)
        rect = pic.get_rect(midtop=(334,216))
        c.screen.blit(pic, rect)
        for row, y in enumerate(pin_positions(key)):
            cy = rect.top+y
            pg.draw.line(c.screen, LINE, (rect.left-17,cy), (rect.left+3,cy))
            pg.draw.line(c.screen, LINE, (rect.right-3,cy), (rect.right+17,cy))
            c.text(board["left"][row], rect.left-168, cy-8, 13, WHITE)
            c.text(board["right"][row], rect.right+22, cy-8, 13, WHITE)
            for side, x in (("left", rect.left - 170), ("right", rect.right - 14)):
                end = pin_end(self.pin_ref, f"{side}{row}")
                c.targets.append((pg.Rect(x,cy-8,184,16),lambda e=end: self.wire_from_pinout(e)))
        c.box((660,166,316,458), PANEL, LINE)
        c.text(board["revision"], 676, 183, 15, WHITE, width=287)
        c.text("Onboard LEDs", 676, 227, 12, MINT, True)
        for i, (name, function, _, _) in enumerate(board["leds"]):
            c.text(name, 677, 257+i*24, 13, GOLD)
            c.text(function, 724, 257+i*24, 13, WHITE)
        for i, note in enumerate(board["notes"]):
            c.text(note, 677, 371+i*21, 13, MUTED, width=285)
        for i, line in enumerate(textwrap.wrap(socket.profile.basis, 35)):
            c.text(line, 677, 470+i*18, 13, WHITE)
        c.button((676,569,131,35), "Edit load", lambda: self.dialogs.edit(self,self.pin_ref))
        c.button((820,569,138,35), "Official pinout", lambda: webbrowser.open(board["pinout"]))

    def wire_from_pinout(self, end):
        self.back()
        self.bench.choose_pin(end)

    def selection_bar(self):
        c, bench = self.canvas, self.bench
        c.box((24, 546, 952, 36), PANEL, LINE)
        last = max((pos[0] for pos in bench.layout.positions.values()), default=0)
        c.button((29, 550, 29, 25), "<", lambda: bench.page_to(max(0, bench.page - 1)))
        c.text(f"Board {bench.page + 1}", 67, 555, 13, WHITE)
        c.button((132, 550, 29, 25), ">", lambda: bench.page_to(min(last + 1, bench.page + 1)))
        if bench.selected_wire:
            a, b = bench.selected_wire
            c.text(f"{bench.name(a)}  →  {bench.name(b)}", 182, 555, 13, GOLD, width=590)
            c.button((832, 550, 132, 25), "Remove jumper", lambda: bench.remove_wire(bench.selected_wire))
            return
        if bench.selected not in self.board:
            c.text("Select a component body to edit its load.", 182, 555, 14, MUTED)
            return
        ref = bench.selected
        c.text(bench.describe(ref), 182, 555, 14, MINT, width=555)
        c.button((857, 550, 107, 25), "Edit load", lambda: self.dialogs.edit(self, ref))
        if art_of(self.board[ref]) in BOARDS:
            c.button((753,550,94,25),"Pinout",lambda: self.inspect(ref))

    def workbench(self):
        c = self.canvas
        c.text("Workbench", 24, 127, 20, WHITE, True)
        c.button((445, 115, 99, 36), "Save board", self.save)
        c.button((554, 115, 111, 36), "Clear board", self.clear)
        c.button((677, 115, 140, 36), "Battery setup", lambda: self.dialogs.supply(self))
        c.button((830, 115, 146, 36), "Import KiCad", lambda: self.dialogs.file(self.import_file))
        c.text("Top rails supply power   ·   Click two contacts to wire   ·   Right-click a lead to remove",252,157,12,MUTED)
        self.library()
        self.bench.draw(c)
        self.selection_bar()
        baseline = self.supplies[0]
        c.box((24, 590, 952, 39), TILE, LINE)
        c.text(f"Baseline   {baseline.capacity_mah:g} mAh  /  {baseline.battery_v:g} V", 39, 601, 14, WHITE)
        c.text(f"Target   {self.target:g} h", 360, 601, 14, WHITE)
        status = f"{len(self.bench.nets.powered)} / {len(self.board)} powered"
        if self.bench.nets.shorted:
            status = "Power short"
        c.text(status, 587, 601, 14, GOLD)
        c.button((807,595,153,27),"Run test   >",self.start_test,MINT,INK)

    def result_card(self, case, index):
        x, y = 681, 169+index*178
        c = self.canvas
        color = COLORS[index]
        c.box((x, y, 295, 164), PANEL, LINE)
        c.box((x, y, 5, 164), color)
        c.text(case.name.upper(), x+18, y+17, 11, color, True)
        c.text(runtime_text(case.runtime_h), x+18, y+44, 24, WHITE, width=264)
        status = "Meets" if case.runtime_h >= case.target_h else "Misses"
        c.text(f"{status} {case.target_h:g} h target", x+18, y+81, 14, color)
        c.text(f"Average load   {case.load_w*1000:,.2f} mW", x+18, y+111, 13, MUTED, width=262)
        c.text(f"Energy left     {case.remaining_wh(self.hours):,.3f} Wh", x+18, y+135, 13, MUTED, width=262)

    def results_screen(self):
        c = self.canvas
        c.text("Runtime test", 24, 127, 20, WHITE, True)
        c.button((817, 116, 159, 35), "<  Workbench", self.back)
        c.box((24, 169, 641, 385), PANEL, LINE)
        c.text("Energy remaining", 40, 187, 13, WHITE, True)
        c.text("Baseline", 464, 185, 14, COLORS[0])
        c.text("Alternative", 548, 185, 14, COLORS[1])
        c.screen.blit(self.plot, (31, 223))
        for index, case in enumerate(self.chart.results):
            self.result_card(case, index)
        c.box((24, 568, 952, 59), TILE, LINE)
        c.text(f"SIMULATED   {self.hours:,.1f} / {self.chart.horizon:,.1f} h", 40, 580, 15, WHITE, width=556)
        c.box((40, 609, 520, 4), LINE)
        c.box((40, 609, round(520*self.elapsed/TEST_SECONDS), 4), MINT)
        if self.elapsed < TEST_SECONDS:
            label = "Resume" if self.paused else "Pause"
            c.button((662, 580, 122, 32), label, self.pause)
            return
        c.button((662, 580, 122, 32), "Run again", self.start_test)
        c.button((801, 580, 158, 32), "Export results", self.export, MINT, INK)

    def draw(self):
        c = self.canvas
        c.start_frame()
        if self.pin_ref not in self.board or getattr(self.board[self.pin_ref].profile, "art", "") not in BOARDS:
            self.pin_ref = None
        draw_screen = self.workbench
        if self.pin_ref:
            draw_screen = self.pinout
        if self.chart:
            draw_screen = self.results_screen
        draw_screen()
        c.text(self.notice, 25, 638, 13, MUTED, width=950)
        if self.dialogs.open:
            shade = pg.Surface(SIZE, pg.SRCALPHA)
            shade.fill((4, 12, 21, 155))
            c.screen.blit(shade, (0, 0))
        self.manager.draw_ui(c.screen)

    def event(self, event):
        modal = self.dialogs.open
        self.manager.process_events(event)
        self.dialogs.event(event)
        if event.type == pg.QUIT:
            self.running = False
            return
        if modal or self.dialogs.open:
            return
        editing = self.chart is None and self.pin_ref is None
        if editing and self.editor_event(event):
            return
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            self.canvas.hit(event.pos)
        if event.type == pg.DROPFILE and self.chart is None and self.pin_ref is None:
            self.import_file(Path(event.file))
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE and (self.chart or self.pin_ref):
            self.back()

    def editor_event(self, event):
        bench = self.bench
        if event.type == pg.MOUSEMOTION:
            bench.mouse = event.pos
        if event.type == pg.MOUSEBUTTONDOWN:
            return bench.down(event.pos, event.button)
        if event.type == pg.MOUSEBUTTONUP and event.button == 1:
            bench.up(event.pos)
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
            bench.cancel()
        if event.type == pg.KEYDOWN and event.key in (pg.K_DELETE, pg.K_BACKSPACE) and bench.selected_wire:
            bench.remove_wire(bench.selected_wire)
        return False


def play(catalog, output_dir):
    pg.init()
    try:
        pg.display.set_caption("Battery Quest | Breadboard Workbench")
        screen = pg.display.set_mode(SIZE, pg.SCALED)
        app = Workbench(screen, catalog, output_dir)
        clock = pg.time.Clock()
        while app.running:
            seconds = clock.tick(30)/1000
            for event in pg.event.get():
                app.event(event)
            app.advance(seconds)
            app.manager.update(seconds)
            app.draw()
            pg.display.flip()
    finally:
        pg.quit()
