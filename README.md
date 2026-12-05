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
