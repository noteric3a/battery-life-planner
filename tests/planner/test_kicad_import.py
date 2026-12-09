"""Check symbol and package metadata for the KiCad component inventory."""

import tempfile
import unittest
from pathlib import Path

from battery_quest.common.wiring import LOGIC, Wiring, art_of
from battery_quest.planner.breadboard import Board, load_catalog, read_board, save_board
from battery_quest.planner.kicad_import import import_board
from battery_quest.planner.power_model import Supply


class KiCadInventoryChecks(unittest.TestCase):
    """Verify catalog matches, unknown ICs and saved artwork."""

    @classmethod
    def setUpClass(cls):
        """Load the application catalog for its actual profile aliases."""
        cls.catalog = load_catalog()

    def setUp(self):
        """Use independent inputs and saves for each format check."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def import_part_file(self, suffix, source):
        """Import a minimal annotated design through the public reader."""
        path = self.folder / ("parts" + suffix)
        path.write_text(source)
        return import_board(path, self.catalog)

    def test_catalog_logic_orders_and_generic_library_value(self):
        """Identify commercial order codes without folding LS or HCT into HC."""
        cases = [
            f'<comp ref="U{i}"><value>SN{art.upper()}DR</value></comp>'
            for i, art in enumerate(LOGIC, 1)
        ]
        cases.extend([
            '<comp ref="A1"><value>MCU</value><libsource lib="MCU_Module" part="Arduino_Nano_v3.x"/></comp>',
            '<comp ref="X1"><value>SN74HCT00DR</value><libsource lib="74xx" part="74HC00"/>'
            '<footprint>Package_SO:SOIC-14_3.9x8.7mm_P1.27mm</footprint></comp>',
            '<comp ref="U98"><value>NE555</value><property name="dnp" value=""/></comp>',
        ])
        board = self.import_part_file(".xml", "<export><components>" + "".join(cases) + "</components></export>")
        self.assertEqual([art_of(part) for ref, part in board.items() if ref.startswith("U")], list(LOGIC))
        self.assertEqual(art_of(board["A1"]), "nano")
        self.assertEqual(art_of(board["X1"]), "ic_smd")
        self.assertIsNone(board["X1"].profile)
        self.assertNotIn("U98", board)

    def test_unknown_chip_artwork_survives_netlist_import_and_save(self):
        """Keep uncatalogued FPGA, op-amp and regulator packages with unresolved currents."""
        netlist = (
            '(export (components '
            '(comp (ref A1) (value XC7A35T) (footprint "Package_BGA:TFBGA-236_10x10mm"))'
            '(comp (ref A2) (value LM358) (footprint "Package_DIP:DIP-8_W7.62mm"))'
            '(comp (ref M1) (value AMS1117-3.3) (libsource (lib Regulator_Linear) (part AMS1117-3.3)))'
            '(comp (ref R1) (value 13k))))'
        )
        board = Board(self.import_part_file(".net", netlist))
        expected = {"A1": "ic_grid", "A2": "ic_dip", "M1": "ic", "R1": ""}
        self.assertEqual({ref: art_of(part) for ref, part in board.items()}, expected)
        self.assertTrue(all(part.profile is None for part in board.values()))
        board.wiring = Wiring.from_parallel(board)
        path = self.folder / "breadboard.json"
        save_board(path, board, Supply(), 96)
        restored, _, _ = read_board(path)
        self.assertEqual(restored, board)
        self.assertEqual(restored.wiring, board.wiring)

    def test_pcb_package_with_custom_reference(self):
        """Use footprint metadata for an IC with a nonstandard annotation."""
        board = self.import_part_file(
            ".kicad_pcb",
            '(kicad_pcb (footprint "Package_DFN_QFN:QFN-48-1EP_7x7mm_P0.5mm"'
            ' (property "Reference" "M1") (property "Value" "STM32F401CCU6")))',
        )
        self.assertEqual(art_of(board["M1"]), "ic_smd")
        self.assertIsNone(board["M1"].profile)
