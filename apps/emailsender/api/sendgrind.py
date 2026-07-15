import json
import environ
import datetime
from rest_framework import status
from django.template import Context
from django.template.loader import get_template
from rest_framework.response import Response


# SENDGRID IMPORTS

from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
env = environ.Env()
# reading .env file
environ.Env.read_env()

SENDGRID_API_KEY = env('SENDGRID_API_KEY')
PLATFORM_URL = env('PLATFORM_BASE_URL')
FROM_EMAIL = env('SENDGRID_FROM_EMAIL')

sg = SendGridAPIClient(SENDGRID_API_KEY)


def get_email_template(templateName, variables):
    email_template = get_template(templateName)
    new_context = {
        "company_domain": PLATFORM_URL,
        "company_logo_url": "https://secure.greenpow.cloud/assets/img/logo.png",
        **variables
    }

    email_template = email_template.render(new_context)

    return email_template


def send_invite_email(to_email, client_name, token):

    context = {
        "client_name": client_name,
        "url": f"{PLATFORM_URL}/invite/{token}",
    }

    email_html = get_email_template('send_invitation.html', context)
    message = Mail(
        from_email=FROM_EMAIL,
        to_emails=to_email,
        subject='Greenpow Cloud Services ( Greenpow CR SA) has sent you an invite',
        html_content=email_html)

    try:
        response = sg.send(message)
        print(response.body, response.status_code)
        if response.status_code == 202:
            return 'success'

    except Exception as e:
        print(e.message)
        return 'error'
