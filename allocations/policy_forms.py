"""Form for building a saved policy's rules."""

from django import forms

from .forms import BootstrapFormMixin
from .policies.registry import policies_to_list
from .policies.attainment import AttainmentPolicy
from .policies.ethnicity import EthnicityPolicy
from .policies.gender import GenderPolicy
from .policies.same_attribute import SameAttributePolicy
from .policies.team_size import TeamSizePolicy

OPTIONAL_RULES = [
    ('gender', 'Gender representation'),
    ('attainment', 'Prior attainment'),
    ('ethnicity', 'Ethnicity diversity'),
    ('same_attribute', 'Same attribute'),
]


class PolicyForm(BootstrapFormMixin, forms.Form):
    name = forms.CharField(max_length=200, label='Policy name')
    is_shared = forms.BooleanField(required=False, label='Share with other staff')
    note = forms.CharField(max_length=200, required=False, label='Note about this version')

    min_team_size = forms.IntegerField(min_value=1, max_value=100, initial=4)
    max_team_size = forms.IntegerField(min_value=1, max_value=100, initial=5)

    use_gender = forms.BooleanField(required=False, label='Use this rule')
    gender_is_hard = forms.BooleanField(required=False, label='Hard rule')
    gender_priority = forms.IntegerField(required=False, min_value=1, label='Priority')

    use_attainment = forms.BooleanField(required=False, label='Use this rule')
    attainment_is_hard = forms.BooleanField(required=False, label='Hard rule')
    attainment_priority = forms.IntegerField(required=False, min_value=1, label='Priority')
    max_spread = forms.IntegerField(required=False, min_value=0, max_value=100, initial=15,
                                    label='Maximum c-score spread')

    use_ethnicity = forms.BooleanField(required=False, label='Use this rule')
    ethnicity_is_hard = forms.BooleanField(required=False, label='Hard rule')
    ethnicity_priority = forms.IntegerField(required=False, min_value=1, label='Priority')

    use_same_attribute = forms.BooleanField(required=False, label='Use this rule')
    same_attribute_is_hard = forms.BooleanField(required=False, label='Hard rule')
    same_attribute_priority = forms.IntegerField(required=False, min_value=1, label='Priority')
    column = forms.CharField(required=False, max_length=100, label='Column name')

    @staticmethod
    def initial_from(policy, rules):
        """Fill the form from a saved policy so it can be edited."""
        initial = {'name': policy.name, 'is_shared': policy.is_shared}
        for rule in rules:
            key = rule['type']
            settings = rule.get('settings', {})
            if key == 'team_size':
                initial['min_team_size'] = settings.get('min_size')
                initial['max_team_size'] = settings.get('max_size')
                continue
            initial[f'use_{key}'] = True
            initial[f'{key}_is_hard'] = rule['is_hard']
            initial[f'{key}_priority'] = rule.get('priority')
            if key == 'attainment':
                initial['max_spread'] = settings.get('max_spread')
            if key == 'same_attribute':
                initial['column'] = settings.get('column')
        return initial

    def clean(self):
        cleaned = super().clean()
        min_size = cleaned.get('min_team_size')
        max_size = cleaned.get('max_team_size')
        if min_size is not None and max_size is not None and min_size > max_size:
            self.add_error('max_team_size', 'Maximum team size must be at least the minimum.')
        if cleaned.get('use_attainment') and cleaned.get('max_spread') is None:
            self.add_error('max_spread', 'Enter a maximum spread for the attainment rule.')
        if cleaned.get('use_same_attribute') and not cleaned.get('column'):
            self.add_error('column', 'Enter the column the same attribute rule should check.')
        return cleaned

    def sections(self):
        """Group the fields so the template can show one box per rule."""
        sections = [
            ('Details', [self['name'], self['is_shared'], self['note']]),
            ('Team size', [self['min_team_size'], self['max_team_size']]),
        ]
        for key, label in OPTIONAL_RULES:
            fields = [self[f'use_{key}'], self[f'{key}_is_hard'], self[f'{key}_priority']]
            if key == 'attainment':
                fields.append(self['max_spread'])
            if key == 'same_attribute':
                fields.append(self['column'])
            sections.append((label, fields))
        return sections

    def _options(self, key):
        return {
            'is_hard': self.cleaned_data[f'{key}_is_hard'],
            'priority': self.cleaned_data[f'{key}_priority'],
        }

    def rules(self):
        """Turn the ticked rules into the list stored on a policy version."""
        data = self.cleaned_data
        policies = [TeamSizePolicy(min_size=data['min_team_size'], max_size=data['max_team_size'])]
        if data['use_gender']:
            policies.append(GenderPolicy(**self._options('gender')))
        if data['use_attainment']:
            policies.append(AttainmentPolicy(max_spread=data['max_spread'], **self._options('attainment')))
        if data['use_ethnicity']:
            policies.append(EthnicityPolicy(**self._options('ethnicity')))
        if data['use_same_attribute']:
            policies.append(SameAttributePolicy(column=data['column'], **self._options('same_attribute')))
        return policies_to_list(policies)
