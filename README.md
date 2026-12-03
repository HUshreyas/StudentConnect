# StudentConnect

A student community and productivity platform for college students. Built with **Flask**, **SQLite**, **Bootstrap 5**, and a soft pastel UI.

## Features

- **Anonymous community feed** — posts, likes, comments, trending, search
- **Timetable planner** — color-coded weekly schedule
- **Study group finder** — create and join groups
- **Notes & resources** — upload PDFs/files or share links
- **Lost & found board** — report lost/found items
- **Events & fests** — view campus events (admin-managed)
- **CGPA calculator** — multi-semester weighted average
- **Admin dashboard** — users, posts, events, resources, announcements, reports

## Requirements

- Python 3.9+
- pip

## Setup

1. Open a terminal in the project folder:

```bash
cd StudentConnect
```

2. Create a virtual environment (recommended):

```bash
python -m venv venv
venv\Scripts\activate
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Run the application:

```bash
python app.py
```

5. Open your browser at: **http://127.0.0.1:5000**

The database (`database.db`) is created automatically on first run with sample data.

## Demo Accounts

| Role    | Email                      | Password  |
|---------|----------------------------|-----------|
| Student | demo@college.edu           | demo123   |
| Admin   | admin@studentconnect.edu    | admin123  |

You can also register a new student account from the homepage.

## Project Structure

```
StudentConnect/
├── app.py              # Main Flask application & routes
├── database.py         # SQLite schema & seed data
├── auth_helpers.py     # Login decorators
├── requirements.txt
├── database.db         # Created on first run
├── static/
│   ├── css/style.css
│   ├── js/main.js
│   └── uploads/        # Uploaded files
└── templates/
    ├── base.html
    ├── index.html
    ├── partials/       # Navbar, sidebars, layouts
    └── ...             # Feature & admin pages
```

## Admin Panel

Visit **http://127.0.0.1:5000/admin/login** or click **Admin** in the navbar.

Admin can:
- View/ban/delete users
- Remove inappropriate posts
- Manage events and resources
- Post official announcements
- Review reported posts

## Notes

- Uploaded files are stored in `static/uploads/`
- For production, set a strong `SECRET_KEY` environment variable
- Change default admin password after first login

## License

Educational project — free to use and modify.
