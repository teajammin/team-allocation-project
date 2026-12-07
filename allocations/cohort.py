"""Parsing and validation for uploaded student cohort CSV files."""

import csv
from dataclasses import dataclass
import io
import re

from django.core.exceptions import ValidationError
from django.core.validators import validate_email


REQUIRED_COLUMNS = {'first_name', 'last_name', 'email'}
MARKS_REQUIRED_COLUMNS = {'name', 'email', 'c-score'}
KNOWN_COLUMNS = REQUIRED_COLUMNS | {'gender', 'ethnicity', 'c-score'}
GENDER_VALUES = {'0', '1', '2', '3'}
ETHNICITY_VALUES = {'0', '1', '2', '3', '4', '5'}
MAX_UPLOAD_SIZE = 5 * 1024 * 1024


@dataclass(frozen=True)
class CohortMergeResult:
    """Result of matching student registrations with department marks."""

    students: list[dict]
    missing_marks: list[dict]
    unmatched_marks: list[dict]


def parse_cohort_csv(upload):
    """Return validated student dictionaries or raise actionable CSV errors."""
    raw_rows = _read_csv(upload, REQUIRED_COLUMNS)
    return _parse_student_rows(raw_rows, include_score=True)


def parse_registrations_csv(upload):
    """Return validated registration student dictionaries without c-scores."""
    raw_rows = _read_csv(upload, REQUIRED_COLUMNS)
    return _parse_student_rows(raw_rows, include_score=False)


def parse_marks_csv(upload):
    """Return validated department mark dictionaries or raise actionable CSV errors."""
    raw_rows = _read_csv(upload, MARKS_REQUIRED_COLUMNS)
    rows = []
    seen_emails = set()
    errors = []
    for line_number, raw in raw_rows:
        if None in raw:
            errors.append(f'Row {line_number}: has more values than the header.')
            continue
        row = _normalise_row(raw)
        if not any(row.values()):
            errors.append(f'Row {line_number}: is blank.')
            continue

        for field in ('name', 'email'):
            if not row.get(field):
                errors.append(f'Row {line_number}: {field} is required.')

        _validate_email_field(row, line_number, seen_emails, errors)
        score = _score(row, line_number, errors, required=True)
        rows.append({
            'name': row.get('name', ''),
            'email': row.get('email', ''),
            'c_score': score,
        })

    if not rows:
        errors.append('The CSV must contain at least one student.')
    if errors:
        raise ValidationError(errors)
    return rows


def merge_registrations_and_marks(registrations, marks):
    """Match registered students to department marks using email addresses.

    Every registered student is kept; those with no marks row get no c-score and are listed in missing_marks.
    """
    marks_by_email = {
        entry['email'].casefold(): entry
        for entry in marks
    }
    registered_emails = {
        student['email'].casefold()
        for student in registrations
    }

    students = []
    missing_marks = []
    for student in registrations:
        mark = marks_by_email.get(student['email'].casefold())
        students.append({**student, 'c_score': mark['c_score'] if mark else None})
        if mark is None:
            missing_marks.append({
                'first_name': student['first_name'],
                'last_name': student['last_name'],
                'email': student['email'],
            })

    unmatched_marks = [
        {
            'name': entry['name'],
            'email': entry['email'],
        }
        for entry in marks
        if entry['email'].casefold() not in registered_emails
    ]

    return CohortMergeResult(
        students=students,
        missing_marks=missing_marks,
        unmatched_marks=unmatched_marks,
    )


def _read_csv(upload, required_columns):
    if upload.size > MAX_UPLOAD_SIZE:
        raise ValidationError('The CSV must be no larger than 5 MB.')
    if hasattr(upload, 'seek'):
        upload.seek(0)
    try:
        text = upload.read().decode('utf-8-sig')
    except UnicodeDecodeError as error:
        raise ValidationError('The CSV must be encoded as UTF-8.') from error

    try:
        reader = csv.DictReader(io.StringIO(text, newline=''))
        if not reader.fieldnames:
            raise ValidationError('The CSV is empty or has no header row.')
        headers = [header.strip() for header in reader.fieldnames]
        if any(not header for header in headers):
            raise ValidationError('The CSV contains a blank column name.')
        if len(headers) != len(set(headers)):
            raise ValidationError('The CSV contains duplicate column names.')
        missing = required_columns - set(headers)
        if missing:
            raise ValidationError(
                'Missing required columns: ' + ', '.join(sorted(missing)) + '.'
            )
        return list(enumerate(reader, start=2))
    except csv.Error as error:
        raise ValidationError(f'The CSV could not be parsed: {error}') from error


def _parse_student_rows(raw_rows, include_score=True):
    rows = []
    seen_emails = set()
    errors = []
    for line_number, raw in raw_rows:
        if None in raw:
            errors.append(f'Row {line_number}: has more values than the header.')
            continue
        row = _normalise_row(raw)
        if not any(row.values()):
            errors.append(f'Row {line_number}: is blank.')
            continue

        for field in ('first_name', 'last_name', 'email'):
            if not row.get(field):
                errors.append(f'Row {line_number}: {field} is required.')

        _validate_email_field(row, line_number, seen_emails, errors)
        record = {
            'first_name': row.get('first_name', ''),
            'last_name': row.get('last_name', ''),
            'email': row.get('email', ''),
            'gender': _category(row, 'gender', GENDER_VALUES, line_number, errors),
            'ethnicity': _category(row, 'ethnicity', ETHNICITY_VALUES, line_number, errors),
            'c_score': _score(row, line_number, errors) if include_score else None,
            'extra': {
                key: value
                for key, value in row.items()
                if key not in KNOWN_COLUMNS and value
            },
        }
        rows.append(record)

    if not rows:
        errors.append('The CSV must contain at least one student.')
    if errors:
        raise ValidationError(errors)
    return rows


def _normalise_row(raw):
    return {
        (key.strip() if key else key): (value.strip() if value is not None else '')
        for key, value in raw.items()
    }


def _validate_email_field(row, line_number, seen_emails, errors):
    email = row.get('email', '').casefold()
    if not email:
        return
    if email in seen_emails:
        errors.append(f'Row {line_number}: email is duplicated ({row["email"]}).')
    seen_emails.add(email)
    try:
        validate_email(row['email'])
    except ValidationError:
        errors.append(f'Row {line_number}: email is not valid.')


def _category(row, field, allowed_values, line_number, errors):
    value = row.get(field, '')
    match = re.fullmatch(r'([0-9]+)(?:\s*:.*)?', value)
    if match:
        value = match.group(1)
    if not value or value == '0':
        return None
    if value not in allowed_values:
        errors.append(
            f'Row {line_number}: {field} must be one of '
            f'{", ".join(sorted(allowed_values))}.'
        )
        return None
    return value


def _score(row, line_number, errors, required=False):
    value = row.get('c-score', '')
    if not value:
        if required:
            errors.append(f'Row {line_number}: c-score is required.')
        return None
    try:
        score = int(value)
    except ValueError:
        errors.append(f'Row {line_number}: c-score must be an integer from 0 to 100.')
        return None
    if not 0 <= score <= 100:
        errors.append(f'Row {line_number}: c-score must be from 0 to 100.')
        return None
    return score
