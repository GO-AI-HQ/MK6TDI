FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m mechanic && mkdir /app/data && chown mechanic:mechanic /app/data
COPY mechanic mechanic
COPY web web
USER mechanic
EXPOSE 8080
CMD ["uvicorn","mechanic.api:app","--host","0.0.0.0","--port","8080"]
