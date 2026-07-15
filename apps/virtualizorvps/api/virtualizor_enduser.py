import requests
import hashlib
import random
import environ

env = environ.Env()
# reading .env file
environ.Env.read_env()

IP = env('VIRTUALIZOR_IP')
PASS = env('VIRTUALIZOR_MASTER_PASS')


class VirtualizorEnduserAPI:

    def __init__(self, ip, key, password, port=4083, is_admin=False):
        self.key = key
        self.password = password
        self.ip = ip
        self.port = port
        self.protocol = 'https'
        if port not in {4083, 443}:
            self.protocol = 'http'
        self.is_admin = is_admin

    def _unserialize(self, data):
        var = None
        try:
            var = eval(data)
        except:
            pass
        return var

    def call(self, path, post=None, cookies=None):
        url = f"{self.protocol}://{self.ip}:{self.port}/{path}"
        url += '?' if '?' not in url else '&'

        if self.is_admin:
            key = self.generate_rand_str(8)
            apikey = self.make_apikey(key, self.password)
            url += f'api=serialize&apikey={apikey}&api=json'
        else:
            url += f'api=serialize&apikey={self.key}&apipass={self.password}&api=json'

        try:

            response = requests.post(
                url, data=post, cookies=cookies, verify=False)

            data = response.json()

            return data
        except (requests.RequestException, ValueError) as e:
            return {"error": str(e)}

    def make_apikey(self, key, password):
        return key + hashlib.md5((password + key).encode()).hexdigest()

    def generate_rand_str(self, length):
        characters = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
        rand_str = ''.join(random.choice(characters) for i in range(length))
        return rand_str.lower()

    def dump_variable(self, variable):
        print(variable)


endUserCall = VirtualizorEnduserAPI(
    ip=IP, key='', password=PASS, is_admin=True)


def get_sshkeys(vpsid):

    response = endUserCall.call(path=f'index.php?act=sshkeys&svs={vpsid}')

    return response


def create_sshkey(vpsid, sshkeyname, sshkey):

    response = endUserCall.call(path=f'index.php?act=addsshkey&svs={vpsid}',
                                post={'name': sshkeyname, 'value': sshkey, 'vpsid': vpsid, 'add': 1})
    return response


def apply_sshkeys(vpsid, sshkeysids):
    key_array = [sshkeysids]

    response = endUserCall.call(path=f'index.php?act=sshkeys&svs={vpsid}',
                                post={'ssh_keys[]': key_array, 'addkeyvps': 1})
    return response


def delete_sshkeys(vpsid, sshkey):

    response = endUserCall.call(path=f'index.php?act=sshkeys&svs={vpsid}',
                                post={'delete': sshkey, 'svs': vpsid})

    return response


def install_cpanel(vpsid):

    response = endUserCall.call(path=f'index.php?act=controlpanel&svs={vpsid}',
                                post={'ins': 'cpanel', 'vpsid': vpsid})

    return response


def get_vps_user_logs(vpsid):
    response = endUserCall.call(path=f'index.php?act=logs&svs={vpsid}')

    return response


def get_vps_tasks_logs(vpsid):
    response = endUserCall.call(path=f'index.php?act=ctasks&svs={vpsid}')

    return response
