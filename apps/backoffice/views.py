from django.http import JsonResponse 
from django.shortcuts import render
from django.http import HttpResponse
from django.db import connection
from .decorators import admin_required
from django.views.decorators.csrf import csrf_exempt
from datetime import datetime


def execute_query(query, params=None):
    with connection.cursor() as cursor:
        cursor.execute(query, params or [])
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
    
# Create your views here.
@admin_required
def admin_home(request):
      return render(request, 'backoffice/base.html')

@admin_required
def m2_dashboard(request):

    return render(request, 'backoffice/m2_dashboard.html')

def m2_unpaid_invoices(request):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT c.id AS `ClientID`, c.firstname, c.lastname,
                h.id AS hosting_id, p.name AS hosting_product, h.domain AS hosting_domain,
                d.id AS domain_id, d.domain AS domain_name
            FROM tblclients AS c
            LEFT JOIN tblinvoices AS i ON c.id = i.userid
                AND i.date BETWEEN DATE_FORMAT(CURDATE(), '%Y-%m-01') AND LAST_DAY(CURDATE())
            LEFT JOIN tblhosting AS h ON c.id = h.userid
                AND h.domainstatus != 'Terminated' 
                AND h.domainstatus != 'Cancelled'
            LEFT JOIN tblproducts AS p ON h.packageid = p.id
            LEFT JOIN tbldomains AS d ON d.userid = c.id
                AND d.registrationdate BETWEEN DATE_FORMAT(CURDATE(), '%Y-%m-01') AND LAST_DAY(CURDATE())
            WHERE c.groupid = 1 
            AND c.status = 'Active'
            AND i.id IS NULL
            ORDER BY c.id;
        """)

        result = cursor.fetchall()
        columns = [col[0] for col in cursor.description]

        # Process results into desired dictionary format
        clients = {}
        for row in result:
            row_dict = dict(zip(columns, row))
            client_id = row_dict['ClientID']
            
            if client_id not in clients:
                clients[client_id] = {
                    'clientid': client_id,
                    'firstname': row_dict['firstname'],
                    'lastname': row_dict['lastname'],
                    'services': []
                }
            
            # Add hosting service if exists
            if row_dict['hosting_id']:
                clients[client_id]['services'].append({
                    'id': row_dict['hosting_id'],
                    'service': f"{row_dict['hosting_product']} - {row_dict['hosting_domain']}"
                })

            # Add domain service if exists
            if row_dict['domain_id']:
                clients[client_id]['services'].append({
                    'id': row_dict['domain_id'],
                    'service': f"Domain registration - {row_dict['domain_name']}"
                })

        # Convert the clients dictionary to a list
        clients_list = list(clients.values())

        return JsonResponse({'data': clients_list})
    

@csrf_exempt
@admin_required
def update_invoices(request):
    if request.method == 'POST':
        total_amount = request.POST.get('total_amount')
        
        query = """
        UPDATE tblinvoices AS i
        LEFT JOIN tblclients AS c ON i.userid = c.id
        LEFT JOIN tblinvoiceitems AS ii ON ii.invoiceid = i.id
        LEFT JOIN tblhosting AS h ON h.id = ii.relid AND (ii.type = 'Hosting' OR ii.type LIKE %s)
        LEFT JOIN tbldomains AS d ON d.id = ii.relid AND ii.type = 'DomainRegister'
        SET i.total = %s
        WHERE c.groupid = 1
          AND i.date BETWEEN DATE_SUB(CURDATE(), INTERVAL DAYOFMONTH(CURDATE())-1 DAY) AND LAST_DAY(CURDATE())
        """

        with connection.cursor() as cursor:
            cursor.execute(query, ['%ProrataProduct2024%',total_amount])

        return JsonResponse({'message': 'Facturas actualizadas correctamente.'})
    return JsonResponse({'error': 'Método no permitido'}, status=405)

'''
Return M2 clients when they have more than one invoice for the current month
'''
@admin_required
def m2clients_severalInvoices(request):
    if request.method == 'GET':

        query="""
        SELECT c.id AS client_id, c.firstname, c.lastname, COUNT(i.id) AS invoice_count
        FROM tblclients c
        INNER JOIN tblinvoices i ON c.id = i.userid
        WHERE c.groupid = 1
        AND i.date BETWEEN DATE_SUB(CURDATE(), INTERVAL DAYOFMONTH(CURDATE())-1 DAY) AND LAST_DAY(CURDATE())
        GROUP BY c.id, c.firstname
        HAVING COUNT(i.id) > 1
        ORDER BY invoice_count DESC;
        """
        results = execute_query(query)

        return JsonResponse({'data':results}, safe=False)
