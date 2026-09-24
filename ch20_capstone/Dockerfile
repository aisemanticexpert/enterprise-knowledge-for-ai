# file: ch20_capstone/Dockerfile
# Build from the repository root:
#   docker build -f ch20_capstone/Dockerfile -t kestrelford-platform .
FROM python:3.12-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -r requirements.txt && pip install --no-cache-dir -e .
# Validate, enrich and index at build time: a bad shape fails the build.
RUN python -m ch20_capstone.platform ingest
ENTRYPOINT ["python", "-m", "ch20_capstone.platform"]
CMD ["ask", "What is the cyber extortion sublimit?"]
