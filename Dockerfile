FROM python:3.13-slim
WORKDIR /srv/ride
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 APP_HOST=0.0.0.0
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && \
    useradd --create-home ride && mkdir -p database/archives && chown ride database database/archives
COPY app app
COPY pages pages
COPY static static
COPY main.py backup.py ./
USER ride
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"
CMD ["python", "main.py"]
