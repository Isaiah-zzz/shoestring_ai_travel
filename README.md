# Shoestring

Budget-first trip planning with a multi-agent microservices stack.

![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![Vite](https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)
![LangGraph](https://img.shields.io/badge/LangGraph-E10098?style=for-the-badge&logo=langchain&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![OpenShift](https://img.shields.io/badge/Red%20Hat%20OpenShift-EE0000?style=for-the-badge&logo=redhatopenshift&logoColor=white)

**Shoestring** turns a trip brief into a full itinerary by orchestrating specialized services (flights, hotels, events, activities, geocoding) behind a LangGraph agent workflow and a React UI.

---

## Overview

Seven containers work together:

1. **Frontend** — React + Nginx
2. **Orchestrator** — FastAPI + LangGraph (planning, evaluation, streaming)
3. **Flight / Hotel / Event / Activity / Geocoding** — dedicated FastAPI microservices

The orchestrator fans out parallel requests, grounds results in live APIs (Booking.com, Ticketmaster, Tavily, OpenStreetMap), and can self-correct via an evaluator loop when the plan misses budget or constraints.

---

## Features

- Distributed microservices with a single orchestrator entrypoint
- Parallel flight / hotel / event search
- Activity discovery + geocoding for map output
- Streaming status updates to the UI
- Docker Compose for local runs; OpenShift manifests + `deploy_all.sh` for CRC / K8s

---

## Architecture

```mermaid
graph TD
    User((User)) -->|HTTP/React| Frontend[Frontend<br>React + Nginx]
    Frontend -->|JSON Stream| Orch[Orchestrator<br>FastAPI + LangGraph]

    subgraph "Internal Service Network"
        Orch -->|HTTP/REST| Flight[Flight Service]
        Orch -->|HTTP/REST| Hotel[Hotel Service]
        Orch -->|HTTP/REST| Event[Event Service]
        Orch -->|HTTP/REST| Activity[Activity Service]
        Orch -->|HTTP/REST| Geo[Geocoding Service]
    end

    subgraph "External APIs"
        Flight --> BookingAPI(Booking.com)
        Hotel --> BookingAPI
        Event --> TM(Ticketmaster)
        Activity --> Tavily(Tavily Search)
        Geo --> OSM(OpenStreetMap)
        Orch --> LLM(Groq Llama 3 & Gemini)
    end
```

### Agent workflow (orchestrator)

- **Planner** — parse intent into structured trip data
- **Parallel research** — flights, hotels, events
- **Activities + geocoding** — POIs and coordinates
- **Scheduler + evaluator** — timeline + budget audit
- **Refinement** — targeted retries when the plan is rejected

---

## Tech stack

| Layer | Tools |
| :--- | :--- |
| Infra | Docker, Docker Compose, OpenShift / Kubernetes, Nginx |
| AI | Groq (Llama 3), Google Gemini, LangChain, LangGraph, Pydantic |
| Backend | FastAPI, Uvicorn, Python 3.10+ |
| Frontend | React, Vite, Axios, React-Markdown |
| Data | RapidAPI, Tavily, Ticketmaster, OpenStreetMap |

---

## Local setup

### Prerequisites

- Docker Desktop
- API keys: Groq, Gemini, Tavily, RapidAPI, Ticketmaster

### 1. Clone & configure

```bash
git clone https://github.com/Isaiahzzz/shoestring
cd shoestring

cd server
touch .env
```

Add keys to `server/.env`:

```bash
GROQ_API_KEY=...
GEMINI_API_KEY=...
TAVILY_API_KEY=...
RAPIDAPI_KEY=...
TICKETMASTER_API_KEY=...
```

### 2. Run with Docker Compose

```bash
cd ..
docker-compose up --build
```

App: http://localhost:3000  
API: http://localhost:5001 (docs at `/docs`)

---

## OpenShift / Kubernetes

### Automated deploy

```bash
oc login -u developer -p developer https://api.crc.testing:6443
chmod +x deploy_all.sh
./deploy_all.sh
```

The script builds and pushes images under `Isaiahzzz/shoestring-*`, applies manifests in `openshift/`, creates secrets/PVCs, and wires the frontend to the backend route.

OpenShift project name: `shoestring-project`

### Manual manifests

- `openshift/microservices/*.yaml` — internal services
- `openshift/backend.yaml` — orchestrator + route + PVC
- `openshift/frontend.yaml` — frontend + route
- `openshift/monitoring/` — Prometheus / Grafana

Update a single service after deploy:

```bash
./update_service.sh flight-service v2
```

---

## Project structure

```plaintext
shoestring/
├── client/                     # React frontend (Vite + Nginx)
├── server/                     # Orchestrator
│   ├── services/               # Microservices
│   │   ├── flight-service/
│   │   ├── hotel-service/
│   │   ├── event-service/
│   │   ├── activity-service/
│   │   └── geocoding-service/
│   ├── output/                 # Generated reports
│   ├── agent.py
│   ├── nodes.py
│   ├── main.py                 # Shoestring API entrypoint
│   └── ...
├── openshift/                  # K8s / OpenShift manifests
├── deploy_all.sh
├── update_service.sh
├── docker-compose.yaml
└── README.md
```

---

## Image & resource names

| Role | Image / deployment |
| :--- | :--- |
| Frontend | `Isaiahzzz/shoestring-frontend` |
| Orchestrator | `Isaiahzzz/shoestring-orchestrator` |
| Flight | `Isaiahzzz/shoestring-flight-service` |
| Hotel | `Isaiahzzz/shoestring-hotel-service` |
| Activity | `Isaiahzzz/shoestring-activity-service` |
| Geocoding | `Isaiahzzz/shoestring-geocoding-service` |
| Event | `Isaiahzzz/shoestring-event-service` |

Internal cluster DNS for microservices stays short (`flight-service`, `hotel-service`, …) so the orchestrator can reach them the same way as in Docker Compose.
