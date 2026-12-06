FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8000
COPY app.py service.py model.py planner.py sandbox.py schema.sql semantic_model.md football.db ./
COPY static/ ./static/
RUN chmod 444 football.db && chmod 555 /app && useradd --system --uid 10001 football
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=2)"
CMD ["python","app.py"]
