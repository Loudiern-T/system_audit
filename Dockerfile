FROM python:3.10-slim
ENV PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

# adb : requis par logos_bot (sync Samsung ADB via WiFi)
RUN apt-get update && apt-get install -y --no-install-recommends adb tzdata \
    && rm -rf /var/lib/apt/lists/*

# adb stocke les clés RSA pour le pairing de l'appareil
RUN mkdir -p /root/.android

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 8090 = webhook server (Notion sync)
# 8501 = Streamlit app
EXPOSE 8090 8501

# CMD par défaut : webhook server (override dans docker-compose selon le service)
CMD ["python3", "-m", "bots.webhook_server"]
