
import serial
import csv
import time
import statistics
import matplotlib.pyplot as plt

# ==========================================
# EXPERIMENTAL PARAMETERS
# ==========================================

PORT = "/dev/cu.usbserial-1120"  # Verify your Arduino port
BAUD_RATE = 9600

THRESHOLD_A0 = 281
THRESHOLD_A1 = 400

SAMPLES = 100
DISCARD_READINGS = 10
COUNTDOWN = 5

CSV_FILE = "optical_experimental_dataset.csv"
PLOT_FILE = "optical_experimental_analysis.png"

STATES = ["00", "01", "10", "11"]

# ==========================================
# CLASSIFICATION
# ==========================================

def classify_carry(a0):
    return 1 if a0 < THRESHOLD_A0 else 0

def classify_sum(a1):
    return 1 if a1 > THRESHOLD_A1 else 0

def classify_outputs(a0, a1):
    carry = classify_carry(a0)
    sum_output = classify_sum(a1)
    return sum_output, carry

def expected_output(state):
    a, b = int(state[0]), int(state[1])
    return f"{a ^ b}{a & b}"

# ==========================================
# SERIAL READING
# Expected Arduino format: millis,A0,A1
# ==========================================

def read_sensor(ser):
    while True:
        line = ser.readline().decode(
            "utf-8", errors="ignore"
        ).strip()

        parts = line.split(",")

        if len(parts) != 3:
            continue

        try:
            timestamp = int(parts[0])
            a0 = int(parts[1])
            a1 = int(parts[2])

            if 0 <= a0 <= 1023 and 0 <= a1 <= 1023:
                return timestamp, a0, a1

        except ValueError:
            continue

# ==========================================
# MAIN EXPERIMENT
# ==========================================

all_data = []

print("=" * 45)
print("       OPTICAL HALF-ADDER ANALYSIS")
print("=" * 45)

try:
    ser = serial.Serial(PORT, BAUD_RATE, timeout=2)
    time.sleep(2)
    ser.reset_input_buffer()

    print("\nArduino connected successfully.")

    for state in STATES:

        print("\n" + "=" * 40)
        print(f"SET OPTICAL INPUTS TO {state}")
        print("=" * 40)

        for remaining in range(COUNTDOWN, 0, -1):
            print(f"Starting in {remaining} seconds...", end="\r")
            time.sleep(1)

        print("\nStabilizing sensors...")

        ser.reset_input_buffer()

        # Discard initial readings
        for _ in range(DISCARD_READINGS):
            read_sensor(ser)

        print(f"Collecting {SAMPLES} readings...")

        state_data = []

        for i in range(SAMPLES):

            timestamp, a0, a1 = read_sensor(ser)

            sum_output, carry = classify_outputs(a0, a1)

            observed = f"{sum_output}{carry}"
            expected = expected_output(state)

            correct = observed == expected

            row = {
                "Input_State": state,
                "Sample": i + 1,
                "Time_ms": timestamp,
                "A0_Carry_ADC": a0,
                "A1_Sum_ADC": a1,
                "Measured_Sum": sum_output,
                "Measured_Carry": carry,
                "Expected_Output": expected,
                "Observed_Output": observed,
                "Correct": int(correct)
            }

            state_data.append(row)
            all_data.append(row)

            print(
                f"{i+1:03}/{SAMPLES} | "
                f"A0={a0:4} A1={a1:4} | "
                f"Output={observed} | "
                f"Expected={expected}"
            )

        accuracy = (
            sum(r["Correct"] for r in state_data)
            / SAMPLES
        ) * 100

        print(f"\nState {state} accuracy: {accuracy:.1f}%")

    ser.close()

except serial.SerialException as e:
    print("\nSerial connection error:", e)
    raise SystemExit

# ==========================================
# SAVE CSV
# ==========================================

fieldnames = list(all_data[0].keys())

with open(CSV_FILE, "w", newline="") as file:
    writer = csv.DictWriter(file, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(all_data)

print(f"\nDataset saved: {CSV_FILE}")

# ==========================================
# FINAL ANALYSIS
# ==========================================

print("\n" + "=" * 45)
print("FINAL RESULTS")
print("=" * 45)

accuracies = []

for state in STATES:
    rows = [r for r in all_data if r["Input_State"] == state]

    accuracy = (
        sum(r["Correct"] for r in rows) / len(rows)
    ) * 100

    accuracies.append(accuracy)

    a0_values = [r["A0_Carry_ADC"] for r in rows]
    a1_values = [r["A1_Sum_ADC"] for r in rows]

    print(f"\nInput: {state}")
    print(f"Expected output: {expected_output(state)}")
    print(f"Accuracy: {accuracy:.1f}%")
    print(f"A0 median: {statistics.median(a0_values):.1f}")
    print(f"A1 median: {statistics.median(a1_values):.1f}")

print(
    f"\nOverall accuracy: "
    f"{sum(accuracies) / len(accuracies):.1f}%"
)

# ==========================================
# PLOT RESULTS
# ==========================================

fig, axes = plt.subplots(2, 2, figsize=(13, 9))

for index, state in enumerate(STATES):

    rows = [r for r in all_data if r["Input_State"] == state]

    a0 = [r["A0_Carry_ADC"] for r in rows]
    a1 = [r["A1_Sum_ADC"] for r in rows]

    ax = axes[index // 2][index % 2]

    ax.plot(a0, label="A0 - Carry sensor")
    ax.plot(a1, label="A1 - Sum sensor")

    ax.axhline(
        THRESHOLD_A0,
        linestyle="--",
        label="A0 threshold"
    )

    ax.axhline(
        THRESHOLD_A1,
        linestyle=":",
        label="A1 threshold"
    )

    ax.set_title(f"Input {state}")
    ax.set_xlabel("Sample number")
    ax.set_ylabel("ADC value")
    ax.legend()
    ax.grid(True)

plt.tight_layout()
plt.savefig(PLOT_FILE, dpi=300)
plt.show()

print(f"\nGraph saved: {PLOT_FILE}")
print("\nExperiment completed.")
