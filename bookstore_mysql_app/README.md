# Book Store MySQL API

FastAPI bookstore inventory API backed by MySQL. Docker Compose is used only to start the MySQL service.

## Run

Start MySQL:

```powershell
docker compose up -d
```

Start the FastAPI app locally:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

API when running locally:

- App: http://127.0.0.1:8001
- Docs: http://127.0.0.1:8001/docs

MySQL runs on `127.0.0.1:3307` from the host.

## Default Database Settings

- Database: `bookstore`
- User: `bookstore_user`
- Password: `bookstore_password`
- Root password: `root_password`
