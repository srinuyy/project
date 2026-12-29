# College Study Assistant (Flask + SQLite)

## Run on your laptop
1. Install Python 3, then: `pip install -r requirements.txt`
2. Get a free API key from https://aistudio.google.com
3. Set it. Windows PowerShell: `$env:GEMINI_API_KEY="your-key"`  (Mac/Linux: `export GEMINI_API_KEY=your-key`)
4. `python app.py` and open http://127.0.0.1:5000

## Get a public link (Render)
1. Upload these files to a new GitHub repository (keep the `templates` folder).
2. On https://render.com choose New > Web Service and connect the repository.
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app`
5. Add environment variables `GEMINI_API_KEY` and `SECRET_KEY` (any long random text).
6. Deploy. Render shows your link.

Note: on free hosting the SQLite file can be erased on restart or redeploy, so accounts and tasks may be lost.
Never put your API key in the code or on GitHub.
