import cv2
import requests
import time
from ultralytics import YOLO

# =====================================================
# CONFIGURACION
# =====================================================
# La IP que se ve en tu navegador web
ESP32_IP = "http://172.17.71.220/"

# Tu ruta exacta al modelo entrenado
MODEL_PATH = r"D:\Proyectos\IA_YOLO26\runs\detect\runs\train\roboflow_persons-3\weights\best.pt"

INTERVALO_PETICION = 0.15
TOLERANCIA = 60
TIMEOUT_PERDIDA = 10000.0

# Variable dinamica (se actualizara desde el ESP32)
TARGET_PERSON = "Ninguna"

ultimo_envio = time.time()
ultimo_objetivo_visto = time.time()
ultimo_intento_status = 0

# =====================================================
# FUNCIONES ESP32
# =====================================================
def obtener_objetivo_esp32(ultimo_objetivo="Ninguna"):
    """
    Pregunta al ESP32 cuál es la persona seleccionada en la web.
    Si falla, conserva y devuelve el 'ultimo_objetivo'.
    """
    try:
        response = requests.get(f"{ESP32_IP}/getTarget", timeout=0.2)
        if response.status_code == 200:
            return response.text.strip()
    except requests.exceptions.RequestException:
        # Si hay timeout o error de conexión, no hacemos nada y el código sigue abajo
        pass
    
    # Si llegó aquí es porque falló el try o el status_code no fue 200.
    # Devolvemos el último que teníamos guardado.
    return ultimo_objetivo

def enviar_estado_fijacion(encontrado):
    """Le avisa al ESP32 si la IA esta viendo o no al objetivo."""
    try:
        val = "true" if encontrado else "false"
        requests.get(f"{ESP32_IP}/status?found={val}", timeout=0.2)
    except requests.exceptions.RequestException:
        pass

def enviar_comando_servo(direccion):
    try:
        requests.get(f"{ESP32_IP}/servo?dir={direccion}", timeout=0.2)
        print(f"[ESP32] -> {direccion}")
    except requests.exceptions.RequestException:
        print("[ERROR] No se pudo enviar comando al servo")

def reset_servo():
    try:
        requests.get(f"{ESP32_IP}/servo?dir=reset", timeout=0.2)
        print("[ESP32] -> reset")
    except requests.exceptions.RequestException:
        pass

# =====================================================
# INICIALIZAR YOLO Y CAMARA
# =====================================================
print("Cargando modelo YOLO...")
model = YOLO(MODEL_PATH)
clases_yolo = model.names
print("Clases encontradas:", clases_yolo)

cap = cv2.VideoCapture(0)
if not cap.isOpened():
    print("No se pudo abrir la webcam")
    exit()

ancho = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
alto = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
centro_pantalla = ancho // 2

print("Sistema de Tracking Sincronizado Activo")

# =====================================================
# LOOP PRINCIPAL
# =====================================================
while True:
    ret, frame = cap.read()
    if not ret:
        break

    frame = cv2.flip(frame, 1)
    tiempo_actual = time.time()
    objetivo_encontrado = False

    # Cada 10 fotogramas preguntamos al ESP32 si el usuario cambio de persona en la web
    if int(tiempo_actual * 10) % 5 == 0:
        TARGET_PERSON = obtener_objetivo_esp32()

    # Inferencia YOLOv8
    results = model(frame, verbose=False)[0]

    for box in results.boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        class_id = int(box.cls[0])
        confianza = float(box.conf[0])
        nombre = clases_yolo[class_id]

        if confianza < 0.5:
            continue

        # Validar si el que esta en la camara coincide con la web del ESP32
        if TARGET_PERSON != "Ninguna" and nombre.lower() == TARGET_PERSON.lower():
            objetivo_encontrado = True
            ultimo_objetivo_visto = tiempo_actual

            x_centro = (x1 + x2) // 2
            y_centro = (y1 + y2) // 2

            # Cuadro verde para el objetivo activo
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
            cv2.circle(frame, (x_centro, y_centro), 5, (0, 0, 255), -1)
            cv2.putText(frame, f"SIGUIENDO: {nombre} ({confianza:.2f})", (x1, y1 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2)

            # Control de Movimiento del Servo
            if tiempo_actual - ultimo_envio >= INTERVALO_PETICION:
                if x_centro < centro_pantalla - TOLERANCIA:
                    enviar_comando_servo("right")
                    ultimo_envio = tiempo_actual
                elif x_centro > centro_pantalla + TOLERANCIA:
                    enviar_comando_servo("left")
                    ultimo_envio = tiempo_actual
        else:
            # Cuadro azul para cualquier otra persona detectada que no sea el objetivo
            cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 0), 1)
            cv2.putText(frame, nombre, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 1)

    # Actualizar la telemetria en la interfaz del ESP32 (ENGANCHADO / BUSCANDO)
    if tiempo_actual - ultimo_intento_status > 0.5:
        enviar_estado_fijacion(objetivo_encontrado)
        ultimo_intento_status = tiempo_actual

    # Si se pierde de vista, se recentra el servo despues del timeout
    if TARGET_PERSON != "Ninguna" and not objetivo_encontrado:
        if tiempo_actual - ultimo_objetivo_visto > TIMEOUT_PERDIDA:
            reset_servo()
            ultimo_objetivo_visto = tiempo_actual

    # GUI en la ventana de la computadora
    cv2.putText(frame, f"Objetivo de la Web: {TARGET_PERSON}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    
    if TARGET_PERSON == "Ninguna":
        cv2.putText(frame, "Esperando seleccion en Dashboard...", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 165, 255), 2)
    elif not objetivo_encontrado:
        cv2.putText(frame, "Buscando objetivo...", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
    else:
        cv2.putText(frame, "OBJETIVO FIJADO", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

    # Lineas de guia central
    cv2.line(frame, (centro_pantalla - TOLERANCIA, 0), (centro_pantalla - TOLERANCIA, alto), (255, 255, 0), 1)
    cv2.line(frame, (centro_pantalla + TOLERANCIA, 0), (centro_pantalla + TOLERANCIA, alto), (255, 255, 0), 1)
    cv2.line(frame, (centro_pantalla, 0), (centro_pantalla, alto), (0, 255, 255), 1)

    cv2.imshow("YOLO + ESP32 Tracking", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
print("Sistema apagado")