"""The Pygame workbench shares one board and one calculation with the headless demo."""

from html import escape
from pathlib import Path
import textwrap
import webbrowser

import pygame as pg
import pygame_gui as gui

from artwork import board_art, pin_positions, rail_contacts, thumbnail
from breadboard import BATTERIES, BOARDS, demo_board, place, read_board, save_board, simulate
from power_model import Supply
from charts import COLORS, EnergyChart, export_results, runtime_text
from console import BOARD, GOLD, INK, LINE, MINT, MUTED, PANEL, SIZE, TILE, WHITE, Console, pager
from dialogs import Dialogs
from kicad_import import import_board

PARTS_PER_PAGE = 5
SOCKETS_PER_PAGE = 2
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
        self.library_page = self.board_page = 0
        self.chart = None
        self.notice = "Pico + red LED loaded. Click the board drawing for pin labels, or Edit for current and duty."
        self.running = True
        self.save_path = output_dir / "breadboard.json"
        if self.save_path.is_file():
            self.restore()

    def restore(self):
        try:
            self.board, self.supplies, self.target = read_board(self.save_path)
            self.notice = "Saved breadboard loaded. Use Edit load to change its current or duty."
        except (ValueError, OSError) as error:
            self.notice = f"Could not open saved board: {error}"

    def save(self):
        try:
            save_board(self.save_path, self.board, self.supplies, self.target)
            self.notice = f"Saved {self.save_path.parent.name}/breadboard.json. It will reopen next launch."
        except (ValueError, OSError) as error:
            self.notice = f"Could not save board: {error}"

    def add(self, name):
        ref = place(self.board, name, self.catalog.get(name))
        self.board_page = (len(self.board)-1)//SOCKETS_PER_PAGE
        self.notice = f"Placed {ref} on both rails. Click its drawing to inspect it, or Edit to change the load."
        return ref

    def custom(self):
        self.dialogs.edit(self, self.add("Custom load"))

    def set_board(self, board, message):
        self.board = board
        self.board_page = 0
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
                             lambda: self.set_board({}, "Click a catalog part to build your circuit."), "Clear board")

    def toggle(self, ref, jumper):
        socket = self.board[ref]
        setattr(socket, jumper, not getattr(socket, jumper))
        state = "powered" if socket.connected else "disconnected"
        self.notice = f"{ref} is {state}. Both V+ and GND are required to include its load."

    def start_test(self):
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
        self.notice = "Click a part to place it. Use Edit load to change its current or duty."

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
        c.box((24, 169, 288, 385), PANEL, LINE)
        c.text("Parts catalog", 40, 188, 13, WHITE, True)
        c.text("Click a part to place it", 40, 214, 14, MUTED)
        start = self.library_page * PARTS_PER_PAGE
        for row, (name, part) in enumerate(list(self.catalog.items())[start:start+PARTS_PER_PAGE]):
            y = 245+row*48
            rect = pg.Rect(37, y, 261, 42)
            c.box(rect, TILE)
            c.text("+", 48, y+14, 10, MINT, True)
            c.text(name, 71, y+2, 15, WHITE, width=226)
            c.text(f"{part.active_ma:g} mA active", 71, y+23, 12, MUTED)
            c.targets.append((rect, lambda key=name: self.add(key)))
        pager(c, 39, 510, len(self.catalog), PARTS_PER_PAGE, self.library_page,
              lambda p: setattr(self, "library_page", p))
        c.button((176, 506, 120, 31), "Custom load", self.custom)

    def inspect(self, ref):
        profile = self.board[ref].profile
        if profile and profile.art in BOARDS:
            self.pin_ref = ref
            self.notice = f"{ref}  /  Component side. Header labels follow the physical pin order."
            return
        self.dialogs.edit(self, ref)

    def socket_row(self, ref, socket, y):
        c = self.canvas
        center = y+40
        c.text(ref, 354, center-7, 12, INK, width=49)
        art = socket.profile.art if socket.profile else ""
        pic = thumbnail(art, socket.connected)
        drawing = pic.get_rect(center=(542, center))
        contacts = rail_contacts(art, drawing)
        for (x, attr, color), (px, py) in zip(((417, "positive", "#ad4d43"), (925, "ground", "#397287")), contacts):
            on = getattr(socket, attr)
            route = [(x,center), (x,py), (px,py)]
            pg.draw.lines(c.screen, color if on else "#b8ae99", False, route, 3)
            pg.draw.circle(c.screen, INK, (x, center), 9)
            pg.draw.circle(c.screen, color if on else BOARD, (x, center), 6)
            c.targets.append((pg.Rect(x-16, center-16, 32, 32), lambda pin=attr: self.toggle(ref, pin)))
        c.screen.blit(pic, drawing)
        for point, connected, color in zip(contacts, (socket.positive,socket.ground), ("#ad4d43","#397287")):
            pg.draw.circle(c.screen, color if connected else "#827e71", point, 3)
        if art == "led":
            ry = contacts[0][1]
            c.box((456,ry-4,32,9), "#bb9360", "#81694b")
            for dx in (5,11,23):
                c.box((456+dx,ry-3,3,7), "#624d36")
        c.targets.append((pg.Rect(451,y,186,80), lambda: self.inspect(ref)))
        c.box((640,y+3,258,74), "#f5ecd6")
        c.text(socket.label, 650, y+8, 15, INK, width=240)
        status = "Current needed" if socket.profile is None else f"{socket.profile.active_ma:g} mA active"
        c.text(status, 650, y+32, 12, "#42515a", width=236)
        c.button((648,y+51,79,23), "Edit load", lambda: self.dialogs.edit(self, ref))
        if art in BOARDS:
            c.button((736,y+51,83,23), "Pinout", lambda: self.inspect(ref))

    def pinout(self):
        c = self.canvas
        socket = self.board[self.pin_ref]
        key = socket.profile.art
        board = BOARDS[key]
        c.text(board["model"], 24, 128, 18, WHITE, True)
        c.button((818,115,158,36), "<  Workbench", self.back)
        c.box((24,166,620,458), PANEL, LINE)
        c.text("TOP VIEW", 40, 182, 10, MINT, True)
        pic = board_art(key, socket.connected)
        rect = pic.get_rect(midtop=(334,216))
        c.screen.blit(pic, rect)
        for row, y in enumerate(pin_positions(key)):
            cy = rect.top+y
            pg.draw.line(c.screen, LINE, (rect.left-17,cy), (rect.left+3,cy))
            pg.draw.line(c.screen, LINE, (rect.right-3,cy), (rect.right+17,cy))
            c.text(board["left"][row], rect.left-168, cy-8, 13, WHITE)
            c.text(board["right"][row], rect.right+22, cy-8, 13, WHITE)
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

    def breadboard(self):
        c = self.canvas
        c.box((328, 169, 648, 385), PANEL, LINE)
        c.text("Breadboard", 347, 188, 13, WHITE, True)
        powered = sum(s.connected for s in self.board.values())
        c.text(f"{powered} / {len(self.board)} powered", 810, 185, 15, MINT)
        c.text("Click a board to inspect its pins. Click V+ or GND to unplug a load.", 347, 214, 14, MUTED)
        c.box((346, 245, 612, 238), BOARD, "#b5ab97")
        c.text("REF", 355, 254, 11, INK)
        c.text("V+", 408, 254, 11, "#913c36")
        c.text("GND", 911, 254, 11, "#28596c")
        for x in (417, 925):
            pg.draw.line(c.screen, "#b8a78d", (x, 275), (x, 467), 2)
        for x in range(437, 912, 14):
            for y in range(290, 477, 14):
                pg.draw.rect(c.screen, "#bfb7a2", (x, y, 3, 3))
        self.board_page = min(self.board_page, max(0, (len(self.board)-1)//SOCKETS_PER_PAGE))
        start = self.board_page * SOCKETS_PER_PAGE
        for i, (ref, socket) in enumerate(list(self.board.items())[start:start+SOCKETS_PER_PAGE]):
            self.socket_row(ref, socket, 278+i*94)
        if not self.board:
            c.box((505, 331, 314, 53), TILE)
            c.text("Select a part from the catalog", 537, 348, 15)
        pager(c, 346, 510, len(self.board), SOCKETS_PER_PAGE, self.board_page,
              lambda p: setattr(self, "board_page", p))
        c.button((703, 506, 120, 31), "Save board", self.save)
        c.button((836, 506, 122, 31), "Clear board", self.clear)

    def workbench(self):
        c = self.canvas
        c.text("Workbench", 24, 127, 20, WHITE, True)
        c.button((677, 115, 140, 36), "Battery setup", lambda: self.dialogs.supply(self))
        c.button((830, 115, 146, 36), "Import KiCad", lambda: self.dialogs.file(self.import_file))
        self.library()
        self.breadboard()
        c.box((24, 568, 952, 59), TILE, LINE)
        baseline = self.supplies[0]
        pack_name = next((name for name, p in BATTERIES.items() if
                          (p["capacity_mah"], p["battery_v"]) == (baseline.capacity_mah, baseline.battery_v)), "Custom")
        c.text(f"BASELINE  /  {pack_name.upper()}", 40, 578, 9, MINT, True)
        c.text(f"{baseline.capacity_mah:g} mAh  /  {baseline.battery_v:g} V", 40, 596, 15)
        c.text("SHARED TARGET", 346, 578, 9, MINT, True)
        c.text(f"{self.target:g} hours", 346, 596, 15)
        c.button((806, 578, 154, 36), "Run test   >", self.start_test, MINT, INK)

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
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            self.canvas.hit(event.pos)
        if event.type == pg.DROPFILE and self.chart is None and self.pin_ref is None:
            self.import_file(Path(event.file))
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE and (self.chart or self.pin_ref):
            self.back()


def play(catalog, output_dir):
    pg.init()
    try:
        pg.display.set_caption("Battery Quest | Battery Life Planner")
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
