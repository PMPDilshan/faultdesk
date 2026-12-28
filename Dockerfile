# Adapted from the workshop repository: one training image, one serving image.
FROM python:3.13.14-slim AS base
WORKDIR /opt/program
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
ENV PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1

FROM base AS training
COPY src/ml/dataset.py src/ml/train.py src/ml/evaluate.py ./
ENV DATA_PATH=/opt/ml/input/data/train/tickets.csv MODEL_DIR=/opt/ml/model
ENTRYPOINT ["python", "train.py"]

FROM base AS serving
COPY src/ml/serve.py .
EXPOSE 8080
ENTRYPOINT ["python", "serve.py"]
CMD ["serve"]
