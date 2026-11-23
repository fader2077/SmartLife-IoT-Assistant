# SmartLife core services (no host hardware): bot, dashboard and the
# IoTtalk DAs that only move data. Webcam / microphone / speaker / GPU DAs
# (posemonitor, voiceassistant, musicplayer, qwen_tts_server) stay on the
# Windows host. State lives in the /data volume (SMARTLIFE_DATA).
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    PYTHONDONTWRITEBYTECODE=1 \
    SMARTLIFE_DATA=/data \
    SDL_AUDIODRIVER=dummy

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./
COPY web ./web
COPY music ./music
COPY tests ./tests
COPY discordbridge314833008 ./discordbridge314833008
COPY m2hw7314833008 ./m2hw7314833008
COPY weatherreceiver314833008_v2 ./weatherreceiver314833008_v2
COPY timerbridge314833008 ./timerbridge314833008
COPY smarttimer314833008 ./smarttimer314833008
COPY triplogger314833008 ./triplogger314833008
COPY phonegps314833008 ./phonegps314833008

RUN useradd -m smartlife && mkdir -p /data && chown smartlife /data
USER smartlife
VOLUME /data

CMD ["python", "bot.py"]
