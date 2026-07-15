
from django import forms
from .models import CarbonCompensations


class CarbonCompensationsAdminForm(forms.ModelForm):
    project_id = forms.CharField(label='Project ID', required=False)
    certificate_url = forms.URLField(label='Certificate URL', required=False)
    description = forms.CharField(label='Description', required=False)
    tons = forms.DecimalField(label='Tons', required=False)

    class Meta:
        model = CarbonCompensations
        fields = ['calculation', 'project_id', 'certificate_url',
                  'description', 'tons', 'compensation_date']

    def clean(self):
        cleaned_data = super().clean()
        project_id = cleaned_data.get("project_id")
        certificate_url = cleaned_data.get("certificate_url")
        description = cleaned_data.get("description")
        tons = cleaned_data.get("tons")
        if project_id and certificate_url and description and tons:
            projects_data = {
                'project_id': project_id,
                'certificate_url': certificate_url,
                'description': description,
                'tons': tons
            }
            cleaned_data['projects'] = projects_data
        return cleaned_data
