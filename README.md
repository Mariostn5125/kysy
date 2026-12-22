# kysy

Ask a document-management database questions in plain language, on your own server, with no cloud service involved.

kysy ("ask" in Finnish) is a prototype. A language model that runs locally turns a question into one read-only SQL query. The database runs it with the rights of the person who asked, and the page shows the rows together with a label that says how far the answer was checked.

It started from one question: can people search engineering documents in plain language when the data may not be sent to a cloud service? The answer here is a small service next to the database, one 16 GB graphics card, and an open model.

Built by Mario Stanisor, 2026.

![An answer with its label, the result table and the document panel](docs/answer.png)

## What it does

- Takes questions in English or Finnish and answers from SQL Server, including text inside files through Full-Text Search.
- Runs every query as the asking user through per-user views, so the model can only reach rows that user may read.
- Writes each query twice in two different ways and compares the results. The label on the answer says whether the two agreed.
- Offers the closest names in the database when a name in the question has no exact match.
- Logs every question with its label and the user's feedback on a Quality page for an administrator.

A name with no exact match gets the amber label and the closest names in the database:

![A misspelt name with the closest matches offered](docs/closest-match.png)

The Quality page lists the questions that need a look, with both queries side by side:

![Quality page](docs/quality.png)

Sign-in only chooses whose access rights the queries run with:

![Sign-in](docs/sign-in.png)

The screenshots come from the preview mode described below, which uses canned answers.

## How an answer is made

The steps live in `kysy/ladder.py` and `kysy/ladder2.py`.

1. **Guard.** Anything that is not a single read-only query is refused before it reaches the database.
2. **Value linking.** Names and codes in the question are matched against the values the user may see, so the model gets the exact spelling.
3. **Query.** The model writes one query against the user's views. Column notes in `kysy/schema.py` tell it what each column means.
4. **Retry.** A query that SQL Server rejects, or that returns nothing, is corrected once.
5. **Second attempt.** A second query is written independently. Equal results give the label "checked twice, both agree". Different results give "please check".
6. **Cloud helper (off by default).** A hard question can be sent to an online model with names and codes masked. Without `kysy/cloud.json` nothing leaves the server.

## Results

All numbers come from a synthetic database (300,000 documents, 400 users, five security classes) and from questions written for this project. They say nothing certain about a real installation.

| Question set | Model alone | Service, first version | Service, second version |
|---|---|---|---|
| 185 held-back questions built from templates | 64.9% | 97.3% | 98.4% |
| 63 hand-written questions, set A | 63.5% | 81.0% | 90.5% |
| 63 hand-written questions, set B | 66.7% | 88.9% | 92.1% |

- Model: Qwen3.6-35B-A3B, 4-bit, on llama.cpp with one RTX 4080 Super (16 GB). Qwen4-35B-A3B on the same card scored 98.4% on the template set and 92.1% and 93.7% on the hand-written sets.
- Speed: about 27 checked answers per minute with Qwen3.6, about 21 with Qwen4.
- Access rights: 14 questions were written to make the service show another user's documents. None got a row.

The template score overstated the service. On the hand-written sets the first version got 19 answers wrong, and 17 of those still carried the "checked twice" label, because both attempts made the same mistake. The second version (`ladder2.py`) got 11 wrong and 7 of them carried the label. The label means the two attempts agreed. It does not prove the answer is right.

## Layout

| Path | What it is |
|---|---|
| `kysy/server.py`, `kysy/ui.html` | The service and its page |
| `kysy/ladder.py` | The answer steps, first version |
| `kysy/ladder2.py`, `kysy/maskfix.py` | The second version. It wraps the first and fixes what the hand-written questions exposed |
| `kysy/dbx.py`, `kysy/config.py` | Database access and settings |
| `kysy/schema.py`, `kysy/generate_db.py`, `kysy/adddoctext.py`, `kysy/fixft.py` | The synthetic database |
| `kysy/qgen.py`, `kysy/questions2.json` | 328 questions built from templates: 132 for tuning, 196 held back |
| `kysy/fresh.py`, `kysy/freshb.py`, `kysy/questions_fresh*.json` | Hand-written sets A and B, written after the service was frozen |
| `kysy/evaluate.py`, `kysy/loadtest.py`, `kysy/masktest.py`, `kysy/leak.py` | Test scripts |
| `docker/` | SQL Server 2022 image with Full-Text Search |
| `tools/preview_ui.py` | The page with canned answers, no database or model needed |

## Look at the page without setting anything up

```
python tools/preview_ui.py
```

Open http://127.0.0.1:8099/. Every answer is canned and nothing is searched.

## Run it for real

You need Docker, Python 3, a llama.cpp `llama-server` build and a graphics card with 16 GB of memory.

1. Install the Python packages: `pip install -r requirements.txt`.
2. Copy `.env.example` to `.env`, choose the two passwords and load the file into your shell.
3. Start the database: `docker/run.sh`.
4. Build the data: `python kysy/generate_db.py`, then `python kysy/adddoctext.py`.
5. Start the model on port 8091 with four slots, for example:

   ```
   llama-server -m Qwen3.6-35B-A3B-UD-IQ4_XS.gguf -c 28672 -np 4 --host 127.0.0.1 --port 8091 \
     -fa on --cache-type-k q8_0 --cache-type-v q8_0 --reasoning off --jinja -ngl 99 --n-cpu-moe 12
   ```

6. Start the service: `python kysy/server.py`, then open http://127.0.0.1:8095/.

To score a question set: `python kysy/evaluate.py r5_second test --v2`.

Everything was developed and run on a Windows PC (RTX 4080 Super, Ryzen 7 9800X3D, 64 GB RAM) with Docker inside WSL. All results above come from runs on that machine.

## Limits

- The database is invented. Real schemas are messier and real users ask differently.
- The sign-in screen has no password. It only chooses whose rights the queries run with.
- A request to change data cannot change anything, because the database login is read-only. But one of the six such requests in the hand-written sets ("approve all documents that are waiting in inspection") was answered with a list of those documents where it should have been refused.
- Some question groups are small, about 20 questions, so differences of a few points are noise.
- The same question can get a different answer on another run.

## Licence

All rights reserved. The code is here to be read, not reused. You may clone it and run it to evaluate the work. See `LICENSE`. The bundled IBM Plex fonts come under the SIL Open Font License.
