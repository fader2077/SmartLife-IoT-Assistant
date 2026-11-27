# AutoEngine: proactive rules (decided by the IoTtalk Join 34 function) and
# multi-step flows as an IoTtalk device.
#   cd D:\iot\SmartLife\autoengine314833008
#   py DAI.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer
import automation

ServerURL = 'https://class.iottalk.tw'
MQTT_broker = 'iot.iottalk.tw'
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'AutoEngine_314833008'
IDF_list = ['Context-I_314833008', 'FlowResult-I_314833008']
ODF_list = ['RuleFired-O_314833008', 'FlowCommand-O_314833008']
device_id = '1c8fa237-a266-4281-b427-6c358e907237'
device_name = 'autoengine314833008'
exec_interval = 1  # IDF/ODF interval

smart_timer.init_db()
automation.init()
automation.recover()
automation.ALIAS = (ServerURL, device_id)   # live status on the IoTtalk GUI (DF aliases)


# IDF: context snapshot + enabled rules -> Join 34 IDF function (rule evaluator)
def Context_I_314833008():
    return automation.next_context()


# IDF: flow results, Bulb steps -> Join 36 -> TimerBridge TimerNotify-O
def FlowResult_I_314833008():
    return smart_timer.next_event("auto")


# ODF: which rules IoTtalk found true (Join 34)
def RuleFired_O_314833008(data):
    print("[RAW ODF RuleFired]", repr(data)[:160], flush=True)
    automation.receive_verdict(data)


# ODF: flow command from TimerBridge (Join 35)
def FlowCommand_O_314833008(data):
    print("[RAW ODF FlowCommand]", repr(data)[:200], flush=True)
    automation.receive_command(data)


def on_register(r):
    automation._alias.clear()                 # (re)registered: aliases may be reset, send again
    automation.flow_alias()
    print(f'Device name: {r["d_name"]}')
