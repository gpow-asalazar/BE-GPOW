from apps.whmcpanel.models import Tblhosting, Tblservers
from rest_framework.response import Response
import requests
from rest_framework import status


def cpanel_user_session_request(hosting, app, endpoint, soft_params=None, method='get', data=None):
    """
    :param hosting: User hosting
    :param app: The app name to shortcut
    :endpoint: Endpoint route after token without first '/'
    :soft_params: Request params
    :method: Method of request, if it is not provided method is "GET" by default 
    :data: Body of request if this is "POST || PUT"
    """
    if (hosting):
        server = Tblservers.objects.get(id=hosting.server)

        url = f'https://{server.hostname}:2087/json-api/create_user_session'
        params = {'api.version': '1',
                  'user': hosting.username, 'service': 'cpaneld'}

        headers = {
            'Authorization': f'whm {server.username}:{server.accesshash}'}

        if (app is not None):
            params['app'] = app

        session = requests.Session()

        response = session.get(url, params=params, headers=headers)

        if not response.ok:
            return Response(f"Request error: {response.text}", status=status.HTTP_400_BAD_REQUEST)

        decoded_response = response.json()

        if 'data' in decoded_response:

            session_url = decoded_response['data']['url']
            token = decoded_response['data']['cp_security_token']

            response = session.get(session_url, allow_redirects=False)

            session.cookies = response.cookies
            sof_url = f"https://{server.hostname}:2083{token}/{endpoint}"

            if soft_params is not None:
                soft_params = soft_params
            else:
                soft_params = ''

            def get_method():
                return session.get(sof_url, params=soft_params)

            def post_method():
                return session.post(sof_url, data=data, verify=False)

            def put_method():
                return session.put(sof_url, data=data, verify=False)

            def delete_method():
                return session.delete(sof_url, params=soft_params)

            def switch_case(argument):
                switch = {
                    'post': post_method,
                    'put': put_method,
                    'delete': delete_method
                }
                func = switch.get(argument, get_method)
                return func()

            request = switch_case(method)

            return request
        else:
            return Response({"message": 'Server or controll panel error'}, status=status.HTTP_200_OK)
