$env:DB_URL = 'sqlite+aiosqlite:///./rutantara.db'
$env:APP_ENV = 'dev'
Set-Location 'C:\Users\septi\Downloads\test\rutantara\backend'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --log-level warning *> server.log
