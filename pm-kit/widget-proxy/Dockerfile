FROM python:3.12-slim
WORKDIR /app
COPY proxy.py index.html ./
USER nobody
CMD ["python", "proxy.py"]
