from pyairtable.orm import Model, fields as F

import environ


env = environ.Env()
# reading .env file
environ.Env.read_env()

token = env('AIRTABLE_TOKEN')
