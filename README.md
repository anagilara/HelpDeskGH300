# HelpDeskGH300

Aplicación Flask para administrar tickets ficticios de soporte interno.

Los tickets nuevos generan automáticamente un número legible con prefijo por área, por ejemplo:
- Tecnología → `TEC-0001`
- Canales Digitales → `CDG-0001`
- Operaciones → `OPE-0001`

## Ejecutar

```bash
python -m pip install -r requirements.txt
python seed_data.py
python app.py
```

Luego abre `http://127.0.0.1:5000`.