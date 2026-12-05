// sensor_read — SEN0240 live bring-up sketch
//
// What it does, in order:
//   1. get a reading, 1000 a second                      (raw, 0-4095 counts)
//        SENSOR mode:  from the sensor pin
//        DATASET mode: from the computer over serial (see DATASET_MODE below)
//   2. every 100 readings: p2p = highest - lowest        (the "env" graph)
//   3. work out the resting level of p2p                 (the "floor" graph)
//   4. decide flex or no flex                            (the "flex" graph)
//   5. print one line:  env,floor,flex\n                 (10 lines a second)
//   6. send the gamepad: flex pulls the right trigger
//
// At startup: keep the arm relaxed for 2 seconds. The first 20 windows are
// used to measure the resting level. Until that is done the floor prints as 0.
//
// To measure the resting level again without replugging: send the letter c over
// serial (for example: echo c > /dev/ttyACM0). Same rule: relaxed for 2 seconds.
//
// Build (from the repo root; find the port with: arduino-cli board list):
//   arduino-cli compile --upload -p <port> --fqbn teensy:avr:teensy41:usb=serialhid sensor-lab/sketch/sensor_read

#include <Arduino.h>
#include "controller.h"   // the gamepad: ControllerState, outputBegin(), outputSend()

const int SENSOR_PIN = A9; // data pin is at pin 23 or A9

// where the readings come from. change this one word, then upload again.
//   false = SENSOR mode:  read the sensor on the pin, 1000 times a second (the normal mode)
//   true  = DATASET mode: the computer sends the readings over serial, one number per line.
//                         every line is one reading, same as one reading from the pin.
const bool DATASET_MODE = true;

// DATASET mode only: one dataset reading arrives as text, one digit at a time.
int  dataset_reading    = 0;       // the digits so far. "2", then "20", then "205", then "2051"
bool dataset_has_digits = false;   // true once at least one digit of this reading has arrived

int lo = 4095, hi = 0, n = 0; // min max counter

elapsedMicros since_last_sample; // timer

bool recalibrate = false; // loop() sets this to true when the letter c arrives. floor_update() sees it and starts over.

bool flex_now = false; // the last answer of flex_decide(). loop() stores it here. floor_update() reads it: the floor must not rise while a flex is on.

void setup() {
  Serial.begin(115200);   // nominal only; Teensy CDC throughput is much higher
  analogReadResolution(12);   // readings go from 0 to 4095
  outputBegin();              // gamepad: set everything first, then send once

  // startup line. It starts with "#" so the app treats it as a comment, not as data.
  Serial.printf("# sensor_read started. first reading: %d\n", analogRead(SENSOR_PIN));
  if (DATASET_MODE == true) {
    Serial.printf("# mode: dataset. waiting for readings over serial\n");
  } else {
    Serial.printf("# mode: sensor\n");
  }
}

// ── stage chain (each fn = one PIPELINE.md row) ─────────────────
//  loop → raw ──► window() ──p2p──► floor_update() ──floor──► flex_decide() ──► emit()

int window(int raw) {           // the min/max (p2p) window. was called better() before.
  // min/max/n bookkeeping stays here
  // returns: 0 until the 100th sample, then the p2p value (one call = one answer)
  lo = min(lo, raw);
  hi = max(hi, raw);
  if (++n == 100) {
      int p2p = hi - lo;
      lo = 4095; hi = 0; n = 0;
      return p2p;
  } else {
      return 0;
  }
}

int floor_update(int p2p) {     // calibration + drift live together (they're the same job:
  // calib[20] collection → median once;
  // then forever: follow the signal down fast (1/8), up slower (1/32, only below the flex line)
  // returns: current floor


    static int calib[20];
    static int counter = 0;
    // static = the value is remembered between calls (without it, it would be 0 again every call).
    // float  = it can hold 184.7, so the small /256 steps below are not rounded away.
    // the name is rest_floor, not floor, because floor() is already a math function.
    static float rest_floor = 0; // 0 means: not calibrated yet

    // the c command asked for a new calibration:
    // forget the old floor and collect 20 windows again, exactly like at startup.
    if (recalibrate == true){
        counter = 0;
        rest_floor = 0;
        recalibrate = false;
    }

    if (counter < 20){
        calib[counter++] = p2p;
        if ( counter == 20){
// sort
            for (int i = 1; i < 20; i++) {
                int current = calib[i];      // hold the item being inserted
                int j = i;
                while (j >= 1 && calib[j - 1] > current) {
                    calib[j] = calib[j - 1]; // shift bigger left-neighbor one slot right
                    j--;
                }
                calib[j] = current;          // drop it into the hole where walking stopped
            }
            rest_floor = calib[10]; // get midle value
            // the two limits are still 50 and 3000. new: say so when a limit was needed,
            // because a floor outside the limits means the measurement was bad.
            // (the warning text has no "=" sign on purpose: the app reads "name=number" from # lines.)
            if (rest_floor < 50){
                // seen 2026-11-23: sensor was not on the arm yet, floor came out 49, everything looked like a flex.
                Serial.printf("# warning: floor measured %d, lower than 50. is the sensor on the arm? send c to measure again\n", (int)rest_floor);
                rest_floor = 50;
            }
            if (rest_floor > 3000){
                // seen 2026-11-23: bad contact, signal stuck near 3700, nothing could look like a flex.
                Serial.printf("# warning: floor measured %d, higher than 3000. bad contact? send c to measure again\n", (int)rest_floor);
                rest_floor = 3000;
            }
            Serial.printf("# floor=%d\n", (int)rest_floor);
        }
        return (int)rest_floor;   // still 0 for the first 19 windows
    }
    // the resting level is the LOWEST the signal goes. so:
    //   p2p below the floor                      -> the floor was too high. come down fast.
    //   p2p above the floor but below the flex line (2x), no flex on -> the resting level rose. go up (1/32).
    //   a flex is on                             -> go up very slowly, so a stuck flex lets go by itself.
    //   everything else                          -> leave the floor alone.
    // (why: recording 2026-11-23_capture_34s. the old rule moved 1/64 both ways, below 2 x floor.
    //  the floor stayed near 1000 while the real rest was near 600, and it climbed during a held flex.
    //  4 of 8 flexes were missed. replaying that recording with this rule finds 8 of 8.)
    if (p2p < rest_floor){
        // 1/32 was tried on 2026-12-01 and was worse on the board (the flex stayed on more often). back to 1/8.
        rest_floor += (p2p - rest_floor) / 8.0;     // += : move 1/8 of the way toward p2p (p2p is lower, so the floor gets smaller)
    } else if (p2p < 2.0 * rest_floor && flex_now == false){
        // changed 2026-12-01. was: below 1.5 x floor, 1/256.
        // why: between 1.5x and 2x the floor did not move at all. the resting level jumped up (contact changed)
        // and sat there for 10 seconds or more. small bumps then counted as a flex, and the floor never caught up.
        // now the floor follows everything below the flex line (2x), and faster: about 3 seconds to catch up.
        // cost: a weak flex that stays below 2 x floor is slowly taken as the new resting level.
        rest_floor += (p2p - rest_floor) / 32.0;    // += : move 1/32 of the way toward p2p (p2p is higher, so the floor gets a little bigger)
    } else if (flex_now == true){
        // new 2026-12-01: during a flex the floor rises very slowly toward the signal.
        // why: with the floor frozen, a flex could never turn off when the resting level was above 1.5 x floor.
        // seen on the board: flex held for 30 seconds. cost: a flex held on purpose lets go after about 10 seconds.
        rest_floor += (p2p - rest_floor) / 128.0;
    }

    // same lower limit as in the calibration. the floor may never reach 0, because 0 means "not calibrated yet".
    if (rest_floor < 50){
        rest_floor = 50;
    }
    return (int)rest_floor;
}




bool flex_decide(int p2p, int rest_floor) {
  // hysteresis 2×/1.5× + confirm count (its own little state)
  // returns: flex true/false
  //
  // to turn ON:  p2p must be above 2 x floor for 2 windows in a row (0.2 s). was 2.5 until 2026-12-01: flexes were only about 2 x rest that day.
  // to turn OFF: p2p must be below 1.5 x floor for 3 windows in a row (0.3 s)
  // between 1.5x and 2x nothing changes: the answer stays what it was.
  // (why: on 2026-11-23 a held flex wobbled between 2.2x and 5.3x. with one
  //  threshold at 2.5x every dip switched the flex off and on again.)

    // static = the value is remembered between calls (same reason as in floor_update).
    static bool is_flexing = false; // the current answer
    static int counter = 0;         // how many windows in a row disagreed with the current answer

    // floor is 0 = not calibrated yet. no flex, and start counting from zero.
    if (rest_floor == 0){
        is_flexing = false;
        counter = 0;
        return false;
    }

    if (is_flexing == false){
        // currently OFF: count the windows that say "turn ON"
        if (p2p > 2.0 * rest_floor){
            counter++;
        } else {
            counter = 0;            // one window that is not high enough = start counting again
        }
        if (counter == 2){
            is_flexing = true;
            counter = 0;
        }
    } else {
        // currently ON: count the windows that say "turn OFF"
        if (p2p < 1.5 * rest_floor){
            counter++;
        } else {
            counter = 0;            // one window that is not low enough = start counting again
        }
        if (counter == 3){
            is_flexing = false;
            counter = 0;
        }
    }

    return is_flexing;
}

void emit(int p2p, int rest_floor, bool flex) {
  // the ONLY place serial printing of data happens
  // one line per window:  env,floor,flex     example: 412,185,0
  Serial.printf("%d,%d,%d\n", p2p, rest_floor, flex);
}

void loop() {                   // the tick; knows nothing about signal processing

  int raw = -1;                 // -1 means: no new reading this time round

  if (DATASET_MODE == false) {
    // ── SENSOR mode ──────────────────────────────────────────────

    // a letter from the computer?   c = measure the resting level again
    // every other letter is ignored (the app sends a ? when it connects).
    if (Serial.available() > 0) {
      char letter = Serial.read();
      if (letter == 'c') {
        recalibrate = true;
        Serial.printf("# calibrating again: keep the arm relaxed for 2 seconds\n");
      }
    }

    if (since_last_sample >= 1000) {          // 1000 microseconds passed = time for one reading (1 kHz)
      since_last_sample -= 1000;
      raw = analogRead(SENSOR_PIN);
    }

  } else {
    // ── DATASET mode ─────────────────────────────────────────────
    // one character per time round:
    //   a digit      -> add it to the number          "205" then "1" makes 2051
    //   end of line  -> the number is complete. use it as the reading.
    //   c            -> measure the resting level again (same as in SENSOR mode)
    //   anything else is ignored.
    if (Serial.available() > 0) {
      char letter = Serial.read();
      if (letter >= '0' && letter <= '9') {
        dataset_reading = dataset_reading * 10 + (letter - '0');
        dataset_has_digits = true;
      } else if (letter == '\n' && dataset_has_digits == true) {
        raw = dataset_reading;
        dataset_reading = 0;
        dataset_has_digits = false;
      } else if (letter == 'c') {
        recalibrate = true;
        Serial.printf("# calibrating again: the next 2 seconds of readings must be rest\n");
      }
    }
  }

  // ── from here on both modes are the same ───────────────────────
  if (raw >= 0) {
    int p2p = window(raw);
    if (p2p > 0) {                          // window completed — a real 100 ms moment
      int fl = floor_update(p2p);
      bool fx = flex_decide(p2p, fl);
      flex_now = fx;                        // remember the answer. the next floor_update() needs it.
      emit(p2p, fl, fx);

      // the gamepad. a new pad starts with everything released.
      // flex = pull the right trigger all the way. no flex = send the released pad.
      ControllerState pad;
      if (fx == true) {
        // pad.button[BTN_A] = true;
        pad.rt = 1;

        // other things a flex can do. remove the // in front of a line to switch it on.
        // (the full list of controls is in controller.h)
        //
        // triggers: 0 = released, 1 = fully pulled
        // pad.rt = 0.5;                // right trigger, half way
        // pad.lt = 1;                  // left trigger, all the way
        //
        // left stick, left and right: -1 = fully left, 0 = centre, 1 = fully right
        // pad.lx = -1;                 // push left
        // pad.lx = 1;                  // push right
        //
        // left stick, up and down: -1 = fully up, 1 = fully down
        // pad.ly = -1;                 // push up (walk forward in most games)
        //
        // another button: BTN_B, BTN_X, BTN_Y, BTN_LB, BTN_RB, BTN_START ...
        // pad.button[BTN_B] = true;
      }
      outputSend(pad);
    }
  }
}
