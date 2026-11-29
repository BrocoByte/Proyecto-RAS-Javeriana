#include <Arduino.h>
#include <WiFi.h>
#include "secrets.h"

const int IN1 = 18;
const int IN2 = 19;

const int IN3 = 21;
const int IN4 = 22;

const bool INVERT_RIGHT_MOTOR = false;
const bool INVERT_LEFT_MOTOR = false;

const int Trigger = 26;
const int Echo = 27;

const int LED_PIN = 2;

const int serverPort = 8080;
WiFiServer server(serverPort);
WiFiClient client;

int motorSpeed = 165;
long obstacleThreshold = 20;

String currentState = "STOPPED";
long lastDistance = 999;
bool obstacleDetected = false;
int obstacleHits = 0;
int clearHits = 0;

const unsigned long SENSOR_INTERVAL_MS = 60;
const unsigned long TELEMETRY_INTERVAL_MS = 250;
const unsigned long LED_BLINK_INTERVAL_MS = 200;
const unsigned long IP_LOG_INTERVAL_MS = 5000;

unsigned long lastSensorTime = 0;
unsigned long lastTelemetryTime = 0;
unsigned long lastLedTime = 0;
unsigned long lastIpTime = 0;
bool ledState = LOW;

void setRightMotor(int dir) {
  if (INVERT_RIGHT_MOTOR) {
    dir = -dir;
  }
  if (dir > 0) {
    analogWrite(IN1, motorSpeed);
    analogWrite(IN2, 0);
  } else if (dir < 0) {
    analogWrite(IN1, 0);
    analogWrite(IN2, motorSpeed);
  } else {
    analogWrite(IN1, 0);
    analogWrite(IN2, 0);
  }
}

void setLeftMotor(int dir) {
  if (INVERT_LEFT_MOTOR) {
    dir = -dir;
  }
  if (dir > 0) {
    analogWrite(IN3, motorSpeed);
    analogWrite(IN4, 0);
  } else if (dir < 0) {
    analogWrite(IN3, 0);
    analogWrite(IN4, motorSpeed);
  } else {
    analogWrite(IN3, 0);
    analogWrite(IN4, 0);
  }
}

void moveForward() {
  setLeftMotor(1);
  setRightMotor(1);
}

void moveBackward() {
  setLeftMotor(-1);
  setRightMotor(-1);
}

void turnLeft() {
  setLeftMotor(-1);
  setRightMotor(1);
}

void turnRight() {
  setLeftMotor(1);
  setRightMotor(-1);
}

void stopMotors() {
  setLeftMotor(0);
  setRightMotor(0);
}

long readDistanceCm() {
  long t;
  long d;

  digitalWrite(Trigger, LOW);
  delayMicroseconds(2);
  digitalWrite(Trigger, HIGH);
  delayMicroseconds(10);
  digitalWrite(Trigger, LOW);

  t = pulseIn(Echo, HIGH, 25000UL);
  if (t == 0) {
    return 999;
  }
  d = t / 59;
  if (d < 2) {
    return 999;
  }
  return d;
}

void sendTelemetry() {
  if (client && client.connected()) {
    String msg = "DIST:" + String(lastDistance) +
                 ",STATE:" + currentState +
                 ",OBS:" + String(obstacleDetected ? 1 : 0);
    client.println(msg);
  }
}

void updateObstacleSensor() {
  lastDistance = readDistanceCm();

  if (lastDistance <= obstacleThreshold) {
    obstacleHits++;
    clearHits = 0;
    if (obstacleHits >= 2) {
      obstacleDetected = true;
    }
  } else if (lastDistance >= obstacleThreshold + 3) {
    clearHits++;
    obstacleHits = 0;
    if (clearHits >= 2) {
      obstacleDetected = false;
    }
  }

  if (obstacleDetected && currentState == "FORWARD") {
    stopMotors();
    currentState = "OBSTACLE_STOP";
    Serial.print("Obstaculo detectado a ");
    Serial.print(lastDistance);
    Serial.println(" cm -> PARADA AUTOMATICA");
    sendTelemetry();
  } else if (!obstacleDetected && currentState == "OBSTACLE_STOP") {
    currentState = "STOPPED";
    sendTelemetry();
  }
}

void handleCommand(String cmd) {
  cmd.trim();
  cmd.toLowerCase();
  if (cmd.length() == 0) {
    return;
  }

  Serial.print("Received from ROS2: ");
  Serial.println(cmd);

  if (cmd == "forward") {
    if (obstacleDetected) {
      stopMotors();
      currentState = "OBSTACLE_STOP";
      Serial.println("Avance bloqueado: obstaculo al frente");
    } else {
      moveForward();
      currentState = "FORWARD";
    }
  } else if (cmd == "backward") {
    moveBackward();
    currentState = "BACKWARD";
  } else if (cmd == "left") {
    turnLeft();
    currentState = "LEFT";
  } else if (cmd == "right") {
    turnRight();
    currentState = "RIGHT";
  } else if (cmd == "stop") {
    stopMotors();
    currentState = "STOPPED";
  } else if (cmd.startsWith("speed:")) {
    int newSpeed = cmd.substring(6).toInt();
    motorSpeed = constrain(newSpeed, 80, 255);
    Serial.print("Nueva velocidad PWM: ");
    Serial.println(motorSpeed);
    if (currentState == "FORWARD") moveForward();
    else if (currentState == "BACKWARD") moveBackward();
    else if (currentState == "LEFT") turnLeft();
    else if (currentState == "RIGHT") turnRight();
  } else if (cmd.startsWith("threshold:")) {
    int newThreshold = cmd.substring(10).toInt();
    obstacleThreshold = constrain(newThreshold, 5, 150);
    Serial.print("Nuevo umbral de obstaculo (cm): ");
    Serial.println(obstacleThreshold);
  }

  sendTelemetry();
}

void setup() {
  Serial.begin(115200);

  pinMode(IN1, OUTPUT);
  pinMode(IN2, OUTPUT);
  pinMode(IN3, OUTPUT);
  pinMode(IN4, OUTPUT);
  digitalWrite(IN1, LOW);
  digitalWrite(IN2, LOW);
  digitalWrite(IN3, LOW);
  digitalWrite(IN4, LOW);
  stopMotors();

  pinMode(Trigger, OUTPUT);
  pinMode(Echo, INPUT);
  digitalWrite(Trigger, LOW);

  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);

  WiFi.begin(ssid, password);
  Serial.print("Connecting to WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(300);
    ledState = !ledState;
    digitalWrite(LED_PIN, ledState);
    Serial.print(".");
  }

  digitalWrite(LED_PIN, HIGH);
  Serial.println("\nWiFi connected");
  Serial.print("IP Address: ");
  Serial.println(WiFi.localIP());

  server.begin();
  Serial.println("Server started on port 8080");
}

void loop() {
  unsigned long now = millis();

  if (server.hasClient()) {
    if (client) {
      client.stop();
    }
    client = server.available();
    client.setTimeout(50);
    Serial.println("ROS2 Client connected");
    sendTelemetry();
  } else if (client && !client.connected()) {
    client.stop();
    stopMotors();
    currentState = "STOPPED";
    Serial.println("ROS2 Client disconnected -> Motors stopped");
  }

  if (client && client.connected() && client.available()) {
    String data = client.readStringUntil('\n');
    handleCommand(data);
  }

  if (now - lastSensorTime >= SENSOR_INTERVAL_MS) {
    lastSensorTime = now;
    updateObstacleSensor();
  }

  if (now - lastTelemetryTime >= TELEMETRY_INTERVAL_MS) {
    lastTelemetryTime = now;
    sendTelemetry();
  }

  if ((!client || !client.connected()) && (now - lastIpTime >= IP_LOG_INTERVAL_MS)) {
    lastIpTime = now;
    Serial.print("Esperando ROS2 | IP: ");
    Serial.print(WiFi.localIP());
    Serial.print(" | Distancia: ");
    Serial.print(lastDistance);
    Serial.println(" cm");
  }

  if (obstacleDetected) {
    if (now - lastLedTime >= LED_BLINK_INTERVAL_MS) {
      lastLedTime = now;
      ledState = !ledState;
      digitalWrite(LED_PIN, ledState);
    }
  } else {
    digitalWrite(LED_PIN, HIGH);
  }
}
