import unittest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from hypothesis import assume, given, strategies as st
from allocations.cohort import parse_marks_csv, parse_two_file_cohort
from allocations.tests.cohort_helpers import (
    csv_upload, marks_upload, reg_upload,)

REG_HEADER = 'first_name,last_name,email,gender,ethnicity\n'
MARKS_HEADER = 'name,email,c-score\n'
ANN = 'Ann,Lee,ann@example.org,1,4\n'
BEN = 'Ben,Ray,ben@example.org,2,0\n'
ANN_MARK = '"Lee,Ann",ann@example.org,70\n'
BEN_MARK = '"Ray,Ben",ben@example.org,65\n'


class BlankLineTests(SimpleTestCase):
    """blank line to be skipped so that the upload is not rejected"""

    @unittest.expectedFailure
    def test_blank_lin_end(self):
        registrations = csv_upload(REG_HEADER + ANN + '\n')
        marks = csv_upload(MARKS_HEADER + ANN_MARK)
        result = parse_two_file_cohort(registrations, marks)
        self.assertEqual(len(result.students), 1)

    @unittest.expectedFailure
    def test_blank_lin_end2(self):
        registrations = csv_upload(REG_HEADER + ANN)
        marks = csv_upload(MARKS_HEADER + ANN_MARK + '\n')
        result = parse_two_file_cohort(registrations, marks)
        self.assertEqual(len(result.students), 1)

    @unittest.expectedFailure
    def test_blank_line_mid(self):
        registrations = csv_upload(REG_HEADER + ANN + '\n' + BEN)
        marks = csv_upload(MARKS_HEADER + ANN_MARK + BEN_MARK)
        result = parse_two_file_cohort(registrations, marks)
        self.assertEqual(len(result.students), 2)


class ScoreTests(SimpleTestCase):
    """check what c-score the mark file accepts"""

    def parse_score(self, score):
        row = {'name': 'Lee, Ann', 'email': 'ann@example.org', 'c-score': score}
        return parse_marks_csv(marks_upload([row]))

    def test_good_score(self):
        for score in ['0', '1', '99', '100', '000', '073', ' 50 ']:
            with self.subTest(score=score):
                result = self.parse_score(score)
                self.assertEqual(result[0]['c_score'], int(score))

    def test_bad_score(self):
        for score in ['101', '1000', '-1', '-0', '+5', '1_0', '7.5',
                      '73.0', 'abc', '5 0']:
            with self.subTest(score=score):
                with self.assertRaises(ValidationError):
                    self.parse_score(score)


class FileQuirkTests(SimpleTestCase):
    """files that are odd for example like excel"""

    def parse(self, registrations_text):
        marks_text = MARKS_HEADER + ANN_MARK
        return parse_two_file_cohort(
            csv_upload(registrations_text), csv_upload(marks_text)
        )

    def test_windows_line_end(self):
        text = (REG_HEADER + ANN).replace('\n', '\r\n')
        self.assertEqual(len(self.parse(text).students), 1)

    def test_no_finale_nLine(self):
        text = (REG_HEADER + ANN).rstrip('\n')
        self.assertEqual(len(self.parse(text).students), 1)

    def test_byte_order_mark(self):
        text = '\ufeff' + REG_HEADER + ANN
        self.assertEqual(len(self.parse(text).students), 1)

    def test_comma_in_quote(self):
        text = REG_HEADER + 'Ann,"Lee, Jr",ann@example.org,1,4\n'
        self.assertEqual(len(self.parse(text).students), 1)

    def test_wrong_num_fileds(self):
        for line in ['Ann,Lee,ann@example.org,1\n',
                     'Ann,Lee,ann@example.org,1,4,9\n',
                     'Ann\n']:
            with self.subTest(line=line):
                with self.assertRaises(ValidationError) as caught:
                    self.parse(REG_HEADER + line)
                message = ' '.join(caught.exception.messages)
                self.assertIn('Row 2', message)


class CrashTest(SimpleTestCase):
    """random input that gives a result or ValidationError, doesn't give a crash"""

    def check(self, registrations, marks):
        try:
            parse_two_file_cohort(registrations, marks)
        except ValidationError:
            pass

    @given(st.binary(max_size=300), st.binary(max_size=300))
    def test_random_bytes(self, first, second):
        self.check(
            SimpleUploadedFile('r.csv', first),
            SimpleUploadedFile('M.csv', second),
        )

    @given(st.text(max_size=200), st.text(max_size=200))
    def test_random_rows_after_header(self, first, second):
        self.check(
            csv_upload(REG_HEADER + first),
            csv_upload(MARKS_HEADER + second),
        )


IDS = st.lists(st.integers(0, 40), unique=True, max_size=15)


def reg_row(number):
    return {
        'first_name': 'Ann',
        'last_name': f'Lee{number}',
        'email': f'user{number}@example.org',
        'gender': '1',
        'ethnicity': '4',
    }


def mark_row(number, shout):
    email = f'user{number}@example.org'
    if shout:
        email = f' {email.upper()} '
    return {'name': f'Lee{number}, Ann', 'email': email, 'c-score': number}


def emails(rows):
    return {row['email'].casefold() for row in rows}


def wanted(numbers):
    return {f'user{number}@example.org' for number in numbers}


class JoinTests(SimpleTestCase):
    """email join works for any mix of registered students and that have been marked"""

    @given(IDS, IDS, st.booleans())
    def test_join_rules(self, registered, marked, shout):
        assume(registered and marked)
        result = parse_two_file_cohort(
            reg_upload([reg_row(n) for n in registered]),
            marks_upload([mark_row(n, shout) for n in marked]),
        )
        no_marks = set(registered) - set(marked)
        marks_only = set(marked) - set(registered)
        self.assertEqual(len(result.students), len(registered))
        self.assertEqual(emails(result.students), wanted(registered))
        self.assertEqual(
            emails(result.registered_without_marks), wanted(no_marks))
        self.assertEqual(emails(result.marks_only), wanted(marks_only))
        for student in result.students:
            number = int(student['email'].split('@')[0][4:])
            if number in marked:
                self.assertEqual(student['c_score'], number)
            else:
                self.assertIsNone(student['c_score'])
