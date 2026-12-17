FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
WORKDIR src
EXPOSE 3000
CMD ["uvicorn", "ocd_api_rest.main:app", "--host", "0.0.0.0", "--port", "3000"]
