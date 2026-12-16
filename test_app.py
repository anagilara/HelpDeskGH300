import pytest

from app import validar_ticket


@pytest.fixture
def ticket_valido():
    return {
        "titulo": "Error al iniciar sesión",
        "descripcion": "El usuario no puede ingresar a la aplicación.",
        "solicitante": "usuario@bancolombia.com",
        "area": "Tecnología",
        "canal": "App Bancolombia",
        "prioridad": "Alta",
    }


def test_titulo_corto(ticket_valido):
    ticket_valido["titulo"] = "Fall"

    errores = validar_ticket(ticket_valido)

    assert errores == ["El título debe tener entre 5 y 100 caracteres."]


def test_titulo_largo(ticket_valido):
    ticket_valido["titulo"] = "a" * 101

    errores = validar_ticket(ticket_valido)

    assert errores == ["El título debe tener entre 5 y 100 caracteres."]


def test_titulo_solo_espacios(ticket_valido):
    ticket_valido["titulo"] = "   "

    errores = validar_ticket(ticket_valido)

    assert errores == ["El campo título es obligatorio."]


def test_titulo_con_emojis(ticket_valido):
    ticket_valido["titulo"] = "Falla ⚠️"

    errores = validar_ticket(ticket_valido)

    assert errores == []


def test_titulo_con_exactamente_5_caracteres(ticket_valido):
    ticket_valido["titulo"] = "A"*5

    errores = validar_ticket(ticket_valido)

    assert errores == []


def test_titulo_con_exactamente_120_caracteres(ticket_valido):
    ticket_valido["titulo"] = "A"*120

    errores = validar_ticket(ticket_valido)

    assert errores == ["El título debe tener entre 5 y 100 caracteres."]


def test_prioridad_invalida(ticket_valido):
    ticket_valido["prioridad"] = "Urgente"

    errores = validar_ticket(ticket_valido)

    assert "Selecciona una prioridad válida." in errores


def test_canal_invalido(ticket_valido):
    ticket_valido["canal"] = "Redes sociales"

    errores = validar_ticket(ticket_valido)

    assert "Selecciona un canal válido." in errores


def test_correo_mal_formado(ticket_valido):
    ticket_valido["solicitante"] = "usuario@"

    errores = validar_ticket(ticket_valido)

    assert "El solicitante debe ser un correo válido." in errores
