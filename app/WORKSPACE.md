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

Choose a separate password of 12–256 characters for each account. Password entry is hidden. You can choose other usernames. Create both accounts to practise a full review.

## Start on macOS or Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r app/requirements.txt
.venv/bin/python app/workspace.py add-user analyst officer
.venv/bin/python app/workspace.py add-user supervisor reviewer
.venv/bin/python app/workspace.py serve dashboard.html
```

## Upgrade an existing workspace

Stop the server with Ctrl+C and back up `artifacts/workspace/records.sqlite` to a private location. Extract the new package into the existing folder, keeping the `artifacts` directory. Restart with the serve command. The workspace keeps existing accounts and treats earlier applications as drafts. Do not recreate existing users.

## Open and verify

1. Leave the terminal running. Open **http://127.0.0.1:8765** on the same computer and sign in as the officer. Opening the HTML file directly starts an offline simulation without saved records.
2. Choose **Assess loan**, **Load synthetic example**, then **Save application**. Make a note of the draft number and select **Submit for review**.
3. Sign out and sign in as the reviewer. Open **Pending reviews**, select the application and choose **Request clarification**. Enter a question such as “Can you confirm the loan term?” and choose **Record decision**.
4. As the officer, open **Records**, filter by **Clarification requested** and open the same number. Check the saved term, type your answer and choose **Respond and resubmit**. If any loan inputs need correction, edit and save a separate draft. The original application keeps its history and status.
5. As the reviewer, reopen the pending application and check the response. Choose **Approve** or **Decline**, give a reason, select **Record decision** and confirm. This closes the simulated review. If another reviewer acted first, reopen the application to see its current status.
6. Reopen the case under **Records** to read its history. Reviewers can also check **Audit history**. To stop the server press Ctrl+C. Restart with just the serve command from the same folder.

Officers can save, reopen and submit only their own applications. Reviewers can view all records and act on pending submissions. Notes are limited to 1,000 characters. The initial submission note is optional. All other actions require feedback. Use synthetic details throughout.

Opening a saved application recalculates its score. **Add to my batch** brings it into a funding simulation. Batch contents and policy previews clear on reload. The model and planner cannot approve a loan, and a recorded decision never moves money.

## Data and access

The workspace keeps account data, sessions, submitted application fields, instalments, review notes, decisions and audit events in `artifacts/workspace/records.sqlite`. Keep the folder private. The database uses ordinary SQLite storage. Anyone with direct access to the files can read or change the records. Operating-system users who control this directory can also provision accounts. Keep the service on the local computer.

Sign-in sessions last up to eight hours. The audit history records account creation, sign-ins, unsuccessful sign-ins, explicit sign-outs, application saves, list access, record opens, review actions and audit views. It excludes passwords, loan input values and note text. Notes remain visible in the application history. The model-enabled dashboard includes fitted parameters. Keep the generated file with the local project.

## Build from the GitHub repository

The downloadable package includes dashboard.html. For a source checkout, follow the full model replay in the repository README, then build the compatible page using the modelling environment.

```bash
python app/build.py artifacts/workspace-dashboard.html --model artifacts/replay/selected.joblib
```

Use `artifacts/workspace-dashboard.html` in place of `dashboard.html` when starting the server. The server loads the page at startup. Use the page from your own build or the supplied package.
