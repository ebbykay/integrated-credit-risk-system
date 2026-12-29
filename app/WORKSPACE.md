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

Stop the server with Ctrl+C and back up `artifacts/workspace/records.sqlite` to a private location. Extract the new package into the existing folder, keeping the `artifacts` directory. Restart with the serve command. The workspace keeps accounts, review history and existing decisions. Records without review events start as drafts. Earlier independent records stay separate. Do not recreate existing users.

## Open and verify

1. Leave the terminal running. Open **http://127.0.0.1:8765** on the same computer and sign in as the officer. Opening the HTML file directly starts an offline simulation without saved records.
2. Choose **Assess loan**, **Load synthetic example**, then **Save application**. Make a note of the draft number and select **Submit for review**.
3. Sign out and sign in as the reviewer. Open **Pending reviews**, select the application and choose **Request clarification**. Enter a question such as “Can you confirm the loan term?” and choose **Record decision**.
4. As the officer, open **Records**, filter by **Clarification requested** and open the case. Check the saved term, type your answer and choose **Respond and resubmit**. If an input needs correction, follow the revision steps below instead.
5. As the reviewer, reopen the pending application and check the response. Choose **Approve** or **Decline**, give a reason, select **Record decision** and confirm. This closes the simulated review. If another reviewer acted first, reopen the application to see its current status.
6. Reopen the case under **Records** to read its history. Reviewers can also check **Audit history**. To stop the server press Ctrl+C. Restart with just the serve command from the same folder.

Officers can save, reopen and submit only their own applications. Reviewers can view all records and act on pending submissions. Notes are limited to 1,000 characters. The initial submission note is optional. All other actions require feedback. Use synthetic details throughout.

Opening a saved application recalculates its score. **Add to my batch** brings it into a funding simulation. Batch contents and policy previews clear on reload. The model and planner cannot approve a loan, and a recorded decision never moves money.

## Correct a saved application

1. As the officer, open your **Draft** or **Clarification requested** record. Choose **Revise application** or edit a field directly. For example, change the synthetic requested amount from $10,000 to $12,500 and update the monthly instalment.
2. Check the old and new values side by side. Enter a reason and choose **Save revision**. Confirm only if you want the new draft to replace this version. **Discard changes** returns to the saved application. **Clear form** starts an unrelated case.
3. **Records** now shows the new draft in place of the original. To find the original, tick **Show every version separately** and choose **Superseded**. Its inputs, review notes and dates remain accessible. Only the new draft can move forward. Choose **Submit for review** to send it to the pending queue.
4. As the reviewer, open the new record under **Pending reviews**. Check the reason and the changed fields. Use **Previous** to see the earlier questions and **Replaced by** to return. Follow those links one step at a time for longer revision histories.

The comparison shows changes relative to the immediately preceding version. A pending application needs a clarification request before the officer can revise it. Approved, declined and superseded versions are closed. Editing those inputs only changes the local simulation. Saving an independent case does not alter the earlier review.

## Find a case

**Records** lists one row for each case, described by its newest version. A corrected case also shows its first application number and how many versions it has. **Open** goes to the newest version.

Enter any application number from a case and choose **Find**. An earlier version's number finds the same case. **Review status** filters by the newest version's status, and both can be used together. Clear the number to see all cases again.

Tick **Show every version separately** for the full list of saved applications, including replaced ones. Officers find only their own cases. The date is when the newest version was saved.

## Follow a case across revisions

Open **Records**, select any saved application and choose **Case timeline**. The first application number identifies the case. The header shows how many versions exist and the latest status. Select **Latest** to jump to the newest version.

Read from top to bottom. Each version lists its original save or correction, changed field names, submissions, clarification requests, replies and decisions. Every entry includes the account and time in UTC. A version marked **Currently open** is the one on your assessment screen. **Superseded** means that a newer draft replaced it.

Choose **Open application** on a version to see its inputs and comparison with the previous version. If you have typed feedback, cancel the prompt to keep it. **Close** returns to your current application. **Refresh** reloads the timeline only. Reopen the relevant application before acting if its status has changed.

The timeline follows explicit revision links, including links saved before this update. Independent applications remain separate. Officers see only their own cases. Reviewers can inspect all cases. The timeline records no new decisions and does not change a submission.

## Data and access

The workspace keeps account data, sessions, submitted application fields, instalments, revision links and reasons, review notes, decisions and audit events in `artifacts/workspace/records.sqlite`. Keep the folder private. The database uses ordinary SQLite storage. Anyone with direct access to the files can read or change the records. Operating-system users who control this directory can also provision accounts. Keep the service on the local computer.

Sign-in sessions last up to eight hours. The audit history records account creation, sign-ins, unsuccessful sign-ins, explicit sign-outs, application saves, revisions, case and record list access, record opens, timeline views, review actions and audit views. It excludes passwords, loan input values and the text of notes and correction reasons. Notes remain visible in the application history. The model-enabled dashboard includes fitted parameters. Keep the generated file with the local project.

## Build from the GitHub repository

The downloadable package includes dashboard.html. For a source checkout, follow the full model replay in the repository README, then build the compatible page using the modelling environment.

```bash
python app/build.py artifacts/workspace-dashboard.html --model artifacts/replay/selected.joblib
```

Use `artifacts/workspace-dashboard.html` in place of `dashboard.html` when starting the server. The server loads the page at startup. Use the page from your own build or the supplied package.
