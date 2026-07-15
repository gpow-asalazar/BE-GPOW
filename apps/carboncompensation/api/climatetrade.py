import requests
import environ

env = environ.Env()
# reading .env file
environ.Env.read_env()


token = env('CLIMATE_TRADE_API_KEY')
baseUrl = env('CLIMATE_TRADE_API_URL')

HEADERS = {
    'Authorization': f"Token {token}"
}


def get_business_projects():
    try:
        response = requests.get(
            url=baseUrl+'projects/business/', headers=HEADERS)
        projects = response.json()

        return projects["results"]

    except requests.RequestException as e:

        print(f"Error getting projects data: {e}")

        return None


def get_project_details(project_id):
    try:
        response = requests.get(
            url=baseUrl+f'projects/{project_id}/', headers=HEADERS)
        project = response.json()

        return project

    except requests.RequestException as e:

        print(f"Error getting projects data: {e}")

        return None


def get_orders(limit=0):
    '''
        Parameters:

        - limit: the max number of orders to retrive
    '''
    try:
        response = requests.get(
            url=baseUrl+f'orders/get/?total={limit}', headers=HEADERS)
        orders = response.json()

        return orders

    except requests.RequestException as e:

        print(f"Error getting projects data: {e}")

        return None


def get_order_details(order_id):

    try:
        response = requests.get(
            url=baseUrl+f'orders/get_one/?id={order_id}', headers=HEADERS)
        order = response.json()

        return order

    except requests.RequestException as e:

        print(f"Error getting projects data: {e}")
