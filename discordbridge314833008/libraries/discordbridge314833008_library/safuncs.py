import os
from pathlib import Path


def _state_file():
    # project root (4 levels up) unless SMARTLIFE_DATA points elsewhere (Docker)
    root = Path(__file__).resolve().parents[3]
    return Path(os.getenv("SMARTLIFE_DATA", root)) / "bulb_state.json"






def DiscordBrightness_I_314833008():
#    

    import json

    try:
        with open(_state_file(), "r") as f:
            state = json.load(f)
        return float(state["brightness"])
    except (OSError, ValueError, KeyError):
        return None



    return






def DiscordColor_I_314833008():
#    

    import json

    try:
        with open(_state_file(), "r") as f:
            state = json.load(f)

        # Brightness is applied to RGB here: IoTtalk rescales Luminance-O
        # unpredictably, while Color-O passes raw values (Join 3 = constant 100).
        level = min(max(float(state.get("brightness", 1.0)), 0.0), 1.0)
        r, g, b = state["color"]
        return int(r * level), int(g * level), int(b * level)
    except (OSError, ValueError, KeyError):
        return None



    return

