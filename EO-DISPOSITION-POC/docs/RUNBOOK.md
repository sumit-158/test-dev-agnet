# Runbook: EO-DISPOSITION-POC

## Purpose

This proof of concept (PoC) lists risk inventory parts with a high excess value and recommends one route for each part: Rework, Sell back to CM (contract manufacturer), Keep for future demand, or Scrap. Every recommendation needs the review of a Manufacturing Engineer (ME); the app never decides alone.

## Groups and access

### How it is now

The three groups of the PoC do not exist yet. In `app.yaml`, `ME_GROUP` and `IC_GROUP` have the value `users`. This value means every signed-in user of the workspace.

- **Everybody in the workspace can open the app and save decisions.** A saved decision is permanent. The app stores it with the login name of the user.
- Everybody who opens the app can see these login names. The Security Office must still confirm this (D-06).
- **Nobody sees contract prices in the app.** The app shows `Price hidden`. The prices need the approval of the Security Office (D-05).

### How to limit the access later

A workspace administrator creates these groups in the workspace and adds the members.

| Group | Who belongs to it | What the members can do |
|---|---|---|
| `eo_poc_me` | Manufacturing Engineers (MEs) | Read all screens and save decisions |
| `eo_poc_ic` | Inventory Control (IC) | Read all screens |
| `eo_poc_price_viewers` | Members of Procurement, and MEs that the Security Office approves | See the contract prices of the CM price list |

To limit who can open the app and save decisions:

1. Create `eo_poc_me` and `eo_poc_ic` and add the members.
2. In `app.yaml`, set `ME_GROUP` to `eo_poc_me` and `IC_GROUP` to `eo_poc_ic`.
3. In `resources/app.yml`, replace the entry for `users` under `permissions` with two entries, one for `eo_poc_me` and one for `eo_poc_ic`. Both have the level `CAN_USE`.
4. Deploy again: do steps 1 to 7 of "Deploy".
5. Check with an IC user who is not an ME. On a part, the user sees `Only Manufacturing Engineers can save a decision.`

To show the contract prices to some users:

- **The price group needs the approval of the Security Office (D-05).** Do not create `eo_poc_price_viewers` before the Security Office has approved the member list.
- The group works as soon as it exists with its members. No deployment is needed.
- Never set `PRICE_VIEWER_GROUP` in `app.yaml` to `users`. The app then shows the contract prices to nobody, not even to approved members.
- The price group alone does not open the app. After you limit the access, a price viewer must also be in `eo_poc_me` or `eo_poc_ic`.

A change of a group shows in the app after up to 5 minutes.

## Deploy

There is only one target, `dev`. The PoC has no production version (D-17).

The commands are for a Bash terminal. On Windows, use Git Bash or WSL. Replace every text in `< >` with your own value.

### Before you start

You need:

- the Databricks CLI, and Node.js 20 or newer (it includes `npm`)
- read access to the source tables (schema `eo_disposition_poc`) and write access to the schemas `eo_disposition_silver` and `eo_disposition_gold`, because the daily job runs with your rights (see "Daily preparation")
- an administrator who can give access rights in the catalog `sandbox_others`
- these three values:

| Placeholder | Value |
|---|---|
| `<host>` | Web address of the workspace |
| `<id>` | ID of the SQL warehouse |
| `<mail>` | Mail address that gets a message when the daily job fails |

### Steps

1. Open a terminal in the folder `EO-DISPOSITION-POC`. Log in to the workspace.

   ```bash
   databricks auth login --host <host>
   ```

2. Check who you are and which workspace you use.

   ```bash
   databricks current-user me
   databricks auth describe
   ```

   You see your own login name and the right host. **Stop if the host is wrong.** The deployment goes to this workspace. The variable `workspace_host` in the next step does not change that. If you have more than one login profile, select the right one and check again:

   ```bash
   export DATABRICKS_CONFIG_PROFILE="<profile name>"
   ```

3. Set the three values. Do this again in every new terminal.

   ```bash
   export BUNDLE_VAR_workspace_host="<host>"
   export BUNDLE_VAR_warehouse_id="<id>"
   export BUNDLE_VAR_alert_email="<mail>"
   ```

   You see no output. Every `databricks bundle` command needs these values.

4. Build the screens.

   ```bash
   cd frontend
   npm install
   npm run build
   cd ..
   ```

   The last lines show `built in` and a time. The result is in the folder `backend/static`. Do not commit this folder.

5. Check the bundle.

   ```bash
   databricks bundle validate -t dev
   ```

   You see `Validation OK!`. A warning that the pattern `**/__pycache__/**` does not match any files is fine. An `Error` is not: solve it before you go on.

6. Deploy the app and the daily job.

   ```bash
   databricks bundle deploy -t dev --var workspace_host=<host> --var warehouse_id=<id> --var alert_email=<mail>
   ```

   You see `Deployment complete!`. After step 3 you can also use the short form `databricks bundle deploy -t dev`.

7. Start the app.

   ```bash
   databricks bundle run eo_disposition_app -t dev
   ```

   You see `You can access the app at` and the address of the app. On the first deployment, the app has no access to the data yet. It shows `The data could not be read. Try again.` until step 9 is done.

8. Find the ID of the app. It exists only after the first deployment.

   ```bash
   databricks apps get eo-disposition-poc
   ```

   Copy the value of `service_principal_client_id`. This is the `<app client id>` in the next step.

9. Give the app access to the data. Write the access rights to a file outside the repository.

   ```bash
   sed "s/APP_SP/<app client id>/g" docs/grants.sql > /tmp/eo_grants.sql
   ```

   You see no output. Give the file `/tmp/eo_grants.sql` to the administrator. The administrator runs all its statements in the SQL editor. Every statement must end without an error.

10. Do the first checks below.

For a later deployment, do steps 1 to 7 and step 10. Do steps 8 and 9 again only when `docs/grants.sql` has changed, or when the app was deleted and created again.

### First checks

Do not save a decision in these checks. A saved decision is permanent.

Any user of the workspace can do checks 1 and 2.

1. Open the app. The worklist shows `963 parts`. Open a part. You see the button `Save decision`.
2. Set the filter `Route` to `Sell back to CM` and open a part. The tab `Sell back to CM` shows `Price hidden` and no contract price.
3. Run the daily job once by hand (see "Daily preparation"). All five tasks end without an error.

### When something goes wrong

| What you see | What to do |
|---|---|
| `no value assigned to required variable` | Do step 3 again in this terminal. |
| The address of the app shows an error 404 | The screens are missing. Do steps 4, 6 and 7 again. |
| `The data could not be read. Try again.` | The administrator has not run the access rights yet, or a statement failed. Do steps 8 and 9. |
| One user gets `You do not have access to this app. Ask the app owner to add you to a role group.` | With the value `users` in `ME_GROUP` or `IC_GROUP`, this message cannot come. If it comes, check both values in `app.yaml`, and check that the last deployment was started (step 7). If you have limited the access, add the user to `eo_poc_me` or `eo_poc_ic`. Wait 5 minutes. |
| Every user gets this message | Check `ME_GROUP` and `IC_GROUP` in `app.yaml`, and check that the last deployment was started (step 7). If you have limited the access and the groups are right, the app may not be allowed to read the group members. Ask a workspace administrator. |

## Daily preparation

The job `eo_poc_prepare_daily` prepares the data for the app. It runs every day at `06:30 Asia/Singapore` and takes about 2 to 3 minutes. It never changes the decisions of the MEs.

The job has five tasks, in this order: `prepare_scope`, `prepare_bom`, `prepare_recommendation`, `create_gold_views`, `test_data_contract`.

When a run fails, Databricks sends a mail to the address in `alert_email`.

### Who the job runs as

The job runs with the identity and the rights of the person who deployed it.

- This person needs read access to the source tables in `eo_disposition_poc`, and write access to the schemas `eo_disposition_silver` and `eo_disposition_gold`.
- The job stops working when the account of this person is disabled or loses these rights.
- **The same person must do every deployment.** The records of a deployment are in the workspace folder of this person. A deployment by another person does not find them: it creates a second job `eo_poc_prepare_daily`, and it cannot create the app, because an app with this name already exists. Ask a developer before you change the person.
- For more than a PoC, a service principal is the better choice, because it does not depend on one person.

### Run the job again

Use one of these ways:

- **Whole job, in the terminal.** Do steps 1 to 3 of "Deploy" first.

  ```bash
  databricks bundle run eo_poc_prepare_daily -t dev
  ```

- **Whole job, in the workspace.** Open the Jobs page, open `eo_poc_prepare_daily` and click `Run now`.
- **Only the failed tasks and the tasks after them.** Open the failed run on the Jobs page and click `Repair run`. Do not use this after a change of the source data, because the earlier tasks must run again too.

It worked when all five tasks show success.

### Read the result of the data test

The last task runs the notebook `nb_01_test_data_contract`. It compares the prepared data with expected numbers. Open the job run and then the task `test_data_contract`.

- When all is well, the last printed line is `31 passed, 0 failed`.
- For each failed check, the output lists the name, the expected value and the actual value, for example:

  ```text
  a01 scope_row_count: expected 963, actual 960
  ```

A failed check means that the source data changed, or that a preparation step went wrong. The test runs last, so the app may already show the changed data.

Do this:

1. Do not change the data.
2. Write down the name, the expected value and the actual value.
3. Look at the other tasks of the run. If one of them has an error, solve that error first and run the job again.
4. If they have no error, compare the counts with the source tables. Find the source that changed.
5. Tell the owner of that data.
6. After a correction of the source, run the whole job again.

The expected numbers belong to the data of today (963 parts). If the new data is right, tell the product owner. The expected numbers are part of the approved plan, so nobody changes them in the notebook just to make the test pass. They change only together with the plan.

## Known data limits

- **No demand data for 120 parts (D-08).** 120 of the 963 parts have no row in the supply-and-demand data. Their recommendation is made without it. The app shows `Demand data missing`.
- **Goods movements for 8 parts only (D-09).** The SAP list of goods movements (MB51) covers 8 parts. For the other parts the app shows `No goods-movement extract for this part.`
- **No currency in the CM price list (D-10).** The app shows `price-list currency (not stated)` and never adds these amounts to EUR totals.
- **Some component shares are above 100% (D-23).** The standard price of the part is lower than the price of its components. The app shows the number as it is, with a note.

## Review-time measurement

This measures how long an ME needs to review one part. A facilitator (the person who leads the session) uses a stopwatch. The app does not measure time (D-11).

### Before the session

- **A saved decision is permanent.** Nobody can change or delete it in the app. A later decision on the same part is added, and then the later one counts.
- So use only parts that the product owner has agreed to. The ME decides for real, not as a test.
- Every ME reviews part `1300-337-01` in plant 8200. This part gets one decision from each ME, and the last one counts.
- Check that each ME can open the app and sees the button `Save decision`.

### Protocol

1. Pick 2 or 3 MEs.
2. Each ME reviews 5 parts from the top of the worklist. One of the 5 parts is always `8200|1300-337-01` (plant 8200, part 1300-337-01).
3. The facilitator starts a stopwatch when the ME opens the part and stops it when `Decision saved` shows.
4. The facilitator writes the minutes per part on paper.
5. After the session, type the minutes into the widget `review_minutes` of the notebook `nb_06_report_poc_acceptance` (see "Acceptance report").
6. The product owner compares the mean with the target of about 5 minutes (PRD A.7). The old value is about 30 minutes.

### During the session

- `Decision saved` shows for a few seconds only, at the bottom of the screen. Watch for it.
- If the app says `The decision may not have been saved. Check the decision history before you save again.`, the ME looks at `Decision history` on the same screen first. If the new decision is there, do not save again. If it is not there, save again.
- Write minutes as a decimal number: 4 minutes 30 seconds is `4.5`.

## Acceptance report

The notebook `nb_06_report_poc_acceptance` prints six lines about the success of the PoC. It only reads data. Run it after `nb_01_test_data_contract` has passed, and again after the review-time sessions. You need read access to the three schemas below.

1. In the workspace, open the folder of the person who deployed the bundle. Go to `.bundle/eo-disposition-poc/dev/files/pipelines/notebooks` and open `nb_06_report_poc_acceptance`.
2. Add these four parameters (widgets) to the notebook: menu `Edit`, then `Add parameter`. Without them the notebook stops with an error.

   | Name | Value |
   |---|---|
   | `catalog` | `sandbox_others` |
   | `schema_poc` | `eo_disposition_poc` |
   | `schema_silver` | `eo_disposition_silver` |
   | `schema_gold` | `eo_disposition_gold` |

3. Click `Run all`. The notebook adds the fifth parameter, `review_minutes`, by itself. Empty means "not measured".
4. After the sessions, type the measured minutes into `review_minutes` and click `Run all` again. Put a comma between the numbers and use a point for decimals, for example `6,4.5,5`. Any other text gives the error `review_minutes must be numbers`.
5. Compare the six lines with the expected result. Before the first decision and the first measurement it is:

   ```text
   ACCEPTANCE recommendations_with_reason=963/963
   ACCEPTANCE example1=PASS
   ACCEPTANCE example2=PASS
   ACCEPTANCE review_time=not measured
   ACCEPTANCE bu_agreement=283/610=46.4%
   ACCEPTANCE me_decisions=none yet
   ```

   With the minutes `6,4.5,5`, the fourth line is `ACCEPTANCE review_time=n=3;mean=5.2;median=5.0;max=6.0`.

6. Copy the six lines and paste them into the PoC report of the product owner.

You can also run the notebook as a job. Then give the five names and values as parameters of the job task.

In the last line, `MODIFIED` is the decision that the app shows as `Changed`.
