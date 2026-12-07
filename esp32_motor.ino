// ESP32 4-motor controller - receives "DIR,SPEED" (speed 0-100) over serial

const int PWM_FREQ = 20000;
const int PWM_RES = 8;

struct Motor {
  int dir1, dir2, pwmPin, ch;
  bool inverted;  // flips direction if the motor is wired the other way
};

Motor motors[4] = {
  {25, 26, 33, 4, false},  // M1
  {32, 27, 14, 5, true},   // M2
  {21, 18, 5,  6, false},  // M3
  {23, 22, 19, 7, false},  // M4
};

void setupPwm(const Motor &m) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttach(m.pwmPin, PWM_FREQ, PWM_RES);
#else
  ledcSetup(m.ch, PWM_FREQ, PWM_RES);
  ledcAttachPin(m.pwmPin, m.ch);
#endif
}

void writePwm(const Motor &m, int duty) {
#if ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(m.pwmPin, duty);
#else
  ledcWrite(m.ch, duty);
#endif
}

// dir: 1 = forward, -1 = backward, 0 = stop
void setMotor(const Motor &m, int dir, int pwm) {
  if (m.inverted) dir = -dir;
  writePwm(m, dir == 0 ? 0 : pwm);
  digitalWrite(m.dir1, dir > 0 ? HIGH : LOW);
  digitalWrite(m.dir2, dir < 0 ? HIGH : LOW);
}

void drive(int left, int right, int speed) {
  int pwm = map(speed, 0, 100, 0, 255);
  setMotor(motors[0], left, pwm);   // M1, M2 = left side
  setMotor(motors[1], left, pwm);
  setMotor(motors[2], right, pwm);  // M3, M4 = right side
  setMotor(motors[3], right, pwm);
}

void stopMotors() {
  drive(0, 0, 0);
}

bool isNumber(const String &s) {
  if (s.length() == 0 || s.length() > 3) return false;
  for (unsigned int i = 0; i < s.length(); i++) {
    if (s[i] < '0' || s[i] > '9') return false;
  }
  return true;
}

void setup() {
  Serial.begin(115200);

  for (const Motor &m : motors) {
    pinMode(m.dir1, OUTPUT);
    pinMode(m.dir2, OUTPUT);
    setupPwm(m);
  }

  stopMotors();
  Serial.println("Enter a command such as FORWARD,50");
}

void loop() {
  if (Serial.available() == 0) return;

  String message = Serial.readStringUntil('\n');
  message.trim();

  int comma = message.indexOf(',');
  if (comma == -1) {
    Serial.println("Error: use FORWARD,50");
    return;
  }

  String direction = message.substring(0, comma);
  String speedText = message.substring(comma + 1);
  direction.trim();
  direction.toUpperCase();
  speedText.trim();

  if (!isNumber(speedText)) {
    Serial.println("Error: speed must be a whole number 0-100");
    return;
  }

  int speed = speedText.toInt();
  if (speed > 100) {
    Serial.println("Error: speed must be a whole number 0-100");
    return;
  }

  Serial.println("Direction: " + direction + "  Speed: " + speed);

  if (direction == "FORWARD")                    drive(1, 1, speed);
  else if (direction == "BACKWARD")              drive(-1, -1, speed);
  else if (direction == "LEFT")                  drive(-1, 1, speed);
  else if (direction == "RIGHT")                 drive(1, -1, speed);
  else if (direction == "STOP" && speed == 0)    stopMotors();
  else Serial.println("Error: invalid direction");
}
