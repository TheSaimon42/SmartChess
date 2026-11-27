
const int filas[8] = {
  2, 3, 4, 5, 6, 7, 8, 9
};

const int columnas[8] = {
  10, 11, 12, 13, A0, A1, A2, A3
};

void setup() {
  Serial.begin(115200);

  for (int i = 0; i < 8; i++) {
    pinMode(filas[i], OUTPUT);
    digitalWrite(filas[i], HIGH);

    pinMode(columnas[i], INPUT_PULLUP);
  }
}

void loop() {

  for (int f = 0; f < 8; f++) {

    digitalWrite(filas[f], LOW);
    delayMicroseconds(100);

    Serial.print(f + 1);

    for (int c = 0; c < 8; c++) {
      int lectura = digitalRead(columnas[c]);

      Serial.print(" ");
      Serial.print(lectura == LOW ? 1 : 0);
    }

    Serial.println();

    digitalWrite(filas[f], HIGH);
  }

  delay(20);
}
