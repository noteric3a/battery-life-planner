"""A visiting guide over the player's existing board or measurement bench."""

from functools import cached_property
from itertools import product
from math import sin

import pygame as pg

from battery_quest.common.console import INK, WHITE, font
from battery_quest.common.menu_keys import MODIFIER_KEYS
from battery_quest.island import guide_buttons, six_seven, supply_note
from battery_quest.island import island_dancer as dancer
from battery_quest.island import island_elephant as elephant
from battery_quest.island.guide_reaction import reply_pose, show_thought
from battery_quest.island.island_art import DEEP, SEA, SUN, center, point_out, wrap
from battery_quest.island.island_story import shark_pose, speech_frame
from battery_quest.island.strip_guide import StripGuide
from battery_quest.island.strip_zoom import ContactZoom
from battery_quest.meter_bay import triple_t

ENTER, LEAVE = 0.68, 0.56
PAID_HINT = "Get a hint   •   Costs 1 star"
HELP_BUTTON = pg.Rect(956, 465, 290, 36)
EXPLAIN = pg.Rect(665, 728, 197, 39)
OTHER_END = pg.Rect(916, 564, 322, 58)
REVIEW = (pg.Rect(25, 730, 31, 34), pg.Rect(879, 730, 31, 34))
# Keep Meter Bay's probes fixed, including during the walk back to the bench.
GUIDE_SLOT = pg.Rect(0, 608, 181, 170)
BUBBLE = pg.Rect(218, 618, 1043, 154)
TIP_X = BUBBLE.left - 22
TEXT_BOX = pg.Rect(236, 662, 727, 105)
WIDE_BUBBLE = pg.Rect(131, 692, 1130, 83)
WIDE_TEXT = pg.Rect(147, 695, 778, 77)
WIDE_KEYS = (pg.Rect(1118, 6, 152, 52), pg.Rect(938, 702, 108, 63), pg.Rect(1057, 702, 190, 63))
EXPLAIN_BOX = pg.Rect(19, 638, 1242, 134)
EXPLAIN_KEYS = (pg.Rect(905, 647, 164, 51), pg.Rect(1081, 647, 164, 51), pg.Rect(905, 706, 340, 56))
STRIP_ZOOM = pg.Rect(905, 706, 164, 56)
STRIP_DONE = pg.Rect(1081, 706, 164, 56)
HELP_KEYS = (pg.Rect(977, 647, 152, 52), pg.Rect(1139, 647, 108, 52), pg.Rect(977, 709, 270, 55))
LEAVE_HELP = pg.Rect(977, 709, 70, 55)
TURN_HELP = pg.Rect(1057, 709, 190, 55)
ENTER_KEYS = (pg.K_RETURN, pg.K_KP_ENTER)
READ_KEYS = (pg.K_p, pg.K_ESCAPE, pg.K_LEFT, pg.K_RIGHT, pg.K_SPACE, *ENTER_KEYS)


class HintVisit:
    """Keep the board or bench visible while a guide speaks."""

    def __init__(self, c, guide, title, lines, *, target=None, paid=False, board_help=False):
        """Keep camera position, probe readings and unfinished wires visible behind the guide."""
        self.c, self.guide, self.title = c, guide, title
        self.board = c.screen.copy()
        self.clean_board = None
        self.board_help = board_help
        self.mood = "explain"
        self.wait_for_input = False
        self.supplies = ()
        self.board_source = None
        self.pointing = False
        self.shade = pg.Surface(self.board.get_size())
        self.shade.fill("#041525")
        self.lines = lines
        self.illustration = None
        self.part_map = None
        self.zoom_view = None
        self.reading_note = None
        self.illustrated_page = None
        self.target = target
        self.spot = target  # Paid hints can point without changing to free practice controls.
        self.focus = None
        self.paid = paid
        self.guide_restored = False
        self.painted_page = None
        self.page = 0
        self.previous = None
        self.previous_line = None
        self.drawn_line = None
        self.reaction = self.reacted_at = None
        self.turned = 0
        self.wide = False
        self.age = self.read = 0
        self.leaving = None
        self.exit_sprite = None
        self.close_key = self.close_click = None
        self.paused = c.reduced_motion
        c.press_point = None  # The launch button has folded away with its drawer.
        c.targets.clear()

    @property
    def bubble(self):
        if self.target is not None or self.board_help:
            # When the board is crowded, reserve a seat for the guide beside the text.
            box = EXPLAIN_BOX.copy()
            if not self.pointing:
                box.x = 221 if self.wide else 270
                box.width = EXPLAIN_BOX.right - box.x
            return box
        return WIDE_BUBBLE if self.wide else BUBBLE

    @property
    def explain_text(self):
        if self.target is None and not self.board_help:
            return WIDE_TEXT if self.wide else TEXT_BOX
        # Share the extra width of the Pause key between the two margins.
        inset = 18 if self.board_help else 22
        x = self.bubble.x + inset
        return pg.Rect(x, 682, self.controls[0].left - (inset - 4) - x, 85)

    @property
    def can_zoom(self):
        """Compare the real marked contact on the last page of a free explanation."""
        strip = isinstance(self.illustration, StripGuide) and self.illustration.detail is not None
        return (self.target is not None and not self.paid and self.focus is not None
                and self.page == len(self.lines) - 1 and (strip or self.part_map is not None))

    @property
    def zoomed(self):
        return self.zoom_view is not None

    def toggle_zoom(self):
        if self.can_zoom and self.illustrated_page == self.page:
            self.c.targets.clear()
            self.painted_page = self.illustrated_page = None
            self.zoom_view = None if self.zoomed else ContactZoom(self)

    def swap_end(self):
        """Flip the two frozen pictures without changing the selected hole on the board."""
        if self.zoomed and self.zoom_view.other_end and self.illustrated_page == self.page:
            self.c.targets.clear()
            self.painted_page = self.illustrated_page = None
            self.zoom_view.swap(self.age)

    @property
    def controls(self):
        if self.board_help:
            if len(self.lines) > 1:
                return HELP_KEYS[0], HELP_KEYS[1], TURN_HELP
            return HELP_KEYS
        if self.target is not None:
            if self.can_zoom:
                return EXPLAIN_KEYS[0], EXPLAIN_KEYS[1], STRIP_DONE
            return EXPLAIN_KEYS
        return WIDE_KEYS if self.wide else HELP_KEYS

    @property
    def floor_top(self):
        if self.target is not None or self.board_help:
            return EXPLAIN_BOX.top - 8
        return WIDE_BUBBLE.top - 8 if self.wide else GUIDE_SLOT.top

    @cached_property
    def pointing_area(self):
        """Reserve the exposed strip before choosing a pose or a portrait on this frozen board."""
        area = self.focus[1]
        reserve = getattr(self.illustration, "reserve_strip", None)
        return reserve(area) if reserve else area

    @cached_property
    def pin_badge(self):
        """Find headroom on the frozen board when both side poses are blocked."""
        (x, y), area = self.focus[0], self.pointing_area
        sizes = ((192, 134), (164, 116), (140, 98))
        for distance, size, side in product((24, 36, 48, 60), sizes, (-1, 1)):
            width, height = size
            # Leave room for a wire crossing just outside the target ring.
            edge = y + side * (area.radius + distance)
            tail = pg.Rect(x - 11, min(edge, edge - side * 14), 23, 15)
            shift = width // 2 - 16
            for dx in (0, -shift // 2, shift // 2, -shift, shift):
                box = pg.Rect(0, 0, width, height)
                box.center = x + dx, edge + side * (height // 2)
                # Keep even the moving tip clear of the terminal ring.
                if all(area.bounds.contains(rect) and rect.collidelist(area.occupied) < 0
                       and rect.collidelist(area.traces) < 0 for rect in (tail, box)):
                    return box, side

    def hover(self, image, t):
        box, side = self.pin_badge
        x = self.focus[0][0]
        y = box.bottom if side < 0 else box.top
        bounce = round(2 * sin(6 * t))
        for pad, ink in ((2, DEEP), (0, SUN)):
            pg.draw.polygon(self.c.screen, ink, ((x - 9 - pad, y), (x + 9 + pad, y),
                                                (x, y - side * (10 + pad + bounce))))
        for inset, color in ((0, DEEP), (2, SUN), (5, SEA)):
            frame = box.inflate(-inset * 2, -inset * 2)
            self.c.box(frame.inflate(-8, 0), color)
            self.c.box(frame.inflate(0, -8), color)
        rect = image.get_rect().fit(box.inflate(-12, -12))
        rect.y += bounce
        self.c.screen.blit(pg.transform.scale(image, rect.size), rect)

    @property
    def current_line(self):
        if self.zoomed and self.zoom_view.swapped:
            return self.illustration.other_clue
        if self.reaction:
            return self.reaction.line
        if (practice_line := getattr(self.illustration, "practice_line", None)) and (line := practice_line(self.page)):
            return line
        return self.lines[self.page]

    @property
    def manual(self):
        """Give a student as much time as needed to finish a practice task."""
        return (self.wait_for_input or self.target is not None
                or self.page == getattr(self.illustration, "manual_page", None))

    @property
    def duration(self):
        """Give longer dialogue more time and always allow at least six seconds."""
        return max(6, 2 + 0.36 * len(self.lines[self.page].split()))

    @property
    def entering(self):
        """Skip the walk entirely for players who prefer reduced motion."""
        return not self.c.reduced_motion and self.age < ENTER

    def step(self, offset=1):
        """Show another page of the same hint without charging another star."""
        self.c.targets.clear()
        self.zoom_view = None
        self.painted_page = None
        self.illustrated_page = None
        if self.page + offset >= len(self.lines):
            self.leave()
        else:
            self.previous = self.page
            # A choice and Next can arrive in one frame. Slide only words the player saw.
            self.previous_line = self.drawn_line if self.target is not None or self.reaction else self.lines[self.page]
            self.reaction = self.reacted_at = None
            self.turned = self.age
            self.page = max(0, self.page + offset)
            self.read = 0

    def read_next(self, offset=1):
        """Require the current page to be displayed before another press can turn it."""
        if self.painted_page == self.page:
            self.painted_page = None
            self.step(offset)

    def leave(self):
        """Retire the dialogue controls before the guide turns toward the exit."""
        self.c.targets.clear()
        self.zoom_view = None
        self.leaving = LEAVE * (1 - self.age / ENTER) if self.entering else 0

    def pause(self):
        """Hold the current page until the player resumes or advances manually."""
        self.paused = not self.paused

    def advance(self, dt):
        """Return True once the guide has walked clear of the board."""
        before = self.age
        self.age += dt
        if self.leaving is not None:
            self.leaving += dt
        elif self.target is None and (not self.paused or (self.manual and not self.wait_for_input)):
            self.read += dt if self.c.reduced_motion else max(0, self.age - max(before, ENTER))
            while not self.manual and self.read >= self.duration:
                extra = self.read - self.duration
                self.step()
                if self.leaving is not None:
                    self.leaving = extra
                    break
                self.read = extra
                self.turned -= extra
        return self.leaving is not None and (self.c.reduced_motion or self.leaving >= LEAVE)

    def interrupts_exit(self, event):
        """A new press can send the guide on its way. Hover and held keys cannot."""
        if self.leaving is None:
            return False
        if event.type == pg.KEYDOWN:
            return not getattr(event, "repeat", False) and event.key not in MODIFIER_KEYS
        if event.type == pg.MOUSEBUTTONDOWN:
            return event.button in (1, 2, 3)
        return event.type == pg.MOUSEWHEEL and bool(getattr(event, "x", 0) or getattr(event, "y", 0))

    def consumes_exit_input(self, event):
        """A second dismissal or a press on covered controls only finishes the exit."""
        if event.type == pg.KEYDOWN:
            practice_keys = getattr(self.illustration, "practice_keys", ())
            if self.board_help and (event.key in READ_KEYS or event.key in practice_keys):
                return True
            if self.target is None and not self.board_help and (self.illustration or self.close_key != pg.K_ESCAPE):
                # Esc can hand keys back to a visible bench. A practice circuit
                # replaces that bench, so even Esc must wait for the real view.
                return True
        if self.target is not None or self.board_help and event.type != pg.KEYDOWN:
            return self.interrupts_exit(event)
        if event.type == pg.KEYDOWN:
            return (event.key in (pg.K_ESCAPE, self.close_key)
                    or event.key in ENTER_KEYS and self.close_key in ENTER_KEYS)
        if event.type == pg.MOUSEBUTTONDOWN:
            # Until the first exit frame, Pause can still cover the Meter
            # button. After that frame, the exposed instrument is live.
            if self.exit_sprite is None or event.pos[1] >= self.floor_top or self.exit_sprite.collidepoint(event.pos):
                return True
            # The docked help button can spend another star as soon as it reappears.
            if not self.wide and HELP_BUTTON.collidepoint(event.pos):
                return True
            return bool(self.close_click and pg.Vector2(self.close_click[0]).distance_squared_to(event.pos) <= 25)
        return False

    def event(self, event):
        """Remember the press that dismissed the guide so it cannot hit the board twice."""
        if self.leaving is not None:
            return
        self.reading_event(event)
        if self.leaving is not None:
            if event.type == pg.KEYDOWN:
                self.close_key = event.key
            elif event.type == pg.MOUSEBUTTONDOWN:
                self.close_click = event.pos, self.c.animation_time

    def reading_event(self, event):
        """Route the live dialogue, including its isolated practice circuit."""
        if event.type == pg.WINDOWFOCUSLOST and not self.manual:
            self.paused = True
            return
        # The practice controls are stationary while dialogue slides in. Let them work
        # on their first visible frame, but never while the previous board is still up.
        visible = self.target is None or self.illustrated_page == self.page
        if self.illustration and visible and not self.entering and self.illustration.event(self.c, self.page, event):
            self.reaction = self.illustration.reply()
            self.reacted_at = self.age
            self.read = 0  # Give the player time to study a change they just made.
            return
        if event.type == pg.KEYDOWN:
            if getattr(event, "repeat", False) or getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI):
                return
            pause, back, forward = self.controls
            if event.key == pg.K_ESCAPE:
                self.leave()
            elif event.key == pg.K_z and self.can_zoom and self.illustrated_page == self.page:
                self.c.press(STRIP_ZOOM.center)
                self.toggle_zoom()
            elif event.key == pg.K_TAB and self.zoomed and self.zoom_view.other_end and visible:
                self.c.press(OTHER_END.center)
                self.swap_end()
            elif event.key == pg.K_p and self.wait_for_input:
                self.pause()
            elif self.manual:
                if event.key == pg.K_LEFT and self.page:
                    self.c.press(back.center)
                    self.read_next(-1)
                elif event.key in (pg.K_SPACE, pg.K_RIGHT, *ENTER_KEYS):
                    if self.entering:
                        self.age = ENTER
                    else:
                        self.c.press(forward.center)
                        self.read_next()
            elif event.key == pg.K_p and not self.illustration:
                self.c.press(pause.center)
                self.pause()
            elif event.key == pg.K_LEFT and self.page:
                self.c.press(back.center)
                self.turn(-1)
            elif event.key in (pg.K_SPACE, pg.K_RIGHT, *ENTER_KEYS):
                if self.entering:
                    self.age = ENTER
                else:
                    self.c.press(forward.center)
                    self.turn()
        elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            if self.entering:
                self.age = ENTER
            elif self.zoomed and self.zoom_view.other_end and OTHER_END.collidepoint(event.pos):
                self.c.hit(event.pos)
            elif self.bubble.collidepoint(event.pos) or self.controls[0].collidepoint(event.pos):
                self.c.hit(event.pos)
            elif self.target is None and (exit_button := getattr(self.illustration, "exit_button", None)):
                if exit_button.collidepoint(event.pos):
                    self.leave()
            elif self.target is None and not (self.paused or self.manual or self.illustration):
                self.leave()

    def turn(self, offset=1):
        """Let Back undo a visible turn, but wait for the words to settle before Next."""
        if offset > 0 and not self.settled:
            return
        self.read_next(offset)

    @property
    def turn_progress(self):
        if self.c.reduced_motion or self.previous is None:
            return 1
        return min(1, (self.age - self.turned) / .17)

    @property
    def settled(self):
        return self.turn_progress == 1

    @property
    def board_bounds(self):
        """Move a wide snapshot into its unused header, keeping every contact at 1:1."""
        if self.focus:
            return self.pointing_area.bounds
        if self.board_source:
            return self.board_source.move(0, 6 - self.board_source.top) if self.wide else self.board_source

    def draw(self):
        """Walk in from the left, speak at the board edge, then turn and retrace the path."""
        c = self.c
        c.targets.clear()
        exiting = self.leaving is not None
        walking = self.entering or exiting
        progress = self.age / ENTER if self.entering else 1
        if exiting:
            progress = max(0, 1 - self.leaving / LEAVE)
        if bounds := self.board_bounds:
            # The old toolbars can contain an exact repair or a paid hint. Keep the circuit itself in view.
            c.screen.fill(DEEP)
            source = self.board_source or bounds
            dy = round((source.top - bounds.top) * (1 - progress) ** 2)
            c.screen.blit(self.board, bounds.move(0, dy), source)
        else:
            c.screen.blit(self.board, (0, 0))
            if self.board_help:
                # The docked board keeps its instruments, without the old price or toolbar.
                c.box(HELP_BUTTON.inflate(6, 8), SEA)
                c.box((0, 610, 936, 174), DEEP)
                c.box((936, 631, 344, 153), DEEP)
        triple = self.guide == triple_t.NAME
        self.shade.set_alpha(round((84 if self.wide else 145) * min(1, progress * 1.7)))
        c.screen.blit(self.shade, (0, 0))
        if self.reading_note and not walking:
            # Read-only marks stay with the recorded bench. Pause holds the ruler too.
            self.reading_note.draw(c, self.page, self.wide, self.read)
        practice_page = False
        if not walking and self.zoomed:
            self.zoom_view.draw(c, self.age)
            if self.zoom_view.other_end:
                guide_buttons.draw(c, OTHER_END, "Other end", self.swap_end)
            self.illustrated_page = self.page
            practice_page = True
        elif not walking and self.illustration:
            practice_page = self.illustration.draw(c, self.page, 0 if c.reduced_motion else self.read)
            self.illustrated_page = self.page
            c.targets.clear()  # Only the dialogue controls belong to the player.
        if not self.focus and not self.board_help:
            # Cover inactive bench controls only below the last row of contacts.
            c.box((0, self.floor_top, 1280, 784 - self.floor_top), DEEP)
        if self.focus and not walking and not practice_page:
            pos, clearance = self.focus[0], self.pointing_area
            gesture = {six_seven.NAME: six_seven.point_at, dancer.NAME: dancer.point_at,
                       elephant.NAME: elephant.point_at}.get(self.guide)
            if point_out(c, pos, self.age, (-1, -1), gesture=gesture, clearance=clearance, linger=True):
                self.dialogue(pointing=True)
                return
        distance = round((348 if triple else 296) * progress)
        t = 0 if c.reduced_motion else self.age
        talking = (
            not walking and not c.reduced_motion and not self.paused and self.read < self.duration * 0.83
        )
        reaction = self.reaction if practice_page else None
        elapsed = self.age - self.reacted_at if reaction else 0
        if practice_page and self.manual:
            # Free explanations wait for the student. Let the guide rest between replies.
            talking = talking and self.age - self.turned < 2.4
        performance = {}
        if self.board_help and not triple:
            # Show all the words immediately. Match the story's jaw and brow to the reading timer.
            characters = round(len(self.current_line) * self.read / (.83 * self.duration))
            voice = speech_frame(self.current_line, characters, self.read) if talking else 0
            performance = dict(mood=self.mood, voice=voice)
        artist = {elephant.NAME: elephant, dancer.NAME: dancer, triple_t.NAME: triple_t, six_seven.NAME: six_seven}.get(self.guide)
        if reaction:
            image, lift = reply_pose(self.guide, reaction, elapsed, c.reduced_motion or self.paused)
        elif artist:
            image, lift = artist.hint_pose(t, distance, walking, not exiting, talking, **performance)
        else:
            pose = shark_pose(t, distance * 1.6, walking, not exiting, talking, **performance)
            image = pg.transform.scale_by(pose, 2.1)
            lift = -6
        if self.focus and not walking and not practice_page and self.pin_badge:
            self.hover(image, t)
            self.dialogue(pointing=True)
            return
        if self.target is not None or self.board_help:
            # The docked board ends higher, so its original full-height pose still fits.
            slot = (186, 128) if self.wide else (232, 158)
            bounds = image.get_rect().fit((0, 0, *slot))
            image = pg.transform.scale(image, bounds.size)
            home = 103 if self.wide else 122
            if practice_page and self.wide:
                home = 95  # Keep the full-size pose clear of the thought bubble.
            x = round(home * (2 * progress - 1))
            lift = max(-4, min(4, lift))
            floor = 771
        elif self.wide:
            # Leave the lower power rails and every contact on the big board exposed.
            bounds = image.get_rect().fit((0, 0, 136, 87))
            image = pg.transform.scale(image, bounds.size)
            x = round(118 * progress) - 59
            lift = max(-3, min(2, round(lift / 2)))
            floor = 775
        else:
            x = round(GUIDE_SLOT.width * progress) - GUIDE_SLOT.centerx
            floor = 770
            if not triple:
                fitted = image.get_rect().fit(GUIDE_SLOT.inflate(-8, -12))
                image = pg.transform.scale(image, fitted.size)
        width = image.get_width() * 2 // 3
        pg.draw.ellipse(c.screen, "#061420", (x - width // 2, floor - 7, width, 12))
        sprite = image.get_rect(midbottom=(x, floor - lift))
        self.exit_sprite = sprite if exiting else None
        c.screen.blit(image, sprite)
        if not walking:
            if reaction:
                show_thought(c, reaction, self.wide, elapsed, bench=triple)
            self.dialogue()

    def page_text(self, box, size):
        """Slide just the words between pages. Buttons never move under the pointer."""
        c = self.c
        clip = c.screen.get_clip()
        c.screen.set_clip(clip.clip(box))
        distance = box.w + 24
        shift = round(distance * (1 - self.turn_progress) ** 2)
        if self.previous is not None and self.previous > self.page:
            shift = -shift

        def draw(line, x, page):
            evidence = getattr(self.illustration, "draw_tested_row", None)
            if page == 0 and evidence:
                since = None if c.reduced_motion or self.page != 0 else self.age - (
                    self.turned if self.previous is not None else ENTER)
                evidence(c, box.move(x - box.left, 0), since)
            elif self.supplies and page == 0:
                since = self.age - (self.turned if self.previous is not None else ENTER)
                supply_note.draw(c, self.supplies, box.move(x - box.left, 0), since if self.page == 0 else -1)
            elif font(size).size(line)[0] <= box.width:
                c.text(line, x, box.centery - font(size).get_height() // 2, size, INK)
            else:
                wrap(c, line, (x, box.y, box.w, box.h), size, INK, 2, dialogue=True)

        if self.reaction:
            shift = 0
        if shift:
            draw(self.previous_line, box.x + shift + (-distance if shift > 0 else distance), self.previous)
        self.drawn_line = self.current_line
        draw(self.drawn_line, box.x + shift, self.page)
        c.screen.set_clip(clip)

    def explain_dialogue(self, box, label):
        """Keep the address and step count next to the name, above two full-size lines."""
        c = self.c
        left = box.x + 17
        name = self.guide.upper()
        width = font(22).size(label)[0] + 30
        size = 20
        limit = self.explain_text.right - (0 if self.manual else 100)
        while size > 14 and left + font(size, True).size(name)[0] + 28 + width > limit:
            size -= 1
        name_width = font(size, True).size(name)[0] + 28
        c.box((left, box.y + 1, name_width, 37), DEEP)
        center(c, name, (left + name_width // 2, box.y + 20), size, SUN, True)
        c.box((left + name_width, box.y + 1, width, 37), SEA)
        center(c, label, (left + name_width + width // 2, box.y + 20), 22, WHITE)
        if self.manual and len(self.lines) > 1:
            marker = self.page
            if not self.settled:
                marker += (self.previous - self.page) * (1 - self.turn_progress) ** 2
            strip = pg.Rect(left + name_width, box.y + 36, width, 6)
            guide_buttons.steps(c, strip, len(self.lines), marker)
        self.page_text(self.explain_text, 32)
        return left + name_width + width

    def dialogue(self, *, pointing=False):
        """Keep the hint and its reading controls below the breadboard contacts."""
        c = self.c
        self.pointing = pointing
        pause, back, forward = self.controls
        box = self.bubble
        y = box.centery - 16 if not self.wide else box.centery
        for extra, ink in ((6, DEEP), (3, "#d6934c"), (0, "#fff8df")):
            pg.draw.rect(c.screen, ink, box.inflate(2 * extra, 2 * extra), border_radius=12 if self.wide else 16)
            if not pointing:
                pg.draw.polygon(c.screen, ink, [(box.x + 4, y - 16 - extra), (box.x - 22 - extra, y),
                                                (box.x + 4, y + 16 + extra)])
        label = "Example" if self.supplies and self.page == 0 else self.title
        if self.zoomed and self.zoom_view.swapped:
            label = self.zoom_view.address
        if len(self.lines) > 1:
            label += f"  ·  {self.page + 1} / {len(self.lines)}"
        if self.wide and self.target is None and not self.board_help:
            # The full-size bench ends at y=684. Use the inactive map and
            # instrument slots for the heading and Pause, keeping the reading.
            c.box((0, 0, 333, 64), DEEP)
            c.box((1117, 0, 163, 64), DEEP)
            center(c, self.guide.upper(), (165, 16), 19, SUN, True)
            center(c, label, (165, 42), 22, WHITE)
            bar = pg.Rect(14, 56, 304, 6)
            self.page_text(WIDE_TEXT, 30)
        else:
            end = self.explain_dialogue(box, label)
            bar = pg.Rect(end + 16, box.top + 17, self.explain_text.right - end - 16, 7)
        last = self.page == len(self.lines) - 1
        if self.manual:
            guide_buttons.draw(c, pause, "Close", self.leave)
        else:
            guide_buttons.draw(c, pause, "Resume" if self.paused else "Pause", self.pause,
                               shortcut=not self.illustration)
            if self.board_help and len(self.lines) > 1:
                guide_buttons.draw(c, LEAVE_HELP, "Close", self.leave)
            self.timer(bar)
        if self.settled or not self.manual:
            self.painted_page = self.page
        turn = self.read_next if self.manual else self.turn
        if self.page:
            guide_buttons.draw(c, back, "Back", lambda: turn(-1))
        if self.can_zoom:
            guide_buttons.draw(c, STRIP_ZOOM, "Board" if self.zoomed else "Zoom", self.toggle_zoom)
        guide_buttons.draw(c, forward, "Done" if last else "Next", turn)

    def timer(self, bar):
        self.c.box(bar, "#e4d7b8")
        bar.w = round(bar.w * (1 - self.read / self.duration))
        self.c.box(bar, "#1a8d7e")
