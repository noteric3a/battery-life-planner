"""Drive the practice chapters with the same controls used in the campaign."""

from copy import deepcopy
from unittest.mock import patch

import pygame as pg

from battery_quest.island import (
    clock_copy, clock_lab, clock_prediction, clock_trace,
    deck_board as pcb, digit_zoom, ferry_trial, firefly_book, parcel_replay, signal_deck, swap_replay,
    tower_replay, workshop, workshop_counter, workshop_digit, workshop_firefly, workshop_shift,
    workshop_swap, workshop_tower, workshop_yard,
)
from battery_quest.island.campaign import FPGA_MAP
from battery_quest.island.fpga_logic import PulseEdge


def campaign_state(game):
    """Include the player's position, saved stars and unfinished boards."""
    files = tuple(path.read_bytes() if path.exists() else None for path in (game.path, game.drafts.path))
    return (game.world, game.focus, game.map_view.offset, game.best.copy(), game.bay.best.copy(),
            deepcopy(game.drafts.boards), files)


class PracticeTour:
    """Use visible targets, and check the results before moving to the next chapter."""

    def __init__(self, run, fps):
        self.run, self.game, self.fps = run, run.g, fps
        self.cursor = (1255, 588)

    def move(self, pos, seconds):
        # SDL's dummy display never moves its hardware pointer. Follow the same
        # path for game hover and for the pointer drawn on the recorded image.
        start = pg.Vector2(self.cursor)
        frames = max(1, round(seconds * self.fps))
        for i in range(1, frames + 1):
            t = i / frames
            self.cursor = tuple(round(x) for x in start.lerp(pos, t * t * (3 - 2 * t)))
            self.run.point_at(self.cursor, 1 / self.fps)

    def use(self, rect, read=1.65, *, lead=.13):
        assert any(area == rect for area, _ in self.game.c.targets), (self.game.mode, rect)
        self.move(rect.center, .38)
        self.run.window_click(self.cursor, pause=.2, lead=lead)
        self.run.wait(read, cursor=self.cursor)

    def pause(self, seconds):
        # Leave the diagrams and Pip's next line unobstructed.
        self.move((1255, 588), .35)
        self.run.wait(seconds)

    def play(self):
        g = self.game
        assert g.mode == "map"
        before = campaign_state(g)
        with patch.object(pg.mouse, "get_pos", lambda: self.cursor):
            self.run.video.mark("FPGA practice • Find the trainer on the map")
            self.run.wait(1.5)
            self.use(FPGA_MAP, .6, lead=1.65)
            assert g.mode == "fpga" and g.deck_return == "map"
            self.deck = g.deck
            self.missions()
            self.stations()
            self.use(signal_deck.BACK)
        assert g.mode == "map" and campaign_state(g) == before
        print(f"Verified {len(signal_deck.TASKS)} Signal Deck missions and "
              f"{len(self.yard.badges)} saved Signal Yard badges. Campaign unchanged.", flush=True)

    def clock_lab(self):
        """Take the sheet's practice chips through the same pattern three ways."""
        g = self.game

        def board_state():
            return (campaign_state(g), g.snapshot(), g.bits.copy(), g.stage, g.hints,
                    tuple(g.past), tuple(g.future), g.sheet_module, g.pin_setting, g.pin_stored, g.view.crop.copy())

        assert g.mode == "sheet" and g.sheet_module.label == "D flip-flop"
        before = board_state()
        with patch.object(pg.mouse, "get_pos", lambda: self.cursor):
            self.run.video.mark("Clock practice • D copies an input")
            self.use(clock_lab.OPEN, 2.4)
            assert g.mode == "clock_lab"
            lab = g.clock_lab
            assert lab.chip.kind == "D" and not any(chip.samples for chip in lab.chips)
            self.use(clock_prediction.PREDICT)
            self.pattern((1, 1, 0, 1))
            self.run.video.mark("Clock practice • T holds or flips")
            self.use(clock_lab.TABS[1], 2.35)
            assert lab.chip.kind == "T"
            self.pattern((1, 0, 1, 1))
            self.run.video.mark("Clock practice • JK sets, holds, resets and flips")
            self.use(clock_lab.TABS[2], 2.35)
            assert lab.chip.kind == "JK"
            self.pattern((2, 0, 1, 3))
            assert all(chip.done for chip in lab.chips)

            history = deepcopy(lab.chips)
            first = lab.chip.samples[0]
            self.use(clock_trace.HISTORY_TARGETS[0], 4.55)
            assert lab.replay.index == 0 and lab.replay.samples[0] is first and first.edge.inputs == 2
            for index, value in enumerate((0, 1, 3), 1):
                self.use(clock_trace.COLUMNS[index], 2.05)
                assert lab.replay.index == index and lab.replay.samples[index].edge.inputs == value
            self.run.video.mark("Clock practice • What if the JK switches changed?")
            self.use(clock_copy.OPEN, 3.1)
            trial = lab.replay.trial
            assert trial.sample.edge == (3, 0, 1, None)
            # A Set and a Flip can both light the lamp from 0. Keep the starting bit fixed.
            self.use(clock_copy.switches("JK", clock_copy.COPY.centery)[1], 2)
            self.use(clock_copy.TICK, 2.8)
            assert trial.seen == {3: 1, 2: 1}
            for setting in (0, 1):
                self.use(clock_copy.choices("JK")[setting], 1.8)
                assert trial.result is None
                self.use(clock_copy.TICK, 2.8)
                assert trial.result == 0
            self.pause(1.1)
            assert trial.seen == {3: 1, 2: 1, 0: 0, 1: 0}
            self.use(clock_copy.BACK, 1.8)
            assert lab.replay.index == 3 and not lab.replay.trial
            self.use(clock_trace.BACK)
            assert not lab.replay and lab.chips == history
            self.use(clock_lab.BACK)
        assert g.mode == "sheet" and board_state() == before
        print("Verified D, T and JK patterns and replay. Campaign board unchanged.", flush=True)

    def pattern(self, settings):
        lab = self.game.clock_lab
        chip = lab.chip
        buttons = {key: rect for rect, key, _ in lab.chip_controls(self.game)}
        for index, (value, expected) in enumerate(zip(settings, (1, 1, 0, 1), strict=True)):
            old = chip.q
            for i in range(len(chip.kind)):
                mask = 1 << (len(chip.kind) - 1 - i)
                if (chip.inputs ^ value) & mask:
                    self.use(buttons[pg.K_1 + i], 1.15)
            # Guess wrong once. The actual input still reaches Q at Tick.
            guess = None
            if lab.predicting:
                guess = index
                self.use(clock_prediction.GUESSES[guess], 1.2)
            assert chip.inputs == value and chip.q == old and chip.guess == guess
            self.use(clock_lab.TICK, 2.2)
            assert chip.edge == (value, old, expected, guess) and chip.q == expected
            assert chip.samples[-1].hit and chip.matched == index + 1
            if lab.predicting and index == 1:
                self.use(clock_prediction.PREDICT, 1.1)

    def missions(self):
        stages = (self.freeze, self.two_keys, self.solo, self.launch, self.pulses)
        for stage, (mission, (title, _, _)) in enumerate(zip(stages, signal_deck.TASKS, strict=True)):
            self.run.video.mark(f"Signal Deck {stage + 1} • {title}")
            if stage:
                self.use(signal_deck.NEXT, .6)
            assert self.deck.stage == stage and not self.deck.done
            self.pause(2.5)
            mission()
            assert self.deck.done and self.deck.next_shown
            self.pause(2.1)

    def freeze(self):
        self.use(pcb.SWITCHES[0])
        self.use(pcb.TICK, 2.4)
        sample = self.deck.last_capture
        assert sample == signal_deck.EdgeSample(2, 0, 1)
        self.use(pcb.SWITCHES[0], 2.8)
        self.use(pcb.SAMPLE, 2.4)
        assert self.deck.mark_sample and self.deck.last_capture is sample
        assert (self.deck.board.live, self.deck.board.q) == (0, 1)

    def check_rows(self, rows, expected):
        b = self.deck.board
        assert b.active == b.draft == expected and not b.dirty
        for row in rows:
            if row != b.inputs:
                self.use(pcb.PAIRS[row], .9)
            self.use(pcb.CHECK, 1.35)
            assert row in b.matched(expected)
        assert b.matched(expected) == {0, 1, 2, 3} and self.deck.verified

    def two_keys(self):
        # Check a correct row, then one that needs a repair. Editing alone
        # should neither reprogram the chip nor erase a valid result.
        b = self.deck.board
        self.use(pcb.CHECK)
        self.use(pcb.PAIRS[3])
        self.use(pcb.CHECK, 2.8)
        assert b.tested == {0, 3} and b.matched(8) == {0} and self.deck.retry_rows == {3}
        self.use(signal_deck.HELP, 2.5)
        self.use(pcb.EDITS[3])
        self.use(pcb.CHECK, 2.4)
        assert b.dirty and b.active == 0 and b.tested == {0, 3} and not self.deck.done
        self.use(pcb.LOAD, 2.2)
        assert b.tested == {0} and not b.q
        self.check_rows((3, 2, 1), 0b1000)
        assert not self.deck.retry_rows

    def solo(self):
        for row in (1, 2):
            self.use(pcb.EDITS[row])
        self.use(pcb.LOAD)
        self.check_rows((0, 1, 3, 2), 0b0110)

    def launch(self):
        self.use(pcb.EDITS[2])
        self.use(pcb.LOAD)
        self.check_rows((0, 3, 1, 2), 0b0100)
        assert not self.deck.done
        self.use(pcb.TICK, 2.4)
        sample = self.deck.last_capture
        assert self.deck.captured and sample == signal_deck.EdgeSample(2, 0, 1)
        self.use(pcb.SWITCHES[1], 2.7)
        self.use(pcb.SAMPLE, 2.15)
        b = self.deck.board
        assert self.deck.mark_sample and self.deck.last_capture is sample
        assert (b.inputs, b.live, b.q) == (3, 0, 1)

    def pulses(self):
        trial = self.deck.trial
        self.use(pcb.SWITCHES[1])
        self.use(pcb.TICK)
        caught = trial.caught
        assert caught == PulseEdge(1, 1, 0, 1)
        self.use(pcb.SWITCHES[1])
        assert trial.phase == "clear"
        self.use(pcb.TICK, 2.2)
        assert trial.phase == "pulse"
        self.use(pcb.SWITCHES[0])
        self.use(pcb.SWITCHES[0], 2.3)
        assert trial.samples[-2:] == [("A", 1, 0), ("A", 0, 0)] and not self.deck.done
        self.use(pcb.TICK, 2.8)
        assert trial.phase == "won" and trial.missed == PulseEdge(0, 0, 0, 0)
        self.use(pcb.COMPARE, 3.4)
        assert self.deck.pair_at is not None and trial.caught is caught

    def stations(self):
        deck = self.deck
        frozen = deepcopy((deck.board, deck.trial, deck.stage, deck.done, deck.pair_at))
        self.run.video.mark("Signal Yard • Find the six workshops")
        self.use(signal_deck.WORKSHOP, 2.65)
        self.yard = y = deck.workshop
        assert y.page == "yard" and not y.badges
        self.use(signal_deck.HELP, 2.4)
        tours = (self.swap, self.counter, self.display, self.parcels, self.tower, self.firefly)
        earned = set()
        for index, (tour, station) in enumerate(zip(tours, workshop.STATIONS, strict=True)):
            self.run.video.mark(f"Signal Yard {index + 1} • {station.title}")
            self.use(workshop.GO if index else workshop_yard.STOPS[0], .8)
            assert y.page == station.key and not y.board.done
            self.pause(2.45)
            tour(y.board)
            assert not y.replay and y.go_shown and y.board.done
            earned.add(station.key)
            assert y.badges == earned == workshop.read_badges(y.path) and not y.unsaved
            self.pause(2.25)
        self.use(workshop.GO, 2.2)
        assert y.page == "yard" and all(board.done for board in y.boards.values())
        self.use(signal_deck.BACK)
        assert not deck.workshop_page and frozen == (deck.board, deck.trial, deck.stage, deck.done, deck.pair_at)

    def swap(self, board):
        # A wrong guess still clocks both chips. Follow the old Q0 wire into D1.
        self.use(workshop_swap.PREDICTIONS[1])
        self.use(workshop_swap.TICK, 2.6)
        assert board.saved == 2 and not board.correct_starts
        self.use(workshop.REPLAY, 2.6)
        self.use(swap_replay.ROUTES[2][0], 2.6)
        self.use(swap_replay.NEXT, 2.6)
        self.use(swap_replay.NEXT, 2.8)
        replay = self.yard.replay
        assert replay.focus == 0 and replay.step == 2 and replay.capture is board.last
        self.use(swap_replay.CLOSE)
        for word in (1, 2):
            self.use(workshop_swap.PREDICTIONS[word])
            self.use(workshop_swap.TICK, 2.1)
            assert board.saved == word and board.last.matched
        assert board.correct_starts == {1, 2}

    def counter(self, board):
        self.use(workshop_counter.TICK, 2.45)
        assert board.repeated and board.route == [0, 0]
        for row, column in ((0, 1), (1, 0), (2, 0), (2, 1)):
            self.use(workshop_counter.DRAFT[row][column], 1.22)
        assert board.dirty and board.draft == (1, 2, 3, 0)
        self.use(ferry_trial.TEST_RUN, 2.2)
        for _ in range(4):
            self.use(ferry_trial.STEP, 2.1)
        assert self.yard.replay.trips == ((0, 0, 0, 0, 0), (0, 1, 2, 3, 0))
        self.use(signal_deck.BACK)
        assert not board.done and board.route == [0, 0] and board.dirty
        self.use(workshop_counter.LOAD, 2.3)
        for _ in range(4):
            self.use(workshop_counter.TICK)
        assert board.route == [0, 1, 2, 3, 0]

    def display(self, board):
        self.use(workshop_digit.TICK, 2.75)
        assert board.q == 1 and board.checks == {1: False}
        self.use(digit_zoom.ZOOM, 2.6)
        assert self.yard.replay.scene == "fpga.digit-zoom" and board.preview == 1
        for row, segment in ((1, 0), (2, 0), (3, 5), (0, 4)):
            if row != board.preview:
                self.use(digit_zoom.ROWS[row], 1.55)
            self.use(digit_zoom.BARS[segment], 2.3)
            assert board.draft[row] == workshop_digit.GOALS[row]
        self.use(digit_zoom.DONE)
        assert board.active == workshop_digit.START and board.q == 1 and board.dirty
        self.use(workshop_digit.LOAD)
        assert not board.checks and board.q == 1
        for _ in range(4):
            self.use(workshop_digit.TICK)
        assert board.checks == dict.fromkeys(range(4), True)

    def parcels(self, board):
        self.use(workshop_shift.INPUTS[1])
        self.use(workshop_shift.TICK)
        self.use(workshop_shift.TICK)
        self.use(workshop_shift.SEND, 2.7)
        assert board.last_send.result == "mismatch" and board.saved == 6 and not board.sent
        self.use(workshop_shift.FERRIES[1])
        self.use(workshop_shift.SEND, 2.1)
        for bit in (0, 1):
            self.use(workshop_shift.INPUTS[bit])
            self.use(workshop_shift.TICK)
        self.use(workshop.REPLAY, 2.55)
        self.use(parcel_replay.TABS[0])
        self.use(parcel_replay.BEFORE[0], 2.25)
        for i in (1, 2, 3):
            self.use(parcel_replay.NEXT, 2.35)
            assert self.yard.replay.source == i and self.yard.replay.tag == 0
        self.use(signal_deck.BACK)
        assert board.saved == 5 and board.sent == {1}
        self.use(workshop_shift.FERRIES[0])
        self.use(workshop_shift.SEND)
        assert board.sent == {0, 1} and board.finished_in == 4

    def tower(self, board):
        # The idle clock is a chance to inspect two holds without advancing the lap.
        self.use(workshop_tower.TICK, 2.6)
        assert board.miss == "hold"
        for _ in range(2):
            self.use(signal_deck.HELP, 2.6)
        self.use(workshop_tower.LAST, 2.6)
        assert self.yard.replay.recorded == board.last == (0, 0, 0)
        self.use(tower_replay.NEXT, 2.6)
        self.use(tower_replay.CLOSE)
        assert not self.yard.replay and board.route == [0]
        self.use(workshop_tower.T0)
        self.use(workshop_tower.T1)
        self.use(workshop_tower.T1)
        self.use(workshop_tower.TICK)
        self.use(workshop_tower.TICK, 2.2)
        assert board.last == (1, 3, 2) and board.inputs == 1
        self.use(workshop.REPLAY, 2.7)
        self.use(tower_replay.NEXT, 2.95)
        self.use(tower_replay.NEXT, 2.8)
        self.use(tower_replay.MARKS[1], 2.8)
        assert self.yard.replay.explain()[0] == "oops"
        self.use(tower_replay.MARKS[3], 2.8)
        assert self.yard.replay.explain()[0] == "cheer"
        self.use(tower_replay.NEXT)
        assert board.route == [0, 1, 2]
        self.use(workshop_tower.TICK)
        self.use(workshop_tower.TICK)
        assert board.route == [0, 1, 2, 3, 0]

    def firefly(self, board):
        def test(pair, result):
            for bit, rect in ((2, workshop_firefly.J), (1, workshop_firefly.K)):
                if (board.inputs ^ pair) & bit:
                    self.use(rect, 1.2)
            before = board.q
            self.use(workshop_firefly.TICK, 2.2)
            assert board.last[:3] == (pair, before, result) and board.q == result

        for pair, result in ((0, 0), (1, 0), (3, 1), (1, 0), (2, 1), (3, 0)):
            test(pair, result)
        assert len(board.seen) == 6 and board.rule(3) == "Flip"
        test(3, 1)  # A useful repeat changes the starting light.
        assert len(board.seen) == 6 and board.advice()[0] == "lantern"
        self.use(workshop.REPLAY, 2.6)
        self.use(firefly_book.ACTIONS[1], 2.8)
        assert self.yard.replay.replaying == 1 and board.q == 1
        self.use(firefly_book.PAIRS[2], 2.6)
        self.use(firefly_book.ACTIONS[1], 2.6)
        assert board.flag == (2, 1) and len(board.seen) == 6
        test(2, 1)
        assert board.found and board.flag is None and not board.done
        test(0, 1)
        assert [board.rule(row) for row in range(4)] == ["Keep", "Always off", "Always on", "Flip"]
