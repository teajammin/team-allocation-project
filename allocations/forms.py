from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    SetPasswordMixin,
    UserCreationForm,
)
from django.core.exceptions import ValidationError

from .cohort import (
    merge_registrations_and_marks,
    parse_cohort_csv,
    parse_marks_csv,
    parse_registrations_csv,
)
from .models import User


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


class CohortImportMixin:
    """Validate two-file (registrations + marks) or single-file cohort CSV uploads."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.missing_marks = []
        self.unmatched_marks = []

    def _clean_cohort_uploads(self, cleaned_data):
        registrations_file = cleaned_data.get('registrations_file')
        marks_file = cleaned_data.get('marks_file')
        cohort_file = cleaned_data.get('cohort_file')

        using_two_files = bool(registrations_file or marks_file)
        if cohort_file and using_two_files:
            raise ValidationError(
                'Upload either separate registrations and marks CSV files or a single cohort CSV, not both.'
            )

        if cohort_file:
            try:
                cleaned_data['students'] = parse_cohort_csv(cohort_file)
            except ValidationError as error:
                self.add_error('cohort_file', error)
            cleaned_data['unmatched_marks'] = []
            return cleaned_data

        if not registrations_file:
            self.add_error('registrations_file', 'This field is required.')
        if not marks_file:
            self.add_error('marks_file', 'This field is required.')
        if not registrations_file or not marks_file:
            return cleaned_data

        registrations = None
        marks = None
        try:
            registrations = parse_registrations_csv(registrations_file)
        except ValidationError as error:
            self.add_error('registrations_file', error)

        try:
            marks = parse_marks_csv(marks_file)
        except ValidationError as error:
            self.add_error('marks_file', error)

        if registrations is None or marks is None:
            return cleaned_data

        result = merge_registrations_and_marks(registrations, marks)
        self.missing_marks = result.missing_marks
        self.unmatched_marks = result.unmatched_marks
        if result.missing_marks:
            self.add_error(
                None,
                'One or more registered students are missing from the marks file. '
                'Add their c-scores to the marks file and upload both files again.',
            )
            return cleaned_data

        cleaned_data['students'] = result.students
        cleaned_data['unmatched_marks'] = result.unmatched_marks
        return cleaned_data


class ProjectForm(CohortImportMixin, BootstrapFormMixin, forms.Form):
    """Create a project with an initial, validated student cohort."""

    name = forms.CharField(max_length=200, label='Project name')
    registrations_file = forms.FileField(label='Student registrations CSV', required=False)
    marks_file = forms.FileField(label='Department marks CSV', required=False)
    cohort_file = forms.FileField(label='Cohort CSV', required=False)

    def clean(self):
        return self._clean_cohort_uploads(super().clean())


class CohortUploadForm(CohortImportMixin, BootstrapFormMixin, forms.Form):
    """Validate a replacement cohort before changing the project."""

    registrations_file = forms.FileField(label='Student registrations CSV', required=False)
    marks_file = forms.FileField(label='Department marks CSV', required=False)
    cohort_file = forms.FileField(label='Cohort CSV', required=False)

    def clean(self):
        return self._clean_cohort_uploads(super().clean())


class AllocationForm(BootstrapFormMixin, forms.Form):
    """Configure team size and optional allocation optimization policies."""

    saved_policy = forms.ModelChoiceField(
        queryset=None,
        required=False,
        empty_label='None, use the options below',
        label='Use a saved policy',
    )
    min_team_size = forms.IntegerField(min_value=1, max_value=100, initial=4)
    max_team_size = forms.IntegerField(min_value=1, max_value=100, initial=5)
    check_gender = forms.BooleanField(
        required=False,
        label='Optimize gender representation',
    )
    check_attainment = forms.BooleanField(
        required=False,
        label='Optimize prior attainment balance',
    )
    max_spread = forms.IntegerField(
        required=False,
        min_value=0,
        max_value=100,
        initial=15,
        label='Maximum within-team c-score spread',
    )

    def __init__(self, *args, students=None, saved_policies=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.students = students
        if saved_policies is None:
            del self.fields['saved_policy']
        else:
            self.fields['saved_policy'].queryset = saved_policies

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
