import environ
import datetime
import requests
from pyairtable import Api, Base, metadata
from pyairtable.formulas import match


env = environ.Env()
# reading .env file
environ.Env.read_env()

token = env('AIRTABLE_TOKEN')
DATABASE = env('AIRTABLE_DATABASE')
FEEDBACK_TABLE = env('AIRTABLE_FEEDBACK_TABLE')
AFFILIATE_TABLE = env('AIRTABLE_AFFILIATE_TABLE')
MIGRATE_REQUEST_TABLE = env('AIRTABLE_MIGRATE_REQUEST_TABLE')
PARTNERSHIP_REQUEST_TABLE = env('AIRTABLE_PARTNERSHIP_REQUEST_TABLE')


api = Api(token)
feedback_table = api.table(DATABASE, FEEDBACK_TABLE)
affiliate_table = api.table(DATABASE, AFFILIATE_TABLE)
migrate_request_table = api.table(DATABASE, MIGRATE_REQUEST_TABLE)
partnership_request_table = api.table(DATABASE, PARTNERSHIP_REQUEST_TABLE)


'''
    Get client feedback by email
'''


def get_feedback_table(client_email):

    try:
        formula = match({"client_email": client_email})
        client_feedback = feedback_table.first(formula=formula)

        if 'id' in client_feedback:
            feedback = {**client_feedback['fields'],
                        "createdAt": client_feedback['createdTime']}
        else:
            feedback = None

        return feedback

    except Exception as e:
        print(f"Error creating feedback: {e}")
        return None


def create_feedback(feedback_data):
    try:
        record_created = feedback_table.create(feedback_data)
        return record_created
    except Exception as e:
        print(f"Error creating feedback: {e}")
        return None

'''
    Get client affiliation by clientId
'''
def get_affiliate_table(client_id):

    try:
        formula = match({"clientId": client_id})
        client_affiliate = affiliate_table.first(formula=formula)

        if client_affiliate:
            records = [
                client_affiliate
            ]

        else:
            records = False

        return records

    except Exception as e:
        print(f"Error getting affiliate: {e}")
        return None


def create_affiliate(affiliate_data):
    try:
        record_created = affiliate_table.create(affiliate_data)
        return record_created
    except Exception as e:
        print(f"Error creating affiliate: {e}")
        return None

'''
    Get any table schema by name
'''

def get_table_schema(table_name):

    try:
        table = api.table(DATABASE, table_name)
        metadata_res = metadata.get_table_schema(table)
        return metadata_res

    except Exception as e:
        print(f"Error getting table: {e}")
        return None


def create_migration_request(migration_data):
    try:
        migrate_record_created = migrate_request_table.create(migration_data)
        return migrate_record_created
    except Exception as e:
        print(f"Error creating migration record: {e}")
        return None


def create_partnership_request(partnership_data):
    try:

        partnership_record_created = partnership_request_table.create(
            partnership_data)
        return partnership_record_created

    except Exception as e:

        print(f"Error creating partnership record: {e}")
        return None

'''
    Get user partnership by clientId
'''
def get_partnership_record(client_id):

    try:
        formula = match({"clientId": client_id})
        client_partnership = partnership_request_table.first(formula=formula)

        if client_partnership:
            records = [
                client_partnership
            ]

        else:
            records = False

        return records

    except Exception as e:
        print(f"Error getting affiliate: {e}")
        return None
