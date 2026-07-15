import requests
import json
import environ

env = environ.Env()
# reading .env file
environ.Env.read_env()

PAYPAL_BASE_URL = env('PAYPAL_URL')
PAYPAL_CLIENT_ID = env('PAYPAL_CLIENT_ID')
PAYPAL_SECRET = env('PAYPAL_CLIENT_SECRET')


class PayPalAPI:
    def __init__(self, client_id, client_secret):
        self.base_url = PAYPAL_BASE_URL
        self.client_id = client_id
        self.client_secret = client_secret
        self.access_token = self._get_access_token()

    def _get_access_token(self):
        url = f"{self.base_url}/v1/oauth2/token"
        headers = {
            "Accept": "application/json",
        }
        data = {
            "grant_type": "client_credentials",
        }
        response = requests.post(url, auth=(
            self.client_id, self.client_secret), data=data, headers=headers)
        if response.status_code == 200:
            return json.loads(response.text)["access_token"]
        else:
            raise Exception(f"Error getting access token: {response.text}")

    # to make get request call make_request
    def make_request(self, endpoint, method="GET", data=None):
        url = f"{self.base_url}{endpoint}"

        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

        response = requests.request(method, url, json=data, headers=headers)

        if response.status_code == 200:
            return json.loads(response.text)
        else:
            raise Exception(f"Error making request: {response.text}")

    def post_request(self, endpoint, data=None):
        return self.make_request(endpoint, method="POST", data=data)

    def put_request(self, endpoint, data=None):
        return self.make_request(endpoint, method="PUT", data=data)

    def delete_request(self, endpoint):
        return self.make_request(endpoint, method="DELETE")


client_id = PAYPAL_CLIENT_ID
client_secret = PAYPAL_SECRET


def get_product_detail(product_id):
    paypal_api = PayPalAPI(client_id, client_secret)

    try:

        product_details = paypal_api.make_request(
            f"/v1/catalogs/products/{product_id}")

        return product_details
    except Exception as e:
        print(f"Error: {e}")
