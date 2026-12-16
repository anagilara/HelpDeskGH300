import sqlite3
from pathlib import Path
from datetime import datetime, date, timedelta


DATABASE = Path(__file__).resolve().parent / "tickets.db"
SLA_HORAS = {"Crítica": 4, "Alta": 8, "Media": 24, "Baja": 72}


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
                fecha_limite TEXT NOT NULL
            )
            """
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
