from datetime import datetime, date, timedelta
from random import Random

from db import generar_numero_ticket, get_db, init_db


random = Random(300)

titulos = [
    "Error al iniciar sesión",
    "Transferencia pendiente",
    "No llega código de verificación",
    "Bloqueo temporal de tarjeta",
    "Actualizar datos de contacto",
    "Consulta sobre extracto",
    "Falla en pago con tarjeta",
    "Solicitud de cambio de clave",
    "Servicio móvil no disponible",
    "Diferencia en saldo",
]

solicitantes = [
    "Carlos Méndez",
    "Laura Gómez",
    "Andrés Pérez",
    "María Rodríguez",
    "Juan Torres",
    "Camila Ríos",
]

areas = [
    "Personas",
    "Empresas",
    "Tecnología",
    "Riesgos",
    "Operaciones",
    "Canales digitales",
]

canales = [
    "App Bancolombia",
    "Sucursal Virtual",
    "Oficina",
    "Línea de atención",
]

prioridades = ["Baja", "Media", "Alta", "Crítica"]
estados = ["Abierto", "En progreso", "Resuelto", "Cerrado"]
agentes = ["Ana López", "Sofía Vargas", "Miguel Castro", "Diana Ruiz", None]
SLA_HORAS = {"Crítica": 4, "Alta": 8, "Media": 24, "Baja": 72}


def seed():
    init_db()
    with get_db() as connection:
        if connection.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] > 0:
            print("La base de datos ya contiene tickets; no se insertaron duplicados.")
            return

        hoy = date.today()
        for index in range(50):
            creacion = hoy - timedelta(days=random.randint(0, 45))
            creacion = datetime.combine(creacion, datetime.min.time())
            limite = creacion + timedelta(hours=SLA_HORAS[prioridades[index % len(prioridades)]])
            titulo = titulos[index % len(titulos)]
            if index >= len(titulos):
                titulo = f"{titulo} #{index + 1}"

            connection.execute(
                """
                INSERT INTO tickets
                (titulo, descripcion, solicitante, area, canal, prioridad,
                 estado, asignado_a, fecha_creacion, fecha_limite, numero_ticket)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    titulo,
                    f"Reporte ficticio relacionado con {titulo.lower()}. "
                    "El caso requiere validación y seguimiento por el equipo correspondiente.",
                    solicitantes[index % len(solicitantes)],
                    areas[index % len(areas)],
                    canales[index % len(canales)],
                    prioridades[index % len(prioridades)],
                    estados[index % len(estados)],
                    agentes[index % len(agentes)],
                    creacion.isoformat(timespec="minutes"),
                    limite.isoformat(timespec="minutes"),
                    generar_numero_ticket(connection, areas[index % len(areas)]),
                ),
            )
    print("Se insertaron 50 tickets ficticios.")


if __name__ == "__main__":
    seed()
