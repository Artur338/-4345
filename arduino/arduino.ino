#include <Servo.h>

const int TRIG_PIN = 9;     
const int ECHO_PIN = 10;  
const int SERVO_PIN = 6;   

const int ANGLE_CLOSED = 0;  
const int ANGLE_OPEN = 90;    
Servo doorServo;
String command = "";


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
  Serial.print("DIST:");
  Serial.println(readDistance());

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
