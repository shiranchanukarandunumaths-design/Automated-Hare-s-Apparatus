/*
 * Dual-Tube Simultaneous Capacitive Water Level Sensor (2 x 80 cm Tubes)
 * Uses ATmega328P Analog Comparator + ADC Mux (ACME=1) + Timer1 Input Capture (ICP1)
 *
 * Wiring (Dual Parallel Tubes):
 *   - Reference V_ref = 0.5 * Vcc (2.50 V) on D6 (AIN0 +):
 *       5V ---> [ 10k ohm ] ---> D6 (AIN0) <--- [ 10k ohm ] <--- GND
 *       Optional: 100 nF ceramic cap from D6 to GND.
 *   - Tube 1 on A0 (ADC0):
 *       5V ---> [ R_c1 (e.g. 220k ohm) ] ---> A0 ---> Tube 1 Strip A (Sense)
 *       GND ----------------------------------------> Tube 1 Strip B (Ground/Shield)
 *   - Tube 2 on A1 (ADC1):
 *       5V ---> [ R_c2 (e.g. 220k ohm) ] ---> A1 ---> Tube 2 Strip A (Sense)
 *       GND ----------------------------------------> Tube 2 Strip B (Ground/Shield)
 *
 * Simultaneous Interleaved Measurement & Shielding:
 *   Each 1 ms slot measures Tube 1 (A0) then Tube 2 (A1) across a 100 ms window
 *   (100 pairs = 5 cycles of 50 Hz and 6 cycles of 60 Hz for BOTH tubes).
 *   While measuring one tube, the other tube's pin is held OUTPUT LOW (0 V) as a guard shield
 *   to eliminate capacitive crosstalk between parallel tubes.
 */

#include <Arduino.h>
#include <EEPROM.h>

const uint8_t PIN_VREF_AIN0  = 6;   // PD6 = AIN0 (+)
const uint8_t PIN_STATUS_LED = 13;

const uint8_t  BURST_PAIRS        = 100;  // 100 pairs over 100 ms (rejects 50 Hz & 60 Hz)
const uint16_t SLOT_INTERVAL_US   = 1000; // 1 ms per pair
const uint16_t DISCHARGE_US       = 180;  // Discharge duration
const uint8_t  MAX_OVERFLOWS      = 8;    // ~32.8 ms timeout per single sample

const uint32_t EEPROM_MAGIC = 0x574C5632; // "WLV2"
const uint8_t  MAX_LUT_PTS  = 16;

struct ChannelCal {
  float   tubeLengthCm;
  float   rChargeMohm;
  float   zeroTicks;
  float   slopeCmPerTick;
  uint8_t lutCount;
  float   lutTicks[MAX_LUT_PTS];
  float   lutCm[MAX_LUT_PTS];
};

struct DualCalibrationData {
  uint32_t   magic;
  ChannelCal ch[2];
};

struct ChannelStats {
  uint32_t valid;
  uint32_t timeouts;
  uint32_t highErrs;
  double   sumTicks;
  double   sumSqTicks;
  uint32_t minTicks;
  uint32_t maxTicks;
  bool     aborted;
};

DualCalibrationData cal;
bool streamEnabled = true;

void loadCalibration();
void saveCalibration();
void resetCalibration();
void handleSerialCommands();
float ticksToCm(uint8_t idx, float ticks);

// Measure one RC charge cycle on channel idx (0 = A0/PC0, 1 = A1/PC1).
// Returns 16 MHz ticks, 0xFFFFFFFF on timeout, or 0xFFFFFFFE if comparator already tripped low.
uint32_t measureChannelTicks(uint8_t idx) {
  uint8_t activeBit = (idx == 0) ? PC0 : PC1;

  // 1. Keep BOTH A0 and A1 discharged LOW (other channel stays grounded as guard shield)
  PORTC &= ~((1 << PC0) | (1 << PC1));
  DDRC  |=  (1 << PC0) | (1 << PC1);
  delayMicroseconds(DISCHARGE_US);

  // 2. Route channel idx (ADC0 or ADC1) to Analog Comparator negative input (-)
  ADMUX = idx & 0x07;

  // 3. Configure Timer1 stopped & Analog Comparator routed to ICP1
  TCCR1A = 0;
  TCCR1B = 0;
  TCNT1  = 0;
  ACSR   = (1 << ACIC) | (1 << ACI);
  delayMicroseconds(3);

  // Since V_AIN0 (D6) = 2.50 V (+) and V_Ax = 0.00 V (-), ACO must be 1 initially.
  if (!(ACSR & (1 << ACO))) {
    return 0xFFFFFFFEUL;
  }

  TIFR1 = (1 << ICF1) | (1 << TOV1);

  // 4. Release active channel to Hi-Z INPUT and start Timer1 @ 16 MHz simultaneously.
  // ICES1 = 0 -> capture on FALLING edge of ACO (when V_Ax rises above V_D6 = 2.50 V).
  uint8_t sreg = SREG;
  cli();
  TCNT1  = 0;
  DDRC  &= ~(1 << activeBit); // Release Ax to INPUT (PORTC bit is 0 -> no pull-up)
  TCCR1B = (1 << CS10);       // Falling edge capture (ICES1=0), prescaler=1
  SREG   = sreg;

  // 5. Wait for Hardware Input Capture (ICF1)
  uint32_t overflows = 0;
  while (!(TIFR1 & (1 << ICF1))) {
    if (TIFR1 & (1 << TOV1)) {
      TIFR1 = (1 << TOV1);
      overflows++;
      if (overflows >= MAX_OVERFLOWS) {
        TCCR1B = 0;
        PORTC &= ~(1 << activeBit);
        DDRC  |=  (1 << activeBit);
        return 0xFFFFFFFFUL;
      }
    }
  }

  TCCR1B = 0;
  uint16_t captured = ICR1;
  if ((TIFR1 & (1 << TOV1)) && captured < 0x8000) {
    overflows++;
  }

  // Re-discharge active channel immediately
  PORTC &= ~(1 << activeBit);
  DDRC  |=  (1 << activeBit);

  return (overflows << 16) | (uint32_t)captured;
}

void runChannelDiag(uint8_t idx, const ChannelStats& st, uint8_t& d6_gt_1v1, uint8_t& ax_5ms, uint8_t& ax_120ms, uint16_t& ax_mv, uint8_t& d6_chg_hi, const char*& hint) {
  uint8_t bit = (idx == 0) ? PC0 : PC1;
  DIDR0 &= ~((1 << ADC0D) | (1 << ADC1D));
  DIDR1 &= ~(1 << AIN0D);

  uint8_t d6_dig = (PIND >> PD6) & 1;

  PORTC &= ~(1 << bit);
  DDRC  |=  (1 << bit);
  delayMicroseconds(400);
  DDRC  &= ~(1 << bit);
  delay(5);
  ax_5ms = (PINC >> bit) & 1;

  // Temporarily enable ADC to measure exact voltage on Ax (in mV)
  ADCSRB &= ~(1 << ACME);
  ADCSRA |= (1 << ADEN);
  analogReference(DEFAULT);
  uint16_t rawAdc = analogRead(idx == 0 ? A0 : A1);
  ax_mv = (uint16_t)((rawAdc * 5000UL) / 1023UL);
  ADCSRA &= ~(1 << ADEN);
  ADCSRB |= (1 << ACME);

  delay(115);
  ax_120ms = (PINC >> bit) & 1;

  // Also test if D6 charges HIGH after brief discharge (detects old single-tube wiring on D6!)
  PORTD &= ~(1 << PD6);
  DDRD  |=  (1 << PD6);
  delayMicroseconds(400);
  DDRD  &= ~(1 << PD6);
  delay(5);
  d6_chg_hi = (PIND >> PD6) & 1;

  ADMUX = idx & 0x07;
  ACSR = 0;
  delayMicroseconds(5);
  bool ax_above_d6 = !(ACSR & (1 << ACO));

  PORTC &= ~(1 << bit);
  DDRC  |=  (1 << bit);
  DIDR0 |= (1 << ADC0D) | (1 << ADC1D);
  DIDR1 |= (1 << AIN0D);
  d6_gt_1v1 = d6_dig;

  if (st.highErrs > st.timeouts) {
    hint = "Comparator saw Ax >= D6 while Ax=0V. Check 10k+10k V_ref divider on D6 (2.50 V).";
  } else if (d6_chg_hi == 1 && ax_mv < 2000) {
    hint = "D6 is charging to 5V while A0/A1 are low — breadboard looks wired for single-tube (D6/D7) instead of A0/A1!";
  } else if (ax_5ms == 1 && !ax_above_d6) {
    hint = "Pin charged HIGH normally, so V_D6 is stuck near 5V. Check 10k R2 from D6 to GND.";
  } else if (ax_120ms == 1 && !ax_above_d6) {
    hint = "Pin charged very slowly (check for large cap or moisture leakage).";
  } else {
    hint = "Pin never reached HIGH in 120ms. Check R_c (220k) from 5V to pin, or check strip short/leakage to GND.";
  }
}

void printChannelJson(uint8_t idx, const ChannelStats& st) {
  if (st.valid == 0) {
    const char* errType = (st.highErrs > st.timeouts) ? "ERR_VREF_OR_HIGH" : "ERR_TIMEOUT";
    uint8_t d6d = 0, ax5 = 0, ax120 = 0, d6chg = 0;
    uint16_t axmv = 0;
    const char* hint = "";
    runChannelDiag(idx, st, d6d, ax5, ax120, axmv, d6chg, hint);

    Serial.print(F("{\"status\":\""));
    Serial.print(errType);
    Serial.print(F("\",\"timeouts\":"));
    Serial.print(st.timeouts);
    Serial.print(F(",\"high_errs\":"));
    Serial.print(st.highErrs);
    Serial.print(F(",\"diag\":{\"d6_dig\":"));
    Serial.print(d6d);
    Serial.print(F(",\"d6_chg_hi\":"));
    Serial.print(d6chg);
    Serial.print(F(",\"ax_mv\":"));
    Serial.print(axmv);
    Serial.print(F(",\"ax_5ms\":"));
    Serial.print(ax5);
    Serial.print(F(",\"ax_120ms\":"));
    Serial.print(ax120);
    Serial.print(F("},\"hint\":\""));
    Serial.print(hint);
    Serial.print(F("\"}"));
    return;
  }

  double meanTicks = st.sumTicks / (double)st.valid;
  double variance = (st.sumSqTicks / (double)st.valid) - (meanTicks * meanTicks);
  if (variance < 0.0) variance = 0.0;
  double stdTicks = sqrt(variance);

  double meanUs = meanTicks * 0.0625;
  double stdUs  = stdTicks * 0.0625;
  double capPf  = meanUs / (cal.ch[idx].rChargeMohm * 0.69314718);
  float  levelCm = ticksToCm(idx, (float)meanTicks);

  Serial.print(F("{\"status\":\"OK\",\"ticks\":"));
  Serial.print(meanTicks, 2);
  Serial.print(F(",\"us\":"));
  Serial.print(meanUs, 3);
  Serial.print(F(",\"pf\":"));
  Serial.print(capPf, 2);
  Serial.print(F(",\"cm\":"));
  Serial.print(levelCm, 2);
  Serial.print(F(",\"std_ticks\":"));
  Serial.print(stdTicks, 2);
  Serial.print(F(",\"std_us\":"));
  Serial.print(stdUs, 4);
  Serial.print(F(",\"min_ticks\":"));
  Serial.print(st.minTicks);
  Serial.print(F(",\"max_ticks\":"));
  Serial.print(st.maxTicks);
  Serial.print(F(",\"n\":"));
  Serial.print(st.valid);
  Serial.print(F(",\"timeouts\":"));
  Serial.print(st.timeouts);
  Serial.print(F(",\"high_errs\":"));
  Serial.print(st.highErrs);
  Serial.print(F("}"));
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_STATUS_LED, OUTPUT);

  // D6 (AIN0) is pure Hi-Z INPUT for 2.50 V reference divider
  pinMode(PIN_VREF_AIN0, INPUT);
  digitalWrite(PIN_VREF_AIN0, LOW);

  // Disable ADC so ADC MUX feeds Analog Comparator (-) via ACME
  ADCSRA &= ~(1 << ADEN);
  ADCSRB |=  (1 << ACME);

  // Disable digital input buffers on AIN0 (D6), ADC0 (A0), ADC1 (A1)
  DIDR1 = (1 << AIN0D);
  DIDR0 = (1 << ADC0D) | (1 << ADC1D);

  // Keep A0 and A1 discharged initially
  PORTC &= ~((1 << PC0) | (1 << PC1));
  DDRC  |=  (1 << PC0) | (1 << PC1);

  loadCalibration();

  Serial.println(F("{\"event\":\"boot\",\"fw\":\"2.0.0\",\"board\":\"arduino_uno\",\"mode\":\"dual_rc_comparator\",\"pins\":{\"vref\":\"D6\",\"ch1\":\"A0\",\"ch2\":\"A1\"}}"));
}

void initStats(ChannelStats& s) {
  s.valid = 0;
  s.timeouts = 0;
  s.highErrs = 0;
  s.sumTicks = 0.0;
  s.sumSqTicks = 0.0;
  s.minTicks = 0xFFFFFFFFUL;
  s.maxTicks = 0;
  s.aborted = false;
}

void recordSample(ChannelStats& s, uint32_t t) {
  if (t == 0xFFFFFFFFUL) {
    s.timeouts++;
  } else if (t == 0xFFFFFFFEUL) {
    s.highErrs++;
  } else {
    s.valid++;
    double td = (double)t;
    s.sumTicks += td;
    s.sumSqTicks += td * td;
    if (t < s.minTicks) s.minTicks = t;
    if (t > s.maxTicks) s.maxTicks = t;
  }
}

void loop() {
  handleSerialCommands();

  if (!streamEnabled) {
    delay(20);
    return;
  }

  ChannelStats st[2];
  initStats(st[0]);
  initStats(st[1]);

  uint32_t burstStart = micros();
  for (uint8_t i = 0; i < BURST_PAIRS; i++) {
    uint32_t targetTime = burstStart + (uint32_t)i * SLOT_INTERVAL_US;
    while ((int32_t)(micros() - targetTime) < 0) {
      // Uniform phase sampling across 100 ms
    }

    for (uint8_t ch = 0; ch < 2; ch++) {
      if (st[ch].aborted) continue;
      uint32_t t = measureChannelTicks(ch);
      recordSample(st[ch], t);
      if (i >= 4 && st[ch].valid == 0) {
        st[ch].aborted = true;
      }
    }

    if (st[0].aborted && st[1].aborted) {
      break;
    }
  }

  digitalWrite(PIN_STATUS_LED, !digitalRead(PIN_STATUS_LED));

  Serial.print(F("{\"mode\":\"dual\",\"ch1\":"));
  printChannelJson(0, st[0]);
  Serial.print(F(",\"ch2\":"));
  printChannelJson(1, st[1]);
  Serial.println(F("}"));
}

float ticksToCm(uint8_t idx, float ticks) {
  const ChannelCal& c = cal.ch[idx];
  if (c.lutCount >= 2) {
    if (ticks <= c.lutTicks[0]) {
      float dx = c.lutTicks[1] - c.lutTicks[0];
      if (fabs(dx) < 1e-4) return c.lutCm[0];
      return c.lutCm[0] + (ticks - c.lutTicks[0]) * (c.lutCm[1] - c.lutCm[0]) / dx;
    }
    for (uint8_t i = 0; i < c.lutCount - 1; i++) {
      if (ticks <= c.lutTicks[i + 1] || i == c.lutCount - 2) {
        float dx = c.lutTicks[i + 1] - c.lutTicks[i];
        if (fabs(dx) < 1e-4) return c.lutCm[i];
        return c.lutCm[i] + (ticks - c.lutTicks[i]) * (c.lutCm[i + 1] - c.lutCm[i]) / dx;
      }
    }
  }
  return (ticks - c.zeroTicks) * c.slopeCmPerTick;
}

void resetChannel(ChannelCal& c) {
  c.tubeLengthCm = 80.0f;
  c.rChargeMohm = 0.22f;
  c.zeroTicks = 400.0f;
  c.slopeCmPerTick = 0.02f;
  c.lutCount = 0;
}

void resetCalibration() {
  cal.magic = EEPROM_MAGIC;
  resetChannel(cal.ch[0]);
  resetChannel(cal.ch[1]);
}

void loadCalibration() {
  EEPROM.get(0, cal);
  if (cal.magic != EEPROM_MAGIC || isnan(cal.ch[0].tubeLengthCm) || cal.ch[0].tubeLengthCm <= 0.0f) {
    resetCalibration();
  }
}

void saveCalibration() {
  cal.magic = EEPROM_MAGIC;
  EEPROM.put(0, cal);
}

void printChannelCal(uint8_t idx) {
  const ChannelCal& c = cal.ch[idx];
  Serial.print(F("{\"tube_cm\":"));
  Serial.print(c.tubeLengthCm, 2);
  Serial.print(F(",\"r_mohm\":"));
  Serial.print(c.rChargeMohm, 4);
  Serial.print(F(",\"zero_ticks\":"));
  Serial.print(c.zeroTicks, 3);
  Serial.print(F(",\"slope\":"));
  Serial.print(c.slopeCmPerTick, 6);
  Serial.print(F(",\"lut_count\":"));
  Serial.print(c.lutCount);
  Serial.print(F(",\"lut\":["));
  for (uint8_t i = 0; i < c.lutCount; i++) {
    if (i > 0) Serial.print(',');
    Serial.print('[');
    Serial.print(c.lutTicks[i], 2);
    Serial.print(',');
    Serial.print(c.lutCm[i], 2);
    Serial.print(']');
  }
  Serial.print(F("]}"));
}

void handleSerialCommands() {
  if (!Serial.available()) return;
  String line = Serial.readStringUntil('\n');
  line.trim();
  if (line.length() == 0) return;

  if (line == F("PING")) {
    Serial.println(F("{\"event\":\"pong\",\"fw\":\"2.0.0\",\"mode\":\"dual\"}"));
  } else if (line == F("GET_CAL")) {
    Serial.print(F("{\"event\":\"cal\",\"ch1\":"));
    printChannelCal(0);
    Serial.print(F(",\"ch2\":"));
    printChannelCal(1);
    Serial.println(F("}"));
  } else if (line.startsWith(F("SET_R,"))) {
    int c1 = line.indexOf(',', 6);
    if (c1 > 6) {
      int ch = line.substring(6, c1).toInt();
      float r = line.substring(c1 + 1).toFloat();
      if ((ch == 1 || ch == 2) && r > 0.001f && r < 1000.0f) {
        cal.ch[ch - 1].rChargeMohm = r;
        saveCalibration();
        Serial.println(F("{\"event\":\"ack\",\"cmd\":\"SET_R\"}"));
      }
    }
  } else if (line.startsWith(F("SET_LEN,"))) {
    int c1 = line.indexOf(',', 8);
    if (c1 > 8) {
      int ch = line.substring(8, c1).toInt();
      float l = line.substring(c1 + 1).toFloat();
      if ((ch == 1 || ch == 2) && l > 1.0f && l <= 500.0f) {
        cal.ch[ch - 1].tubeLengthCm = l;
        saveCalibration();
        Serial.println(F("{\"event\":\"ack\",\"cmd\":\"SET_LEN\"}"));
      }
    }
  } else if (line.startsWith(F("SET_LINEAR,"))) {
    int c1 = line.indexOf(',', 11);
    int c2 = (c1 > 0) ? line.indexOf(',', c1 + 1) : -1;
    if (c1 > 11 && c2 > c1) {
      int ch = line.substring(11, c1).toInt();
      if (ch == 1 || ch == 2) {
        cal.ch[ch - 1].zeroTicks = line.substring(c1 + 1, c2).toFloat();
        cal.ch[ch - 1].slopeCmPerTick = line.substring(c2 + 1).toFloat();
        cal.ch[ch - 1].lutCount = 0;
        saveCalibration();
        Serial.println(F("{\"event\":\"ack\",\"cmd\":\"SET_LINEAR\"}"));
      }
    }
  } else if (line.startsWith(F("SET_LUT,"))) {
    int c1 = line.indexOf(',', 8);
    int c2 = (c1 > 0) ? line.indexOf(',', c1 + 1) : -1;
    if (c1 > 8 && c2 > c1) {
      int ch = line.substring(8, c1).toInt();
      int n = line.substring(c1 + 1, c2).toInt();
      if ((ch == 1 || ch == 2) && n >= 2 && n <= MAX_LUT_PTS) {
        int idx = c2 + 1;
        bool ok = true;
        ChannelCal& target = cal.ch[ch - 1];
        for (int i = 0; i < n; i++) {
          int k1 = line.indexOf(',', idx);
          if (k1 < 0) { ok = false; break; }
          float tv = line.substring(idx, k1).toFloat();
          idx = k1 + 1;
          int k2 = line.indexOf(',', idx);
          float cv = (k2 < 0) ? line.substring(idx).toFloat() : line.substring(idx, k2).toFloat();
          if (k2 >= 0) idx = k2 + 1;
          target.lutTicks[i] = tv;
          target.lutCm[i] = cv;
        }
        if (ok) {
          target.lutCount = (uint8_t)n;
          saveCalibration();
          Serial.println(F("{\"event\":\"ack\",\"cmd\":\"SET_LUT\"}"));
        }
      }
    }
  } else if (line == F("RESET_CAL")) {
    resetCalibration();
    saveCalibration();
    Serial.println(F("{\"event\":\"ack\",\"cmd\":\"RESET_CAL\"}"));
  } else if (line.startsWith(F("STREAM,"))) {
    streamEnabled = (line.substring(7).toInt() != 0);
    Serial.println(F("{\"event\":\"ack\",\"cmd\":\"STREAM\"}"));
  }
}
