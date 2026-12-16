# Bitácora — 16/12/2026: el Tablero del superusuario mostraba siempre el mismo gráfico

## Qué pasaba

En el **Tablero** (`home/views.py`, vista `index`), un superusuario veía el
mismo gráfico **Tareas por Estado** para todos los clientes: eligiera la
empresa que eligiera, los números eran siempre los del total de todos los
clientes. El resto de los gráficos sí respondía al filtro.

Archivos tocados:

- `home/views.py`
- `home/tests.py`
- `docs/BITACORA_2026-12-16-TABLERO-CLIENTE-SUPERUSER.md` (esta bitácora)

## La causa

En `home/views.py` la lógica del superusuario forzaba el cliente a `'Todos'`
(y recién después releía el `cliente_id` del GET para otros gráficos):

```python
if request.user.is_superuser:
    cliente = 'Todos'                              # línea ~33
    nombre = 'Todos los clientes'
    tareas = Movimientos.objects.all().order_by('-periodo')[:10]
    cliente_id = request.GET.get('cliente', None)  # el GET se guardaba, pero no en `cliente`
```

Más abajo, el gráfico **Tareas por Estado** y el card **Plazo promedio**
usaban esa variable `cliente`, no el `cliente_id` del GET:

```python
tareas_por_estado = Movimientos.contar_tareas_por_estado_vista(cliente, area_id)  # línea ~66
...
plazo_promedio_clientes, promedio_general = Movimientos.plazo_promedio(cliente)  # línea ~73
```

`Movimientos.contar_tareas_por_estado_vista` (`syh/models.py:173-176`) solo
filtra por cliente cuando el argumento **no** es `'Todos'`. Como el
superusuario siempre le pasaba `'Todos'`, la consulta contaba los movimientos
de todos los clientes; con el área vacía, el resultado era el total global sin
importar la empresa seleccionada en el GET.

La lista de **top 10 tareas** del superusuario (`home/views.py:35`) también
usaba `Movimientos.objects.all()`, así que tampoco respetaba la empresa
elegida.

## Evidencia en producción

Datos reales consultados en producción:

| Gráfico Tareas por Estado | Cumplido | Gestión en Curso | Incumplido | Total |
|---|---:|---:|---:|---:|
| Todos los clientes | 749 | 21 | 558 | 1328 |
| Forestal Río Claro (`cdc913dc`) | 356 | 20 | 241 | 617 |

Al seleccionar Forestal Río Claro el Tablero seguía mostrando los números de
"Todos los clientes" (749 / 21 / 558), en lugar de los suyos (356 / 20 / 241).

## El arreglo

En `home/views.py` se mantuvo la lógica de permisos/roles y la validación de
áreas, y se derivó un **filtro efectivo de cliente** para las consultas del
tablero:

```python
if request.user.is_superuser:
    cliente_filtro = cliente_id if cliente_id else 'Todos'
else:
    cliente_filtro = cliente
```

- **Superusuario:** usa el `cliente` recibido por GET si viene; si no viene,
  `'Todos'`.
- **No superusuario:** sigue usando el cliente de su `Profile`, ignorando
  cualquier cliente que venga por GET (igual que antes).

Ese `cliente_filtro` se usa en:

1. `Movimientos.contar_tareas_por_estado_vista(cliente_filtro, area_id)`
   (gráfico Tareas por Estado).
2. `Movimientos.plazo_promedio(cliente_filtro)` (card Plazo promedio).
3. La lista `tareas` (top 10) del superusuario: si hay `cliente_id` en el GET,
   filtra `Movimientos.objects.filter(cliente=cliente_id)`; si no, mantiene
   `all()`.

No se tocaron los demás gráficos (emisiones, accidentabilidad, excesos,
porcentaje por área y estados mensuales), que ya usaban `cliente_id`
correctamente. La validación del `area_id` contra las áreas permitidas y el
filtrado por área quedaron intactos.

## Cómo se verificó

Se agregaron **7 tests de regresión** en `home/tests.py`
(`TableroClienteSuperuserTest`), con datos de prueba contra las tablas reales
del runner (`Cliente`, `Area`, `Movimientos`, `Profile`):

| Test | Qué verifica |
|---|---|
| `test_superusuario_con_cliente_a_ve_solo_los_conteos_de_a` | `datos_grafico` solo cuenta los movimientos de A |
| `test_superusuario_con_cliente_b_ve_solo_los_conteos_de_b` | B muestra sus propios conteos, distintos de A |
| `test_superusuario_sin_cliente_ve_todos` | sin `cliente` en GET muestra `Todos` con la suma |
| `test_usuario_con_perfil_ignora_cliente_del_get` | un no superusuario con `Profile` ve solo su cliente aunque pase otro por GET |
| `test_cliente_y_area_seleccionados_el_grafico_respeta_ambos` | el gráfico combina el filtro de cliente y el de área |
| `test_superusuario_plazo_promedio_respeta_el_cliente_elegido` | `promedio_general` y `plazo_promedio_clientes` usan el cliente elegido |
| `test_superusuario_tareas_respetan_el_cliente_elegido` | el top 10 de `tareas` filtra por el cliente elegido |

Comandos ejecutados contra **MariaDB 11.8.6 de pruebas local** (WSL, base
`an_test` en el puerto 3307; el runner crea y borra `test_an_test`), sin tocar
producción:

```powershell
.\.venv\Scripts\python.exe manage.py test home --noinput -v 1
.\.venv\Scripts\python.exe manage.py test --noinput -v 1
```

Resultados:

- `home`: **13 tests, OK** (los 7 nuevos más los 6 existentes).
- Suite completa: **115 tests, OK** (129 s).

## Despliegue y verificación en producción

- Rama: `fix/tablero-cliente-superuser`.
- Commit del arreglo: `782599c`; bitácora: `6f7c48a`.
- PR: #6 (`fix: el tablero respeta el cliente elegido por el superusuario`),
  mergeado a `main` el 16/12/2026 18:39 con merge commit `4706693`.
- Deploy en `/var/www/an` (VPS `anasociados`):

```bash
cd /var/www/an
git pull --ff-only origin main
systemctl restart an.service
```

  El pull entró fast-forward de `963f387` a `4706693` y el servicio quedó
  `active`. No hubo migraciones.

- Verificación en producción llamando a la vista desplegada
  `home.views.index` con el usuario `neri` (superusuario) y leyendo el
  `var datos` del HTML real:

| GET | Cumplido | Gestión en Curso | Incumplido | Coincide con ORM |
|---|---:|---:|---:|---|
| sin cliente | 749 | 21 | 558 | sí (todos) |
| `cliente=cdc913dc` (Forestal Río Claro) | 356 | 20 | 241 | sí (cliente) |
| `cliente=cdc913dc&area=8b6e8ce2` | 82 | 10 | 38 | sí (cliente+área) |

  Promedios de plazo verificados: todos `25.631`, Forestal Río Claro
  `24.8655`. El portal `https://portal.anasociados.com.ar/` respondió `302`
  (redirección a login para anónimos, lo esperado).

## Pendientes

- Un `cliente` inexistente en el GET sigue dando un gráfico vacío (no hay
  validación de existencia del cliente, solo de áreas); no se cambió porque
  queda fuera del alcance de este arreglo.
- Los tests nuevos se corrieron localmente contra MariaDB de pruebas; conviene
  incluirlos en una corrida automatizada de CI si se configura.
