FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    HOME=/home/user \
    PATH="/home/user/.local/bin:$PATH"

RUN useradd -m -u 1000 user
WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/requirements.txt

COPY --chown=user:user api /app/api
COPY --chown=user:user deploy/load_data.py /app/deploy/load_data.py
COPY --chown=user:user models/transferiq_experiment_c.joblib /app/models/transferiq_experiment_c.joblib
COPY --chown=user:user reports/experiment_c_final_metadata.json /app/reports/experiment_c_final_metadata.json
COPY --chown=user:user reports/experiment_c_rolling_summary.csv /app/reports/experiment_c_rolling_summary.csv
COPY --chown=user:user reports/experiment_c_rolling_by_date.csv /app/reports/experiment_c_rolling_by_date.csv
COPY --chown=user:user reports/experiment_c_calibration_metrics.csv /app/reports/experiment_c_calibration_metrics.csv
COPY --chown=user:user reports/baseline_metrics.csv /app/reports/baseline_metrics.csv

RUN mkdir -p /app/data && chown -R user:user /app/data

USER user

EXPOSE 7860

CMD ["sh", "-c", "python /app/deploy/load_data.py && exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
