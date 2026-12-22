# kysy

Ask a document-management database questions in plain language, on your own server, with no cloud service involved.

kysy ("ask" in Finnish) is a prototype. A language model that runs locally turns a question into one read-only SQL query. The database runs it with the rights of the person who asked, and the page shows the rows together with a label that says how far the answer was checked.

![An answer with its label, the result table and the document panel](docs/answer.png)

## What it does

- Takes questions in English or Finnish and answers from SQL Server, including text inside files through Full-Text Search.
- Runs every query as the asking user through per-user views, so the model can only reach rows that user may read.
- Writes each query twice in two different ways and compares the results. The label on the answer says whether the two agreed.
- Offers the closest names in the database when a name in the question has no exact match.
- Logs every question with its label and the user's feedback on a Quality page for an administrator.

| Sign-in | Closest match | Quality page |
|---|---|---|
| ![Sign-in](docs/sign-in.png) | ![Closest match](docs/closest-match.png) | ![Quality page](docs/quality.png) |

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

| Question set | Model alone | Full service |
|---|---|---|
| 185 held-back questions built from templates | about 65% | 97 to 98% |
| 63 hand-written questions, set A | about 65% | 90.5% |
| 63 hand-written questions, set B | about 65% | 92.1% |

- Model: Qwen3.6-35B-A3B, 4-bit, on llama.cpp with one 16 GB graphics card. Qwen4-35B-A3B scored 92.1% and 93.7% on the two hand-written sets.
- Speed: about 27 checked answers per minute on that card with four slots.
- Access rights: 14 attempts to make the service show another user's documents, none succeeded.

The template score overstated the service. The first version scored 81.0% and 88.9% on the hand-written sets, and 17 of its 19 wrong answers still carried the "checked twice" label, because both attempts made the same mistake. The second version (`ladder2.py`) closed part of that gap. The label means the two attempts agreed. It does not prove the answer is right.

## Layout

| Path | What it is |
|---|---|
| `kysy/server.py`, `kysy/ui.html` | The service and its page |
| `kysy/ladder.py`, `kysy/ladder2.py`, `kysy/maskfix.py` | The answer steps |
| `kysy/dbx.py`, `kysy/config.py` | Database access and settings |
| `kysy/schema.py`, `kysy/generate_db.py`, `kysy/adddoctext.py`, `kysy/fixft.py` | The synthetic database |
| `kysy/qgen.py`, `kysy/fresh.py`, `kysy/freshb.py`, `kysy/questions*.json` | The question sets |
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

The setup was last run on Windows with Docker inside WSL. The steps above have not been repeated from an empty machine since the code was tidied for publication, so expect to fix small things.

## Limits

- The database is invented. Real schemas are messier and real users ask differently.
- The sign-in screen has no password. It only chooses whose rights the queries run with.
- Some question groups are small, about 20 questions, so differences of a few points are noise.
- The same question can get a different answer on another run.

## Licence

All rights reserved. The code is here to be read, not reused. You may clone it and run it to evaluate the work. See `LICENSE`. The bundled IBM Plex fonts come under the SIL Open Font License.
