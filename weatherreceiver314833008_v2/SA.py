
import libraries.weatherreceiver314833008_v2_library.safuncs as safuncs

ServerURL = 'https://class.iottalk.tw' #For example: 'https://DomainName'
MQTT_broker = 'iot.iottalk.tw' # MQTT Broker address, for example: 'DomainName' or None = no MQTT support
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'WeatherReceiver_314833008_v2'
IDF_list = []
ODF_list = ['message-o-314833008-v2']
device_id = '864f538b-8835-4fd8-8724-094b96de446a'
device_name = 'weatherreceiver314833008_v2'
exec_interval = 1  # IDF/ODF interval





    
def message_o_314833008_v2(data):
    import json
    import time
    import os
    import math
    from pathlib import Path

    print("[RAW ODF]", repr(data), flush=True)

    if isinstance(data, (list, tuple)):
        if not data:
            return
        msg = str(data[0])
    else:
        msg = str(data)

    if ":" not in msg:
        return

    name, value = msg.split(":", 1)
    name = name.strip().lower()

    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    # values computed by IoTtalk Join functions (Join 30 / 31, InfoHub)
    if name.startswith("remote"):          # Join 39: virtual remote (remote.py)
        import remote
        remote.receive(value.strip())
        return
    if name.startswith(("powercost", "powerjump")):   # Joins 53 / 54: PowerMeter (power.py)
        import power
        power.receive(name, value.strip())
        return
    if name.startswith("hc_"):             # Joins 43-45: Hsinchu cyber station (info.py)
        import info
        info.receive_station(name, value)
        return
    if name.startswith(("rainprob", "rainalert", "tempdiff", "comfort", "airjump", "window", "tempjump")):
        import info
        info.receive_derived(name, value.strip())
        return

    if name.startswith("co2"):
        key = "co2"
    elif name.startswith("humidity"):
        key = "humidity"
    elif name.startswith("temperature"):
        key = "temperature"
    else:
        return

    try:
        value = float(value.strip())
        if not math.isfinite(value):
            return
    except ValueError:
        return

    path = Path(os.getenv("SMARTLIFE_DATA",
                         Path(__file__).resolve().parents[1])) / "weather_state.json"

    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}

    state[key] = {
        "value": value,
        "timestamp": time.time()
    }

    temp = path.with_suffix(".tmp")
    temp.write_text(
        json.dumps(state, indent=4),
        encoding="utf-8"
    )
    # Windows: os.replace fails while another process is reading the file.
    for attempt in range(10):
        try:
            os.replace(temp, path)
            break
        except PermissionError:
            time.sleep(0.05 * (attempt + 1))
    else:
        print("[Weather] write skipped (file locked)", flush=True)
        return

    print("[Weather]", key, value, flush=True)
    log_history(path.parent / "smartlife.db", key, value)


HISTORY_STEP = 60          # one stored sample per metric per minute
HISTORY_DAYS = 7
_last_logged = {}


def log_history(db_path, key, value):
    """Append to weather_history for the Dashboard charts. Best effort: any
    failure here must not affect weather_state.json (the working M2 path)."""
    import time
    import sqlite3
    now = time.time()
    if now - _last_logged.get(key, 0) < HISTORY_STEP:
        return
    try:
        db = sqlite3.connect(db_path, timeout=2)
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS weather_history "
                       "(ts REAL, metric TEXT, value REAL)")
            db.execute("INSERT INTO weather_history VALUES (?, ?, ?)",
                       (now, key, value))
            db.execute("DELETE FROM weather_history WHERE ts < ?",
                       (now - HISTORY_DAYS * 86400,))
        db.close()
        _last_logged[key] = now
    except Exception as e:
        print("[Weather] history skipped:", repr(e), flush=True)



def on_register(r):
    print(f'Device name: {r["d_name"]}')    
    '''
    #You can write some SA routine code here, for example: 
    import time, DAI
    while True:
        DAI.push('Dummy_Sensor', [100, 200])  
        time.sleep(exec_interval)    
    '''


