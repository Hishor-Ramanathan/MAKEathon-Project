# Build from the repo root, the app reads ../content/*.json and ../ontology/ (Bericht, Fahrplan & Rollen):
#   docker build -f app/Dockerfile .
FROM python:3.12-slim
WORKDIR /srv/app
COPY app/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY content /srv/content
COPY ontology /srv/ontology
COPY app /srv/app
# Guard for the legacy builder, which ignores Dockerfile.dockerignore
RUN test ! -e /srv/app/.env
# Methoden-Fragebogen progress goes to DynamoDB (table created by app/deploy_aws.py); in the Dockerfile, not the
# boot script, so the deploy keeps rebooting the instance instead of replacing it.
ENV PYTHIA_FRAGEBOGEN_TABLE=pythia-fragebogen
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
