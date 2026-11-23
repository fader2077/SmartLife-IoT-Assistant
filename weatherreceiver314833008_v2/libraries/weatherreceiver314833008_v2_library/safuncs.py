





def message_o_314833008_v2(data):
#    

    import json
    import time
    import os
    from pathlib import Path

    if not data:
        return

    msg = str(data[0])
    if ":" not in msg:
        return

    name, value = msg.split(":", 1)
    name = name.strip().lower()

    if name.startswith("humidity"):
        key = "humidity"
    elif name.startswith("temperature"):
        key = "temperature"
    elif name.startswith("co2"):
        key = "co2"
    else:
        return

    path = Path(r"D:\iot\SmartLife\weather_state.json")

    try:
        state = json.loads(path.read_text())
    except (OSError, ValueError):
        state = {}

    try:
        state[key] = {
            "value": float(value.strip()),
            "timestamp": time.time()
        }
    except ValueError:
        return

    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(state))
    os.replace(temp, path)





