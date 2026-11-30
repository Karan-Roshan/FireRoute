# FireRoute

A fire dispatch console. Mark where the fire is, and FireRoute picks the best fire
station to respond — open, with a truck free, and quickest to reach — then draws the
road route and plays the truck's drive from the station to the fire.

The shortest-path search is written from scratch: **Dijkstra** and **A\*** run over a
road graph, and the dispatcher can choose either, or let the system pick (**Automatic**).

![Dispatch console with a fire location set, the routing algorithm on Automatic, and the map of Delhi](docs/screenshots/01-dispatch-console.png)

## Contents

1. [Features](#features)
2. [Screenshots](#screenshots)
3. [How it works](#how-it-works)
4. [Project structure](#project-structure)
5. [Running it](#running-it)
6. [API](#api)
7. [Fire station data](#fire-station-data)
8. [Technology](#technology)
9. [Attribution](#attribution)

## Features

- **Incident location** by address search, typed coordinates, or the device's location.
- **Best station** chosen from every open station with a free truck, ranked by travel
  time, road distance and spare trucks. Priority shifts the balance.
- **Routing algorithm** of your choice: Dijkstra, A\*, or Automatic (A\* whenever its
  heuristic applies). The result always names the algorithm that actually ran.
- **Real road route** drawn on the map, with distance and ETA.
- **Live tracking**: the selected station's truck drives along the route to the fire,
  with remaining distance, ETA and progress. Each dispatch gets a fire truck number and
  a crew (driver and contact).
- **Alternatives**: the next-best stations, and every station that was ruled out with
  the reason.
- **Station availability**: all stations with their truck counts, filters and search,
  and quick edits to available trucks or open/closed status.

## Screenshots

**The truck on its way.** The route runs from the station to the fire; the part already
driven turns grey.

![Map showing the route from Fire Station Prasad Nagar to the fire at Connaught Place, with the truck part way along it](docs/screenshots/02-truck-en-route.png)

**Arrived.** Live status shows the truck on scene; the result shows distance, ETA and the
algorithm used.

![Live Emergency Status showing FireTruck 1 on scene, next to the Route Result card with 4.68 km, 5.8 minutes and A*](docs/screenshots/03-route-result.png)

**Station availability.** Every station with its truck count and status.

![Fire Station Availability panel with six station cards showing available and total fire trucks](docs/screenshots/04-station-availability.png)

## How it works

### Choosing the station

One request to `POST /api/v1/route/find` runs the whole selection:

1. **Search** for stations within 25 km of the fire, widening the radius if none qualify.
2. **Filter**: a station is suitable only if it is open (`ACTIVE`), taking dispatches, and
   has at least one truck available. Every rejected station keeps its reasons.
3. **Route** from the fire to each suitable station with the chosen algorithm.
4. **Rank** by a weighted score (lower is better):

   | Priority | Travel time | Road distance | Spare trucks |
   | --- | --- | --- | --- |
   | `CRITICAL` | 0.68 | 0.16 | 0.16 |
   | `HIGH` | 0.59 | 0.22 | 0.19 |
   | `MEDIUM` (default) | 0.56 | 0.22 | 0.22 |
   | `LOW` | 0.47 | 0.24 | 0.29 |

   Each term is normalised against the other candidates, so the score compares the
   options available right now rather than absolute units.

### Two-tier routing

| | Used for | Why |
| --- | --- | --- |
| **Own graph search** (Dijkstra / A\*) | Choosing the station | Fast, deterministic, works offline, the same basis for every candidate |
| **OSRM** | Drawing the chosen route | Real street geometry, distance and duration |

If OSRM is unreachable, the graph path is drawn instead and the response says so in
`routeSource`.

### Dijkstra and A\*

Both run on a directed graph whose edges carry distance and travel time, and both can
minimise either.

- **Dijkstra** uses a binary heap with lazy deletion. Complexity **O((V + E) log V)**.
- **A\*** adds a heuristic `h(n)`: the straight-line (Haversine) distance to the goal, or
  that distance at the network's top speed when minimising time. It never
  over-estimates, so A\* returns the same optimal route as Dijkstra while settling fewer
  nodes.
- **Automatic** picks A\*, except when minimising time on a graph with no timed edges.
  There the heuristic would be zero, which is Dijkstra anyway, so Dijkstra runs directly.

### Live tracking

The route is followed in reverse, from the station to the fire, and played faster than
real time (about four seconds per minute of real ETA, between 15 and 60 seconds).
Remaining distance and ETA are reported in real-world terms.

## Project structure

```
FireRoute/
├── backend/                     FastAPI service
│   ├── app/
│   │   ├── algorithms/          Graph, Dijkstra, A*, route finder (no libraries)
│   │   ├── api/v1/              HTTP endpoints
│   │   ├── core/                Settings
│   │   ├── db/                  Database engine, seeding, bundled station data
│   │   │   └── data/fire_stations/
│   │   ├── exceptions/          API errors and their handlers
│   │   ├── models/              Database tables (SQLAlchemy)
│   │   ├── repositories/        Database queries
│   │   ├── schemas/             Request and response shapes (Pydantic)
│   │   ├── services/            Station selection, road network, routing, geocoding
│   │   └── main.py              Application entry point
│   ├── tests/
│   │   ├── unit/                Algorithms, models, schemas, selection
│   │   ├── api/                 Endpoint tests
│   │   └── data/                Fixed test stations
│   ├── pyproject.toml           Tooling: pytest and ruff
│   └── requirements*.txt
├── frontend/                    React app
│   ├── src/
│   │   ├── api/                 Backend calls
│   │   ├── components/          UI, grouped by area
│   │   │   ├── common/  dispatch/  layout/  location/  map/  stations/
│   │   ├── constants/           Routing algorithm options
│   │   ├── context/             Shared state: location, route, tracking
│   │   ├── hooks/               Data fetching and device helpers
│   │   ├── pages/               DispatchPage, NotFoundPage
│   │   └── utils/               Coordinates, formatting, crew
│   └── package.json
└── docs/screenshots/
```

**Layering rule (backend):** `api` → `services` → `repositories` → `models`. Endpoints
stay thin, decisions live in services, and only repositories touch the database. The
algorithms know nothing about the database or HTTP.

## Running it

### Prerequisites

- Python 3.12 or newer
- Node.js 18 or newer

### Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # SQLite works out of the box; see the file for MySQL / PostgreSQL
uvicorn app.main:app --reload --port 8080
```

API docs: `http://localhost:8080/docs`

With `SEED_SAMPLE_DATA=true` in `.env`, the bundled fire stations load into an empty
database on first start.

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Open `http://localhost:5173`. In development, Vite forwards `/api` to the backend.

### Checks

```bash
# backend
cd backend
pytest                  # tests
ruff check app tests    # lint
ruff format app tests   # format

# frontend
cd frontend
npm run lint
npm run build
```

## API

All endpoints are under `/api/v1`.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/route/find` | Find the best station for a fire and the route to it |
| `GET` | `/fire-stations` | List stations with their suitability |
| `POST` | `/fire-stations` | Register a station |
| `GET` | `/fire-stations/{id}` | Get one station |
| `PUT` | `/fire-stations/{id}` | Replace a station |
| `PATCH` | `/fire-stations/{id}/availability` | Update available trucks or status |
| `GET` | `/fire-stations/nearby` | Stations near a point |
| `GET` | `/fire-stations/map` | Station markers inside a map viewport |
| `GET` | `/location/geocode` | Address to coordinates |
| `GET` | `/location/suggest` | Address autocomplete |
| `GET` | `/location/reverse` | Coordinates to address |
| `GET` | `/health` | Service and database status |
| `GET` | `/health/ping` | Liveness probe |

Example:

```bash
curl -X POST http://localhost:8080/api/v1/route/find \
  -H 'Content-Type: application/json' \
  -d '{"sourceLatitude": 28.6315, "sourceLongitude": 77.2167, "algorithm": "AUTOMATIC"}'
```

`algorithm` is `AUTOMATIC` (default), `DIJKSTRA` or `A_STAR`; `priority` is `CRITICAL`,
`HIGH`, `MEDIUM` or `LOW`.

## Fire station data

Stations live in `backend/app/db/data/fire_stations/`, one JSON file per area:

| File | Stations |
| --- | --- |
| `fire_stations_delhi.json` | 29 |
| `fire_stations_gurugram.json` | 7 |
| `fire_stations_uttar_pradesh.json` | 26 |

Each station has 3 fire trucks in total; availability is set per station. To add an
area, drop in another `fire_stations_<area>.json` in the same format. Every file in the
folder is loaded into an empty database.

## Technology

| Part | Technology |
| --- | --- |
| Frontend | React 18, Tailwind CSS 3, Vite |
| Maps | Leaflet with OpenStreetMap tiles |
| Backend | Python, FastAPI, Pydantic |
| Database | SQLAlchemy over SQLite (default), MySQL or PostgreSQL |
| Algorithms | Dijkstra and A\*, Python standard library only |
| Road geometry | OSRM |
| Geocoding | Nominatim (OpenStreetMap) |
| Quality | pytest, ruff, ESLint |

## Attribution

Map data and tiles © OpenStreetMap contributors (ODbL). Routing by OSRM. Geocoding by
Nominatim. Icons derived from Font Awesome Free (CC BY 4.0).
