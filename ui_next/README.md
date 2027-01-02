# Greynir UI prototype

A proposal for a new greynir.is, using real articles. It stands apart from the
current site: nothing in `main.py`, `routes/`, `templates/` or `static/` knows of it.

| Part        | What it is                                                           |
| ----------- | -------------------------------------------------------------------- |
| `server.py` | Flask application: the API, and the built front end                  |
| `backend/`  | The JSON API. `api.py` has the routes, the other modules the answers |
| `web/`      | The front end: React and TypeScript, built with Vite                 |
| `deploy/`   | How it runs on staging                                               |
| `tests/`    | Tests of the back end. They run in CI, never on the production host  |

The API is read-only. PostgreSQL itself is told to refuse writes on its connections
(see `backend/__init__.py`), and the server only listens on the loopback interface.

Questions are answered by the modules in `queries/`. With `UI_NEXT_GPT=1` in the
environment, GPT answers those that the modules can't. It is off by default since it
costs money, and also needs `OPENAI_API_KEY` in `.env`. `Quota` in `backend/questions.py`
limits the number of questions to GPT. Questions are not logged.

## Running it

```bash
cd ui_next/web && pnpm install && pnpm build && cd ../..
.venv/bin/python ui_next/server.py          # http://127.0.0.1:5577
```

While working on the front end, run `pnpm dev` in `web/` as well. It has its own
address, updates the page as files are saved, and passes API requests on to port 5577.

Before committing, `pnpm check` runs the formatter, linter, type checker and tests.

## How the front end is organized

| Folder in `web/src`    | Contents                                                                            |
| ---------------------- | ----------------------------------------------------------------------------------- |
| `api/`                 | The types of the JSON, and the queries that fetch it. Nothing else calls `fetch`    |
| `grammar/`             | What tokens and trees mean. Plain functions without React, with tests               |
| `components/ui/`       | Buttons, columns and the like, which know nothing about Greynir                     |
| `components/word/`     | `WordCard`: the one way to present a word and its inflection                        |
| `components/reader/`   | Texts to read, click on and see the structure of                                    |
| `components/tree/`     | Sentence trees to move around in and zoom. Knows nothing about where they come from |
| `components/news/`     | Lists, charts and maps of what is in the news                                       |
| `components/answer/`   | Answers to questions, always with their origin                                      |
| `components/about/`    | What Greynir is, for the page about it                                              |
| `components/analysis/` | Analysis of the user's own text                                                     |
| `pages/`               | One component for each kind of page. They fetch data and arrange components         |
| `routes.ts`            | All addresses. Links are made with its functions, never by hand                     |

Components have their styles beside them in a CSS module. Colours are named in
`styles/global.css`; which of them stands for what is decided in `grammar/vocabulary.ts`.

`api/types.ts` and the Python modules describe the same JSON, but nothing checks one
against the other: change them together.
