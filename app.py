from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit
import random

app = Flask(__name__)
# cors_allowed_origins="*" permite que los celulares se conecten al IP de tu PC
socketio = SocketIO(app, cors_allowed_origins="*")

# Diccionario para almacenar: { sid: {'nombre': str, 'frase': str, 'anfitrion': bool} }
jugadores = {}

@app.route("/")
def index():
    return render_template("index.html")

@socketio.on('registrar_jugador')
def registrar_jugador(datos):
    nombre = datos.get('nombre', '').strip()
    frase = datos.get('frase', '').strip() 
    
    if not nombre or not frase:
        emit('error', {'mensaje': 'Nombre y palabra son obligatorios.'})
        return

    # El primero en entrar a la sala vacía es el anfitrión
    es_anfitrion = len(jugadores) == 0
    jugadores[request.sid] = {
        'nombre': nombre, 
        'frase': frase, 
        'anfitrion': es_anfitrion
    }
    
    print(f"DEBUG: {nombre} se ha unido. Anfitrión: {es_anfitrion}")
    
    # Informamos a todos la nueva lista de nombres
    enviar_lista_jugadores()
    
    # Si es el primer jugador, le enviamos el evento especial para activar sus botones
    if es_anfitrion:
        emit('asignar_anfitrion', room=request.sid)

def enviar_lista_jugadores():
    """Envía la lista de nombres actuales a todos los conectados."""
    lista_nombres = [info['nombre'] for info in jugadores.values()]
    emit('jugadores_actualizados', {'nombres': lista_nombres}, broadcast=True)

@socketio.on('disconnect')
def al_desconectar():
    if request.sid in jugadores:
        fue_anfitrion = jugadores[request.sid]['anfitrion']
        nombre_saliente = jugadores[request.sid]['nombre']
        del jugadores[request.sid]
        
        print(f"DEBUG: {nombre_saliente} se desconectó.")

        # Si el que se fue era el jefe, pasamos el mando al siguiente en la lista
        if fue_anfitrion and jugadores:
            nuevo_sid = list(jugadores.keys())[0]
            jugadores[nuevo_sid]['anfitrion'] = True
            emit('asignar_anfitrion', room=nuevo_sid)
            print(f"DEBUG: Nuevo anfitrión asignado: {jugadores[nuevo_sid]['nombre']}")
            
        enviar_lista_jugadores()

@socketio.on('iniciar_juego')   
def iniciar_juego():
    # Validación de seguridad: Solo el anfitrión puede iniciar
    if not jugadores.get(request.sid, {}).get('anfitrion'):
        return
    
    ids = list(jugadores.keys())
    if len(ids) < 3:
        emit('error', {'mensaje': 'Se necesitan al menos 3 jugadores para jugar.'})
        return

    # 1. Elegir al Dueño de la frase al azar
    id_dueno = random.choice(ids)
    frase_elegida = jugadores[id_dueno]['frase']
    
    # 2. Elegir al Impostor (cualquiera que no sea el dueño de la frase)
    posibles_impostores = [sid for sid in ids if sid != id_dueno]
    id_impostor = random.choice(posibles_impostores)

    print(f"JUEGO: Frase '{frase_elegida}' de {jugadores[id_dueno]['nombre']}. Impostor: {jugadores[id_impostor]['nombre']}")

    # 3. Repartir la información
    for sid in ids:
        if sid == id_impostor:
            emit('recibir_rol', {
                'rol': 'impostor', 
                'mensaje': '¡Sos el IMPOSTOR! No tenés la frase. Intentá descubrirla sin que te pillen.'
            }, room=sid)
        elif sid == id_dueno:
            nombre_impostor = jugadores[id_impostor]['nombre']
            emit('recibir_rol', {
                'rol': 'espectador', 
                'mensaje': f'Tu frase "{frase_elegida}" fue elegida. El impostor es: {nombre_impostor}. Sos el juez/espectador.'
            }, room=sid)
        else:
            emit('recibir_rol', {
                'rol': 'jugador', 
                'mensaje': f'La frase secreta es: {frase_elegida}'
            }, room=sid)

# --- LÓGICA DE REINICIO ---

@socketio.on('solicitar_nueva_ronda')
def solicitar_nueva_ronda():
    """El anfitrión pide a todos que piensen una frase nueva."""
    if jugadores.get(request.sid, {}).get('anfitrion'):
        # Enviamos a todos el evento que dispara el 'prompt' en JS
        emit('ir_a_nueva_frase', broadcast=True)

@socketio.on('actualizar_frase')
def actualizar_frase(datos):
    """Actualiza la frase de un jugador antes de la siguiente ronda."""
    nueva_frase = datos.get('frase', '').strip()
    if request.sid in jugadores and nueva_frase:
        jugadores[request.sid]['frase'] = nueva_frase
        print(f"DEBUG: {jugadores[request.sid]['nombre']} cambió su frase para la siguiente ronda.")

if __name__ == '__main__':
    # host="0.0.0.0" permite conexiones externas en tu red local WiFi
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)