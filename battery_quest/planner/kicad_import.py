"""Read a component inventory. CAD values alone do not specify operating current."""

import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

import sexpdata

from battery_quest.planner.breadboard import Socket


@dataclass(frozen=True)
class Part:
    """Retain the schematic symbol and package alongside the printed value."""

    ref: str
    value: str
    library: str = ""
    symbol: str = ""
    footprint: str = ""

    @property
    def chip_art(self):
        """Choose artwork from a package, library or IC reference designator."""
        library, _, name = self.footprint.rpartition(":")
        if art := IC_FOOTPRINT_ART.get(library.casefold()):
            return art
        package = IC_PACKAGE.search(name)
        if package:
            return f"ic_{package.lastgroup}"
        if (
            re.match(r"^(?:U|IC|MCU|CPU|FPGA|ASIC|DSP)\d", self.ref, re.I) is not None
            or self.library.casefold().startswith((
                "4xxx", "74xx", "amplifier_", "analog_", "comparator", "driver_", "dsp_", "fpga_",
                "interface_", "mcu_", "memory_", "power_management", "regulator_", "timer",
            ))
        ):
            # SOT packages also house discrete parts. Identify a chip before using that icon.
            return "ic_smd" if SOT_PACKAGE.search(name) else "ic"
        return ""


IC_FOOTPRINT_ART = {
    "package_dip": "ic_dip",
    "package_dfn_qfn": "ic_smd",
    "package_lcc": "ic_smd",
    "package_qfp": "ic_smd",
    "package_so": "ic_smd",
    "package_so_j-lead": "ic_smd",
    "package_son": "ic_smd",
    "package_bga": "ic_grid",
    "package_csp": "ic_grid",
    "package_lga": "ic_grid",
}
IC_PACKAGE = re.compile(
    r"(?:^|[_-])(?:(?P<dip>[CPW]?DIP|PGA)|"
    r"(?P<smd>[A-Z]{0,2}(?:SOIC|SSOP|SOP|QFN|QFP|DFN|SON)|PLCC|LCC)|"
    r"(?P<grid>[A-Z]{0,3}(?:BGA|LGA|CSP)))[-_]?\d",
    re.I,
)
SOT_PACKAGE = re.compile(r"(?:^|[_-])T?SOT[-_]?\d", re.I)
HC_ORDER_CODE = re.compile(
    r"(?:SN|CD|MC|MM|TC|M)?(74HC\d{2,3})(?:[ADENMPQSTUVWXY][A-Z0-9]{0,7})?(?:[-,][A-Z0-9]+)?",
    re.I,
)
GENERIC_VALUES = {"", "chip", "ic", "controller", "mcu", "fpga", "opamp"}


def xml_parts(path):
    """Read populated parts and their library metadata from an XML netlist."""
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as error:
        raise ValueError("Invalid KiCad XML netlist.") from error
    if root.tag != "export":
        raise ValueError("Expected a KiCad XML netlist with an export root.")
    for part in root.findall("components/comp"):
        if part.find("property[@name='dnp']") is not None:
            continue
        lib = part.find("libsource")
        source = {} if lib is None else lib.attrib
        yield Part(part.get("ref", ""), part.findtext("value", ""), source.get("lib", ""),
                   source.get("part", ""), part.findtext("footprint", ""))


def nodes(tree, tag):
    """Select immediate children of a KiCad expression by tag."""
    return [node for node in tree if isinstance(node, list) and node and str(node[0]) == tag]


def field(tree, tag):
    """Read the first matching field value or return an empty string."""
    for node in nodes(tree, tag):
        if len(node) >= 2:
            return str(node[1])
    return ""


def sexpr(path, expected):
    """Parse a design file and verify its top-level KiCad tag."""
    try:
        tree = sexpdata.loads(path.read_text(encoding="utf-8-sig"), nil=None, true=None, false=None)
        if not isinstance(tree, list) or not tree or str(tree[0]) != expected:
            raise ValueError(f"Expected a {expected} file.")
        return tree
    except (ValueError, AssertionError, IndexError, RecursionError,
            sexpdata.ExpectClosingBracket, sexpdata.ExpectNothing, sexpdata.ExpectSExp) as error:
        raise ValueError(f"Could not read {path.name} as a KiCad {expected} file.") from error


def pcb_parts(path):
    """Extract part references and values from PCB footprints."""
    board = sexpr(path, "kicad_pcb")
    for footprint in nodes(board, "footprint") + nodes(board, "module"):
        attrs = {str(item) for node in nodes(footprint, "attr") for item in node[1:]}
        if "dnp" in attrs:
            continue
        # Modern boards use property; earlier boards use fp_text.
        fields = {str(n[1]).lower(): str(n[2]) for tag in ("fp_text", "property")
                  for n in nodes(footprint, tag) if len(n) >= 3}
        package = str(footprint[1]) if len(footprint) > 1 else ""
        yield Part(fields.get("reference", ""), fields.get("value", ""), footprint=package)


def netlist_parts(path):
    """Detect the netlist syntax and skip parts marked do not populate."""
    with path.open(encoding="utf-8-sig") as source:
        prefix = source.read(128).lstrip()
    if prefix.startswith("<"):
        return xml_parts(path)
    tree = sexpr(path, "export")
    parts = (part for group in nodes(tree, "components") for part in nodes(group, "comp"))
    return [netlist_part(part) for part in parts
            if not any(field(prop, "name") == "dnp" for prop in nodes(part, "property"))]


def netlist_part(tree):
    """Extract the same metadata from a legacy S-expression component."""
    source = next(iter(nodes(tree, "libsource")), ())
    return Part(field(tree, "ref"), field(tree, "value"), field(source, "lib"),
                field(source, "part"), field(tree, "footprint"))


def kicad_cli():
    """Find the exporter on PATH or in the standard macOS app."""
    cli = shutil.which("kicad-cli")
    mac_cli = Path("/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")
    return cli or (str(mac_cli) if mac_cli.is_file() else None)


def schematic_parts(path):
    """Export a schematic to a temporary XML netlist using KiCad's CLI."""
    cli = kicad_cli()
    if not cli:
        raise ValueError("Install KiCad CLI or import an exported .xml or .net netlist.")
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "parts.xml"
        command = [cli, "sch", "export", "netlist", "--format", "kicadxml", "-o", str(output), str(path)]
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired as error:
            raise ValueError("KiCad export timed out. Try an exported netlist.") from error
        if result.returncode:
            raise ValueError(result.stderr.strip() or "KiCad could not export the schematic.")
        return list(xml_parts(output))


READERS = {".kicad_sch": schematic_parts, ".kicad_pcb": pcb_parts, ".xml": xml_parts, ".net": netlist_parts}


def normalized(value):
    """Fold case and punctuation for matching part names and aliases."""
    return re.sub(r"[^a-z0-9+]", "", value.casefold())


def catalog_profile(part, profiles):
    """Match a printed part number, known package variant, or a generic symbol value."""
    value = normalized(part.value)
    profile = profiles.get(value)
    if profile is not None:
        return profile
    code = HC_ORDER_CODE.fullmatch(part.value.strip())
    if code:
        return profiles.get(code[1].casefold())
    if value in GENERIC_VALUES:
        return profiles.get(normalized(part.symbol))
    return None


def import_board(path, catalog):
    """Match imported components to catalog profiles and retain unknown loads."""
    reader = READERS.get(path.suffix.lower())
    if reader is None:
        raise ValueError("Choose a .kicad_sch, .kicad_pcb, .net, or .xml file.")
    profiles = {normalized(alias): profile for name, profile in catalog.items() for alias in (name, *profile.aliases)}
    board = {}
    for part in reader(path):
        if not part.ref or part.ref in board:
            raise ValueError(f"Missing or duplicate reference {part.ref!r}. Annotate the design first.")
        profile = catalog_profile(part, profiles)
        hint = part.chip_art if profile is None else ""
        label = part.value.strip() or part.symbol or part.ref
        board[part.ref] = Socket(label, profile, art_hint=hint)
    if not board:
        raise ValueError("No populated components found in this design.")
    return board
