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

    def test_native_package_names_identify_chips_with_nonstandard_references(self):
        """Use the actual KiCad package family even with a vendor-prefixed name."""
        cases = (
            ("M1", "DRV8833RTY", "Driver_Motor", "Package_DFN_QFN:Texas_RTY_WQFN-16-1EP", "ic_smd"),
            ("M2", "DRV8833PWP", "Driver_Motor", "Custom:HTSSOP-16-1EP", "ic_smd"),
            ("F1", "W25Q128JVE", "Memory_Flash", "Package_SON:WSON-8-1EP", "ic_smd"),
            ("PM1", "AMS1117-3.3", "Regulator_Linear", "Package_TO_SOT_SMD:SOT-223-3_TabPin2", "ic_smd"),
            ("PM2", "TPS62160DGK", "Regulator_Switching", "Package_SO:MSOP-8_3x3mm_P0.65mm", "ic_smd"),
            ("A1", "XC7A35T-CPG236", "FPGA_Xilinx_Artix7", "Package_BGA:Xilinx_CPG236", "ic_grid"),
            ("Q1", "MMBT3904", "Transistor_BJT", "Package_TO_SOT_SMD:SOT-23", ""),
        )
        xml = "".join(
            f'<comp ref="{ref}"><value>{value}</value><libsource lib="{library}"/>'
            f'<footprint>{footprint}</footprint></comp>'
            for ref, value, library, footprint, _ in cases
        )
        board = self.import_part_file(".xml", f"<export><components>{xml}</components></export>")
        self.assertEqual({ref: art_of(part) for ref, part in board.items()},
                         {ref: art for ref, _, _, _, art in cases})
        self.assertTrue(all(part.profile is None for part in board.values()))
