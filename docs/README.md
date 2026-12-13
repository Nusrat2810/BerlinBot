# Exercise 2: From our OSM app to a model and a structure

Results of Steps 1 to 3 (Advanced Software Engineering, Part II). Step 4 is the code itself: see the
folder structure in the main [README](../README.md).

## Step 1: Event Storming

- Board in Miro: [Event Storming – Burger shop location finder](https://miro.com/app/board/uXjVED6MeRA=/)
- Export of the board: [images/event_storming.png](images/event_storming.png)

Our app splits into 4 bounded contexts: **Data acquisition**, **Geo analysis**, **Visualization** and
**Chat assistant**.

### Context map

```mermaid
flowchart LR
    DA[Data acquisition] -->|places, residents| GA[Geo analysis]
    GA -->|values per area| VI[Visualization]
    GA -->|table + quality report| CH[Chat assistant]
    VI -->|current selection| CH
```

### Glossary

| Term | Meaning |
| --- | --- |
| Burger place | OSM object tagged cuisine=burger, from fast food or restaurants |
| Founder | Our user: an entrepreneur looking for a burger shop location |
| Area | A postal code or district polygon that places are counted in |
| Postal code (PLZ) | Smallest area unit (190 in Berlin); the only one with resident numbers |
| District (Bezirk) | One of Berlin's 12 boroughs; its residents are summed from postal codes |
| Spatial join | Assigning each place to the area its point lies in, by geometry, not by address |
| Indicator (measure) | Value per area: number, per km² or per 10,000 residents |
| Competition | Burger places per 10,000 residents; lower means fewer competitors per resident |
| Berlin average | All burger places / all residents × 10,000 = 1.37; the reference value |
| Shortlist | The 5 areas with the least competition in the current view |

## Step 2: Priorities

1. **Compare two areas.** As a burger-shop founder, I want to compare two shortlisted districts or postal
   codes side by side, so that I can decide which one to visit first.
   *Why:* supports the final decision directly and needs only existing data and functions.
2. **Opportunity score.** As a burger-shop founder, I want one opportunity score per area that combines
   residents, burger places and all other fast food, so that I can rank areas without comparing several maps.
   *Why:* burger places alone hide the wider fast-food competition; pure calculation logic suits test-first development.
3. **Public transport stops.** As a burger-shop founder, I want to see the number of public transport stops per
   area, so that I can judge foot traffic and not only residents.
   *Why:* answers the hotspot "residents are not customers" and adds one OSM source through the existing pipeline.

## Step 3: Diagrams

The same diagrams are on the Miro board, next to the Event Storming.
Exported from Miro: [use case](images/use_case.png) · [class diagram](images/class_diagram.png) · [sequence diagram](images/sequence_diagram.png)

### Use case diagram (priorities marked P1 to P3)

```mermaid
flowchart LR
    founder((Founder))
    analyst((Analyst))
    llm((LLM provider))
    subgraph app [BerlinBot app]
        u1([View competition map])
        u2([Focus on one district])
        u3([View shortlist and Berlin average])
        u4([Download data table])
        u5([Ask the chatbot])
        p1(["P1: Compare two areas"])
        p2(["P2: View opportunity score"])
        p3(["P3: See transit stops per area"])
        u6([Download OSM data])
        u7([Check data quality])
    end
    founder --- u1
    founder --- u2
    founder --- u3
    founder --- u4
    founder --- u5
    founder --- p1
    founder --- p2
    founder --- p3
    analyst --- u6
    analyst --- u7
    u5 --- llm
    classDef prio fill:#B3E65F,stroke:#84AC43,color:#2F440B
    class p1,p2,p3 prio
```

### Class diagram

Today these concepts are table rows (GeoDataFrames) handled by the functions in `core/methods.py`;
each class lists those functions. `AreaComparison` is planned for priority 1.

```mermaid
classDiagram
    DataSource "1" --> "*" Place : loads
    Place "*" --> "1" Area : lies in
    Residents "*" --> "1" Area : summed per
    AreaIndicator "*" --> "1" Area : describes
    AreaIndicator ..> Place : counts
    AreaIndicator ..> Residents : uses
    QualityReport ..> Place : checks
    AreaComparison "1" o-- "2" AreaIndicator : compares
    class DataSource {
        +label: str
        +tags: dict
        +file: str
        +combine: list
        +filter: tuple
        +load_source_points()
    }
    class Place {
        +name: str
        +cuisine: str
        +place_type: str
        +PLZ: int
        +Bezirk: str
        +geometry: Point
        +assign_area()
        +filter_category()
    }
    class Area {
        +key: PLZ or Bezirk
        +geometry: Polygon
        +area_km2: float
        +load_areas()
    }
    class Residents {
        +PLZ: int
        +Einwohner: int
        +residents_by_area()
    }
    class AreaIndicator {
        +count: int
        +Einwohner: int
        +value: float
        +residents_per_place: float
        +aggregate()
    }
    class QualityReport {
        +checks: list
        +quality_report()
    }
    class AreaComparison {
        <<planned P1>>
        +area_a: AreaIndicator
        +area_b: AreaIndicator
        +berlin_average: float
        +compare_areas()
    }
```

### Sequence diagram: priority 1, compare two areas

```mermaid
sequenceDiagram
    actor F as Founder
    participant UI as Streamlit page
    participant DA as Data acquisition
    participant GA as Geo analysis
    participant CMP as compare_areas()
    F->>UI: Choose burger places, districts, per 10,000 residents
    UI->>DA: prepare_source("Burger places")
    DA-->>UI: places, areas, quality report
    UI->>GA: residents_by_area() and aggregate()
    GA-->>UI: values per area
    F->>UI: Pick two areas to compare
    UI->>CMP: compare_areas(values, area_a, area_b)
    Note over CMP: new, in osm_berlin/geo_analysis/domain
    CMP-->>UI: side-by-side values, differences, Berlin average
    UI-->>F: comparison table
```

## Use of GenAI

We used Claude (Anthropic) to draft the Event Storming notes, the diagrams, the folder structure, the moved
function's file and the tests. We checked every part against our code and ran the tests and the app ourselves.
