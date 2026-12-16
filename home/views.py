from datetime import date
import json
from django.shortcuts import render, redirect
from admin_datta.forms import RegistrationForm, LoginForm, UserPasswordChangeForm, UserPasswordResetForm, UserSetPasswordForm
from django.contrib.auth.views import LoginView, PasswordChangeView, PasswordResetConfirmView, PasswordResetView
from django.views.generic import CreateView
from django.contrib.auth import logout

from django.contrib.auth.decorators import login_required
from django.urls import reverse

from usuarios.models import AreasProfile, Profile
from syh.models import Area, Cliente, EmisionCarbono, ExcesosVelocidad, IndiceAccidentabilidad, Movimientos

@login_required(login_url='/admin/login/')
def index(request):

  cliente_id = request.GET.get('cliente', None)
  area_id = request.GET.get('area', None)
  # print(f'Cliente ID {cliente_id} Area {area_id}')
  # Obtener el perfil del usuario autenticado
  try:
      profile = Profile.objects.get(user=request.user)
      cliente = profile.cliente  # Obtener el cliente asociado al perfil
      cliente_id = cliente.id
      areas_profile = AreasProfile.objects.filter(user=request.user)
  except Profile.DoesNotExist:
      # Si no tiene un perfil, puedes manejar el caso con un mensaje de error o redirección
      cliente = None
      areas_profile = None
  
  if request.user.is_superuser:
    cliente = 'Todos'
    nombre = 'Todos los clientes'
    cliente_id = request.GET.get('cliente', None)
    if cliente_id:
      tareas = Movimientos.objects.filter(cliente=cliente_id).order_by('-periodo')[:10]
    else:
      tareas = Movimientos.objects.all().order_by('-periodo')[:10]
  else:
    nombre = cliente.nombre
    tareas = Movimientos.objects.filter(cliente=cliente).order_by('-periodo')[:10]

  # Filtro efectivo de cliente para las consultas del tablero: el superusuario
  # puede elegir uno por GET (o ver todos); el resto queda atado a su perfil.
  if request.user.is_superuser:
    cliente_filtro = cliente_id if cliente_id else 'Todos'
  else:
    cliente_filtro = cliente
  
  if cliente == 'Todos':
    clientes = Cliente.objects.all()
    if cliente_id:
      if not areas_profile:
        areas = Area.objects.filter(cliente = cliente_id)
      else:
        areas = Area.objects.filter(id__in=[area.area.id for area in areas_profile])
    else:
      areas = Area.objects.all()
  else:
    clientes = Cliente.objects.filter(id = cliente_id)
    if not areas_profile:
      areas = Area.objects.filter(cliente = cliente_id)
    else:
      areas = Area.objects.filter(id__in=[area.area.id for area in areas_profile])

  # Validar área seleccionada según permisos vigentes.
  area_ids_permitidas = set(areas.values_list('id', flat=True))
  if area_id and area_id not in area_ids_permitidas:
    area_id = None
  
  # if cliente_id:
  #    cliente = cliente_id
    
  # Obtiene los datos de las tareas agrupadas por estado
  tareas_por_estado = Movimientos.contar_tareas_por_estado_vista(cliente_filtro, area_id)
  # Formatea los datos para Morris.js
  datos_grafico = [
        {"label": tarea["estado"], "value": tarea["cantidad"]}
        for tarea in tareas_por_estado
  ]

  plazo_promedio_clientes, promedio_general = Movimientos.plazo_promedio(cliente_filtro)
  emisiones = EmisionCarbono.calcular_emisiones(cliente_id)
    
  periodos = [item[0] for item in emisiones]
  valores = [float(item[1]) for item in emisiones]
        # return {
        #     'indice_frecuencia': indice_frecuencia,
        #     'indice_gravedad': indice_gravedad,
        #     'indice_accidentabilidad': indice_accidentabilidad
        # }
  datos = IndiceAccidentabilidad.calcular_indices(cliente=cliente_id)

  excesos_velocidad = ExcesosVelocidad.chart_view(cliente_id)

  porcentaje_por_area = Movimientos.get_porcentaje_cumplidos_por_area(cliente_id, fecha_desde=date(2020, 1, 1), fecha_hasta=date.today())
  grafico_estados_mensual = Movimientos.obtener_porcentaje_estados_mensual(cliente_id=cliente_id, area_id=area_id)

  # Obtener la meta de porcentaje desde la instancia de cliente si está disponible.
  meta_porcentaje = 85
  if cliente == 'Todos':
    # Superuser sin cliente seleccionado -> mantener valor por defecto
    if cliente_id:
      try:
        cliente_obj = Cliente.objects.get(id=cliente_id)
        meta_porcentaje = getattr(cliente_obj, 'meta_porcentaje', 85)
      except Cliente.DoesNotExist:
        meta_porcentaje = 85
  else:
    # cliente normalmente es una instancia de Cliente obtenida desde el perfil
    try:
      meta_porcentaje = getattr(cliente, 'meta_porcentaje', 85)
    except Exception:
      meta_porcentaje = 85

  # El PDF de los hallazgos de lo que se esta viendo. Solo se arma si hay una
  # empresa elegida: sin filtro el PDF traeria los pendientes de TODAS las
  # empresas, que no es lo que se esta mirando.
  url_imprimir_hallazgos = ''
  if cliente_id:
    url_imprimir_hallazgos = reverse('syh:imprimir_hallazgos') + '?empresa=' + str(cliente_id)
    if area_id:
      url_imprimir_hallazgos += '&area=' + str(area_id)

  context = {
    'segment'  : 'index',
    'datos_grafico': datos_grafico,
    'cliente': nombre,
    'tareas': tareas,
    'plazo_promedio_clientes': plazo_promedio_clientes,
    'promedio_general': promedio_general,
    'areas': areas,
    'clientes': clientes,
    'cliente_id_selected': cliente_id,
    'area_id_selected': area_id,
    'periodos': periodos,
    'valores': valores,
    'indice_frecuencia': datos['indice_frecuencia'],
    'indice_gravedad': datos['indice_gravedad'],
    'indice_accidentabilidad': datos['indice_accidentabilidad'],
    'tasa_riesgo': datos['tasa_riesgo'],
    'excesos_velocidad': excesos_velocidad,
    'porcentaje_por_area': porcentaje_por_area,
    'grafico_estados_mensual': json.dumps(grafico_estados_mensual),
    'meta_porcentaje': meta_porcentaje,
    'url_imprimir_hallazgos': url_imprimir_hallazgos,
    #'products' : Product.objects.all()
  }
  return render(request, "pages/index.html", context)

def tables(request):
  context = {
    'segment': 'tables'
  }
  return render(request, "pages/dynamic-tables.html", context)
