#include <Servo.h>

const int TRIG_PIN = 9;     // HC-SR04 TRIG
const int ECHO_PIN = 10;    // HC-SR04 ECHO
const int SERVO_PIN = 6;    // сигнал сервопривода

const int ANGLE_CLOSED = 0;   // дверь закрыта
const int ANGLE_OPEN = 90;    // дверь открыта

Servo doorServo;
String command = "";

// Расстояние до объекта в см (400, если эхо не получено)
int readDistance() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);
  long duration = pulseIn(ECHO_PIN, HIGH, 30000);
  if (duration == 0) return 400;
  return duration / 58;
}

void setup() {
  Serial.begin(9600);
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  doorServo.attach(SERVO_PIN);
  doorServo.write(ANGLE_CLOSED);
}

void loop() {
  // 1. Отправляем расстояние: DIST:<число>
  Serial.print("DIST:");
  Serial.println(readDistance());

  // 2. Принимаем команды от Python: OPEN / CLOSE
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      command.trim();
      if (command == "OPEN") {
        doorServo.write(ANGLE_OPEN);
        Serial.println("DOOR:OPEN");
      } else if (command == "CLOSE") {
        doorServo.write(ANGLE_CLOSED);
        Serial.println("DOOR:CLOSED");
      }
      command = "";
    } else {
      command += c;
    }
  }
  delay(200);
}
