FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8000
RUN groupadd --gid 10001 football \
    && useradd --uid 10001 --gid 10001 --no-create-home --no-log-init --shell /usr/sbin/nologin football
WORKDIR /app
COPY app.py service.py model.py planner.py sandbox.py schema.sql semantic_model.md football.db ./
COPY static/index.html static/style.css static/app.js ./static/
RUN chmod 0444 /app/*.py /app/*.md /app/schema.sql /app/football.db /app/static/* \
    && chmod 0555 /app /app/static
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/health', timeout=2).close()"]
CMD ["python", "app.py"]
