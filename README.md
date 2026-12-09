# Chess Engine Studio & Chess.com Overlay (v1.7.0)

[English](#english) | [ภาษาไทย](#ภาษาไทย)

---

## English

A local UCI chess engine manager (**Chess Engine Studio**) paired with a browser extension to analyze positions, display a real-time evaluation bar, and draw best-move arrows directly on **Chess.com**.

### Prerequisites

* **Python 3** installed on your system (make sure `Add Python to PATH` is checked during installation).
* **UCI Chess Engine binaries (`.exe`)** such as Stockfish, Maia (Lc0), RubiChess, or Rodent NNUE.
* **Web Browser:** Google Chrome or Microsoft Edge.

### Step 1: Download & Setup

1. Download the latest `.zip` archive from the **Releases** page on the right and extract it to your computer.
2. Open the `local_engine_server` folder, right-click inside an empty space, and select **Open in Terminal** (or navigate to this folder in Command Prompt).
3. Run the following command to install the required dependency (first time only):
   ```bash
   pip install -r requirements.txt
