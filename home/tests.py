"""Tests de `home`: el Tablero y, con el, el boton de menu del celular.

El boton de menu no es un detalle de moda: es la unica forma de llegar al
menu desde el celular. Si el boton no se ve, desde el telefono no hay forma de
entrar al resumen por WhatsApp ni al PDF de los pendientes.
"""
import datetime
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase
from django.urls import reverse

from syh.models import Area, Cliente, Movimientos
from usuarios.models import Profile


class MenuMovilTest(TestCase):
    """
    Las tres rayas del boton de menu.

    En el tema de Colorlib son blancas, porque su header es azul oscuro. El
    diseno AN tiene el header blanco: las rayas quedaron blancas sobre blanco
    y el boton no se veia. Desde el celular no se abria el menu.
    """

    def setUp(self):
        self.superusuario = User.objects.create_superuser("an", "an@example.com", "x")
        self.peticion = RequestFactory().get("/")
        self.peticion.user = self.superusuario

    def test_el_header_tiene_el_boton_de_menu(self):
        html = render_to_string("includes/navigation.html", request=self.peticion)
        self.assertIn('id="mobile-collapse1"', html)

    def test_las_rayas_del_boton_no_son_blancas(self):
        """Ninguna regla puede dejar las rayas en blanco sobre el header blanco."""
        archivo = Path(settings.BASE_DIR) / "static" / "src" / "css" / "an-custom.css"
        texto = archivo.read_text(encoding="utf-8")
        reglas = re.findall(r"([^{}]+)\{([^{}]*)\}", texto)
        rayas = [
            cuerpo
            for selector, cuerpo in reglas
            if ".mobile-menu" in selector
            and "span" in selector
            and ".pcoded-header" in selector
        ]
        self.assertTrue(
            rayas, "No hay ninguna regla para las rayas del boton de menu del header."
        )
        for cuerpo in rayas:
            self.assertNotIn("#fff", cuerpo.lower())
            self.assertNotIn("white", cuerpo.lower())

    def test_el_boton_queda_por_encima_de_la_mascara(self):
        """La mascara del menu abierto se pinta sobre el boton que la cierra:
        sin esto la X no se puede apretar."""
        archivo = Path(settings.BASE_DIR) / "static" / "src" / "css" / "an-custom.css"
        texto = archivo.read_text(encoding="utf-8")
        self.assertIn(
            ".an-app .pcoded-header .mobile-menu { z-index: 2; }",
            texto.replace("\n", " ").replace("  ", " "),
        )


class EstaticosVersionadosTest(TestCase):
    """
    Los estaticos llevan la version del archivo en la URL.

    Nginx los sirve sin Cache-Control, asi que el navegador se queda con el
    archivo viejo por horas. Fue lo que paso con el boton de menu: el servidor
    ya servia el CSS nuevo y el telefono seguia sin ver las rayas.
    """

    def setUp(self):
        self.superusuario = User.objects.create_superuser("an", "an@example.com", "x")
        self.peticion = RequestFactory().get("/")
        self.peticion.user = self.superusuario

    def test_el_css_de_an_lleva_la_version(self):
        html = render_to_string("includes/head.html", request=self.peticion)
        self.assertIn("an-custom.css?v=", html)

    def test_el_js_de_an_lleva_la_version(self):
        html = render_to_string("includes/scripts.html", request=self.peticion)
        self.assertIn("an-autocomplete.js?v=", html)

    def test_la_version_es_la_del_archivo(self):
        """La version sale de la fecha de modificacion: cambia sola en cada
        despliegue, sin que nadie se acuerde de subirla a mano."""
        archivo = Path(settings.BASE_DIR) / "static" / "src" / "css" / "an-custom.css"
        version = int(archivo.stat().st_mtime)
        html = render_to_string("includes/head.html", request=self.peticion)
        self.assertIn(f"an-custom.css?v={version}", html)


class TableroClienteSuperuserTest(TestCase):
    """El Tablero respeta el cliente elegido por un superusuario.

    Antes la vista forzaba `cliente = 'Todos'` para el superusuario y le
    pasaba ese literal al grafico de Tareas por Estado: todos los clientes
    veian el mismo grafico con el total de todos. El filtro por cliente del
    GET solo servia para el resto de los graficos.
    """

    def setUp(self):
        self.cliente_a = Cliente.objects.create(
            id="CLITAB1", nombre="Cliente Tablero A", email="a@example.com"
        )
        self.cliente_b = Cliente.objects.create(
            id="CLITAB2", nombre="Cliente Tablero B", email="b@example.com"
        )
        self.area_a1 = Area.objects.create(
            id="ARTAB01",
            cliente=self.cliente_a,
            detalle="Area A1",
            responsable="Ana",
            email="a1@example.com",
        )
        self.area_a2 = Area.objects.create(
            id="ARTAB02",
            cliente=self.cliente_a,
            detalle="Area A2",
            responsable="Beto",
            email="a2@example.com",
        )
        self.area_b1 = Area.objects.create(
            id="ARTAB03",
            cliente=self.cliente_b,
            detalle="Area B1",
            responsable="Carla",
            email="b1@example.com",
        )
        self.superusuario = User.objects.create_superuser(
            "super_tablero", "super@example.com", "x"
        )
        self.usuario = User.objects.create_user("usuario_tablero", password="x")
        Profile.objects.create(user=self.usuario, cliente=self.cliente_a)
        self.url = reverse("index")
        self._secuencia = 0

        self.movimiento(self.cliente_a, self.area_a1, "Cumplido", 10)
        self.movimiento(self.cliente_a, self.area_a1, "Cumplido", 20)
        self.movimiento(self.cliente_a, self.area_a1, "Incumplido", 30)
        self.movimiento(self.cliente_a, self.area_a2, "Cumplido", 40)
        self.movimiento(self.cliente_a, self.area_a2, "Incumplido", 50)
        self.movimiento(self.cliente_a, self.area_a2, "Gestión en Curso", 60)

        self.movimiento(self.cliente_b, self.area_b1, "Cumplido", 100)
        self.movimiento(self.cliente_b, self.area_b1, "Cumplido", 200)
        self.movimiento(self.cliente_b, self.area_b1, "Cumplido", 300)
        self.movimiento(self.cliente_b, self.area_b1, "Cumplido", 400)
        self.movimiento(self.cliente_b, self.area_b1, "Gestión en Curso", 500)

    def movimiento(self, cliente, area, estado, plazo):
        self._secuencia += 1
        fecha = datetime.date(2025, 1, min(self._secuencia, 28))
        return Movimientos.objects.create(
            id=f"mvtab{self._secuencia:06d}",
            cliente=cliente,
            area=area,
            fecha=fecha,
            periodo="Enero",
            hallazgo="Hallazgo de prueba del tablero",
            responsable="Ana",
            plazo=plazo,
            estado=estado,
            fecha_cumplimiento=fecha,
        )

    @staticmethod
    def conteos(contexto):
        return {
            item["label"]: item["value"] for item in contexto["datos_grafico"]
        }

    def test_superusuario_con_cliente_a_ve_solo_los_conteos_de_a(self):
        self.client.force_login(self.superusuario)
        respuesta = self.client.get(self.url, {"cliente": self.cliente_a.id})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            self.conteos(respuesta.context),
            {"Cumplido": 3, "Gestión en Curso": 1, "Incumplido": 2},
        )

    def test_superusuario_con_cliente_b_ve_solo_los_conteos_de_b(self):
        self.client.force_login(self.superusuario)
        respuesta = self.client.get(self.url, {"cliente": self.cliente_b.id})
        self.assertEqual(
            self.conteos(respuesta.context),
            {"Cumplido": 4, "Gestión en Curso": 1},
        )

    def test_superusuario_sin_cliente_ve_todos(self):
        self.client.force_login(self.superusuario)
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.context["cliente"], "Todos los clientes")
        self.assertEqual(
            self.conteos(respuesta.context),
            {"Cumplido": 7, "Gestión en Curso": 2, "Incumplido": 2},
        )

    def test_usuario_con_perfil_ignora_cliente_del_get(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.get(self.url, {"cliente": self.cliente_b.id})
        self.assertEqual(respuesta.context["cliente"], self.cliente_a.nombre)
        self.assertEqual(
            self.conteos(respuesta.context),
            {"Cumplido": 3, "Gestión en Curso": 1, "Incumplido": 2},
        )

    def test_cliente_y_area_seleccionados_el_grafico_respeta_ambos(self):
        self.client.force_login(self.superusuario)
        respuesta = self.client.get(
            self.url, {"cliente": self.cliente_a.id, "area": self.area_a1.id}
        )
        self.assertEqual(respuesta.context["area_id_selected"], self.area_a1.id)
        self.assertEqual(
            self.conteos(respuesta.context),
            {"Cumplido": 2, "Incumplido": 1},
        )

    def test_superusuario_plazo_promedio_respeta_el_cliente_elegido(self):
        self.client.force_login(self.superusuario)
        respuesta = self.client.get(self.url, {"cliente": self.cliente_b.id})
        self.assertAlmostEqual(float(respuesta.context["promedio_general"]), 300.0)
        promedios = list(respuesta.context["plazo_promedio_clientes"])
        self.assertEqual(len(promedios), 1)
        self.assertEqual(promedios[0]["cliente__nombre"], self.cliente_b.nombre)
        self.assertAlmostEqual(float(promedios[0]["promedio_plazo"]), 300.0)

    def test_superusuario_tareas_respetan_el_cliente_elegido(self):
        self.client.force_login(self.superusuario)
        respuesta = self.client.get(self.url, {"cliente": self.cliente_b.id})
        tareas = list(respuesta.context["tareas"])
        self.assertEqual(len(tareas), 5)
        self.assertTrue(all(t.cliente_id == self.cliente_b.id for t in tareas))
