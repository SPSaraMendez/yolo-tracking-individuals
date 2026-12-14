#include <WiFi.h>
#include <WebServer.h>
#include <ESP32Servo.h>

// =====================================================
// CONFIGURACION DE RED Y HARDWARE
// =====================================================
const char* ssid = "Juanram";
const char* password = "hola1178";

WebServer server(80);
Servo myServo;

// Variables de estado del sistema
String targetClass = "Ninguna"; 
int servoAngle = 90; 
bool objetoEncontrado = false;

// =====================================================
// INTERFAZ GRAFICA DEL DASHBOARD (HTML / CSS / JS)
// =====================================================
String getHTMLDashboard() {
  String html = "<!DOCTYPE html><html lang='es'><head>";
  html += "<meta charset='UTF-8'><meta name='viewport' content='width=device-width, initial-scale=1.0'>";
  html += "<title>ESP32 Servo Dashboard</title>";
  html += "<style>";
  html += "body { font-family: 'Segoe UI', sans-serif; background-color: #12141c; color: #e2e8f0; text-align: center; margin: 0; padding: 20px; }";
  html += ".container { max-width: 500px; margin: 0 auto; background: #1a202c; padding: 20px; border-radius: 8px; border: 1px solid #2d3748; box-shadow: 0 4px 6px rgba(0,0,0,0.3); }";
  html += "h1 { color: #4fd1c5; font-size: 22px; margin-bottom: 20px; }";
  html += "select { width: 100%; padding: 12px; background: #2d3748; color: #fff; border: 1px solid #4a5568; border-radius: 4px; font-size: 16px; margin-bottom: 20px; outline: none; }";
  html += "button { width: 100%; background: #4fd1c5; color: #1a202c; border: none; padding: 12px; font-weight: bold; border-radius: 4px; cursor: pointer; font-size: 16px; }";
  html += ".status-card { margin-top: 20px; padding: 15px; background: #2d3748; border-radius: 6px; text-align: left; }";
  html += ".badge { padding: 4px 10px; border-radius: 12px; font-size: 12px; font-weight: bold; float: right; }";
  html += ".badge-online { background: #2f855a; color: #c6f6d5; }";
  html += ".badge-searching { background: #b7791f; color: #fefcbf; }";
  html += "</style></head><body>";
  
  html += "<div class='container'>";
  html += "<h1>Panel de Mando ESP32</h1>";
  
  // Selector de objetivos
  html += "<label style='display:block; margin-bottom:8px; color:#a0aec0;'>Seleccionar Objetivo:</label>";
  html += "<select id='target-select'>";
  html += "<option value='Ninguna'" + String(targetClass == "Ninguna" ? " selected" : "") + ">Ninguna</option>";
  html += "<option value='Andres'" + String(targetClass == "Andres" ? " selected" : "") + ">Andres</option>";
  html += "<option value='Erik'" + String(targetClass == "Erik" ? " selected" : "") + ">Erik</option>";
  html += "<option value='Juan Manuel'" + String(targetClass == "Juan Manuel" ? " selected" : "") + ">Juan Manuel</option>";
  html += "<option value='SARA'" + String(targetClass == "SARA" ? " selected" : "") + ">SARA</option>";
  html += "<option value='Santiago'" + String(targetClass == "Santiago" ? " selected" : "") + ">Santiago</option>";
  html += "</select>";
  html += "<button onclick='enviarNuevoObjetivo()'>Actualizar Objetivo</button>";
  
  // Tarjeta de telemetria
  html += "<div class='status-card'>";
  html += "<p>Objetivo Activo: <strong id='lbl-target' style='color:#4fd1c5;'>" + targetClass + "</strong></p>";
  html += "<p>Angulo Servo: <strong id='lbl-angle'>" + String(servoAngle) + "deg</strong></p>";
  html += "<p>Fijacion IA: <span id='lbl-badge' class='badge " + String(objetoEncontrado ? "badge-online" : "badge-searching") + "'>" + String(objetoEncontrado ? "ENGANCHADO" : "BUSCANDO") + "</span></p>";
  html += "</div>";
  
  html += "</div>";

  // Javascript asincrono para evitar recargas duras de la pagina
  html += "<script>";
  html += "function enviarNuevoObjetivo() {";
  html += "  var valor = document.getElementById('target-select').value;";
  html += "  fetch('/changeTarget?target=' + valor, { method: 'GET' })";
  html += "  .then(() => { document.getElementById('lbl-target').innerText = valor; });";
  html += "}";
  html += "</script>";

  html += "</body></html>";
  return html;
}

// =====================================================
// CONFIGURACION DE ENRUTAMIENTO Y RED
// =====================================================
void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, password);

  // Intentar conexion a red movil/local
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println("\nConexion exitosa a la red WiFi");
  Serial.print("Direccion IP para el Dashboard: http://");
  Serial.println(WiFi.localIP());

  // Configurar pin del Servo (Pin 13)
  myServo.attach(12);
  myServo.write(servoAngle);

  // [RUTA 1] Cargar la interfaz grafica web principal
  server.on("/", []() {
    server.send(200, "text/html", getHTMLDashboard());
  });

  // [RUTA 2] Modificar la persona objetivo de manera asincrona
  server.on("/changeTarget", []() {
    if (server.hasArg("target")) {
      targetClass = server.arg("target");
      Serial.println("Objetivo actualizado en memoria: " + targetClass);
      server.send(200, "text/plain", "OK");
    } else {
      server.send(400, "text/plain", "Error de parametros");
    }
  });

  // [RUTA 3] Endpoint para que tu script local de Python lea el objetivo actual
  server.on("/getTarget", []() {
    server.send(200, "text/plain", targetClass);
  });

  // [RUTA 4] Recibir el estado de fijacion visual (Enganchado o Buscando)
  server.on("/status", []() {
    if (server.hasArg("found")) {
      objetoEncontrado = (server.arg("found") == "true");
    }
    server.send(200, "text/plain", "OK");
  });

  // [RUTA 5] Control fino del Servo accionado desde el script de Python
  server.on("/servo", []() {
    if (!server.hasArg("dir")) {
      server.send(400, "text/plain", "Falta direccion de giro");
      return;
    }
    String dir = server.arg("dir");

    if (dir == "left")  servoAngle -= 5;
    if (dir == "right") servoAngle += 5;
    if (dir == "reset") servoAngle = 90;

    // Acotar limites fisicos del servomotor para evitar daños mecánicos
    if (servoAngle < 0)   servoAngle = 0;
    if (servoAngle > 180) servoAngle = 180;

    myServo.write(servoAngle);
    server.send(200, "text/plain", "OK");
  });

  // Iniciar servidor http
  server.begin();
}

void loop() {
  server.handleClient();
}