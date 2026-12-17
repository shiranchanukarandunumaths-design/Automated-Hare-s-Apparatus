import csv
import io
import json
import os
import subprocess
import threading
import time
from collections import deque
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import serial
import serial.tools.list_ports

from hare_excel import build_hare_workbook, default_practical_data

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
SKETCH_DIR = BASE_DIR / "firmware" / "water_level_rc_comparator"
PROFILE_PATH = BASE_DIR / "calibration_profile.json"
ARDUINO_CLI = r"C:\Program Files\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"

BAUD_RATE = 115200
SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8765


def default_channel_profile():
    return {
        "tube_length_cm": 80.0,
        "r_charge_mohm": 0.22,
        "model_type": "linear",
        "tare_offset_cm": 0.0,
        "linear": {"zero_ticks": 400.0, "slope_cm_per_tick": 0.02},
        "points": [],
    }


def default_profile():
    return {
        "ema_alpha": 0.25,
        "ch1": default_channel_profile(),
        "ch2": default_channel_profile(),
    }


def load_profile():
    if PROFILE_PATH.exists():
        try:
            with open(PROFILE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            base = default_profile()
            if "ch1" in data and "ch2" in data:
                for key in ("ch1", "ch2"):
                    ch_base = default_channel_profile()
                    ch_base.update(data.get(key, {}))
                    base[key] = ch_base
                if "ema_alpha" in data:
                    base["ema_alpha"] = data["ema_alpha"]
                return base
        except Exception:
            pass
    return default_profile()


def save_profile(profile):
    with open(PROFILE_PATH, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2)


def fit_calibration(ch_profile):
    pts = sorted(ch_profile.get("points", []), key=lambda p: p["ticks"])
    model_type = ch_profile.get("model_type", "linear")
    r_mohm = max(float(ch_profile.get("r_charge_mohm", 0.22)), 1e-4)

    result = {
        "model_type": model_type,
        "num_points": len(pts),
        "valid": False,
        "r2": None,
        "rmse_cm": None,
        "slope_cm_per_tick": ch_profile["linear"]["slope_cm_per_tick"],
        "zero_ticks": ch_profile["linear"]["zero_ticks"],
        "sensitivity_ticks_per_cm": None,
        "sensitivity_pf_per_cm": None,
        "equation": "Not calibrated (using default linear)",
        "coeffs": [],
        "points_eval": [],
    }

    if len(pts) < 2:
        return result

    xs = np.array([float(p["ticks"]) for p in pts], dtype=float)
    ys = np.array([float(p["cm"]) for p in pts], dtype=float)

    if np.ptp(xs) < 1e-6:
        result["equation"] = "All calibration points have identical tick values"
        return result

    lin_m, lin_b = np.polyfit(xs, ys, 1)
    zero_ticks = -lin_b / lin_m if abs(lin_m) > 1e-12 else 0.0
    result["slope_cm_per_tick"] = float(lin_m)
    result["zero_ticks"] = float(zero_ticks)

    if abs(lin_m) > 1e-12:
        ticks_per_cm = 1.0 / lin_m
        us_per_cm = ticks_per_cm * 0.0625
        pf_per_cm = us_per_cm / (r_mohm * 0.69314718)
        result["sensitivity_ticks_per_cm"] = float(ticks_per_cm)
        result["sensitivity_pf_per_cm"] = float(pf_per_cm)

    if model_type == "quadratic" and len(pts) >= 3:
        a, b, c = np.polyfit(xs, ys, 2)
        preds = a * xs**2 + b * xs + c
        result["coeffs"] = [float(a), float(b), float(c)]
        result["equation"] = f"h = {a:.3e}*t^2 + {b:.5f}*t + {c:.3f}"
    elif model_type == "piecewise":
        preds = ys.copy()
        result["equation"] = f"Piecewise Linear LUT ({len(pts)} knots)"
    else:
        preds = lin_m * xs + lin_b
        result["coeffs"] = [float(lin_m), float(lin_b)]
        result["equation"] = f"h = {lin_m:.5f} * (ticks - {zero_ticks:.2f})"

    residuals = ys - preds
    rmse = float(np.sqrt(np.mean(residuals**2)))
    ss_res = float(np.sum(residuals**2))
    ss_tot = float(np.sum((ys - np.mean(ys)) ** 2))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-12 else 1.0

    result["valid"] = True
    result["rmse_cm"] = rmse
    result["r2"] = r2
    result["points_eval"] = [
        {**p, "pred_cm": float(preds[i]), "err_cm": float(preds[i] - ys[i])}
        for i, p in enumerate(pts)
    ]
    ch_profile["points"] = list(pts)
    return result


def predict_cm(ticks, ch_profile, fit_info):
    pts = sorted(ch_profile.get("points", []), key=lambda p: p["ticks"])
    model_type = ch_profile.get("model_type", "linear")
    tare = float(ch_profile.get("tare_offset_cm", 0.0))

    if len(pts) >= 2:
        xs = [float(p["ticks"]) for p in pts]
        ys = [float(p["cm"]) for p in pts]
        if model_type == "quadratic" and len(pts) >= 3 and len(fit_info.get("coeffs", [])) == 3:
            a, b, c = fit_info["coeffs"]
            raw_cm = a * (ticks**2) + b * ticks + c
        elif model_type == "piecewise":
            if ticks <= xs[0]:
                dx = xs[1] - xs[0]
                raw_cm = ys[0] + ((ticks - xs[0]) * (ys[1] - ys[0]) / dx if abs(dx) > 1e-6 else 0.0)
            elif ticks >= xs[-1]:
                dx = xs[-1] - xs[-2]
                raw_cm = ys[-1] + ((ticks - xs[-1]) * (ys[-1] - ys[-2]) / dx if abs(dx) > 1e-6 else 0.0)
            else:
                raw_cm = float(np.interp(ticks, xs, ys))
        else:
            m = fit_info["slope_cm_per_tick"]
            z = fit_info["zero_ticks"]
            raw_cm = (ticks - z) * m
    else:
        m = float(ch_profile["linear"]["slope_cm_per_tick"])
        z = float(ch_profile["linear"]["zero_ticks"])
        raw_cm = (ticks - z) * m

    return raw_cm - tare


class DualSensorController:
    def __init__(self):
        self.lock = threading.Lock()
        self.profile = load_profile()
        self.fits = {
            "ch1": fit_calibration(self.profile["ch1"]),
            "ch2": fit_calibration(self.profile["ch2"]),
        }

        self.port_name = self._detect_default_port()
        self.ser = None
        self.conn_id = 0
        self.connected = False
        self.last_error = None
        self.running = True
        self.uploading = False

        self.history = deque(maxlen=600)
        self.serial_log = deque(maxlen=150)
        self.latest = None
        self.ema = {
            "ch1": {"cm": None, "ticks": None},
            "ch2": {"cm": None, "ticks": None},
        }

        self.capturing = False
        self.capture_ch = "ch1"
        self.capture_target_n = 15
        self.capture_samples = []

        self.recording = False
        self.recorded_rows = []
        self.record_start_ts = None

        self.hare = {
            "y0_cm": 8.0,
            "hb0_cm": 6.5,
            "rho_w": 0.9980,
            "trials": [],
        }

        self.thread = threading.Thread(target=self._serial_loop, daemon=True)
        self.thread.start()

    def _detect_default_port(self):
        ports = [p.device for p in serial.tools.list_ports.comports()]
        if not ports:
            return "COM7"
        for preferred in ("COM7", "COM4"):
            if preferred in ports:
                return preferred
        return ports[0]

    def list_ports(self):
        return [
            {"device": p.device, "description": p.description, "hwid": p.hwid}
            for p in serial.tools.list_ports.comports()
        ]

    def connect(self, port_name=None):
        with self.lock:
            if port_name:
                self.port_name = port_name
            else:
                ports = [p.device for p in serial.tools.list_ports.comports()]
                if self.port_name not in ports and ports:
                    self.port_name = ports[0]
            self.conn_id += 1
            self._close_serial_locked()
            try:
                ser = serial.Serial(self.port_name, BAUD_RATE, timeout=0.25)
                time.sleep(0.1)
                ser.reset_input_buffer()
                self.ser = ser
                self.connected = True
                self.last_error = None
                self.ema = {
                    "ch1": {"cm": None, "ticks": None},
                    "ch2": {"cm": None, "ticks": None},
                }
                self._log_line(f"[HOST] Connected to {self.port_name} @ {BAUD_RATE}")
                threading.Timer(2.0, self._sync_r_and_query).start()
                return True, f"Connected to {self.port_name}"
            except Exception as e:
                self.ser = None
                self.connected = False
                self.last_error = str(e)
                self._log_line(f"[ERR] {e}")
                return False, str(e)

    def disconnect(self):
        with self.lock:
            self.conn_id += 1
            self._close_serial_locked()
            self.last_error = "Disconnected by user"
            self._log_line("[HOST] Disconnected")

    def _close_serial_locked(self):
        if self.ser is not None:
            try:
                self.ser.close()
            except Exception:
                pass
            self.ser = None
        self.connected = False

    def _log_line(self, text):
        self.serial_log.append({"ts": time.time(), "text": text})

    def send_command(self, cmd):
        with self.lock:
            if not self.ser or not self.connected:
                return False, "Serial port not connected"
            try:
                self.ser.write((cmd.strip() + "\n").encode("utf-8"))
                self._log_line(f"> {cmd.strip()}")
                return True, "Sent"
            except Exception as e:
                self.last_error = str(e)
                return False, str(e)

    def _sync_r_and_query(self):
        r1 = float(self.profile["ch1"].get("r_charge_mohm", 0.22))
        r2 = float(self.profile["ch2"].get("r_charge_mohm", 0.22))
        self.send_command(f"SET_R,1,{r1:.4f}")
        self.send_command(f"SET_R,2,{r2:.4f}")
        self.send_command("GET_CAL")

    def _serial_loop(self):
        self.connect(self.port_name)
        while self.running:
            with self.lock:
                if self.uploading or not self.connected or self.ser is None:
                    ser = None
                    my_id = self.conn_id
                else:
                    ser = self.ser
                    my_id = self.conn_id
            if ser is None:
                time.sleep(0.15)
                continue
            try:
                raw = ser.readline()
                if not raw:
                    continue
                line = raw.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                self._process_line(line)
            except Exception as e:
                with self.lock:
                    if self.conn_id == my_id:
                        self.last_error = str(e)
                        self._close_serial_locked()
                        self._log_line(f"[ERR] Serial read error: {e}")
                time.sleep(0.3)

    def _parse_channel(self, ch_key, raw_msg, alpha):
        status = raw_msg.get("status", "UNKNOWN")
        if status != "OK":
            return {
                "status": status,
                "timeouts": raw_msg.get("timeouts", 0),
                "high_errs": raw_msg.get("high_errs", 0),
                "diag": raw_msg.get("diag"),
                "hint": raw_msg.get("hint"),
            }

        ch_prof = self.profile[ch_key]
        ch_fit = self.fits[ch_key]
        ticks = float(raw_msg["ticks"])
        us = float(raw_msg["us"])
        r_mohm = max(float(ch_prof.get("r_charge_mohm", 0.22)), 1e-4)
        pf = us / (r_mohm * 0.69314718)
        raw_cm = predict_cm(ticks, ch_prof, ch_fit)

        ema_state = self.ema[ch_key]
        if ema_state["ticks"] is None:
            ema_state["ticks"] = ticks
            ema_state["cm"] = raw_cm
        else:
            ema_state["ticks"] = alpha * ticks + (1.0 - alpha) * ema_state["ticks"]
            ema_state["cm"] = alpha * raw_cm + (1.0 - alpha) * ema_state["cm"]

        return {
            "status": "OK",
            "ticks": ticks,
            "smoothed_ticks": round(ema_state["ticks"], 2),
            "us": round(us, 3),
            "pf": round(pf, 2),
            "cm": round(raw_cm, 2),
            "smoothed_cm": round(ema_state["cm"], 2),
            "uno_cm": float(raw_msg.get("cm", 0.0)),
            "std_ticks": float(raw_msg.get("std_ticks", 0.0)),
            "std_us": float(raw_msg.get("std_us", 0.0)),
            "min_ticks": int(raw_msg.get("min_ticks", 0)),
            "max_ticks": int(raw_msg.get("max_ticks", 0)),
            "n": int(raw_msg.get("n", 0)),
            "timeouts": int(raw_msg.get("timeouts", 0)),
            "high_errs": int(raw_msg.get("high_errs", 0)),
        }

    def _process_line(self, line):
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            with self.lock:
                self._log_line(line)
            return

        with self.lock:
            if "event" in msg:
                self._log_line(line)
                return

            now = time.time()
            alpha = float(self.profile.get("ema_alpha", 0.25))

            if msg.get("mode") in ("dual", "quad"):
                c1 = self._parse_channel("ch1", msg.get("ch1", {}), alpha)
                c2 = self._parse_channel("ch2", msg.get("ch2", {}), alpha)
            else:
                c1 = self._parse_channel("ch1", msg, alpha)
                c2 = {"status": "NO_DATA"}

            diff_cm = None
            ratio = None
            if c1.get("status") == "OK" and c2.get("status") == "OK":
                diff_cm = round(c1["smoothed_cm"] - c2["smoothed_cm"], 2)
                if abs(c2["smoothed_cm"]) > 0.05:
                    ratio = round(c1["smoothed_cm"] / c2["smoothed_cm"], 4)

            packet = {
                "ts": now,
                "mode": "dual",
                "ch1": c1,
                "ch2": c2,
                "diff_cm": diff_cm,
                "ratio": ratio,
            }
            self.latest = packet
            self.history.append(packet)

            if self.capturing:
                target_pkt = packet.get(self.capture_ch, {})
                if target_pkt.get("status") == "OK":
                    self.capture_samples.append(target_pkt)
                    if len(self.capture_samples) >= self.capture_target_n:
                        self.capturing = False

            if self.recording:
                elapsed = now - (self.record_start_ts or now)
                self.recorded_rows.append({
                    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
                    "elapsed_s": round(elapsed, 3),
                    "ch1_cm": c1.get("cm", ""),
                    "ch1_smoothed_cm": c1.get("smoothed_cm", ""),
                    "ch1_ticks": c1.get("ticks", ""),
                    "ch1_us": c1.get("us", ""),
                    "ch1_pf": c1.get("pf", ""),
                    "ch1_status": c1.get("status", ""),
                    "ch2_cm": c2.get("cm", ""),
                    "ch2_smoothed_cm": c2.get("smoothed_cm", ""),
                    "ch2_ticks": c2.get("ticks", ""),
                    "ch2_us": c2.get("us", ""),
                    "ch2_pf": c2.get("pf", ""),
                    "ch2_status": c2.get("status", ""),
                    "diff_cm": diff_cm if diff_cm is not None else "",
                    "ratio_h1_h2": ratio if ratio is not None else "",
                })

    def _ch_key(self, ch):
        return "ch2" if str(ch) in ("2", "ch2") else "ch1"

    def start_capture(self, ch=1, n_samples=15):
        with self.lock:
            if not self.connected:
                return False, "Arduino is not connected"
            self.capture_ch = self._ch_key(ch)
            self.capture_samples = []
            self.capture_target_n = max(3, min(int(n_samples), 50))
            self.capturing = True
            return True, f"Capture started on {self.capture_ch.upper()}"

    def get_capture_status(self):
        with self.lock:
            count = len(self.capture_samples)
            done = (not self.capturing) and (count >= self.capture_target_n)
            summary = None
            if count > 0:
                ticks_arr = [s["ticks"] for s in self.capture_samples]
                us_arr = [s["us"] for s in self.capture_samples]
                pf_arr = [s["pf"] for s in self.capture_samples]
                summary = {
                    "ch": self.capture_ch,
                    "ticks": float(np.mean(ticks_arr)),
                    "std_ticks": float(np.std(ticks_arr)),
                    "us": float(np.mean(us_arr)),
                    "pf": float(np.mean(pf_arr)),
                    "count": count,
                }
            return {
                "capturing": self.capturing,
                "ch": self.capture_ch,
                "count": count,
                "target": self.capture_target_n,
                "done": done,
                "summary": summary,
            }

    def add_cal_point(self, ch, cm_val, ticks_val, us_val=None, pf_val=None, std_ticks=0.0):
        ch_key = self._ch_key(ch)
        with self.lock:
            ch_prof = self.profile[ch_key]
            r_mohm = max(float(ch_prof.get("r_charge_mohm", 0.22)), 1e-4)
            if us_val is None:
                us_val = float(ticks_val) * 0.0625
            if pf_val is None:
                pf_val = us_val / (r_mohm * 0.69314718)
            pts = [p for p in ch_prof.get("points", []) if abs(float(p["cm"]) - float(cm_val)) > 0.05]
            pts.append({
                "cm": round(float(cm_val), 2),
                "ticks": round(float(ticks_val), 3),
                "us": round(float(us_val), 3),
                "pf": round(float(pf_val), 2),
                "std_ticks": round(float(std_ticks), 3),
            })
            pts.sort(key=lambda p: p["ticks"])
            ch_prof["points"] = pts
            self.fits[ch_key] = fit_calibration(ch_prof)
            if self.fits[ch_key]["valid"]:
                ch_prof["linear"]["zero_ticks"] = self.fits[ch_key]["zero_ticks"]
                ch_prof["linear"]["slope_cm_per_tick"] = self.fits[ch_key]["slope_cm_per_tick"]
            save_profile(self.profile)
            return self.fits[ch_key]

    def delete_cal_point(self, ch, index):
        ch_key = self._ch_key(ch)
        with self.lock:
            ch_prof = self.profile[ch_key]
            pts = ch_prof.get("points", [])
            if 0 <= index < len(pts):
                pts.pop(index)
                ch_prof["points"] = pts
                self.fits[ch_key] = fit_calibration(ch_prof)
                save_profile(self.profile)
            return self.fits[ch_key]

    def clear_cal_points(self, ch):
        ch_key = self._ch_key(ch)
        with self.lock:
            ch_prof = self.profile[ch_key]
            ch_prof["points"] = []
            ch_prof["tare_offset_cm"] = 0.0
            self.fits[ch_key] = fit_calibration(ch_prof)
            save_profile(self.profile)
            return self.fits[ch_key]

    def update_settings(self, data):
        ch_key = self._ch_key(data.get("ch", 1))
        ch_num = 2 if ch_key == "ch2" else 1
        with self.lock:
            if "ema_alpha" in data:
                self.profile["ema_alpha"] = max(0.05, min(1.0, float(data["ema_alpha"])))
            ch_prof = self.profile[ch_key]
            if "tube_length_cm" in data:
                ch_prof["tube_length_cm"] = max(5.0, min(500.0, float(data["tube_length_cm"])))
            if "r_charge_mohm" in data:
                ch_prof["r_charge_mohm"] = max(0.005, min(100.0, float(data["r_charge_mohm"])))
                r_mohm = ch_prof["r_charge_mohm"]
                for p in ch_prof.get("points", []):
                    p["pf"] = round(float(p["us"]) / (r_mohm * 0.69314718), 2)
            if "model_type" in data and data["model_type"] in ("linear", "piecewise", "quadratic"):
                ch_prof["model_type"] = data["model_type"]
            if "tare_offset_cm" in data:
                ch_prof["tare_offset_cm"] = float(data["tare_offset_cm"])

            self.fits[ch_key] = fit_calibration(ch_prof)
            save_profile(self.profile)
            r_val = ch_prof["r_charge_mohm"]
            len_val = ch_prof["tube_length_cm"]

        if self.connected and ("r_charge_mohm" in data or "tube_length_cm" in data):
            self.send_command(f"SET_R,{ch_num},{r_val:.4f}")
            self.send_command(f"SET_LEN,{ch_num},{len_val:.2f}")
        return self.fits[ch_key]

    def sync_channel_to_eeprom(self, ch_num):
        ch_key = f"ch{ch_num}"
        with self.lock:
            ch_prof = self.profile[ch_key]
            fit = self.fits[ch_key]
            pts = sorted(ch_prof.get("points", []), key=lambda p: p["ticks"])
            model_type = ch_prof.get("model_type", "linear")
            r_mohm = ch_prof["r_charge_mohm"]
            tube_len = ch_prof["tube_length_cm"]
            tare = float(ch_prof.get("tare_offset_cm", 0.0))

        cmds = [f"SET_R,{ch_num},{r_mohm:.4f}", f"SET_LEN,{ch_num},{tube_len:.2f}"]
        if model_type == "linear" or len(pts) < 2:
            z = fit["zero_ticks"] + (tare / fit["slope_cm_per_tick"] if abs(fit["slope_cm_per_tick"]) > 1e-9 else 0.0)
            cmds.append(f"SET_LINEAR,{ch_num},{z:.3f},{fit['slope_cm_per_tick']:.6f}")
        elif model_type == "quadratic" and len(pts) >= 3 and len(fit.get("coeffs", [])) == 3:
            t_min, t_max = pts[0]["ticks"], pts[-1]["ticks"]
            ts = np.linspace(t_min, t_max, 12)
            a, b, c = fit["coeffs"]
            lut_pairs = [f"{tv:.2f},{((a * tv**2 + b * tv + c) - tare):.2f}" for tv in ts]
            cmds.append(f"SET_LUT,{ch_num},{len(ts)}," + ",".join(lut_pairs))
        else:
            if len(pts) > 16:
                idxs = np.linspace(0, len(pts) - 1, 16, dtype=int)
                lut_pts = [pts[i] for i in idxs]
            else:
                lut_pts = pts
            lut_pairs = [f"{p['ticks']:.2f},{(p['cm'] - tare):.2f}" for p in lut_pts]
            cmds.append(f"SET_LUT,{ch_num},{len(lut_pts)}," + ",".join(lut_pairs))

        for c in cmds:
            ok, msg = self.send_command(c)
            if not ok:
                return False, msg
            time.sleep(0.05)
        return True, "OK"

    def sync_to_arduino_eeprom(self):
        if not self.connected:
            return False, "Arduino is not connected"
        for ch_num in (1, 2):
            ok, msg = self.sync_channel_to_eeprom(ch_num)
            if not ok:
                return False, msg
        self.send_command("GET_CAL")
        return True, "Tube 1 & Tube 2 calibrations saved to Arduino Uno EEPROM"

    def upload_firmware(self, port_name=None):
        with self.lock:
            target_port = port_name or self.port_name
            self.uploading = True
            self.conn_id += 1
            self._close_serial_locked()
            self._log_line(f"[UPLOAD] Compiling & uploading dual-tube firmware to {target_port}...")

        try:
            if not os.path.exists(ARDUINO_CLI):
                return False, f"arduino-cli not found at {ARDUINO_CLI}"
            comp = subprocess.run(
                [ARDUINO_CLI, "compile", "--fqbn", "arduino:avr:uno", str(SKETCH_DIR)],
                capture_output=True, text=True, timeout=120,
            )
            if comp.returncode != 0:
                err = comp.stderr or comp.stdout
                with self.lock:
                    self._log_line(f"[UPLOAD ERR] {err}")
                return False, f"Compile failed: {err}"

            upl = subprocess.run(
                [ARDUINO_CLI, "upload", "-p", target_port, "--fqbn", "arduino:avr:uno", str(SKETCH_DIR)],
                capture_output=True, text=True, timeout=60,
            )
            if upl.returncode != 0:
                err = upl.stderr or upl.stdout
                with self.lock:
                    self._log_line(f"[UPLOAD ERR] {err}")
                return False, f"Upload failed: {err}"

            with self.lock:
                self._log_line("[UPLOAD] Success! Reconnecting...")
            time.sleep(0.8)
            ok, msg = self.connect(target_port)
            return True, f"Firmware uploaded to {target_port}. {msg}"
        except Exception as e:
            return False, str(e)
        finally:
            with self.lock:
                self.uploading = False

    def _compute_hare_fit(self):
        trials = self.hare["trials"]
        rho_w = float(self.hare["rho_w"])
        if len(trials) < 2:
            return {"valid": False, "slope": None, "intercept": None, "r2": None, "rho_l": None}
        xs = np.array([float(t["Hl"]) for t in trials], dtype=float)
        ys = np.array([float(t["Hw"]) for t in trials], dtype=float)
        if np.ptp(xs) < 1e-6:
            return {"valid": False, "slope": None, "intercept": None, "r2": None, "rho_l": None}
        m, b = np.polyfit(xs, ys, 1)
        preds = m * xs + b
        ss_res = float(np.sum((ys - preds) ** 2))
        ss_tot = float(np.sum((ys - np.mean(ys)) ** 2))
        r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-12 else 1.0
        return {
            "valid": True,
            "slope": round(float(m), 5),
            "intercept": round(float(b), 3),
            "r2": round(r2, 5),
            "rho_l": round(float(m) * rho_w, 4),
        }

    def record_hare_trial(self, data):
        with self.lock:
            y0 = float(self.hare["y0_cm"])
            hb0 = float(self.hare["hb0_cm"])
            rho_w = float(self.hare["rho_w"])
            latest = self.latest or {}
            c1 = latest.get("ch1", {})
            c2 = latest.get("ch2", {})

            # Use live readings if OK, otherwise allow manual/fallback values from request
            use_live = (c1.get("status") == "OK" and c2.get("status") == "OK") and not data.get("manual_override")
            ticks_wt = float(c1["smoothed_ticks"]) if use_live else float(data.get("ticks_wt", 605.0))
            ticks_lt = float(c2["smoothed_ticks"]) if use_live else float(data.get("ticks_lt", 615.0))
            hw_t = float(c1["smoothed_cm"]) if use_live else float(data.get("hw_t", 0.0))
            hl_t = float(c2["smoothed_cm"]) if use_live else float(data.get("hl_t", 0.0))

            hw_b = float(data.get("hw_b", hb0))
            hl_b = float(data.get("hl_b", hb0))
            ticks_wb = float(data.get("ticks_wb", round(293.0 + hw_b * 48.0, 1)))
            ticks_lb = float(data.get("ticks_lb", round(302.0 + hl_b * 52.0, 1)))

            Hw = round(y0 + hw_t - hw_b, 2)
            Hl = round(y0 + hl_t - hl_b, 2)
            ratio = round(Hw / Hl, 4) if Hl > 1.5 else None
            rho_l = round(ratio * rho_w, 4) if ratio is not None else None
            idx = len(self.hare["trials"])
            note = data.get("note") or ("Baseline (0 suction)" if idx == 0 else f"Suction step {idx}")

            self.hare["trials"].append({
                "trial": idx,
                "note": note,
                "ticks_wt": round(ticks_wt, 1),
                "ticks_lt": round(ticks_lt, 1),
                "ticks_wb": round(ticks_wb, 1),
                "ticks_lb": round(ticks_lb, 1),
                "hw_t": round(hw_t, 2),
                "hl_t": round(hl_t, 2),
                "hw_b": round(hw_b, 2),
                "hl_b": round(hl_b, 2),
                "Hw": Hw,
                "Hl": Hl,
                "ratio": ratio,
                "rho_l": rho_l,
            })
            return True, f"Recorded Trial {idx}: Hw={Hw:.2f} cm, Hl={Hl:.2f} cm"

    def load_hare_demo_trials(self):
        demo = default_practical_data()
        with self.lock:
            self.hare["y0_cm"] = demo["y0_cm"]
            self.hare["hb0_cm"] = demo["hb0_cm"]
            self.hare["rho_w"] = demo["rho_w"]
            self.hare["trials"] = []
            for t in demo["trials"]:
                Hw = round(demo["y0_cm"] + t["hw_t_direct"] - t["hw_b_direct"], 2)
                Hl = round(demo["y0_cm"] + t["hl_t_direct"] - t["hl_b_direct"], 2)
                ratio = round(Hw / Hl, 4) if Hl > 1.5 else None
                self.hare["trials"].append({
                    "trial": t["trial"],
                    "note": t["note"],
                    "ticks_wt": t["ticks_wt"],
                    "ticks_lt": t["ticks_lt"],
                    "ticks_wb": t["ticks_wb"],
                    "ticks_lb": t["ticks_lb"],
                    "hw_t": t["hw_t_direct"],
                    "hl_t": t["hl_t_direct"],
                    "hw_b": t["hw_b_direct"],
                    "hl_b": t["hl_b_direct"],
                    "Hw": Hw,
                    "Hl": Hl,
                    "ratio": ratio,
                    "rho_l": round(ratio * demo["rho_w"], 4) if ratio else None,
                })

    def export_hare_xlsx(self):
        with self.lock:
            demo = default_practical_data()
            cal1 = [(p["cm"], p["ticks"]) for p in self.profile["ch1"].get("points", [])] or demo["cal_wt"]
            cal2 = [(p["cm"], p["ticks"]) for p in self.profile["ch2"].get("points", [])] or demo["cal_lt"]
            trials = list(self.hare["trials"]) or demo["trials"]
            payload = {
                "y0_cm": float(self.hare["y0_cm"]),
                "hb0_cm": float(self.hare["hb0_cm"]),
                "rho_w": float(self.hare["rho_w"]),
                "r_mohm": float(self.profile["ch1"].get("r_charge_mohm", 0.22)),
                "vref_ln": 0.69314718,
                "cal_wt": cal1,
                "cal_lt": cal2,
                "cal_wb": demo["cal_wb"],
                "cal_lb": demo["cal_lb"],
                "trials": trials,
            }
        out_file = BASE_DIR / "Hare_Apparatus_Live_Export.xlsx"
        build_hare_workbook(out_file, payload)
        return out_file.read_bytes()

    def get_state(self):
        with self.lock:
            hist = list(self.history)[-180:]
            return {
                "connected": self.connected,
                "port": self.port_name,
                "baud": BAUD_RATE,
                "last_error": self.last_error,
                "uploading": self.uploading,
                "latest": self.latest,
                "history": hist,
                "profile": self.profile,
                "fits": self.fits,
                "recording": self.recording,
                "recorded_count": len(self.recorded_rows),
                "hare": {**self.hare, "fit": self._compute_hare_fit()},
                "serial_log": list(self.serial_log)[-40:],
            }


ctrl = DualSensorController()


class RequestHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def log_message(self, format, *args):
        pass

    def _send_json(self, obj, code=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/state":
            self._send_json(ctrl.get_state())
        elif path == "/api/ports":
            self._send_json({"ports": ctrl.list_ports()})
        elif path == "/api/cal/capture/status":
            self._send_json(ctrl.get_capture_status())
        elif path == "/api/hare/export_xlsx":
            xlsx_bytes = ctrl.export_hare_xlsx()
            self.send_response(200)
            self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            self.send_header("Content-Disposition", 'attachment; filename="Hare_Apparatus_DAQ_Practical.xlsx"')
            self.send_header("Content-Length", str(len(xlsx_bytes)))
            self.end_headers()
            self.wfile.write(xlsx_bytes)
        elif path == "/api/log/download":
            with ctrl.lock:
                rows = list(ctrl.recorded_rows)
            buf = io.StringIO()
            fieldnames = [
                "timestamp", "elapsed_s",
                "ch1_cm", "ch1_smoothed_cm", "ch1_ticks", "ch1_us", "ch1_pf", "ch1_status",
                "ch2_cm", "ch2_smoothed_cm", "ch2_ticks", "ch2_us", "ch2_pf", "ch2_status",
                "diff_cm", "ratio_h1_h2",
            ]
            writer = csv.DictWriter(buf, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
            csv_bytes = buf.getvalue().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="dual_water_level_log.csv"')
            self.send_header("Content-Length", str(len(csv_bytes)))
            self.end_headers()
            self.wfile.write(csv_bytes)
        else:
            if path == "/":
                self.path = "/index.html"
            super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            data = self._read_json()
        except Exception as e:
            self._send_json({"ok": False, "error": f"Invalid JSON: {e}"}, 400)
            return

        if path == "/api/serial/connect":
            ok, msg = ctrl.connect(data.get("port"))
            self._send_json({"ok": ok, "message": msg})
        elif path == "/api/serial/disconnect":
            ctrl.disconnect()
            self._send_json({"ok": True, "message": "Disconnected"})
        elif path == "/api/serial/command":
            ok, msg = ctrl.send_command(data.get("cmd", ""))
            self._send_json({"ok": ok, "message": msg})
        elif path == "/api/firmware/upload":
            ok, msg = ctrl.upload_firmware(data.get("port"))
            self._send_json({"ok": ok, "message": msg})
        elif path == "/api/settings":
            fit = ctrl.update_settings(data)
            self._send_json({"ok": True, "fit": fit, "profile": ctrl.profile})
        elif path == "/api/cal/capture/start":
            ok, msg = ctrl.start_capture(data.get("ch", 1), data.get("n_samples", 15))
            self._send_json({"ok": ok, "message": msg})
        elif path == "/api/cal/point/add":
            fit = ctrl.add_cal_point(
                data.get("ch", 1),
                data["cm"],
                data["ticks"],
                data.get("us"),
                data.get("pf"),
                data.get("std_ticks", 0.0),
            )
            self._send_json({"ok": True, "fit": fit, "profile": ctrl.profile})
        elif path == "/api/cal/point/delete":
            fit = ctrl.delete_cal_point(data.get("ch", 1), int(data.get("index", -1)))
            self._send_json({"ok": True, "fit": fit, "profile": ctrl.profile})
        elif path == "/api/cal/clear":
            fit = ctrl.clear_cal_points(data.get("ch", 1))
            self._send_json({"ok": True, "fit": fit, "profile": ctrl.profile})
        elif path == "/api/cal/tare":
            ch_arg = data.get("ch", "both")
            target_cm = float(data.get("target_cm", 0.0))
            with ctrl.lock:
                keys = ["ch1", "ch2"] if ch_arg == "both" else [ctrl._ch_key(ch_arg)]
                tared = []
                for k in keys:
                    pkt = (ctrl.latest or {}).get(k, {})
                    if pkt.get("status") == "OK":
                        cur_raw = predict_cm(pkt["ticks"], ctrl.profile[k], ctrl.fits[k]) + float(ctrl.profile[k].get("tare_offset_cm", 0.0))
                        ctrl.profile[k]["tare_offset_cm"] = round(cur_raw - target_cm, 3)
                        tared.append(k.upper())
                if tared:
                    save_profile(ctrl.profile)
                    ok, msg = True, f"Tared {', '.join(tared)} to {target_cm:.2f} cm"
                else:
                    ok, msg = False, "No valid reading available to tare"
            self._send_json({"ok": ok, "message": msg, "profile": ctrl.profile})
        elif path == "/api/cal/sync_arduino":
            ok, msg = ctrl.sync_to_arduino_eeprom()
            self._send_json({"ok": ok, "message": msg})
        elif path == "/api/hare/config":
            with ctrl.lock:
                if "y0_cm" in data:
                    ctrl.hare["y0_cm"] = float(data["y0_cm"])
                if "hb0_cm" in data:
                    ctrl.hare["hb0_cm"] = float(data["hb0_cm"])
                if "rho_w" in data:
                    ctrl.hare["rho_w"] = float(data["rho_w"])
            self._send_json({"ok": True})
        elif path == "/api/hare/record":
            ok, msg = ctrl.record_hare_trial(data)
            self._send_json({"ok": ok, "message": msg})
        elif path == "/api/hare/load_demo":
            ctrl.load_hare_demo_trials()
            self._send_json({"ok": True, "message": "Loaded reference practical dataset (11 syringe suction trials)."})
        elif path == "/api/hare/delete":
            idx = int(data.get("index", -1))
            with ctrl.lock:
                if 0 <= idx < len(ctrl.hare["trials"]):
                    ctrl.hare["trials"].pop(idx)
                    for i, t in enumerate(ctrl.hare["trials"]):
                        t["trial"] = i
            self._send_json({"ok": True})
        elif path == "/api/hare/clear":
            with ctrl.lock:
                ctrl.hare["trials"] = []
            self._send_json({"ok": True})
        elif path == "/api/log/start":
            with ctrl.lock:
                ctrl.recorded_rows = []
                ctrl.record_start_ts = time.time()
                ctrl.recording = True
            self._send_json({"ok": True})
        elif path == "/api/log/stop":
            with ctrl.lock:
                ctrl.recording = False
            self._send_json({"ok": True, "count": len(ctrl.recorded_rows)})
        else:
            self._send_json({"ok": False, "error": "Unknown endpoint"}, 404)


if __name__ == "__main__":
    WEB_DIR.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((SERVER_HOST, SERVER_PORT), RequestHandler)
    print(f"Dual Water Level Sensor GUI running at http://{SERVER_HOST}:{SERVER_PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        ctrl.running = False
        server.server_close()
