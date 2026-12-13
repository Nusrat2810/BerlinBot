# BerlinBot: Where to open a burger shop in Berlin?

A Streamlit app that maps OpenStreetMap (OSM) data for Berlin. It is built for one user: **an entrepreneur
looking for a location for a new burger shop**. The app shows where many people live but few burger places
compete, by district and by postal code, and has an LLM chatbot that answers questions about the current view.

**Live app:** [berlinbot.streamlit.app](https://berlinbot.streamlit.app/)

## Features
- **Burger places**: OSM objects tagged `cuisine=burger`, combined from fast food and restaurants (452 places)
- **Measures**: per 10,000 residents (default), number of places, places per km²
- **Districts first, then postal codes**: "Focus on district" shows the postal codes inside one district
- **Opportunity map**: green = little competition, red = a lot; a shortlist of the 5 areas with the least
  competition, compared with the Berlin average
- **Data quality report** and a warning that low values can also mean missing OSM data
- **Chat assistant** with a role for this use case and example questions (any OpenAI-compatible API)

## Run locally (Python 3.10+)
```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
streamlit run main.py
```
The OSM data is already in `datasets/` (downloaded 2026-11-25). To download it again: `python download_osm.py`.
For a free local chatbot, install [Ollama](https://ollama.com) and choose the "Custom" provider.

## Run the tests
```bash
pip install pytest
pytest
```
Run it in the project root. `pytest.ini` tells pytest where the tests are and lets them import `osm_berlin`.

## Folder structure
The app still runs from `main.py` and `core/`. Next to it, `osm_berlin/` holds the new structure:
one package per **bounded context** from our Event Storming, each with a `domain/` layer for pure
business logic (no Streamlit, no download, no file access). We move code there step by step, test first.

```
BerlinBot/
├── main.py                  # Streamlit app (entry point)
├── config.py, download_osm.py
├── core/                    # existing app code, stays for now
├── osm_berlin/              # new: one package per bounded context
│   ├── data_acquisition/domain/
│   ├── geo_analysis/domain/
│   │   └── filters.py       # filter_category, category_options (moved from core/methods.py)
│   ├── visualization/domain/
│   └── chat_assistant/domain/
├── tests/                   # mirrors osm_berlin/
│   └── geo_analysis/domain/test_filters.py
├── docs/                    # Event Storming, context map, glossary, UML diagrams, priorities
├── datasets/
├── pytest.ini
└── requirements.txt
```

## Files
| File | Content |
|---|---|
| `main.py` | Entry point |
| `config.py` | Data sources, menu labels, parameters, LLM providers, chatbot role |
| `download_osm.py` | One-off OSM download via OSMnx (Overpass), one CSV per source |
| `core/methods.py` | Loading, spatial join, indicators, data quality, map, Streamlit app |
| `core/chat.py` | Chat assistant (context of the current view, LLM call) |
| `osm_berlin/geo_analysis/domain/filters.py` | Filtering places by category (pure functions) |
| `tests/` | Automatic tests (pytest) |
| `docs/` | Results of Exercise 2: Event Storming, context map, glossary, diagrams, priorities |
| `datasets/` | PLZ and district polygons, residents per PLZ, OSM CSV files |

## Data
- © OpenStreetMap contributors, licensed under the [ODbL](https://opendatacommons.org/licenses/odbl/)
- Residents per postal code: suche-postleitzahl.org

OSM is crowd-sourced: a low value can mean little competition **or** places missing from the map.
