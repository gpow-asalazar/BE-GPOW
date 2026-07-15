import os
import uuid
import json
import boto3
import logging
import pandas as pd
from pathlib import Path
from decimal import Decimal
from datetime import datetime
from botocore.exceptions import ClientError

BASE_DIR = Path(__file__).resolve()

# session = boto3.Session(
#     aws_access_key_id="",
#     aws_secret_access_key="",
#     region_name="us-east-1"
# )

# dynamodb = session.resource('dynamodb')

# Define table name
server_carbon_table_name = "ServerEmissionCo2-vaekxoo2ofeu3di2zt7d3l3moe-prod"


# Get table instances
# server_carbon_table = dynamodb.Table(server_carbon_table_name)


# def delete_repeated_calculations():
#     df = pd.read_csv(os.path.join(
#         BASE_DIR.parent, 'to_delete.csv'))

#     for index, row in df.iterrows():
#         record_id = row['id']

#         server_carbon_table.delete_item(
#             Key={
#                 'id': record_id
#             }
#         )
#         print(f"Registro con ID {record_id} eliminado correctamente.")


# delete_repeated_calculations()

# print("Todos los registros han sido eliminados.")
