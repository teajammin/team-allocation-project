from django.core.management.base import BaseCommand
from django.db import transaction

from allocations.models import Project, Student, User

FIRST_NAMES = ['Alice', 'Ben', 'Chloe', 'Daniel', 'Emma', 'Farah', 'George', 'Hana', 'Ivan', 'Jade']
LAST_NAMES = ['Ahmed', 'Brown', 'Chen', 'Doe', 'Evans', 'Garcia', 'Khan', 'Novak', 'Patel', 'Smith']
PASSWORD = 'Allocation123'


class Command(BaseCommand):
    help = 'Fill the database with sample users, projects and students. Run "python manage.py unseed" to remove them.'

    @transaction.atomic
    def handle(self, *args, **options):
        self.create_user('janedoe', 'Jane', 'Doe', is_superuser=True)
        self.create_user('johndoe', 'John', 'Doe')
        for first_name in FIRST_NAMES:
            for last_name in LAST_NAMES:
                username = f'{first_name}.{last_name}'.lower()
                self.create_user(username, first_name, last_name)
        self._seed_cohort('Software Engineering Group Work', 120, 0)
        self._seed_cohort('Data Science Group Work', 60, 1000)
        self.stdout.write(f'The database now contains {User.objects.count()} users.')
        self.stdout.write(f'Log in as "janedoe" (superuser) or "johndoe", with password "{PASSWORD}".')

    def create_user(self, username, first_name, last_name, is_superuser=False):
        if User.objects.filter(username=username).exists():
            return
        User.objects.create_user(
            username=username,
            first_name=first_name,
            last_name=last_name,
            email=f'{username}@example.org',
            password=PASSWORD,
            is_superuser=is_superuser,
            is_staff=is_superuser,
        )

    def _seed_cohort(
        self,
        project_name,
        count,
        offset
    ):
        project, _ = Project.objects.get_or_create(
            name=project_name,
            owner=User.objects.get(username="janedoe"),
        )

        for index in range(1, count + 1):
            number = index + offset

            gender = (
                "1", "2", "3", None
            )[number % 4]

            ethnicity = (
                "1", "2", "3", "4", "5", None
            )[number % 6]

            Student.objects.get_or_create(
                project=project,
                email=f"student{number:04d}@example.com",
                defaults={
                    "first_name": f"Student{number:04d}",
                    "last_name": "Example",
                    "gender": gender,
                    "ethnicity": ethnicity,
                    "c_score": number % 101,
                    "extra": {
                        "programme": (
                            "Computing"
                            if number % 2
                            else "Mathematics"
                        ),
                        "experience": str(number % 4)
                    }
                }
            )
