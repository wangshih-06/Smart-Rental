$env:FLASK_APP = "app.py"
$env:HTTPS_CERT = "adhoc"
.\.venv\Scripts\python.exe -m flask init-db
.\.venv\Scripts\python.exe -m flask run --host 127.0.0.1 --port 5443 --cert adhoc
