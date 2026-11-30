FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt waitress
COPY . .
# Демо-данные добавляются только в пустую базу
CMD ["sh", "-c", "flask --app run init-db --demo && waitress-serve --port=5000 run:app"]
