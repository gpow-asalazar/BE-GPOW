import os
import json
import environ
import requests
import datetime
import IP2Location
import pandas as pd
from rest_framework import status
from rest_framework.response import Response
from greenpowbackend.settings.base import ENV
from apps.virtualizorvps.api import virtualizor
from apps.whmcpanel.models import Tblhosting, Tblservers

servers = Tblservers.objects.all()
accounts = Tblhosting.objects.all()

server_list = list(servers.values())
account_list = list(accounts.values())

df_servers = pd.DataFrame(server_list)
df_accounts = pd.DataFrame(account_list)

# Get account that are in a server
single_accounts = df_accounts.merge(
    df_servers, left_on='server', right_on='id', how='inner')

# Select only necessary columns for accounts
single_accounts = single_accounts[['id_x', 'userid', 'server', 'regdate',
                                   'domain', 'termination_date', 'domainstatus']]

# rename id_x column name to account_id.
single_accounts = single_accounts.rename(columns={'id_x': 'account_id'})


print(single_accounts)
