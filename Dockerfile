FROM python:3.10-slim
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# adb needed by logos_bot to connect to Samsung via WiFi
RUN apt-get update && apt-get install -y --no-install-recommends adb \
    && rm -rf /var/lib/apt/lists/*

# adb stores RSA keys used for device pairing
RUN mkdir -p /root/.android

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8090

CMD ["python3", "-m", "bots.webhook_server"]
