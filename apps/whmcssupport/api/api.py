import environ
import re
from django.db import connection, DatabaseError
from greenpowbackend.settings.base import ENV
from rest_framework import generics,  status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_cognito_jwt import JSONWebTokenAuthentication
from permissions.PermissionGuard import HasPermission
from apps.whmcssupport.models import Tblknowledgebase, Tblknowledgebasecats, Tblknowledgebaselinks, Tblpromotions, Tbltickets
from apps.whmcssupport.api.serializers import KnowledgeBaseSerializer, KnowledgeBaseCategorySerializer, TicketSerializer
from apps.whmcpanel.models import Tblproducts, Tblhosting, Tblticketdepartments
from rest_framework.decorators import api_view, permission_classes

env = environ.Env()
# reading .env file
environ.Env.read_env()

# Get base url depending on the active environment
activeEnv = env('ACTIVE_ENV')
base_url = ENV[activeEnv]['BASE_URL']
enom_user = env('ENOM_USER')
enom_apikey = env('ENOM_API_KEY')


class KnowledgeBaseCategoryAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    def get(self, request):

        knowledgeBaseCategories = Tblknowledgebasecats.objects.all()
        knowledgeBasecat_serializer = KnowledgeBaseCategorySerializer(
            knowledgeBaseCategories, many=True)

        return Response(knowledgeBasecat_serializer.data, status=status.HTTP_200_OK)

# Replace the relative path of the images in the articles by absolute paths (Domain+img+img_name)


def replaceDatabaseImgPath(article):
    img_pattern = r'src="../../../'
    article.article = re.sub(img_pattern, F'src="{base_url}', article.article)

# Get all the articles by category Id


class KnowledgeBaseArticleAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    # Get articles by category Id
    def get(self, request, category_id):

        articles = []

        if (category_id):

            articlesIds = Tblknowledgebaselinks.objects.filter(
                categoryid=category_id)
            for art in articlesIds:
                article = Tblknowledgebase.objects.get(id=art.articleid)
                replaceDatabaseImgPath(article)

                articles.append(article)

            articles_serializer = KnowledgeBaseSerializer(articles, many=True)

            return Response(articles_serializer.data, status=status.HTTP_200_OK)
        else:
            return Response({'message': 'You need to provide the categoryid parameter'}, status=status.HTTP_400_BAD_REQUEST)


class KnowledgeBaseArticleByIdAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    # Get articles by category Id
    def get(self, request, article_id):
        if (article_id):
            article = Tblknowledgebase.objects.get(id=article_id)
            replaceDatabaseImgPath(article)

            articles_serializer = KnowledgeBaseSerializer(article)

            return Response(articles_serializer.data, status=status.HTTP_200_OK)
        else:
            return Response({'message': 'You need to provide the article_id parameter'}, status=status.HTTP_400_BAD_REQUEST)


class PromoCodeAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated]

    # Get promotional code by code
    def get(self, request, code):
        try:
            promo_code = Tblpromotions.objects.get(code=code)
            promo_code_data = {
                'code': promo_code.code,
                'type': promo_code.type,
                'value': promo_code.value,
                # Agrega más atributos según sea necesario
            }
            return Response(promo_code_data, status=status.HTTP_200_OK)
        except Tblpromotions.DoesNotExist:
            return Response({'message': 'Promo code not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            # Manejar otras excepciones si es necesario
            return Response({'message': 'An error occurred'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ServiceTicketAPIView(APIView):

    def get(self, request, serviceId):
        try:
            tickets = Tbltickets.objects.filter(service=f"S{serviceId}")

            if not tickets:
                client_id = Tblhosting.objects.get(id=serviceId).userid
            else:
                client_id = tickets.first().userid

            self.permission_classes = [
                IsAuthenticated, HasPermission('tickets', client_id)]
            self.check_permissions(request)

            tickets_serializer = TicketSerializer(tickets, many=True)

            return Response(tickets_serializer.data, status=status.HTTP_200_OK)

        except Tbltickets.DoesNotExist:
            return Response({'error': 'request not found'}, status=status.HTTP_404_NOT_FOUND)


'''
Get all the services that a client owns to request support tickets
'''


class ClientSupportServiceAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated, HasPermission('products')]

    def get(self, request, client_id=None):

        if (client_id):
            with connection.cursor() as cursor:

                cursor.execute(
                    """
                        SELECT tblhosting.id, tblhosting.domain, tblhosting.domainstatus AS status,
                        tblproducts.name AS product_name
                        FROM tblhosting
                        LEFT JOIN tblproducts ON tblhosting.packageid = tblproducts.id
                        WHERE tblhosting.userid = %s
                        ORDER BY (tblhosting.domainstatus = 'active') DESC
                    """, [client_id])

                # Get results
                columns = [col[0] for col in cursor.description]

                # convert results to dictionaries
                results = [dict(zip(columns, row))
                           for row in cursor.fetchall()]

                return Response(results, status=status.HTTP_200_OK)

        return Response({"message": 'client_id parameter was not provided'}, status=status.HTTP_400_BAD_REQUEST)


# Endpoint to feed a GPT model for the support team
class KnowledgeBaseGPTView(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        c.id AS category_id,
                        c.name AS category_name,
                        c.description AS category_description,
                        a.id AS article_id,
                        a.title AS article_title,
                        a.article AS article_content
                    FROM
                        tblknowledgebasecats c
                    LEFT JOIN
                        tblknowledgebaselinks l ON c.id = l.categoryid
                    LEFT JOIN
                        tblknowledgebase a ON l.articleid = a.id
                """)
                rows = cursor.fetchall()

            categories = {}
            for row in rows:
                category_id = row[0]
                if category_id not in categories:
                    categories[category_id] = {
                        "id": category_id,
                        "name": row[1],
                        "description": row[2],
                        "articles": []
                    }
                if row[3] is not None:
                    categories[category_id]["articles"].append({
                        "id": row[3],
                        "title": row[4],
                        "article": row[5]
                    })

            response_data = [{"category": category}
                             for category in categories.values()]
            return Response(response_data, status=status.HTTP_200_OK)

        except DatabaseError as e:
            print(f"Database error occurred: {str(e)}")

            return Response(
                {"error": "A database error occurred."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        except Exception as e:
            print(f"An unexpected error occurred: {str(e)}")

            return Response(
                {"error": "An unexpected error occurred."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ClientTicketsAPIView(APIView):
    authentication_classes = (JSONWebTokenAuthentication,)
    permission_classes = [IsAuthenticated, HasPermission('tickets')]

    def get(self, request, client_id):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        c.status,
                        c.id AS ticketid,
                        c.lastreply,
                        c.title AS subject,
                        d.name AS deptname
                    FROM
                        tbltickets c
                    INNER JOIN
                        tblticketdepartments d ON c.did = d.id
                    WHERE
                        c.userid = %s
                    ORDER BY
                        c.date DESC
                """, [client_id])

                rows = cursor.fetchall()

            tickets = []
            for row in rows:
                ticket = dict(zip([col[0] for col in cursor.description], row))
                tickets.append(ticket)

            response = {
                "numreturned": len(tickets),
                "result": "success",
                "startnumber": 0,
                "tickets": {
                    "ticket": tickets
                },
                "totalresults": len(tickets),
            }

            return Response(response, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_support_departments(request):

    try:
        departments = Tblticketdepartments.objects.all()
        department_data = [{'id': dept.id, 'name': dept.name}
                           for dept in departments]

        response = {
            "departments": {
                "department": department_data
            },
            "result": "success",
            "totalresults": len(department_data)
        }

        return Response(response, status=status.HTTP_200_OK)

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
