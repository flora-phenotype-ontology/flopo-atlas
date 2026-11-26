# The vote service of the atlas: standard library only. Build from the repository root:
#   docker build -f deploy/feedback/Dockerfile -t flopo-atlas-feedback .
FROM python:3.12-slim
WORKDIR /app
COPY src/flopo_atlas/feedback.py /app/feedback.py
# The votes live in /data (a volume). The service reads FEEDBACK_SECRET and the optional sign-in
# settings from its environment.
ENV PYTHONUNBUFFERED=1
VOLUME /data
USER 10001:10001
CMD ["python", "/app/feedback.py", "serve", "--db", "/data/feedback.sqlite", "--host", "0.0.0.0", "--port", "7010"]
