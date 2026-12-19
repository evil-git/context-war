FROM python:3.12-slim
WORKDIR /app
COPY engine.py server.py ./
COPY public/index.html public/
ENV HOST=0.0.0.0 PORT=8080 PYTHONDONTWRITEBYTECODE=1
USER 65534
EXPOSE 8080
CMD ["python","server.py"]
