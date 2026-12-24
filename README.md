# BreakRoom

Billiard hall booking, tournament, and shop web app. Course project.

## Features

- Table bookings and walk-ins
- Tournaments
- Shop and cart
- Reviews
- Player and owner roles
- Owner reports with optional AI insights powered by Groq

## Run locally

1. Start MySQL in XAMPP, create a `breakroomdb` database, and import `breakroomdb.sql`.
2. Install dependencies: `pip install -r requirements.txt`
3. Optional, for AI insights, set the Groq API key in PowerShell:
   `$env:GROQ_API_KEY="your key"`
4. Start the app: `python run_all.py`
5. Open <http://localhost:5000>.

## Known limitations

- This is intended for a local demo. The API does not verify who is logged in.
- Password reset requires only an email address and birthday.
- Flask serves files from the project folder.
