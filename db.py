import sqlite3
from pathlib import Path
from datetime import datetime, date, timedelta
import re
import unicodedata


DATABASE = Path(__file__).resolve().parent / "tickets.db"
SLA_HORAS = {"Crítica": 4, "Alta": 8, "Media": 24, "Baja": 72}
PREFIJOS_AREA = {
    "tecnologia": "TEC",
    "canales digitales": "CDG",
    "operaciones": "OPE",
}


def normalizar_area(area):
    base = unicodedata.normalize("NFKD", area or "")
    sin_tildes = "".join(char for char in base if not unicodedata.combining(char))
    return sin_tildes.strip().lower()


def obtener_prefijo_area(area):
    area_normalizada = normalizar_area(area)
    if area_normalizada in PREFIJOS_AREA:
        return PREFIJOS_AREA[area_normalizada]

    limpio = re.sub(r"[^A-Za-z0-9 ]+", "", area or "").strip().upper()
    iniciales = "".join(parte[0] for parte in limpio.split()[:3])
    return (iniciales or "GEN").ljust(3, "X")[:3]


def generar_numero_ticket(connection, area):
    prefijo = obtener_prefijo_area(area)
    fila = connection.execute(
        """
        SELECT COALESCE(
            MAX(CAST(substr(numero_ticket, instr(numero_ticket, '-') + 1) AS INTEGER)),
            0
        ) AS consecutivo
        FROM tickets
        WHERE numero_ticket LIKE ?
        """,
        (f"{prefijo}-%",),
    ).fetchone()
    consecutivo = fila["consecutivo"] + 1
    return f"{prefijo}-{consecutivo:04d}"


def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_db() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                descripcion TEXT NOT NULL,
                solicitante TEXT NOT NULL,
                area TEXT NOT NULL,
                canal TEXT NOT NULL,
                prioridad TEXT NOT NULL,
                estado TEXT NOT NULL,
                asignado_a TEXT,
                fecha_creacion TEXT NOT NULL,
                fecha_limite TEXT NOT NULL,
                numero_ticket TEXT
            )
            """
        )
        columnas = {
            fila["name"] for fila in connection.execute("PRAGMA table_info(tickets)").fetchall()
        }
        if "numero_ticket" not in columnas:
            connection.execute("ALTER TABLE tickets ADD COLUMN numero_ticket TEXT")

        for ticket in connection.execute(
            "SELECT id, area FROM tickets WHERE numero_ticket IS NULL OR numero_ticket = '' ORDER BY id"
        ).fetchall():
            connection.execute(
                "UPDATE tickets SET numero_ticket = ? WHERE id = ?",
                (generar_numero_ticket(connection, ticket["area"]), ticket["id"]),
            )

        for ticket in connection.execute(
            "SELECT id, fecha_creacion, prioridad FROM tickets"
        ).fetchall():
            try:
                creacion = datetime.fromisoformat(ticket["fecha_creacion"])
            except (TypeError, ValueError):
                try:
                    creacion = datetime.combine(
                        date.fromisoformat(ticket["fecha_creacion"]), datetime.min.time()
                    )
                except (TypeError, ValueError):
                    continue
            prioridad = ticket["prioridad"]
            if prioridad not in SLA_HORAS:
                continue
            fecha_limite = (
                creacion + timedelta(hours=SLA_HORAS[prioridad])
            ).isoformat(timespec="minutes")
            connection.execute(
                "UPDATE tickets SET fecha_limite = ? WHERE id = ?",
                (fecha_limite, ticket["id"]),
            )
