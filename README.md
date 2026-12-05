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
python manage.py seed             # Adds sample users, projects and students
python manage.py runserver
```

Then open <http://127.0.0.1:8000/> and log in as `janedoe` (a superuser) or
`johndoe` (a normal user). Both have the password `Allocation123`.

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
infeasible. The attainment check requires a c-score for every student.
Infeasible and timed-out runs are saved for inspection but cannot be exported.

Successful runs can be inspected and exported as CSV with exactly these
columns, in order: `first_name`, `last_name`, `email`, `team`.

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

## Two-file import service

`allocations.cohort.parse_two_file_cohort(registrations_file, marks_file)`
validates both CSV files and returns a `CohortImportResult` with:

- `students`: registered student dictionaries ready for `Student(project=..., **row)`.
- `registered_without_marks`: registered students whose score is missing (`None`).
- `marks_only`: marks rows without a matching registration, excluded from students.

Registrations require `first_name,last_name,email`; gender and ethnicity are
optional, and additional attributes such as schedule and ambition are retained
in `extra`. Marks require `name,email,c-score`. Emails are matched ignoring case
and surrounding whitespace. Registration names are authoritative. Blank scores
and header-only marks files are allowed; zero is a valid score. In the two-file
workflow, scores come only from the marks file. Invalid files raise Django
`ValidationError` with the file type and row details where available.

`import_two_file_cohort(project, registrations_file, marks_file)` validates first,
then replaces the project's students in a transaction and returns the same
report. The caller must enforce project permissions. Allocation snapshots remain
unchanged. The create-project and replace-cohort pages accept the registration/marks pair
and show both mismatch lists after import. The legacy combined CSV remains
supported; mixing the two formats is rejected.

Apply migrations with `python manage.py migrate`. Migration 0003 adds model
validation while retaining the existing Project/Student schema and nullable
scores. Seed sample projects with `python manage.py seed`.

Run the relevant tests and lint checks with:

```sh
python manage.py test allocations.tests.test_cohort_import allocations.tests.test_student_models allocations.tests.commands.test_seed_cohorts allocations.tests.test_allocation_workflow
python manage.py makemigrations --check --dry-run
python -m flake8
```


## Student self-registration (local extension)

An administrator creates an account in **Users → Create user** and selects
**Is student**. Existing accounts remain project-management accounts by default.
Student accounts can log in and edit their own profile but cannot create projects,
read project cohorts, run allocations, export cohorts, or grant registration access.

The project owner can create a project with **Start empty for student self-registration**,
then opens **Manage student registration access**, enters the student
account username, and grants access after checking the account identity. This
explicitly permits updating the cohort row matching that account email. The email
is fixed on the invitation; later profile-email changes do not switch identities.
The student sees authorized projects on their dashboard and submits name, optional
gender, ethnicity, schedule and ambition. Scores and other staff-owned attributes
are preserved and cannot be submitted by students. No public account signup or
email verification service is included; account provisioning is administrator-managed.

The owner can revoke registration access; existing cohort data is retained. CSV
replacement remains authoritative for the cohort, while invitations persist. An
invited student can subsequently resubmit their registration, including after a
CSV replacement removed their record. Saved allocation snapshots are unchanged.
Import, invitation revocation and student submission share a project transaction
lock on databases that support row locking. SQLite serializes writes instead.
Apply migration 0004 before using these screens.

## Review follow-up

- Blank CSV rows, including trailing and whitespace-only rows, are skipped.
  Malformed non-empty rows still produce validation errors with line numbers.
- The adversarial tests from `origin/feature/import-tests` are included locally;
  the three blank-line tests now run without expected-failure decorators.
- `cohort_helpers.py`, `marks_small.csv`, and `registrations_small.csv` are
  byte-identical to both that branch and `origin/feature/test-data`, so one existing shared copy is retained.
- `seed` now includes projects and students; the separate `seed_role1` command
  has been removed. Seeding preserves existing users and is repeatable.
- Missing marks still mean an empty score and a visible import report. This is
  the existing behavior, pending the team's decision and meeting minutes; it
  does not claim agreement with PR #10's stricter behavior.
