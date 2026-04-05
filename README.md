# Samuh

Minimal Instagram-like social media prototype built with Flask + SQLite, featuring real-time toxic comment moderation.

## Features

- Session-based authentication (signup/login/logout)
- Create posts (caption + optional image upload)
- Uploaded images are stored in SQLite as Base64
- Feed view with per-post comments
- Real-time toxic comment detection at submission time
  - Toxic comments are automatically removed (not stored)
- DSA insights page with:
  - User interaction graph (weighted edges)
  - BFS traversal from current user
  - Post-comment tree + DFS traversal
  - Graph-based user/post recommendations
- REST-style API endpoints for auth/posts/comments

## Tech Stack

- Flask
- Flask-SQLAlchemy
- better-profanity
- SQLite
- HTML/CSS (server-rendered templates)
- Dependency management with `uv`

## Project Structure

```text
samuh/
├── app/
│   ├── __init__.py
│   ├── models.py
│   ├── routes.py
│   ├── toxic_filter.py
│   ├── static/css/styles.css
│   └── templates/
│       ├── base.html
│       ├── login.html
│       ├── signup.html
│       ├── feed.html
│       └── create_post.html
├── pyproject.toml
├── run.py
└── README.md
```

## Setup with `uv`

From the project root:

```bash
uv venv
source .venv/bin/activate
uv sync
```

## Run the App

```bash
uv run python run.py
```

Open: `http://127.0.0.1:5000`

## Run with Docker

Build image:

```bash
docker build -t samuh:latest .
```

Run container:

```bash
docker run --rm -p 5000:5000 --name samuh samuh:latest
```

Open: `http://127.0.0.1:5000`

Push image to Docker Hub:

```bash
docker tag samuh:latest <dockerhub-username>/samuh:latest
docker push <dockerhub-username>/samuh:latest
```

## REST API Endpoints

### Auth

- `POST /api/auth/signup`
- `POST /api/auth/login`
- `POST /api/auth/logout`

Example signup payload:

```json
{
  "username": "alice",
  "password": "secret123"
}
```

### Posts

- `GET /api/posts`
- `POST /api/posts` (requires session login)

Example create post payload:

```json
{
  "caption": "My first post",
  "image_base64": "<base64-encoded-image-bytes>",
  "image_mime": "image/jpeg"
}
```

### Comments

- `GET /api/posts/<post_id>/comments`
- `POST /api/posts/<post_id>/comments` (requires session login)

Example create comment payload:

```json
{
  "content": "Nice post!"
}
```

If comment text is toxic based on the moderation detector, it is automatically removed and not saved.

### DSA Insights

- `GET /dsa-insights` (HTML page)
- `GET /api/dsa/insights` (JSON)

## Toxic Moderation Logic

Implemented in `app/toxic_filter.py` using the `better-profanity` library (with keyword fallback).

## Optional Enhancements You Can Add Next

- Like system
- Pretrained toxicity model integration
