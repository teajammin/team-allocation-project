from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    SetPasswordMixin,
    UserCreationForm,
)
from django.core.exceptions import ValidationError

from .cohort import parse_cohort_csv, parse_two_file_cohort
from .models import Student, User


class BootstrapFormMixin:
    """Add Bootstrap's CSS classes to the input widgets of a form."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs['class'] = 'form-check-input'
            else:
                field.widget.attrs['class'] = 'form-control'


class LogInForm(BootstrapFormMixin, AuthenticationForm):
    """Form to log in with a username and password."""


class PasswordForm(BootstrapFormMixin, PasswordChangeForm):
    """Form for a logged in user to change their own password."""

    # Replace Django's new_password1 and new_password2 fields with clearer names.
    new_password1 = None
    new_password2 = None
    new_password, new_password_confirmation = SetPasswordMixin.create_password_fields(
        label1='New password', label2='New password confirmation'
    )
    field_order = ['old_password', 'new_password', 'new_password_confirmation']

    def clean(self):
        self.validate_passwords('new_password', 'new_password_confirmation')
        self.validate_password_for_user(self.user, 'new_password_confirmation')
        return super().clean()

    def save(self, commit=True):
        return self.set_password_and_save(self.user, 'new_password', commit=commit)


class ProfileForm(BootstrapFormMixin, forms.ModelForm):
    """Form for a logged in user to edit their own profile."""

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email']


class UserCreateForm(BootstrapFormMixin, UserCreationForm):
    """Form for a superuser to create a new user, including a password."""

    # Replace Django's password1 and password2 fields with clearer names.
    password1 = None
    password2 = None
    password, password_confirmation = SetPasswordMixin.create_password_fields()

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'is_superuser', 'is_student']

    def validate_passwords(self, password1_field_name='password', password2_field_name='password_confirmation'):
        super().validate_passwords(password1_field_name, password2_field_name)

    def validate_password_for_user(self, user, password_field_name='password_confirmation'):
        super().validate_password_for_user(user, password_field_name)

    def set_password_and_save(self, user, password_field_name='password', commit=True):
        return super().set_password_and_save(user, password_field_name, commit)


class UserUpdateForm(BootstrapFormMixin, forms.ModelForm):
    """Form for a superuser to update the details of any user."""

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'is_superuser', 'is_student']


class CohortUploadForm(BootstrapFormMixin, forms.Form):
    """Accept either a registration/marks pair or the legacy combined CSV."""

    registrations_file = forms.FileField(required=False, label='Registrations CSV')
    marks_file = forms.FileField(required=False, label='Marks CSV')
    cohort_file = forms.FileField(required=False, label='Combined cohort CSV (legacy)')

    def clean(self):
        cleaned = super().clean()
        registrations = cleaned.get('registrations_file')
        marks = cleaned.get('marks_file')
        combined = cleaned.get('cohort_file')
        if cleaned.get('start_empty'):
            if combined or registrations or marks:
                raise ValidationError('To start empty, leave all CSV uploads blank.')
            cleaned['students'] = []
            return cleaned
        if combined and (registrations or marks):
            raise ValidationError('Upload either the two CSV files or a combined CSV, not both.')
        if combined:
            cleaned['students'] = parse_cohort_csv(combined)
        elif registrations and marks:
            report = parse_two_file_cohort(registrations, marks)
            cleaned['students'] = report.students
            cleaned['import_report'] = report
        else:
            raise ValidationError('Upload both registrations and marks CSVs, or one combined cohort CSV.')
        return cleaned


class ProjectForm(CohortUploadForm):
    """Create a project using the shared upload validation."""

    name = forms.CharField(max_length=200, label='Project name')
    start_empty = forms.BooleanField(required=False, label='Start empty for student self-registration')
    field_order = ['name', 'start_empty', 'registrations_file', 'marks_file', 'cohort_file']


class AllocationForm(BootstrapFormMixin, forms.Form):
    """Configure team size and optional post-allocation policy checks."""

    min_team_size = forms.IntegerField(min_value=1, max_value=100, initial=4)
    max_team_size = forms.IntegerField(min_value=1, max_value=100, initial=5)
    check_gender = forms.BooleanField(
        required=False,
        label='Report gender representation findings',
    )
    check_attainment = forms.BooleanField(
        required=False,
        label='Report prior attainment findings',
    )
    max_spread = forms.IntegerField(
        required=False,
        min_value=0,
        max_value=100,
        initial=20,
        label='Maximum within-team c-score spread',
    )

    def __init__(self, *args, students=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.students = students

    def clean(self):
        cleaned_data = super().clean()
        min_size = cleaned_data.get('min_team_size')
        max_size = cleaned_data.get('max_team_size')
        if min_size is not None and max_size is not None and min_size > max_size:
            self.add_error('max_team_size', 'Maximum team size must be at least the minimum.')

        if cleaned_data.get('check_attainment'):
            if cleaned_data.get('max_spread') is None:
                self.add_error('max_spread', 'Enter a maximum spread for the attainment check.')
            if self.students is not None and any(student.c_score is None for student in self.students):
                raise ValidationError(
                    'The attainment check requires a c-score for every student.'
                )
        return cleaned_data


class RegistrationInviteForm(BootstrapFormMixin, forms.Form):
    username = forms.CharField(max_length=150, label='Student account username')

    def clean_username(self):
        username = self.cleaned_data['username']
        try:
            self.student_user = User.objects.get(
                username=username, is_student=True, is_active=True, is_superuser=False, is_staff=False,
            )
        except User.DoesNotExist:
            raise ValidationError('Enter an active student account created by an administrator.')
        return username


class StudentRegistrationForm(BootstrapFormMixin, forms.ModelForm):
    """Only self-reported allocation attributes are writable by students."""

    schedule = forms.ChoiceField(required=False, choices=[('', 'Not disclosed'), ('1', 'Yes'), ('2', 'No')])
    ambition = forms.ChoiceField(required=False, choices=[
        ('', 'Not disclosed'), ('1', 'Exceed workload'), ('2', 'Meet workload'),
    ])

    class Meta:
        model = Student
        fields = ['first_name', 'last_name', 'gender', 'ethnicity']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in ('schedule', 'ambition'):
            self.fields[field].initial = str(self.instance.extra.get(field) or '').split(':')[0].strip()

    def save(self, commit=True):
        student = super().save(commit=False)
        student.extra = dict(student.extra)
        for field in ('schedule', 'ambition'):
            value = self.cleaned_data[field]
            if value:
                student.extra[field] = value
            else:
                student.extra.pop(field, None)
        if commit:
            student.save()
        return student
