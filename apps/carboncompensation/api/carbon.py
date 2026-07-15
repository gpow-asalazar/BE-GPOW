import os
import uuid
import json
import environ
import requests
import IP2Location
import pandas as pd
from datetime import datetime
from rest_framework import status
from rest_framework.response import Response
from greenpowbackend.settings.base import ENV
from apps.virtualizorvps.api import virtualizor
from apps.whmcsuser.models import Tblclients
from apps.whmcpanel.models import Tblhosting, Tblservers

API_URL = "https://api-access.electricitymaps.com/2w97h07rvxvuaa1g/"


def emCalls(uri, params):
    """
    Make a call to Electricity maps.

    Parameters:


    Returns:
    - JSON response from the Electricity maps API.
    """
    try:

        response = requests.get(API_URL + uri, params=params,
                                headers={'auth-token': 'gHPtQcWnA1lh8nNMH1MM5Twnr3HGyO6p'})

        response.raise_for_status()  # Raise an exception for HTTP errors
        data = response.json()

        return data

    except (requests.RequestException, ValueError) as e:
        # ValueError captures issues with `response.json()`
        return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


def get_carbon_intensity(latitude, longitude):
    params = {
        'lat': latitude,
        'lon': longitude
    }

    data = emCalls('carbon-intensity/history', params)

    if 'history' in data:

        last_entry = data['history'][-1]
        carbon_intensity = last_entry["carbonIntensity"]

        return carbon_intensity
    else:
        return 0


def get_power_consumption(latitude, longitude):

    params = {
        'lat': latitude,
        'lon': longitude
    }

    data = emCalls('power-breakdown/history', params)

    if 'history' in data:

        last_entry = data['history'][-1]
        low_carbon = last_entry["fossilFreePercentage"]
        renewable = last_entry["renewablePercentage"]

        energy = {
            "low_carbon_percentage": low_carbon,
            "renewable_percentage": renewable
        }

        return energy
    else:

        energy = {
            "low_carbon_percentage": 0,
            "renewable_percentage": 0
        }

        return energy


def build_base_df_server():
    '''
    Build de base template of the server dataframe that will be used for the calculation

    return:

    A dataframe with the servers information and account numbers
    '''

    servers = Tblservers.objects.all()
    accounts = Tblhosting.objects.all()
    clients = Tblclients.objects.all()

    server_list = list(servers.values())
    account_list = list(accounts.values())
    clients_list = list(clients.values())

    df_servers = pd.DataFrame(server_list)
    df_accounts = pd.DataFrame(account_list)
    df_clients = pd.DataFrame(clients_list)

    # Get account that are in a server
    single_accounts = df_accounts.merge(
        df_servers, left_on='server', right_on='id', how='inner')

    # Get clients that owns the account
    single_accounts = df_accounts.merge(
        df_clients, left_on="userid", right_on='id', how='inner')

    # Select only necessary columns for accounts
    single_accounts = single_accounts[['id_x', 'userid', 'firstname', 'lastname', 'email', 'server', 'domain', 'regdate',
                                      'termination_date', 'domainstatus']]

    # Add the calculation date column
    single_accounts['calculation_date'] = datetime.today().strftime('%Y-%m-%d')

    # Convertir las columnas de texto a datetime
    single_accounts['regdate'] = pd.to_datetime(single_accounts['regdate'])
    single_accounts['termination_date'] = pd.to_datetime(
        single_accounts['termination_date'])
    single_accounts['calculation_date'] = pd.to_datetime(
        single_accounts['calculation_date'])

    # Calcular la columna 'account_days'
    single_accounts['account_days'] = single_accounts.apply(lambda row:
                                                            (row['termination_date'] -
                                                             row['regdate']).days
                                                            if pd.notnull(row['termination_date'])
                                                            else (row['calculation_date'] - row['regdate']).days,
                                                            axis=1)

    # rename id_x column name to account_id.
    single_accounts = single_accounts.rename(columns={'id_x': 'service_id'})

    single_accounts.to_csv('server_accounts.csv',
                           encoding='utf-8', index=False)
    # Agrupar df_accounts por la columna 'server' y contar los registros para cada servidor
    count_accounts = df_accounts.groupby(
        'server').size().reset_index(name='accounts')

    # Unir el resultado a df_servers por el id del servidor
    df_servers = df_servers.merge(
        count_accounts, left_on='id', right_on='server', how='left').drop('server', axis=1)

    # Rellenar NaN con 0 en la columna 'accounts'
    df_servers['accounts'].fillna(0, inplace=True)
    df_servers['accounts'] = df_servers['accounts'].astype(int)

    # Lista de columnas deseadas
    desired_columns = ['id', 'name', 'ipaddress', 'hostname', 'accounts',
                       'username', 'password', 'accesshash', 'type']

    # Filtrar el DataFrame para mantener solo las columnas deseadas
    df_servers = df_servers[desired_columns]

    # add other columns
    # df_servers['cpu_model'] = pd.NA
    # df_servers['num_cores'] = pd.NA
    # df_servers['TDP'] = pd.NA
    # df_servers['ram'] = pd.NA
    df_servers['country'] = pd.NA
    df_servers['country_code'] = pd.NA
    df_servers['region'] = pd.NA
    df_servers['latitude'] = pd.NA
    df_servers['longitude'] = pd.NA
    df_servers['carbon_footprint'] = pd.NA
    df_servers['energy_needed'] = pd.NA
    # Create uniques id for each node calculation
    df_servers['calc_id'] = [str(uuid.uuid4()) for _ in range(len(df_servers))]

    return df_servers


def set_server_location_hardware(df_servers):
    '''
    Look for the server location by IP location.  Attach hardware specs of ech server: cpu model, cpu num_cores ram, TDP.
    '''

    binPath = os.path.abspath('IP2LOCATION-LITE-DB5.BIN')

    # https://www.ip2location.com/development-libraries/ip2location/python
    # https://lite.ip2location.com/database-download
    ip_database = IP2Location.IP2Location(binPath)

    for index, row in df_servers.iterrows():
        if (row['ipaddress']):

            # Get the server country and by IP Geolocation
            location = ip_database.get_all(row['ipaddress'])

            # Get location date of the server
            if (location):
                df_servers.at[index, 'country'] = location.country_long
                df_servers.at[index,
                              'country_code'] = location.country_short
                df_servers.at[index, 'region'] = location.region
                df_servers.at[index, 'latitude'] = location.latitude
                df_servers.at[index, 'longitude'] = location.longitude

            # if the server is in virtualizor
            # if (row['type'] == 'virtualizor'):
            #     server_info = virtualizor.get_server_info(row['ipaddress'])
            #     server_id = server_info['servs'][0]['serid']
            #     hardware_specs = virtualizor.get_hardware_info(server_id)
            #     cpu_model = hardware_specs['usage']['cpu']['cpumodel']
            #     ram = hardware_specs['usage']['ram']['limit']
            #     # ram capacity comes in mb. Convert to GB
            #     ram = int(int(ram) / 1000)
            #     df_servers.at[index, 'cpu_model'] = cpu_model
            #     df_servers.at[index, 'ram'] = ram
            #     # Fixed for testing
            #     df_servers.at[index, 'num_cores'] = 14
            #     df_servers.at[index, 'TDP'] = 145

    df_servers['coordinates'] = df_servers['longitude'] + \
        df_servers['latitude']

    hardware = pd.read_csv('hardware.csv')
    hardware_of_servers = pd.read_csv('server_hardware.csv')

    server_hardware = hardware_of_servers.merge(
        hardware, left_on='hardware_id', right_on='id', how='left')

    df_servers = pd.merge(df_servers, server_hardware[[
        'server_id', 'cpu_model', 'num_cores', 'TDP', 'ram', 'vcores']], left_on='id', right_on='server_id', how='left').drop('server_id', axis=1)

    return df_servers


def set_carbon_intensity_per_region(df_servers):
    '''
     Retrieve the CSV containing data on the carbon intensity for the past 5 years, broken down by region, and merged it with servers
     dataframe per region.
    '''

    five_year_average = pd.read_csv('carbon_five_years_average.csv')

    # merge dataframe based on region column
    df_servers = pd.merge(df_servers,
                          five_year_average[[
                              'region', 'carbon_intensity', 'low_carbon_percentage', 'renewable_percentage']],
                          on='region',
                          how='left')
    return df_servers


def calculate_energy_needed(ram, carbonIntensity, cores, TDP=0, num_cores=0, node_type='vps'):
    '''
    Calculate the energy needed and the carbon emission of the server.

    parameters:
    - TDP: The TDP of the processor
    - num_cores: The number of cores that has the processor
    - ram: The RAM memory size that has de server. e.g 128 GB
    - carbon_intensity: The carbon intensity of the region where the server

    Returns:
    - server carbon emission during 5 year
    - Electricity needed
    - Units measure


    memoryPower = Power Draw from Memory 
    https://onlinelibrary.wiley.com/doi/10.1002/advs.202100707x

    '''
    # VARIABLES
    memory = ram

    if node_type == 'vps':
        TDP_per_core = TDP / num_cores

    if node_type == 'hosting':
        TDP_per_core = 12

    # CONSTANTS
    runtime = 43800  # Run time in hours during 5 years
    memoryPower = 0.3725
    PUE_used = 1.67  # Power Usage Efficiency
    usageCPU_used = 0.5  # usage factor of the CPU
    PSF_used = 1  # Pragmatic Scaling Factor

    # Calculate energy needed in kWh
    powerNeeded_CPU = PUE_used * cores * TDP_per_core * usageCPU_used
    powerNeeded_memory = PUE_used * (memory * memoryPower)
    powerNeeded = powerNeeded_CPU + powerNeeded_memory
    energyNeeded = runtime * powerNeeded * PSF_used / 1000

    # Carbon emissions: carbonIntensity is in g per kWh, so results in gCO2
    carbonEmissions = energyNeeded * carbonIntensity

    # Decide the unit to show the carbon emission: Tons, Kilograms, Milligrams.
    carbonEmissions_value = carbonEmissions  # in g CO2e
    carbonEmissions_unit = "g"
    # To get the carbon emission always in metric tons
    carbonEmissionsT = carbonEmissions_value / 1e6
    if carbonEmissions_value >= 1e6:
        carbonEmissions_value /= 1e6
        carbonEmissions_unit = "T"
    elif carbonEmissions_value >= 1e3:
        carbonEmissions_value /= 1e3
        carbonEmissions_unit = "kg"
    elif carbonEmissions_value < 1:
        carbonEmissions_value *= 1e3
        carbonEmissions_unit = "mg"

    if (carbonEmissions_value != 0) & ((carbonEmissions_value >= 1e3) | (carbonEmissions_value < 1)):
        text_CE = f"{carbonEmissions_value:,.2e} {carbonEmissions_unit} CO2e"
    else:
        text_CE = f"{carbonEmissions_value:,.2f} {carbonEmissions_unit} CO2e"

    '''
    If the value of energyNeeded_value is greater than or equal to 1,000 kWh, it is converted to megawatt-hour (MWh) by dividing by 1,000.
    If the value is less than 1 kWh, it is converted to watt-hour (Wh) by multiplying by 1,000.
    '''
    energyNeeded_value = energyNeeded  # in kWh
    energyNeeded_unit = "kWh"
    if energyNeeded_value >= 1e3:
        energyNeeded_value /= 1e3
        energyNeeded_unit = "MWh"
    elif energyNeeded_value < 1:
        energyNeeded_value *= 1e3
        energyNeeded_unit = "Wh"

    if (energyNeeded_value != 0) & ((energyNeeded_value >= 1e3) | (energyNeeded_value < 1)):
        text_energyNeeded = f"{energyNeeded_value:,.2e} {energyNeeded_unit}"
    else:
        text_energyNeeded = f"{energyNeeded_value:,.2f} {energyNeeded_unit}"

    return {"carbon_footprint": text_CE, "energy_needed": text_energyNeeded, "carbon_emission_tons": carbonEmissionsT}


def apply_carbon_calculation(df_servers):
    def apply_function(row):
        if pd.notna(row['TDP']) and pd.notna(row['num_cores']) and pd.notna(row['carbon_intensity']) and pd.notna(row['ram']):

            # If number of virtual cores is > than physical cores, use physical cores for the calculation, otherwise use virtual cores
            if pd.notna(row['vcores']):
                cores = row['num_cores'] if row['vcores'] > row['num_cores'] else row['vcores']
            else:
                cores = row['num_cores']

            return calculate_energy_needed(
                TDP=row['TDP'],
                num_cores=row['num_cores'],
                carbonIntensity=row['carbon_intensity'],
                ram=row['ram'],
                cores=cores
            )
        else:

            '''
                If is share hosting we use the average values:
                1GB ram per number of accounts
                TDP per core = 12
                num_cores: 1 physic cores
            '''

            ram = 1 * row['accounts']

            return calculate_energy_needed(
                carbonIntensity=row['carbon_intensity'],
                ram=ram,
                cores=1,
                node_type='hosting'
            )

            # return {"carbon_footprint": 0, "energy_needed": 0, 'carbon_emission_tons': 0}

    df_servers['results'] = df_servers.apply(
        lambda row: apply_function(row), axis=1)

    # divide the result in the respective columns
    df_servers['carbon_footprint'] = df_servers['results'].apply(
        lambda x: x['carbon_footprint'])
    df_servers['energy_needed'] = df_servers['results'].apply(
        lambda x: x['energy_needed'])
    # total carbon footprint per node in the las 5 years
    df_servers['carbon_footprint_tons'] = df_servers['results'].apply(
        lambda x: x['carbon_emission_tons'])

    # total carbon footprint per account
    df_servers['carbon_footprint_tons_per_account'] = df_servers['carbon_footprint_tons'] / \
        df_servers['accounts']

    # Calculate co2 footprint per day in 5 years = 1825 days
    df_servers['co2_footprint_per_day'] = df_servers['carbon_footprint_tons_per_account'] / 1825


def calculate_carbon_per_account(df_servers):
    # Read csv of accounts related to servers generated in step 1
    server_accounts = pd.read_csv('server_accounts.csv')

    server_and_accounts = server_accounts.merge(
        df_servers, left_on='server', right_on='id', how='left')

    # Calculate carbon footprint per account
    server_accounts['carbon_footprint'] = server_and_accounts['co2_footprint_per_day'] * \
        server_and_accounts['account_days']

    # Relate the calculation of the node with the server by adding the calculation id
    server_accounts['node_calc_id'] = server_and_accounts['calc_id']

    server_accounts.to_csv('server_accounts.csv',
                           encoding='utf-8', index=False)


def cleanup_dataframe(df_servers):
    columns_to_remove = ['username', 'password', 'ipaddress',
                         'accesshash', 'latitude', 'longitude', 'coordinates', 'results']
    df_servers = df_servers.drop(columns=columns_to_remove)

    return df_servers


# CODE to get carbon intensity from electricity maps API for each server
'''
# Temporary store carbon intensity, energy consumption, latitude and longitude
temp_carbon_data = []

  # check if temp variable already has that coordinates: latitude and longitude
carbon_data_exists = next(
    (item for item in temp_carbon_data if item['coordinates'] == coordinates), None)

if carbon_data_exists is None:

    carbon_intensity = carbon.get_carbon_intensity(
        location.latitude, location.longitude)
    energy_consumption = carbon.get_power_consumption(
        location.latitude, location.longitude)

    # Insert carbon data in temp variable if not exist
    temp_carbon_data.append({'coordinates': f'{location.longitude}{location.latitude}',
                            'carbon_intensity': carbon_intensity, **energy_consumption})

'''
