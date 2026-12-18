FROM python:3.12-slim-bookworm
RUN --mount=type=cache,target=/root/.cache/pip pip install streamlit==1.41.1 plotly==5.24.1 numpy==2.1.3 pandas==2.2.3
WORKDIR /app
CMD ["streamlit", "run", "dashboard/app.py", "--server.address=0.0.0.0", "--browser.gatherUsageStats=false", "--server.headless=true"]
