# Credit Risk local workspace

This local research prototype uses Python 3.10 or newer, SQLite and a browser. The first install needs internet access for Python packages. The dashboard handles scoring and optimisation locally. Use synthetic cases for this prototype. The model was evaluated on US LendingClub loans and needs local validation for Ghana.

## Start on Windows

Extract the entire download to a private, writable folder. In that folder open PowerShell and run the following commands one at a time. If your Python launcher is named `python`, substitute it for `py`.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r app/requirements.txt
.\.venv\Scripts\python.exe app/workspace.py add-user analyst officer
.\.venv\Scripts\python.exe app/workspace.py add-user supervisor reviewer
.\.venv\Scripts\python.exe app/workspace.py serve dashboard.html
```

Choose a separate password of 12–256 characters for each account. Password entry is hidden. You can choose other usernames or create just the officer account.

## Start on macOS or Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r app/requirements.txt
.venv/bin/python app/workspace.py add-user analyst officer
.venv/bin/python app/workspace.py add-user supervisor reviewer
.venv/bin/python app/workspace.py serve dashboard.html
```

## Open and verify

1. Leave the terminal running. Open **http://127.0.0.1:8765** on the same computer and sign in as the officer. Opening the HTML file directly starts the offline simulation with no saved records.
2. Choose **Assess loan**, then **Load synthetic example** and **Save application**. Each save records a snapshot. A changed form creates a new application on the next save.
3. Open **Records** and select the saved number. The dashboard recalculates the score. Choose **Add to my batch** to use it in a funding simulation. Batch contents and policy previews clear on reload.
4. Sign out and sign in as the reviewer. Open **Records** or **Audit history**. Reviewers can inspect all applications and run local simulations. Officers can save and reopen only their own applications.
5. Press Ctrl+C in the terminal to stop the server. To restart, repeat only the serve command from the same folder.

## Data and access

The workspace keeps account data, sessions, submitted application fields, instalments and audit events in `artifacts/workspace/records.sqlite`. Keep the folder private. The database uses ordinary SQLite storage. Anyone with direct access to the files can read or change the records. Operating-system users who control this directory can also provision accounts. Keep the service on the local computer.

Sign-in sessions last up to eight hours. The audit history records account creation, sign-ins, unsuccessful sign-ins, explicit sign-outs, application saves, list access, record opens and audit views. It excludes passwords and loan input values. The model-enabled dashboard includes fitted parameters. Keep the generated file with the local project.

## Build from the GitHub repository

The downloadable package includes dashboard.html. For a source checkout, follow the full model replay in the repository README, then build the compatible page using the modelling environment.

```bash
python app/build.py artifacts/workspace-dashboard.html --model artifacts/replay/selected.joblib
```

Use `artifacts/workspace-dashboard.html` in place of `dashboard.html` when starting the server. The server loads the page at startup. Use the page from your own build or the supplied package.
