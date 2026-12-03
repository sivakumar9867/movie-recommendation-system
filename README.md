# Mana Cinema — Telugu Film Club

Mana Cinema is a Flask application for browsing a curated collection of 500 Telugu films and discovering recommendations from a favourite title, genre preferences, or both. Its editorial visual identity includes featured film posters, hero browsing, and a dedicated Pawan Kalyan Fan Shelf. The catalogue and poster files are stored locally; normal browsing and recommendations do not require TMDB or API credentials.

## Features

- Browse and search 500 catalogue entries by title, actor, director, and genre.
- Filter the collection by lead hero or Pawan Kalyan films.
- Explore the three-film homepage showcase and the 12-film Pawan Kalyan Fan Shelf.
- Get movie-based, genre-based, or combined content recommendations.
- View the bundled poster assets, with locally generated SVG artwork as a fallback.
- Use the responsive interface with keyboard navigation and screen-reader status announcements.

## Screenshots

### Homepage

![Mana Cinema - Homepage](screenshots/homepage-hero.png)

### Pawan Kalyan Fan Shelf

![Mana Cinema - Pawan Kalyan Fan Shelf](screenshots/pawan-kalyan-fan-shelf.png)

### Browse by Hero

![Mana Cinema - Browse by Hero](screenshots/browse-by-hero.png)

### Find a Film

![Mana Cinema - Find a Film](screenshots/find-a-film.png)

### Mood-Based Discovery

![Mana Cinema - Mood-Based Discovery](screenshots/mood-based-discovery.png)

### Movie Recommendations

![Mana Cinema - Arjun Reddy Recommendations](screenshots/recommendations-arjun-reddy.png)

### Personalized Picks

![Mana Cinema - Personalized Picks](screenshots/recommendations-personalized-picks.png)

### Couple Friendly Recommendations

![Mana Cinema - Couple Friendly Recommendations](screenshots/recommendations-couple-friendly.png)

### More Movie Recommendations

![Mana Cinema - More Recommendations](screenshots/recommendations-more-films.png)

## Application Architecture and Request Flow

The application is a small server-rendered Flask site. `app.py` loads and validates the CSV when the app starts, prepares recommendation features and the similarity matrix, and registers the homepage, health, static-file, and generated-poster routes. `templates/index.html` renders the catalogue and submitted recommendations; `static/style.css` provides the responsive styling; `static/posters/` contains the bundled movie posters.

```mermaid
flowchart TD
    A["data/movies.csv"] --> B["Pandas: validate and normalize 500 rows"]
    B --> C["Features: genres, overview, director, cast"]
    C --> D["TF-IDF vectors and cosine-similarity matrix"]
    E["Browser: GET / or POST /"] --> F["Flask route validates selections"]
    F --> G["Movie / genre / combined ranking"]
    D --> G
    G --> H["Jinja template renders shortlist and catalogue"]
    H --> I["Browser"]
    I --> J["Local poster files"]
    I --> K["/poster-art/<slug>.svg fallback"]
```

### Request flow

1. On startup, the app reads `data/movies.csv`, checks its required fields and non-empty unique titles, normalizes text and years, then builds TF-IDF vectors and cosine similarities.
2. `GET /` renders the browse page. `POST /` accepts a catalogue movie and/or one or more known genres, validates the choices, and returns the rendered page with results or a visible form error.
3. `GET /health` reports service status and the movie and Pawan Kalyan film counts.
4. `GET /poster-art/<slug>.svg` generates standalone local artwork for a known title. Unknown or invalid slugs return 404.

## Recommendation Methodology

The recommendation engine uses content-based filtering; it does not use ratings, user profiles, viewing history, or collaborative filtering. Each movie's text profile combines its **genres, overview, director, and cast**. Scikit-learn's `TfidfVectorizer` uses English stop words and unigram/bigram terms, then cosine similarity compares the resulting vectors.

- **Movie-based:** Excludes the selected movie and ranks the remaining catalogue by cosine similarity.
- **Genre-based:** Returns titles that match at least one selected genre. Its score is `matched genre count + matched genre count / union of movie and selected genres`.
- **Combined:** Uses the movie-based cosine similarity with a `0.10` boost per matched selected genre.

The default shortlist contains six films. Ties are resolved deterministically by similarity and then case-insensitive title for movie-based results, and by case-insensitive title for genre-only results.

## Dataset and Posters

`data/movies.csv` is the app's local catalogue. It contains 500 film records with these fields:

| Field | Purpose |
|---|---|
| `title` | Catalogue title; titles must be non-empty and unique. |
| `genres` | Pipe-separated genre names. |
| `overview` | Synopsis text used in the movie feature profile. |
| `director` | Director name(s) used in the feature profile. |
| `cast` | Cast names used in the feature profile. |
| `poster_url` | Local `/static/posters/...` URL used by the app. |
| `poster_alt_url` | Optional alternate image URL if a bundled poster fails. |
| `star` | Used to identify Pawan Kalyan shelf entries. |
| `year` | Display year, normalized to avoid a `.0` suffix. |
| `hero` | Lead-actor value used by the hero filter. |
| `poster_local` | Local poster path recorded in the catalogue. |

All 500 existing poster files are bundled under `static/posters/`. Normal app use does not fetch poster images from TMDB. If both a poster URL and optional alternate fail in a browser, the page tries the app's generated SVG route. The generated artwork is a fallback, not a replacement for the original poster assets.

## Installation and Execution

Requirements: Python 3.10 or later and pip.

```bash
git clone https://github.com/sivakumar9867/movie-recommendation-system.git
cd movie-recommendation-system
python -m venv .venv
```

Activate the virtual environment:

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

Install dependencies and run the local development server:

```bash
python -m pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000>. The app binds to localhost and runs with Flask debug mode disabled. Google Fonts are requested for the intended typography when online; the stylesheet includes local system-font fallbacks.

## Configuration and Optional TMDB Scripts

The normal app has no required environment variables or API credentials. `.env.example` documents the optional `TMDB_READ_ACCESS_TOKEN` used by `scripts/sync_verified_telugu_catalog.py`. To use that script, copy `.env.example` to `.env` and add a token locally; keep `.env` private and never commit a token.

TMDB scripts are opt-in and must not be run to start the app:

- `python scripts/sync_verified_telugu_catalog.py --limit 500` writes review files under `data/` without replacing `data/movies.csv`. Review the output before taking any further action. Adding `--apply` backs up and replaces the live catalogue with the script's verified output.
- `python scripts/download_verified_posters.py` reads `data/movies_verified.csv`, downloads into `static/posters/`, and writes a review CSV; it does not replace `data/movies.csv` by default. Adding `--apply` backs up and replaces the live CSV.

These are optional maintenance tools, not part of the application request path. The bundled 500-record catalogue and 500 local posters are the source used by the checked-in application. Do not apply a synchronization output unless intentionally reviewing and changing the catalogue.

## Tests and Checks

Install the development dependency and run pytest:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The tests cover catalogue and local poster integrity, recommendation modes and ranking, form validation, homepage and health routes, generated poster responses, SVG XML validity, and dynamic text escaping.

## Project Structure

```text
movie-recommendation-system/
├── app.py
├── data/
│   └── movies.csv
├── scripts/
│   ├── download_verified_posters.py
│   └── sync_verified_telugu_catalog.py
├── screenshots/
├── static/
│   ├── posters/             # 500 local poster assets
│   └── style.css
├── templates/
│   └── index.html
├── tests/
│   └── test_recommender.py
├── .env.example
├── requirements-dev.txt
└── requirements.txt
```

## Limitations and Future Improvements

- The catalogue is a fixed, curated collection and is not exhaustive; information quality depends on its source data.
- Recommendations compare text metadata, so they do not capture nuanced meaning or personal taste beyond the selected title and genres.
- There are no accounts, saved preferences, ratings, watchlists, or live catalogue updates.
- The TMDB scripts are optional and their output requires review before applying it to the checked-in catalogue.

Possible future work includes richer search and movie detail pages, additional curated filters, user-managed watchlists, and evaluating other recommendation methods against the current content-based baseline.

## Poster and Data Rights

Movie posters, promotional artwork, and other third-party visual materials remain the property of their respective rights holders. Their inclusion does not transfer ownership or grant permission for commercial use, republication, or redistribution; the source-code licence does not automatically apply to third-party artwork.

Mana Cinema is an independent student project and is not affiliated with TMDB, film studios, actors, or other rights holders.
