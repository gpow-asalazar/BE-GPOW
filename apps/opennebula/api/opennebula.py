import pyone
import environ
import datetime
import boto3
from xml.sax.saxutils import escape

from apps.opennebula.models import OneVmZone
from apps.whmcpanel.models import Tblservers

env = environ.Env()
environ.Env.read_env()

OPENNEBULA_USER = env("OPENNEBULA_USER")
OPENNEBULA_API_TOKEN = env("OPENNEBULA_API_TOKEN")
ONE_VMS_TABLE_NAME = env("DYNAMO_ONE_VMS_TABLE_NAME")

s3 = boto3.client(
    "s3",
    aws_access_key_id=env("AWS_ACCESS_KEY"),
    aws_secret_access_key=env("AWS_ACCESS_SECRET"),
)

dynamo_session = boto3.Session(
    aws_access_key_id=env("AWS_ACCESS_KEY"),
    aws_secret_access_key=env("AWS_ACCESS_SECRET"),
    region_name="us-east-1",
)

dynamodb = dynamo_session.resource("dynamodb")
one_vm_table = dynamodb.Table(ONE_VMS_TABLE_NAME)


class OpenNebulaClient:
    def __init__(self, base_url):
        self.one = pyone.OneServer(
            base_url,
            session=f"{OPENNEBULA_USER}:{OPENNEBULA_API_TOKEN}",
            https_verify=False,
        )

    def get_vps_details(self, vm_id):
        vm_info = self.one.vm.info(vm_id)
        data = {
            "name": vm_info.NAME,
            "state": vm_info.STATE,
            "id": vm_info.ID,
            "arch": vm_info.TEMPLATE["OS"]["ARCH"],
            "public_ipv4": vm_info.TEMPLATE["NIC"]["EXTERNAL_IP"],
            "disk": {
                "size": vm_info.TEMPLATE["DISK"]["SIZE"],
                "image": vm_info.TEMPLATE["DISK"]["IMAGE"],
            },
        }
        return data

    def add_ssh_key(self, vm_id, ssh_key):

        vm_template = f'CONTEXT=[SSH_PUBLIC_KEY="{ssh_key}"]'
        response = self.one.vm.updateconf(vm_id, vm_template, 1)
        return response

    def get_vps_last_monitoring_record(self, vm_id):
        vm_stats = self.one.vm.monitoring(vm_id, True)
        monitoring_length = len(vm_stats.MONITORING)
        if monitoring_length == 0:
            return {}
        last_monitoring_record = vm_stats.MONITORING[monitoring_length - 1]
        first_disk = list(
            filter(lambda disk: disk.ID == 0, last_monitoring_record.DISK_SIZE)
        )
        vm_dict = {
            "used_disk": first_disk[0].SIZE,
            "used_cpu": last_monitoring_record.CPU,
            "download_speed": last_monitoring_record.NETTX,
            "upload_speed": last_monitoring_record.NETRX,
        }
        return vm_dict

    def get_vps_monitoring(self, vm_id, date_str=None):
        vm_stats = self.one.vm.monitoring(vm_id, True)
        monitoring_length = len(vm_stats.MONITORING)
        if monitoring_length == 0:
            return {}
        if date_str:
            year = int(date_str[:4])
            month = int(date_str[4:6])
            date_start = datetime.datetime(year, month, 1).timestamp()
            next_month = month % 12 + 1
            year_adjusted = year + (month // 12)
            date_end = datetime.datetime(year_adjusted, next_month, 1).timestamp()
        else:
            date_start = None
            date_end = None

        monitoring_data = []
        for record in vm_stats.MONITORING:
            if date_start and not (date_start <= record.TIMESTAMP < date_end):
                continue
            disk_info = {}
            for disk in getattr(record, "DISK_SIZE", []):
                if getattr(disk, "ID", None) == 0:
                    disk_info = {"SIZE": getattr(disk, "SIZE", None)}
                    break

            # Safe get for all fields, default to 0 or None if not present
            cpu = getattr(record, "CPU", None)
            io_read = getattr(record, "DISKRDBYTES", None)
            io_write = getattr(record, "DISKWRBYTES", None)
            memory = getattr(record, "MEMORY", None)
            net_in = getattr(record, "NETTX", None)
            net_out = getattr(record, "NETRX", None)
            disk_size = disk_info.get("SIZE", None)

            # Only add if at least one metric is present (skip empty records)
            if any([cpu, io_read, io_write, memory, net_in, net_out, disk_size]):
                monitoring_data.append(
                    {
                        "vpsid": getattr(record, "ID", None),
                        "cpu": cpu,
                        "io_read": (
                            (io_read / (1024 * 1024)) if io_read is not None else None
                        ),
                        "io_write": (
                            (io_write / (1024 * 1024)) if io_write is not None else None
                        ),
                        "disk": disk_size,
                        "ram": (memory / 1024) if memory is not None else None,
                        "net_in": net_in,
                        "net_out": net_out,
                        "time": getattr(record, "TIMESTAMP", None),
                    }
                )
        return monitoring_data

    def update_one_hostname(self, input):
        result = self.one.vm.rename(input["one_vm_id"], input["new_hostname"])
        one_context_update = self.one.vm.updateconf(
            input["one_vm_id"],
            {"TEMPLATE": {"CONTEXT": {"SET_HOSTNAME": input["new_hostname"]}}},
            1,
        )
        one_usr_template_update = self.one.vm.update(
            input["one_vm_id"],
            {"TEMPLATE": {"HOSTNAME": input["new_hostname"]}},
            1,
        )
        if result and one_usr_template_update and one_context_update:
            response = one_vm_table.update_item(
                Key={"id": input["dynamo_vm_id"]},
                UpdateExpression="SET hostname = :new_hostname",
                ExpressionAttributeValues={":new_hostname": input["new_hostname"]},
                ReturnValues="UPDATED_NEW",
            )
            if response:
                return response["Attributes"]["hostname"]
            else:
                return False
        else:
            return False

    def update_one_password(self, vm_id, new_password):
        updated_template = f"""
        CONTEXT=[
            PASSWORD="{new_password}"
        ]
        """.strip()
        response = self.one.vm.updateconf(vm_id, updated_template, 1)
        return bool(response)

    def control_vm_state(self, vm_id, action):
        valid_actions = {
            "terminate-hard",
            "terminate",
            "undeploy-hard",
            "undeploy",
            "poweroff-hard",
            "poweroff",
            "reboot-hard",
            "reboot",
            "hold",
            "release",
            "stop",
            "suspend",
            "resume",
            "resched",
            "unresched",
        }
        if action not in valid_actions:
            return {
                "success": False,
                "vm_id": vm_id,
                "error": f"Invalid action '{action}'.",
                "error_code": 400,
            }
        try:
            result = self.one.vm.action(action, vm_id)
            return {"success": True, "vm_id": vm_id, "error": None, "error_code": None}
        except Exception as e:
            return {
                "success": False,
                "vm_id": vm_id,
                "error": str(e),
                "error_code": getattr(e, "error", None),
            }


def get_opennebula_client_for_vm(dynamo_vm_id):
    """
    Find the actual OpenNebula zone and vm_id using the dynamo_id (DynamoDB id)
    return tuple (client, opennebula_vm_id)
    """
    try:
        one_vm_zone = OneVmZone.objects.select_related("server").get(
            dynamo_id=dynamo_vm_id
        )
        ip_address = one_vm_zone.server.ipaddress
        opennebula_vm_id = one_vm_zone.vm_id
        base_url = f"http://{ip_address}:2633/RPC2"
        return OpenNebulaClient(base_url), opennebula_vm_id
    except OneVmZone.DoesNotExist:
        raise Exception(f"No zone found for DynamoDB id {dynamo_vm_id}")
    except Exception as e:
        raise Exception(f"Error getting zone for the VM: {str(e)}")


# Funciones adaptadas para usar el cliente dinámico


def get_vps_details(dynamo_vm_id):
    client, vm_id = get_opennebula_client_for_vm(dynamo_vm_id)
    return client.get_vps_details(vm_id)


def add_ssh_key(dynamo_vm_id, ssh_key):
    client, vm_id = get_opennebula_client_for_vm(dynamo_vm_id)
    return client.add_ssh_key(vm_id, ssh_key)


def get_vps_last_monitoring_record(dynamo_vm_id):
    client, vm_id = get_opennebula_client_for_vm(dynamo_vm_id)
    return client.get_vps_last_monitoring_record(vm_id)


def get_vps_monitoring(dynamo_vm_id, date_str=None):
    client, vm_id = get_opennebula_client_for_vm(dynamo_vm_id)
    return client.get_vps_monitoring(vm_id, date_str)


def update_one_hostname(input):
    client, vm_id = get_opennebula_client_for_vm(input["one_vm_id"])
    # input["one_vm_id"] ahora es dynamo_id, pero la función interna necesita el vm_id real
    input = input.copy()
    input["dynamo_vm_id"] = input["one_vm_id"]
    input["one_vm_id"] = vm_id
    return client.update_one_hostname(input)


def update_one_password(dynamo_vm_id, new_password):
    client, vm_id = get_opennebula_client_for_vm(dynamo_vm_id)
    return client.update_one_password(vm_id, new_password)


def control_vm_state(dynamo_vm_id, action):
    client, vm_id = get_opennebula_client_for_vm(dynamo_vm_id)
    return client.control_vm_state(vm_id, action)
