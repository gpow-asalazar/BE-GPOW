from rest_framework import status
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_cognito_jwt import JSONWebTokenAuthentication
from apps.airtable.api import airtable


def checkAirtableRequireFields(required_fields, request_data):
    missing_fields = [
        field for field in required_fields if field not in request_data]

    if missing_fields:
        return {'error': f'Missing required parameters: {", ".join(missing_fields)}'}

    else:
        data = {field: request_data[field] for field in required_fields}
        return data


class FeedbackTableApiview(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def get(self, request):

        client_email = request.user.email

        feedback = airtable.get_feedback_table(client_email)

        return Response(feedback, status=status.HTTP_200_OK)

    def post(self, request):

        required_fields = ["overall_satisfaction", "pricing_value",
                           "ease_of_use", "recommendation", "client_name"]
        client_email = request.user.email

        # Check if required fields are present in the request data
        if not all(field in request.data for field in required_fields):
            missing_fields = ", ".join(
                [field for field in required_fields if field not in request.data])
            return Response({'error': f'Missing required parameters: {missing_fields}'}, status=status.HTTP_400_BAD_REQUEST)

        overall_satisfaction, pricing_value, ease_of_use, recommendation, client_name = (
            request.data[field] for field in required_fields)

        # Optional parameter
        desired_features = request.data.get('desired_features', '')
        confusing_aspects = request.data.get('confusing_aspects', '')
        comments = request.data.get('comments', '')

        data = {
            "client_email": client_email,
            "overall_satisfaction": overall_satisfaction,
            "desired_features": desired_features,
            "pricing_value": pricing_value,
            "ease_of_use": ease_of_use,
            "confusing_aspects": confusing_aspects,
            "recommendation": recommendation,
            "client_name": client_name,
            "comments": comments
        }

        new_record = airtable.create_feedback(data)

        if (new_record):
            return Response(new_record, status=status.HTTP_200_OK)

        else:
            return Response({'error': 'An error occurred when trying to add your feedback. Please try again.'})


class AffiliateTableApiview(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def get(self, request, client_id):

        if client_id:
            affiliate = airtable.get_affiliate_table(client_id)
            if (affiliate):
                return Response({"records": affiliate}, status=status.HTTP_200_OK)
            else:
                return Response({False}, status=status.HTTP_200_OK)
        else:
            return Response({'error': f'Missing required parameters: {client_id}'}, status=status.HTTP_400_BAD_REQUEST)

    def post(self, request):
        required_fields = [
            "client_name", "clientId", "client_role", "phone", "website",
            "payout_method", "promote_plan", "super_affiliate", "terms_accepted",
            "intend", "previous_experience", "about_you", "status", "account_type",
            "commission_option", "refer_amount"
        ]

        data = checkAirtableRequireFields(required_fields, request.data)

        if 'error' in data:
            return Response(data, status=status.HTTP_400_BAD_REQUEST)

        client_email = request.user.email
        data['client_email'] = client_email
        new_record = airtable.create_affiliate(data)

        if new_record:
            return Response(new_record, status=status.HTTP_200_OK)

        return Response({'error': 'An error occurred when trying to add your affiliate. Please try again.'})


class AirtableTablesApiview(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def get(self, request, table_name):

        if table_name:
            table = airtable.get_table_schema(table_name)
            if (table):
                return Response({**table}, status=status.HTTP_200_OK)
            else:
                return Response({False}, status=status.HTTP_200_OK)
        else:
            return Response({'error': f'Missing required parameters: {table_name}'}, status=status.HTTP_400_BAD_REQUEST)


class MigrationRequestTableApiview(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def post(self, request):
        required_fields = [
            "clientId", "inviteeAccountId", "invitee_email", "client_email", "previous_hosting_provider",
            "control_panel_url", "control_panel_type", "ftp_hostname", "control_panel_ftp_username",
            "control_panel_ftp_password", "comments", "client_product"
        ]

        data = checkAirtableRequireFields(required_fields, request.data)

        if 'error' in data:
            return Response(data, status=status.HTTP_400_BAD_REQUEST)

        client_email = request.user.email
        data['client_email'] = client_email

        # Create new affiliate record
        new_record = airtable.create_migration_request(data)

        if new_record:
            return Response(new_record, status=status.HTTP_200_OK)

        return Response({'error': 'An error occurred when trying to add your migration request. Please try again.'}, status=status.HTTP_400_BAD_REQUEST)


class PartnershipTableApiview(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            required_fields = [
                "role", "status", "clientId", "client_name", "client_email",
                "agency_website", "program_knowledge", "number_of_clients", "monthly_hosting_spending",
            ]

            data = checkAirtableRequireFields(required_fields, request.data)

            if 'error' in data:
                return Response(data, status=status.HTTP_400_BAD_REQUEST)

            if 'status' in data:
                data['Status'] = data.pop('status')

            client_email = request.user.email
            data['client_email'] = client_email

            new_partnership_record = airtable.create_partnership_request(data)

            return Response(new_partnership_record, status=status.HTTP_200_OK)

        except Exception:

            return Response({'error': 'An error occurred when trying to add your migration request. Please try again.'}, status=status.HTTP_400_BAD_REQUEST)

    def get(self, request, client_id):

        if client_id:
            affiliate = airtable.get_partnership_record(client_id)

            if (affiliate):
                return Response({"records": affiliate}, status=status.HTTP_200_OK)
            else:
                return Response({False}, status=status.HTTP_200_OK)
        else:
            return Response({'error': f'Missing required parameters: {client_id}'}, status=status.HTTP_400_BAD_REQUEST)
