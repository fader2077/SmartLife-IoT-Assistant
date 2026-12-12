"""PowerMeter: PC watts and electricity cost through IoTtalk (power.py).

  PCPower-I (W) + PowerPrice-I (NTD/kWh) -> Join 53 join function
      powercost_314833008 -> WeatherReceiver message-o (cost per hour, level)
  PCPower-I variant -> Join 54 IDF function powerjump_314833008
  TimerCommand-I -> Join 51 -> PowerRequest-O ({"target": "power", "action": status|price|limit})
  PowerResult-I -> Join 52 -> TimerNotify-O
Run:  cd D:\\iot\\SmartLife\\powermeter314833008 ; py DAI.py
"""
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import power
import smart_timer as st

ServerURL = 'https://class.iottalk.tw'
MQTT_broker = 'iot.iottalk.tw'
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'PowerMeter_314833008'
IDF_list = ['PCPower-I_314833008', 'PowerPrice-I_314833008', 'PowerResult-I_314833008']
ODF_list = ['PowerRequest-O_314833008']
device_id = '61140976-e29d-48ef-8c27-1833f76d32c6'
device_name = 'powermeter314833008'
exec_interval = 1

st.init_db()
power.init()
pending = {}             # IDF name -> value for the next push
lock = threading.Lock()


def measure_loop():
    while True:
        t0 = time.time()
        try:
            s = power.sample()
            p = power.price()
            with lock:          # both in the same round, so Join 53 sees a matching pair
                pending['PCPower-I_314833008'] = s['watts']
                pending['PowerPrice-I_314833008'] = p
            print(f"[Power] {s['watts']} W (GPU {s['gpu']} W, CPU {s['cpu']} W at {s['cpu_pct']}%), {p} NTD/kWh", flush=True)
            key = power.week_due()
            ch = key and power.channel()
            if ch:                 # Monday 09:00: weekly report, through IoTtalk like any command
                power.summary.kv_set('power_week_sent', key)
                st.submit('week', ch, target='power')
        except Exception as e:                 # never stop measuring
            print('[Power] sample failed', repr(e), flush=True)
        # every SAMPLE seconds from the start (the per-program GPU counters take ~15 s;
        # sleeping a full SAMPLE after them made it ~46 s and split a load jump in two)
        time.sleep(max(1, power.SAMPLE - (time.time() - t0)))


def take(name):
    with lock:
        return pending.pop(name, None)


def PCPower_I_314833008():
    return take('PCPower-I_314833008')


def PowerPrice_I_314833008():
    return take('PowerPrice-I_314833008')


def PowerResult_I_314833008():
    return st.next_event('power')


def handle(cmd):
    try:
        text = power.command(cmd.get('action'), cmd.get('value'))
    except (TypeError, ValueError):
        text = '⚡ 數字格式不對，例如：price 3.5、limit 300'
    with st.database() as db:
        st.emit(db, cmd['id'], text, ack=True, source='power')
    print('[Power]', text.splitlines()[0], flush=True)


def PowerRequest_O_314833008(data):
    print('[RAW ODF]', repr(data)[:200], flush=True)
    with st.database() as db:
        db.execute('BEGIN IMMEDIATE')
        cmd = st.claim_command(db, data, 'power')
    if cmd:                  # never slow work inside the MQTT callback
        threading.Thread(target=handle, args=(cmd,), daemon=True).start()


def on_register(r):
    print(f'Device name: {r["d_name"]}', flush=True)
    if not any(t.name == 'measure' for t in threading.enumerate()):
        threading.Thread(target=measure_loop, name='measure', daemon=True).start()
