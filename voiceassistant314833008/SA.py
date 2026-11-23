# Run with the voice venv (faster-whisper, sounddevice, WinRT TTS):
#   cd D:\iot\SmartLife\voiceassistant314833008
#   ..\.venv-voice\Scripts\python.exe DAI.py
import sys
from pathlib import Path

# voice.py / speech.py / smart_timer.py live in the project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import smart_timer
import voice

ServerURL = 'https://class.iottalk.tw' #For example: 'https://DomainName'
MQTT_broker = 'iot.iottalk.tw' # MQTT Broker address, for example: 'DomainName' or None = no MQTT support
MQTT_port = 1883
MQTT_encryption = False
MQTT_User = 'iottalk'
MQTT_PW = 'iottalk2023'

device_model = 'VoiceAssistant_314833008'
IDF_list = ['VoiceCommand-I_314833008']
ODF_list = ['VoiceControl-O_314833008']
device_id = '97d16969-5fa0-4de8-89e6-155cb2202f4d'
device_name = 'voiceassistant314833008'
exec_interval = 1  # IDF/ODF interval


# IDF: transcripts and command replies -> IoTtalk -> TimerBridge TimerNotify-O
def VoiceCommand_I_314833008():
    return smart_timer.next_event("voice")


# ODF: listen / speak / persona commands from TimerBridge TimerCommand-I
def VoiceControl_O_314833008(data):
    print("[RAW ODF]", repr(data)[:120], flush=True)
    # record/speak can take seconds: do not block the MQTT callback thread
    import threading
    threading.Thread(target=voice.receive_command, args=(data,),
                     daemon=True).start()


def on_register(r):
    print(f'Device name: {r["d_name"]}')
    import threading, speech
    threading.Thread(target=speech.load_model, daemon=True).start()
    voice.start_hotkey()
    print("[Voice] F8 push-to-talk ready", flush=True)
