from typing import Dict, List
from .cloudFlareClient import CloudFlareClient


def remove_dns_props(record):
    record.pop("meta")
    record.pop("created_on")
    record.pop("modified_on")


def get_zone(zone_name: str) -> Dict[str, List]:

    client = CloudFlareClient()

    try:
        zone = client.get_zone_by_name(zone_name)

        if len(zone) > 0:
            zone_id = zone[0]["id"]

            dns_records = client.get_dns_records(zone_id)

            for record in dns_records:
                remove_dns_props(record)

            return {"zone_id": zone_id, "records": dns_records}

        else:
            raise Exception("Zone not found")

    except Exception as e:
        raise Exception(f'{e}')


def create_record(zone_id: str, record):

    client = CloudFlareClient()

    try:
        new_record = client.create_dns_record(zone_id, record)

        if (new_record):
            remove_dns_props(new_record)

        return new_record

    except Exception as e:
        raise Exception(f'{e}')


def update_record(zone_id: str, record):

    client = CloudFlareClient()

    record_id = record["record_id"]
    record.pop("record_id")

    try:
        new_record = client.update_dns_record(zone_id, record_id, record)

        if (new_record):
            remove_dns_props(new_record)

        return new_record

    except Exception as e:
        raise Exception(f'{e}')


def delete_record(zone_id: str, record_id: str):

    client = CloudFlareClient()

    try:
        return client.delete_dns_record(zone_id, record_id)

    except Exception as e:
        raise Exception(f'{e}')
