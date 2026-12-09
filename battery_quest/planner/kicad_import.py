"""Read a component inventory. CAD values alone do not specify operating current."""

import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import sexpdata

from battery_quest.planner.breadboard import Socket


def xml_parts(path):
    """Read populated part references and values from an XML netlist."""
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as error:
        raise ValueError("Invalid KiCad XML netlist.") from error
    if root.tag != "export":
        raise ValueError("Expected a KiCad XML netlist with an export root.")
    for part in root.findall("components/comp"):
        if part.find("property[@name='dnp']") is not None:
            continue
        yield part.get("ref", ""), part.findtext("value", "")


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
        yield fields.get("reference", ""), fields.get("value", "")


def netlist_parts(path):
    """Detect the netlist syntax and skip parts marked do not populate."""
    with path.open(encoding="utf-8-sig") as source:
        prefix = source.read(128).lstrip()
    if prefix.startswith("<"):
        return xml_parts(path)
    tree = sexpr(path, "export")
    parts = (part for group in nodes(tree, "components") for part in nodes(group, "comp"))
    return [(field(p, "ref"), field(p, "value")) for p in parts
            if not any(field(prop, "name") == "dnp" for prop in nodes(p, "property"))]


def schematic_parts(path):
    """Export a schematic to a temporary XML netlist using KiCad's CLI."""
    cli = shutil.which("kicad-cli")
    mac_cli = Path("/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")
    if not cli and mac_cli.is_file():
        cli = str(mac_cli)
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


def import_board(path, catalog):
    """Match imported components to catalog profiles and retain unknown loads."""
    reader = READERS.get(path.suffix.lower())
    if reader is None:
        raise ValueError("Choose a .kicad_sch, .kicad_pcb, .net, or .xml file.")
    profiles = {normalized(alias): profile for name, profile in catalog.items() for alias in (name, *profile.aliases)}
    board = {}
    for ref, value in reader(path):
        if not ref or ref in board:
            raise ValueError(f"Missing or duplicate reference {ref!r}. Annotate the design first.")
        board[ref] = Socket(value or ref, profiles.get(normalized(value)))
    if not board:
        raise ValueError("No populated components found in this design.")
    return board
