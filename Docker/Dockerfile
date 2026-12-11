# One image for the pipeline (ingestion -> cleaning -> EDA) and the Streamlit dashboard (BI/).
# Build context is the REPO ROOT (see docker-compose.yml), so paths below are repo-relative.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MPLBACKEND=Agg

WORKDIR /app

COPY requirements.txt ./
# `regex` is imported by Scripts/Localized_Ingestion.py but is not listed in requirements.txt
RUN pip install -r requirements.txt regex

COPY Scripts/ Scripts/
COPY BI/ BI/
COPY Docker/run_pipeline.sh Docker/run_pipeline.sh

# The scripts read/write relative paths (ingested_data_1/, eda_output/) under /app;
# docker-compose bind-mounts those two folders so results land in your repo checkout.
ENTRYPOINT ["bash", "Docker/run_pipeline.sh"]
CMD ["all"]
