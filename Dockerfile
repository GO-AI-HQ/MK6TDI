FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m mechanic && mkdir /app/data && chown mechanic:mechanic /app/data
COPY mechanic mechanic
COPY web web
# Normalize source permissions even when the build context was created under umask 077.
# Application source remains root-owned; only the data directory is writable by mechanic.
RUN chmod 755 /app && find /app/mechanic /app/web -type d -exec chmod 755 {} + && find /app/mechanic /app/web -type f -exec chmod 644 {} + && chmod 700 /app/data
USER mechanic
RUN python -c "from mechanic.api import app"
EXPOSE 8080
CMD ["uvicorn","mechanic.api:app","--host","0.0.0.0","--port","8080"]
