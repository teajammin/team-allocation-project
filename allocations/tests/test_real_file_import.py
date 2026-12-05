from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from allocations.cohort import parse_two_file_cohort
from allocations.tests.test_sample_files import SAMPLES, read_rows


def upload(file_name):
    """open sample file like the real upload page"""
    return SimpleUploadedFile(file_name, (SAMPLES / file_name).read_bytes())


def import_pair(registrations_name, marks_name):
    return parse_two_file_cohort(upload(registrations_name),
                                 upload(marks_name))


def by_email(rows, make_value):
    """dictionary from low case email to value from row"""
    return {row['email'].strip().casefold(): make_value(row)
            for row in rows}


class RealFileImportTest(SimpleTestCase):
    """real 300 row files which will go through the 2 file import"""

    def setUp(self):
        self.result = import_pair('sample_registrations_file.csv',
                                  'sample_marks_file.csv')

    def test_counts_and_no_mismatches(self):
        self.assertEqual(len(self.result.students), 300)
        self.assertEqual(len(self.result.registered_without_marks), 0)
        self.assertEqual(len(self.result.marks_only), 0)

    def test_scores_match(self):
        scores = by_email(
            read_rows('sample_marks_file.csv'), lambda r: int(r['c-score']))
        for student in self.result.students:
            with self.subTest(email=student['email']):
                key = student['email'].casefold()
                self.assertEqual(student['c_score'], scores[key])

    def test_names_from_registrations(self):
        names = by_email(
            read_rows('sample_registrations_file.csv'),
            lambda r: (r['first_name'].strip(), r['last_name'].strip()))
        for student in self.result.students:
            with self.subTest(email=student['email']):
                key = student['email'].casefold()
                full = (student['first_name'], student['last_name'])
                self.assertEqual(full, names[key])


class SmallPairTest(SimpleTestCase):
    """12 row pair with all mismatches from requirements change"""

    def test_small_pair_counts(self):
        result = import_pair('registrations_small.csv', 'marks_small.csv')
        with_marks = [s for s in result.students if s['c_score'] is not None]
        self.assertEqual(len(result.students), 12)
        self.assertEqual(len(with_marks), 10)
        self.assertEqual(len(result.registered_without_marks), 2)
        self.assertEqual(len(result.marks_only), 2)
