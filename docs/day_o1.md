RetailFlow Day 1: setup issues and fixes
Dec 21, 2026 · @Ket
Summary
Day 1 ended with Postgres running in Docker, DBeaver connected, the Olist CSVs loaded into the source schema, and the work committed to Git. Getting there took 10 fixes, and most of them came from three root causes: Windows networking (IPv6 localhost), state left over in the Docker volume, and old names that newer tools reject.
Component	Setting
Container	retailflow-pg, port 5432
Database / user	retailflow / retail
Schema	source (orders, order_items, customers, products, order_payments, and more)
DBeaver host	127.0.0.1, not localhost
Loader	ingestion/load_olist_to_postgres.py, reads CSVs from data/raw/
Repo	jbhunt2k26-lgtm/retailflow
Issue log
The issues are listed in the order they came up. Each entry gives the error, the cause, the fix, and the lesson.
1. Docker engine not running
• Error: failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine ... The system cannot find the file specified
• Cause: Docker Desktop was closed. The CLI works on its own, but the engine pipe only exists while Docker Desktop is running.
• Fix: Start Docker Desktop and wait for “Engine running”, then run docker ps -a.
• Lesson: “Cannot connect to the Docker API” means the engine is down. It is not a problem with your project.
2. Choosing the DBeaver driver
• Question: There were three PostgreSQL options: standard, Google Cloud SQL, and Old.
• Fix: Pick PostgreSQL (standard driver). Cloud SQL is for Google-hosted databases, and Old is for versions before 8.x.
3. Password authentication failed (two causes together)
• Error: FATAL: password authentication failed for user "retail", even with the correct 17-character password typed in.
• Cause A, two listeners on port 5432: netstat -ano | findstr :5432 showed com.docker.backend (PID 24516) on 0.0.0.0 and [::], and wslrelay (PID 27264) on [::1]. Windows resolves localhost to IPv6 ::1 first, so DBeaver went through wslrelay. There was no Windows Postgres service installed.
• Cause B, stale password in the volume: POSTGRES_PASSWORD is applied only the first time a volume is created. The env var showed retail_local_only, but the password stored in the database was from an earlier run.
• Fix: Set Host = 127.0.0.1 in DBeaver, and reset the stored password with ALTER USER retail PASSWORD 'retail_local_only';. Testing over the network from a throwaway postgres:16 container returned 1, which confirmed the fix.
• Lesson: psql run inside the container uses local trust auth and never checks the password, so a successful login there proves nothing about network logins. Container env vars show what was configured, not what is stored.
4. PowerShell parse error on the placeholder
• Error: The '<' operator is reserved for future use.
• Cause: <postgres-container-name> was pasted literally. PowerShell treats < as redirection, so none of the lines ran.
• Fix: Replace the placeholder with the real name retailflow-pg from docker ps.
5. TimeZone “Asia/Calcutta” rejected
• Error: FATAL: invalid value for parameter "TimeZone": "Asia/Calcutta". This came after the login succeeded, which is how it showed the password was already fixed.
• Cause: The JDBC driver sends the Windows/Java timezone under its old name. The container’s tz database only has Asia/Kolkata.
• Fix: Set Client timezone to Asia/Kolkata in DBeaver Preferences or dbeaver.ini (-Duser.timezone=Asia/Kolkata below -vmargs). The quicker server-side fix is to add an alias: docker exec -u root retailflow-pg sh -c "ln -sf /usr/share/zoneinfo/Asia/Kolkata /usr/share/zoneinfo/Asia/Calcutta".
• Watch out: The alias is lost when the container is recreated (docker compose down).
6. No tables visible
• Cause: The CSVs had not been loaded yet. DBeaver was working fine.
• Fix: Run the project loader (issue 8).
7. “No active connection” when running queries
• Error: Cannot obtain session: No active connection. The editor tab showed <none> day1_practice.sql.
• Cause: The SQL file was not linked to a datasource, or the connection had not been opened.
• Fix: Double-click the connection to open it, then press Ctrl+9 in the editor and pick PostgreSQL@127.0.0.1 → retailflow.
8. Schema and table names the practice file expects
• Cause: The queries use source.orders and similar names, but the raw files are named olist_orders_dataset.csv and so on.
• Fix: Use the guide’s ingestion/load_olist_to_postgres.py. It creates the source schema, strips the olist_ and _dataset parts from table names, parses date columns, and loads in 10k-row chunks. Run it with $env:PG_URL pointing to 127.0.0.1.
9. Git author identity unknown
• Error: Author identity unknown ... unable to auto-detect email address
• Fix: git config --global user.name "..." and git config --global user.email "...", then commit again. On a shared laptop, leave out --global.
• Also: Keep .venv/ and data/raw/ in .gitignore. The Olist CSVs are over 100 MB.
10. Git push authentication failed
• Error: Password authentication is not supported for Git operations.
• Cause: GitHub stopped accepting account passwords for git in 2021. Windows may also have cached a wrong login.
• Fix: Delete the cached login in Credential Manager (git:https://github.com), push again, and sign in through the browser. Or use a fine-grained personal access token with Contents read/write on retailflow. Never commit or share the token.
• Status: Fix steps given, push not yet confirmed.
Command cheat sheet
These are the PowerShell commands used on Day 1, grouped by task.
Docker and container checks
docker ps -a
docker ps --format "table {{.Names}}\t{{.Ports}}"
docker exec -it retailflow-pg env | findstr POSTGRES
docker exec -it retailflow-pg psql -U retail -d retailflow -c "\dt *.*"
Who is using a port
Get-Service *postgres*
netstat -ano | findstr :5432
Get-Process -Id <PID>
Fixing the password and the timezone
docker exec -it retailflow-pg psql -U retail -d retailflow -c "ALTER USER retail PASSWORD 'retail_local_only';"
docker exec -u root retailflow-pg sh -c "ln -sf /usr/share/zoneinfo/Asia/Kolkata /usr/share/zoneinfo/Asia/Calcutta"
Loading the data
pip install pandas sqlalchemy psycopg2-binary
$env:PG_URL = "postgresql+psycopg2://retail:retail_local_only@127.0.0.1:5432/retailflow"
python ingestion/load_olist_to_postgres.py
Git
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
git status
git commit -m "Day 1: Postgres source system with Olist data"
git push -u origin main
docker compose down -v deletes the volume and all its data. Use it only to start from a clean slate.
Interview talking points
Today’s debugging gives you real stories for “tell me about a problem you troubleshot” questions.
1.  Find the layer that’s failing. Check in order: is the engine up, is the port listening, does auth pass, are the session parameters valid, does the data exist. Each error message showed which layer had failed.
2.  Prove a fix from the client’s side. A login with psql inside the container passed, but it skipped password checks. Testing over the network was the real proof.
3.  Configured is not the same as actual. An env var showed the intended password, while the volume still held an old one. Initialisation settings run once, and data persists after that.
4.  Explain localhost vs 127.0.0.1. On Windows, localhost can resolve to IPv6 ::1, which may reach a different listener.
5.  Keep credentials out of code. The loader reads PG_URL from the environment, and GitHub needs a token, not a password.
6.  Make the loader safe to rerun. The first chunk replaces the table and later chunks append, so running it twice gives the same result. Loading in chunks keeps memory use low.
