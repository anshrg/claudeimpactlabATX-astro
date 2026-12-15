# T58: public deploy of the QWELL volunteer desk (mock API + app in one container). See team/DEPLOY.md.
FROM python:3.12-slim
# git: shared/llm.py asks `git config user.name` when it logs a live Claude call.
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHONUNBUFFERED=1 \
    TEAM_MEMBER=deploy \
    QWELL_LLM_CACHE=on
EXPOSE 8800
CMD ["sh", "deploy/start.sh"]
