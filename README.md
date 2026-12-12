# Support Ticket Tracker

A small Flask + SQLite web app for logging and tracking support tickets, with a JSON API.
Tickets move through three statuses: Open, In progress, Resolved.

## Features
- Create, edit, delete and search tickets in the browser
- Priority (Low, Medium, High) and status filters
- "Move to next status" button for each ticket
- JSON API for tickets, tested with Postman
- Input validation and SQLite storage with parameterized queries

## Run it
```
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## API
| Method | URL | What it does |
| --- | --- | --- |
| GET | /api/tickets?status=Open | List tickets (status is optional) |
| POST | /api/tickets | Create a ticket |
| GET | /api/tickets/1 | Get one ticket |
| PATCH | /api/tickets/1 | Update any fields, for example the status |

Create a ticket (Postman: POST, Body, raw, JSON):
```
{"title": "Login page shows error", "description": "Users see error 500", "priority": "High"}
```
Update its status:
```
{"status": "In progress"}
```

## Project structure
```
app.py                  routes, validation, database code
templates/base.html     page layout and styles
templates/index.html    ticket list, filters, actions
templates/ticket_form.html   create and edit form
```

## Ideas to extend it
- Add user login and assign tickets to people
- Add comments on each ticket
- Write unit tests with pytest
- Deploy it (Render or PythonAnywhere)
