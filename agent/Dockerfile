FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV CYCLES_PATH=/app/data/cycles.json
EXPOSE 8080
CMD ["python", "main.py"]
