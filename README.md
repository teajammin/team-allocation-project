# Group Allocation system by Team *seals*
A group allocation system developed for the Small Group Project assignment of the Software Engineering Group Project module at King's College London.

## Team members
The members of the team are:
- Thea Zeitoun
- Adna Ali
- Faysal Abdallah
- Xiangyu Song
- Adam Ansari


## Deployment

The system has been deployed at [https://seals.pythonanywhere.com](https://seals.pythonanywhere.com)


## Getting started

```
python3.12 -m venv venv
source venv/bin/activate          # On Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed             # Adds sample users
python manage.py runserver
```

Then open <http://127.0.0.1:8000/> and log in as `janedoe` (a superuser) or
`johndoe` (a normal project-management user), or `studentdoe` (a student).
All three seeded accounts have the password `Allocation123`. Re-running `seed`
keeps existing accounts, passwords and permissions unchanged.

Run `python manage.py unseed` to delete all users again.

## Projects and allocations

After logging in, open **Projects** from the dashboard to create a project and
upload its cohort. Cohort files must be UTF-8 CSVs no larger than 5 MB and must
contain `first_name`, `last_name` and `email` columns. The optional columns
`gender`, `ethnicity` and `c-score` are validated against the categories and
score range in the assignment; additional columns are retained as student
attributes. Email addresses must be unique within a cohort (case-insensitive).
Uploads are rejected in full if any row is invalid; replacing a cohort leaves
existing allocation-run snapshots intact.

Allocation runs pass the chosen policies to `allocate(students, policies)`. Teams
start sorted by c-score, then a swap search improves them for up to 20 seconds
(`ALLOCATION_TIME_LIMIT` in settings): hard conditions first, then soft
conditions in priority order (gender before attainment). Unmet soft conditions
are listed with the run. If a hard condition is still broken when time runs
out, no teams are returned and the run is marked timed out; this does not mean
that no valid allocation exists. Team sizes that cannot be met are reported as
infeasible. The attainment policy evaluates available c-scores, ignoring missing
scores and skipping spread evaluation for teams with fewer than two known scores.
The current allocation form is stricter: it blocks enabling attainment optimization
when any student lacks a c-score. That UI restriction is separate from the engine
and remains pending the team's missing-marks decision.
Infeasible and timed-out runs are saved for inspection but cannot be exported.

Successful runs can be inspected and exported as CSV with exactly these
columns, in order: `first_name`, `last_name`, `email`, `team`.
Cells starting with spreadsheet formula prefixes (including after whitespace),
tabs or line breaks are prefixed with an apostrophe when exported. Stored names
and saved allocation snapshots remain unchanged.

## Saved policies

Staff can save a set of allocation rules as a policy and reuse it instead of
choosing the options again for every run. Go to `/policies/` to see your own
policies and any that other staff have shared.

- **Create** a policy by choosing which rules to use (team size, gender, prior
  attainment, ethnicity, same attribute), whether each one is hard or soft, its
  priority, and its settings such as the maximum c-score spread or the column to compare.
- **Edit** saves the changes as a new version. Saved versions are never changed,
  so you can always see exactly which rules were used. Saving without changing any
  rules does not create a new version. Only the owner can edit a policy; shared
  policies are view-only for other staff.
- The policy page shows the full **version history**, and **Compare versions**
  lists what was added, removed or changed between any two versions.
- On a project page, pick a policy in **Use a saved policy** to run the allocation
  with that policy's latest version. The run records the policy name and version.
  Leave it on "None" to use the options on the form instead.

Students cannot see or use saved policies.

## Tests

Run all tests with `python manage.py test`. You can also run a part of them,
for example `python manage.py test allocations.tests.views`. 

[Coverage.py](https://coverage.readthedocs.io/) measures which parts of the
code the tests run. Its settings are in `.coveragerc`.

```
coverage run manage.py test       # Run the tests while measuring coverage
coverage report                   # Show the coverage of each file
coverage html                     # Write a detailed report to htmlcov/
```

Open `htmlcov/index.html` in a browser to see exactly which lines and
branches are not tested. The report leaves out code that is not ours or that
is not worth testing, such as the virtual environment, migrations, settings
and the tests themselves.


### Property-based tests

Most allocation tests check rules that must hold for any input and not just one answer. 
They instead use [Hypothesis](https://hypothesis.readthedocs.io/) which generates 
multiple random cohorts and comes back with the smallest one that breaks a rule.
They can be found in `allocations/tests/property/`:

- `team_sizes`: sizes add up to the cohort and stay within the limits and no sizes are 
returned only when no number of teams could work.
- `allocate()`: every student is placed exactly once, no team size is broken and a run is not 
feasible only when no valid split exists.
- Policies: no policy crashes on missing values. The same input will always give the same
result and the order of students does not matter

Run only these with `python manage.py test allocations.tests.property`.


### Sample data

`sample_data/` holds the CSV files used by the tests which you can also upload
by hand:

- `sample_registrations_file.csv` and `sample_marks_file.csv`: the 300 students course files. 
Every email appears in both files
- `registrations_small.csv` and `marks_small.csv`: 12 rows each built from real rows with
every mismatch case (10 students in both files, 2 registered without marks, 2 with marks 
but not registered, 1 email that is different only in case).
- `sample_allocation_data.csv`: example allocation export

Tests build uploads with the helpers in `allocations/tests/cohort_helpers.py`
(`csv_upload`, `reg_upload` and `marks_upload`). 
`test_sample_files.py` checks the facts about real files like 300 rows and every email matching.


## Student self-registration

An administrator creates an account in **Users → Create user** and selects
**Is student**. Existing accounts remain project-management accounts by default.
Student accounts can log in and edit their own profile but cannot create projects,
read project cohorts, run allocations, export cohorts, or grant registration access.

The project owner opens **Projects → Create self-registration project**,
then opens **Manage student registration access**, enters the student
account username, and grants access after checking the account identity. This
explicitly permits updating the cohort row matching that account email. The email
is fixed on the invitation; later profile-email changes do not switch identities.
The student sees authorized projects on their dashboard and submits name, optional
gender, ethnicity, schedule and ambition. Scores and other staff-owned attributes
are preserved and cannot be submitted by students. No public account signup or
email verification service is included; account provisioning is administrator-managed.

To try this with the seeded accounts, log in as `johndoe`, create a
self-registration project, and grant access to `studentdoe`. Then log in as
`studentdoe` and open the project from **My registrations**. The self-registration
project form accepts a project name only; CSV uploads use **Create project from CSV**.

Self-registration saves schedule and ambition as codes (`1` or `2`). Existing
CSV labels such as `1: Yes` remain readable and compare as the same value in the
same-attribute policy. For these two attributes, `0` and blank values mean
undisclosed and are ignored in comparisons. Other extra columns retain their
original comparison behavior.

The owner can revoke registration access; existing cohort data is retained. CSV
replacement remains authoritative for the cohort, while invitations persist. An
invited student can subsequently resubmit their registration, including after a
CSV replacement removed their record. Saved allocation snapshots are unchanged.
Import, invitation revocation and student submission share a project transaction
lock on databases that support row locking. SQLite serializes writes instead.
Apply migration 0004 before using these screens.

## Integration boundary

This change adds student self-registration. Two-file registration/marks imports
are owned by the separate import PR; this branch retains main's existing
single-file CSV workflow. Import/registration conflicts use the behavior above:
CSV replacement changes the current cohort, while existing account invitations
remain valid until revoked. The team should confirm this policy before merging.

The registration form uses the category choices and score validation from
migration 0003; migration 0004 adds student accounts and invitations. Both existing
migration names and dependencies are retained for databases that already applied them.
The original combined implementation is preserved locally on
`backup/csv-and-registration-before-split-20261205`.
