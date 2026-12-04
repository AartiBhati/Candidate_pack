# Review Insights

Priya, Zesto’s product manager, uses this dashboard to identify recurring complaints and read the reviews behind them before deciding what to investigate. The monthly complaints chart counts each negative review once and follows the selected city and theme. It shows whether a complaint is concentrated in one month or persists across several. The app leaves out question answering and user accounts.

## Run

From this directory:

```bash
cp .env.example .env
# Set OPENAI_API_KEY in .env to a key with access to LLM_MODEL.
docker compose up --build
```

Open http://localhost:3000 and upload `data/reviews.csv`. The API defaults to port 8000. Both ports can be changed in `.env`. Django applies migrations on startup. With an empty key, the app starts and stores uploads. Adding the key and running `docker compose up --build` again recreates the affected services and processes waiting uploads.
For local classification without an API key, run ollama pull qwen2.5:3b on Windows and keep Ollama running. In .env, set OLLAMA_BASE_URL=http://host.docker.internal:11434/v1 and LLM_MODEL=qwen2.5:3b. The one-review test passed end to end. Full-dataset evaluation is in progress.

## Architecture

`ImportJob` tracks batch status, `Review` stores the source data, and `Label` stores at most one sentiment and sub-theme per review and theme. The multipart `POST /api/import` validates the full file and inserts it in one transaction. A separate Django worker polls for batches so slow provider calls stay outside the HTTP request. It discovers a taxonomy from a sample of the upload, labels batches in parallel, and can name new topics absent from its initial taxonomy. Labels and completed status commit together.

`GET /api/health` checks database connectivity. `GET /api/dashboard` serves filtered counts, review evidence and trends. `GET /api/export/labels.csv` returns the completed labels in the required format.

## Evaluation

Four Django tests passed using SQLite and mocked model responses. They cover CSV import and label export, malformed CSV rejection, importing the 300 supplied reviews without an API key, and the `NONE` label. The React production build also passed.

I ran the app with Docker Compose and confirmed that Django imported all 300 reviews into PostgreSQL. For the recorded demo, I loaded 454 reference labels supplied with the assignment to show the theme drill-down, city filter, and monthly complaints chart.

I did not have an OpenAI API key, so I did not run live classification. Theme precision, recall, F1, sentiment accuracy, and two examples of classification errors remain unverified. I did not score the demo labels because they came from the reference file.

To evaluate with an API key, start with a fresh database, upload `data/reviews.csv`, and wait for analysis to finish. With the default API port, run:

```bash
curl --fail http://localhost:8000/api/export/labels.csv -o my_labels.csv
python3 check_labels.py my_labels.csv
```

If you changed `API_PORT`, use that port in the export URL..

## AI tools and next steps

ChatGPT helped interpret the brief, implement the app and write and run the tests. With another day, I’d add retries for individual failed batches and measure whether merging near-duplicate theme names improves F1.
