import environ
import CloudFlare

# Load environment variables
env = environ.Env()
environ.Env.read_env()

# Retrieve CloudFlare API token from environment
CLOUDFLARE_API_TOKEN = env('CLOUDFLARE_API_TOKEN')


class CloudFlareClient:
    def __init__(self):
        # Initialize CloudFlare API with the provided token
        self.api = CloudFlare.CloudFlare(token=CLOUDFLARE_API_TOKEN)

    def handle_api_error(self, e):
        # Handle CloudFlare API errors
        error_message = f"DNS API Error: {e}"
        raise Exception(error_message)

    def get_zone_by_name(self, name):
        try:
            # Attempt to retrieve zone by name
            return self.api.zones.get(params={'name': name})
        except CloudFlare.exceptions.CloudFlareAPIError as e:
            # Handle API errors
            self.handle_api_error(e)

    def get_dns_records(self, zone_id):
        try:
            # Attempt to retrieve DNS records
            return self.api.zones.dns_records.get(zone_id)
        except CloudFlare.exceptions.CloudFlareAPIError as e:
            # Handle API errors
            self.handle_api_error(e)

    def create_dns_record(self, zone_id, record):
        try:
            # Attempt to create DNS record
            return self.api.zones.dns_records.post(zone_id, data=record)
        except CloudFlare.exceptions.CloudFlareAPIError as e:
            # Handle API errors
            self.handle_api_error(e)

    def update_dns_record(self, zone_id, record_id, record):
        try:
            # Attempt to update DNS record
            return self.api.zones.dns_records.patch(zone_id, record_id, data=record)
        except CloudFlare.exceptions.CloudFlareAPIError as e:
            # Handle API errors
            self.handle_api_error(e)

    def delete_dns_record(self, zone_id, record_id):
        try:
            # Attempt to delete DNS record
            return self.api.zones.dns_records.delete(zone_id, record_id)
        except CloudFlare.exceptions.CloudFlareAPIError as e:
            # Handle API errors
            self.handle_api_error(e)
