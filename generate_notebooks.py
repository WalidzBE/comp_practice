import json
import os
from copy import deepcopy


TEMPLATE_PATH = "helloworld_exam.ipynb"
IQM_URL = "https://spark.quantum.linksfoundation.com/station"


with open(TEMPLATE_PATH) as f:
    template_nb = json.load(f)

metadata = template_nb["metadata"]
install_cell = template_nb["cells"][1]


def md_cell(text: str):
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [line + "\n" for line in text.splitlines()],
    }


def code_cell(source: str):
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [line + "\n" for line in source.splitlines()],
    }


def base_nb(cells):
    return {
        "cells": cells,
        "metadata": deepcopy(metadata),
        "nbformat": template_nb["nbformat"],
        "nbformat_minor": template_nb["nbformat_minor"],
    }


def qiskit_runner(algo_code: str):
    return f"""from qiskit import QuantumCircuit, Aer, execute
from qiskit.visualization import plot_histogram


def run_on_available_backend(circuit: QuantumCircuit, shots: int = 1024):
    \"\"\"Try IQM hardware, otherwise fall back to local simulator.\"\"\"
    try:
        from iqm.qiskit_iqm import IQMProvider, iqm_naive_move_pass
        import os

        os.environ["IQM_TOKENS_FILE"] = "./tokens.json"
        provider = IQMProvider("{IQM_URL}")
        backend = provider.get_backend()
        transpiled = iqm_naive_move_pass.transpile_to_IQM(circuit, backend=backend)
        job = backend.run(transpiled, shots=shots)
        result = job.result()
        backend_name = backend.name()
    except Exception as exc:  # noqa: BLE001
        backend = Aer.get_backend("aer_simulator")
        job = execute(circuit, backend=backend, shots=shots)
        result = job.result()
        backend_name = backend.name()
        print(f"Simulator fallback ({{backend_name}}): {{exc}}")

    counts = result.get_counts()
    print(f"Backend: {{backend_name}} -> counts: {{counts}}")
    display(plot_histogram(counts))
    return counts


{algo_code}
"""


def qrisp_runner(algo_code: str):
    return f"""\
from qrisp import QuantumVariable, h, x, cx, mcx, rz, swap, multi_measurement
from qrisp.interface import IQMBackend
import json

qx_url = "{IQM_URL}"
with open("./tokens.json") as f:
    api_token = json.load(f)["access_token"]
backend = IQMBackend(api_token, server_url=qx_url)


def measure_counts(qv: QuantumVariable, shots: int = 1024):
    counts = multi_measurement([qv], backend=backend, shots=shots)
    print(counts)
    return counts


{algo_code}
"""


qiskit_algorithms = {
    "teleportation": """
def build_teleportation():
    qc = QuantumCircuit(3, 3)
    qc.ry(0.8, 0)
    qc.rz(0.3, 0)
    qc.h(1)
    qc.cx(1, 2)
    qc.cx(0, 1)
    qc.h(0)
    qc.measure([0, 1], [0, 1])
    qc.cx(1, 2)
    qc.cz(0, 2)
    qc.measure(2, 2)
    return qc


teleportation = build_teleportation()
teleportation.draw("mpl")
run_on_available_backend(teleportation, shots=2048)
""",
    "grover": """
def grover_2_qubits():
    qc = QuantumCircuit(2, 2)
    qc.h([0, 1])
    qc.cz(0, 1)
    qc.h([0, 1])
    qc.measure([0, 1], [0, 1])
    return qc


grover_circuit = grover_2_qubits()
grover_circuit.draw("mpl")
run_on_available_backend(grover_circuit, shots=1024)
""",
    "deutsch_jozsa": """
def deutsch_jozsa(oracle: str = "balanced"):
    qc = QuantumCircuit(3, 2)
    qc.x(2)
    qc.h([0, 1, 2])
    if oracle == "balanced":
        qc.cx(0, 2)
    qc.barrier()
    qc.h([0, 1])
    qc.measure([0, 1], [0, 1])
    return qc


dj = deutsch_jozsa("balanced")
dj.draw("mpl")
run_on_available_backend(dj, shots=512)
""",
    "bernstein_vazirani": """
def bernstein_vazirani(secret: str = "1011"):
    n = len(secret)
    qc = QuantumCircuit(n + 1, n)
    qc.x(n)
    qc.h(range(n + 1))
    for idx, bit in enumerate(reversed(secret)):
        if bit == "1":
            qc.cx(idx, n)
    qc.h(range(n))
    qc.measure(range(n), range(n))
    return qc


bv = bernstein_vazirani()
bv.draw("mpl")
run_on_available_backend(bv, shots=1024)
""",
    "simons": """
def simon(secret: str = "10"):
    n = len(secret)
    qc = QuantumCircuit(2 * n, n)
    qc.h(range(n))
    for idx, bit in enumerate(secret):
        if bit == "1":
            qc.cx(idx, idx + n)
    qc.h(range(n))
    qc.measure(range(n), range(n))
    return qc


simon_circuit = simon()
simon_circuit.draw("mpl")
run_on_available_backend(simon_circuit, shots=1024)
""",
    "qft": """
import math


def qft(n: int = 3):
    qc = QuantumCircuit(n, n)
    for qubit in range(n):
        qc.h(qubit)
        for target in range(qubit + 1, n):
            qc.cp(math.pi / 2 ** (target - qubit), target, qubit)
    for i in range(n // 2):
        qc.swap(i, n - i - 1)
    qc.measure(range(n), range(n))
    return qc


qft3 = qft()
qft3.draw("mpl")
run_on_available_backend(qft3, shots=512)
""",
    "phase_estimation": """
import math


def single_qubit_phase_estimation(phi: float = 0.25, precision: int = 3):
    qc = QuantumCircuit(precision + 1, precision)
    for i in range(precision):
        qc.h(i)
    qc.rz(2 * math.pi * phi, precision)
    for i in range(precision):
        qc.cp(2 * math.pi * phi * (2 ** i), i, precision)
    qc.append(qiskit.circuit.library.QFT(num_qubits=precision, inverse=True, do_swaps=True), range(precision))
    qc.measure(range(precision), range(precision))
    return qc


pe = single_qubit_phase_estimation()
pe.draw("mpl")
run_on_available_backend(pe, shots=1024)
""",
    "period_finding": """
def period_finding_example():
    qc = QuantumCircuit(4, 2)
    qc.h([0, 1])
    qc.cx(0, 2)
    qc.cx(1, 2)
    qc.cx(0, 3)
    qc.cx(1, 3)
    qc.measure([0, 1], [0, 1])
    return qc


period = period_finding_example()
period.draw("mpl")
run_on_available_backend(period, shots=1024)
""",
    "shor": """
def toy_shor():
    qc = QuantumCircuit(4, 2)
    qc.h([0, 1])
    qc.cx(1, 2)
    qc.cx(0, 3)
    qc.measure([0, 1], [0, 1])
    return qc


shor_toy = toy_shor()
shor_toy.draw("mpl")
run_on_available_backend(shor_toy, shots=1024)
""",
}


qrisp_algorithms = {
    "teleportation": """
def teleportation():
    qv = QuantumVariable(3, name="teleport")
    h(qv[1])
    cx(qv[1], qv[2])
    h(qv[0])
    cx(qv[0], qv[1])
    h(qv[0])
    cx(qv[1], qv[2])
    # Classical corrections are handled by feedforward on backend; here we sample directly
    return qv


state = teleportation()
measure_counts(state, shots=2048)
""",
    "grover": """
from qrisp import ccx


def grover_three_qubits():
    qv = QuantumVariable(3, name="grover")
    for i in range(3):
        h(qv[i])
    x(qv[1])
    h(qv[2])
    mcx([qv[0], qv[1]], qv[2])
    h(qv[2])
    x(qv[1])
    for i in range(3):
        h(qv[i])
        x(qv[i])
    h(qv[2])
    mcx([qv[0], qv[1]], qv[2])
    h(qv[2])
    for i in range(3):
        x(qv[i])
        h(qv[i])
    return qv


grover_state = grover_three_qubits()
measure_counts(grover_state, shots=1024)
""",
    "deutsch_jozsa": """
def deutsch_jozsa_qrisp(balanced: bool = True):
    qv = QuantumVariable(3, name="dj")
    x(qv[2])
    for i in range(3):
        h(qv[i])
    if balanced:
        cx(qv[0], qv[2])
    for i in range(2):
        h(qv[i])
    return qv[:2]


dj_state = deutsch_jozsa_qrisp(True)
measure_counts(dj_state, shots=512)
""",
    "bernstein_vazirani": """
def bernstein_vazirani_qrisp(secret: str = "1011"):
    n = len(secret)
    qv = QuantumVariable(n + 1, name="bv")
    x(qv[n])
    for i in range(n + 1):
        h(qv[i])
    for idx, bit in enumerate(reversed(secret)):
        if bit == "1":
            cx(qv[idx], qv[n])
    for i in range(n):
        h(qv[i])
    return qv[:n]


bv_state = bernstein_vazirani_qrisp()
measure_counts(bv_state, shots=1024)
""",
    "simons": """
def simon_qrisp(secret: str = "10"):
    n = len(secret)
    qv = QuantumVariable(2 * n, name="simon")
    for i in range(n):
        h(qv[i])
    for idx, bit in enumerate(secret):
        if bit == "1":
            cx(qv[idx], qv[idx + n])
    for i in range(n):
        h(qv[i])
    return qv[:n]


simon_state = simon_qrisp()
measure_counts(simon_state, shots=1024)
""",
    "qft": """
def qft_qrisp(n: int = 3):
    qv = QuantumVariable(n, name="qft")
    for qubit in range(n):
        h(qv[qubit])
    for i in range(n // 2):
        swap(qv[i], qv[n - i - 1])
    return qv


qft_state = qft_qrisp()
measure_counts(qft_state, shots=512)
""",
    "phase_estimation": """
def phase_estimation_qrisp(phi: float = 0.25, precision: int = 3):
    qv = QuantumVariable(precision + 1, name="pe")
    for i in range(precision):
        h(qv[i])
        rz(2 * 3.14159 * phi * (2 ** i), qv[precision])
        cx(qv[i], qv[precision])
    for i in range(precision):
        h(qv[i])
    return qv[:precision]


pe_state = phase_estimation_qrisp()
measure_counts(pe_state, shots=1024)
""",
    "period_finding": """
def period_finding_qrisp():
    qv = QuantumVariable(4, name="period")
    h(qv[0])
    h(qv[1])
    cx(qv[0], qv[2])
    cx(qv[1], qv[3])
    h(qv[0])
    h(qv[1])
    return qv[:2]


period_state = period_finding_qrisp()
measure_counts(period_state, shots=1024)
""",
    "shor": """
def shor_toy_qrisp():
    qv = QuantumVariable(4, name="shor")
    h(qv[0])
    h(qv[1])
    cx(qv[1], qv[2])
    cx(qv[0], qv[3])
    return qv[:2]


shor_state = shor_toy_qrisp()
measure_counts(shor_state, shots=1024)
""",
}


def make_notebook(framework: str, algo_key: str, code: str):
    title = algo_key.replace("_", " ").title()
    intro = md_cell(f"# {title} ({framework})")
    if framework == "qiskit":
        code_block = qiskit_runner(code)
    else:
        code_block = qrisp_runner(code)
    cells = [intro, install_cell, code_cell(code_block)]
    nb = base_nb(cells)
    target_dir = framework
    os.makedirs(target_dir, exist_ok=True)
    target_path = os.path.join(target_dir, f"{algo_key}_{framework}.ipynb")
    with open(target_path, "w") as f:
        json.dump(nb, f, indent=2)
    return target_path


def main():
    generated = []
    for name, code in qiskit_algorithms.items():
        generated.append(make_notebook("qiskit", name, code))
    for name, code in qrisp_algorithms.items():
        generated.append(make_notebook("qrisp", name, code))

    print("Generated notebooks:\\n" + "\\n".join(generated))


if __name__ == "__main__":
    main()
