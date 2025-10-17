# -*- coding: utf-8 -*-
# Control de Vacaciones e Incidencias Web
# Este archivo contiene la aplicación completa de Flask, incluyendo la base de datos SQLite y el frontend HTML/CSS/JS.

import sqlite3
import datetime
import calendar
from flask import Flask, request, jsonify, render_template_string, redirect, url_for
from collections import defaultdict

# --- CONFIGURACIÓN Y UTILIDADES DE LA BASE DE DATOS ---
DATABASE = 'empleados.db'

def get_db():
    """Establece y devuelve la conexión a la base de datos."""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row # Permite acceder a las columnas por nombre
    return conn

def init_db():
    """Inicializa la base de datos y crea las tablas solicitadas."""
    with get_db() as db:
        cursor = db.cursor()
        
        # 1. Tabla de Empleados
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS empleados (
                rud TEXT PRIMARY KEY,
                nombre_completo TEXT NOT NULL,
                categoria TEXT,
                adscripcion TEXT,
                turno TEXT
            );
        """)
        
        # 2. Tabla de Tipos de Incidencias
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS incidencias_tipos (
                tipo_incidencia TEXT PRIMARY KEY
            );
        """)
        
        # 3. Tabla de Periodos de Vacaciones
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS vacaciones_periodos (
                periodo TEXT PRIMARY KEY,
                fecha_inicial TEXT,
                fecha_final TEXT,
                tipo TEXT
            );
        """)
        
        # 4. Tabla de Asignación de Vacaciones
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS asignacion_vacaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rud TEXT NOT NULL,
                periodo TEXT NOT NULL,
                FOREIGN KEY (rud) REFERENCES empleados (rud) ON DELETE CASCADE,
                FOREIGN KEY (periodo) REFERENCES vacaciones_periodos (periodo) ON DELETE CASCADE
            );
        """)
        
        # 5. Tabla de Incidencias del Personal
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS incidencias_personal (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rud TEXT NOT NULL,
                fecha_inicial TEXT NOT NULL,
                fecha_final TEXT NOT NULL,
                tipo_incidencia TEXT NOT NULL,
                FOREIGN KEY (rud) REFERENCES empleados (rud) ON DELETE CASCADE,
                FOREIGN KEY (tipo_incidencia) REFERENCES incidencias_tipos (tipo_incidencia) ON DELETE CASCADE
            );
        """)
        
        db.commit()

# --- INICIALIZACIÓN DE LA APLICACIÓN FLASK ---
app = Flask(__name__)
app.secret_key = 'super_secret_key_para_la_sesion'

# Inicializa la base de datos al inicio de la aplicación
with app.app_context():
    init_db()

# --- RUTAS DE LA API (CRUD Y DATOS DEL CALENDARIO) ---

@app.route('/api/empleados', methods=['GET', 'POST', 'PUT', 'DELETE'])
def api_empleados():
    conn = get_db()
    cursor = conn.cursor()
    
    if request.method == 'GET':
        cursor.execute("SELECT * FROM empleados ORDER BY nombre_completo")
        empleados = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return jsonify(empleados)

    data = request.json
    rud = data.get('rud')

    if request.method == 'POST':
        try:
            cursor.execute("""
                INSERT INTO empleados (rud, nombre_completo, categoria, adscripcion, turno)
                VALUES (?, ?, ?, ?, ?)
            """, (rud, data['nombre_completo'], data['categoria'], data['adscripcion'], data['turno']))
            conn.commit()
            return jsonify({"message": "Empleado agregado con éxito"}), 201
        except sqlite3.IntegrityError:
            return jsonify({"error": "Error: El RUD ya existe."}), 400
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    if request.method == 'PUT':
        try:
            cursor.execute("""
                UPDATE empleados SET nombre_completo=?, categoria=?, adscripcion=?, turno=?
                WHERE rud=?
            """, (data['nombre_completo'], data['categoria'], data['adscripcion'], data['turno'], rud))
            conn.commit()
            if cursor.rowcount == 0:
                return jsonify({"error": "Empleado no encontrado"}), 404
            return jsonify({"message": "Empleado actualizado con éxito"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    if request.method == 'DELETE':
        try:
            cursor.execute("DELETE FROM empleados WHERE rud=?", (rud,))
            conn.commit()
            if cursor.rowcount == 0:
                return jsonify({"error": "Empleado no encontrado"}), 404
            return jsonify({"message": "Empleado eliminado con éxito"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    
    conn.close()


@app.route('/api/vacaciones', methods=['GET', 'POST', 'PUT', 'DELETE'])
def api_vacaciones():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute("SELECT * FROM vacaciones_periodos")
        periodos = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return jsonify(periodos)

    data = request.json
    periodo = data.get('periodo')

    if request.method == 'POST':
        try:
            cursor.execute("""
                INSERT INTO vacaciones_periodos (periodo, fecha_inicial, fecha_final, tipo)
                VALUES (?, ?, ?, ?)
            """, (periodo, data['fecha_inicial'], data['fecha_final'], data['tipo']))
            conn.commit()
            return jsonify({"message": "Periodo de vacaciones agregado"}), 201
        except sqlite3.IntegrityError:
            return jsonify({"error": "Error: El periodo ya existe."}), 400
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    if request.method == 'PUT':
        try:
            cursor.execute("""
                UPDATE vacaciones_periodos SET fecha_inicial=?, fecha_final=?, tipo=?
                WHERE periodo=?
            """, (data['fecha_inicial'], data['fecha_final'], data['tipo'], periodo))
            conn.commit()
            if cursor.rowcount == 0:
                return jsonify({"error": "Periodo no encontrado"}), 404
            return jsonify({"message": "Periodo actualizado"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    if request.method == 'DELETE':
        try:
            cursor.execute("DELETE FROM vacaciones_periodos WHERE periodo=?", (periodo,))
            conn.commit()
            if cursor.rowcount == 0:
                return jsonify({"error": "Periodo no encontrado"}), 404
            return jsonify({"message": "Periodo eliminado"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    
    conn.close()

@app.route('/api/asignacion', methods=['GET', 'POST', 'DELETE'])
def api_asignacion():
    conn = get_db()
    cursor = conn.cursor()
    
    if request.method == 'GET':
        cursor.execute("""
            SELECT 
                av.id, 
                av.rud, 
                e.nombre_completo, 
                av.periodo
            FROM asignacion_vacaciones av
            JOIN empleados e ON av.rud = e.rud
            ORDER BY e.nombre_completo
        """)
        asignaciones = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return jsonify(asignaciones)

    data = request.json
    
    if request.method == 'POST':
        try:
            cursor.execute("""
                SELECT id FROM asignacion_vacaciones WHERE rud=? AND periodo=?
            """, (data['rud'], data['periodo']))
            if cursor.fetchone():
                return jsonify({"error": "Asignación duplicada para este empleado y periodo"}), 400

            cursor.execute("""
                INSERT INTO asignacion_vacaciones (rud, periodo)
                VALUES (?, ?)
            """, (data['rud'], data['periodo']))
            conn.commit()
            return jsonify({"message": "Asignación de vacaciones registrada"}), 201
        except Exception as e:
            return jsonify({"error": str(e)}), 500
        
    if request.method == 'DELETE':
        try:
            asignacion_id = data.get('id')
            cursor.execute("DELETE FROM asignacion_vacaciones WHERE id=?", (asignacion_id,))
            conn.commit()
            if cursor.rowcount == 0:
                return jsonify({"error": "Asignación no encontrada"}), 404
            return jsonify({"message": "Asignación eliminada"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    conn.close()


@app.route('/api/incidencias/tipos', methods=['GET', 'POST', 'DELETE'])
def api_incidencias_tipos():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute("SELECT * FROM incidencias_tipos")
        tipos = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return jsonify(tipos)

    data = request.json
    tipo = data.get('tipo_incidencia')

    if request.method == 'POST':
        try:
            cursor.execute("""
                INSERT INTO incidencias_tipos (tipo_incidencia) VALUES (?)
            """, (tipo,))
            conn.commit()
            return jsonify({"message": "Tipo de incidencia agregado"}), 201
        except sqlite3.IntegrityError:
            return jsonify({"error": "Error: El tipo de incidencia ya existe."}), 400
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    if request.method == 'DELETE':
        try:
            cursor.execute("DELETE FROM incidencias_tipos WHERE tipo_incidencia=?", (tipo,))
            conn.commit()
            if cursor.rowcount == 0:
                return jsonify({"error": "Tipo no encontrado"}), 404
            return jsonify({"message": "Tipo de incidencia eliminado"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    
    conn.close()


@app.route('/api/incidencias/personal', methods=['GET', 'POST', 'PUT', 'DELETE'])
def api_incidencias_personal():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == 'GET':
        cursor.execute("""
            SELECT 
                ip.id, 
                ip.rud, 
                e.nombre_completo, 
                ip.fecha_inicial, 
                ip.fecha_final, 
                ip.tipo_incidencia
            FROM incidencias_personal ip
            JOIN empleados e ON ip.rud = e.rud
            ORDER BY ip.fecha_inicial DESC
        """)
        incidencias = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return jsonify(incidencias)

    data = request.json
    
    if request.method == 'POST':
        try:
            cursor.execute("""
                INSERT INTO incidencias_personal (rud, fecha_inicial, fecha_final, tipo_incidencia)
                VALUES (?, ?, ?, ?)
            """, (data['rud'], data['fecha_inicial'], data['fecha_final'], data['tipo_incidencia']))
            conn.commit()
            return jsonify({"message": "Incidencia registrada"}), 201
        except Exception as e:
            return jsonify({"error": str(e)}), 500
        
    if request.method == 'PUT':
        try:
            incidencia_id = data.get('id')
            cursor.execute("""
                UPDATE incidencias_personal 
                SET rud=?, fecha_inicial=?, fecha_final=?, tipo_incidencia=?
                WHERE id=?
            """, (data['rud'], data['fecha_inicial'], data['fecha_final'], data['tipo_incidencia'], incidencia_id))
            conn.commit()
            if cursor.rowcount == 0:
                return jsonify({"error": "Incidencia no encontrada"}), 404
            return jsonify({"message": "Incidencia actualizada"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    if request.method == 'DELETE':
        try:
            incidencia_id = data.get('id')
            cursor.execute("DELETE FROM incidencias_personal WHERE id=?", (incidencia_id,))
            conn.commit()
            if cursor.rowcount == 0:
                return jsonify({"error": "Incidencia no encontrada"}), 404
            return jsonify({"message": "Incidencia eliminada"})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    conn.close()


@app.route('/api/calendario', methods=['GET'])
def api_calendario_data():
    """Ruta para obtener todos los datos de vacaciones e incidencias para el dashboard."""
    conn = get_db()
    cursor = conn.cursor()
    
    # 1. Obtener todas las vacaciones asignadas con fechas
    cursor.execute("""
        SELECT 
            e.rud, 
            e.nombre_completo, 
            e.turno, 
            e.adscripcion,
            vp.fecha_inicial AS start_date, 
            vp.fecha_final AS end_date, 
            'Vacaciones' AS tipo,
            vp.periodo AS detalle
        FROM asignacion_vacaciones av
        JOIN empleados e ON av.rud = e.rud
        JOIN vacaciones_periodos vp ON av.periodo = vp.periodo
    """)
    vacaciones = cursor.fetchall()

    # 2. Obtener todas las incidencias personales
    cursor.execute("""
        SELECT 
            e.rud, 
            e.nombre_completo, 
            e.turno, 
            e.adscripcion,
            ip.fecha_inicial AS start_date, 
            ip.fecha_final AS end_date, 
            'Incidencia' AS tipo,
            ip.tipo_incidencia AS detalle
        FROM incidencias_personal ip
        JOIN empleados e ON ip.rud = e.rud
    """)
    incidencias = cursor.fetchall()

    conn.close()
    
    all_events = [dict(row) for row in vacaciones] + [dict(row) for row in incidencias]
    
    # Procesar los eventos para obtener las fechas individuales cubiertas
    calendar_data = defaultdict(list)
    
    for event in all_events:
        try:
            start = datetime.datetime.strptime(event['start_date'], '%Y-%m-%d').date()
            end = datetime.datetime.strptime(event['end_date'], '%Y-%m-%d').date()
            
            current_date = start
            while current_date <= end:
                date_str = current_date.isoformat()
                calendar_data[date_str].append({
                    'nombre': event['nombre_completo'],
                    'rud': event['rud'],
                    'turno': event['turno'],
                    'adscripcion': event['adscripcion'],
                    'tipo': event['tipo'],
                    'detalle': event['detalle'],
                    'clase': 'bg-green-500' if event['tipo'] == 'Vacaciones' else 'bg-red-500'
                })
                current_date += datetime.timedelta(days=1)
        except Exception as e:
            print(f"Error procesando evento para RUD {event['rud']}: {e}")
            continue

    return jsonify(calendar_data)

# --- RUTAS PRINCIPALES (VISTAS) ---

@app.route('/')
def index():
    return redirect(url_for('dashboard'))

@app.route('/dashboard')
def dashboard():
    return render_template_string(HTML_TEMPLATE, active_tab='dashboard')

@app.route('/gestion-empleados')
def gestion_empleados():
    return render_template_string(HTML_TEMPLATE, active_tab='empleados')

@app.route('/gestion-vacaciones')
def gestion_vacaciones():
    return render_template_string(HTML_TEMPLATE, active_tab='vacaciones')

@app.route('/gestion-incidencias')
def gestion_incidencias():
    return render_template_string(HTML_TEMPLATE, active_tab='incidencias')

# --- PLANTILLA HTML (FRONTEND COMPLETO) ---
# Se mantiene el HTML/JS original para la interfaz de usuario.

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Control de Vacaciones e Incidencias</title>
    <!-- Tailwind CSS CDN para un estilo moderno -->
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@100..900&display=swap');
        :root { font-family: 'Inter', sans-serif; }
        .calendar-day { min-height: 100px; }
        .tab-content { display: none; }
        .active-tab { display: block; }
        .event-dot { width: 8px; height: 8px; margin-right: 4px; border-radius: 50%; display: inline-block; }
        .modal { background-color: rgba(0, 0, 0, 0.6); }
    </style>
</head>
<body class="bg-gray-50 min-h-screen">

<header class="bg-indigo-600 shadow-lg sticky top-0 z-10">
    <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div class="flex items-center justify-between h-16">
            <h1 class="text-white text-xl font-bold">Gestión de Personal</h1>
            <!-- Navegación por pestañas -->
            <nav class="flex space-x-4">
                <a href="{{ url_for('dashboard') }}" class="tab-link text-white hover:bg-indigo-700 px-3 py-2 rounded-md text-sm font-medium transition duration-150 ease-in-out" data-tab="dashboard">Dashboard (Calendario)</a>
                <a href="{{ url_for('gestion_empleados') }}" class="tab-link text-white hover:bg-indigo-700 px-3 py-2 rounded-md text-sm font-medium transition duration-150 ease-in-out" data-tab="empleados">Empleados</a>
                <a href="{{ url_for('gestion_vacaciones') }}" class="tab-link text-white hover:bg-indigo-700 px-3 py-2 rounded-md text-sm font-medium transition duration-150 ease-in-out" data-tab="vacaciones">Vacaciones</a>
                <a href="{{ url_for('gestion_incidencias') }}" class="tab-link text-white hover:bg-indigo-700 px-3 py-2 rounded-md text-sm font-medium transition duration-150 ease-in-out" data-tab="incidencias">Incidencias</a>
            </nav>
        </div>
    </div>
</header>

<main class="max-w-7xl mx-auto py-8 sm:px-6 lg:px-8">
    <div class="p-6 bg-white shadow-xl rounded-xl">

        <!-- Notificación de mensajes -->
        <div id="notification" class="hidden fixed top-4 right-4 z-20 p-4 rounded-lg shadow-lg text-white font-semibold"></div>

        <!-- DASHBOARD (CALENDARIO VISUAL) -->
        <section id="dashboard" class="tab-content {{ 'active-tab' if active_tab == 'dashboard' else '' }}">
            <h2 class="text-3xl font-extrabold text-gray-900 mb-6 border-b pb-2">Dashboard de Vacaciones/Incidencias</h2>
            
            <div class="flex flex-wrap gap-4 mb-6 items-center">
                <!-- Selectores de Filtro -->
                <div class="flex items-center gap-2 bg-gray-100 p-3 rounded-xl shadow-inner">
                    <button id="prevMonth" class="p-2 rounded-full bg-indigo-500 text-white hover:bg-indigo-600 transition">
                        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7"></path></svg>
                    </button>
                    <h3 id="currentMonthDisplay" class="text-xl font-semibold text-gray-700 w-48 text-center"></h3>
                    <button id="nextMonth" class="p-2 rounded-full bg-indigo-500 text-white hover:bg-indigo-600 transition">
                        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7"></path></svg>
                    </button>
                </div>

                <select id="filterTurno" class="p-3 border border-gray-300 rounded-lg shadow-sm focus:ring-indigo-500 focus:border-indigo-500 transition">
                    <option value="">Filtrar por Turno (Todos)</option>
                </select>
                <select id="filterEmployee" class="p-3 border border-gray-300 rounded-lg shadow-sm focus:ring-indigo-500 focus:border-indigo-500 transition w-64">
                    <option value="">Filtrar por Empleado (Todos)</option>
                </select>
                <button onclick="renderCalendar()" class="p-3 bg-gray-700 text-white rounded-lg hover:bg-gray-800 transition">Aplicar Filtros</button>
            </div>

            <!-- Calendario -->
            <div class="calendar-grid grid grid-cols-7 gap-1 text-center border border-gray-200 rounded-lg overflow-hidden">
                <div class="col-span-1 p-3 font-bold text-gray-600 bg-gray-100">Dom</div>
                <div class="col-span-1 p-3 font-bold text-gray-600 bg-gray-100">Lun</div>
                <div class="col-span-1 p-3 font-bold text-gray-600 bg-gray-100">Mar</div>
                <div class="col-span-1 p-3 font-bold text-gray-600 bg-gray-100">Mié</div>
                <div class="col-span-1 p-3 font-bold text-gray-600 bg-gray-100">Jue</div>
                <div class="col-span-1 p-3 font-bold text-gray-600 bg-gray-100">Vie</div>
                <div class="col-span-1 p-3 font-bold text-gray-600 bg-gray-100">Sáb</div>
                <div id="calendarDays" class="col-span-7 grid grid-cols-7 gap-1">
                    <!-- Los días del calendario se renderizan aquí por JS -->
                </div>
            </div>

            <p class="mt-6 text-sm text-gray-500">Haz clic en un día para ver los detalles.</p>
        </section>
        
        <!-- PESTAÑA EMPLEADOS -->
        <section id="empleados" class="tab-content {{ 'active-tab' if active_tab == 'empleados' else '' }}">
            <h2 class="text-3xl font-extrabold text-gray-900 mb-6 border-b pb-2">Gestión de Empleados</h2>
            
            <!-- Formulario CRUD Empleados -->
            <div class="bg-gray-100 p-6 rounded-xl shadow-inner mb-8">
                <form id="employeeForm" class="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <input type="hidden" id="employeeMode" value="POST">
                    <div>
                        <label for="rud" class="block text-sm font-medium text-gray-700">RUD</label>
                        <input type="text" id="rud" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2">
                    </div>
                    <div>
                        <label for="nombre_completo" class="block text-sm font-medium text-gray-700">Nombre Completo</label>
                        <input type="text" id="nombre_completo" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2">
                    </div>
                    <div>
                        <label for="categoria" class="block text-sm font-medium text-gray-700">Categoría</label>
                        <input type="text" id="categoria" class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2">
                    </div>
                    <div>
                        <label for="adscripcion" class="block text-sm font-medium text-gray-700">Adscripción</label>
                        <input type="text" id="adscripcion" class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2">
                    </div>
                    <div class="col-span-1">
                        <label for="turno" class="block text-sm font-medium text-gray-700">Turno</label>
                        <select id="turno" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2">
                            <option value="Matutino">Matutino</option>
                            <option value="Vespertino">Vespertino</option>
                            <option value="Nocturno">Nocturno</option>
                            <option value="Mixto">Mixto</option>
                        </select>
                    </div>
                    <div class="md:col-span-2 flex justify-end space-x-3 mt-4">
                        <button type="submit" class="bg-indigo-600 text-white px-6 py-2 rounded-lg font-semibold hover:bg-indigo-700 transition" id="employeeSubmitBtn">Guardar Empleado</button>
                        <button type="button" onclick="clearEmployeeForm()" class="bg-gray-500 text-white px-6 py-2 rounded-lg font-semibold hover:bg-gray-600 transition">Limpiar</button>
                    </div>
                </form>
            </div>

            <!-- Listado de Empleados -->
            <div class="mt-8">
                <h3 class="text-xl font-semibold text-gray-800 mb-4">Listado de Personal</h3>
                <div class="overflow-x-auto">
                    <table class="min-w-full divide-y divide-gray-200">
                        <thead class="bg-gray-50">
                            <tr>
                                <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">RUD</th>
                                <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Nombre Completo</th>
                                <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Turno</th>
                                <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Acciones</th>
                            </tr>
                        </thead>
                        <tbody class="bg-white divide-y divide-gray-200" id="employeeTableBody">
                            <!-- Datos cargados por JS -->
                        </tbody>
                    </table>
                </div>
            </div>
        </section>
        
        <!-- PESTAÑA VACACIONES -->
        <section id="vacaciones" class="tab-content {{ 'active-tab' if active_tab == 'vacaciones' else '' }}">
            <h2 class="text-3xl font-extrabold text-gray-900 mb-6 border-b pb-2">Gestión de Vacaciones</h2>

            <div class="grid md:grid-cols-2 gap-8">
                <!-- Gestión de PERIODOS de Vacaciones -->
                <div>
                    <h3 class="text-2xl font-semibold text-gray-800 mb-4">1. Gestión de Periodos (Ej: 2024-Anual)</h3>
                    <div class="bg-indigo-50 p-6 rounded-xl shadow-inner mb-6">
                        <form id="periodoForm" class="space-y-4">
                            <input type="hidden" id="periodoMode" value="POST">
                            <div>
                                <label for="periodo" class="block text-sm font-medium text-gray-700">Nombre del Periodo</label>
                                <input type="text" id="periodo" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2" placeholder="Ej: 2024-Primer Semestre">
                            </div>
                            <div class="grid grid-cols-2 gap-4">
                                <div>
                                    <label for="vac_fecha_inicial" class="block text-sm font-medium text-gray-700">Fecha Inicial</label>
                                    <input type="date" id="vac_fecha_inicial" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2">
                                </div>
                                <div>
                                    <label for="vac_fecha_final" class="block text-sm font-medium text-gray-700">Fecha Final</label>
                                    <input type="date" id="vac_fecha_final" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2">
                                </div>
                            </div>
                            <div>
                                <label for="vac_tipo" class="block text-sm font-medium text-gray-700">Tipo</label>
                                <input type="text" id="vac_tipo" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2" placeholder="Ej: Anual, Adicional">
                            </div>
                            <div class="flex justify-end space-x-3">
                                <button type="submit" class="bg-indigo-600 text-white px-4 py-2 rounded-lg font-semibold hover:bg-indigo-700 transition" id="periodoSubmitBtn">Guardar Periodo</button>
                            </div>
                        </form>
                    </div>
                    <div class="mt-4 max-h-96 overflow-y-auto">
                        <h4 class="text-lg font-medium text-gray-800 mb-2">Periodos Existentes</h4>
                        <table class="min-w-full divide-y divide-gray-200">
                            <tbody class="bg-white divide-y divide-gray-200" id="periodoTableBody">
                                <!-- Datos cargados por JS -->
                            </tbody>
                        </table>
                    </div>
                </div>

                <!-- Asignación de Vacaciones al Personal -->
                <div>
                    <h3 class="text-2xl font-semibold text-gray-800 mb-4">2. Asignar Periodo a Empleado</h3>
                    <div class="bg-green-50 p-6 rounded-xl shadow-inner mb-6">
                        <form id="asignacionForm" class="space-y-4">
                            <div>
                                <label for="asign_rud" class="block text-sm font-medium text-gray-700">Empleado (RUD)</label>
                                <select id="asign_rud" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2">
                                    <option value="">Seleccione Empleado</option>
                                    <!-- Opciones cargadas por JS -->
                                </select>
                            </div>
                            <div>
                                <label for="asign_periodo" class="block text-sm font-medium text-gray-700">Periodo de Vacaciones</label>
                                <select id="asign_periodo" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2">
                                    <option value="">Seleccione Periodo</option>
                                    <!-- Opciones cargadas por JS -->
                                </select>
                            </div>
                            <div class="flex justify-end">
                                <button type="submit" class="bg-green-600 text-white px-4 py-2 rounded-lg font-semibold hover:bg-green-700 transition">Asignar Vacaciones</button>
                            </div>
                        </form>
                    </div>
                    <div class="mt-4 max-h-96 overflow-y-auto">
                        <h4 class="text-lg font-medium text-gray-800 mb-2">Asignaciones Registradas</h4>
                        <table class="min-w-full divide-y divide-gray-200">
                            <tbody class="bg-white divide-y divide-gray-200" id="asignacionTableBody">
                                <!-- Datos cargados por JS -->
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        </section>

        <!-- PESTAÑA INCIDENCIAS -->
        <section id="incidencias" class="tab-content {{ 'active-tab' if active_tab == 'incidencias' else '' }}">
            <h2 class="text-3xl font-extrabold text-gray-900 mb-6 border-b pb-2">Gestión de Incidencias</h2>

            <div class="grid md:grid-cols-2 gap-8">
                <!-- Gestión de TIPOS de Incidencia -->
                <div>
                    <h3 class="text-2xl font-semibold text-gray-800 mb-4">1. Tipos de Incidencia (Catálogo)</h3>
                    <div class="bg-red-50 p-6 rounded-xl shadow-inner mb-6">
                        <form id="incidenciaTipoForm" class="space-y-4">
                            <div>
                                <label for="tipo_incidencia_nombre" class="block text-sm font-medium text-gray-700">Nombre del Tipo de Incidencia</label>
                                <input type="text" id="tipo_incidencia_nombre" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2" placeholder="Ej: Licencia Médica, Comisión, Permiso Especial">
                            </div>
                            <div class="flex justify-end">
                                <button type="submit" class="bg-red-600 text-white px-4 py-2 rounded-lg font-semibold hover:bg-red-700 transition">Guardar Tipo</button>
                            </div>
                        </form>
                    </div>
                    <div class="mt-4 max-h-96 overflow-y-auto">
                        <h4 class="text-lg font-medium text-gray-800 mb-2">Tipos de Incidencia</h4>
                        <table class="min-w-full divide-y divide-gray-200">
                            <tbody class="bg-white divide-y divide-gray-200" id="incidenciaTipoTableBody">
                                <!-- Datos cargados por JS -->
                            </tbody>
                        </table>
                    </div>
                </div>

                <!-- Registro de Incidencias al Personal -->
                <div>
                    <h3 class="text-2xl font-semibold text-gray-800 mb-4">2. Registro de Incidencias al Personal</h3>
                    <div class="bg-yellow-50 p-6 rounded-xl shadow-inner mb-6">
                        <form id="incidenciaPersonalForm" class="space-y-4">
                            <input type="hidden" id="incidenciaPersonalMode" value="POST">
                            <input type="hidden" id="incidenciaPersonalId" value="">
                            <div>
                                <label for="inc_rud" class="block text-sm font-medium text-gray-700">Empleado (RUD)</label>
                                <select id="inc_rud" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2">
                                    <option value="">Seleccione Empleado</option>
                                    <!-- Opciones cargadas por JS -->
                                </select>
                            </div>
                            <div>
                                <label for="inc_tipo_incidencia" class="block text-sm font-medium text-gray-700">Tipo de Incidencia</label>
                                <select id="inc_tipo_incidencia" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2">
                                    <option value="">Seleccione Tipo</option>
                                    <!-- Opciones cargadas por JS -->
                                </select>
                            </div>
                            <div class="grid grid-cols-2 gap-4">
                                <div>
                                    <label for="inc_fecha_inicial" class="block text-sm font-medium text-gray-700">Fecha Inicial</label>
                                    <input type="date" id="inc_fecha_inicial" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2">
                                </div>
                                <div>
                                    <label for="inc_fecha_final" class="block text-sm font-medium text-gray-700">Fecha Final</label>
                                    <input type="date" id="inc_fecha_final" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm p-2">
                                </div>
                            </div>
                            <div class="flex justify-end space-x-3">
                                <button type="submit" class="bg-blue-600 text-white px-4 py-2 rounded-lg font-semibold hover:bg-blue-700 transition" id="incPersonalSubmitBtn">Registrar Incidencia</button>
                                <button type="button" onclick="clearIncidenciaPersonalForm()" class="bg-gray-500 text-white px-4 py-2 rounded-lg font-semibold hover:bg-gray-600 transition">Limpiar</button>
                            </div>
                        </form>
                    </div>
                    <div class="mt-4 max-h-96 overflow-y-auto">
                        <h4 class="text-lg font-medium text-gray-800 mb-2">Incidencias Registradas</h4>
                        <table class="min-w-full divide-y divide-gray-200">
                            <tbody class="bg-white divide-y divide-gray-200" id="incPersonalTableBody">
                                <!-- Datos cargados por JS -->
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        </section>
    </div>
</main>

<!-- MODAL para detalles del día -->
<div id="dayDetailModal" class="modal fixed inset-0 z-50 flex items-center justify-center hidden">
    <div class="bg-white rounded-xl shadow-2xl w-full max-w-lg p-6 transform transition-all">
        <div class="flex justify-between items-center border-b pb-3 mb-4">
            <h3 class="text-xl font-bold text-gray-900" id="modalDateTitle">Detalles del Día</h3>
            <button onclick="closeModal()" class="text-gray-400 hover:text-gray-600 transition">
                <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path></svg>
            </button>
        </div>
        <div id="modalContent" class="space-y-4 max-h-96 overflow-y-auto">
            <!-- Contenido generado por JS -->
        </div>
        <div class="mt-4 text-right">
            <button onclick="closeModal()" class="bg-indigo-500 text-white px-4 py-2 rounded-lg hover:bg-indigo-600 transition">Cerrar</button>
        </div>
    </div>
</div>

<script>
    // --- LÓGICA DE LA APLICACIÓN (JAVASCRIPT) ---

    let currentMonth = new Date().getMonth();
    let currentYear = new Date().getFullYear();
    let calendarEvents = {};
    let allEmployees = [];
    
    const monthNames = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
                        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];

    // --- FUNCIONES DE UTILIDAD GENERAL ---

    function showNotification(message, type = 'success') {
        const notification = document.getElementById('notification');
        notification.textContent = message;
        notification.className = `fixed top-4 right-4 z-20 p-4 rounded-lg shadow-lg text-white font-semibold transition-opacity duration-300`;
        
        if (type === 'success') {
            notification.classList.add('bg-green-600');
        } else if (type === 'error') {
            notification.classList.add('bg-red-600');
        } else {
            notification.classList.add('bg-blue-600');
        }

        notification.classList.remove('hidden');
        notification.style.opacity = '1';

        setTimeout(() => {
            notification.style.opacity = '0';
            setTimeout(() => {
                notification.classList.add('hidden');
                notification.classList.remove('bg-green-600', 'bg-red-600', 'bg-blue-600');
            }, 300);
        }, 3000);
    }

    async function fetchData(url, method = 'GET', data = null) {
        const options = {
            method: method,
            headers: { 'Content-Type': 'application/json' }
        };
        if (data) {
            options.body = JSON.stringify(data);
        }

        try {
            const response = await fetch(url, options);
            const result = await response.json();

            if (!response.ok) {
                showNotification(result.error || `Error en la operación (${response.status})`, 'error');
                throw new Error(result.error || 'Operación fallida');
            }
            return result;

        } catch (error) {
            console.error('Fetch Error:', error);
            showNotification(`Error: ${error.message}`, 'error');
            throw error;
        }
    }

    // --- LÓGICA DEL DASHBOARD (CALENDARIO) ---

    document.getElementById('prevMonth').addEventListener('click', () => {
        currentMonth--;
        if (currentMonth < 0) {
            currentMonth = 11;
            currentYear--;
        }
        renderCalendar();
    });

    document.getElementById('nextMonth').addEventListener('click', () => {
        currentMonth++;
        if (currentMonth > 11) {
            currentMonth = 0;
            currentYear++;
        }
        renderCalendar();
    });

    async function loadCalendarData() {
        try {
            const data = await fetchData('/api/calendario');
            calendarEvents = data; // Almacena todos los eventos
        } catch (error) {
            // Manejado en fetchData
        }
    }

    function renderCalendar() {
        const daysContainer = document.getElementById('calendarDays');
        const monthDisplay = document.getElementById('currentMonthDisplay');
        const cal = new Date(currentYear, currentMonth, 1);
        const firstDayOfMonth = cal.getDay(); // 0=Domingo, 1=Lunes, etc.
        const daysInMonth = new Date(currentYear, currentMonth + 1, 0).getDate();
        
        monthDisplay.textContent = `${monthNames[currentMonth]} ${currentYear}`;
        daysContainer.innerHTML = ''; // Limpiar días anteriores

        // Obtener filtros
        const selectedTurno = document.getElementById('filterTurno').value;
        const selectedRUD = document.getElementById('filterEmployee').value;

        // Rellenar espacios vacíos antes del primer día
        for (let i = 0; i < firstDayOfMonth; i++) {
            daysContainer.innerHTML += '<div class="p-2 border border-gray-100 calendar-day bg-gray-50"></div>';
        }

        // Renderizar los días
        for (let day = 1; day <= daysInMonth; day++) {
            const dateStr = `${currentYear}-${String(currentMonth + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
            const events = calendarEvents[dateStr] || [];

            // Filtrar eventos
            const filteredEvents = events.filter(event => {
                const passesTurno = !selectedTurno || event.turno === selectedTurno;
                const passesRUD = !selectedRUD || event.rud === selectedRUD;
                return passesTurno && passesRUD;
            });

            // Determinar si hay eventos filtrados para colorear el día
            const hasVacations = filteredEvents.some(e => e.tipo === 'Vacaciones');
            const hasIncidents = filteredEvents.some(e => e.tipo === 'Incidencia');
            
            let dayClasses = 'p-2 border border-gray-200 calendar-day text-right cursor-pointer hover:bg-gray-100 transition';
            if (hasVacations && hasIncidents) {
                dayClasses += ' bg-yellow-100'; // Ambos
            } else if (hasVacations) {
                dayClasses += ' bg-green-100'; // Solo vacaciones
            } else if (hasIncidents) {
                dayClasses += ' bg-red-100'; // Solo incidencias
            } else {
                dayClasses += ' bg-white';
            }

            const isToday = new Date().toDateString() === new Date(currentYear, currentMonth, day).toDateString();
            if (isToday) {
                dayClasses += ' border-2 border-indigo-500 font-bold';
            }

            const visibleDots = filteredEvents.slice(0, 4);
            const remaining = filteredEvents.length - visibleDots.length;
            const dotsHtml = visibleDots.map(e => `<span class="event-dot" style="background-color: ${e.tipo === 'Vacaciones' ? '#10B981' : '#EF4444'};" title="${e.nombre} - ${e.detalle}"></span>`).join('');
            const moreText = remaining > 0 ? `<span class="text-xs text-gray-500 block">+${remaining} más</span>` : '';


            const dayHtml = `
                <div class="${dayClasses}" data-date="${dateStr}" onclick="showDayDetails('${dateStr}')">
                    <div class="text-lg font-bold">${day}</div>
                    <div class="flex flex-wrap justify-end items-center mt-1">
                        ${dotsHtml}
                    </div>
                    ${moreText}
                </div>
            `;
            daysContainer.innerHTML += dayHtml;
        }
    }
    
    // Llenar los selectores de filtro del dashboard
    function populateFilters() {
        const turnos = [...new Set(allEmployees.map(e => e.turno))].sort();
        const turnoSelect = document.getElementById('filterTurno');
        turnoSelect.innerHTML = '<option value="">Filtrar por Turno (Todos)</option>';
        turnos.forEach(t => {
            turnoSelect.innerHTML += `<option value="${t}">${t}</option>`;
        });

        const employeeSelect = document.getElementById('filterEmployee');
        employeeSelect.innerHTML = '<option value="">Filtrar por Empleado (Todos)</option>';
        allEmployees.forEach(e => {
            employeeSelect.innerHTML += `<option value="${e.rud}">${e.nombre_completo} (${e.rud})</option>`;
        });
    }

    function showDayDetails(dateStr) {
        const events = calendarEvents[dateStr] || [];
        const modal = document.getElementById('dayDetailModal');
        const title = document.getElementById('modalDateTitle');
        const content = document.getElementById('modalContent');
        
        title.textContent = `Eventos del Día: ${dateStr}`;
        content.innerHTML = '';

        if (events.length === 0) {
            content.innerHTML = '<p class="text-gray-500">No hay vacaciones ni incidencias registradas para este día.</p>';
        } else {
            events.sort((a, b) => a.nombre.localeCompare(b.nombre)); // Ordenar por nombre
            events.forEach(event => {
                content.innerHTML += `
                    <div class="p-3 rounded-lg shadow-sm border ${event.tipo === 'Vacaciones' ? 'border-green-300 bg-green-50' : 'border-red-300 bg-red-50'}">
                        <p class="text-sm font-medium text-gray-900 flex items-center">
                            <span class="event-dot" style="background-color: ${event.tipo === 'Vacaciones' ? '#10B981' : '#EF4444'};"></span>
                            ${event.nombre} (${event.rud})
                        </p>
                        <p class="ml-3 text-xs text-gray-700">Tipo: <span class="font-semibold">${event.tipo}</span></p>
                        <p class="ml-3 text-xs text-gray-700">Detalle: ${event.detalle}</p>
                        <p class="ml-3 text-xs text-gray-700">Turno: ${event.turno}</p>
                    </div>
                `;
            });
        }
        
        modal.classList.remove('hidden');
    }

    function closeModal() {
        document.getElementById('dayDetailModal').classList.add('hidden');
    }

    // --- LÓGICA DE GESTIÓN DE EMPLEADOS (CRUD) ---

    async function loadEmployees() {
        try {
            const employees = await fetchData('/api/empleados');
            allEmployees = employees; // Almacena para filtros y otros selectores
            renderEmployeeTable(employees);
            populateEmployeeSelects(employees);
            populateFilters(); // Actualiza filtros del dashboard
            await loadCalendarData(); // Recarga datos del calendario
            renderCalendar(); // Re-renderiza el calendario
        } catch (error) {
            // Manejado en fetchData
        }
    }

    function renderEmployeeTable(employees) {
        const tbody = document.getElementById('employeeTableBody');
        tbody.innerHTML = '';
        employees.forEach(emp => {
            tbody.innerHTML += `
                <tr class="hover:bg-gray-50">
                    <td class="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">${emp.rud}</td>
                    <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-500">${emp.nombre_completo}</td>
                    <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-500">${emp.turno}</td>
                    <td class="px-6 py-4 whitespace-nowrap text-sm font-medium space-x-2">
                        <button onclick="editEmployee('${emp.rud}')" class="text-indigo-600 hover:text-indigo-900 transition">Modificar</button>
                        <button onclick="deleteEmployee('${emp.rud}')" class="text-red-600 hover:text-red-900 transition">Eliminar</button>
                    </td>
                </tr>
            `;
        });
    }

    async function editEmployee(rud) {
        const employee = allEmployees.find(e => e.rud === rud);
        if (employee) {
            document.getElementById('rud').value = employee.rud;
            document.getElementById('nombre_completo').value = employee.nombre_completo;
            document.getElementById('categoria').value = employee.categoria;
            document.getElementById('adscripcion').value = employee.adscripcion;
            document.getElementById('turno').value = employee.turno;
            
            document.getElementById('rud').disabled = true; // No permitir cambiar el RUD clave
            document.getElementById('employeeMode').value = 'PUT';
            document.getElementById('employeeSubmitBtn').textContent = 'Actualizar Empleado';
        }
    }

    function clearEmployeeForm() {
        document.getElementById('employeeForm').reset();
        document.getElementById('rud').disabled = false;
        document.getElementById('employeeMode').value = 'POST';
        document.getElementById('employeeSubmitBtn').textContent = 'Guardar Empleado';
    }

    async function deleteEmployee(rud) {
        if (confirm(`¿Está seguro de eliminar al empleado con RUD: ${rud}? Esto eliminará también todas sus asignaciones e incidencias.`)) {
            await fetchData('/api/empleados', 'DELETE', { rud });
            loadEmployees();
            showNotification('Empleado eliminado con éxito');
        }
    }

    document.getElementById('employeeForm').addEventListener('submit', async function(e) {
        e.preventDefault();
        const mode = document.getElementById('employeeMode').value;
        const data = {
            rud: document.getElementById('rud').value,
            nombre_completo: document.getElementById('nombre_completo').value,
            categoria: document.getElementById('categoria').value,
            adscripcion: document.getElementById('adscripcion').value,
            turno: document.getElementById('turno').value,
        };
        
        try {
            await fetchData('/api/empleados', mode, data);
            showNotification(`Empleado ${mode === 'POST' ? 'agregado' : 'actualizado'} con éxito`);
            clearEmployeeForm();
            loadEmployees();
        } catch (error) {
            // Manejado en fetchData
        }
    });

    // --- LÓGICA DE GESTIÓN DE VACACIONES (PERIODOS Y ASIGNACIÓN) ---

    // Selectores para asignación de vacaciones y registro de incidencias
    function populateEmployeeSelects(employees) {
        const selectVac = document.getElementById('asign_rud');
        const selectInc = document.getElementById('inc_rud');
        
        [selectVac, selectInc].forEach(select => {
            select.innerHTML = '<option value="">Seleccione Empleado</option>';
            employees.forEach(emp => {
                select.innerHTML += `<option value="${emp.rud}">${emp.nombre_completo} (${emp.rud})</option>`;
            });
        });
    }
    
    // --- Periodos de Vacaciones (CRUD) ---

    async function loadPeriodos() {
        try {
            const periodos = await fetchData('/api/vacaciones');
            renderPeriodoTable(periodos);
            populatePeriodoSelect(periodos);
        } catch (error) {
            // Manejado en fetchData
        }
    }

    function renderPeriodoTable(periodos) {
        const tbody = document.getElementById('periodoTableBody');
        tbody.innerHTML = '';
        periodos.forEach(p => {
            tbody.innerHTML += `
                <tr class="hover:bg-gray-50">
                    <td class="px-4 py-2 text-sm font-medium text-gray-900">${p.periodo}</td>
                    <td class="px-4 py-2 text-sm text-gray-500">${p.fecha_inicial} a ${p.fecha_final}</td>
                    <td class="px-4 py-2 text-sm font-medium space-x-2">
                        <button onclick="editPeriodo('${p.periodo}')" class="text-indigo-600 hover:text-indigo-900 transition">Modif.</button>
                        <button onclick="deletePeriodo('${p.periodo}')" class="text-red-600 hover:text-red-900 transition">Elim.</button>
                    </td>
                </tr>
            `;
        });
    }

    function populatePeriodoSelect(periodos) {
        const select = document.getElementById('asign_periodo');
        select.innerHTML = '<option value="">Seleccione Periodo</option>';
        periodos.forEach(p => {
            select.innerHTML += `<option value="${p.periodo}">${p.periodo} (${p.fecha_inicial} - ${p.fecha_final})</option>`;
        });
        loadAsignaciones(); // Cargar las asignaciones después de cargar los periodos
    }
    
    async function editPeriodo(periodo) {
        const periodos = await fetchData('/api/vacaciones');
        const p = periodos.find(item => item.periodo === periodo);
        if (p) {
            document.getElementById('periodo').value = p.periodo;
            document.getElementById('vac_fecha_inicial').value = p.fecha_inicial;
            document.getElementById('vac_fecha_final').value = p.fecha_final;
            document.getElementById('vac_tipo').value = p.tipo;
            
            document.getElementById('periodo').disabled = true;
            document.getElementById('periodoMode').value = 'PUT';
            document.getElementById('periodoSubmitBtn').textContent = 'Actualizar Periodo';
        }
    }

    async function deletePeriodo(periodo) {
        if (confirm(`¿Está seguro de eliminar el periodo de vacaciones: ${periodo}? Esto eliminará también todas las asignaciones a empleados asociadas.`)) {
            await fetchData('/api/vacaciones', 'DELETE', { periodo });
            showNotification('Periodo eliminado con éxito');
            document.getElementById('periodoForm').reset();
            loadPeriodos();
            loadCalendarData().then(renderCalendar);
        }
    }

    document.getElementById('periodoForm').addEventListener('submit', async function(e) {
        e.preventDefault();
        const mode = document.getElementById('periodoMode').value;
        const data = {
            periodo: document.getElementById('periodo').value,
            fecha_inicial: document.getElementById('vac_fecha_inicial').value,
            fecha_final: document.getElementById('vac_fecha_final').value,
            tipo: document.getElementById('vac_tipo').value,
        };
        
        try {
            await fetchData('/api/vacaciones', mode, data);
            showNotification(`Periodo ${mode === 'POST' ? 'registrado' : 'actualizado'} con éxito`);
            document.getElementById('periodoForm').reset();
            document.getElementById('periodo').disabled = false;
            document.getElementById('periodoMode').value = 'POST';
            document.getElementById('periodoSubmitBtn').textContent = 'Guardar Periodo';
            loadPeriodos();
        } catch (error) {
            // Manejado en fetchData
        }
    });

    // --- Asignación de Vacaciones ---

    async function loadAsignaciones() {
        try {
            const asignaciones = await fetchData('/api/asignacion');
            renderAsignacionTable(asignaciones);
            loadCalendarData().then(renderCalendar);
        } catch (error) {
            // Manejado en fetchData
        }
    }

    function renderAsignacionTable(asignaciones) {
        const tbody = document.getElementById('asignacionTableBody');
        tbody.innerHTML = '';
        asignaciones.forEach(a => {
            tbody.innerHTML += `
                <tr class="hover:bg-gray-50">
                    <td class="px-4 py-2 text-sm font-medium text-gray-900">${a.nombre_completo}</td>
                    <td class="px-4 py-2 text-sm text-gray-500">${a.periodo}</td>
                    <td class="px-4 py-2 text-sm font-medium">
                        <button onclick="deleteAsignacion(${a.id})" class="text-red-600 hover:text-red-900 transition">Eliminar</button>
                    </td>
                </tr>
            `;
        });
    }

    async function deleteAsignacion(id) {
        if (confirm(`¿Está seguro de eliminar esta asignación de vacaciones?`)) {
            await fetchData('/api/asignacion', 'DELETE', { id });
            showNotification('Asignación eliminada con éxito');
            loadAsignaciones();
        }
    }

    document.getElementById('asignacionForm').addEventListener('submit', async function(e) {
        e.preventDefault();
        const data = {
            rud: document.getElementById('asign_rud').value,
            periodo: document.getElementById('asign_periodo').value,
        };
        
        try {
            await fetchData('/api/asignacion', 'POST', data);
            showNotification('Asignación registrada con éxito');
            document.getElementById('asignacionForm').reset();
            loadAsignaciones();
        } catch (error) {
            // Manejado en fetchData
        }
    });

    // --- LÓGICA DE GESTIÓN DE INCIDENCIAS (TIPOS Y PERSONAL) ---

    // --- Tipos de Incidencia (CRUD) ---

    async function loadIncidenciaTipos() {
        try {
            const tipos = await fetchData('/api/incidencias/tipos');
            renderIncidenciaTipoTable(tipos);
            populateIncidenciaTipoSelect(tipos);
        } catch (error) {
            // Manejado en fetchData
        }
    }

    function renderIncidenciaTipoTable(tipos) {
        const tbody = document.getElementById('incidenciaTipoTableBody');
        tbody.innerHTML = '';
        tipos.forEach(t => {
            tbody.innerHTML += `
                <tr class="hover:bg-gray-50">
                    <td class="px-4 py-2 text-sm font-medium text-gray-900">${t.tipo_incidencia}</td>
                    <td class="px-4 py-2 text-sm font-medium">
                        <button onclick="deleteIncidenciaTipo('${t.tipo_incidencia}')" class="text-red-600 hover:text-red-900 transition">Eliminar</button>
                    </td>
                </tr>
            `;
        });
    }

    function populateIncidenciaTipoSelect(tipos) {
        const select = document.getElementById('inc_tipo_incidencia');
        select.innerHTML = '<option value="">Seleccione Tipo</option>';
        tipos.forEach(t => {
            select.innerHTML += `<option value="${t.tipo_incidencia}">${t.tipo_incidencia}</option>`;
        });
        loadIncidenciasPersonal(); // Cargar incidencias personales después de los tipos
    }

    async function deleteIncidenciaTipo(tipo) {
        if (confirm(`¿Está seguro de eliminar el tipo de incidencia: ${tipo}?`)) {
            await fetchData('/api/incidencias/tipos', 'DELETE', { tipo_incidencia: tipo });
            showNotification('Tipo de incidencia eliminado con éxito');
            document.getElementById('incidenciaTipoForm').reset();
            loadIncidenciaTipos();
            loadCalendarData().then(renderCalendar);
        }
    }

    document.getElementById('incidenciaTipoForm').addEventListener('submit', async function(e) {
        e.preventDefault();
        const data = {
            tipo_incidencia: document.getElementById('tipo_incidencia_nombre').value,
        };
        
        try {
            await fetchData('/api/incidencias/tipos', 'POST', data);
            showNotification('Tipo de incidencia registrado con éxito');
            document.getElementById('incidenciaTipoForm').reset();
            loadIncidenciaTipos();
        } catch (error) {
            // Manejado en fetchData
        }
    });

    // --- Incidencias del Personal (CRUD) ---

    async function loadIncidenciasPersonal() {
        try {
            const incidencias = await fetchData('/api/incidencias/personal');
            renderIncidenciasPersonalTable(incidencias);
            loadCalendarData().then(renderCalendar);
        } catch (error) {
            // Manejado en fetchData
        }
    }

    function renderIncidenciasPersonalTable(incidencias) {
        const tbody = document.getElementById('incPersonalTableBody');
        tbody.innerHTML = '';
        incidencias.forEach(i => {
            tbody.innerHTML += `
                <tr class="hover:bg-gray-50">
                    <td class="px-4 py-2 text-sm font-medium text-gray-900">${i.nombre_completo}</td>
                    <td class="px-4 py-2 text-sm text-gray-500">${i.tipo_incidencia}</td>
                    <td class="px-4 py-2 text-sm text-gray-500">${i.fecha_inicial} a ${i.fecha_final}</td>
                    <td class="px-4 py-2 text-sm font-medium space-x-2">
                        <button onclick="editIncidenciaPersonal(${i.id})" class="text-blue-600 hover:text-blue-900 transition">Modif.</button>
                        <button onclick="deleteIncidenciaPersonal(${i.id})" class="text-red-600 hover:text-red-900 transition">Elim.</button>
                    </td>
                </tr>
            `;
        });
    }

    async function editIncidenciaPersonal(id) {
        const incidencias = await fetchData('/api/incidencias/personal');
        const inc = incidencias.find(item => item.id === id);
        if (inc) {
            document.getElementById('incidenciaPersonalId').value = inc.id;
            document.getElementById('inc_rud').value = inc.rud;
            document.getElementById('inc_tipo_incidencia').value = inc.tipo_incidencia;
            document.getElementById('inc_fecha_inicial').value = inc.fecha_inicial;
            document.getElementById('inc_fecha_final').value = inc.fecha_final;
            
            document.getElementById('incidenciaPersonalMode').value = 'PUT';
            document.getElementById('incPersonalSubmitBtn').textContent = 'Actualizar Incidencia';
        }
    }

    function clearIncidenciaPersonalForm() {
        document.getElementById('incidenciaPersonalForm').reset();
        document.getElementById('incidenciaPersonalId').value = '';
        document.getElementById('incidenciaPersonalMode').value = 'POST';
        document.getElementById('incPersonalSubmitBtn').textContent = 'Registrar Incidencia';
    }

    async function deleteIncidenciaPersonal(id) {
        if (confirm(`¿Está seguro de eliminar esta incidencia personal (ID: ${id})?`)) {
            await fetchData('/api/incidencias/personal', 'DELETE', { id });
            showNotification('Incidencia eliminada con éxito');
            loadIncidenciasPersonal();
        }
    }

    document.getElementById('incidenciaPersonalForm').addEventListener('submit', async function(e) {
        e.preventDefault();
        const mode = document.getElementById('incidenciaPersonalMode').value;
        const data = {
            rud: document.getElementById('inc_rud').value,
            tipo_incidencia: document.getElementById('inc_tipo_incidencia').value,
            fecha_inicial: document.getElementById('inc_fecha_inicial').value,
            fecha_final: document.getElementById('inc_fecha_final').value,
            id: document.getElementById('incidenciaPersonalId').value, // Solo para PUT/DELETE
        };
        
        try {
            await fetchData('/api/incidencias/personal', mode, data);
            showNotification(`Incidencia ${mode === 'POST' ? 'registrada' : 'actualizada'} con éxito`);
            clearIncidenciaPersonalForm();
            loadIncidenciasPersonal();
        } catch (error) {
            // Manejado en fetchData
        }
    });


    // --- Inicialización y Carga de Datos ---
    
    document.addEventListener('DOMContentLoaded', () => {
        // Cargar todos los datos al inicio
        loadEmployees();
        loadPeriodos();
        loadIncidenciaTipos();

        // Asegurar que el tab activo se muestre al cargar la página
        const activeTab = '{{ active_tab }}';
        if (activeTab) {
            document.getElementById(activeTab).classList.add('active-tab');
            // Quitar clase activa de los links si es necesario (Flask maneja la ruta)
            document.querySelectorAll('.tab-link').forEach(link => {
                if (link.dataset.tab === activeTab) {
                    link.classList.add('bg-indigo-700');
                } else {
                    link.classList.remove('bg-indigo-700');
                }
            });
        }
    });

</script>

</body>
</html>
"""
