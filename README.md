# BerlinBot: Where to open a burger shop in Berlin?

A Streamlit app that maps OpenStreetMap (OSM) data for Berlin. It is built for one user: **an entrepreneur
looking for a location for a new burger shop**. The app shows where many people live but few burger places
compete, by district and by postal code, and has an LLM chatbot that answers questions about the current view.

**Live app:** <add Streamlit Cloud link>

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

## Chatbot API key
Create `.streamlit/secrets.toml` (never commit it; it is in `.gitignore`) with one of:
```toml
OPENAI_API_KEY = "sk-..."
OPENROUTER_API_KEY = "sk-or-..."
LLM_API_KEY = "ollama"        # local Ollama via the "Custom" provider
```
On Streamlit Community Cloud, put the same line under **App settings → Secrets**.

## Files
| File | Content |
|---|---|
| `main.py` | Entry point |
| `config.py` | Data sources, menu labels, parameters, LLM providers, chatbot role |
| `download_osm.py` | One-off OSM download via OSMnx (Overpass), one CSV per source |
| `core/methods.py` | Loading, spatial join, indicators, data quality, map, Streamlit app |
| `core/chat.py` | Chat assistant (context of the current view, LLM call) |
| `datasets/` | PLZ and district polygons, residents per PLZ, OSM CSV files |

## Data
- © OpenStreetMap contributors, licensed under the [ODbL](https://opendatacommons.org/licenses/odbl/)
- Residents per postal code: suche-postleitzahl.org

OSM is crowd-sourced: a low value can mean little competition **or** places missing from the map.
