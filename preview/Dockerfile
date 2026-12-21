FROM python:3.12-slim
WORKDIR /service
COPY preview/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY preview/app.py preview/image_model.py ./
COPY image/best_model.pth image/best_model.pth
RUN groupadd --system worker && useradd --system --gid worker worker
USER worker
ENV PORT=10000
CMD ["sh","-c","exec gunicorn --workers 1 --threads 1 --timeout 30 --bind 0.0.0.0:${PORT} 'app:create_app()'"]
