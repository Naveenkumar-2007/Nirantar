FROM python:3.12-slim-bookworm
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY site ./site
COPY docs ./docs
COPY src ./src
COPY server.py revision ./
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
USER 1000
EXPOSE 7860
HEALTHCHECK CMD python -c "from urllib.request import urlopen;urlopen('http://127.0.0.1:7860/ready',timeout=3)"
CMD ["uvicorn","server:app","--host","0.0.0.0","--port","7860","--no-access-log","--no-proxy-headers"]
