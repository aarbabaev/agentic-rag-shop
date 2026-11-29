FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY assistant/*.py ./
COPY policies/ ./policies/
USER 65534:65534
EXPOSE 8000
CMD ["python", "service.py"]
