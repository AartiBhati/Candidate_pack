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

## Evaluation

Six Django tests passed with SQLite and mocked model responses, and the React production build passed. I ran the app with Docker Compose and confirmed that Django imported all 300 supplied reviews into PostgreSQL.

For the live evaluation, I classified all 300 reviews using `qwen2.5:3b` through Ollama and scored the generated CSV with `check_labels.py`. Theme precision was **0.42**, recall was **0.39**, and F1 was **0.41**. Sentiment accuracy was **70% across 175 matched review–theme pairs**.

One weakness was theme grouping. The model assigned 103 reviews to **Miscellaneous Issues**, which the checker matched to **Pricing & Offers** with an overlap F1 of **0.35**.

The recorded demo uses 454 supplied reference labels to show the theme drill-down, city filter, and monthly complaints chart. The evaluation scores above come from the separate live Ollama run.

To reproduce the evaluation, configure Ollama, upload `data/reviews.csv` into a fresh database, and wait until `GET /api/export/labels.csv` returns HTTP `200`. Save that response as `my_labels.csv`, then run:

```bash
python check_labels.py my_labels.csv
```

### Example classification errors

- `VAL-00001`: The customer could not search by dish name and received an order with the dessert missing. The reference labels were **App Experience → Search & Navigation** and **Order Accuracy → Missing Items**, both negative. Qwen instead reported that the order was stuck at “arriving soon,” which the review never mentioned.
- `VAL-00008`: The customer praised the delivery for being quick even in the rain. The reference label was **Delivery → Delivery Time**, positive. Qwen labeled it **Delivery Issues → Food late**, neutral, reversing the meaning of the review.
- 

## AI tools and next steps

ChatGPT helped interpret the brief, implement the app and write and run the tests. With another day, I’d add retries for individual failed batches and measure whether merging near-duplicate theme names improves F1.
