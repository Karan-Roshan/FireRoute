<div align="center">

# FireRoute

### Fire & Rescue Dispatch Console and Route Optimizer

**Mark where the fire is. FireRoute picks the best fire station to respond, draws the road route, and tracks the fire truck to the scene.**

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.141-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![Leaflet](https://img.shields.io/badge/Leaflet-1.9-199900?logo=leaflet&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00)
![Tests](https://img.shields.io/badge/tests-291-brightgreen)

![FireRoute dispatch console showing the incident setup panel, the live emergency status panel and a map of Delhi with fire station markers](docs/screenshots/01-dispatch-console.png)

</div>

---

## Table of Contents

1. [Problem Statement](#1-problem-statement)
2. [The Solution: What FireRoute Does](#2-the-solution-what-fireroute-does)
3. [Key Features](#3-key-features)
4. [Screenshots](#4-screenshots)
5. [System Architecture](#5-system-architecture)
6. [How a Dispatch Works, Step by Step](#6-how-a-dispatch-works-step-by-step)
7. [Feature Deep Dives](#7-feature-deep-dives)
   - [7.1 Live Clock, Date and Day](#71-live-clock-date-and-day)
   - [7.2 Incident Location: Search, Coordinates and Device GPS](#72-incident-location-search-coordinates-and-device-gps)
   - [7.3 Choosing the Best Fire Station](#73-choosing-the-best-fire-station)
   - [7.4 The Road Network Graph](#74-the-road-network-graph)
   - [7.5 Routing Algorithms: Dijkstra and A\*](#75-routing-algorithms-dijkstra-and-a)
   - [7.6 Two-Tier Routing: Graph Search + OSRM](#76-two-tier-routing-graph-search--osrm)
   - [7.7 The Map: How Everything Is Shown Clearly](#77-the-map-how-everything-is-shown-clearly)
   - [7.8 Live Tracking of the Fire Truck](#78-live-tracking-of-the-fire-truck)
   - [7.9 Fire Station Details and Availability](#79-fire-station-details-and-availability)
   - [7.10 Crew Assignment](#710-crew-assignment)
8. [Data Structures Used](#8-data-structures-used)
9. [Database Design and ER Diagram](#9-database-design-and-er-diagram)
10. [APIs](#10-apis)
11. [Technology Stack](#11-technology-stack)
12. [Project Structure](#12-project-structure)
13. [Installation and Setup](#13-installation-and-setup)
14. [Configuration Reference](#14-configuration-reference)
15. [Testing and Code Quality](#15-testing-and-code-quality)
16. [Error Handling](#16-error-handling)
17. [Deployment Notes](#17-deployment-notes)
18. [Limitations and Future Work](#18-limitations-and-future-work)
19. [Attribution](#19-attribution)

---

## 1. Problem Statement

When a fire is reported, every minute between the call and the first truck arriving decides how much is lost. Yet the decision **"which station should respond?"** is often made by a dispatcher looking at a map and picking the station that *looks* closest. That approach has real problems:

| Problem | Why it matters |
| --- | --- |
| **The nearest station by air is not the nearest by road.** | A river, a highway with no crossing, or a one-way system can turn 1 km on the map into 5 km of driving. |
| **The nearest station may have no truck free.** | If every truck is already out on a call, sending the request there wastes critical minutes. |
| **Stations can be closed or not taking calls.** | A station under maintenance or temporarily out of service should never be chosen. |
| **The fastest route is not always the shortest.** | A longer route on a wide arterial road is often quicker than a shorter one through narrow lanes. |
| **Dispatchers need to justify choices.** | "Why didn't you send the closer station?" needs a clear answer: *it had no truck free*. |
| **Location input is messy.** | A caller may give a landmark, an address, or coordinates read over radio. The dispatcher's own device location may also be needed. |

**The goal:** build a system that, given only the fire's location, picks the station that can actually respond fastest, explains every station it ruled out, shows the real road route on a map, and lets the dispatcher follow the truck to the scene.

---

## 2. The Solution: What FireRoute Does

FireRoute is a full-stack web application with a **React** dispatch console and a **FastAPI** backend.

```
 Dispatcher enters fire location
            │
            ▼
 ┌──────────────────────────────┐
 │ 1. Find stations nearby      │  25 km radius, widening to 50 → 100 → 200 km → all
 │ 2. Filter out unsuitable     │  closed, not dispatching, or no free truck
 │ 3. Route to each by road     │  Dijkstra or A*, written from scratch
 │ 4. Rank with a weighted score│  travel time + distance + spare trucks
 │ 5. Draw the real road route  │  OSRM street geometry
 │ 6. Track the truck to scene  │  animated along the route
 └──────────────────────────────┘
            │
            ▼
 Best station · route · distance · ETA · alternatives · rejected (with reasons)
```

**What makes it different from "pick the closest pin":**

- The station is chosen by **road travel time**, not straight-line distance.
- A station is only considered if it is **open, accepting dispatches and has a free fire truck**.
- The **shortest-path algorithms (Dijkstra and A\*) are implemented from scratch** in pure Python, with no routing library.
- Every rejected station is listed **with the reason** it was ruled out.
- The dispatcher can choose the algorithm and the incident **priority**, which changes how the stations are ranked.

---

## 3. Key Features

| Feature | Description |
| --- | --- |
| **Live clock** | Header shows the current time (12-hour, ticks every second), the date and the day of the week. |
| **Address search with autocomplete** | Type a place, landmark or address and pick from live suggestions (OpenStreetMap Nominatim). |
| **Coordinate entry** | Type latitude and longitude directly, or paste `28.6139, 77.2090` into the search box. |
| **Use my current location** | One click reads the device's GPS through the browser Geolocation API and turns it into a street address. |
| **Best station selection** | Filters out closed / busy stations, routes to the rest, and ranks them by a weighted score. |
| **Choice of algorithm** | Dijkstra, A\*, or Automatic. The result always names the algorithm that actually ran. |
| **Incident priority** | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`. Higher priority makes travel time count more. |
| **Real road route on the map** | The chosen route is drawn along real streets, with distance and ETA. |
| **Live truck tracking** | The fire truck drives along the route on the map, with remaining distance, ETA and progress. |
| **Alternatives and rejections** | Next-best stations, and every ruled-out station with its reason. |
| **Station availability panel** | All stations with truck counts, search, filters, pagination and quick edits. |
| **Crew details** | Each dispatch is assigned a fire truck number, a driver and a contact (demo data). |
| **Health monitoring** | The UI shows whether the backend and database are reachable. |

---

## 4. Screenshots

### Dispatch console (before a location is set)

The Incident Setup panel on the left, the live map of Delhi with every fire station on the right, and the live clock, date and day in the header.

![Dispatch console with the incident setup panel and map of Delhi](docs/screenshots/01-dispatch-console.png)

### Fire truck en route

The route runs from the selected station to the fire. The part already driven turns grey and dashed; the red part is still to go.

![Map showing the route from Fire Station Prasad Nagar to the fire at Connaught Place, with the truck part way along it](docs/screenshots/02-truck-en-route.png)

### Arrived: route result and live status

Live Emergency Status shows the truck on scene. The Route Result card shows distance, ETA and the algorithm used.

![Live Emergency Status showing FireTruck 1 on scene, next to the Route Result card with 4.68 km, 5.8 minutes and A*](docs/screenshots/03-route-result.png)

### Fire station availability

Every station with its available and total fire trucks, status, search and filters.

![Fire Station Availability panel with six station cards showing available and total fire trucks](docs/screenshots/04-station-availability.png)

---

## 5. System Architecture

### 5.1 High-level architecture

```mermaid
flowchart LR
    subgraph Browser["Browser: React + Vite"]
        UI["Dispatch Console<br/>(pages, components)"]
        CTX["State (Context API)<br/>Location · Route · Tracking"]
        MAP["Leaflet Map<br/>(react-leaflet)"]
        GEO["Browser Geolocation API"]
        UI --> CTX
        CTX --> MAP
        UI --> GEO
    end

    subgraph Backend["Backend: FastAPI"]
        API["API layer<br/>/api/v1/*"]
        SVC["Services<br/>selection · routing · geocoding"]
        ALG["Algorithms<br/>Graph · Dijkstra · A*"]
        REPO["Repositories<br/>SQL queries"]
        API --> SVC
        SVC --> ALG
        SVC --> REPO
    end

    DB[("Database<br/>SQLite / MySQL / PostgreSQL")]
    OSM["OpenStreetMap<br/>map tiles"]
    NOM["Nominatim<br/>geocoding"]
    OSRM["OSRM<br/>road routing"]

    CTX -- "HTTP / JSON (axios)" --> API
    REPO --> DB
    SVC -- "address ⇄ coordinates" --> NOM
    SVC -- "street geometry, distance, time" --> OSRM
    MAP -- "tiles" --> OSM
```

### 5.2 Backend layering

The backend follows a strict one-way layering rule. Each layer only calls the one below it.

```mermaid
flowchart TD
    A["api/v1<br/><i>HTTP endpoints: parse input, shape output</i>"]
    B["services<br/><i>business decisions: selection, ranking, geocoding, routing</i>"]
    C["repositories<br/><i>the only code that runs SQL</i>"]
    D["models<br/><i>SQLAlchemy tables</i>"]
    E["algorithms<br/><i>Graph, Dijkstra, A* — standard library only</i>"]
    A --> B --> C --> D
    B --> E
```

| Layer | Responsibility | Example |
| --- | --- | --- |
| `api/v1` | Validate the request, call a service, return the response | `route.py` → `POST /route/find` |
| `schemas` | Request and response shapes (Pydantic, camelCase JSON) | `RouteFindRequest`, `RouteFindResponse` |
| `services` | All decisions | `StationSelectionService.select()` |
| `repositories` | All database queries | `FireStationRepository.search_nearby()` |
| `models` | Database tables | `FireStation`, `StationCapacity`, `StationRating` |
| `algorithms` | Pure graph algorithms, **no framework imports** | `dijkstra()`, `astar()`, `Graph` |

> The `algorithms` package imports only the Python standard library. A unit test enforces this, so the algorithms can be tested and reused without FastAPI or a database.

### 5.3 Frontend architecture

```mermaid
flowchart TD
    App["App.jsx<br/>Router"] --> Layout["AppLayout<br/>Header (Clock) · Footer"]
    Layout --> Page["DispatchPage"]
    Page --> CP["ControlPanel<br/>LocationControls · algorithm · priority · Find Route"]
    Page --> LS["LiveStatusPanel<br/>truck · driver · contact · progress"]
    Page --> RM["RouteMap<br/>markers · route · truck · legend"]
    Page --> RR["RouteResultSection"]
    Page --> ALT["AlternativeStationsSection · RejectedList"]
    Page --> SP["StationPanel<br/>filters · cards · pagination"]

    subgraph Context["Shared state (React Context)"]
        LC["LocationContext<br/>sourceLatitude · sourceLongitude · sourceAddress"]
        RC["RouteContext<br/>status · result · crew"]
        TC["TrackingContext<br/>trip · progress · truckPosition"]
    end

    CP --> LC
    CP --> RC
    RM --> LC & RC & TC
    LS --> LC & RC & TC
    RC --> TC
```

Three contexts hold all shared state, so the map, the panels and the status card always describe **the same dispatch**:

| Context | Holds | Used by |
| --- | --- | --- |
| `LocationContext` | Fire coordinates, address, how they were obtained, GPS accuracy | Location controls, map, status panel |
| `RouteContext` | Search status, the backend result, assigned crew | Route result, map, alternatives |
| `TrackingContext` | Trip state, progress, truck position, driven/remaining path | Map, status panel |

---

## 6. How a Dispatch Works, Step by Step

```mermaid
sequenceDiagram
    autonumber
    actor D as Dispatcher
    participant FE as React Frontend
    participant BE as FastAPI Backend
    participant DB as Database
    participant NOM as Nominatim
    participant OSRM as OSRM

    D->>FE: Type "Connaught Place"
    FE->>BE: GET /location/suggest?query=Connaught Place
    BE->>NOM: /search (rate limited, cached)
    NOM-->>BE: matching places
    BE-->>FE: suggestions with coordinates
    D->>FE: Pick a suggestion, choose algorithm & priority
    D->>FE: Click "Find Best Route"
    FE->>BE: POST /route/find {lat, lng, algorithm, priority}
    BE->>DB: Load stations + capacity
    DB-->>BE: stations
    Note over BE: Search radius (25 km → widen if needed)<br/>Filter: ACTIVE, accepting, trucks > 0<br/>Shortlist 12 nearest
    Note over BE: Build/reuse road graph<br/>Run Dijkstra / A* to each candidate<br/>Rank with weighted score (min-heap)
    BE->>OSRM: /route/v1/driving (selected station only)
    OSRM-->>BE: street geometry, distance, duration
    BE-->>FE: selected station, route, ETA, alternatives, rejected
    FE->>FE: Draw route, place markers, fit map
    D->>FE: Click "Start live tracking"
    FE->>FE: Animate truck from station to fire
```

---

## 7. Feature Deep Dives

### 7.1 Live Clock, Date and Day

**File:** `frontend/src/components/layout/Clock.jsx`

The header shows a live wall clock so the dispatcher works against the same time a dispatch log would be stamped with.

| Shown | Format | Example |
| --- | --- | --- |
| Time | 12-hour with seconds and AM/PM | `10:06:01 PM` |
| Date | Day, short month, year | `25 Nov 2026` |
| Day | Full weekday name | `Wednesday` |

**How it works:**

- Uses the browser's `Date` object and `toLocaleTimeString` / `toLocaleDateString`. No external API is needed.
- The first update is **aligned to the next whole second** (`1000 - Date.now() % 1000`), then a `setInterval` ticks every 1000 ms. This keeps the clock from running a fraction of a second behind the system clock.
- The timer is cleared when the component unmounts, so there are no leaks.
- The date and weekday are shown because a night shift that crosses midnight makes "which day is it?" a real question.

---

### 7.2 Incident Location: Search, Coordinates and Device GPS

**Files:** `LocationControls.jsx`, `LocationContext.jsx`, `useAddressSuggestions.js`, `useGeolocation.js`, `backend/app/services/geocoding_service.py`, `backend/app/api/v1/location.py`

There are three ways to set where the fire is. All three end up writing the same three values into `LocationContext` (`sourceLatitude`, `sourceLongitude`, `sourceAddress`), so the rest of the app does not care which method was used.

#### a) Address search with autocomplete

```mermaid
flowchart LR
    T["User types"] --> W{"≥ 3 chars?"}
    W -- no --> X["Clear suggestions"]
    W -- yes --> DB["Wait 350 ms<br/>(debounce)"]
    DB --> REQ["GET /location/suggest"]
    REQ --> C{"In backend<br/>cache?"}
    C -- yes --> R["Return cached"]
    C -- no --> RL["Rate limiter<br/>(1 req/sec)"] --> N["Nominatim /search"] --> R
    R --> L["Dropdown list"]
```

| Step | Detail |
| --- | --- |
| Minimum length | 3 characters. Shorter queries match half the country and waste a rate-limited call. |
| Debounce | 350 ms after the user stops typing. |
| Cancellation | Each request uses an `AbortController`. If the user keeps typing, the old request is cancelled so a slow, outdated reply can never overwrite newer results. |
| Keyboard | ↑ / ↓ move through suggestions (wrapping), Enter picks, Esc closes. |
| Backend cache | Thread-safe TTL cache (default 1 hour, 512 entries). Even "no match" is cached so a bad address is not re-sent on every keystroke. |
| Rate limiting | The backend waits so Nominatim calls are at least 1 second apart, as its usage policy requires. |
| De-duplication | Near-duplicate suggestions (same place listed twice) are removed. |

**Why geocoding runs on the backend, not the browser:**
1. Nominatim requires an identifying `User-Agent` header, which a browser cannot set.
2. A paid provider's API key (Google, Mapbox) must never be shipped to the browser.
3. Caching and rate limiting only work if all users share them.

**Pressing Enter without picking a suggestion** calls `GET /location/geocode?address=...`, which returns the single best match (404 if nothing matched).

#### b) Typed or pasted coordinates

- Latitude and longitude boxes apply the value **600 ms after typing stops**.
- Values are validated: latitude must be −90 to 90, longitude −180 to 180.
- If the search box text already looks like a coordinate pair (e.g. `28.6315, 77.2167`), it is used **directly without calling the geocoder**. A dispatcher who was read coordinates over the radio does not wait for a network call.

#### c) "Use my current location" (device GPS)

```mermaid
flowchart LR
    B["Click location button"] --> S{"Browser supports<br/>geolocation?"}
    S -- no --> E1["Show 'not available'"]
    S -- yes --> P["navigator.geolocation<br/>.getCurrentPosition()"]
    P -- success --> F["lat, lng, accuracy (m)"]
    P -- error --> E2["Permission denied /<br/>position unavailable /<br/>timeout"]
    F --> RV["GET /location/reverse"]
    RV --> N["Nominatim /reverse"]
    N --> A["Street address"]
    A --> CTX["LocationContext"]
```

**How the live location is detected:**

The browser's **Geolocation API** (`navigator.geolocation.getCurrentPosition`) asks the operating system for the device position. Depending on the device, the OS combines **GPS satellites, Wi-Fi access points, cell towers and IP address** to compute it. The app requests it with these options:

| Option | Value | Why |
| --- | --- | --- |
| `enableHighAccuracy` | `true` | Prefer GPS over Wi-Fi/IP. A real fix matters more than a fast one. |
| `timeout` | 15 000 ms | Give up after 15 s rather than hanging. |
| `maximumAge` | 30 000 ms | A fix from the last 30 s is accepted, avoiding a slow re-acquire in built-up areas. |

The result includes `accuracy` (in metres), which is shown to the dispatcher. Errors are reported separately so the advice is right:

| Code | Meaning | Shown message |
| --- | --- | --- |
| 1 | Permission denied | "Location permission was denied." (user can fix in browser settings) |
| 2 | Position unavailable | "Your device could not determine a position." |
| 3 | Timeout | "Getting a location fix took too long." |

After a fix, the backend's **reverse geocoding** (`GET /location/reverse`) turns the coordinates into a street address using Nominatim at zoom level 18 (building level). If no address is found, the coordinates are still accepted.

> **Note:** browsers only allow geolocation on `https://` pages or on `localhost`.

---

### 7.3 Choosing the Best Fire Station

**File:** `backend/app/services/station_selection_service.py`

One request to `POST /api/v1/route/find` runs the whole selection pipeline:

```mermaid
flowchart TD
    S["Fire location (lat, lng)"] --> R1["1 · Search radius 25 km"]
    R1 --> F["2 · Filter each station"]
    F --> Q{"Any suitable?"}
    Q -- no --> W["Widen: 50 → 100 → 200 km → whole database"]
    W --> F
    Q -- yes --> SL["3 · Shortlist 12 nearest (straight line)"]
    SL --> G["4 · Build / reuse road graph"]
    G --> RT["5 · Dijkstra / A* to each candidate"]
    RT --> RK["6 · Score and rank (min-heap)"]
    RK --> OUT["Best station + up to 5 alternatives<br/>+ rejected stations with reasons"]
```

#### Step 1 — Search radius with escalation

The search starts at **25 km**. If no *suitable* station is found, it widens to **50 km → 100 km → 200 km → the whole database**. This means a fire in a rural area still gets the nearest free truck even if it is 80 km away, and the response reports the radius that was actually used.

The radius check uses a **bounding box** (latitude ± radius/111.32 km, longitude scaled by `cos(latitude)`), which is fast and can be served by a database index.

#### Step 2 — Hard filter (suitability)

A station is **suitable** only if all three are true. Every failed check is recorded, not just the first:

| Check | Failure reason | Message shown |
| --- | --- | --- |
| `status == ACTIVE` | `STATION_CLOSED` | Station closed |
| `accepts_dispatch == true` | `NOT_ACCEPTING_DISPATCH` | Not responding to emergencies |
| `available_trucks > 0` | `NO_TRUCKS_AVAILABLE` | No fire trucks available |

The same rule (`FireStation.unmet_requirements()`) is used by the station list API and the route API, so they can never disagree.

#### Step 3 — Shortlist

A city can have many suitable stations. Only the **12 nearest by straight-line distance** are routed by road. This is safe because straight-line distance is always less than or equal to road distance: a station that is far away in a straight line cannot be close by road.

#### Steps 4–5 — Road routing

A road graph covering the fire and the shortlisted stations is built (or reused from cache), each point is **snapped** to its nearest road node, and Dijkstra or A\* finds the route from the fire to each station. Stations the graph cannot reach are rejected as **unreachable**. See [7.4](#74-the-road-network-graph) and [7.5](#75-routing-algorithms-dijkstra-and-a).

#### Step 6 — Ranking formula

Each candidate gets a score. **Lower is better.**

```
score = w_time × (travel_time / max_travel_time)
      + w_dist × (distance    / max_distance)
      + w_cap  × (1 − capacity_score)

capacity_score = min(available_trucks, 5) / 5
```

- **Normalised:** each term is divided by the largest value among the current candidates, so all terms are between 0 and 1 and no unit (km vs. minutes) dominates.
- **Capacity saturates at 5 trucks:** the difference between 1 and 5 free trucks is a real risk (the last truck could be taken). The difference between 18 and 28 is not useful for *this* fire, so it should not outweigh being two minutes closer.

**The weights depend on incident priority:**

| Priority | Travel time `w_time` | Road distance `w_dist` | Spare trucks `w_cap` |
| --- | --- | --- | --- |
| `CRITICAL` | **0.68** | 0.16 | 0.16 |
| `HIGH` | 0.59 | 0.22 | 0.19 |
| `MEDIUM` *(default)* | 0.56 | 0.22 | 0.22 |
| `LOW` | 0.47 | 0.24 | **0.29** |

The more urgent the fire, the more minutes matter compared to everything else.

**Why a min-heap:** scores are put into a binary heap with `heapify` (O(n)), then popped in order (O(log n) each). An index is used as a tie-breaker so two equal scores are always ordered the same way.

**Worked example (MEDIUM priority):**

| Station | Time | Distance | Free trucks | Time term | Dist term | Cap term | **Score** |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 6 min | 4 km | 1 | 0.56 × 6/9 = 0.373 | 0.22 × 4/6 = 0.147 | 0.22 × 0.8 = 0.176 | **0.696** |
| B | 7 min | 5 km | 3 | 0.56 × 7/9 = 0.436 | 0.22 × 5/6 = 0.183 | 0.22 × 0.4 = 0.088 | **0.707** |
| C | 9 min | 6 km | 5 | 0.56 × 9/9 = 0.560 | 0.22 × 6/6 = 0.220 | 0.22 × 0.0 = 0.000 | **0.780** |

Station **A** is selected; B and C are shown as alternatives.

---

### 7.4 The Road Network Graph

**File:** `backend/app/services/road_network_service.py`

Dijkstra and A\* need a graph. FireRoute builds a **modelled street grid** over the area that covers the fire and the candidate stations.

```
  r3c0 ══ r3c1 ── r3c2 ── r3c3 ══ r3c4      ══  arterial road (45 km/h)
   ║       │       │       │       ║        ──  local street  (22 km/h)
  r2c0 ══ r2c1 ── r2c2 ── r2c3 ══ r2c4
   ║       │       │       │       ║        Every 4th row/column is arterial.
  r1c0 ══ r1c1 ── r1c2 ── r1c3 ══ r1c4      Spacing ≈ 0.005° ≈ 550 m.
   ║       │       │       │       ║
  r0c0 ══ r0c1 ══ r0c2 ══ r0c3 ══ r0c4
```

| Setting | Value | Purpose |
| --- | --- | --- |
| Grid spacing | 0.005° (~550 m) | About one or two city blocks |
| Arterial roads | every 4th line, 45 km/h | Makes the *fastest* route differ from the *shortest* |
| Local streets | 22 km/h | Slower roads between arterials |
| Padding | 0.02° around the area | Points near the edge still have roads around them |
| Max grid lines | 250 per side | For long distances the grid is coarsened so it stays fast to build |

**Each edge stores two weights:** its real great-circle length (km) and its travel time (minutes = km ÷ speed × 60). All roads are two-way.

**Snapping:** the fire and each station are attached to their **nearest graph node** (linear scan using Haversine distance). The snap distance is returned in the response (`snappedToRoadKm`) so it is clear how approximate the start point is.

**Caching:** building the grid is the expensive part, so networks are cached in memory by their rounded bounding box (2 decimal places, ~1 km). Nearby searches reuse the same graph. The cache is thread-safe.

> The grid is a model, not surveyed road data. `build_graph()` is the only function that would change to load real OpenStreetMap roads; everything else works off the `Graph` interface. The API reports which network was used in `roadNetwork` (`"modelled-grid"`).

---

### 7.5 Routing Algorithms: Dijkstra and A\*

**Files:** `backend/app/algorithms/` — `graph.py`, `dijkstra.py`, `astar.py`, `route_finder.py`, `route_result.py`, `geo.py`

Both algorithms are written from scratch using only Python's standard library (`heapq`, `math`, `dataclasses`).

#### Dijkstra's algorithm

Always expands the unvisited node with the lowest cost so far. Because all road weights are non-negative, the first time a node is taken off the heap, its cost is final.

```
dijkstra(graph, source, destination, weight):
    best_cost = {source: 0}
    parents   = {}
    settled   = {}
    heap      = [(0, source)]

    while heap not empty:
        cost, node = heappop(heap)
        if node in settled: continue          # lazy deletion of stale entries
        settled.add(node)
        if node == destination: break         # early exit

        for edge in graph.neighbours(node):
            new_cost = cost + edge.weight
            if new_cost < best_cost.get(edge.to, ∞):
                best_cost[edge.to] = new_cost
                parents[edge.to]   = (node, edge)
                heappush(heap, (new_cost, edge.to))

    return reconstruct_path(parents, source, destination)
```

#### A\* algorithm

A\* is Dijkstra plus an estimate of the remaining cost. It orders the heap by:

```
f(n) = g(n) + h(n)
       │       └── heuristic: estimated cost from n to the goal
       └────────── actual cost from the source to n
```

| Minimising | Heuristic `h(n)` | Why it never over-estimates |
| --- | --- | --- |
| Distance | Haversine (straight-line) distance from `n` to the goal | A road can never be shorter than a straight line |
| Travel time | Haversine distance ÷ fastest speed in the graph × 60 | No route can beat the straight line at top speed |

Because the heuristic is **admissible** (never over-estimates) and **consistent** (obeys the triangle inequality), A\* returns **exactly the same optimal route as Dijkstra** but explores fewer nodes, since it heads toward the goal instead of spreading in every direction. The tests check that both give the same answer on every graph.

#### Haversine formula

Used for the A\* heuristic, snapping, shortlisting and live tracking:

```
a = sin²(Δφ/2) + cos φ₁ · cos φ₂ · sin²(Δλ/2)
d = 2R · asin(√a)            R = 6371.0088 km (mean Earth radius)
```

#### Automatic mode

`AUTOMATIC` chooses **A\*** in almost every case. The one exception: when minimising travel time on a graph with no timed edges, no valid time heuristic exists (`h = 0`, which *is* Dijkstra), so Dijkstra runs directly. The response always names the algorithm that **actually** ran, never "Automatic".

#### Comparison

| | Dijkstra | A\* |
| --- | --- | --- |
| Priority queue key | `g(n)` | `g(n) + h(n)` |
| Explores | In all directions | Toward the goal |
| Optimal? | Yes | Yes (admissible heuristic) |
| Time complexity | O((V + E) log V) | O((V + E) log V) worst case, much less in practice |
| Space complexity | O(V + E) | O(V + E) |

On a road network each intersection has only 3–4 exits, so E ≈ O(V) and both behave like **O(V log V)**.

#### Path reconstruction

The `parents` map stores the **exact edge** used to reach each node (not just the previous node). Walking it backwards from the destination gives the path, and both total distance and total travel time are summed from the edges actually used, so the two figures always describe the same physical route.

---

### 7.6 Two-Tier Routing: Graph Search + OSRM

**File:** `backend/app/services/road_routing_service.py`

FireRoute uses two kinds of routing, each for what it does best:

| Tier | Used for | Why |
| --- | --- | --- |
| **Own graph search** (Dijkstra / A\*) | **Choosing** the station | Fast, deterministic, works offline, compares every candidate on the same basis, no outside call per station |
| **OSRM** (Open Source Routing Machine) | **Drawing** the chosen route | Real street geometry, real distance and duration |

After the best station is chosen, **one** OSRM request fetches the real route:

```
GET {ROUTING_BASE_URL}/route/v1/driving/{lng1},{lat1};{lng2},{lat2}
    ?overview=full&geometries=geojson&alternatives=false
```

The response gives a GeoJSON line of real street coordinates, distance (metres) and duration (seconds). These replace the graph estimates for the selected station.

**Fallbacks (the dispatch never fails because a map service is down):**

| Situation | What happens | Map line colour |
| --- | --- | --- |
| OSRM answers | Real street route, `followsRealRoads: true`, `routeSource: "osrm"` | Red |
| OSRM unreachable / disabled | Graph path is drawn, `followsRealRoads: false` | Amber (approximate) |
| Graph reaches no candidate | OSRM **table** service measures all shortlisted stations in one request and ranks them | — |

OSRM calls are rate limited (0.4 s apart by default), cached for 15 minutes and time out after 8 s. Both ends of the drawn line are **anchored** to the exact fire and station coordinates so the line meets the markers.

---

### 7.7 The Map: How Everything Is Shown Clearly

**Files:** `frontend/src/components/map/` — `RouteMap.jsx`, `ViewportStations.jsx`, `FitBounds.jsx`, `markers.js`, `pinArt.js`

The map uses **Leaflet** (via `react-leaflet`) with **OpenStreetMap** tiles. No API key is needed.

#### Markers and legend

| Marker | Look | Meaning |
| --- | --- | --- |
| **Fire location** | Red circle with a flame | Where the emergency is. The route starts here. |
| **Selected** | Firefighter in a red ring, largest pin, always on top | The station sending the truck. During tracking, this pin moves along the route. |
| **Available** | Fire engine in a dark-green ring | A suitable station (alternative or other station in view). |
| **Ruled out** | Grey, faded fire engine | A station that cannot respond. Shown, not hidden, so the dispatcher can see *why* it was skipped. |

Each marker has a **popup** with the station name, address, available / total trucks and status. The fire popup shows the address, coordinates and, during tracking, how far away the truck is.

#### Route line

- Drawn **twice**: a wide white "casing" underneath and a solid coloured line on top. This keeps it readable over busy streets at any zoom.
- **Red** = follows real roads (OSRM). **Amber** = approximate graph path.
- During tracking, the line is **split at the truck**: the driven part becomes grey and dashed, the remaining part stays red.

#### Loading stations for the visible area

The map does not load every station at once. `ViewportStations` asks the backend only for stations inside the current view:

```
GET /api/v1/fire-stations/map?minLatitude=…&maxLatitude=…&minLongitude=…&maxLongitude=…&limit=250
```

- Reloads **350 ms after** the map stops moving (debounced, so a drag is one request, not fifty).
- Each request has an id; a slow, older reply is ignored if a newer one was sent.
- At most **250** markers. If more are in view, the legend says "*N in view, showing 250 — zoom in for the rest*" instead of silently showing a partial map.

#### Auto-fit and zoom

- `FitBounds` re-fits the map whenever a new route is found, so the fire, the station and the whole route are visible (40 px padding, max zoom 16).
- If the points span more than **2°**, it centres instead of zooming out to the whole country.
- Zoom is tuned for smoothness: `zoomSnap 0.25`, `zoomDelta 0.5`, `wheelPxPerZoomLevel 240`, so a trackpad gesture glides instead of jumping a whole level.
- Default view: Delhi (28.6139, 77.2090), zoom 12.

---

### 7.8 Live Tracking of the Fire Truck

**File:** `frontend/src/context/TrackingContext.jsx`

After a route is found, the dispatcher clicks **Start live tracking** and the selected station's truck drives along the route to the fire.

> **Important:** the truck's movement is a **simulation** along the real route. There is no GPS unit on the fire truck in this project. The dispatcher's own device location says nothing about where the truck is, so it is not used for this. Connecting a real vehicle GPS feed is listed under [Future Work](#18-limitations-and-future-work).

#### Trip states

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> EN_ROUTE: Start live tracking
    EN_ROUTE --> ARRIVED: progress = 100%
    EN_ROUTE --> IDLE: Stop / new search
    ARRIVED --> IDLE: Stop / new search
```

#### How the position is calculated

1. **Reverse the route.** The backend returns the route from the fire to the station; the truck drives it the other way.
2. **Measure it.** For every point on the line, compute the cumulative distance from the start using Haversine. This gives an array like `[0, 0.12, 0.31, …, 4.68]` km.
3. **Time the playback.** The drive plays faster than real life so it can be watched:
   ```
   duration = clamp(ETA_minutes × 4 s, 15 s, 60 s)
   ```
4. **Tick every 100 ms** (10 updates per second — smooth without re-drawing the map every frame):
   ```
   progress = (now − startedAt) / duration           // 0 → 1
   target   = progress × total_length_km
   ```
5. **Find the segment** where `cumulative[i-1] ≤ target ≤ cumulative[i]` and **linearly interpolate** between its two points:
   ```
   t        = (target − cumulative[i-1]) / (cumulative[i] − cumulative[i-1])
   position = point[i-1] + (point[i] − point[i-1]) × t
   ```
6. **Split the line** at the truck into `driven` (grey) and `remaining` (red).
7. **Report real-world figures:**
   ```
   remainingKm      = distance      × (1 − progress)
   remainingMinutes = estimatedTime × (1 − progress)
   ```

A new search automatically stops any trip in progress, so the map never shows a truck driving an old route.

#### Live Emergency Status panel

Shows, in one place: dispatch status (Awaiting location → Ready → Searching → Route found / No fire station / Failed), fire truck number, driver, contact, fire location, remaining distance and ETA, a progress bar, and backend/database health.

---

### 7.9 Fire Station Details and Availability

**Files:** `frontend/src/components/stations/` — `StationPanel.jsx`, `StationCard.jsx`, `StationFilters.jsx`, `TruckMeter.jsx`; `backend/app/api/v1/fire_stations.py`

The **Fire Station Availability** panel lists every station.

| Element | What it shows |
| --- | --- |
| Station card | Name, address, city/state, phone, status badge, available vs. total trucks (meter) |
| Suitability | "Suitable" or the list of reasons it is not |
| Search | Matches words in **any order** ("lucknow station" finds "A M S Fire Station, Lucknow") |
| Filters | Suitability (any / suitable / not suitable), status (Active / All trucks out / Inactive), "Free fire truck" toggle. Filters combine with AND. |
| Pagination | Page through large lists |
| Quick edit | Change available trucks or open/closed status |

Filtering runs in the browser because the panel already holds all stations, so search-as-you-type is instant. Suitability itself is **always computed by the backend** and only read by the frontend.

Quick edits call:

```
PATCH /api/v1/fire-stations/{id}/availability
{ "availableTrucks": 2, "status": "ACTIVE" }
```

Only changed fields are sent. Live capacity lives in its own table, so re-loading station data never overwrites a truck count someone just edited.

#### Bundled station data

| File | Area | Stations |
| --- | --- | --- |
| `fire_stations_delhi.json` | Delhi | 29 |
| `fire_stations_gurugram.json` | Gurugram | 7 |
| `fire_stations_uttar_pradesh.json` | Uttar Pradesh | 26 |
| **Total** | | **62** |

Each record follows a GeoJSON-style shape (**longitude first**):

```json
{
  "name": "Hari Nagar Fire Station",
  "address": "Shaheed Mangal Pandey Marg, Near DDU Hospital, Hari Nagar, New Delhi, Delhi 110064",
  "district": "West",
  "city": "Delhi",
  "state": "Delhi",
  "location": { "type": "Point", "coordinates": [77.1101618, 28.6223831] },
  "phone": "+91 11 2514 1433",
  "status": "ACTIVE",
  "totalFireTrucks": 3,
  "availableFireTrucks": 2,
  "operatingHours": "24x7",
  "rating": 4.6,
  "reviewCount": 11
}
```

On first start (with `SEED_SAMPLE_DATA=true`) every `fire_stations_*.json` file is loaded into an **empty** database. Seeding never runs again once data exists, so edits are not lost. The 6-digit PIN code is extracted from the address; an unknown status is treated as `INACTIVE` so it can never make a station dispatchable by mistake. To add a new area, drop in another `fire_stations_<area>.json` file in the same format.

---

### 7.10 Crew Assignment

**File:** `frontend/src/utils/crew.js`

Each successful dispatch is given the next fire truck number (`FireTruck 1`, `FireTruck 2`, …) and a driver name and contact number. These are **demo values** picked at random from a fixed list, because the project has no driver roster yet. The phone numbers are invented and are not real contacts.

---

## 8. Data Structures Used

| Data structure | Where | Why it was chosen |
| --- | --- | --- |
| **Adjacency list** (`dict[node_id, list[Edge]]`) | `Graph` | Road networks are sparse (3–4 exits per junction). A matrix would be almost all empty. A traversal only ever asks for one node's neighbours. |
| **Binary min-heap** (`heapq`) | Dijkstra, A\*, station ranking | O(log n) push/pop of the cheapest item. `heapify` builds the ranking heap in O(n). |
| **Hash map** `best_cost` | Dijkstra, A\* | O(1) lookup of the best known cost to each node. |
| **Hash map** `parents` (node → (prev, edge)) | Dijkstra, A\* | Rebuild the path afterwards; storing the edge handles parallel roads correctly. |
| **Hash set** `settled` | Dijkstra, A\* | O(1) check for "already finalised"; enables lazy deletion. |
| **Frozen dataclasses** (`Node`, `Edge`, `RouteResult`) | `algorithms/` | Immutable values with validation (no negative distances, valid lat/lng). |
| **Enums** (`StrEnum`) | `models/enums.py` | Station status, priority, algorithm, unmet requirements; stored as readable strings. |
| **TTL cache** (dict + expiry + lock) | Geocoding, OSRM | Avoid repeat calls to rate-limited services; thread-safe. |
| **Network cache** (dict keyed by rounded bounding box) | `RoadNetworkCache` | Build each grid once and share it across requests. |
| **Prefix-sum array** (cumulative distances) | `TrackingContext` | Turn "x % of the way" into a position quickly. |
| **Bounding box** (min/max lat/lng) | Repository, selection service, map | A rectangle filter that an index can serve, before the exact distance check. |

---

## 9. Database Design and ER Diagram

The ORM is **SQLAlchemy 2.0**. The same models work on **SQLite**, **MySQL** and **PostgreSQL**; only `DATABASE_URL` changes.

A station's data is split into **three tables** because each changes for a different reason:

- **`fire_stations`** — fixed facts (name, address, coordinates, phone). Loaded from data files.
- **`station_capacity`** — live truck counts and status, edited from the app. Kept separate so reloading the fixed facts cannot wipe a truck count set five minutes ago.
- **`station_ratings`** — one row per rating source, so every rating carries where it came from.

### 9.1 ER diagram

```mermaid
erDiagram
    FIRE_STATIONS ||--|| STATION_CAPACITY : "has live capacity"
    FIRE_STATIONS ||--o{ STATION_RATINGS : "is rated by"

    FIRE_STATIONS {
        int station_id PK
        string station_name
        string station_type "GOVERNMENT | AIRPORT | INDUSTRIAL | MILITARY | PRIVATE | UNKNOWN"
        string address
        string city
        string district
        string state
        string pincode
        float latitude
        float longitude
        string phone
        string website
        string data_source "UK with source_reference"
        string source_reference
        datetime last_updated
        datetime created_at
        datetime updated_at
    }

    STATION_CAPACITY {
        int id PK
        int station_id FK "UNIQUE, ON DELETE CASCADE"
        bool accepts_dispatch
        int total_trucks
        int available_trucks
        string station_status "ACTIVE | FULL | INACTIVE"
        datetime created_at
        datetime updated_at
    }

    STATION_RATINGS {
        int rating_id PK
        int station_id FK "ON DELETE CASCADE"
        float rating "0 to 5"
        int review_count
        string rating_source "MANUAL | GOVERNMENT_SURVEY | INTERNAL | PARTNER_API"
        datetime last_updated
        datetime created_at
        datetime updated_at
    }
```

### 9.2 Relationships

| Relationship | Type | Detail |
| --- | --- | --- |
| `fire_stations` → `station_capacity` | **One-to-one** | `station_id` is `UNIQUE`. Loaded eagerly with a join. Deleting a station deletes its capacity. |
| `fire_stations` → `station_ratings` | **One-to-many** | At most one rating per source (`UNIQUE(station_id, rating_source)`). When several exist, the best-quality source wins (Government survey > Partner API > Internal > Manual) rather than averaging. |

### 9.3 Indexes

| Table | Index | Used for |
| --- | --- | --- |
| `fire_stations` | `(latitude, longitude)`, `latitude`, `longitude` | Bounding-box geographic search |
| `fire_stations` | `state`, `city`, `district`, `(state, district, city)`, `pincode` | Administrative filters |
| `fire_stations` | `UNIQUE(data_source, source_reference)` | Prevent duplicate rows on reload |
| `station_capacity` | `station_status`, `accepts_dispatch`, `available_trucks` | Suitability filters |
| `station_capacity` | `(accepts_dispatch, station_status, available_trucks)` | The exact "dispatchable" query |
| `station_ratings` | `rating`, `station_id` | Minimum-rating filter |

### 9.4 Geographic search inside the database

`GET /fire-stations/nearby` runs a two-stage filter **in SQL**, so filtering, sorting and paging all happen in the database:

1. **Bounding box** on the indexed `latitude`/`longitude` columns — discards almost everything quickly.
2. **Exact great-circle distance** (spherical law of cosines, clamped to [−1, 1] to avoid `acos` errors) — trims the corners of the box.

Results are ordered by distance, then id (so paging is stable), and the total count is exact.

---

## 10. APIs

### 10.1 FireRoute REST API

Base path: **`/api/v1`**. Interactive docs: **`http://localhost:8080/docs`** (Swagger) and **`/redoc`**.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/route/find` | Find the best station for a fire and the route to it |
| `GET` | `/fire-stations` | List all stations with suitability (`status`, `suitable_only` filters) |
| `POST` | `/fire-stations` | Register a station |
| `GET` | `/fire-stations/{id}` | Get one station |
| `PUT` | `/fire-stations/{id}` | Replace a station |
| `PATCH` | `/fire-stations/{id}/availability` | Update available trucks or status |
| `GET` | `/fire-stations/nearby` | Stations within a radius (paged, rating/region filters) |
| `GET` | `/fire-stations/map` | Station markers inside a map viewport |
| `GET` | `/location/geocode` | Address → coordinates |
| `GET` | `/location/suggest` | Address autocomplete |
| `GET` | `/location/reverse` | Coordinates → address |
| `GET` | `/health` | Service and database status |
| `GET` | `/health/ping` | Liveness probe |

Every response uses the same envelope:

```json
{ "success": true, "message": "Route found to Fire Station Prasad Nagar", "data": { ... } }
```

#### Example: find a route

```bash
curl -X POST http://localhost:8080/api/v1/route/find \
  -H 'Content-Type: application/json' \
  -d '{
        "sourceLatitude": 28.6315,
        "sourceLongitude": 77.2167,
        "algorithm": "AUTOMATIC",
        "priority": "CRITICAL",
        "optimiseFor": "travel_time"
      }'
```

| Request field | Type | Default | Values |
| --- | --- | --- | --- |
| `sourceLatitude` | number | required | −90 to 90 |
| `sourceLongitude` | number | required | −180 to 180 |
| `algorithm` | string | `AUTOMATIC` | `AUTOMATIC`, `DIJKSTRA`, `A_STAR` |
| `priority` | string | `MEDIUM` weights | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW` |
| `optimiseFor` | string | `travel_time` | `travel_time`, `distance` |
| `radiusKm` | number | 25 | up to 200 |
| `maxAlternatives` | integer | 5 | 0 to 20 |

Main response fields (`data`):

| Field | Meaning |
| --- | --- |
| `selectedStation` | The chosen station |
| `distance`, `estimatedTime` | Road distance (km) and ETA (minutes) |
| `algorithm` | Algorithm that actually ran, e.g. `"A*"` |
| `routeCoordinates` | `[[lat, lng], …]` ready to draw |
| `routeSource`, `followsRealRoads` | `osrm` / `modelled-grid`, and whether the line follows real streets |
| `alternativeStations` | Next-best stations with their distance, ETA and score |
| `rejectedStations` | Ruled-out stations and their reasons |
| `incidentLocation.snappedToRoadKm` | How far the fire is from the nearest graph road |
| `considered`, `searchRadiusKm`, `candidateCount`, `rejectedCount` | Search statistics |

### 10.2 External APIs used, by feature

| Feature | External service | Endpoint | API key? |
| --- | --- | --- | --- |
| Address search / autocomplete | **Nominatim** (OpenStreetMap) | `/search?format=jsonv2` | No |
| Address → coordinates | **Nominatim** | `/search?limit=1` | No |
| Current location → address | **Nominatim** | `/reverse?zoom=18` | No |
| Device location | **Browser Geolocation API** | `navigator.geolocation.getCurrentPosition` | No (needs user permission) |
| Real route geometry | **OSRM** | `/route/v1/driving` | No (public demo server) |
| Measure many stations at once (fallback) | **OSRM** | `/table/v1/driving` | No |
| Map tiles | **OpenStreetMap** | `tile.openstreetmap.org/{z}/{x}/{y}.png` | No |
| Clock, date, day | **Browser `Date`** | — | No |
| Station choice and ranking | **None** — own Dijkstra / A\* | — | — |

The whole project runs **without any paid API key**. The geocoding and routing providers are behind abstract interfaces (`GeocodingProvider`, `RoadRouteProvider`), so switching to Google or Mapbox means adding one class and changing one setting.

---

## 11. Technology Stack

| Part | Technology | Version |
| --- | --- | --- |
| Frontend framework | React | 18 |
| Build tool | Vite | 6 |
| Styling | Tailwind CSS | 3 |
| Routing (pages) | React Router | 6 |
| HTTP client | Axios | 1.7 |
| Maps | Leaflet + react-leaflet | 1.9 / 4.2 |
| Fonts | Inter, JetBrains Mono (Fontsource) | — |
| Backend framework | FastAPI | 0.141 |
| ASGI server | Uvicorn | 0.52 |
| Validation / settings | Pydantic, pydantic-settings | 2.13 / 2.15 |
| ORM | SQLAlchemy | 2.0 |
| Database | SQLite (no setup), MySQL (PyMySQL), PostgreSQL (psycopg2) | — |
| Outbound HTTP | httpx | 0.28 |
| Algorithms | Python standard library only | Python 3.12+ |
| Testing / lint | pytest, ruff, ESLint | — |

---

## 12. Project Structure

```
FireRoute/
├── backend/                         FastAPI service
│   ├── app/
│   │   ├── algorithms/              Pure Python, standard library only
│   │   │   ├── graph.py             Node, Edge, Graph (adjacency list)
│   │   │   ├── dijkstra.py          Dijkstra's algorithm
│   │   │   ├── astar.py             A* and its heuristic
│   │   │   ├── route_finder.py      Automatic / Dijkstra / A* selection
│   │   │   ├── route_result.py      Result object and path reconstruction
│   │   │   └── geo.py               Haversine distance
│   │   ├── api/v1/                  HTTP endpoints
│   │   │   ├── route.py             POST /route/find
│   │   │   ├── fire_stations.py     Station CRUD and availability
│   │   │   ├── station_nearby.py    Radius search
│   │   │   ├── station_map.py       Viewport markers
│   │   │   ├── location.py          Geocode, suggest, reverse
│   │   │   └── health.py            Health checks
│   │   ├── core/settings.py         All configuration (from .env)
│   │   ├── db/
│   │   │   ├── database.py          Engine and sessions
│   │   │   ├── seed.py              Loads bundled station data
│   │   │   └── data/fire_stations/  Station JSON files
│   │   ├── exceptions/              API errors and handlers
│   │   ├── models/                  SQLAlchemy tables and enums
│   │   ├── repositories/            Database queries
│   │   ├── schemas/                 Pydantic request/response models
│   │   ├── services/
│   │   │   ├── station_selection_service.py   Filter, route, rank
│   │   │   ├── road_network_service.py        Grid graph, snapping, cache
│   │   │   ├── road_routing_service.py        OSRM
│   │   │   ├── geocoding_service.py           Nominatim
│   │   │   ├── fire_station_service.py        Station CRUD
│   │   │   ├── rating_service.py              Ratings
│   │   │   └── health_service.py              Health checks
│   │   └── main.py                  App factory and entry point
│   ├── tests/
│   │   ├── unit/                    Algorithms, models, schemas, selection
│   │   ├── api/                     Endpoint tests
│   │   └── data/                    Fixed test stations
│   ├── pyproject.toml               pytest and ruff config
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/                        React app
│   ├── src/
│   │   ├── api/                     Backend calls (axios)
│   │   ├── components/
│   │   │   ├── common/              Icons, pagination, loading/empty states
│   │   │   ├── dispatch/            Control panel, live status, results
│   │   │   ├── layout/              Header, clock, footer
│   │   │   ├── location/            Location controls
│   │   │   ├── map/                 Map, markers, viewport loading
│   │   │   └── stations/            Station panel, cards, filters
│   │   ├── config/env.js            Environment variables
│   │   ├── constants/               Algorithm options
│   │   ├── context/                 Location, Route, Tracking state
│   │   ├── hooks/                   Geolocation, suggestions, data fetching
│   │   ├── pages/                   DispatchPage, NotFoundPage
│   │   └── utils/                   Coordinates, formatting, crew
│   ├── vite.config.js               Dev server and /api proxy
│   ├── vercel.json                  SPA rewrites for deployment
│   └── package.json
└── docs/screenshots/                Images used in this README
```

---

## 13. Installation and Setup

### 13.1 Prerequisites

| Tool | Version | Check with |
| --- | --- | --- |
| Python | 3.12 or newer | `python3 --version` |
| Node.js | 18 or newer | `node --version` |
| npm | comes with Node | `npm --version` |
| Git | any | `git --version` |
| MySQL or PostgreSQL | *optional* — SQLite works with no install | — |

### 13.2 Clone the repository

```bash
git clone https://github.com/Karan-Roshan/FireRoute.git
cd FireRoute
```

### 13.3 Backend setup

```bash
cd backend

# 1. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2. Install dependencies (includes test and lint tools)
pip install -r requirements-dev.txt

# 3. Create your environment file
cp .env.example .env               # Windows: copy .env.example .env
```

#### Choose a database

Open `backend/.env` and set `DATABASE_URL` to **one** of these:

```ini
# Option A — SQLite (easiest, no database server needed)
DATABASE_URL=sqlite:///./fireroute.db

# Option B — MySQL (create the database first: CREATE DATABASE fireroute;)
DATABASE_URL=mysql+pymysql://root:your_password@localhost:3306/fireroute

# Option C — PostgreSQL
DATABASE_URL=postgresql://user:password@localhost:5432/fireroute
```

> The example file uses MySQL. **If you do not have MySQL running, switch to the SQLite line**, or the server will fail to start.

Make sure these are set (they are by default in `.env.example`):

```ini
DB_CREATE_TABLES=true     # create tables on first start
SEED_SAMPLE_DATA=true     # load the 62 bundled stations into an empty database
```

#### Start the backend

```bash
uvicorn app.main:app --reload --port 8080
```

You should see `Seeded 62 fire stations` the first time. Check it is working:

- API docs: <http://localhost:8080/docs>
- Health: <http://localhost:8080/api/v1/health>

### 13.4 Frontend setup

Open a **second terminal**:

```bash
cd frontend

# 1. Install dependencies
npm install

# 2. Create your environment file
cp .env.example .env

# 3. Start the dev server
npm run dev
```

Open <http://localhost:5173>.

> In development you can leave `VITE_API_BASE_URL` empty in `frontend/.env`; Vite then forwards every `/api` request to `http://localhost:8080`, which avoids CORS issues.

### 13.5 Try it

1. Type **"Connaught Place"** in the location box and pick a suggestion (or click the location button to use your device location).
2. Leave the algorithm on **Automatic** and choose a priority.
3. Click **Find Best Route**.
4. See the selected station, the red route, distance, ETA and alternatives.
5. Click **Start live tracking** and watch the truck drive to the fire.
6. Scroll down to **Fire Station Availability**, set a station's available trucks to 0, and search again — it now appears under ruled-out stations.

### 13.6 Production build

```bash
cd frontend
npm run build        # outputs to frontend/dist
npm run preview      # serve the build locally
```

### 13.7 Troubleshooting

| Problem | Fix |
| --- | --- |
| Backend fails with a MySQL connection error | Use `DATABASE_URL=sqlite:///./fireroute.db`, or start MySQL and create the `fireroute` database. |
| "Network Error" in the browser | Make sure the backend is running on port 8080. Check `CORS_ALLOWED_ORIGINS` if you changed ports. |
| No stations on the map | Check `SEED_SAMPLE_DATA=true` and that the database was empty on first start. Delete `fireroute.db` to reseed. |
| "Use my location" does nothing | Allow location permission in the browser. Geolocation needs `https://` or `localhost`. |
| Route line is amber, not red | OSRM could not be reached. The route is the approximate graph path. Check your internet connection or `ROUTING_ENABLED`. |
| Address suggestions are slow | Nominatim allows one request per second; this is expected. Results are cached afterwards. |

---

## 14. Configuration Reference

### Backend (`backend/.env`)

| Variable | Default | Description |
| --- | --- | --- |
| `ENVIRONMENT` | `dev` | `dev`, `test` or `prod` |
| `SERVER_HOST` / `SERVER_PORT` | `0.0.0.0` / `8080` | Where the API listens |
| `DATABASE_URL` | MySQL URL | SQLAlchemy URL (SQLite, MySQL or PostgreSQL) |
| `DB_POOL_SIZE` | `10` | Connection pool size (not used by SQLite) |
| `DB_ECHO` | `false` | Log every SQL statement |
| `DB_CREATE_TABLES` | `true` | Create missing tables on startup |
| `SEED_SAMPLE_DATA` | `true` | Load bundled stations into an empty database |
| `GEOCODING_BASE_URL` | Nominatim | Geocoding server |
| `GEOCODING_USER_AGENT` | `FireRoute/0.1` | Required by Nominatim; add a contact before deploying |
| `GEOCODING_TIMEOUT_SECONDS` | `8` | Request timeout |
| `GEOCODING_CACHE_TTL_SECONDS` | `3600` | Cache lifetime |
| `GEOCODING_MIN_INTERVAL_SECONDS` | `1.0` | Minimum gap between calls |
| `GEOCODING_COUNTRY_CODES` | *(empty)* | Limit results, e.g. `in` for India |
| `ROUTING_ENABLED` | `true` | Use OSRM for the drawn route |
| `ROUTING_BASE_URL` | OSRM demo server | Routing server |
| `ROUTING_PROFILE` | `driving` | OSRM profile |
| `ROUTING_TIMEOUT_SECONDS` | `8` | Request timeout |
| `ROUTING_CACHE_TTL_SECONDS` | `900` | Cache lifetime |
| `ROUTING_MIN_INTERVAL_SECONDS` | `0.4` | Minimum gap between calls |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173,http://localhost:3000` | Allowed frontend origins (any localhost port is also allowed outside production) |

### Frontend (`frontend/.env`)

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8080` | Backend URL. Leave empty to use the Vite proxy. |
| `VITE_API_PREFIX` | `/api/v1` | API path prefix |
| `VITE_API_TIMEOUT` | `10000` | Request timeout (ms) |

> Only variables starting with `VITE_` reach the browser. Never put a secret in the frontend `.env`.

---

## 15. Testing and Code Quality

The backend has **291 tests** covering the algorithms, graph, models, schemas, station selection, seeding, repositories and every API endpoint.

```bash
# Backend
cd backend
pytest                    # run all tests
pytest tests/unit         # only unit tests
ruff check app tests      # lint
ruff format app tests     # format

# Frontend
cd frontend
npm run lint              # ESLint
npm run build             # make sure it compiles
```

| Test area | What is checked |
| --- | --- |
| `test_dijkstra.py`, `test_astar.py` | Correct shortest paths, unreachable nodes, unknown nodes, A\* matches Dijkstra |
| `test_graph.py` | Graph building, validation, and that `algorithms/` imports no framework |
| `test_station_selection.py` | Filtering, radius escalation, scoring, priority weights |
| `test_route_api.py` | Full dispatch flow and every error code |
| `test_location_api.py` | Geocode, suggest, reverse |
| `test_road_routing.py` | OSRM success and fallback |
| `test_repositories.py` | Bounding-box and radius queries |

---

## 16. Error Handling

Every error returns the same JSON shape with a stable `code`, so the frontend can react to the code rather than the message:

```json
{
  "success": false,
  "message": "All 6 stations in range were ruled out - no free available truck.",
  "code": "NO_SUITABLE_STATION",
  "details": { "rejected": [ ... ], "considered": 6 }
}
```

| Situation | HTTP status | Code |
| --- | --- | --- |
| Coordinates out of range / bad input | 422 | `VALIDATION_FAILED` |
| Unknown algorithm | 400 | `UNKNOWN_ALGORITHM` |
| Unknown optimisation target | 400 | `UNKNOWN_OPTIMISATION` |
| Address not found | 404 | `ADDRESS_NOT_FOUND` |
| No stations on file | 404 | `NO_STATIONS_IN_RANGE` |
| Every station unsuitable | 409 | `NO_SUITABLE_STATION` |
| Suitable stations, but none reachable by road | 409 | `NO_REACHABLE_STATION` |
| Geocoding provider down | 503 | `SERVICE_UNAVAILABLE` |
| Anything unexpected | 500 | `INTERNAL_ERROR` |

Failures in map services never fail a dispatch: if OSRM is down, the graph route is drawn instead; if the viewport marker request fails, the route and its stations stay on the map.

---

## 17. Deployment Notes

| Part | Suggested host | Notes |
| --- | --- | --- |
| Frontend | Vercel / Netlify | `vercel.json` already rewrites all paths to `index.html`. Set `VITE_API_BASE_URL` to the backend URL. |
| Backend | Render / Railway / Fly.io | Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set `ENVIRONMENT=prod`. |
| Database | Managed PostgreSQL | Paste the provided `postgresql://` URL into `DATABASE_URL`; no code change needed. |

Before deploying:
- Set `CORS_ALLOWED_ORIGINS` to your frontend's exact URL.
- Put a real contact in `GEOCODING_USER_AGENT` (Nominatim policy).
- For real traffic, run your own OSRM and Nominatim instances; the public servers are for light use only.

---

## 18. Limitations and Future Work

### Current limitations

| Limitation | Detail |
| --- | --- |
| Modelled road grid | Station ranking uses a generated grid, not surveyed roads. The drawn route and the selected station's ETA come from OSRM (real roads); alternatives use grid estimates. |
| Simulated truck tracking | The truck moves along the route by simulation, faster than real time. There is no vehicle GPS feed. |
| Demo crew data | Driver names and phone numbers are randomly picked sample values. |
| No live traffic | Travel times assume typical speeds, not current traffic. |
| No login | Anyone with access to the app can edit station availability. |
| Public map services | Nominatim and OSRM demo servers have usage limits. |

### Future work

- Load **real OpenStreetMap road data** into the graph (only `build_graph()` needs to change).
- **Real-time truck GPS** over WebSockets (`VITE_WS_URL` is already reserved).
- **Live traffic** data to adjust edge travel times.
- **Authentication and roles** (JWT settings are reserved in `.env.example`).
- Automatically **decrease available trucks** on dispatch and restore them on return.
- A real **crew roster** with shift timings.
- Use equipment data already in the source files (ladder truck, hazmat unit, water capacity) to match stations to fire type.
- Dispatch **history and analytics** (response times per area).
- Database **migrations** with Alembic.
- A mobile view for crews on the move.

---

## 19. Attribution

- Map data and tiles © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL).
- Routing by [OSRM](http://project-osrm.org/).
- Geocoding by [Nominatim](https://nominatim.org/).
- Icons derived from [Font Awesome Free](https://fontawesome.com/) (CC BY 4.0).
