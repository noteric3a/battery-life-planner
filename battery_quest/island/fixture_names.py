"""Display names for campaign fixtures, shared by art and circuit diagnostics."""

# Short names leave room for both terminal IDs on the compact library cards.
NAMES = {
    "pier": "Pier light", "sail": "Sailboat", "emitter": "Emitter", "port": "Port buoy", "starboard": "Starboard buoy",
    "crate": "One crate", "stack": "Two crates", "east": "East light", "west": "West light",
    "mooring": "Warning", "dock": "Ramp drive", "boat": "Relay boat", "repeater": "Dock lamp",
    "post": "Lamp post", "hydrophone": "Recorder", "red_tower": "Flat tower", "green_tower": "Peak tower",
    "fog": "Fog light", "lock": "Tide lock",
    "sign": "Exit sign", "quaver": "One note", "pair": "Two notes",
    "sos": "SOS", "feeder_driver": "Feeder drive", "pump_driver": "Driver LED",
    "tuner": "Tuner LED", "extractor_driver": "Fan driver", "message_receiver": "Receiver",
    "pack_one": "One carton", "pack_two": "Two cartons",
    "inspection_tag": "Queue tag", "recheck_gate": "Diverter",
    "pass_reader": "Reader LED", "sensor_clock": "Sensor clock",
}


def fixture_name(module):
    """Name the objective without changing the catalog or saved part."""
    return NAMES.get(module.fixture, module.fixture.capitalize())
