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

## Architecture

`ImportJob` tracks batch status, `Review` stores the source data, and `Label` stores at most one sentiment and sub-theme per review and theme. The multipart `POST /api/import` validates the full file and inserts it in one transaction. A separate Django worker polls for batches so slow provider calls stay outside the HTTP request. It discovers a taxonomy from a sample of the upload, labels batches in parallel, and can name new topics absent from its initial taxonomy. Labels and completed status commit together.

`GET /api/health` checks database connectivity. `GET /api/dashboard` serves filtered counts, review evidence and trends. `GET /api/export/labels.csv` returns the completed labels in the required format.

## Evaluation

The four Django tests cover valid import and export, bad CSV rejection, no-key import of all 300 supplied reviews, and the `NONE` label. The React production build passed. The test suite ran with SQLite and mocked model responses. Live scoring still needs an OpenAI key. To score an upload, wait for analysis to finish and run:

```bash
curl --fail http://localhost:8000/api/export/labels.csv -o my_labels.csv
python3 check_labels.py my_labels.csv
```

Record theme precision, recall, F1 and sentiment accuracy here after the live run. Compare the export with `data/labels.csv` and record two actual mistakes by review ID.

## AI tools and next steps

ChatGPT helped interpret the brief, implement the app and write and run the tests. With another day, I’d add retries for individual failed batches and measure whether merging near-duplicate theme names improves F1.
