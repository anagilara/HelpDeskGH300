from flask import Flask, Response, flash, redirect, render_template, request, url_for
import csv
from datetime import date, datetime, timedelta
import io

from db import generar_numero_ticket, get_db, init_db


app = Flask(__name__)
app.config["SECRET_KEY"] = "helpdesk-ficticio-local"

CANALES = ["App Bancolombia", "Sucursal Virtual", "Oficina", "Línea de atención"]
PRIORIDADES = ["Baja", "Media", "Alta", "Crítica"]
ESTADOS = ["Abierto", "En progreso", "Resuelto", "Cerrado"]
SLA_HORAS = {
    "Crítica": 4,
    "Alta": 8,
    "Media": 24,
    "Baja": 72,
}


def validar_email(correo):
    partes = correo.split("@")
    if len(partes) != 2 or any(caracter.isspace() for caracter in correo):
        return False
    local, dominio = partes
    etiquetas_dominio = dominio.split(".")
    return bool(local and len(etiquetas_dominio) >= 2 and all(etiquetas_dominio))


def validar_fecha(fecha):
    try:
        date.fromisoformat(fecha)
        return True
    except ValueError:
        return False

def calcular_horas_restantes(fecha_limite):
    try:
        limite = datetime.fromisoformat(fecha_limite)
    except ValueError:
        limite = datetime.combine(date.fromisoformat(fecha_limite), datetime.min.time())
    ahora = datetime.now()
    diferencia = limite - ahora
    return max(diferencia.total_seconds() / 3600, 0)

# Función que calcula el tiempo promedio de resolución por área en horas
def calcular_tiempo_promedio_resolucion_por_area(tickets):
    tiempos_por_area = {}
    for ticket in tickets:
        if ticket["estado"] not in ("Resuelto", "Cerrado"):
            continue
        area = ticket["area"]
        fecha_creacion = datetime.fromisoformat(ticket["fecha_creacion"])
        fecha_resolucion = datetime.fromisoformat(ticket["fecha_resolucion"])
        horas = (fecha_resolucion - fecha_creacion).total_seconds() / 3600
        if area not in tiempos_por_area:
            tiempos_por_area[area] = []
        tiempos_por_area[area].append(horas)
    promedio_por_area = {area: sum(horas) / len(horas) for area, horas in tiempos_por_area.items()}
    return promedio_por_area

def calcular_fecha_limite(fecha_creacion, prioridad):
    try:
        creacion = datetime.fromisoformat(fecha_creacion)
    except ValueError:
        creacion = datetime.combine(date.fromisoformat(fecha_creacion), datetime.min.time())
    return (creacion + timedelta(hours=SLA_HORAS[prioridad])).isoformat(timespec="minutes")


def ticket_vencido(ticket):
    if ticket["estado"] in ("Resuelto", "Cerrado"):
        return False
    try:
        fecha_limite = datetime.fromisoformat(ticket["fecha_limite"])
    except (TypeError, ValueError):
        try:
            fecha_limite = datetime.combine(
                date.fromisoformat(ticket["fecha_limite"]), datetime.min.time()
            )
        except (TypeError, ValueError):
            return False
    return datetime.now() > fecha_limite


def validar_ticket(form):
    errores = []

    titulo = form.get("titulo", "").strip()
    descripcion = form.get("descripcion", "").strip()
    solicitante = form.get("solicitante", "").strip()
    area = form.get("area", "").strip()
    canal = form.get("canal", "").strip()
    prioridad = form.get("prioridad", "").strip()

    if not titulo:
        errores.append("El campo título es obligatorio.")
    elif len(titulo) < 5 or len(titulo) > 100:
        errores.append("El título debe tener entre 5 y 100 caracteres.")
    if not descripcion:
        errores.append("El campo descripción es obligatorio.")
    if not solicitante:
        errores.append("El campo solicitante es obligatorio.")
    if not area:
        errores.append("El campo área es obligatorio.")
    if not canal:
        errores.append("El campo canal es obligatorio.")
    elif canal not in CANALES:
        errores.append("Selecciona un canal válido.")
    if not prioridad:
        errores.append("El campo prioridad es obligatorio.")

    if prioridad and prioridad not in PRIORIDADES:
        errores.append("Selecciona una prioridad válida.")

    if solicitante and not validar_email(solicitante):
        errores.append("El solicitante debe ser un correo válido.")

    return errores


@app.before_request
def ensure_database():
    init_db()


def obtener_tickets_filtrados(args):
    estado = args.get("estado", "")
    prioridad = args.get("prioridad", "")
    fecha_inicio = (
        args.get("fecha_inicio")
        or args.get("fecha_desde")
        or args.get("fecha_desde_creacion")
        or ""
    )
    fecha_fin = (
        args.get("fecha_fin")
        or args.get("fecha_hasta")
        or args.get("fecha_hasta_creacion")
        or ""
    )
    fecha_exacta = args.get("fecha", "")
    fecha_limite_desde = args.get("fecha_limite_desde", "")
    fecha_limite_hasta = args.get("fecha_limite_hasta", "")

    query = "SELECT * FROM tickets WHERE 1 = 1"
    parameters = []
    if estado:
        query += " AND estado = ?"
        parameters.append(estado)
    if prioridad:
        query += " AND prioridad = ?"
        parameters.append(prioridad)
    if fecha_exacta:
        try:
            date.fromisoformat(fecha_exacta)
        except ValueError:
            flash("Ingresa una fecha válida.", "error")
        else:
            query += " AND fecha_creacion = ?"
            parameters.append(fecha_exacta)
    if fecha_limite_desde:
        try:
            date.fromisoformat(fecha_limite_desde)
        except ValueError:
            flash("Ingresa una fecha límite inicial válida.", "error")
        else:
            query += " AND fecha_limite >= ?"
            parameters.append(fecha_limite_desde)
    if fecha_limite_hasta:
        try:
            date.fromisoformat(fecha_limite_hasta)
        except ValueError:
            flash("Ingresa una fecha límite final válida.", "error")
        else:
            query += " AND fecha_limite <= ?"
            parameters.append(fecha_limite_hasta)
    if fecha_inicio:
        try:
            date.fromisoformat(fecha_inicio)
        except ValueError:
            flash("Ingresa una fecha de inicio válida.", "error")
        else:
            query += " AND fecha_creacion >= ?"
            parameters.append(fecha_inicio)
    if fecha_fin:
        try:
            date.fromisoformat(fecha_fin)
        except ValueError:
            flash("Ingresa una fecha final válida.", "error")
        else:
            query += " AND fecha_creacion <= ?"
            parameters.append(fecha_fin)
    if fecha_inicio and fecha_fin:
        try:
            if date.fromisoformat(fecha_inicio) > date.fromisoformat(fecha_fin):
                flash("La fecha inicial no puede ser posterior a la fecha final.", "error")
                query += " AND 1 = 0"
        except ValueError:
            pass
    query += " ORDER BY fecha_creacion DESC, id DESC"

    with get_db() as connection:
        tickets = connection.execute(query, parameters).fetchall()

    filtros = {
        "estado": estado,
        "prioridad": prioridad,
        "fecha_inicio": fecha_inicio,
        "fecha_fin": fecha_fin,
        "fecha_exacta": fecha_exacta,
    }
    return tickets, filtros


@app.route("/")
def lista():
    tickets, filtros = obtener_tickets_filtrados(request.args)

    with get_db() as connection:
        contador_filas = connection.execute(
            "SELECT estado, COUNT(*) AS cantidad FROM tickets GROUP BY estado"
        ).fetchall()

    contadores_estado = {estado: 0 for estado in ESTADOS}
    for fila in contador_filas:
        contadores_estado[fila["estado"]] = fila["cantidad"]
    vencido_ids = {ticket["id"] for ticket in tickets if ticket_vencido(ticket)}

    return render_template(
        "lista.html",
        tickets=tickets,
        estados=ESTADOS,
        prioridades=PRIORIDADES,
        contadores_estado=contadores_estado,
        vencido_ids=vencido_ids,
        estado_seleccionado=filtros["estado"],
        prioridad_seleccionada=filtros["prioridad"],
        fecha_inicio=filtros["fecha_inicio"],
        fecha_fin=filtros["fecha_fin"],
        fecha_seleccionada=filtros["fecha_exacta"],
        export_url=url_for(
            "exportar_tickets_csv", **request.args.to_dict(flat=True)
        ),
    )


@app.route("/tickets/exportar.csv")
def exportar_tickets_csv():
    tickets, _ = obtener_tickets_filtrados(request.args)
    salida = io.StringIO(newline="")
    escritor = csv.writer(salida)
    escritor.writerow(
        ["Ticket", "Título", "Solicitante", "Prioridad", "Estado", "Fecha límite", "Vencido"]
    )
    for ticket in tickets:
        escritor.writerow(
            [
                ticket["numero_ticket"] or f"#{ticket['id']}",
                ticket["titulo"],
                ticket["solicitante"],
                ticket["prioridad"],
                ticket["estado"],
                ticket["fecha_limite"],
                "Sí" if ticket_vencido(ticket) else "No",
            ]
        )

    respuesta = Response(salida.getvalue(), content_type="text/csv; charset=utf-8")
    respuesta.headers["Content-Disposition"] = (
        'attachment; filename="tickets_filtrados.csv"'
    )
    return respuesta


@app.route("/tickets/nuevo", methods=["GET", "POST"])
def nuevo_ticket():
    if request.method == "POST":
        titulo = request.form.get("titulo", "").strip()
        descripcion = request.form.get("descripcion", "").strip()
        solicitante = request.form.get("solicitante", "").strip()
        area = request.form.get("area", "").strip()
        canal = request.form.get("canal", "")
        prioridad = request.form.get("prioridad", "")
        estado = request.form.get("estado", "Abierto")
        asignado_a = request.form.get("asignado_a", "").strip()
        fecha_creacion = request.form.get("fecha_creacion", "")
        errores = validar_ticket(request.form)

        if estado not in ESTADOS:
            errores.append("Selecciona un estado válido.")
        if not fecha_creacion:
            errores.append("El campo fecha de creación es obligatorio.")

        if errores:
            for error in errores:
                flash(error, "error")
        else:
            try:
                fecha_limite = calcular_fecha_limite(fecha_creacion, prioridad)
                datetime.fromisoformat(fecha_creacion)
            except (TypeError, ValueError):
                flash("Ingresa una fecha de creación válida.", "error")
                fecha_limite = None
            if fecha_limite is not None:
                with get_db() as connection:
                    numero_ticket = generar_numero_ticket(connection, area)
                    cursor = connection.execute(
                        """
                        INSERT INTO tickets
                        (titulo, descripcion, solicitante, area, canal, prioridad,
                         estado, asignado_a, fecha_creacion, fecha_limite, numero_ticket)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            titulo,
                            descripcion,
                            solicitante,
                            area,
                            canal,
                            prioridad,
                            estado,
                            asignado_a or None,
                            fecha_creacion,
                            fecha_limite,
                            numero_ticket,
                        ),
                    )
                    ticket_id = cursor.lastrowid
                flash("Ticket creado correctamente.", "success")
                return redirect(url_for("detalle_ticket", ticket_id=ticket_id))

    return render_template(
        "nuevo.html",
        canales=CANALES,
        prioridades=PRIORIDADES,
        estados=ESTADOS,
    )


@app.route("/tickets/<int:ticket_id>")
def detalle_ticket(ticket_id):
    with get_db() as connection:
        ticket = connection.execute(
            "SELECT * FROM tickets WHERE id = ?", (ticket_id,)
        ).fetchone()
    if ticket is None:
        return render_template("detalle.html", ticket=None, estados=ESTADOS), 404
    return render_template("detalle.html", ticket=ticket, estados=ESTADOS)


@app.route("/tickets/<int:ticket_id>/estado", methods=["POST"])
def cambiar_estado(ticket_id):
    estado = request.form.get("estado", "")
    if estado not in ESTADOS:
        flash("Selecciona un estado válido.", "error")
        return redirect(url_for("detalle_ticket", ticket_id=ticket_id))

    with get_db() as connection:
        connection.execute(
            "UPDATE tickets SET estado = ? WHERE id = ?", (estado, ticket_id)
        )
    flash("Estado actualizado correctamente.", "success")
    return redirect(url_for("detalle_ticket", ticket_id=ticket_id))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
