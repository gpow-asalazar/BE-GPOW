import os
import uuid
import json
import boto3
import logging
import environ
import pandas as pd
from pathlib import Path
from decimal import Decimal
from datetime import datetime
from botocore.exceptions import ClientError


env = environ.Env()
# reading .env file
environ.Env.read_env()


BASE_DIR = Path(__file__).resolve()


logging.basicConfig(level=logging.ERROR,
                    format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


session = boto3.Session(
    aws_access_key_id=env('AWS_ACCESS_KEY'),
    aws_secret_access_key=env('AWS_ACCESS_SECRET'),
    region_name="us-east-1"
)

dynamodb = session.resource('dynamodb')

# Define table name
table_name = "ZoneCarbonIntensity-vaekxoo2ofeu3di2zt7d3l3moe-prod"
node_carbon_table_name = "NodeCarbonEmission-vaekxoo2ofeu3di2zt7d3l3moe-prod"
server_carbon_table_name = "ServerEmissionCo2-vaekxoo2ofeu3di2zt7d3l3moe-prod"
server_carbon_table_name_dev = 'ServerEmissionCo2-vaekxoo2ofeu3di2zt7d3l3moe-prod'

# Get table instances
zone_carbon_table = dynamodb.Table(table_name)
node_carbon_table = dynamodb.Table(node_carbon_table_name)
server_carbon_table = dynamodb.Table(server_carbon_table_name)
server_carbon_table_dev = dynamodb.Table(server_carbon_table_name_dev)


current_timestamp = datetime.utcnow().isoformat() + 'Z'


def create_zone_carbon(data):

    try:

        item = {
            'id': str(uuid.uuid4()),
            'region': data['region'],
            'country': data['country'],
            'country_code': data['country_code'],
            'zone': data['zone'],
            'carbon_intensity': data['carbon_intensity'],
            'low_carbon_percentage': data['low_carbon_percentage'],
            'renewable_percentage': data['renewable_percentage'],
            'nuclear': data['nuclear'],
            'geothermal': data['geothermal'],
            'biomass': data['biomass'],
            'coal': data['coal'],
            'wind': data['wind'],
            'solar': data['solar'],
            'hydro': data['hydro'],
            'gas': data['gas'],
            'oil': data['oil'],
            'date': data['date'],
            'period': data['period'],
            'createdAt': current_timestamp,
            'updatedAt': current_timestamp
        }
        response = zone_carbon_table.put_item(
            Item=item
        )
    except ClientError as e:
        logger.error(
            f"error code: {e.response['Error']['Code']}\nError message: {e.response['Error']['Message']}")
    else:
        return "Item created successfully"


def export_zone_carbon_csv_to_dynamo():
    report = os.path.join(
        BASE_DIR.parent, "carbon_five_years_average.csv")
    five_year_average = pd.read_csv(report)

    dict_data = five_year_average.to_dict(orient='records')

    keys_to_decimal = ['carbon_intensity', 'low_carbon_percentage', 'renewable_percentage',
                       'nuclear', 'geothermal', 'biomass', 'coal', 'wind', 'solar', 'hydro', 'gas', 'oil']

    for zone in dict_data:
        for key in keys_to_decimal:
            zone[key] = Decimal(f"{zone[key]}")

    for zone in dict_data:

        create_zone_carbon({**zone, 'date': '', 'period': 'fiveYears'})


def create_node_carbon(data):

    try:

        item = {
            'calc_id': data['calc_id'],
            'zone_id': data['zone_id'],
            'name': data['name'],
            'hostname': data['hostname'],
            'accounts': data['accounts'],
            'type': data['type'],
            'carbon_footprint': data['carbon_footprint'],
            'energy_needed': data['energy_needed'],
            'carbon_footprint_tons': data['carbon_footprint_tons'],
            'carbon_footprint_tons_per_account': data['carbon_footprint_tons_per_account'],
            'co2_footprint_per_day': data['co2_footprint_per_day'],
            'createdAt': current_timestamp,
            'updatedAt': current_timestamp
        }

        if data['cpu_model']:
            item['cpu_model'] = data['cpu_model']

        if data['num_cores']:
            item['num_cores'] = int(data['num_cores'])

        if data['TDP']:
            item['TDP'] = int(data['TDP'])

        if data['ram']:
            item['ram'] = int(data['ram'])

        response = node_carbon_table.put_item(
            Item=item
        )

    except ClientError as e:
        logger.error(
            f"error code: {e.response['Error']['Code']}\nError message: {e.response['Error']['Message']}")
    else:
        return "Item created successfully"


def export_node_carbon_csv_to_dynamo():
    try:
        # Buld dataframe of zones with the data from dynamodb
        zones_data = zone_carbon_table.scan()
        zones_df = pd.DataFrame(zones_data['Items'])

        # rename id to zone_id for the merge
        zones_df = zones_df.rename(columns={'id': 'zone_id'})

        # Only select zone_id to merge en relate zone with noe
        zones_df_selected = zones_df[['region', 'zone_id']]

        nodes_df = pd.read_csv(os.path.join(BASE_DIR.parent, 'servers.csv'))

        # Node carbon emission with zone_id relation from dynamo DB
        nodes_with_zones = pd.merge(nodes_df, zones_df_selected,
                                    on='region', how='left')

        nodes_with_zones = nodes_with_zones.fillna('')

        # Create a dictionary of nodes from dataframe
        nodes_dict = nodes_with_zones.to_dict(orient='records')

        keys_to_decimal = ['carbon_footprint_tons',
                           'carbon_footprint_tons_per_account', 'co2_footprint_per_day']

        for item in nodes_dict:
            for key in keys_to_decimal:
                item[key] = Decimal(f"{item[key]}")

        for node in nodes_dict:
            create_node_carbon(node)

    except ClientError as e:
        logger.error(
            f"error code: {e.response['Error']['Code']}\nError message: {e.response['Error']['Message']}")


def create_server_carbon(data):

    try:

        item = {
            'id': str(uuid.uuid4()),
            'node_calc_id': data['node_calc_id'],
            'server_id': int(data['server']),
            'service_id': int(data['service_id']),
            'userid': int(data['userid']),
            'firstname': data['firstname'],
            'country': data['country'],
            'domain': data['domain'],
            'regdate': data['regdate'],
            'email': data['email'],
            'calculation_date': data['calculation_date'],
            'domainstatus': data['domainstatus'],
            'account_days': int(data['account_days']),
            'carbon_footprint': Decimal(f"{data['carbon_footprint']}"),
            'createdAt': current_timestamp,
            'updatedAt': current_timestamp,
            '__typename': 'ServerEmissionCo2'
        }

        projects = [
            {"projectId": 363, "certificate": "https://climatetrade.s3.amazonaws.com/media/offsets/cancellation_certificates/6a830f7d-06df-4cd5-8489-bfd0df015b2f",
             "description": "The FSM-REDD Project, proposed by Florestal Santa Maria S/A (FSM), is located in Colniza Municipality, Mato Grosso, Brazil. This region is part of the Brazilian Amazon and known as Deforestation Arch, due to the intense deforestation pressure. As an alternative to combat this, FSM-REDD Project estimates the avoidance of 29,923,331 tCO2 throughout 30 years within Fazenda Florestal Santa Maria – private land owned by FSM, comprising 71,714 ha. of native forest. FSM is committed to local socio-environmental development. Project activities encompass a partnership with a neighboring State Park, promoting local initiatives to create fire brigades. Also, FSM will create together with Colniza City Hall, technical forestry schools targeting education of local youngsters.",
             "tons": 14},
            {"projectId": 131, "certificate": "https://climatetrade.s3.amazonaws.com/media/offsets/cancellation_certificates/6a830f7d-06df-4cd5-8489-bfd0df015b2f"}
        ]

        item['projects'] = set(json.dumps(project)
                               for project in projects)

        if data['termination_date']:
            item['termination_Date'] = data['termination_date']

        if data['lastname']:
            item['lastname'] = data['lastname']

        response = server_carbon_table.put_item(
            Item=item
        )

    except ClientError as e:
        logger.error(
            f"error code: {e.response['Error']['Code']}\nError message: {e.response['Error']['Message']}")
    else:
        return "Item created successfully"


def export_server_carbon_csv_to_dynamo():
    try:

        server_accounts = pd.read_csv(os.path.join(
            BASE_DIR.parent, 'server_accounts.csv'))

        nodes_df = pd.read_csv(os.path.join(BASE_DIR.parent, 'servers.csv'))

        # Delete rows when carbon_footprint is empty
        server_accounts = server_accounts.dropna(subset=['carbon_footprint'])

        # Add country to server accounts
        server_accounts = pd.merge(server_accounts, nodes_df[[
                                   'id', 'country']], left_on='server', right_on='id', how='left')

        server_accounts = server_accounts.fillna('')

        # Get only first 20 row. Only for testing
        # server_accounts = server_accounts.head(3)

        # Create a dictionary of nodes from dataframe
        server_accounts_dict = server_accounts.to_dict(orient='records')

        for server in server_accounts_dict:
            create_server_carbon(server)

    except ClientError as e:
        logger.error(
            f"error code: {e.response['Error']['Code']}\nError message: {e.response['Error']['Message']}")


# Uncomment de function to execute
# export_zone_carbon_csv_to_dynamo()
# export_node_carbon_csv_to_dynamo()
# export_server_carbon_csv_to_dynamo()


def update_server_carbon_certificate(item_id, certificate):

    try:
        key = {'id': item_id}

        update_expression = 'SET official_certificate = :official_certificate, updatedAt = :updatedAt'
        expression_attribute_values = {
            ':official_certificate': certificate,
            ':updatedAt': current_timestamp
        }

        response = server_carbon_table_dev.update_item(
            Key=key,
            UpdateExpression=update_expression,
            ExpressionAttributeValues=expression_attribute_values,
            ReturnValues='UPDATED_NEW'
        )

    except ClientError as e:
        logger.error(
            f"Error code: {e.response['Error']['Code']}\nError message: {e.response['Error']['Message']}")
    else:
        return "Item updated successfully"


def get_server_carbon_certificate(item_id):
    try:
        response = server_carbon_table_dev.get_item(
            Key={
                'id': item_id
            }
        )
        if response.get('Item'):
            item = response.get('Item').get('official_certificate')
            return item
        else:
            return None
    except ClientError as e:
        print(f"Error getting item from DynamoDB: {e}")
        return None
