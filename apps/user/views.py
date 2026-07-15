from django.shortcuts import render

from django.contrib import admin
from django.http import HttpResponse
from .models import CarbonCalculations

# Define tu vista personalizada para crear un nuevo registro de CarbonCalculations


def create_carbon_calculation(request):
    if request.method == 'POST':

        title = request.POST.get('title')
        calculation_date = request.POST.get('calculation_date')

        updated_at = request.POST.get('updated_at')
        carbon_calculation = CarbonCalculations.objects.create(
            title=title, calculation_date=calculation_date, updated_at=updated_at)

        # Aquí puedes redirigir a una página de éxito o mostrar un mensaje de confirmación
        return HttpResponse("Nuevo registro de CarbonCalculations creado correctamente.")

    # Si la solicitud es GET, renderiza el formulario para crear un nuevo registro
    return HttpResponse("Aquí debería renderizarse el formulario para crear un nuevo registro de CarbonCalculations.")


# Registra tu vista en el panel de administración
admin.site.register_view('create_carbon_calculation',
                         view=create_carbon_calculation, name='Crear Nuevo CarbonCalculation')
