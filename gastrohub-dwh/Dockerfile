FROM apache/airflow:3.4.1

ARG AIRFLOW_VERSION=3.4.1
ARG PYTHON_VERSION=3.12

COPY requirements.txt /requirements.txt

RUN pip install --no-cache-dir \
    "apache-airflow==\${AIRFLOW_VERSION}" \
    "apache-airflow-providers-postgres==7.1.2" \
    "psycopg2-binary==2.9.10" \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-\${AIRFLOW_VERSION}/constraints-\${PYTHON_VERSION}.txt"
